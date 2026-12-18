# Veelgestelde vragen

**Ik ben mijn wachtwoord of mijn 2FA-telefoon kwijt.**
Klik op de inlogpagina op *Wachtwoord vergeten of kan niet inloggen?*. Je krijgt een code; de
beheerder draait
`docker exec -it $(docker ps -qf label=com.docker.compose.service=platform) python -m app.cli reset-account <code>`
en geeft je een tijdelijk wachtwoord.

**Kan het zonder domein?**
Ja. In je eigen netwerk werkt het op `http://<ip>`. Voor toegang van buiten heb je een domein
nodig voor HTTPS, of een reverse proxy.

**Hoe verander ik de taal?**
Accountmenu (rechtsboven) → Taal. De standaard voor de installatie staat in
*Beheer → Overzicht → Huisstijl*.

**Werkt het op een Raspberry Pi?**
Ja, het image bestaat voor arm64 (een Pi 4/5 met een 64-bit OS en minstens 4 GB). Office,
gezichten en media omzetten vragen wel een sterkere machine. *Vertalen (eigen motor)* werkt ook op
arm64, maar is daar trager.

**Waarom zie ik geen knop om bij te werken?**
Ofwel beheert ClusterForge de installatie (werk daar bij), ofwel gebruik je de snelle start
(`docker compose pull`), ofwel is het installatiescript nog niet gedraaid sinds de zelfupdate
erbij kwam (draai het één keer opnieuw).

**Waar staan de logboeken?**
`docker compose logs platform` in `/opt/platform/src/infra/single` (met
`--env-file /opt/platform/.env`), en *Beheer → Taken* voor achtergrondtaken.

**Hoe meld ik een fout of een beveiligingsprobleem?**
Fouten: een GitHub-issue met het sjabloon. Beveiligingsproblemen: privé, zie
[SECURITY.md](https://github.com/jbogaert-labs/media/blob/main/SECURITY.md).

**Wat is de licentie?**
De [GNU Affero General Public License v3.0](https://github.com/jbogaert-labs/media/blob/HEAD/LICENSE).
Gebruik, wijzig en deel het vrij; bied je een aangepaste versie via een netwerk aan anderen aan,
bied hen dan ook de broncode daarvan aan.
