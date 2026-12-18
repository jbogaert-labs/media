import asyncio
import gzip
import logging
import mimetypes
import os
import re
import signal
import threading
import time
import zlib
from contextlib import asynccontextmanager, contextmanager, suppress
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated
from urllib.parse import quote

import anyio
from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import (
    FileResponse,
    JSONResponse,
    PlainTextResponse,
    RedirectResponse,
    Response,
)
from pydantic import BaseModel
from starlette.exceptions import HTTPException as StarletteHTTPException

from app import (
    __version__,
    errors,
    events,
    jobs,
    loopwatch,
    photometa,
    plugins,
    previews,
    tmpclean,
    toolslots,
)
from app.analyse import monitor as analyse_monitor
from app.analyse import pgcheck as analyse_pgcheck
from app.arr import engine as arr_engine
from app.bodylimit import ToolsBodyLimit
from app.certs import CertManager
from app.config import Settings, get_settings
from app.extract import step as extract_step  # noqa: F401 - registreert de stap text (Z2)
from app.media import analysis as media_analysis  # noqa: F401 - registreert media.analyse
from app.media import integrity as media_integrity  # noqa: F401 - media.controle en media.herstel
from app.media import runtime as media_runtime
from app.migrate import upgrade
from app.ocr import step as ocr_step  # noqa: F401 - registreert de stap ocr (X1)
from app.office import convert as office_convert
from app.office import engine as office_engine
from app.office import health as office_health
from app.office import recovery as office_recovery
from app.office import runtime as office_runtime
from app.office import sweep as office_sweep
from app.office.proxy import OfficeProxy
from app.office.state import OfficeState
from app.plugins.runtime import Runtime as PluginRuntime
from app.routers import (
    activity,
    admin,
    admin_arr,
    admin_background,
    admin_links,
    admin_media,
    admin_nas,
    admin_office,
    admin_search,
    admin_securitylog,
    albums,
    albums_rule,
    app_passwords,
    archive,
    arr_cleanup,
    auth,
    auth_oidc,
    batch,
    branding,
    comments,
    duplicates,
    favorites,
    files,
    folder_tree,
    geo,
    groups,
    health,
    jobs_admin,
    media_library,
    media_match,
    media_music,
    media_play,
    media_profiles,
    media_progress,
    media_stats,
    media_suboffset,
    media_subs,
    memories,
    menu,
    myshares,
    notifications,
    ocr,
    office,
    office_internal,
    office_new,
    office_pdf,
    office_saveas,
    pages_words,
    passkeys,
    people,
    photo_prefs,
    photos,
    photos_map,
    public,
    public_media,
    qr,
    recent,
    search,
    shares,
    stream,
    stream_audio,
    stream_file,
    tools,
    trash,
    uploads,
    viewer,
)
from app.routers import events as live_events
from app.routers import plugins as plugin_routes
from app.routers import previews as preview_routes
from app.search import hooks as search_hooks
from app.security import RateLimiter

log = logging.getLogger("platform")

# Downloadlinks, previewadressen en de sleutel van een publieke link dragen hun toegang in
# het adres (een <img> of <video> kan geen header sturen), en het adres van een publieke link
# (/s/<token>) is de toegang zelf; die waarden horen niet in de toegangslog. Net zo de
# opslaglinks van de document server (md5), de keys van office (shardkey) en cmd van
# downloadas: die JSON draagt het sessietoken van DS (tokenSession, 30 dagen geldig; spike
# A6). cmd loopt door tot & of witruimte, ook over aanhalingstekens heen, voor het geval een
# client de JSON rauw stuurt.
# q: een zoekvraag kan zeggen wat er in een bestand staat (fase 6, Keuze 13)
SECRET_PARAMS = re.compile(
    r"([?&](?:token|sig|key|md5|shardkey|cmd|q)=)(?:(?<=cmd=)[^&\s]*|[^&\s\"]*)"
)
# Onder /search, /photos en /people gaat de hele query string weg: filters op een plaats, een
# persoon, een kaartvak of een datum zeggen ook iets over iemands foto's (fase 6, Keuze 13). Zo
# ook bij zoeken op beeld (/search?mode=image&q= of &like=, X3) en de routes van gezichten
# (/people/faces/…, X2): test_log_hiding.py. En de pagina /zoeken zelf (Z4): wie hem herlaadt,
# stuurt dezelfde filters in het adres (test_zoek_adres.py)
QUERY_PATHS = re.compile(
    r"((?:/api/v1/(?:search|photos|people)(?:/[^?\s\"]*)?|(?:^|(?<=[\s\"]))/zoeken/?)\?)[^\s\"]*"
)
LINK_PATH = re.compile(r"((?:^|[\s\"])/[so]/)[^/?#\s\"]+")
# De directe link van een overdracht draagt het token in het pad
TRANSFER_PATH = re.compile(r"(/api/v1/overdracht/publiek/direct/)[^/?\s\"]+")
# Z6: een regel uit de herinneringen halen zet de dag of het id in het pad
# (DELETE /photos/memories/hide/{kind}/{ref}); wat na hide/ komt, gaat weg
MEMORY_HIDE_PATH = re.compile(r"(/api/v1/photos/memories/hide/)[^?\s\"]*")
# De sid van een afspeelsessie staat in het pad (fase 5, Keuze 35): /api/v1/stream/<node>.<geheim>/…
# Het hele stuk na /api/v1/stream/ gaat weg, wat er ook in staat (geen punt, een lege naam van de
# node, een dubbele /). Alleen een nette naam van de node ervoor (kleine letters, cijfers en -)
# mag blijven, om te kunnen volgen
STREAM_PATH = re.compile(r"(/api/v1/stream/+(?:[a-z0-9-]{1,63}\.)?)[^/?\s\"]+")


def _hide(value: str) -> str:
    value = QUERY_PATHS.sub(r"\1***", value)
    value = MEMORY_HIDE_PATH.sub(r"\1***", value)
    value = TRANSFER_PATH.sub(r"\1***", value)
    value = SECRET_PARAMS.sub(r"\1***", value)
    return STREAM_PATH.sub(r"\1***", LINK_PATH.sub(r"\1***", value))


