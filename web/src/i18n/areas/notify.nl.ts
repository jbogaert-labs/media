// Meldingen (BACKLOG punt 7): het belletje bovenaan (notify/).
export default {
  bell: "Meldingen, {n} ongelezen",
  title: "Meldingen",
  empty: "Geen meldingen.",
  allRead: "Alles gelezen",
  remove: "Weghalen",
  share: "{by} deelde “{name}” met je",
  newDevice: "Nieuwe aanmelding op je account vanaf {device}. Was jij dat niet? Wijzig je wachtwoord.",
  deviceOn: "{browser} op {os}",
  unknownDevice: "een onbekend apparaat",
  quota: "Je opslag is voor {percent}% vol",
  request: {
    approved: "Je verzoek “{title}” is goedgekeurd",
    declined: "Je verzoek “{title}” is afgewezen",
    available: "“{title}” staat klaar om te kijken",
  },
  // BACKLOG punt 15: een taak die jij startte is klaar of mislukt
  // BACKLOG punt 16: alleen voor beheerders
  disk: "De datadisk van {node} is voor {percent}% vol",
  task: {
    whisper: "Ondertitels",
    upscale: "Upscaling",
    camera: "Camera-clip",
    done: "{what} klaar: “{title}”",
    failed: "{what} mislukt: “{title}”",
  },
  // BACKLOG punt 33: een nieuwe opmerking onder iets dat je ziet
  comment: "{by} schreef bij “{name}”: {text}",
  mention: "{by} noemde je bij “{name}”: {text}",
  // Inzichten: een drempel is overschreden of weer normaal (alleen beheerders)
  insight: { firing: "Inzichten: {name}{node} ({value})", resolved: "Inzichten: {name}{node} is weer normaal ({value})", on: " op {node}" },
  reminder: "Herinnering: {title}, {when} ({calendar})",
  // Meldingencentrum (UX 1-12)
  download: { done: "Download klaar: {release} staat in {where}", failed: "Download mislukt: {release}" },
  virus: "Virusscan: in “{name}” zit {virus}",
  backup: {
    done: "Reservekopie gelukt ({where})",
    database: "Reservekopie van de database gelukt",
    plain: "Reservekopie gelukt",
    failed: "Reservekopie mislukt",
  },
  // Plugin camera: beweging op een camera met "melding" aan
  camera: "Beweging op camera {camera}",
  // Plugin camera: een camera of de opnemer is al 5 minuten onbereikbaar, of weer terug
  cameraOffline: "Camera {camera} onbereikbaar sinds {since}",
  cameraBack: "Camera {camera} is weer bereikbaar",
  recorderOffline: "De camera-opnemer is onbereikbaar sinds {since}",
  recorderBack: "De camera-opnemer is weer bereikbaar",
  damaged: "Beschadigde bestanden in media: {count} (nieuw: {names})",
  damagedStarted: "; opnieuw downloaden is gestart",
  damagedPaused: "; automatisch herstel staat op pauze (te veel tegelijk)",
  damagedResolved: "Geen beschadigde bestanden meer in media",
  upscalerGpu: "AI-upscaling wacht: geen bruikbare GPU ({reason}). Er wordt niets opgepakt tot de GPU werkt.",
  meldingenSilent: "Meldingscentrum: al {uren} uur niets ontvangen van {kanaal}",
  // Plugin websites: een gevolgde website is veranderd
  website: "Website veranderd: {title}",
  gear: "Uitrusting “{name}” staat op {km} km (grens {limit} km): tijd om te vervangen?",
  // Plugin taken: iemand wees je een taak toe in een gedeelde lijst
  todo: "{by} wees je een taak toe: “{title}” ({list})",
  // Plugin boeken: een gevolgde schrijver heeft een nieuw boek (deel 2, 13-12)
  book: { one: "Nieuw boek van {author}: “{title}”", more: "{count} nieuwe boeken van {author}, o.a. “{title}”" },
  // Plugin webscraper: nieuwe (of gewijzigde) items
  scrape: {
    new: "Webscraper “{name}”: {new} nieuw",
    changed: "Webscraper “{name}”: {new} nieuw, {changed} gewijzigd",
  },
  // Plugin overdracht: iemand downloadde of stuurde iets (met "melding" aan)
  transfer: {
    download: "Overdracht “{title}”: {name} gedownload",
    upload: "Overdracht “{title}”: {name} ontvangen",
    expiring: "Overdracht “{title}” verloopt binnen een dag",
    ended: "Overdracht “{title}” is afgelopen (op of verlopen)",
  },
  // Plugins thuis-*: een herinnering (onderhoud, water geven, garantie, betaling, …)
  // Plugin weer: waarschuwing, eigen drempel, ochtendsamenvatting of advies (tekst van de server)
  // Systeemwacht: een probleem van /beheer (alleen beheerders), of weer in orde
  systeem: { open: "Systeem: {text}", down: "Platform plat: {text}", resolved: "Systeem weer in orde: {text}" },
  weer: { open: "{title}: {text}", resolved: "Voorbij: {title}" },
  thuis: { today: "Vandaag: {title}", soon: "{title} op {due}", late: "Te laat: {title} (sinds {due})" },
  // Plugin gesprekken: een nieuw bericht of een oproep
  chat: { one: "{from}: {text}", group: "{from} in {group}: {text}" },
  call: {
    audio: "{from} belt je",
    video: "{from} belt je met video",
    group: "{from} belt in {group}",
    missed: "Gemiste oproep van {from}",
  },
  filter: { label: "Soort meldingen", all: "Alles", system: "Systeem", people: "Mensen" },
  test: "Testmelding: je meldingen komen aan",
  unknown: "Melding",
};
