"""De tekst van een melding (app/notify.py) aan de kant van de server, zoals de web-app ze maakt
(web/src/notify/api.ts), in het Nederlands of Engels. Voor wat een melding buiten de web-app
brengt: de plugins ntfy (pushmelding) en mail (meldingen per mail via de relay).
"""

from __future__ import annotations

import re
from datetime import UTC, datetime
from typing import Any

from app.vertaal import english

_TEXT: dict[str, dict[str, str]] = {
    "nl": {
        "title": "Platform",
        "share": "{by} deelde “{name}” met je",
        "new_device": "Nieuwe aanmelding op je account vanaf {device}. Was jij dat niet? "
        "Wijzig je wachtwoord.",
        "quota": "Je opslag is voor {percent}% vol",
        "request.approved": "Je verzoek “{title}” is goedgekeurd",
        "request.declined": "Je verzoek “{title}” is afgewezen",
        "request.available": "“{title}” staat klaar om te kijken",
        "disk": "De datadisk van {node} is voor {percent}% vol",
        "task.whisper": "Ondertitels",
        "task.upscale": "Upscaling",
        "task.camera": "Camera-clip",
        "task.done": "{what} klaar: “{title}”",
        "task.failed": "{what} mislukt: “{title}”",
        "comment": "{by} schreef bij “{name}”: {text}",
        "mention": "{by} noemde je bij “{name}”: {text}",
        "insight.firing": "Inzichten: {name}{node} ({value})",
        "insight.resolved": "Inzichten: {name}{node} is weer normaal ({value})",
        "insight.on": " op {node}",
        "reminder": "Herinnering: {title}, {when} ({calendar})",
        "download.done": "Download klaar: {release} staat in {where}",
        "download.failed": "Download mislukt: {release}",
        "virus": "Virusscan: in “{name}” zit {virus}",
        "backup.done": "Reservekopie gelukt ({where})",
        "backup.database": "Reservekopie van de database gelukt",
        "backup.plain": "Reservekopie gelukt",
        "backup.failed": "Reservekopie mislukt",
        "camera": "Beweging op camera {camera}",
        "camera_offline": "Camera {camera} onbereikbaar sinds {since}",
        "camera_offline.resolved": "Camera {camera} is weer bereikbaar",
        "camera_offline.recorder": "De camera-opnemer is onbereikbaar sinds {since}",
        "camera_offline.recorder.resolved": "De camera-opnemer is weer bereikbaar",
        "media_damaged": "Beschadigde bestanden in media: {count} (nieuw: {names})",
        "media_damaged.started": "; opnieuw downloaden is gestart",
        "media_damaged.paused": "; automatisch herstel staat op pauze (te veel tegelijk)",
        "media_damaged.resolved": "Geen beschadigde bestanden meer in media",
        "meldingen_stil": "Meldingscentrum: al {uren} uur niets ontvangen van {kanaal}",
        "upscaler_gpu": "AI-upscaling wacht: geen bruikbare GPU ({reason}). Er wordt niets "
        "opgepakt tot de GPU werkt.",
        "website": "Website veranderd: {title}",
        "gear": "Uitrusting “{name}” staat op {km} km (grens {limit} km): tijd om te vervangen?",
        "book": "Nieuw boek van {author}: “{title}”",
        "book.more": "{count} nieuwe boeken van {author}, o.a. “{title}”",
        "scrape": "Webscraper “{name}”: {new} nieuw",
        "scrape.changed": "Webscraper “{name}”: {new} nieuw, {changed} gewijzigd",
        "todo": "{by} wees je een taak toe: “{title}” ({list})",
        "transfer.download": "Overdracht “{title}”: {name} gedownload",
        "transfer.upload": "Overdracht “{title}”: {name} ontvangen",
        "transfer.expiring": "Overdracht “{title}” verloopt binnen een dag",
        "transfer.ended": "Overdracht “{title}” is afgelopen (op of verlopen)",
        "thuis.today": "Vandaag: {title}",
        "thuis.soon": "{title} op {due}",
        "thuis.late": "Te laat: {title} (sinds {due})",
        "chat": "{from}: {text}",
        "chat.group": "{from} in {group}: {text}",
        "call.audio": "{from} belt je",
        "call.video": "{from} belt je met video",
        "call.group": "{from} belt in {group}",
        "call.missed": "Gemiste oproep van {from}",
        "test": "Testmelding: je meldingen komen aan",
        "weer.open": "{title}: {text}",
        "weer.resolved": "Voorbij: {title}",
        "systeem.open": "Systeem: {text}",
        "systeem.down": "Platform plat: {text}",
        "systeem.resolved": "Systeem weer in orde: {text}",
        "device.on": "{browser} op {os}",
        "device.unknown": "een onbekend apparaat",
        "unknown": "Melding",
    },
    "en": {
        "title": "Platform",
        "share": "{by} shared “{name}” with you",
        "new_device": "New sign-in to your account from {device}. Wasn't you? Change your "
        "password.",
        "quota": "Your storage is {percent}% full",
        "request.approved": "Your request “{title}” was approved",
        "request.declined": "Your request “{title}” was declined",
        "request.available": "“{title}” is ready to watch",
        "disk": "The data disk of {node} is {percent}% full",
        "task.whisper": "Subtitles",
        "task.upscale": "Upscaling",
        "task.camera": "Camera clip",
        "task.done": "{what} done: “{title}”",
        "task.failed": "{what} failed: “{title}”",
        "comment": "{by} commented on “{name}”: {text}",
        "mention": "{by} mentioned you on “{name}”: {text}",
        "insight.firing": "Insights: {name}{node} ({value})",
        "insight.resolved": "Insights: {name}{node} is back to normal ({value})",
        "insight.on": " on {node}",
        "reminder": "Reminder: {title}, {when} ({calendar})",
        "download.done": "Download finished: {release} is in {where}",
        "download.failed": "Download failed: {release}",
        "virus": "Virus scan: “{name}” contains {virus}",
        "backup.done": "Backup succeeded ({where})",
        "backup.database": "Database backup succeeded",
        "backup.plain": "Backup succeeded",
        "backup.failed": "Backup failed",
        "camera": "Motion on camera {camera}",
        "camera_offline": "Camera {camera} unreachable since {since}",
        "camera_offline.resolved": "Camera {camera} is reachable again",
        "camera_offline.recorder": "The camera recorder is unreachable since {since}",
        "camera_offline.recorder.resolved": "The camera recorder is reachable again",
        "media_damaged": "Damaged files in media: {count} (new: {names})",
        "media_damaged.started": "; downloading them again",
        "media_damaged.paused": "; automatic repair is paused (too many at once)",
        "media_damaged.resolved": "No more damaged files in media",
        "meldingen_stil": "Notification center: nothing received from {kanaal} for {uren} hours",
        "upscaler_gpu": "AI upscaling is waiting: no usable GPU ({reason}). Nothing is picked up "
        "until the GPU works.",
        "website": "Website changed: {title}",
        "gear": "Gear “{name}” is at {km} km (limit {limit} km): time to replace it?",
        "book": "New book by {author}: “{title}”",
        "book.more": "{count} new books by {author}, including “{title}”",
        "scrape": "Web scraper “{name}”: {new} new",
        "scrape.changed": "Web scraper “{name}”: {new} new, {changed} changed",
        "todo": "{by} assigned you a task: “{title}” ({list})",
        "transfer.download": "Transfer “{title}”: {name} downloaded",
        "transfer.upload": "Transfer “{title}”: {name} received",
        "transfer.expiring": "Transfer “{title}” expires within a day",
        "transfer.ended": "Transfer “{title}” has ended (used up or expired)",
        "thuis.today": "Today: {title}",
        "thuis.soon": "{title} on {due}",
        "thuis.late": "Overdue: {title} (since {due})",
        "chat": "{from}: {text}",
        "chat.group": "{from} in {group}: {text}",
        "call.audio": "{from} is calling you",
        "call.video": "{from} is video calling you",
        "call.group": "{from} is calling in {group}",
        "call.missed": "Missed call from {from}",
        "test": "Test notification: your notifications arrive",
        "weer.open": "{title}: {text}",
        "weer.resolved": "Over: {title}",
        "systeem.open": "System: {text}",
        "systeem.down": "Platform down: {text}",
        "systeem.resolved": "System back to normal: {text}",
        "device.on": "{browser} on {os}",
        "device.unknown": "an unknown device",
        "unknown": "Notification",
    },
}