class HideSecrets(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.args, tuple):
            record.args = tuple(_hide(a) if isinstance(a, str) else a for a in record.args)
        return True


logging.getLogger("uvicorn.access").addFilter(HideSecrets())
# aiosqlite logt op DEBUG elke SQL met zijn parameters, dus ook de zoekvraag; vast op INFO, ook
# als de wortel-logger op DEBUG staat (Keuze 13; I1, S5)
logging.getLogger("aiosqlite").setLevel(logging.INFO)

SECURITY_HEADERS = [
    (b"x-content-type-options", b"nosniff"),
    (b"x-frame-options", b"DENY"),
    (b"referrer-policy", b"same-origin"),
    (b"permissions-policy", b"camera=(), microphone=(), geolocation=()"),
]
# Webcheck 14/12: een venster dat deze pagina opent, krijgt er geen greep op (window.opener).
# allow-popups: een venster dat de app zelf opent (inloggen bij Home Assistant) houdt zijn opener.
COOP = (b"cross-origin-opener-policy", b"same-origin-allow-popups")


# Alleen voor de eigen pagina's ('self'); geüploade HTML draait gesandboxt en is dus geen 'self'.
# Plugin uit: dicht zoals altijd.
# - Gesprekken (plugin gesprekken): bellen heeft de camera, de microfoon en (scherm delen) het
#   scherm nodig.
# - Navigatie (plugin navigatie): "Mijn locatie" en rijden in de browser vragen de plek. Met
#   geolocation=() faalde dat altijd, ook met toestemming (review 13-12).
# - Jarvis (plugin jarvis): alleen de microfoon (het wekwoord en de vragen).
def _permissions_policy(calls: bool, location: bool, voice: bool = False) -> tuple[bytes, bytes]:
    media = (
        "camera=(self), microphone=(self), display-capture=(self)"
        if calls
        else "camera=(), microphone=(self)"
        if voice
        else "camera=(), microphone=()"
    )
    geo = "geolocation=(self)" if location else "geolocation=()"
    return (b"permissions-policy", f"{media}, {geo}".encode())


# [de stand waarvoor berekend, de koppen]
_policy_for: list = [object(), SECURITY_HEADERS]


def _security_headers() -> list[tuple[bytes, bytes]]:
    """Eén vergelijking per verzoek: de stand van de plugins verandert hoogstens elke 5 s."""
    from app import plugins

    if _policy_for[0] is not plugins._cache:
        policy = _permissions_policy(
            plugins.on("gesprekken"), plugins.on("navigatie"), plugins.on("jarvis")
        )
        _policy_for[:] = [plugins._cache, [*SECURITY_HEADERS[:3], policy, COOP]]
    return list(_policy_for[1])


# Webcheck 14/12 ronde 2: HSTS komt centraal van de reverse proxy (NPM/ClusterForge); twee
# HSTS-headers keurt Observatory af. De app stuurt hem alleen nog zelf met PLATFORM_HSTS=true
# en een eigen certificaat (standalone zonder proxy, docs/beheer.md)
HSTS = (b"strict-transport-security", b"max-age=31536000; includeSubDomains")
ACME_PATH = "/.well-known/acme-challenge/"
# Vangrail voor een body die stilvalt (headers binnen, daarna niets meer): zonder proxy
# ervoor zou zo'n verbinding anders voor altijd openblijven. Uploads geven zelf al na 60 s
# op (storage.CHUNK_TIMEOUT); dit geldt voor alle andere verzoeken.
BODY_TIMEOUT = 90.0
# Alleen voor de web-app zelf; gedownloade bestanden krijgen hun eigen beleid. Geen
# 'unsafe-inline' voor stijlen: de app zet geen <style> of style-attribuut in de HTML (React
# style-props lopen via CSSOM en vallen daar niet onder). media-src blob: (fase 5, F4): de
# speler zet een object-URL van MediaSource in video.src; zonder blob: speelt geen MSE-video.
# Dezelfde CSP staat 6 keer in web/nginx.conf en in de CI-job images (test_csp_nginx.py).
WEB_CSP = (
    "default-src 'self'; img-src 'self' data: blob: https://i.ytimg.com; media-src 'self' blob:; "
    "style-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; "
    "frame-src 'self' https://www.youtube-nocookie.com; "
    "manifest-src 'self'; worker-src 'self'"
)
_FRAME_SRC = "frame-src 'self' https://www.youtube-nocookie.com"


def web_csp() -> str:
    """WEB_CSP, met in frame-src ook de adressen die een plugin inbedt (Home Assistant, eigen
    homepage: plugins.frame_sources, bugfixronde 8/12 punt 18). Zonder zo'n plugin precies
    WEB_CSP (en dus gelijk aan web/nginx.conf)."""
    from app import plugins

    extra = plugins.frame_sources()
    return WEB_CSP.replace(_FRAME_SRC, f"{_FRAME_SRC} {extra}") if extra else WEB_CSP


# Bestanden van de web-app en hun media-type; de rest via mimetypes
WEB_TYPES = {
    ".wasm": "application/wasm",
    ".js": "text/javascript",
    ".mjs": "text/javascript",
    ".css": "text/css",
    ".html": "text/html",
    ".svg": "image/svg+xml",
    ".json": "application/json",
    ".webmanifest": "application/manifest+json",
    ".ico": "image/x-icon",
    ".png": "image/png",
    ".webp": "image/webp",
    ".woff2": "font/woff2",
    ".txt": "text/plain",
}
# Voorgecomprimeerde varianten (vite.config.ts, precompress), in volgorde van voorkeur
ENCODINGS = (("br", ".br"), ("gzip", ".gz"))
IMMUTABLE = "public, max-age=31536000, immutable"
# De wereld van de kaart (Z5, tools/kaart/maak_wereld.py) draagt zijn hash in de naam, zoals
# assets/: een nieuwe versie is een nieuwe naam (review golf 3, web F7)
IMMUTABLE_WEB = re.compile(r"kaart/[^/]+\.[0-9a-f]{12}\.json")


