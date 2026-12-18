"""Bewaarde Nederlandse teksten in het Engels, voor wie de app in het Engels gebruikt.

Een mislukte taak, een download of een import bewaart zijn reden als tekst (Job.error,
ArrGrab.reason, …), in het Nederlands. Bij het tonen (alleen als het verzoek Engels wil, zie
errors.wants_english) zet english() de bekende teksten om; een onbekende tekst (bv. de fout van
een bibliotheek, die meestal al Engels is) blijft zoals hij is. Een tekst met "; " ertussen wordt
per stuk vertaald (bv. "Omzetten naar PDF mislukt (code 2); later opnieuw").

Een nieuwe vaste reden of taakfout krijgt hier zijn regel (het patroon matcht de hele tekst).
Gebruik: for_request(request, tekst), of in een router met dependencies=[Depends(taal)]: here().
"""

from __future__ import annotations

import re
from contextvars import ContextVar

# Echt geïmporteerd, niet alleen voor de typecontrole: FastAPI leest de annotatie van de
# dependency taal(request: Request); zonder de naam hier werd request een verplichte query-
# parameter (422 "Ongeldige invoer bij 'request'" op elke route met vertaal.taal, 0.9.1).
from fastapi import Request

# (patroon in het Nederlands, Engels met \1 … voor de groepen)
_RULES: list[tuple[str, str]] = [
    # -- taken (jobs.py en de JobError's)
    (r"Er staan nog (\d+) bestanden of mappen", r"There are still \1 files or folders"),
    (r"zo meteen opnieuw", "trying again shortly"),
    (
        r"Het metadataproces gaf een onverwacht antwoord",
        "The metadata process gave an unexpected answer",
    ),
    (r"Onbekend soort taak: (.+)", r"Unknown job type: \1"),
    (
        r"Het voorbeeldproces stopte onverwacht \(forkserver weg\)",
        "The preview process stopped unexpectedly (forkserver gone)",
    ),
    (r"Het voorbeeldproces startte niet: (.+)", r"The preview process did not start: \1"),
    (
        r"Het voorbeeldproces stopte onverwacht \(signaal (-?\d+)\)",
        r"The preview process stopped unexpectedly (signal \1)",
    ),
    (r"Het voorbeeldproces gaf een fout: (.+)", r"The preview process gave an error: \1"),
    (
        r"Het voorbeeldproces gaf een te groot antwoord",
        "The preview process gave too large an answer",
    ),
    (
        r"Het voorbeeldproces gaf een onverwacht antwoord",
        "The preview process gave an unexpected answer",
    ),
    (r"Ongeldige taak: geen inhoud opgegeven", "Invalid job: no content given"),
    (r"Ongeldige taak: n is geen getal", "Invalid job: n is not a number"),
    (r"Het proces stopte steeds tijdens deze taak", "The process kept stopping during this job"),
    (r"Duurde langer dan (.+) seconden", r"Took longer than \1 seconds"),
    (r"opnieuw over (.+) s", r"again in \1 s"),
    # camera-clips
    (
        r"De clip past niet meer in de opslag van de eigenaar",
        "The clip no longer fits in the owner's storage",
    ),
    (
        r"De opnemer is niet bereikbaar of stopte halverwege",
        "The recorder cannot be reached or stopped midway",
    ),
    (r"De map kan niet", "Not possible for this folder"),
    (r"De opslag van de eigenaar van de map is vol", "The storage of the folder's owner is full"),
    (
        r"De opnemer is niet ingesteld \(Beheer → Plugins → Camera's\)",
        "The recorder is not set up (Admin → Plugins → Cameras)",
    ),
    (r"De opnemer gaf een lege clip", "The recorder gave an empty clip"),
    (
        r"Geen opnames meer in dat stuk \(intussen opgeruimd of verwijderd\?\)",
        "No recordings left in that stretch (cleaned up or deleted in the meantime?)",
    ),
    (
        r"Werk de camera-opnemer bij \(versie (.+) of nieuwer\)",
        r"Update the camera recorder (version \1 or newer)",
    ),
    (r"De opnemer weigert het token", "The recorder refuses the token"),
    (r"De opnemer antwoordt (\d+)", r"The recorder answers \1"),
    # media-import
    (r"de doelmap is weg", "the target folder is gone"),
    (r"de doelmap of de eigenaar is weg", "the target folder or the owner is gone"),
    (
        r"de bronmap ligt niet \(meer\) in de importmap",
        "the source folder is not (or no longer) in the import folder",
    ),
    (r"de doelmap ligt in de prullenbak", "the target folder is in the trash"),
    (r"in gebruik", "in use"),
    (r"niet leesbaar", "not readable"),
    (r"niet te verplaatsen", "cannot be moved"),
    (r"binnen, maar de bron is niet weg te halen", "imported, but the source cannot be removed"),
    (r"geen gewoon bestand", "not a regular file"),
    (r"harde link", "hard link"),
    (r"ongeldige naam", "invalid name"),
    (r"de naam is al van een map of bestand", "the name already belongs to a folder or file"),
    (r"ander bestandssysteem", "other file system"),
    (r"te diep", "too deep"),
    # office (omzetten naar PDF)
    (r"Omzetten naar PDF mislukt \(code (\d+)\)", r"Converting to PDF failed (code \1)"),
    (
        r"de document server is niet gezond na een mislukte poging",
        "the document server is not healthy after a failed attempt",
    ),
    (r"later opnieuw", "trying again later"),
    (
        r"De invoercontrole kon het bestand nu niet bekijken \((.+)\)",
        r"The input check could not look at the file now (\1)",
    ),
    # YouTube
    (r"de YouTube-module staat niet aan", "the YouTube module is off"),
    (r"de YouTube-helper antwoordt niet op tijd", "the YouTube helper does not answer in time"),
    (r"de YouTube-helper is niet bereikbaar", "the YouTube helper cannot be reached"),
    (r"de YouTube-helper weigert de sleutel", "the YouTube helper refuses the key"),
    (r"de YouTube-helper geeft geen geldig antwoord", "the YouTube helper gives no valid answer"),
    (r"de YouTube-helper gaf geen geldig bestand", "the YouTube helper gave no valid file"),
    (
        r"de map is er niet meer of je mag er niet schrijven",
        "the folder is gone or you may not write to it",
    ),
    (r"het (.+)-bestand is niet gevonden", r"the \1 file was not found"),
    (r"kanaal niet gevonden", "channel not found"),
    (r"de feed is te groot", "the feed is too large"),
    (r"geen http\(s\)-adres", "not an http(s) address"),
    (r"adres in het eigen netwerk", "address in the local network"),
    # downloads (films/series, torrents, boeken)
    (r"niet meer in qBittorrent", "no longer in qBittorrent"),
    (r"qBittorrent meldt een fout", "qBittorrent reports an error"),
    (r"geen video in de download \(ingepakt\?\)", "no video in the download (packed?)"),
    (r"vastgelopen \((\d+) uur niets\)", r"stalled (\1 hours without progress)"),
    (r"de bibliotheek is weg", "the library is gone"),
    (r"klaarzetten mislukt: (.+)", r"preparing failed: \1"),
    (r"Vertalen naar (.+) lukte niet \((.+)\)", r"Translating to \1 failed (\2)"),
    (r"gestopt", "stopped"),
    (r"mislukt", "failed"),
    (r"de downloader meldt: mislukt", "the downloader reports: failed"),
    (r"de downloader meldt: (.+)", r"the downloader reports: \1"),
    (
        r"de map van de downloader is niet te zien \(zie Instellingen → Usenet\)",
        "the downloader's folder cannot be seen (see Settings → Usenet)",
    ),
    # vertalen met de eigen motor (translate/local_fetch.py, plugins/install.py)
    (r"Controle mislukt \(sha256\) voor (.+)", r"Check failed (sha256) for \1"),
    (r"Ongeldig pad in het zip-bestand: (.+)", r"Invalid path in the zip file: \1"),
    (
        r"Deze server wordt niet ondersteund \(alleen x86_64 en arm64\)",
        "This server is not supported (x86_64 and arm64 only)",
    ),
    (
        r"Het model mist model\.bin of sentencepiece\.model",
        "The model lacks model.bin or sentencepiece.model",
    ),
    (r"De lijst met modellen gaf HTTP (\d+)", r"The list of models gave HTTP \1"),
    (r"Geen model voor (.+)", r"No model for \1"),
    (r"Downloaden lukte niet \(geen verbinding\?\)", "Downloading failed (no connection?)"),
    (r"Download mislukt: HTTP (\d+)", r"Download failed: HTTP \1"),
    (r"Installeren kan niet: (.+)", r"Cannot install: \1"),
    (r"Dit is geen geldig zip-bestand", "This is not a valid zip file"),
    (r"Het zip-bestand mist (.+)", r"The zip file lacks \1"),
    (
        r"Controlegetal klopt niet \(sha256 (.+), verwacht (.+)\)",
        r"Checksum does not match (sha256 \1, expected \2)",
    ),
    (r"Dit bestand is groter dan verwacht", "This file is larger than expected"),
    # camera-opnemer (infra/camera/opnemer.py: redenen, controle van de instellingen, ONVIF)
    (r"gebruiker of wachtwoord klopt niet", "user name or password is wrong"),
    (
        r"dat pad bestaat niet op de camera \(zie de voorbeelden per merk\)",
        "that path does not exist on the camera (see the examples per brand)",
    ),
    (
        r"niets luistert op die poort: staat RTSP aan op de camera\?",
        "nothing listens on that port: is RTSP on in the camera?",
    ),
    (
        r"camera onbereikbaar: stroom, netwerk of IP-adres nagaan",
        "camera unreachable: check power, network or IP address",
    ),
    (r"geen bruikbare video op dit adres", "no usable video at this address"),
    (r"de camera verbrak de verbinding", "the camera closed the connection"),
    (r"fout in de camera zelf", "error in the camera itself"),
    (r"ffmpeg stopte \(code (-?\d+)\)", r"ffmpeg stopped (code \1)"),
    (
        r"(.+): een adres met rtsp://, rtsps://, http:// of https:// nodig",
        r"\1: an address with rtsp://, rtsps://, http:// or https:// is needed",
    ),
    (r"camera: een object nodig", "camera: an object is needed"),
    (
        r"id (.+): kleine letters, cijfers en -, hoogstens 32 tekens",
        r"id \1: lowercase letters, digits and -, at most 32 characters",
    ),
    (
        r"(.+): een stream-adres of een ONVIF-adres nodig",
        r"\1: a stream address or an ONVIF address is needed",
    ),
    (r"(.+): ONVIF-adres ongeldig", r"\1: invalid ONVIF address"),
    (r"(.+): stand moet een van (.+) zijn", r"\1: mode must be one of \2"),
    (r"id (.+) staat er twee keer", r"id \1 is there twice"),
    (r"hoogstens 64 camera's", "at most 64 cameras"),
    (r"ONVIF: gebruiker of wachtwoord klopt niet", "ONVIF: user name or password is wrong"),
    (
        r"ONVIF: (.+) antwoordt, maar zonder ONVIF \(fout (\d+)\)",
        r"ONVIF: \1 answers, but without ONVIF (error \2)",
    ),
    (r"ONVIF: fout (\d+)(.*)", r"ONVIF: error \1\2"),
    (r"ONVIF: (.+) gaf geen ONVIF-antwoord", r"ONVIF: \1 gave no ONVIF answer"),
    (
        r"ONVIF: niets luistert op (.+) \(verbinding geweigerd\)",
        r"ONVIF: nothing listens on \1 (connection refused)",
    ),
    (
        r"ONVIF: geen antwoord van (.+) binnen (.+) s: staat de camera aan en klopt het IP-adres\?",
        r"ONVIF: no answer from \1 within \2 s: is the camera on and is the IP address right?",
    ),
    (r"ONVIF: (.+) onbereikbaar \((.+)\)", r"ONVIF: \1 unreachable (\2)"),
    (r"ONVIF: de camera gaf geen profielen", "ONVIF: the camera gave no profiles"),
    (
        r"ONVIF gevonden op poort (\d+), maar gebruiker of wachtwoord klopt niet",
        r"ONVIF found on port \1, but the user name or password is wrong",
    ),
    (
        r"(.+)\. Ook op poort (.+) geen ONVIF: staat ONVIF aan op de camera\? \(Reolink: "
        r"Instellingen → Netwerk → Geavanceerd → Serverinstellingen, ONVIF en RTSP "
        r"aanzetten\.\) Of vul het stream-adres zelf in\.",
        r"\1. No ONVIF on port \2 either: is ONVIF on in the camera? (Reolink: Settings → "
        r"Network → Advanced → Server settings, turn on ONVIF and RTSP.) Or fill in the stream "
        r"address yourself.",
    ),
    (r"ONVIF: geen stream-adres", "ONVIF: no stream address"),
    (r"Onbekende camera", "Unknown camera"),
    (r"Niet vastgezet", "Not pinned"),
    (r"Geen opnames in dat stuk", "No recordings in that stretch"),
    (r"De clip maken lukte niet", "Making the clip did not work"),
    (r"Token ontbreekt of klopt niet", "Token missing or wrong"),
    # ondertitelaar en upscaler (de reden die ze naar de app sturen)
    (r"(\w+Error: )?model (.+): sha256 klopt niet", r"\1model \2: sha256 does not match"),
    (r"(\w+Error: )?de foto is te groot om te vergroten", r"\1the photo is too large to upscale"),
    (r"(.+) ontbreekt", r"\1 is missing"),
    # boeken, navigatie
    (
        r"de eigenaar van de bibliotheek bestaat niet meer",
        "the owner of the library no longer exists",
    ),
    (r"staat er niet meer", "is no longer there"),
    (r"afgebroken", "aborted"),
    # sport, OPNsense, media
    (r"geen GPX, TCX of FIT", "no GPX, TCX or FIT"),
    (r"niet gevonden", "not found"),
    (r"onleesbaar", "unreadable"),
    (
        r"Deze versie staat niet meer in de geschiedenis van OPNsense",
        "This version is no longer in the OPNsense history",
    ),
    (
        r"boven de geheugengrens \((\d+) MB, grens (\d+) MB\)",
        r"above the memory limit (\1 MB, limit \2 MB)",
    ),
]

