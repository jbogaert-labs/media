# Configuratie

De meeste instellingen staan in de webinterface onder **Beheer**. Serverinstellingen staan in
`/opt/platform/.env` (volledige installatie) of `.env` naast `compose.yaml` (snelle start); na een
wijziging het installatiescript opnieuw draaien, of `docker compose up -d`.

## HTTPS

**Rechtstreeks vanaf internet**: laat je domein (A-record) naar je publieke IP wijzen en stuur
poort **80 en 443** door naar de server. Vul het domein in bij *Beheer → Overzicht → HTTPS*. Het
platform vraagt zelf een certificaat aan bij Let's Encrypt en vernieuwt het op tijd. *Testmodus*
probeert eerst de testomgeving van Let's Encrypt.

**Achter een reverse proxy** (bv. Nginx Proxy Manager): laat HTTPS leeg in Beheer en zet

```ini
TRUSTED_PROXIES=192.0.2.10       # adres(sen) of subnet van de proxy, met komma's
```

Maak een proxy host naar `http://<server>:<PORT>` met **WebSockets** aan (de editor van office
gebruikt ze). Alleen van die adressen gelooft het platform `X-Forwarded-For`/`-Proto`.

## Eerste beheerder (setup-code)

Zolang er nog geen account is, vraagt het aanmaken van de eerste beheerder een eenmalige
**setup-code**. De installatie toont hem aan het eind; hij staat ook in het log van de app
(`docker compose logs platform`) en `python -m app.cli setup-code` in de container van de app
toont hem opnieuw. Zodra de beheerder bestaat, is hij op. Met `PLATFORM_SETUP_CODE=<code>` kies je
zelf een code. Lokaal inloggen (wachtwoord + 2FA) blijft altijd werken; SSO is alleen een
aanvulling en maakt nooit de eerste beheerder.

## Taal

Iedereen kiest zijn eigen taal in het accountmenu (rechtsboven). De **standaardtaal van de
installatie** (voor wie nog niets koos, en op de inlogpagina) kies je in *Beheer → Overzicht →
Huisstijl → Standaardtaal*, of met `PLATFORM_DEFAULT_LOCALE=nl|en` (`DEFAULT_LOCALE` in de `.env`
van de snelle start). Zonder allebei: de taal van de browser, anders Engels.

## Plugins

*Beheer → Plugins* toont elke plugin met zijn instellingen. Ingebouwde plugins staan standaard
aan; plugins met een download (bv. de editors) installeer je met één klik. Uitzetten wist nooit
gegevens.

## Huisstijl

*Beheer → Overzicht → Huisstijl*: een eigen logo, achtergrond van de inlogpagina en accentkleur.

## Belangrijke sleutels in `.env`

| Sleutel | Standaard | Betekenis |
|---|---|---|
| `DATA_ROOT` | `/tank/platform` of `/opt/platform/data/platform` | waar alle data staat |
| `PORT` / `HTTPS_PORT` | `80` / `443` | poorten op de host |
| `TRUSTED_PROXIES` | leeg | adressen van de reverse proxy |
| `SECURE_COOKIES` | `false` | `true` als het via https gaat |
| `MAX_UPLOAD_BYTES` | 50 GiB | grootste upload |
| `HEALTH_TOKEN` | leeg | token voor `/health/details` en `/metrics` (monitoring) |
| `ALERT_MAIL` / `ALERT_SMTP` | leeg | mail bij een systeemprobleem naar deze adressen, via deze relay (`host:poort`; leeg = relay van de plugin Mail) |
| `ALERT_HEARTBEAT_URL` | leeg | elke minuut een ping (healthchecks.io, Uptime Kuma) die meldt als alles plat ligt |
| `OFFICE`, `ANALYSE`, `BEELD`, `PLAATSEN`, `ZELFUPDATE` | `aan` | onderdelen (`aan`/`uit`) |