def _bounded(receive):
    """receive() met een tijdslimiet zolang de body nog binnenkomt. Daarna (een download
    die op het sluiten van de verbinding let) wacht receive() weer onbeperkt."""
    state = "body"

    async def wrapped():
        nonlocal state
        if state == "weg":
            return {"type": "http.disconnect"}
        if state == "klaar":
            return await receive()
        try:
            with anyio.fail_after(BODY_TIMEOUT):
                message = await receive()
        except TimeoutError:
            state = "weg"  # de app ziet een verbroken verbinding en rondt af
            return {"type": "http.disconnect"}
        if message["type"] != "http.request" or not message.get("more_body", False):
            state = "klaar"
        return message

    return wrapped


def _host(scope) -> str:
    for key, value in scope.get("headers", []):
        if key == b"host":
            host = value.decode("latin-1").lower()
            # [::1]:443 of voorbeeld.nl:80 -> zonder poort
            return host.rsplit(":", 1)[0] if host.rfind(":") > host.rfind("]") else host
    return ""


# Een GET die zo lang op zijn antwoord wacht, komt in de log (8/12: "alles blijft laden"; zonder
# dit zag je op de server niets). Alleen het pad, met id's weggelaten; nooit de query.
SLOW_S = 10.0
_LOG_ID = re.compile(
    r"/(?:[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}|[^/]{41,})(?=/|$)"
)


def log_path(path: str) -> str:
    """Het pad voor de log: onder /api/ zonder id's (en lange stukken), anders alleen het eerste
    stuk (WebDAV en de web-app: daar staan bestandsnamen in)."""
    if path.startswith("/api/"):
        return _LOG_ID.sub("/{id}", path)[:160]
    first = path.lstrip("/").split("/", 1)[0]
    return f"/{first[:40]}"


def _note_slow(scope, status: int, waited: float) -> None:
    if waited >= SLOW_S and scope.get("method") in ("GET", "HEAD"):
        log.warning(
            "Traag antwoord: %s %s → %s na %.1f s",
            scope["method"],
            log_path(scope["path"]),
            status,
            waited,
        )


class Edge:
    """Wat voorheen Traefik deed: http doorsturen naar https zodra er een certificaat
    is, HSTS over https (alleen met PLATFORM_HSTS), beveiligingsheaders op elk antwoord en een
    grens aan een body die stilvalt."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        certs: CertManager | None = getattr(scope["app"].state, "certs", None)
        secure = scope.get("scheme") == "https"
        if (
            not secure
            and certs is not None
            and certs.serving
            and certs.active
            and not scope["path"].startswith(ACME_PATH)
            and _host(scope) == certs.config.domain
        ):
            path = scope.get("raw_path") or quote(scope["path"]).encode()
            query = scope.get("query_string", b"")
            url = f"https://{certs.config.domain}{path.decode('latin-1')}"
            if query:
                url += "?" + query.decode("latin-1")
            return await RedirectResponse(url, status_code=308)(scope, receive, send)

        extra = _security_headers()
        if secure and certs is not None and certs.active and certs.settings.hsts:
            extra.append(HSTS)
        started = time.monotonic()

        async def send_with_headers(message):
            if message["type"] == "http.response.start":
                present = {k.lower() for k, _ in message.get("headers", [])}
                message["headers"] = [
                    *message.get("headers", []),
                    *((k, v) for k, v in extra if k not in present),
                ]
                _note_slow(scope, message.get("status", 0), time.monotonic() - started)
            await send(message)

        await self.app(scope, _bounded(receive), send_with_headers)


class OwnHosts:
    """Een plugin met een eigen hostnaam (haakpunt own_host, docs/plugins.md; de browser,
    docs/browser.md): elk verzoek voor die naam gaat naar de plugin, nooit naar de API of de
    web-app. Zo is die naam een andere origin: wat daar draait, kan niet bij de login van het
    platform. Edge staat erbuiten (de beveiligingsheaders gelden ook daar). Zonder zo'n plugin aan
    kost het één opzoeking in een leeg woordenboek."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            hosts = plugins.own_hosts()
            if hosts:
                hook = hosts.get(_host(scope))
                if hook is not None:
                    return await hook(scope, receive, send)
        await self.app(scope, receive, send)


STREAM_PREFIX = "/api/v1/stream/"
CORP = (b"cross-origin-resource-policy", b"same-origin")
NO_STORE = (b"cache-control", b"no-store")
# Chromecast (Android-app 0.2): de ontvanger op de tv haalt de HLS-stroom met fetch/XHR vanaf een
# andere origin (die van Google). CORS-verzoeken vallen niet onder CORP, wel onder CORS: daarom
# ACAO *. Zonder cookies of login (de sleutel staat in het pad, de sid), dus niets wat een andere
# site zonder die sleutel kan lezen. Een <video src> van een andere site blijft door CORP geblokt.
ACAO = (b"access-control-allow-origin", b"*")
CAST_PREFLIGHT = {
    "Access-Control-Allow-Methods": "GET, HEAD",
    "Access-Control-Allow-Headers": "Range",
    "Access-Control-Max-Age": "600",
}


