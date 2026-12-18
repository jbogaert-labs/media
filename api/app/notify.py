"""Meldingen: het belletje bovenaan in de web-app (BACKLOG punt 7).

Wat er een melding geeft:
- share: iemand deelde een map, bestand of album met je (of met een groep waar je in zit);
- new_device: er is ingelogd op je account vanaf een apparaat dat nog niet eerder inlogde;
- quota: je opslag is voor 90 % of meer vol (hoogstens één keer per dag);
- request: je verzoek om een film of serie is goedgekeurd, afgewezen of staat klaar;
- task: een taak die jij startte (ondertitels met Whisper, upscaling) is klaar of mislukt
  (BACKLOG punt 15), met een link naar de map van het resultaat of naar /beheer/media;
- disk: voor beheerders, de datadisk van deze node is meer dan cluster.DISK_FULL % vol
  (BACKLOG punt 16; hoogstens één keer per dag), met een link naar /beheer/opslag;
- comment: iemand schreef een opmerking onder een map of bestand dat je ziet (BACKLOG punt 33),
  met een link naar die map (of de map erboven);
- mention: iemand noemde je met @Naam in een opmerking (BACKLOG punt 49), zelfde params en link
  als comment;
- reminder: een afspraak begint zo (BACKLOG punt 37, app.reminders), met een link naar /agenda;
- insight: voor beheerders, een drempel van Inzichten is overschreden of weer normaal
  (app/insights/alerts.py), met een link naar het dashboard Systeem.
- download: een torrent die jij startte staat in de bibliotheek of de map, of is mislukt
  (app/arr/torrents.py; meldingencentrum, UX 1-12), met een link naar waar hij staat;
- virus: de virusscan vond iets in een bestand (params name, virus; link naar de map), voor wie
  de scan gebruikt (de plugin virusscan roept add aan);
- backup: een reservekopie is gelukt of mislukt (params state, where, reason), voor beheerders.
- camera: beweging op een camera met "melding" aan (plugin camera; params camera, at), voor
  wie de camera mag zien, met een link naar de tijdlijn.
- camera_offline: voor beheerders, een camera (params camera, id) of de opnemer zelf (recorder)
  is al 5 minuten onbereikbaar (since, reason), of weer bereikbaar (state resolved).
- gear: een stuk uitrusting van Sport ging over zijn grens (params name, km, limit;
  app/sport/gear.py), met een link naar /sport/uitrusting;
- book: een gevolgde schrijver heeft een nieuw boek (plugin boeken; params author, title,
  count, where), voor de eigenaar van de bibliotheek, wie de schrijver toevoegde en wie een boek
  van hem in Mijn boeken heeft, met een link naar het boek of de schrijver;
- website: een gevolgde website is veranderd (plugin websites; params title, url), voor wie hem
  volgt, met een link naar de verschillen.
- scrape: de webscraper vond nieuwe (of gewijzigde) items (plugin webscraper; params name, new,
  changed), voor wie de opdracht maakte, met een link naar de resultaten. Niet bij de eerste run.
- todo: iemand wees je een taak toe in een gedeelde lijst (plugin taken; params by, title,
  list), met een link naar de taak. Een herinnering bij een taak is een gewone "reminder".
- chat: een nieuw bericht in Gesprekken (plugin gesprekken; params room, from, group, text),
  alleen voor wie nergens live verbonden is, met een link naar het gesprek.
- call: iemand belt je in Gesprekken, of je miste een oproep (params room, from, group, media,
  missed), met een link naar het gesprek.
- thuis: een herinnering van Thuis (plugins thuis-*, app/thuis/herinneringen.py; params title,
  due, stage soon/today/late, plugin), met een link naar het ding.
- weer: een weerwaarschuwing (MeteoAlarm), een eigen drempel (vorst, storm, regen, hitte), de
  ochtendsamenvatting of een advies voor Thuis (plugin weer, app/weer/meldingen.py; params state
  open/update/resolved/ochtend/advies, id = probleem-ID, level, prio, kind, title, text,
  location), met een link naar /weer.
- systeem: voor beheerders, de systeemwacht (app/systeemwacht.py) ziet een probleem van /beheer
  al een paar minuten (params state open/resolved, id, code, level down/degraded, text, text_en,
  node), met een link naar /beheer.
- test: een testmelding die je zelf stuurt (Account → Meldingen op je telefoon), om te zien of
  de pushmelding aankomt.

Een geslaagde reservekopie is helemaal stil: geen pushmelding, geen mail (quiet; bugfixronde 8/12)
en sinds testronde 13/12 ook niet meer in het belletje (cli.tell_backup gebruikt after_only).

Een melding is kind + params (geen kant-en-klare tekst): de web-app maakt er de zin van, in de
taal van de gebruiker. Zoals app.securitylog schrijft `add` in een eigen sessie met een eigen
commit, ná de commit van het verzoek, en een fout breekt het verzoek nooit. Na het schrijven
gaat er een live gebeurtenis "notification" naar de ontvangers (app.events), zodat het
belletje meteen bijwerkt. Per gebruiker blijven de nieuwste `PER_USER`, en niets ouder dan
`KEEP`.
"""

