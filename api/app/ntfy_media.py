"""Meldingen naar de centrale ntfy (plugin `ntfy-media`, docs/ntfy-media.md).

Volgens de handleiding van 8/12/2026 ("ntfy-integratie voor alle projecten"): de ntfy-server van
het Mailrelay-cluster (ClusterForge), één topic voor het hele platform (`media`), een eigen
token per app dat alleen mag schrijven. ClusterForge zet NTFY_URL, NTFY_TOKEN en NTFY_TOPIC in
de omgeving; in Beheer → Plugins kan je ze overschrijven. Geen URL of token = uit (de haak geeft
dan None en kost niets).

Alleen meldingen over het platform zelf, nooit iets persoonlijks (meldingen staan 72 uur in de
cache van ntfy en gaan via de gsm):

- disk: een datadisk is bijna vol (high), per node;
- backup: een reservekopie mislukte (high); gelukt alleen als ze eerder mislukte ("opgelost");
- insight: een drempel van Inzichten (high), en "weer normaal" (default) als hij eerder afging;
- virus: de virusscan vond iets (high), zonder bestandsnaam;
- camera_offline: een camera of de camera-opnemer is al 5 minuten onbereikbaar (high), en "weer
  bereikbaar" (default) als dat eerder gemeld is (bugfixronde 8/12 punt 11);
- media_damaged: bestanden missen stukken in de opslag (high, zonder namen), en "opgelost" als
  er geen meer zijn (bugfixronde 1 van 8/12, app/media/integrity.py);
- systeem: de systeemwacht (app/systeemwacht.py) zag een probleem van /beheer al een paar minuten
  (5 als de dienst plat is, anders 4), en "opgelost" als het weg is;
- update: het platform draait een nieuwe commit (info), één keer per commit.

Centraal meldingsysteem (Jonas 8/12, docs/meldingen.md): elke melding met een sleutel krijgt een
vaste probleem-ID (ntfy sequence_id `media-<sleutel>`), een "opgelost" gaat met dezelfde ID, tag
`opgelost` en prioriteit 1, en altijd (ook onder de minimale prioriteit). Vaste prioriteiten:
5 = dienst plat/dataverlies, 4 = verstoord/back-up mislukt (back-up, camera, virus, disk),
3 = waarschuwing (drempel van Inzichten), 2 = info (update; standaard niet gestuurd, dat meldt
ClusterForge), 1 = gelukt/ruis.

Geen ruis: hetzelfde probleem hoogstens één keer per uur (DEDUP_S). Wat niet aankwam (ntfy plat)
gaat in een kleine wachtrij en de taak probeert het elke minuut opnieuw; nooit faalt er een
verzoek of taak op een melding (timeout 5 s).
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import os
import re
import time
from dataclasses import dataclass, field, replace
from datetime import datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings, get_settings
from app.vertaal import english

log = logging.getLogger("platform.ntfy_media")

PLUGIN = "ntfy-media"
# Geen standaardadres (publieke release, 13/12): plugin-optie of NTFY_URL, anders uit
DEFAULT_URL = ""
DEFAULT_TOPIC = "media"
TIMEOUT_S = 5.0
DEDUP_S = 3600.0
RETRY_S = 60.0
QUEUE_MAX = 20
STATE_KEY = "ntfy_media"  # setting: {"firing": [sleutels], "commit": "..."}


@dataclass
class Message:
    title: str
    body: str
    priority: int = 3
    tags: list[str] = field(default_factory=list)
    link: str = "/beheer"
    key: str = ""  # om te ontdubbelen; leeg = altijd sturen
    # Ontdubbelen op iets anders dan de probleem-ID (weer: de ID + de kleur, zodat een
    # kleurwissel binnen het uur toch als update gaat); leeg = key
    dedup: str = ""


@dataclass(frozen=True)
class Config:
    url: str
    token: str
    topic: str
    min_priority: int
    base: str  # het adres van het platform, voor de Click-link

    @property
    def on(self) -> bool:
        return bool(self.url and self.token)

    @property
    def source(self) -> str:
        return "env" if os.environ.get("NTFY_TOKEN") else "plugin"


def config(state: dict[str, dict[str, Any]]) -> Config:
    """Plugin-instellingen gaan voor; leeg = de omgeving (ClusterForge). NTFY_URL valt terug op
    het VIP van het Mailrelay-cluster, maar zonder token staat het uit."""
    from app import plugins

    opts = plugins.options_of(state, PLUGIN)

    def pick(key: str, env: str, default: str = "") -> str:
        return str(opts.get(key) or "").strip() or os.environ.get(env, "").strip() or default

    try:
        level = int(opts.get("min_priority") or 3)
    except (TypeError, ValueError):
        level = 3
    return Config(
        url=pick("url", "NTFY_URL", DEFAULT_URL).rstrip("/"),
        token=pick("token", "NTFY_TOKEN"),
        topic=pick("topic", "NTFY_TOPIC", DEFAULT_TOPIC),
        min_priority=min(5, max(1, level)),
        base=pick("platform_url", "PLATFORM_PUBLIC_URL").rstrip("/"),
    )


# --- taal (tweetaligheid, webcheck 14/12 ronde 2) ---
# De berichten gaan naar het kanaal van de beheerder, niet naar één gebruiker: in de standaardtaal
# van de installatie (Beheer → Huisstijl → Standaardtaal, anders PLATFORM_DEFAULT_LOCALE). De taak
# van de plugin leest die elke minuut (refresh_lang); message_of is zonder database.
_LANG = ["nl"]


def _t(nl: str, en: str) -> str:
    return en if _LANG[0] == "en" else nl


async def refresh_lang(bind) -> str:
    from app.models import Setting

    env = (get_settings().default_locale or "").lower()
    async with AsyncSession(bind) as session:
        row = await session.get(Setting, "branding")
    own = row.value.get("locale") if row is not None and isinstance(row.value, dict) else None
    _LANG[0] = "en" if (own or env) == "en" else "nl"
    return _LANG[0]


# --- van een melding (app/notify.py) naar een bericht ---


def message_of(kind: str, params: dict[str, Any], link: str | None) -> Message | None:
    """Het bericht voor deze melding, of None (persoonlijk of niet voor de beheerder)."""
    if kind == "disk":
        node = str(params.get("node") or "")
        pct = params.get("percent", "?")
        return Message(
            _t("Media: datadisk bijna vol", "Media: data disk almost full"),
            _t(
                f"De datadisk van {node or 'een node'} staat op {pct} %. "
                "Opruimen of extra schijf nodig.",
                f"The data disk of {node or 'a node'} is at {pct} %. Clean up or add a disk.",
            ),
            4,
            ["warning", "floppy_disk"],
            link or "/beheer/opslag",
            f"disk:{node}",
        )
    if kind == "backup":
        if params.get("state") == "failed":
            return Message(
                _t("Media: reservekopie mislukt", "Media: backup failed"),
                _t(
                    "De reservekopie van het platform is mislukt. Bekijk Beheer → Opslag.",
                    "The platform backup failed. See Admin → Storage.",
                ),
                4,
                ["warning", "package"],
                link or "/beheer/opslag",
                "backup",
            )
        return Message(
            _t("Media: reservekopie weer gelukt", "Media: backup works again"),
            _t("De reservekopie is weer gelukt.", "The backup succeeded again."),
            3,
            ["white_check_mark", "package"],
            "/beheer/opslag",
            "backup",
        )
    if kind == "insight":
        name = str(params.get("name") or _t("drempel", "threshold"))
        node = str(params.get("node") or "")
        where = _t(f" op {node}", f" on {node}") if node else ""
        value = str(params.get("value") or "")
        key = f"insight:{name}:{node}"
        if params.get("state") == "resolved":
            return Message(
                _t(f"Media: {name} weer normaal", f"Media: {name} back to normal"),
                _t(
                    f"{name}{where} is weer normaal ({value}).",
                    f"{name}{where} is back to normal ({value}).",
                ),
                3,
                ["white_check_mark"],
                link or "/inzichten",
                key,
            )
        return Message(
            f"Media: {name}",
            _t(
                f"Drempel overschreden: {name}{where} ({value}).",
                f"Threshold exceeded: {name}{where} ({value}).",
            ),
            3,
            ["warning", "chart_with_upwards_trend"],
            link or "/inzichten",
            key,
        )
    if kind == "camera_offline":
        recorder = bool(params.get("recorder"))
        cam = f"camera {params.get('camera') or '?'}"
        what = _t("de camera-opnemer", "the camera recorder") if recorder else cam
        key = "camera:" + ("opnemer" if recorder else str(params.get("id") or params.get("camera")))
        if params.get("state") == "resolved":
            return Message(
                _t(f"Media: {what} weer bereikbaar", f"Media: {what} reachable again"),
                _t(
                    f"{what[0].upper()}{what[1:]} is weer bereikbaar.",
                    f"{what[0].upper()}{what[1:]} is reachable again.",
                ),
                3,
                ["white_check_mark", "video_camera"],
                link or "/camera",
                key,
            )
        since = str(params.get("since") or "")
        with contextlib.suppress(ValueError):
            since = datetime.fromisoformat(since).strftime("%d/%m %H:%M")
        why = str(params.get("reason") or "")
        reason = f" ({_t(why, english(why) or why)})" if why else ""
        return Message(
            _t(f"Media: {what} onbereikbaar", f"Media: {what} unreachable"),
            _t(
                f"Geen verbinding met {what} sinds {since}{reason}.",
                f"No connection with {what} since {since}{reason}.",
            ),
            4,
            ["warning", "video_camera"],
            link or "/camera",
            key,
        )
    if kind == "virus":
        virus = str(params.get("virus") or _t("een virus", "a virus"))[:80]
        return Message(
            _t("Media: virus gevonden", "Media: virus found"),
            _t(
                f"De virusscan vond {virus} in een geüpload bestand.",
                f"The virus scan found {virus} in an uploaded file.",
            ),
            4,
            ["rotating_light"],
            "/beheer/plugins",
            f"virus:{virus}",
        )
    if kind == "media_damaged":
        # Bugfixronde 1 van 8/12 (app/media/integrity.py): zonder namen (ntfy gaat via de gsm)
        key = "beschadigd"
        if params.get("state") == "resolved":
            return Message(
                _t("Media: geen beschadigde bestanden meer", "Media: no more damaged files"),
                _t(
                    "Er zijn geen beschadigde bestanden meer in media.",
                    "There are no more damaged files in media.",
                ),
                3,
                ["white_check_mark", "floppy_disk"],
                link or "/beheer/media",
                key,
            )
        count = int(params.get("count") or 0)
        tail = {
            "started": _t(" Opnieuw downloaden is gestart.", " Downloading again has started."),
            "paused": _t(
                " Automatisch herstel staat op pauze (te veel tegelijk): kijk of de opslag"
                " in orde is en herstel ze in Beheer → Media.",
                " Automatic repair is paused (too many at once): check that the storage is"
                " fine and repair them in Admin → Media.",
            ),
        }.get(str(params.get("auto") or ""), "")
        return Message(
            _t("Media: beschadigde bestanden", "Media: damaged files"),
            _t(
                f"{count} bestand(en) in media missen stukken in de opslag.{tail}",
                f"{count} file(s) in media are missing parts in storage.{tail}",
            ),
            4,
            ["warning", "floppy_disk"],
            link or "/beheer/media",
            key,
            dedup=f"{key}:{count}",
        )
    if kind == "weer":
        return _weer(params, link)
    if kind == "systeem":
        return _systeem(params, link)
    return None


def _systeem(params: dict[str, Any], link: str | None) -> Message:
    """Systeemwacht (app/systeemwacht.py): een probleem van /beheer (5 = plat, 4 = verstoord), en
    "opgelost" met dezelfde probleem-ID."""
    text = str(params.get("text") or params.get("code") or "?")
    text_en = str(params.get("text_en") or text)
    key = "systeem:" + str(params.get("id") or params.get("code") or "")
    if params.get("state") == "resolved":
        return Message(
            _t("Media: systeem weer in orde", "Media: system back to normal"),
            _t(f"Opgelost: {text}", f"Resolved: {text_en}"),
            3,
            ["white_check_mark", "computer"],
            link or "/beheer",
            key,
        )
    down = params.get("level") == "down"
    return Message(
        _t("Media: platform plat", "Media: platform down")
        if down
        else _t("Media: systeemprobleem", "Media: system problem"),
        _t(text, text_en),
        5 if down else 4,
        ["rotating_light" if down else "warning", "computer"],
        link or "/beheer",
        key,
    )


WEER_TAGS = {5: ["rotating_light"], 4: ["warning"], 3: ["warning"]}


def _weer(params: dict[str, Any], link: str | None) -> Message | None:
    """Plugin weer (app/weer/meldingen.py): waarschuwingen en eigen drempels met hun vaste
    probleem-ID; de ochtendsamenvatting en adviezen voor Thuis zijn persoonlijk (niet naar ntfy)."""
    state = params.get("state")
    pid = str(params.get("id") or "")
    if state not in ("open", "update", "resolved") or not pid:
        return None
    en = _LANG[0] == "en" and bool(params.get("title_en"))
    title = str((params.get("title_en") if en else params.get("title")) or _t("Weer", "Weather"))
    title = title[:120]
    try:
        prio = min(5, max(1, int(params.get("prio") or 3)))
    except (TypeError, ValueError):
        prio = 3
    if state == "resolved":
        # De tag "opgelost" is de afspraak (docs/meldingen.md); de titel mag in het Engels
        return Message(
            _t(f"Opgelost: {title}", f"Resolved: {title}"),
            _t("Voorbij.", "Over."),
            1,
            ["opgelost"],
            link or "/weer",
            pid,
        )
    return Message(
        title,
        str((params.get("text_en") if en else params.get("text")) or title)[:500],
        prio,
        [*WEER_TAGS.get(prio, ["warning"]), "cloud"],
        link or "/weer",
        pid,
        dedup=f"{pid}:{params.get('level') or ''}",
    )


def resolves(kind: str, params: dict[str, Any]) -> bool:
    """Of dit een "opgelost"-bericht is (alleen sturen als het probleem eerder gemeld is)."""
    return (kind == "backup" and params.get("state") != "failed") or (
        kind in ("insight", "camera_offline", "weer", "media_damaged", "systeem")
        and params.get("state") == "resolved"
    )


# --- sturen, ontdubbelen, wachtrij ---

_sent: dict[str, float] = {}  # sleutel → monotonic van de laatste keer
_queue: list[tuple[Config, Message]] = []
_locks: dict[int, asyncio.Lock] = {}


def _lock() -> asyncio.Lock:
    """Eén slot per event loop (een commando draait elk zijn eigen asyncio.run)."""
    loop = asyncio.get_running_loop()
    return _locks.setdefault(id(loop), asyncio.Lock())


async def post(cfg: Config, msg: Message) -> tuple[bool, str]:
    """Eén bericht naar ntfy. (gelukt, uitleg); nooit een uitzondering."""
    import httpx

    payload: dict[str, Any] = {
        "topic": cfg.topic,
        "title": msg.title,
        "message": msg.body,
        "priority": msg.priority,
        "tags": msg.tags,
    }
    if msg.key:
        # De vaste probleem-ID (centraal meldingsysteem 8/12): een update of "Opgelost" met
        # dezelfde ID vervangt de melding in de ntfy-app en sluit het probleem in het
        # Meldingscentrum (plugin meldingen)
        payload["sequence_id"] = sequence_id(msg.key)
    if cfg.base:
        payload["click"] = cfg.base + (msg.link if msg.link.startswith("/") else "/" + msg.link)
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT_S) as client:
            # JSON naar de wortel van de server: dan mogen titel en tekst gewoon UTF-8 zijn
            r = await client.post(
                cfg.url + "/", json=payload, headers={"Authorization": f"Bearer {cfg.token}"}
            )
    except Exception as exc:  # noqa: BLE001 - ntfy plat: de app werkt gewoon verder
        return False, type(exc).__name__
    if r.status_code >= 400:
        return False, f"HTTP {r.status_code}"
    return True, "ok"


async def _state(bind) -> dict[str, Any]:
    from app.models import Setting

    async with AsyncSession(bind) as session:
        row = await session.get(Setting, STATE_KEY)
        return dict(row.value) if row and isinstance(row.value, dict) else {}


async def _save_state(bind, value: dict[str, Any]) -> None:
    from app.models import Setting

    async with AsyncSession(bind) as session:
        row = await session.get(Setting, STATE_KEY)
        if row is None:
            session.add(Setting(key=STATE_KEY, value=value))
        else:
            row.value = value
        await session.commit()


async def deliver(cfg: Config, bind, msg: Message, *, resolved: bool = False) -> bool:
    """Ontdubbelen en sturen; wat niet aankwam, gaat in de wachtrij."""
    async with _lock():
        state = await _state(bind)
        firing = set(state.get("firing") or [])
        if msg.key:
            if resolved:
                if msg.key not in firing:
                    return False  # nooit gemeld: geen "opgelost"
                firing.discard(msg.key)
                _sent.pop(msg.key, None)
                for seen in [k for k in _sent if k.startswith(msg.key + ":")]:
                    _sent.pop(seen, None)
            else:
                seen = msg.dedup or msg.key
                last = _sent.get(seen)
                if last is not None and time.monotonic() - last < DEDUP_S:
                    return False
                _sent[seen] = time.monotonic()
                firing.add(msg.key)
            if firing != set(state.get("firing") or []):
                state["firing"] = sorted(firing)[-200:]
                await _save_state(bind, state)
    if resolved:
        # Opgelost = prioriteit 1 (gelukt/ruis) met de tag opgelost, en altijd sturen: anders
        # blijft het probleem open in het Meldingscentrum
        tags = ["opgelost", *(t for t in msg.tags if t not in ("opgelost", "white_check_mark"))]
        msg = replace(msg, priority=1, tags=tags)
    elif msg.priority < cfg.min_priority:
        return False
    ok, why = await post(cfg, msg)
    if not ok:
        log.warning("ntfy: %s niet verstuurd (%s), later opnieuw", msg.title, why)
        _queue.append((cfg, msg))
        del _queue[:-QUEUE_MAX]
    return ok


def sequence_id(key: str) -> str:
    """De probleem-ID voor ntfy (X-Sequence-ID): media-<sleutel> (letters, cijfers, - en _)."""
    return ("media-" + re.sub(r"[^A-Za-z0-9_-]+", "-", key).strip("-"))[:64]


def forward(state, bind, users, kind: str, params: dict[str, Any], link: str | None):
    """Haak notification_added. Zonder URL of token, of een melding die niet voor ntfy is: None."""
    cfg = config(state)
    if not cfg.on:
        return None
    msg = message_of(kind, params, link)
    if msg is None:
        return None
    return deliver(cfg, bind, msg, resolved=resolves(kind, params))


async def retry() -> int:
    """De wachtrij opnieuw proberen; het aantal dat nu aankwam."""
    done = 0
    while _queue:
        cfg, msg = _queue[0]
        ok, _ = await post(cfg, msg)
        if not ok:
            break
        _queue.pop(0)
        done += 1
    return done


async def announce_update(settings: Settings, cfg: Config, bind) -> bool:
    """Eén keer per commit: "platform bijgewerkt" (default). De eerste node die het ziet, stuurt."""
    commit = (settings.commit or "").strip()
    if not commit or not cfg.on:
        return False
    async with _lock():
        state = await _state(bind)
        if state.get("commit") == commit:
            return False
        first = "commit" not in state
        state["commit"] = commit
        await _save_state(bind, state)
    if first:
        return False  # de eerste keer met deze plugin: niets te melden
    msg = Message(
        _t("Media: platform bijgewerkt", "Media: platform updated"),
        _t(
            f"Het platform draait nu commit {commit[:12]}.",
            f"The platform now runs commit {commit[:12]}.",
        ),
        2,
        ["arrows_counterclockwise"],
        "/beheer",
    )
    return await deliver(cfg, bind, msg)


async def loop(settings: Settings) -> None:
    """De taak van de plugin: na de start de update melden, daarna elke minuut de wachtrij."""
    from app import plugins
    from app.db import get_engine

    bind = get_engine(settings)
    with contextlib.suppress(Exception):
        await refresh_lang(bind)
    try:
        await announce_update(settings, config(plugins.current()), bind)
    except Exception:  # noqa: BLE001
        log.exception("ntfy: update melden mislukt")
    while True:
        await asyncio.sleep(RETRY_S)
        with contextlib.suppress(Exception):
            await refresh_lang(bind)
        try:
            await retry()
        except Exception:  # noqa: BLE001
            log.exception("ntfy: wachtrij mislukt")


def test_message() -> Message:
    return Message(
        _t("Media: testmelding", "Media: test notification"),
        _t(
            "Dit is een testmelding van het media-platform. Komt ze aan, dan werkt ntfy.",
            "This is a test notification from the media platform. If it arrives, ntfy works.",
        ),
        3,
        ["white_check_mark"],
        "/beheer/plugins",
    )