class StreamHeaders:
    """De koppen van Keuze 35 op elk antwoord onder /api/v1/stream/, ook op een fout:
    Cross-Origin-Resource-Policy: same-origin, nooit Content-Disposition, en no-store als de
    route zelf geen Cache-Control zet (de routes van M3, M4, M5 en M9 zetten hun eigen). Plus
    Access-Control-Allow-Origin: * voor de Chromecast-ontvanger (zie ACAO)."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or not scope["path"].startswith(STREAM_PREFIX):
            return await self.app(scope, receive, send)

        app = self.app
        host = scope.get("app")  # de FastAPI-app (Starlette zet hem in de scope)
        if host is not None and media_runtime.stopping(host):
            # F3: de app stopt; de speler probeert het over 2 s opnieuw (na de herstart: 410
            # en stil een nieuwe sessie)
            busy = media_runtime.stopping_error()
            app = JSONResponse(
                {"detail": busy.detail}, status_code=busy.status_code, headers=busy.headers
            )

        if scope["method"] == "OPTIONS":
            # Preflight van de Chromecast-ontvanger (Range op een segment); geen login nodig
            app = Response(status_code=204, headers=CAST_PREFLIGHT)

        async def send_with_headers(message):
            if message["type"] == "http.response.start":
                headers = [
                    (k, v)
                    for k, v in message.get("headers", [])
                    if k.lower() not in (b"content-disposition", CORP[0], ACAO[0])
                ]
                headers.append(CORP)
                headers.append(ACAO)
                if not any(k.lower() == NO_STORE[0] for k, _ in headers):
                    headers.append(NO_STORE)
                message["headers"] = headers
            await send(message)

        await app(scope, receive, send_with_headers)


def _header(scope, name: bytes) -> str:
    for key, value in scope.get("headers", []):
        if key == name:
            return value.decode("latin-1")
    return ""


def accepted_codings(header: str) -> dict[str, float]:
    """Accept-Encoding als {codering: q}; "*" staat voor elke codering die niet genoemd is."""
    out: dict[str, float] = {}
    for part in header.split(","):
        name, _, params = part.strip().partition(";")
        name = name.strip().lower()
        if not name:
            continue
        q = 1.0
        for param in params.split(";"):
            key, _, value = param.strip().partition("=")
            if key.strip().lower() == "q":
                try:
                    q = float(value)
                except ValueError:
                    q = 0.0
        out[name] = max(0.0, min(q, 1.0))
    return out


def accepts(codings: dict[str, float], coding: str) -> float:
    """De q-waarde voor deze codering (0 = niet welkom)."""
    if coding in codings:
        return codings[coding]
    return codings.get("*", 0.0)


# --- JSON comprimeren (alleen lijsten zonder geheimen) ---

# Alleen lijstantwoorden zonder tokens of ondertekende adressen (BREACH): nooit /auth, previews
# of de live stroom
JSON_COMPRESSIBLE = re.compile(
    r"^/api/v1/(files/[^/]+/children|files/root|search|trash(/overview)?|shared-with-me"
    r"|files/lookup)$"
)
JSON_MIN_BYTES = 8 * 1024
# Daarboven comprimeert een thread (zlib laat de GIL los), niet de event loop
JSON_THREAD_BYTES = 64 * 1024
JSON_LEVEL = 6


def _gzip(body: bytes) -> bytes:
    # mtime=0: altijd dezelfde uitvoer, en gzip.compress laat het dan in één keer aan zlib over
    return gzip.compress(body, compresslevel=JSON_LEVEL, mtime=0)


class JsonCompression:
    """Comprimeert grote JSON-lijsten met gzip als de client dat wil (bouwontwerp keuze 22)."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if (
            scope["type"] != "http"
            or scope["method"] not in ("GET", "POST")
            or not JSON_COMPRESSIBLE.match(scope["path"])
            or accepts(accepted_codings(_header(scope, b"accept-encoding")), "gzip") <= 0
        ):
            return await self.app(scope, receive, send)

        start: dict | None = None
        parts: list[bytes] = []
        passthrough = False

        async def wrapped(message):
            nonlocal start, passthrough
            if passthrough:
                return await send(message)
            if message["type"] == "http.response.start":
                headers = {k.lower(): v for k, v in message.get("headers", [])}
                kind = headers.get(b"content-type", b"").split(b";")[0].strip()
                if kind != b"application/json" or b"content-encoding" in headers:
                    passthrough = True
                    return await send(message)
                start = message
                return None
            if message["type"] != "http.response.body" or start is None:
                return await send(message)
            parts.append(message.get("body", b""))
            if message.get("more_body", False):
                return None
            body = b"".join(parts)
            headers = [
                (k, v) for k, v in start.get("headers", []) if k.lower() != b"content-length"
            ]
            if len(body) >= JSON_MIN_BYTES:
                if len(body) > JSON_THREAD_BYTES:
                    body = await anyio.to_thread.run_sync(_gzip, body)
                else:
                    body = _gzip(body)
                vary = [v for k, v in headers if k.lower() == b"vary"]
                headers = [(k, v) for k, v in headers if k.lower() != b"vary"]
                vary_value = b", ".join([*vary, b"Accept-Encoding"])
                headers += [(b"content-encoding", b"gzip"), (b"vary", vary_value)]
            headers.append((b"content-length", str(len(body)).encode()))
            await send({**start, "headers": headers})
            await send({"type": "http.response.body", "body": body})
            return None

        await self.app(scope, receive, wrapped)


@contextmanager
def _streams_end_on_signal(app: FastAPI):
    """Open gebeurtenisstromen afronden zodra het stoppen begint, met welke server dan ook.
    Uvicorn wacht bij stoppen eerst op lopende antwoorden en sluit pas daarna de lifespan af;
    een stroom liep zo door tot het token verliep, en `uvicorn --reload` bleef zolang op de
    oude worker hangen. Uvicorn zet zijn signaalafhandeling vóór de lifespan neer: deze gaat
    ervoor en roept daarna die van uvicorn aan. (python -m app.serve sluit de hub zelf ook.)"""
    if threading.current_thread() is not threading.main_thread():
        yield  # signalen komen alleen in de hoofdthread binnen
        return
    loop = asyncio.get_running_loop()
    installed = {}

    def chained(previous):
        def handler(sig, frame):
            hub = events.hub  # die van nu, niet een nieuwe van een volgende start
            with suppress(RuntimeError):  # de loop is al dicht
                # Media eerst (F3): geen nieuwe verzoeken onder /stream/, de sessies dicht
                loop.call_soon_threadsafe(media_runtime.begin_stop, app)
                loop.call_soon_threadsafe(hub.close)
            previous(sig, frame)

        return handler

    for sig in (signal.SIGINT, signal.SIGTERM):
        previous = signal.getsignal(sig)
        if callable(previous):  # bij SIG_DFL stopt het proces toch meteen, bij SIG_IGN nooit
            handler = chained(previous)
            signal.signal(sig, handler)
            installed[sig] = handler, previous
    try:
        yield
    finally:
        for sig, (handler, previous) in installed.items():
            if signal.getsignal(sig) is handler:  # niet weghalen wat een ander intussen neerzette
                signal.signal(sig, previous)