from __future__ import annotations

import asyncio
import logging
import time
import uuid
from collections.abc import Iterable
from datetime import UTC, datetime, timedelta
from typing import Any, Literal

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app import events
from app.models import Notification, SecurityEvent

log = logging.getLogger("platform.notify")

Kind = Literal[
    "share",
    "new_device",
    "quota",
    "request",
    "task",
    "disk",
    "comment",
    "reminder",
    "mention",
    "insight",
    "download",
    "virus",
    "backup",
    "camera",
    "camera_offline",
    "media_damaged",
    "meldingen_stil",
    "upscaler_gpu",
    "website",
    "scrape",
    "todo",
    "transfer",
    "thuis",
    "weer",
    "chat",
    "call",
    "gear",
    "book",
    "systeem",
    "test",
]
KINDS: tuple[str, ...] = Kind.__args__  # type: ignore[attr-defined]
KEEP = timedelta(days=90)
PER_USER = 200
PURGE_EVERY_S = 3600.0
DRAIN_S = 6.0  # drain(): hoe lang een commando wacht op pushmeldingen (ntfy: 5 s)
QUOTA_FULL = 0.9
QUOTA_AGAIN = timedelta(days=1)
_last_purge = 0.0


def quiet(kind: str, params: dict[str, Any] | None) -> bool:
    """Alleen in het belletje: geen pushmelding (ntfy) en geen mail. Een geslaagde reservekopie
    kwam soms drie keer op enkele minuten als push (bugfixronde 8/12 punt 9); een mislukte wel,
    en ntfy-media meldt "weer gelukt" alleen na een mislukte."""
    return kind == "backup" and (params or {}).get("state") != "failed"


async def add(
    session: AsyncSession,
    user_ids: Iterable[uuid.UUID],
    kind: Kind,
    params: dict[str, Any] | None = None,
    link: str | None = None,
) -> None:
    global _last_purge
    users = list(dict.fromkeys(user_ids))
    if not users:
        return
    try:
        async with AsyncSession(session.bind, expire_on_commit=False) as own:
            now = datetime.now(UTC)
            for user_id in users:
                own.add(
                    Notification(user_id=user_id, at=now, kind=kind, params=params or {}, link=link)
                )
            await own.flush()
            for user_id in users:
                await _trim(own, user_id)
            if time.monotonic() - _last_purge > PURGE_EVERY_S:
                _last_purge = time.monotonic()
                await own.execute(delete(Notification).where(Notification.at < now - KEEP))
            await own.commit()
    except Exception:  # noqa: BLE001 - een melding breekt het verzoek nooit
        log.exception("melding %s niet bewaard", kind)
        return
    events.publish(users, "notification", {"kind": kind})
    _plugins_after(session, users, kind, params or {}, link)


def after_only(
    session: AsyncSession,
    user_ids: Iterable[uuid.UUID],
    kind: Kind,
    params: dict[str, Any] | None = None,
    link: str | None = None,
) -> None:
    """Geen melding in het belletje, alleen wat plugins erna doen (bv. ntfy-media die een
    eerder gemeld probleem als opgelost meldt)."""
    users = list(dict.fromkeys(user_ids))
    if users:
        _plugins_after(session, users, kind, params or {}, link)


async def forget_kind(session: AsyncSession, kind: str, match) -> int:
    """De meldingen van deze soort waarvan de params aan `match` voldoen weg (opruimen van ruis).
    Geeft hoeveel."""
    try:
        async with AsyncSession(session.bind, expire_on_commit=False) as own:
            rows = (
                await own.execute(
                    select(Notification.id, Notification.params).where(Notification.kind == kind)
                )
            ).all()
            ids = [i for i, p in rows if match(p if isinstance(p, dict) else {})]
            for start in range(0, len(ids), 500):
                await own.execute(
                    delete(Notification).where(Notification.id.in_(ids[start : start + 500]))
                )
            await own.commit()
            return len(ids)
    except Exception:  # noqa: BLE001
        log.exception("meldingen %s opruimen mislukt", kind)
        return 0


# Wat plugins na een melding doen (haakpunt notification_added: pushmelding naar een ntfy-server,
# een mail via de relay). Op de achtergrond, zodat het verzoek niet wacht; een fout raakt alleen
# die plugin. De taken hier vasthouden, anders kan Python ze halverwege opruimen.
_after: set[asyncio.Task] = set()


