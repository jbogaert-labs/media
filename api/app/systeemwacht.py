"""Systeemwacht: een melding bij problemen in het cluster of op de server (infra/README.md, fase 1
deel 2: "alerts by email or push").

/beheer toont de systeemstatus alleen als iemand kijkt. De wacht kijkt elke ROUND_S zelf, met
dezelfde code als GET /api/v1/admin/status (cluster.cluster_status of standalone_status, plus
system_info: taken, https, office, media), en meldt een probleem aan de beheerders:

- pas als het er Settings.alert_confirm_s (standaard 3 minuten) aan één stuk is: een herstart of
  een failover van enkele seconden geeft geen melding;
- één keer "open", en één keer "opgelost" als het even lang weg is; geen melding elke minuut;
- als kind "systeem" van app.notify: het belletje, en via de haken van de plugins ntfy (push op
  je telefoon), mail (meldingen per mail) en ntfy-media (de centrale ntfy, met een vaste
  probleem-ID per code en node);
- ook als de database weg is (net dan is een melding nodig): app.notify schrijft dan niets, dus
  gaat het rechtstreeks naar de centrale ntfy (ntfy_media.post, zonder database) en naar
  Settings.alert_mail via SMTP. Die adressen krijgen elk probleem altijd rechtstreeks, ook als de
  database werkt: het is het kanaal dat niets van het platform nodig heeft.

Eén node meldt: in het cluster de eerste node (volgorde van PLATFORM_CLUSTER_NODES) waarvan de
app antwoordt. Geen databaseslot (singleton.once): dat werkt niet als de database het probleem
is. Wat open staat, staat in de tabel setting (sleutel STATE_KEY), zodat een andere node die het
overneemt niet alles opnieuw meldt; zonder database blijft het in het geheugen.

Valt alles weg (stroom, netwerk), dan meldt niets hierbinnen nog iets. Daarvoor is
Settings.alert_heartbeat_url: de meldende node doet daar elke ronde een GET (healthchecks.io,
Uptime Kuma "push"); blijft die uit, dan meldt die dienst het.
"""

from __future__ import annotations

import asyncio
import email.utils
import logging
import smtplib
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from email.message import EmailMessage
from email.utils import make_msgid
from types import SimpleNamespace
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.cluster import ClusterStatus, Notice
from app.config import Settings
from app.vertaal import english

log = logging.getLogger("platform.systeemwacht")

ROUND_S = 60.0
STATE_KEY = "systeemwacht"
LINK = "/beheer"
SMTP_TIMEOUT_S = 10.0

# Codes waarbij de dienst plat is (prioriteit 5); de rest is verstoord (4)
DOWN = frozenset(
    {"db_no_primary", "etcd_no_quorum", "app_down", "db_unreachable", "storage_not_writable"}
)

# De Engelse tekst van de codes van cluster.py en routers/admin.py (de web-app vertaalt ze op
# /beheer zelf); een andere code: vertaal.english, anders de Nederlandse tekst
EN: dict[str, str] = {
    "db_no_primary": "The database has no primary.",
    "db_no_sync": "No synchronous standby: writes wait until one is back.",
    "etcd_no_quorum": "etcd has no majority; failover is not possible.",
    "storage_no_leader": "SeaweedFS has no leading master.",
    "app_down": "The app does not answer on any node.",
    "node_down": "{node}: {parts} unreachable.",
    "disk_full": "{node}: data disk more than {percent} % full.",
    "db_unreachable": "The database is unreachable.",
    "storage_not_writable": "The storage folder is not writable.",
    "jobs_stopped": "The background jobs are not running.",
    "jobs_waiting": "The oldest background job has been waiting for {minutes} minutes.",
    "https_expiring": "The certificate expires in {days} days.",
}


def english_of(n: Notice) -> str:
    if n.code in EN:
        try:
            return EN[n.code].format(**n.params)
        except (KeyError, IndexError, ValueError):
            pass
    return english(n.text) or n.text