async def _office_start(app: FastAPI, settings: Settings) -> None:
    """Office (fase 4), alleen als PLATFORM_OFFICE_URL gezet is: OfficeState, en met geldige
    instellingen de taken gezondheid, ronde en herstel. Zonder office gebeurt hier niets."""
    if not settings.office_url:
        return
    state = app.state.office = OfficeState(problem=settings.office_problem())
    office_runtime.bind(app, settings)
    if state.problem:
        state.health = "misconfigured"
        log.error("Office staat uit: %s", state.problem)
        return
    state.health = "starting"
    await office_health.start(app)
    await office_sweep.start(app)
    await office_recovery.start(app)


async def _office_stop(app: FastAPI) -> None:
    if getattr(app.state, "office", None) is None:
        return
    await office_health.stop(app)  # ook de taken van de ronde en het herstel
    await office_engine.close()
    office_runtime.unbind()
    del app.state.office


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    app.state.started_at = datetime.now(UTC)
    RateLimiter.enabled = settings.rate_limits
    toolslots.configure_slots(settings)
    if not settings.rate_limits:
        log.warning("Rate limits staan uit (PLATFORM_RATE_LIMITS=false): alleen voor tests")
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    await upgrade(settings)
    # Op PostgreSQL: de triggers van 0013 er (Settings.analyse_on), vóór alles wat de analyse
    # aanmeldt (de backfills, de rijen, de monitor). Op SQLite niets
    await analyse_pgcheck.check(settings)
    if events.hub.closed:  # een eerdere keer gestopt in hetzelfde proces (tests)
        events.hub = events.Hub()
    certs = CertManager(settings)
    await certs.start()
    # Plugins (docs/plugins.md): alleen wat aan staat, wordt geïmporteerd en gekoppeld
    plugin_runtime = PluginRuntime(app, settings)
    app.state.plugins = plugin_runtime
    await plugin_runtime.start()
    app.state.certs = certs
    cleaner = asyncio.create_task(uploads.cleanup_loop(settings), name="uploads opruimen")
    # Agenda-abonnementen en herinneringen: taken van de plugin "agenda" (app/plugins/catalog.py)
    tmp_cleaner = asyncio.create_task(tmpclean.loop(settings), name="tijdelijke bestanden")
    # Eerst wat bij een crash bleef liggen terug in de rij (en weg, voor tussenbestanden) en
    # previews voor oudere inhoud, dan pas de workers
    try:
        await office_convert.clean_tmp(settings)
    except Exception:  # noqa: BLE001 - dan blijven ze nog even staan
        log.exception("Tussenbestanden van een vorige keer opruimen mislukt")
    await jobs.recover(settings)
    try:
        await previews.enqueue_missing(settings)
    except Exception:  # noqa: BLE001 - zonder previews werkt de rest gewoon
        log.exception("Previews klaarzetten voor bestaande bestanden mislukt")
    try:
        await previews.enqueue_outdated(settings)
    except Exception:  # noqa: BLE001 - zie hierboven
        log.exception("Verouderde previews klaarzetten mislukt")
    try:
        await photometa.enqueue_backfill(settings)
    except Exception:  # noqa: BLE001 - zonder opnamedatums werkt de rest gewoon
        log.exception("Metadata van bestaande foto's klaarzetten mislukt")
    # Zoeken en foto's (fase 6): de backfills van de pakketten (tekst, hash, plaatsen); zonder
    # aanmelding gebeurt er niets. Een fout komt in het log, de app start gewoon
    await search_hooks.backfill(settings)
    # De voorgeladen renderprocessen voor previews; lukt het niet, dan elk een eigen proces
    await previews.start_forkserver()
    # Een Runner per rij (Keuze 14 van fase 5); het opruimwerk alleen in default
    runners = await jobs.start_runners(settings)
    await _office_start(app, settings)
    # Media (fase 5): zonder PLATFORM_MEDIA_ENABLED gebeurt hier niets (geen worker, elk
    # media-eindpunt 503 media_off)
    media_runtime.bind(app, settings)
    await media_runtime.start(app, settings)
    # De analyse (fase 6, Keuze 59): zonder PLATFORM_ANALYSE_ENABLED gebeurt hier niets (geen
    # taak, geen socket; de stand is off)
    analyse_monitor.start(settings)
    # Mediabeheer (fase 11): elke minuut een ronde; zonder Prowlarr en qBittorrent doet die niets.
    # Alleen met media aan, want de import van een download is die van media
    arr_task = (
        asyncio.create_task(arr_engine.loop(settings), name="mediabeheer")
        if settings.media_enabled
        else None
    )
    # YouTube-abonnementen: een taak van de plugin "youtube" (app/plugins/catalog.py)
    # De client-apps van GitHub naar data/apps: een taak van de plugin "apps"
    # Replicatie per bibliotheek (blobs-r1/ tot blobs-r3/ in het cluster); alleen met
    # PLATFORM_BLOB_SPLIT
    split_task = None
    if settings.blob_split:
        from app import blobsplit

        split_task = asyncio.create_task(blobsplit.loop(settings), name="blobsplit")
    # NAS-sync in twee richtingen (app/nassync.py); alleen met PLATFORM_NAS_DIR
    nas_task = None
    if settings.nas_dir is not None:
        from app import nassync

        nas_task = asyncio.create_task(nassync.loop(settings), name="nas-sync")
    # Systeemwacht (app/systeemwacht.py): een melding aan de beheerders bij een probleem van
    # /beheer (push, mail), ook zonder database. PLATFORM_ALERT_WATCH=false zet hem uit
    watch_task = None
    if settings.alert_watch:
        from app import systeemwacht

        watch_task = asyncio.create_task(systeemwacht.loop(app, settings), name="systeemwacht")
    log.info("Platform %s gestart (%s), data in %s", __version__, settings.mode, settings.data_dir)
    # Nog geen beheerder: de eenmalige setup-code in het log (installatietest 14/12)
    try:
        from app import setupcode

        await setupcode.announce(settings)
    except Exception:  # noqa: BLE001 - zonder code in het log werkt install.sh / de CLI nog
        log.exception("De setup-code klaarzetten mislukt")
    # Staat de event loop stil, dan zegt de log waarom (app/loopwatch.py; 8/12)
    watch = loopwatch.start()
    with _streams_end_on_signal(app):
        yield
    watch.stop()
    media_runtime.begin_stop(app)  # na een signaal of serve.run al gebeurd
    events.hub.close()  # wat nog openstond afronden (na een signaal al gebeurd)
    events.hub = events.Hub()  # een volgende start in hetzelfde proces (tests) kan weer
    await _office_stop(app)
    await jobs.stop_runners(runners)
    await previews.stop_forkserver()  # na de rijen: een lopende preview gebruikt hem nog
    await media_runtime.stop(app)  # na de rijen: een taak van media gebruikt de worker nog
    media_runtime.unbind()
    await analyse_monitor.stop()  # na de rijen: een taak van de rij analyse leest de stand
    cleaner.cancel()
    tmp_cleaner.cancel()
    if arr_task is not None:
        arr_task.cancel()
    if nas_task is not None:
        nas_task.cancel()
    if split_task is not None:
        split_task.cancel()
    if watch_task is not None:
        watch_task.cancel()
    await plugin_runtime.stop()
    await certs.stop()
    log.info("Platform %s gestopt", __version__)


