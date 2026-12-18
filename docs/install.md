# Installation

There are three ways: the one-line install, the full install and by hand. They start the platform
on port 80 (Windows: 8080); on the first visit you create the admin
account with the one-time **setup code** the installer prints at the end (it is also in the app
log: `docker compose logs platform`; `python -m app.cli setup-code` in the container shows it
again), and turn on two-factor authentication (required: keep an authenticator app such as Aegis
or Google Authenticator at hand). Do that **before** you open the port in your router.

## Requirements

Measured on fresh installs (Debian 13 LXC, December 2026): at rest the platform without optional
parts uses about **400 MB RAM** and **2.5 GB disk**, plus your files.

| | Without optional parts | | With everything | |
|---|---|---|---|---|
| | **Minimum** | **Recommended** | **Minimum** | **Recommended** |
| CPU (amd64 or arm64) | 2 cores | 4 cores | 2 cores | 4 cores |
| RAM | 1 GB | 4 GB | 4 GB | 8 GB |
| Disk | 10 GB + your files | 20 GB + your files | 30 GB + your files | 50 GB + your files |

- *Without optional parts*: files, photos, calendar, media with direct play, the plugins. This is
  what the one-line install starts.
- *With everything*: also office (OnlyOffice Docs), the media worker (transcoding) and faces /
  search by image (the full install, see [installation](#full-install-recommended)).
- The full install builds the platform from source: keep **2 GB RAM free** during the first run.
- Cluster (3 nodes): per node about the same, plus 150-250 MB for PostgreSQL/Patroni.
- Local AI (assistant): the model decides, e.g. qwen3:0.6b ≈ 0.5 GB, 8B models ≈ 5-6 GB RAM/VRAM.

| Software | |
|---|---|
| Linux | Docker 24+ with Compose v2 (the installer offers to install it); Debian 12/13 or Ubuntu 22.04+ recommended |
| Windows | Windows 10/11 with Docker Desktop (WSL 2); Windows itself needs RAM too: 4 GB minimum, 8 GB recommended |

## One-line install (Linux and Windows)

Linux (amd64 or arm64, as root or a user with sudo):

```bash
curl -fsSL https://docs.jbogaert.be/media/install.sh | bash
```

Windows (PowerShell, with Docker Desktop):

```powershell
irm https://docs.jbogaert.be/media/install.ps1 | iex
```

The script checks the machine against the requirements above, offers to install Docker (Linux:
the official get.docker.com script, `NONINTERACTIVE=1` agrees without asking; Windows: Docker
Desktop with winget), puts `compose.yaml` and a `.env` with random secrets in
`/opt/media` (Windows: `%USERPROFILE%\media`)
and starts the platform from the prebuilt image. An existing `.env` is never overwritten, so the
same command updates the platform. This gives the core (files, plugins); for office and the
media worker use the full install below.

For the plugin *Virus scan* add ClamAV (about 1 GB RAM extra): `curl … | VIRUSSCAN=aan bash`
(Windows: `$env:VIRUSSCAN = "aan"` before the command), or put `VIRUSSCAN=aan` in `.env` and run
the command again. ClamAV first downloads its virus definitions (a few minutes); then turn on the
plugin in *Admin → Plugins*. `VIRUSSCAN=uit` removes the container again.

The messages follow the system language (Dutch on a Dutch system, English otherwise);
`INSTALL_LANG=nl` or `INSTALL_LANG=en` chooses. With Dutch the new `.env` gets
`DEFAULT_LOCALE=nl`. The image exists for amd64 and arm64 (Raspberry Pi 4/5 with a 64-bit OS).

For a full server, Debian 12/13 or Ubuntu 22.04+ (a VM, a bare-metal server, or an unprivileged
Proxmox LXC with *nesting* and *keyctl* enabled). Data of the full install lives in
`/tank/platform` if `/tank` is mounted, otherwise in `/opt/platform/data/platform`.

## Full install (recommended)

As root, in the console of the machine:

```bash
apt update && apt install -y curl
curl -fsSL https://raw.githubusercontent.com/jbogaert-labs/media/main/infra/single/install.sh | bash
```

The script installs Docker, builds the platform from source and starts it with OnlyOffice (office)
and the media worker (ffmpeg) next to it. It also sets up **self-update** (see
[Updating](updating.md)). Settings are kept in `/opt/platform/.env`; running the script again
updates the platform and keeps settings and data.

Options, put before `bash` (e.g. `curl … | PORT=8080 bash`); `aan`/`uit` may also be written `on`/`off`:

| Variable | Meaning |
|---|---|
| `PORT`, `HTTPS_PORT` | ports on the host (default 80 and 443) |
| `OFFICE=uit` | no OnlyOffice |
| `ANALYSE=uit`, `BEELD=uit` | no faces / no search by image (no model download) |
| `PLAATSEN=uit` | no place names for photos |
| `ZELFUPDATE=uit` | no one-click self-update |
| `VIRUSSCAN=aan` | ClamAV for the plugin *Virus scan* (about 1 GB RAM) |
| `INSTALL_LANG=en` | English output (default: `DEFAULT_LOCALE`, else English if the system language is English, else Dutch) |

## By hand (Docker Compose, prebuilt image)

With [`deploy/compose.yaml`](https://github.com/jbogaert-labs/media/blob/main/deploy/compose.yaml):

Or by hand, with [`deploy/compose.yaml`](https://github.com/jbogaert-labs/media/blob/main/deploy/compose.yaml):

```bash
mkdir platform && cd platform
curl -fsSLO https://raw.githubusercontent.com/jbogaert-labs/media/main/deploy/compose.yaml
docker compose up -d
```

Pin a version with `PLATFORM_IMAGE=ghcr.io/<owner>/<repo>:v1.2.3` in `.env`. Update with
`docker compose pull && docker compose up -d`.

## Cluster

Three nodes with PostgreSQL (Patroni), SeaweedFS and a floating IP are managed by
[ClusterForge](https://github.com/jbogaert-labs/clusterforge) (template *media-platform*). There you
update through ClusterForge, not from the platform: see [Updating](updating.md#with-clusterforge).
