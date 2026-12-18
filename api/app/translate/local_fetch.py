"""De taak van de plugin `vertalen-lokaal` (app/translate/local.py): haalt de rekenkern en de
modellen die nog ontbreken, en kijkt elk uur opnieuw (een taal erbij in /beheer = binnen het uur
binnen; bij een fout na tien minuten opnieuw).

Wat er gebeurt staat in data_dir/plugins/vertalen-lokaal/status.json ({state, error, at}); de
pagina Vertalen toont het aan een beheerder.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import shutil
import uuid
import zipfile
from pathlib import Path, PurePosixPath

import httpx
from sqlalchemy.ext.asyncio import async_sessionmaker

from app import plugins
from app.config import Settings
from app.db import get_engine
from app.plugins import install
from app.translate import local

log = logging.getLogger(__name__)

EVERY_S = 3600
RETRY_S = 600


class FetchError(Exception):
    pass


def status_path(settings: Settings) -> Path:
    return local.base_dir(settings) / "status.json"


def read_status(settings: Settings) -> dict:
    try:
        value = json.loads(status_path(settings).read_text())
    except (OSError, ValueError):
        return {}
    return value if isinstance(value, dict) else {}


def _write_status(settings: Settings, state: str, error: str = "") -> None:
    path = status_path(settings)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"state": state, "error": error, "at": plugins.now_iso()}))


async def _download(settings: Settings, url: str, sha256: str | None) -> Path:
    tmp = local.base_dir(settings) / ".tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    path = tmp / uuid.uuid4().hex
    try:
        digest = hashlib.sha256()
        with path.open("wb") as out:
            async for chunk in install.fetch(url):
                out.write(chunk)
                digest.update(chunk)
        digest_ok = sha256 is None or digest.hexdigest() == sha256
    except BaseException:
        path.unlink(missing_ok=True)
        raise
    if not digest_ok:
        path.unlink(missing_ok=True)
        raise FetchError(f"Controle mislukt (sha256) voor {url.rsplit('/', 1)[-1]}")
    return path


def _safe_extract(zip_path: Path, dest: Path, keep=None) -> None:
    with zipfile.ZipFile(zip_path) as archive:
        for info in archive.infolist():
            name = PurePosixPath(info.filename)
            if name.is_absolute() or ".." in name.parts or "\\" in info.filename:
                raise FetchError(f"Ongeldig pad in het zip-bestand: {info.filename}")
            if info.is_dir() or (keep is not None and not keep(name)):
                continue
            out = dest.joinpath(*name.parts)
            out.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(info) as src, out.open("wb") as dst:
                shutil.copyfileobj(src, dst, 1 << 20)


async def ensure_runtime(settings: Settings) -> None:
    if local.runtime_ok(settings):
        return
    wheels = local.wheels()
    if wheels is None:
        raise FetchError("Deze server wordt niet ondersteund (alleen x86_64 en arm64)")
    dest = local.runtime_dir(settings)
    work = dest.with_name(dest.name + ".nieuw")
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    for url, sha in wheels:
        path = await _download(settings, url, sha)
        try:
            await asyncio.to_thread(_safe_extract, path, work)
        finally:
            path.unlink(missing_ok=True)
    (work / ".klaar").write_text("ok")
    shutil.rmtree(dest, ignore_errors=True)
    work.rename(dest)


def _keep_model(name: PurePosixPath) -> bool:
    # Alleen het ctranslate2-model en sentencepiece (geen stanza of andere extra's)
    return "model" in name.parts[:-1] or name.name in ("sentencepiece.model", "metadata.json")


def _place_model(work: Path, dest: Path) -> None:
    found = next((p.parent.parent for p in work.rglob("model/model.bin")), None)
    if found is None or not (found / "sentencepiece.model").is_file():
        raise FetchError("Het model mist model.bin of sentencepiece.model")
    shutil.rmtree(dest, ignore_errors=True)
    found.rename(dest)


async def ensure_models(settings: Settings, pairs: list[tuple[str, str]]) -> None:
    missing = [p for p in pairs if p not in local.installed_pairs(settings)]
    if not missing:
        return
    async with httpx.AsyncClient(follow_redirects=True, timeout=30.0) as client:
        resp = await client.get(local.INDEX)
    if resp.status_code != 200:
        raise FetchError(f"De lijst met modellen gaf HTTP {resp.status_code}")
    index = {(e.get("from_code"), e.get("to_code")): e for e in resp.json() if isinstance(e, dict)}
    unknown = []
    for src, dst in missing:
        entry = index.get((src, dst))
        links = entry.get("links") if entry else None
        if not links:
            unknown.append(f"{src}→{dst}")
            continue
        path = await _download(settings, str(links[0]), None)
        work = local.models_dir(settings) / f".{src}_{dst}.nieuw"
        shutil.rmtree(work, ignore_errors=True)
        try:
            await asyncio.to_thread(_safe_extract, path, work, _keep_model)
            await asyncio.to_thread(_place_model, work, local.models_dir(settings) / f"{src}_{dst}")
        finally:
            path.unlink(missing_ok=True)
            shutil.rmtree(work, ignore_errors=True)
    if unknown:
        raise FetchError(f"Geen model voor {', '.join(unknown)}")


async def once(settings: Settings) -> None:
    async with async_sessionmaker(get_engine(settings))() as session:
        opts = plugins.options_of(await plugins.read(session), local.PLUGIN)
    pairs = local.wanted_pairs(local.wanted_languages(str(opts.get("languages") or "")))
    _write_status(settings, "bezig")
    await ensure_runtime(settings)
    await ensure_models(settings, pairs)
    _write_status(settings, "klaar")


async def serve(settings: Settings) -> None:
    while True:
        wait = EVERY_S
        try:
            await once(settings)
        except asyncio.CancelledError:
            raise
        except (FetchError, install.InstallError) as e:
            _write_status(settings, "fout", str(e))
            wait = RETRY_S
        except (httpx.HTTPError, OSError, ValueError) as e:
            log.warning("Vertalen (eigen motor): ophalen mislukt: %s", e)
            _write_status(settings, "fout", "Downloaden lukte niet (geen verbinding?)")
            wait = RETRY_S
        await asyncio.sleep(wait)
