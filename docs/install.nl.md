# Installatie

Er zijn drie manieren: met één regel, de volledige installatie en met de hand. Ze starten het
platform op poort 80 (Windows: 8080); bij het eerste bezoek maak je het
beheerdersaccount aan met de eenmalige **setup-code** die de installatie aan het eind toont (hij
staat ook in het log van de app: `docker compose logs platform`; `python -m app.cli setup-code`
in de container toont hem opnieuw), en zet je tweestapsverificatie aan (verplicht: houd een authenticator-app
zoals Aegis of Google Authenticator bij de hand). Doe dat **voordat** je de poort in je router
openzet.

## Wat je nodig hebt

Gemeten op verse installaties (Debian 13 LXC, december 2026): in rust gebruikt het platform zonder
optionele onderdelen ongeveer **400 MB RAM** en **2,5 GB schijf**, plus je bestanden.

| | Zonder optionele onderdelen | | Met alles | |
|---|---|---|---|---|
| | **Minimum** | **Aanbevolen** | **Minimum** | **Aanbevolen** |
| CPU (amd64 of arm64) | 2 cores | 4 cores | 2 cores | 4 cores |
| RAM | 1 GB | 4 GB | 4 GB | 8 GB |
| Schijf | 10 GB + je bestanden | 20 GB + je bestanden | 30 GB + je bestanden | 50 GB + je bestanden |

- *Zonder optionele onderdelen*: bestanden, foto's, agenda, media met direct afspelen, de plugins.
  Dat start de installatie met één regel.
- *Met alles*: ook office (OnlyOffice Docs), de mediaworker (omzetten) en gezichten / zoeken op
  beeld (de volledige installatie, zie [installatie](#volledige-installatie-aanbevolen)).
- De volledige installatie bouwt het platform uit de broncode: houd bij de eerste keer **2 GB RAM
  vrij**.
- Cluster (3 nodes): per node ongeveer hetzelfde, plus 150-250 MB voor PostgreSQL/Patroni.
- Lokale AI (assistent): het model bepaalt het, bv. qwen3:0.6b ≈ 0,5 GB, 8B-modellen ≈ 5-6 GB RAM/VRAM.

| Software | |
|---|---|
| Linux | Docker 24+ met Compose v2 (het installatiescript biedt aan het te installeren); Debian 12/13 of Ubuntu 22.04+ aanbevolen |
| Windows | Windows 10/11 met Docker Desktop (WSL 2); Windows zelf heeft ook RAM nodig: minimum 4 GB, aanbevolen 8 GB |

## Installeren met één regel (Linux en Windows)

Linux (amd64 of arm64, als root of een gebruiker met sudo):

```bash
curl -fsSL https://docs.jbogaert.be/media/install.sh | bash
```

Windows (PowerShell, met Docker Desktop):

```powershell
irm https://docs.jbogaert.be/media/install.ps1 | iex
```

Het script toetst de machine aan de vereisten hierboven, biedt aan Docker te installeren (Linux:
het officiële script van get.docker.com, `NONINTERACTIVE=1` zegt ja zonder te vragen; Windows:
Docker Desktop via winget), zet `compose.yaml` en een `.env` met willekeurige geheimen in
`/opt/media` (Windows: `%USERPROFILE%\media`)
en start het platform uit het kant-en-klare image. Een bestaande `.env` wordt nooit
overschreven, dus hetzelfde commando werkt het platform ook bij. Zo krijg je de kern
(bestanden, plugins); voor office en de mediaworker gebruik je de volledige installatie hieronder.

Voor de plugin *Virusscan* komt ClamAV erbij (ongeveer 1 GB RAM extra): `curl … | VIRUSSCAN=aan bash`
(Windows: `$env:VIRUSSCAN = "aan"` vóór het commando), of zet `VIRUSSCAN=aan` in `.env` en voer
het commando opnieuw uit. ClamAV haalt eerst zijn virusdefinities op (enkele minuten); zet daarna
de plugin aan in *Beheer → Plugins*. `VIRUSSCAN=uit` haalt de container weer weg.

De meldingen volgen de taal van het systeem (Nederlands op een Nederlandstalig systeem, anders
Engels); `INSTALL_LANG=nl` of `INSTALL_LANG=en` kiest zelf. Met Nederlands krijgt de nieuwe
`.env` meteen `DEFAULT_LOCALE=nl`. Het image bestaat voor amd64 en arm64 (Raspberry Pi 4/5 met
een 64-bit OS).

Voor een volledige server: Debian 12/13 of Ubuntu 22.04+ (een VM, een server, of een
unprivileged Proxmox-LXC met *nesting* en *keyctl* aan). De data van de volledige installatie
staat in `/tank/platform` als `/tank` gekoppeld is, anders in `/opt/platform/data/platform`.

## Volledige installatie (aanbevolen)

Als root, in de console van de machine:

```bash
apt update && apt install -y curl
curl -fsSL https://raw.githubusercontent.com/jbogaert-labs/media/main/infra/single/install.sh | bash
```

Het script installeert Docker, bouwt het platform uit de broncode en start het, met OnlyOffice
(office) en de mediaworker (ffmpeg) ernaast. Het zet ook de **zelfupdate** klaar (zie
[Bijwerken](updating.md)). Instellingen staan in `/opt/platform/.env`; het script opnieuw
draaien werkt het platform bij en houdt instellingen en data.

Opties, vóór `bash` (bv. `curl … | PORT=8080 bash`); `aan`/`uit` mag ook `on`/`off` zijn:

| Variabele | Betekenis |
|---|---|
| `PORT`, `HTTPS_PORT` | poorten op de host (standaard 80 en 443) |
| `OFFICE=uit` | geen OnlyOffice |
| `ANALYSE=uit`, `BEELD=uit` | geen gezichten / geen zoeken op beeld (geen model ophalen) |
| `PLAATSEN=uit` | geen plaatsnamen bij foto's |
| `ZELFUPDATE=uit` | geen zelfupdate met één klik |
| `VIRUSSCAN=aan` | ClamAV voor de plugin *Virusscan* (ongeveer 1 GB RAM) |
| `INSTALL_LANG=en` | uitvoer in het Engels (standaard: `DEFAULT_LOCALE`, anders Engels als het systeem Engels is, anders Nederlands) |

## Met de hand (Docker Compose, kant-en-klaar image)

Met [`deploy/compose.yaml`](https://github.com/jbogaert-labs/media/blob/main/deploy/compose.yaml):

Of met de hand, met [`deploy/compose.yaml`](https://github.com/jbogaert-labs/media/blob/main/deploy/compose.yaml):

```bash
mkdir platform && cd platform
curl -fsSLO https://raw.githubusercontent.com/jbogaert-labs/media/main/deploy/compose.yaml
docker compose up -d
```

Een vaste versie: `PLATFORM_IMAGE=ghcr.io/<owner>/<repo>:v1.2.3` in `.env`. Bijwerken:
`docker compose pull && docker compose up -d`.

## Cluster

Drie nodes met PostgreSQL (Patroni), SeaweedFS en een zwevend IP beheert
[ClusterForge](https://github.com/jbogaert-labs/clusterforge) (template *media-platform*). Daar werk
je bij via ClusterForge, niet vanuit het platform: zie [Bijwerken](updating.md#met-clusterforge).