def _plugins_after(
    session: AsyncSession,
    users: list[uuid.UUID],
    kind: str,
    params: dict[str, Any],
    link: str | None,
) -> None:
    from app import plugins

    state = plugins.current()
    for plugin_id, hook in plugins.hooks(state, "notification_added"):
        try:
            work = hook(state, session.bind, users, kind, params, link)
        except Exception:  # noqa: BLE001 - een plugin breekt een melding nooit
            log.exception("plugin %s: haak notification_added faalt", plugin_id)
            continue
        if work is None:
            continue

        async def run(work=work, plugin_id=plugin_id) -> None:
            try:
                await work
            except Exception:  # noqa: BLE001
                log.exception("plugin %s: na melding %s mislukt", plugin_id, kind)

        task = asyncio.get_running_loop().create_task(run())
        _after.add(task)
        task.add_done_callback(_after.discard)


async def drain() -> None:
    """Wacht (hoogstens DRAIN_S) tot wat plugins na een melding doen klaar is. Voor een commando
    (app.cli) dat daarna stopt: anders breekt asyncio.run de pushmelding halverwege af."""
    if _after:
        await asyncio.wait(list(_after), timeout=DRAIN_S)


async def _trim(session: AsyncSession, user_id: uuid.UUID) -> None:
    """Alleen de nieuwste PER_USER van deze gebruiker houden."""
    cutoff = await session.scalar(
        select(Notification.at)
        .where(Notification.user_id == user_id)
        .order_by(Notification.at.desc())
        .offset(PER_USER)
        .limit(1)
    )
    if cutoff is not None:
        await session.execute(
            delete(Notification).where(Notification.user_id == user_id, Notification.at <= cutoff)
        )


async def new_device(
    session: AsyncSession, user_id: uuid.UUID, device: str, ip: str | None
) -> None:
    """Na een geslaagde login (vóór securitylog.record van die login): een melding als dit
    apparaat (het label, bijv. "Firefox op Windows") nooit eerder inlogde. De allereerste
    login van een account geeft er geen."""
    try:
        before = await session.scalar(
            select(func.count())
            .select_from(SecurityEvent)
            .where(SecurityEvent.user_id == user_id, SecurityEvent.kind == "login_ok")
        )
        if not before:
            return
        seen = await session.scalar(
            select(func.count())
            .select_from(SecurityEvent)
            .where(
                SecurityEvent.user_id == user_id,
                SecurityEvent.kind == "login_ok",
                SecurityEvent.detail == device[:300],
            )
        )
    except Exception:  # noqa: BLE001
        log.exception("melding new_device: log niet gelezen")
        return
    if not seen:
        from app.useragent import UNKNOWN, device_parts

        # browser/os/unknown: zodat web-app, mail en push het label in hun eigen taal zetten
        # (tweetaligheid: "Onbekend apparaat" stond ook in de Engelse app)
        browser, os_ = device_parts(device)
        params = {"device": device[:300], "ip": ip, "browser": browser, "os": os_}
        if device.strip() in ("", "setup", UNKNOWN):
            params["unknown"] = True
        await add(session, [user_id], "new_device", params, "/account")


async def quota(session: AsyncSession, user_id: uuid.UUID, quota_bytes: int, left: int) -> None:
    """Bij het controleren van de ruimte (files.room_left): 90 % of meer vol, en vandaag nog
    geen melding daarover."""
    if quota_bytes <= 0 or left > quota_bytes * (1 - QUOTA_FULL):
        return
    if await _today(session, user_id, "quota"):
        return
    used = max(0.0, min(1.0, 1 - left / quota_bytes))
    await add(session, [user_id], "quota", {"percent": round(used * 100)}, "/")


async def _today(session: AsyncSession, user_id: uuid.UUID, kind: str) -> bool:
    """Kreeg user_id vandaag (de laatste QUOTA_AGAIN) al een melding van deze soort?"""
    recent = await session.scalar(
        select(func.count())
        .select_from(Notification)
        .where(
            Notification.user_id == user_id,
            Notification.kind == kind,
            Notification.at > datetime.now(UTC) - QUOTA_AGAIN,
        )
    )
    return bool(recent)


async def disk(
    session: AsyncSession, user_id: uuid.UUID, node: str, used: int, total: int, full: int
) -> None:
    """Voor een beheerder: de datadisk is meer dan full % vol, en vandaag nog geen melding."""
    if total <= 0 or used * 100 <= total * full or await _today(session, user_id, "disk"):
        return
    params = {"node": node, "percent": round(used * 100 / total)}
    await add(session, [user_id], "disk", params, "/beheer/opslag")


async def task(
    session: AsyncSession,
    user_id: uuid.UUID | None,
    name: Literal["whisper", "upscale"],
    state: Literal["done", "failed"],
    title: str,
    *,
    reason: str | None = None,
    folder_id: uuid.UUID | None = None,
) -> None:
    """Een taak van user_id is klaar of mislukt. Met folder_id gaat de link naar die map (het
    resultaat, of het origineel bij een gebruiker die /beheer niet ziet); anders naar
    /beheer/media, waar de rij staat."""
    if user_id is None:
        return
    params: dict[str, Any] = {"task": name, "state": state, "title": title}
    if reason:
        params["reason"] = reason[:200]
    link = f"/map/{folder_id}" if folder_id else "/beheer/media"
    await add(session, [user_id], "task", params, link)