_COMPILED = [(re.compile(rf"(?:{nl})\Z", re.DOTALL), en) for nl, en in _RULES]


def _one(text: str, depth: int = 0) -> str | None:
    for pattern, en in _COMPILED:
        m = pattern.match(text)
        if m:
            # Een groep kan zelf een bekende tekst zijn ("<ONVIF-fout>. Ook op poort …")
            groups = [g or "" for g in m.groups()]
            if depth < 3:
                groups = [(_one(g, depth + 1) or g) if g else g for g in groups]
            return re.sub(r"\\(\d)", lambda r, g=groups: g[int(r.group(1)) - 1], en)
    return None


def english(text: str | None) -> str | None:
    """De tekst in het Engels als hij bekend is (in zijn geheel of per stuk tussen "; ")."""
    if not text:
        return text
    whole = _one(text)
    if whole is not None:
        return whole
    parts = text.split("; ")
    if len(parts) > 1:
        done = [_one(p) for p in parts]
        if any(d is not None for d in done):
            return "; ".join(d if d is not None else p for p, d in zip(parts, done, strict=True))
    return text


def for_request(request: Request, text: str | None) -> str | None:
    """english(text) als dit verzoek Engels wil, anders de tekst zelf."""
    from app.errors import wants_english

    return english(text) if wants_english(request) else text


# Voor routers die een tekst diep in een helper maken: de dependency `taal` zet per verzoek of het
# Engels moet (zoals weer/taal.py), here() vertaalt dan zonder request. Async, zodat de waarde in
# de taak van het verzoek blijft.
ENGLISH: ContextVar[bool] = ContextVar("vertaal_english", default=False)


async def taal(request: Request) -> None:
    from app.errors import wants_english

    ENGLISH.set(wants_english(request))


def here(text: str | None) -> str | None:
    """english(text) als het huidige verzoek Engels wil (dependency taal), anders de tekst."""
    return english(text) if ENGLISH.get() else text