# Hoe dringend (ntfy: 1 tot 5) en welk icoontje (ntfy-tags worden emoji)
PRIORITY = {
    "new_device": 4,
    "virus": 4,
    "disk": 4,
    "backup.failed": 4,
    "reminder": 4,
    # Gesprekken: een bericht gewoon hoog, iemand die belt het hoogst (de telefoon gaat over)
    "chat": 4,
    "chat.group": 4,
    "call.audio": 5,
    "call.video": 5,
    "call.group": 5,
    "call.missed": 4,
    "camera_offline": 4,
    "camera_offline.recorder": 4,
    "camera_offline.resolved": 3,
    "camera_offline.recorder.resolved": 3,
    "media_damaged": 4,
    "media_damaged.resolved": 3,
    "meldingen_stil": 4,
    "upscaler_gpu": 3,
    "systeem.down": 5,
    "systeem.open": 4,
    "systeem.resolved": 3,
}
TAGS = {
    "share": "link",
    "new_device": "warning",
    "quota": "floppy_disk",
    "request": "movie_camera",
    "disk": "warning",
    "task": "gear",
    "comment": "speech_balloon",
    "mention": "speech_balloon",
    "insight": "chart_with_upwards_trend",
    "reminder": "calendar",
    "download": "arrow_down",
    "virus": "rotating_light",
    "backup": "package",
    "camera": "video_camera",
    "camera_offline": "warning",
    "camera_offline.resolved": "white_check_mark",
    "camera_offline.recorder.resolved": "white_check_mark",
    "media_damaged": "warning",
    "media_damaged.resolved": "white_check_mark",
    "meldingen_stil": "warning",
    "upscaler_gpu": "warning",
    "website": "globe_with_meridians",
    "gear": "athletic_shoe",
    "book": "books",
    "book.more": "books",
    "scrape": "spider_web",
    "todo": "white_check_mark",
    "transfer": "outbox_tray",
    "thuis": "house",
    "chat": "speech_balloon",
    "call": "telephone_receiver",
    "systeem.down": "rotating_light",
    "systeem.open": "warning",
    "systeem.resolved": "white_check_mark",
    "test": "bell",
}