def api_docs_on(settings: Settings | None = None) -> bool:
    """De API-documentatie (Swagger, ReDoc, openapi.json) publiek? Pentest 13/12: niet in
    productie, tenzij PLATFORM_API_DOCS=aan. app.openapi() blijft altijd werken (openapi_ts)."""
    s = settings or get_settings()
    keuze = s.api_docs.strip().lower()
    if keuze in ("aan", "on", "true", "1"):
        return True
    if keuze in ("uit", "off", "false", "0"):
        return False
    return s.environment != "production"


_DOCS = api_docs_on()
app = FastAPI(
    title="Platform API",
    version=__version__,
    openapi_url="/api/openapi.json" if _DOCS else None,
    docs_url="/api/docs" if _DOCS else None,
    redoc_url="/redoc" if _DOCS else None,
    lifespan=lifespan,
)
# De binnenste: /office/ naar de document server (alleen als office aan staat), vóór de
# catch-all van de web-app
app.add_middleware(OfficeProxy)
app.add_middleware(JsonCompression)
app.add_middleware(StreamHeaders)
app.add_middleware(ToolsBodyLimit)  # vóór multipart: te grote uploads meteen weg
app.add_middleware(OwnHosts)  # een plugin met een eigen hostnaam: daar geen API of web-app
app.add_middleware(Edge)  # de buitenste: beveiligingsheaders op elk antwoord
app.add_exception_handler(RequestValidationError, errors.invalid_input)
app.add_exception_handler(StarletteHTTPException, errors.http_error)
for _kind in errors.database_down_types():
    app.add_exception_handler(_kind, errors.database_down)
app.include_router(auth.router)
app.include_router(auth_oidc.router)
app.include_router(health.router)
app.include_router(branding.router)
app.include_router(files.router)
app.include_router(trash.router)
app.include_router(batch.router)
app.include_router(archive.router)
app.include_router(folder_tree.router)
app.include_router(uploads.router)
app.include_router(search.router)
app.include_router(shares.router)
app.include_router(groups.router)
app.include_router(public.router)
app.include_router(admin.router)
app.include_router(preview_routes.router)
app.include_router(viewer.router)
app.include_router(photos.router)
app.include_router(albums.router)
app.include_router(jobs_admin.router)
app.include_router(myshares.router)
app.include_router(live_events.router)
app.include_router(office.router)
app.include_router(office_pdf.router)
app.include_router(office_new.router)
app.include_router(office_saveas.router)
app.include_router(admin_office.router)
# Zoeken en foto's (fase 6, §3.4): zoeken via select_engine; de rest zijn stubs van Z0 die
# 501 not_built geven tot hun pakket ze vult
app.include_router(pages_words.router)
app.include_router(ocr.router)
app.include_router(geo.router)
app.include_router(photos_map.router)
app.include_router(duplicates.router)
# Gezichten (X2) vóór people: /people/faces/... komt zo nooit bij /people/{person_id}. De
# stubs van X2 en X3 zijn van Z0b (501 not_built)
app.include_router(people.router)
app.include_router(memories.router)
app.include_router(photo_prefs.router)
app.include_router(albums_rule.router)
app.include_router(admin_search.router)
# Media (fase 5, §2.0): stubs van M0 die 503 media_off geven tot hun pakket ze vult. Alles onder
# /api/v1/stream/ gaat eerst langs sessions.guard (regel 6, de dependency van elke router)
app.include_router(media_library.router)
app.include_router(media_play.router)
app.include_router(public_media.router)
app.include_router(media_progress.router)
app.include_router(media_match.router)
app.include_router(media_music.router)
app.include_router(admin_media.router)
app.include_router(admin_arr.router)
app.include_router(arr_cleanup.router)
app.include_router(admin_securitylog.router)
app.include_router(admin_links.router)
app.include_router(admin_background.router)
app.include_router(admin_nas.router)
app.include_router(media_suboffset.router)
app.include_router(media_profiles.router)
app.include_router(media_profiles.admin_router)
app.include_router(media_profiles.prefs_router)
app.include_router(media_stats.router)
app.include_router(stream.router)
app.include_router(media_subs.router)
app.include_router(stream_audio.router)
app.include_router(stream_file.router)
# Nextcloud-clients en WebDAV (app/nc/)
app.include_router(app_passwords.router)
app.include_router(notifications.router)
app.include_router(menu.router)
app.include_router(recent.router)
app.include_router(favorites.router)
app.include_router(activity.router)
app.include_router(comments.router)
app.include_router(qr.router)
app.include_router(passkeys.router)
app.include_router(tools.router)
app.include_router(plugin_routes.router)
app.include_router(plugin_routes.admin_router)

