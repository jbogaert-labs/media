# Changelog

All notable changes are listed here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and versions follow
[Semantic Versioning](https://semver.org/). The release workflow takes the notes of a version
from this file (`tools/release/notes.py`), so every tag `vX.Y.Z` needs a `## [X.Y.Z]` section.
Set the date of a version on the day it is tagged.
Versions before 0.9 are summarised; the full history is in the git log and in `docs/`.

## [Unreleased]

### Added
- **Alerts on system problems** (`api/app/systeemwacht.py`): every minute the app checks the same
  status as `/beheer` (cluster nodes, etcd, Patroni, SeaweedFS, jobs, HTTPS). A problem that
  stays for 3 minutes notifies the admins once (bell, push via ntfy, mail), and again when it is
  resolved. Also when the database is down: then straight to the central ntfy and to
  `PLATFORM_ALERT_MAIL`. `PLATFORM_ALERT_HEARTBEAT_URL` pings healthchecks.io or Uptime Kuma
  every minute, for when everything is down. See *Alerts* in `infra/README.md`.

## [0.9.4] - 2026-12-18

### Added
- **Notifications in the apps**: `GET /api/v1/notifications` now also gives each notification's
  `text` (in the language of the request, as for ntfy), `priority` (1-5) and `push` (false for
  bell-only ones). The Android app (0.9.0) and desktop app (0.5.0) show them as native
  notifications, live via `/api/v1/events`, without the ntfy app.
- **Samsung TV app** (`apps/tizen`): a small Tizen app that opens the TV mode, like the webOS app
  for LG. TV mode now also understands the Tizen remote (Back 10009, Play/Pause 10252,
  Channel +/–) and closes the Tizen app with Back on the home screen.

## [0.9.3] - 2026-12-17

### Added
- **arm64 image**: `ghcr.io/jbogaert-labs/media` is now built for `linux/amd64` and
  `linux/arm64` (native runners, one multi-arch tag), so it runs on a Raspberry Pi 4/5 with a
  64-bit OS. The one-line installer accepts arm64. Not yet on arm64: the plugin *Translate (own
  engine)*.
- The one-line installers (`install.sh`, `install.ps1`) speak Dutch or English: the system
  language, or `INSTALL_LANG=nl` / `en`. With Dutch, a new `.env` gets `DEFAULT_LOCALE=nl`.
- Dutch versions of `SECURITY.md`, `CONTRIBUTING.md` and `tools/demo/README.md`.

### Changed
- Virus scan uses `clamav/clamav-debian:1.4`, the official multi-arch ClamAV image (the Alpine
  `clamav/clamav` is amd64 only); `CLAMAV_IMAGE` in `.env` overrides it. If ClamAV does not get
  ready after updating, remove its definitions once (`docker compose rm -sf clamav &&
  docker volume rm media_clamav-db`, then the update command): it downloads them again.

### Fixed
- **Version number**: 0.9.1 and 0.9.2 still showed 0.9.0 under *Admin → About & updates*. The
  release workflow now refuses a tag that differs from the version in the code.
- The Android app sends its language with every request, so error messages and reasons from
  the server are in the language of the app; the share folder is called "Shared from Android" on
  an English phone.
- English web app: "Your browser cannot play this video" instead of a Dutch text; the sample in
  the HTML editor tool follows the language.

## [0.9.2] - 2026-12-16

### Fixed
- **0.9.1 broke every page that shows a reason** (downloads, torrents, books, sport, OPNsense,
  navigation, notifications, Admin → Media, the translate tool): the routes answered 422
  "Invalid input at 'request'". The language dependency now resolves its `Request` annotation.
- Installer, self-update log and command line: without a language setting they stay **Dutch**,
  as before 0.9.1 (0.9.1 switched to English, which broke scripts and tests that read the
  output). English: `INSTALL_LANG=en`, `DEFAULT_LOCALE=en`, or (installer only) an English
  system language; the command line follows `PLATFORM_CLI_LANG` or `PLATFORM_DEFAULT_LOCALE`.
- CI: the Windows client publish step no longer fails on a non-ASCII arrow (cp1252); two stale
  tests follow the current behaviour (HSTS only with `PLATFORM_HSTS`, `ANALYSE_CPUS` in
  `compose.analyse-limits.yaml`); the first-load budget is 117.2 KB.

## [0.9.1] - 2026-12-16

### Fixed
- **Virus scan on a fresh install**: the one-line install had no ClamAV at all, so the plugin
  *Virus scan* always said the scanner could not be reached. `deploy/compose.yaml` now has a
  `clamav` service (compose profile `virusscan`); `install.sh`/`install.ps1` and the full install
  take `VIRUSSCAN=aan` (option or `.env`), and `VIRUSSCAN=uit` removes the container again.
- The error when ClamAV cannot be reached no longer has a Dutch cause in the English app.
- English app: the standard dashboards in *Insights* (names and tile titles), plugin install
  errors, errors when taking over tasks from Microsoft To Do, a slow overview in *Admin*
  ("no answer within … s"), unnamed diagram pages and the sample input of the Markdown, TOML
  and SQL tools were still in Dutch.
- The FTP server answers in English when the platform's default language is English, or after
  login when the user chose English.
- English app: stored reasons and errors are shown in English: failed background jobs
  (*Admin → Jobs*), YouTube conversions, downloads of films, series, torrents and books, skipped
  items of a media import, sport imports, OPNsense restores, navigation regions, the local
  translation engine, the camera recorder's status and errors, and the reason in notifications
  (app, push and email). The texts stay stored in Dutch; `api/app/vertaal.py` translates the
  known ones when the app asks in English.

### Changed
- **Installers in two languages**: `infra/single/install.sh` and the self-update log speak
  English or Dutch: `INSTALL_LANG=nl|en`, otherwise `DEFAULT_LOCALE` (environment or `.env`),
  otherwise the system language, otherwise English. Options also accept `on`/`off` next to
  `aan`/`uit`.
- **Command line in two languages**: `python -m app.cli` (and the status lines the installer
  shows) follows `PLATFORM_CLI_LANG`, otherwise `PLATFORM_DEFAULT_LOCALE`, otherwise English. The
  Dutch flags got English aliases (`--yes`, `--minutes`, `--to`, `--owner`, …) and a
  confirmation accepts "yes" as well as "ja".
- The READMEs of the apps, `infra/` and `tools/geo` and the client apps changelog are now in
  English, with the Dutch version next to them (`README.nl.md`, `CHANGELOG.nl.md`).

## [0.9.0] - 2026-12-14

First public release. Self-hosted files, office and media in one platform, on a single server
or a three-node cluster, in English and Dutch.

### Highlights
- **One-click updates** with backup and automatic rollback (*Admin → About & updates*).
- **Plugins** for everything beyond files and office; a plugin that is off costs nothing.
- **Quick start** with Docker Compose and a prebuilt image on GHCR, or the one-line installer.
- **English and Dutch**, per user, with a default language per installation.
- **No telemetry** and no defaults from the developer's own network.

### Added
- One-line install for Linux (`install.sh`) and Windows (`install.ps1`) from the documentation
  site, with a requirements check; the same command updates.
- *Admin → About & updates* has *Sponsor on GitHub* and *Buy me a coffee* buttons.
- Plugins that are not stable yet carry an *Experimental* label in *Admin → Plugins*.
- New README (English and Dutch) with screenshots from demo data.

- **Jarvis** (plugin `jarvis`, on top of the AI assistant): talk to the assistant hands free.
  Say "Jarvis" and ask; it understands Dutch and English, reads the answer aloud sentence by
  sentence and confirms changes with "yes" or "no". Own main tab, a microphone button in the top
  bar, and Android app 0.8.0 (tab, shortcut, *Media auto* tile, assist button). Speech runs on
  the new CPU-only speech service `infra/spraak` (whisper.cpp + Piper); nothing is stored.
- **Workouts**: muscles per exercise with a muscle map, supersets, RIR, progression rules,
  routine templates, weekly schedule with iCal, gym mode with rest timer and plate calculator,
  personal-record alerts, calendar, statistics, trophies, body measurements, progress photos,
  kg/lb and export. The wger import now also brings muscles, supersets, measurements and the
  photo gallery, and shows wger's counts next to the imported ones.
- **Nutrition** (plugin `voeding`): food diary with daily goals, foods from Open Food Facts or
  by barcode, nutrition plans with meals, overview, and import from wger.
- **Books**: everything Readarr still had. A settings page (quality with upgrade-until cutoff,
  sizes, metadata profile, release profile with required/ignored/preferred words, RSS sync,
  naming templates with preview, usenet via SABnzbd or NZBGet, import lists from Goodreads,
  Open Library and CSV exports, exclusions, status), remove with files and exclusion, more
  monitor options when adding an author, mass editor, merge books or authors, organize files
  with a preview, series view, cover view, extra filters, Wanted → better format, an iCal feed,
  and taking over Readarr's settings plus a compare step before turning Readarr off.
- **Books, reading and listening**: read EPUBs in the browser (contents, font size, light/sepia/
  dark, your place synced across devices; scripts and remote content stay out), open PDFs in
  the file viewer, listen to audiobooks in the music player (resume, 0.75×-2× speed), *My
  books* per user (want to read, reading, read, stopped, stars, dates, notes, books per year,
  import from Goodreads or The StoryGraph), an OPDS catalogue for e-reader apps (app password),
  send to your e-reader through the Mail plugin, and a notification when a monitored author has
  a new book.
- **About & updates** (plugin `updates`): version, commit and build date; new releases from a
  configurable GitHub source with their notes; one-click self-update with backup, health check
  and automatic rollback for installations without ClusterForge; exact ClusterForge steps when
  managed by ClusterForge; documentation link and an optional, modest "Buy me a coffee" link.
- Default language per installation (*Admin → Overview → Branding* or `PLATFORM_DEFAULT_LOCALE`);
  English when no language is known.
- Quick start with Docker Compose and a prebuilt image on GHCR (`deploy/`), release workflow,
  documentation site in English and Dutch (`docs/`, `mkdocs.yml`), `SECURITY.md`, issue templates.
- Demo data, screenshots and a short demo GIF made from an empty demo server (`tools/demo/`).
- Plugin system: almost every feature beyond files and office is a plugin that can be switched
  off (calendar, sport, live TV, YouTube, downloads, upscaling, subtitles, NAS protocols, insights,
  notifications, weather, navigation, assistant, cameras, chat and calls, and more).

### Changed
- Releases are published by hand in the GitHub web interface; the release workflow only builds
  the image (`release: published`).
- Documentation site moved to `docs/` with `mkdocs.yml` in the root, a new Security page, and
  publication through the organisation's documentation site.
- Licensed under the GNU Affero General Public License v3.0 (`LICENSE`).
- No defaults from the developer's own network: the Ollama address, the ntfy address and the
  default weather location are empty until set under *Admin → Plugins* (weather falls back to
  Brussels).

### Security
- The first admin account now needs a one-time setup code from the server console or log
  (`python -m app.cli setup-code`); the first visitor no longer becomes admin.

### Fixed
- The CPU limits of the media worker, office and faces follow the number of cores, so the media
  worker also starts on a 2-core machine; `install.sh` ends with exit code 3 and a list when a
  requested service did not start.
- Validation errors name the field and the reason (for example a reserved `.test` e-mail domain).
- A fresh installation starts in English unless the browser asks for Dutch.
- *Admin → Downloads* without Prowlarr shows an empty list of sites instead of a failed call.
- Requirements are based on measurements (about 400 MB RAM and 2.5 GB disk at rest) and split
  into "without optional parts" and "with everything"; the one-line installer checks the same.

### Upgrading
- From 0.8.x: back up first, then update as usual (*Admin → About & updates*, `install.sh`, or
  the ClusterForge steps on that page). No manual migration steps.
- After updating, fill in once under *Admin → Plugins* what used to have a default: the Ollama
  address (Assistant), the ntfy address (Notifications, ntfy for media) and the default weather
  location.

## [0.8.3] - 2026-11-24

### Added
- Account recovery with a reset code and `app.cli reset-account`, and fixes.

## [0.8.2] - 2026-11-24

### Added
- Cluster on PostgreSQL (Patroni) and SeaweedFS with faces and search by image; trusted reverse
  proxies (`PLATFORM_TRUSTED_PROXIES`).

## [0.8.1] - 2026-11-23

### Added
- Faces and search by image (the `analyse` container), on by default; models downloaded once.

## [0.8.0] - 2026-11-16

### Added
- Full-text search with OCR, EXIF/GPS, map with place names, duplicates; database safety copy
  before every update.

## [0.7.1] - 2026-11-03

### Added
- Sharing improvements, photos and media fixes.

## [0.7.0] - 2026-11-03

### Added
- Media: films, series and music with streaming, previews and the sandboxed media worker.

## [0.6.0] - 2026-11-02

### Added
- Office: editing documents in the browser with OnlyOffice Docs.

## [0.5.0] - 2026-10-28

### Added
- Files: folders, upload, sharing with people and links, versions, trash, WebDAV.

[Unreleased]: https://github.com/jbogaert-labs/media/compare/v0.9.0...HEAD
[0.9.0]: https://github.com/jbogaert-labs/media/releases/tag/v0.9.0