def key_of(n: Notice) -> str:
    """Wat één probleem is: de code, per node. Niet de andere params: "wacht al 16 minuten" en
    "17 minuten" zijn hetzelfde probleem."""
    node = n.params.get("node")
    return f"{n.code}:{node}" if node else n.code


@dataclass
class Problem:
    code: str
    node: str
    text: str
    text_en: str
    first: float  # sinds wanneer gezien (epoch)
    last: float  # wanneer laatst gezien
    open: bool = False  # gemeld als open


@dataclass(frozen=True)
class Event:
    key: str
    state: str  # open of resolved
    problem: Problem

    @property
    def level(self) -> str:
        return "down" if self.problem.code in DOWN else "degraded"

    def params(self) -> dict[str, Any]:
        p = self.problem
        out: dict[str, Any] = {
            "state": self.state,
            "id": self.key,
            "code": p.code,
            "level": self.level,
            "text": p.text,
            "text_en": p.text_en,
        }
        if p.node:
            out["node"] = p.node
        return out


class Watch:
    """De toestand van de problemen, zonder klok of netwerk (testbaar): step() krijgt de
    meldingen van één ronde en geeft wat nu gemeld moet worden."""

    def __init__(self, confirm_s: float, ignore: frozenset[str] = frozenset()) -> None:
        self.confirm_s = confirm_s
        self.ignore = ignore
        self.problems: dict[str, Problem] = {}
        # Gelijk met de tabel setting? Pas lezen als deze node (weer) meldt: daarna is wat in het
        # geheugen staat het nieuwst (ook wat zonder database gemeld werd)
        self.synced = False

    def step(self, notices: list[Notice], now: float) -> list[Event]:
        events: list[Event] = []
        seen: set[str] = set()
        for n in notices:
            if n.code in self.ignore:
                continue
            key = key_of(n)
            seen.add(key)
            p = self.problems.get(key)
            if p is None:
                p = self.problems[key] = Problem(
                    n.code, str(n.params.get("node") or ""), n.text, english_of(n), now, now
                )
            p.last, p.text, p.text_en = now, n.text, english_of(n)
            if not p.open and now - p.first >= self.confirm_s:
                p.open = True
                events.append(Event(key, "open", p))
        for key, p in list(self.problems.items()):
            if key in seen:
                continue
            if not p.open:
                del self.problems[key]  # kwam en ging binnen confirm_s: nooit gemeld
            elif now - p.last >= self.confirm_s:
                del self.problems[key]
                events.append(Event(key, "resolved", p))
        return events

    def dump(self) -> dict[str, Any]:
        return {k: asdict(p) for k, p in self.problems.items()}

    def load(self, value: Any) -> None:
        if not isinstance(value, dict):
            return
        problems: dict[str, Problem] = {}
        for k, v in value.items():
            try:
                problems[str(k)] = Problem(**v)
            except TypeError:
                continue
        self.problems = problems


# --- de status, zoals /beheer ze ziet ---------------------------------------------------------


async def current(app: Any, settings: Settings, client: httpx.AsyncClient) -> ClusterStatus:
    """De status van GET /api/v1/admin/status (zonder de tellingen). Een fout in het deel dat de
    database nodig heeft, breekt het deel van het cluster niet."""
    from app.cluster import cluster_status
    from app.db import get_engine
    from app.routers.admin import standalone_status, system_info

    engine = get_engine(settings)
    if settings.mode == "cluster":
        base = await cluster_status(
            client,
            settings.nodes(),
            settings.cluster_edge_port,
            settings.cluster_api_port,
            settings.cluster_app_one_node,
        )
    else:
        async with AsyncSession(engine) as session:
            base = await standalone_status(session, settings)
    try:
        async with AsyncSession(engine) as session:
            request = SimpleNamespace(app=app, headers={})
            _, extra = await system_info(request, session, settings)  # type: ignore[arg-type]
    except Exception:  # noqa: BLE001 - database weg: dat zegt het deel hierboven al
        log.debug("systeeminfo niet gelezen", exc_info=True)
        extra = []
    base.notices = [*base.notices, *extra]
    return base