# Een bestand van een databasekopie (platform-ctl.sh db-backup geeft het bestand als --waar mee,
# bijv. platform-20261207-235326-3f3e4323653b.dump): geen ruwe bestandsnaam in de melding
# (testronde 8-12). Zelfde regel als web/src/notify/api.ts.
DB_FILE = re.compile(r"\.(dump|db|sql|sqlite3?|bak)(\.(gz|zst|xz|bz2))?$", re.IGNORECASE)


def backup_key(where: str) -> str:
    """De zin voor een gelukte reservekopie: database, met een plaats, of zonder."""
    name = re.split(r"[\\/]", where.strip())[-1]
    if DB_FILE.search(name):
        return "backup.database"
    return "backup.done" if where.strip() else "backup.plain"


def local(at: datetime) -> datetime:
    """Een tijd in de tijdzone van het platform (TZ van de instellingen, standaard
    Europe/Brussels); een tijd zonder zone is UTC."""
    from zoneinfo import ZoneInfo

    if at.tzinfo is None:
        at = at.replace(tzinfo=UTC)
    try:
        from app.config import get_settings

        zone = ZoneInfo(get_settings().timezone)
    except Exception:  # noqa: BLE001
        zone = ZoneInfo("Europe/Brussels")
    return at.astimezone(zone)


class _Safe(dict):
    def __missing__(self, key: str) -> str:
        return ""


def lang_of(locale: str | None) -> str:
    return "en" if (locale or "").lower().startswith("en") else "nl"


def _device(p: dict[str, str], words: dict[str, str]) -> str:
    """Het apparaat van new_device in deze taal ("Firefox on Windows", "an unknown device");
    ook voor oude meldingen met alleen het Nederlandse label."""
    from app.useragent import UNKNOWN, device_parts

    device = p["device"].strip()
    browser, os_ = (p["browser"], p["os"]) if (p["browser"] or p["os"]) else device_parts(device)
    if browser and os_:
        return words["device.on"].format(browser=browser, os=os_)
    if p["unknown"] or device in ("", "setup", UNKNOWN):
        return words["device.unknown"]
    return browser or os_ or device