# Wat de document server aanroept, op een eigen luisteraar (Keuze 8, app/serve.py): de
# publieke poorten kennen /internal/ niet. Deelt app.state (database, blob-opslag,
# OfficeState) met de hoofd-app.
internal_app = FastAPI(title="Platform intern", openapi_url=None, docs_url=None, redoc_url=None)
internal_app.add_middleware(Edge)
internal_app.add_exception_handler(RequestValidationError, errors.invalid_input)
internal_app.add_exception_handler(StarletteHTTPException, errors.http_error)
for _kind in errors.database_down_types():
    internal_app.add_exception_handler(_kind, errors.database_down)
internal_app.include_router(office_internal.router)
internal_app.include_router(office_pdf.internal_router)
internal_app.state = app.state

ALL_METHODS = ["GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"]


@internal_app.api_route("/{path:path}", methods=ALL_METHODS, include_in_schema=False)
async def internal_unknown(path: str):
    raise errors.fail(404, "not_found", "Niet gevonden")


class Status(BaseModel):
    status: str


class Info(BaseModel):
    name: str
    version: str
    environment: str
    node: str
    mode: str


# security.txt (RFC 9116; pentest 13/12, info): waar een lek gemeld wordt. Expires is verplicht
# en hoogstens een jaar vooruit; de app rekent hem bij elk verzoek uit, dus hij verloopt nooit.
SECURITY_TXT_DAGEN = 180
# De publieke repo (beveiligingsmeldingen, Jonas 14/12): niet de dev-repo van de clients
PUBLIC_REPO = "jbogaert-labs/media"


@app.get("/.well-known/security.txt", tags=["systeem"], include_in_schema=False)
async def security_txt() -> Response:
    from datetime import UTC, datetime, timedelta

    s = get_settings()
    contact = s.security_contact.strip() or (
        f"https://github.com/{PUBLIC_REPO}/security/advisories/new"
    )
    if "@" in contact and not contact.startswith(("mailto:", "https://", "http://")):
        contact = f"mailto:{contact}"
    expires = (datetime.now(UTC) + timedelta(days=SECURITY_TXT_DAGEN)).replace(microsecond=0)
    body = (
        f"Contact: {contact}\n"
        f"Expires: {expires.isoformat().replace('+00:00', 'Z')}\n"
        "Preferred-Languages: nl, en\n"
    )
    return Response(body, media_type="text/plain; charset=utf-8")


@app.get("/health", tags=["systeem"])
async def health() -> Status:
    """Liveness: het proces draait."""
    return Status(status="ok")


class Ready(BaseModel):
    status: str
    checks: dict[str, str]


_READY_CACHE: dict[str, tuple[float, Ready]] = {}
_READY_LOCK = asyncio.Lock()
READY_TIMEOUT = 3.0


async def _ready_checks(settings: Settings) -> Ready:
    """Database en datamap, elk hoogstens READY_TIMEOUT s (storing 6/12: /health bleef 200
    terwijl de API faalde, zodat het cluster niets deed)."""
    from sqlalchemy import text as sql_text

    from app.db import get_engine

    checks: dict[str, str] = {}

    async def db() -> None:
        async with get_engine(settings).connect() as conn:
            await conn.execute(sql_text("SELECT 1"))

    try:
        await asyncio.wait_for(db(), READY_TIMEOUT)
        checks["database"] = "ok"
    except TimeoutError:
        checks["database"] = "geen antwoord"
    except Exception as exc:  # noqa: BLE001 - de reden in het antwoord, nooit een 500
        checks["database"] = type(exc).__name__

    def data() -> None:
        os.stat(settings.data_dir)
        os.listdir(settings.data_dir)

    try:
        await asyncio.wait_for(
            anyio.to_thread.run_sync(data, abandon_on_cancel=True), READY_TIMEOUT
        )
        checks["data"] = "ok"
    except TimeoutError:
        checks["data"] = "geen antwoord"
    except OSError as exc:
        checks["data"] = f"fout {exc.errno}"
    ok = all(v == "ok" for v in checks.values())
    return Ready(status="ok" if ok else "fout", checks=checks)


@app.get("/health/ready", tags=["systeem"])
async def health_ready(
    settings: Annotated[Settings, Depends(get_settings)], response: Response
) -> Ready:
    """Readiness: kan de app echt werken (database, datamap)? 503 als niet. Het cluster
    (keepalived) kijkt hiernaar: eerst het platform op deze node herstarten, daarna het VIP
    afgeven. Hoogstens één controle tegelijk, en een uitkomst geldt 2 s."""
    now = asyncio.get_running_loop().time()
    hit = _READY_CACHE.get("r")
    if hit is None or now - hit[0] > 2:
        async with _READY_LOCK:
            hit = _READY_CACHE.get("r")
            if hit is None or asyncio.get_running_loop().time() - hit[0] > 2:
                result = await _ready_checks(settings)
                hit = (asyncio.get_running_loop().time(), result)
                _READY_CACHE["r"] = hit
    if hit[1].status != "ok":
        response.status_code = 503
    return hit[1]


@app.get("/api/v1/info", tags=["systeem"])
async def info(settings: Annotated[Settings, Depends(get_settings)], response: Response) -> Info:
    # Openbaar en zonder geheimen: de tv-app (een lokale pagina op de tv, fase 11 stap 9)
    # kijkt hiermee of er op een adres een platform draait
    response.headers["Access-Control-Allow-Origin"] = "*"
    return Info(
        name=settings.app_name,
        version=__version__,
        environment=settings.environment,
        node=settings.node_name,
        mode=settings.mode,
    )