def reporter(settings: Settings, status: ClusterStatus) -> bool:
    """Meldt deze node? In het cluster: de eerste node waarvan de app antwoordt (of, als geen
    enkele antwoordt, de eerste node). Standalone: altijd."""
    if settings.mode != "cluster":
        return True
    first = next((n.name for n in status.nodes if n.checks.get("api")), None)
    if first is None:
        nodes = settings.nodes()
        first = nodes[0][0] if nodes else settings.node_name
    return first == settings.node_name


# --- melden ------------------------------------------------------------------------------------


async def _admins(settings: Settings) -> list:
    from app.db import get_engine
    from app.models import User

    async with AsyncSession(get_engine(settings)) as session:
        rows = await session.scalars(
            select(User.id).where(User.role == "admin", User.disabled_at.is_(None))
        )
        return list(rows)


async def _notify(settings: Settings, admins: list, events: list[Event]) -> None:
    from app import notify
    from app.db import get_engine

    async with AsyncSession(get_engine(settings)) as session:
        for e in events:
            await notify.add(session, admins, "systeem", e.params(), LINK)


async def _ntfy_direct(events: list[Event]) -> None:
    """Zonder database: rechtstreeks naar de centrale ntfy (als die ingesteld is)."""
    from app import ntfy_media, plugins

    state = plugins.current()
    cfg = ntfy_media.config(state)
    if not cfg.on or not plugins.is_on(state, ntfy_media.PLUGIN):
        return
    for e in events:
        msg = ntfy_media.message_of("systeem", e.params(), LINK)
        if msg is None:
            continue
        if e.state == "resolved":
            msg.priority, msg.tags = 1, ["opgelost", *msg.tags]
        ok, why = await ntfy_media.post(cfg, msg)
        if not ok:
            log.warning("systeemwacht: ntfy niet bereikt (%s)", why)


def smtp_of(settings: Settings) -> tuple[str, int] | None:
    raw = settings.alert_smtp.strip()
    if raw:
        host, _, port = raw.rpartition(":") if ":" in raw else (raw, "", "25")
        try:
            return host.strip("[]"), int(port)
        except ValueError:
            return raw, 25
    from app import mail, plugins

    return mail.relay_of(plugins.current())


def mail_of(settings: Settings, events: list[Event], base: str = "") -> EmailMessage | None:
    """Eén mail met alles van deze ronde, in het Nederlands en het Engels."""
    to = [a.strip() for a in settings.alert_mail.split(",") if "@" in a]
    if not to or not events:
        return None
    worst = "down" if any(e.level == "down" and e.state == "open" for e in events) else ""
    opened = [e for e in events if e.state == "open"]
    if opened:
        subject = f"Platform: {opened[0].problem.text}"
        if len(opened) > 1:
            subject += f" (+{len(opened) - 1})"
    else:
        subject = f"Platform: opgelost: {events[0].problem.text}"
    lines = [f"Node {settings.node_name}, {datetime.now(UTC):%Y-%m-%d %H:%M} UTC", ""]
    for e in events:
        mark = (
            "OPGELOST" if e.state == "resolved" else ("PLAT" if e.level == "down" else "PROBLEEM")
        )
        lines.append(f"[{mark}] {e.problem.text}")
    lines += ["", "--", ""]
    for e in events:
        mark = "RESOLVED" if e.state == "resolved" else ("DOWN" if e.level == "down" else "PROBLEM")
        lines.append(f"[{mark}] {e.problem.text_en}")
    if base:
        lines += ["", base + LINK]
    msg = EmailMessage()
    msg["From"] = settings.alert_mail_from.strip() or f"platform@{settings.node_name}"
    msg["To"] = ", ".join(to)
    msg["Subject"] = " ".join(subject.splitlines())[:180]
    msg["Date"] = email.utils.format_datetime(datetime.now(UTC))
    msg["Message-ID"] = make_msgid()
    if worst:
        msg["X-Priority"] = "1"
    msg.set_content("\n".join(lines) + "\n")
    return msg