def text(kind: str, params: dict[str, Any] | None, lang: str = "nl") -> tuple[str, str]:
    """(sleutel, zin) van een melding in deze taal; dezelfde zinnen als de web-app."""
    words = _TEXT[lang if lang in _TEXT else "nl"]
    p = _Safe({k: "" if v is None else str(v) for k, v in (params or {}).items()})
    state = p["state"]
    shown = p["reason"] if lang != "en" else english(p["reason"]) or ""
    reason = f" ({shown})" if shown else ""
    if kind == "request":
        key = f"request.{state if state in ('available', 'declined') else 'approved'}"
        return key, words[key].format_map(p) + (reason if state == "declined" else "")
    if kind == "insight":
        node = words["insight.on"].format(node=p["node"]) if p["node"] else ""
        key = "insight.resolved" if state == "resolved" else "insight.firing"
        return key, words[key].format_map(_Safe({**p, "node": node}))
    if kind == "task":
        task = p["task"] if p["task"] in ("upscale", "camera") else "whisper"
        what = words[f"task.{task}"]
        key = "task.failed" if state == "failed" else "task.done"
        out = words[key].format_map(_Safe({**p, "what": what}))
        return key, out + (reason if state == "failed" else "")
    if kind == "backup" and state != "failed":
        key = backup_key(p["where"])
        return key, words[key].format_map(p)
    if kind in ("download", "backup"):
        key = f"{kind}.{'failed' if state == 'failed' else 'done'}"
        return key, words[key].format_map(p) + (reason if state == "failed" else "")
    if kind == "scrape":
        key = "scrape.changed" if p["changed"] not in ("", "0") else "scrape"
        return key, words[key].format_map(p)
    if kind == "transfer":
        event = p["event"]
        key = f"transfer.{event if event in ('upload', 'expiring', 'ended') else 'download'}"
        return key, words[key].format_map(p)
    if kind == "chat":
        key = "chat.group" if p["group"] else "chat"
        return key, words[key].format_map(p)
    if kind == "call":
        if p["missed"] == "True":
            key = "call.missed"
        elif p["group"]:
            key = "call.group"
        else:
            key = "call.video" if p["media"] == "video" else "call.audio"
        return key, words[key].format_map(p)
    if kind == "book":
        key = "book.more" if p["count"] not in ("", "0", "1") else "book"
        return key, words[key].format_map(p)
    if kind == "thuis":
        key = f"thuis.{p['stage'] if p['stage'] in ('soon', 'late') else 'today'}"
        due = p["due"]
        try:
            due = datetime.fromisoformat(due).strftime("%d/%m/%Y") if due else ""
        except ValueError:
            pass
        return key, words[key].format_map(_Safe({**p, "due": due}))
    if kind == "camera_offline":
        key = "camera_offline.recorder" if p["recorder"] == "True" else "camera_offline"
        if state == "resolved":
            return f"{key}.resolved", words[f"{key}.resolved"].format_map(p)
        since = p["since"]
        try:
            since = local(datetime.fromisoformat(since)).strftime("%d/%m %H:%M") if since else ""
        except ValueError:
            pass
        return key, words[key].format_map(_Safe({**p, "since": since})) + reason
    if kind == "media_damaged":
        if state == "resolved":
            return "media_damaged.resolved", words["media_damaged.resolved"]
        auto = p["auto"] if p["auto"] in ("started", "paused") else ""
        tail = words[f"media_damaged.{auto}"] if auto else ""
        return kind, words[kind].format_map(p) + tail
    if kind == "new_device":
        return kind, words[kind].format_map(_Safe({**p, "device": _device(p, words)}))
    if kind == "weer":
        # Plugin weer: titel en tekst van de server, in beide talen (title_en, text_en)
        if lang == "en" and (p["title_en"] or p["text_en"]):
            p = _Safe({**p, "title": p["title_en"], "text": p["text_en"]})
        key = "weer.resolved" if state == "resolved" else "weer.open"
        return key, words[key].format_map(p)
    if kind == "systeem":
        # Systeemwacht (app/systeemwacht.py): de tekst van /beheer, ook in het Engels (text_en)
        if lang == "en" and p["text_en"]:
            p = _Safe({**p, "text": p["text_en"]})
        if state == "resolved":
            key = "systeem.resolved"
        else:
            key = "systeem.down" if p["level"] == "down" else "systeem.open"
        return key, words[key].format_map(p)
    if kind == "reminder":
        # Testronde 13/12: de tijd in de tijdzone van het platform (niet in UTC), en bij een
        # afspraak voor de hele dag alleen de dag
        when = p["at"]
        try:
            if p["day"]:
                when = datetime.fromisoformat(p["day"]).strftime("%d/%m")
            elif when:
                when = local(datetime.fromisoformat(when)).strftime("%d/%m %H:%M")
        except ValueError:
            pass
        return kind, words[kind].format_map(_Safe({**p, "when": when}))
    if kind in words:
        return kind, words[kind].format_map(p)
    return "unknown", words["unknown"]