@app.get(ACME_PATH + "{token}", include_in_schema=False)
async def acme_challenge(token: str, request: Request) -> PlainTextResponse:
    """Antwoord op de HTTP-01-challenge van Let's Encrypt."""
    certs: CertManager | None = getattr(request.app.state, "certs", None)
    answer = certs.challenges.get(token) if certs else None
    if answer is None:
        raise errors.fail(404, "not_found", "Onbekende challenge")
    return PlainTextResponse(answer)


def _etag(st: os.stat_result) -> str:
    return f'W/"{st.st_mtime_ns}-{st.st_size}"'


def _etag_matches(header: str, etag: str) -> bool:
    """If-None-Match vergelijkt zwak (W/ telt niet mee); "*" past altijd."""
    wanted = etag.removeprefix("W/")
    for tag in header.split(","):
        tag = tag.strip()
        if tag == "*" or tag.removeprefix("W/") == wanted:
            return True
    return False


def _web_file(request: Request, file: Path, rel: str) -> Response:
    """Eén bestand van de web-app: voorgecomprimeerd als dat kan, met ETag en 304."""
    media_type = WEB_TYPES.get(file.suffix.lower()) or mimetypes.guess_type(file.name)[0]
    immutable = Path(rel).parts[:1] == ("assets",) or IMMUTABLE_WEB.fullmatch(rel) is not None
    csp = web_csp()
    headers = {
        "Cache-Control": IMMUTABLE if immutable else "no-cache",
        "Content-Security-Policy": csp,
    }
    original = file.stat()
    chosen, stat_result = file, original
    variants = []
    for coding, ext in ENCODINGS:
        try:
            st = file.with_name(file.name + ext).stat()
        except OSError:
            continue
        # Een variant die ouder is dan het origineel (het origineel is daarna veranderd) niet
        if st.st_mtime_ns >= original.st_mtime_ns:
            variants.append((coding, file.with_name(file.name + ext), st))
    if variants:
        headers["Vary"] = "Accept-Encoding"
        codings = accepted_codings(request.headers.get("accept-encoding", ""))
        # Bij gelijke q houdt max() de eerste: br vóór gzip
        coding, path, st = max(variants, key=lambda v: accepts(codings, v[0]))
        if accepts(codings, coding) > 0:
            chosen, stat_result = path, st
            headers["Content-Encoding"] = coding
    etag = _etag(stat_result)
    if csp != WEB_CSP and file.suffix == ".html":
        # Een andere CSP (een plugin bedt iets in) is een ander antwoord: geen 304 met de oude
        etag = f'{etag[:-1]}-{zlib.crc32(csp.encode()):08x}"'
    headers["ETag"] = etag
    if _etag_matches(request.headers.get("if-none-match", ""), etag):
        return Response(status_code=304, headers=headers)
    return FileResponse(
        chosen,
        media_type=media_type or "application/octet-stream",
        headers=headers,
        stat_result=stat_result,
    )


@app.api_route("/office", methods=ALL_METHODS, include_in_schema=False)
@app.api_route("/office/{path:path}", methods=ALL_METHODS, include_in_schema=False)
@app.api_route("/internal", methods=ALL_METHODS, include_in_schema=False)
@app.api_route("/internal/{path:path}", methods=ALL_METHODS, include_in_schema=False)
async def office_closed(path: str = ""):
    """/office/ zonder proxy (office uit, of de proxy liet het door) en /internal/ op de
    publieke poort: 404, wat de methode ook is."""
    raise errors.fail(404, "not_found", "Niet gevonden")


# De editors in de browser (/editors/<soort>/) zijn plugins (docs/plugins.md): hun routes staan in
# app/routers/editors.py en bestaan alleen als de plugin aan staat. De catch-all hieronder geeft
# voor /editors/ nooit index.html.


@app.api_route("/{path:path}", methods=["GET", "HEAD"], include_in_schema=False)
async def web_app(
    path: str, request: Request, settings: Annotated[Settings, Depends(get_settings)]
):
    """Serveert de gebouwde web-app; onbekende paden krijgen index.html (client-side routing).
    Een ontbrekend bestand onder assets/ of met een extensie geeft 404: een oud chunk na een
    nieuwe versie moet hard falen (de app herlaadt dan), niet als index.html terugkomen."""
    if path in ("api", "office", "internal", "editors") or path.startswith(
        ("api/", "office/", "internal/", "editors/")
    ):
        raise errors.fail(404, "not_found", "Niet gevonden")
    root = settings.web_dist.resolve()
    index = root / "index.html"
    if not index.exists():
        raise errors.fail(404, "web_app_missing", "Web-app niet gebouwd")
    candidate = (root / path).resolve()
    if path and candidate.is_relative_to(root) and candidate.is_file():
        return _web_file(request, candidate, path)
    if Path(path).parts[:1] == ("assets",) or Path(path).suffix or _probe(path):
        raise errors.fail(404, "not_found", "Niet gevonden")
    return _web_file(request, index, "index.html")


# Wat scanners proberen (online-test 13/12: /.env en /.git/config gaven 200 met de web-app). Er
# lekte niets, maar een echte 404 is duidelijker en scant sneller af. Geen route van de web-app
# begint zo (web/src/routes.tsx).
SCANNER_DIRS = frozenset(
    {"wp-admin", "wp-content", "wp-includes", "wordpress", "phpmyadmin", "pma", "cgi-bin",
     "vendor", "actuator", "boaform", "owa", "autodiscover", "solr", "jenkins", "hnap1"}
)  # fmt: skip


def _probe(path: str) -> bool:
    """Een verborgen bestand of map (/.env, /.git/config; /.well-known heeft eigen routes) of een
    bekend scannerpad."""
    parts = [p for p in path.split("/") if p]
    if any(p.startswith(".") and p != ".well-known" for p in parts):
        return True
    return bool(parts) and parts[0].lower() in SCANNER_DIRS
