# Configuration

Most settings are in the web interface under **Admin**. Server settings are in
`/opt/platform/.env` (full install) or `.env` next to `compose.yaml` (quick start); after a
change run the install script again, or `docker compose up -d`.

## HTTPS

**Directly from the internet**: point your domain (A record) to your public IP and forward ports
**80 and 443** to the server. Enter the domain under *Admin → Overview → HTTPS*. The platform
requests a Let's Encrypt certificate itself and renews it in time. *Test mode* uses the Let's
Encrypt staging environment first.

**Behind a reverse proxy** (e.g. Nginx Proxy Manager): leave HTTPS empty in Admin and set

```ini
TRUSTED_PROXIES=192.0.2.10       # address(es) or subnet of the proxy, comma separated
```

Create a proxy host to `http://<server>:<PORT>` with **WebSockets** on (the office editor uses
them). Only from these addresses does the platform trust `X-Forwarded-For`/`-Proto`.

## First admin (setup code)

As long as there is no account, creating the first admin needs a one-time **setup code**. The
installer prints it at the end; it is also in the app log (`docker compose logs platform`) and
`python -m app.cli setup-code` in the app container shows it again. It is used up once the admin
exists. `PLATFORM_SETUP_CODE=<code>` sets your own code. Signing in locally (password + 2FA)
always keeps working; SSO is only an addition and never creates the first admin.

## Language

Everyone picks their own language in the account menu (top right). The **default language of the
installation** (for people who did not choose yet, and on the sign-in page) is set under
*Admin → Overview → Branding → Default language*, or with `PLATFORM_DEFAULT_LOCALE=en|nl`
(`DEFAULT_LOCALE` in the quick start `.env`). Without either, the browser's language is used,
otherwise English.

## Plugins

*Admin → Plugins* lists every plugin with its settings. Built-in plugins are on by default;
plugins with a download (e.g. the editors) are installed with one click. Turning a plugin off
never deletes data.

## Branding

*Admin → Overview → Branding*: your own logo, sign-in background and accent colour.

## Important `.env` keys

| Key | Default | Meaning |
|---|---|---|
| `DATA_ROOT` | `/tank/platform` or `/opt/platform/data/platform` | where all data lives |
| `PORT` / `HTTPS_PORT` | `80` / `443` | ports on the host |
| `TRUSTED_PROXIES` | empty | reverse proxy addresses |
| `SECURE_COOKIES` | `false` | `true` when served over https |
| `MAX_UPLOAD_BYTES` | 50 GiB | largest upload |
| `HEALTH_TOKEN` | empty | token for `/health/details` and `/metrics` (monitoring) |
| `ALERT_MAIL` / `ALERT_SMTP` | empty | email on a system problem to these addresses, via this relay (`host:port`; empty = relay of the plugin Mail) |
| `ALERT_HEARTBEAT_URL` | empty | a ping every minute (healthchecks.io, Uptime Kuma) that alerts you when everything is down |
| `OFFICE`, `ANALYSE`, `BEELD`, `PLAATSEN`, `ZELFUPDATE` | `aan` | optional parts (`aan`/`uit`) |