def _send_mail(relay: tuple[str, int], msg: EmailMessage) -> None:
    with smtplib.SMTP(relay[0], relay[1], timeout=SMTP_TIMEOUT_S) as server:
        server.send_message(msg)


async def _mail_direct(settings: Settings, events: list[Event]) -> None:
    from app import ntfy_media, plugins

    base = ntfy_media.config(plugins.current()).base
    msg = mail_of(settings, events, base)
    relay = smtp_of(settings)
    if msg is None:
        return
    if relay is None:
        log.warning("systeemwacht: PLATFORM_ALERT_MAIL zonder relay (PLATFORM_ALERT_SMTP)")
        return
    try:
        await asyncio.to_thread(_send_mail, relay, msg)
    except (OSError, smtplib.SMTPException) as exc:
        log.warning("systeemwacht: mail niet verstuurd (%s)", exc)


async def deliver(settings: Settings, events: list[Event]) -> str:
    """Meld deze gebeurtenissen; geeft langs welke weg ("app" of "direct")."""
    via = "app"
    try:
        admins = await _admins(settings)
    except Exception:  # noqa: BLE001 - database weg
        admins, via = [], "direct"
    if via == "app":
        await _notify(settings, admins, events)
        if not admins:
            via = "direct"  # nog geen beheerder: dan toch de centrale ntfy
    if via == "direct":
        await _ntfy_direct(events)
    await _mail_direct(settings, events)
    return via


# --- de lus ------------------------------------------------------------------------------------


async def _load(settings: Settings, watch: Watch) -> None:
    from app.db import get_engine
    from app.models import Setting

    async with AsyncSession(get_engine(settings)) as session:
        row = await session.get(Setting, STATE_KEY)
    if row is not None:
        watch.load(row.value)


async def _save(settings: Settings, watch: Watch) -> None:
    from app.db import get_engine
    from app.models import Setting

    async with AsyncSession(get_engine(settings)) as session:
        row = await session.get(Setting, STATE_KEY)
        if row is None:
            session.add(Setting(key=STATE_KEY, value=watch.dump()))
        else:
            row.value = watch.dump()
        await session.commit()


async def heartbeat(client: httpx.AsyncClient, url: str) -> None:
    try:
        await client.get(url, timeout=10)
    except httpx.HTTPError as exc:
        log.warning("systeemwacht: heartbeat niet bereikt (%s)", type(exc).__name__)


async def round_once(
    app: Any, settings: Settings, watch: Watch, client: httpx.AsyncClient, now: float
) -> list[Event]:
    status = await current(app, settings, client)
    if not reporter(settings, status):
        watch.synced = False
        return []
    if not watch.synced:
        try:  # wat een andere node al meldde; zonder database: wat dit proces weet
            await _load(settings, watch)
        except Exception:  # noqa: BLE001
            pass
        watch.synced = True
    events = watch.step(status.notices, now)
    if events:
        via = await deliver(settings, events)
        log.info(
            "systeemwacht: %s gemeld (%s)",
            ", ".join(f"{e.key} {e.state}" for e in events),
            via,
        )
    try:
        await _save(settings, watch)
    except Exception:  # noqa: BLE001
        pass
    if settings.alert_heartbeat_url:
        await heartbeat(client, settings.alert_heartbeat_url)
    return events


async def loop(app: Any, settings: Settings) -> None:
    ignore = frozenset(c.strip() for c in settings.alert_ignore.split(",") if c.strip())
    watch = Watch(settings.alert_confirm_s, ignore)
    await asyncio.sleep(ROUND_S)  # eerst opstarten; een herstart is geen probleem
    async with httpx.AsyncClient() as client:
        while True:
            try:
                await round_once(app, settings, watch, client, datetime.now(UTC).timestamp())
            except asyncio.CancelledError:
                raise
            except Exception:  # noqa: BLE001 - de wacht stopt nooit
                log.exception("systeemwacht: ronde mislukt")
            await asyncio.sleep(ROUND_S)
