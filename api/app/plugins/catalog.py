"""De catalogus van plugins (docs/plugins.md): welke plugins er zijn, en voor een plugin met
download waar zijn bestanden vandaan komen.

Een plugin hier toevoegen is de enige manier om er een te maken: geen code van derden. Een
ingebouwde plugin (zonder `asset`) staat standaard geïnstalleerd en aan, zodat bijwerken niets
uitzet wat er al was. Een plugin met download staat standaard niet geïnstalleerd.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

Category = Literal["editor", "integratie", "functie"]
# Waar een plugin staat (tabbladbalk, testronde 8/12): een van de categorieën van het hoofdmenu,
# of "systeem" (geen eigen plek in het menu, of in Beheer). Beheer → Plugins groepeert erop; het
# menu en de launcher zetten de pagina's van de plugin in die categorie, onder de kop `subgroup`.
# Jonas 8-12: Werkplaats werd Studio (de editors) en Tools; de Browser is een eigen tabblad, later
# die dag ook Camera's.
Menu = Literal[
    "start",
    "bestanden",
    "communicatie",
    "media",
    "camera",
    "thuis",
    "studio",
    "tools",
    "browser",
    "jarvis",
    "systeem",
]
# De koppen binnen een categorie (leeg: zonder kop; die staan bovenaan)
SUBGROUPS: dict[str, tuple[str, ...]] = {
    "thuis": ("huishouden", "keuken", "geld"),
    # Zoals de soorten op de pagina Studio (web/src/crafts/CraftsPage.tsx)
    "studio": ("document", "image", "video", "3d"),
    "tools": ("netwerk", "web"),
}

_STORYTOLD = "https://github.com/storytold"


@dataclass(frozen=True)
class Asset:
    """Een zip-bestand met een statische site (of andere bestanden) dat de server bij het
    installeren ophaalt en controleert. Een andere versie is een bewuste wijziging hier: versie,
    adres en sha256 samen."""

    version: str
    url: str
    sha256: str
    # Ongeveer, voor /beheer (bytes van de download)
    size: int
    # De map in de zip waarin de bestanden staan ("" = de zip zelf)
    root: str = ""
    # Bestanden die er na het uitpakken moeten zijn (relatief aan root)
    required: tuple[str, ...] = ("index.html",)
    # Bestanden die weg mogen (bv. .htaccess van een Apache-server)
    drop: tuple[str, ...] = (".htaccess", "_headers")
    # Achtervoegsels die er ook gzip naast krijgen (de server stuurt .gz als de browser het kan)
    gzip: tuple[str, ...] = (".wasm", ".js", ".html")


@dataclass(frozen=True)
class Option:
    """Een instelling van een plugin (Beheer → Plugins). De waarde staat in de stand van de
    plugin (setting "plugins", onder "options"); zonder waarde geldt `default`."""

    key: str
    label: str
    label_en: str
    kind: Literal["text", "url", "number", "bool", "secret"] = "text"
    default: str | int | bool = ""
    help: str = ""
    help_en: str = ""
    # "module:functie" die (settings, stand, host in de adresbalk) krijgt en teruggeeft wat er
    # geldt als het veld leeg blijft; Beheer → Plugins toont het grijs in het lege veld
    auto: str = ""


# Vaste haakpunten (docs/plugins.md, richtlijn 3): de kern vraagt `plugins.hooks(state, punt)`
# en krijgt alleen die van plugins die aan staan, pas dan geïmporteerd.
# - torrent_search: een zoekbron voor Media → Torrents (app/arr/torrents.py, `Source`)
# - notification_added: na een nieuwe melding (app/notify.py); de haak krijgt (stand, engine,
#   gebruikers, soort, params, link) en geeft een coroutine terug om op de achtergrond te
#   draaien, of None als hij niets te doen heeft (zo kost hij zonder instellingen niets)
HookPoint = Literal[
    "torrent_search",
    "app_password_created",
    "password_verified",
    "notification_added",
    "agenda_source",
    # Boodschappen op een lijst zetten (Thuis → Recepten → naar de boodschappenlijst): de plugin
    # boodschappen neemt het over van de eenvoudige lijst van Thuis
    "shopping_add",
    # Ondertitelbronnen naast OpenSubtitles (app/arr/subs.py, bugfixronde 1 van 8/12): de haak
    # krijgt de instellingen van de plugin en geeft een lijst bronnen (app/arr/subsource.Source)
    "subtitle_source",
    # Een eigen hostnaam (Plugin.own_host_option): elk verzoek voor die naam gaat naar de haak,
    # nooit naar de API of de web-app (main.OwnHosts), ook de WebSockets (app/office/tunnel.py).
    # De haak is een ASGI-app met upgrade/admit/still/forget_login/forget_user/idle_seconds
    "own_host",
    # Printen via de eigen SMB-server (plugin printserver): de haak heeft printer(session,
    # user_id, share), any_printer(session, user_id) en submit(session, user_id, printer, pad,
    # titel, ip); zie app/printserver/smbprint.py
    "smb_printer",
]


# Wat een plugin mag of gebruikt (alleen ter info in /beheer; de code van een plugin is van ons
# en nagekeken, de rechten zijn er om te tonen wat aanzetten betekent)
Permission = Literal[
    "bestanden-lezen", "bestanden-schrijven", "netwerk", "gpu", "achtergrond", "beheer"
]


@dataclass(frozen=True)
class Plugin:
    """Het manifest van één plugin (docs/plugins.md, "Manifest")."""

    id: str
    category: Category
    # Verplicht, zodat een nieuwe plugin meteen in de juiste groep van het menu landt
    menu: Menu
    # Wat /beheer toont (de web-app kiest op taal)
    name: str = ""
    description: str = ""
    name_en: str = ""
    description_en: str = ""
    # De versie van de plugin zelf (een ingebouwde volgt het platform: "")
    version: str = ""
    asset: Asset | None = None
    # Plugins die aan moeten staan voor deze (bv. een blok dat op een andere plugin bouwt)
    requires: tuple[str, ...] = field(default_factory=tuple)
    # Routers als "module:naam". Ze worden pas geïmporteerd en gekoppeld als de plugin aan staat
    # (app/plugins/runtime.py); uit = geen import, geen route.
    routers: tuple[str, ...] = field(default_factory=tuple)
    # Achtergrondtaken als "module:naam": een async functie (settings) -> None die blijft lopen
    # tot ze geannuleerd wordt. Alleen terwijl de plugin aan staat; een fout stopt alleen haar.
    tasks: tuple[str, ...] = field(default_factory=tuple)
    permissions: tuple[Permission, ...] = field(default_factory=tuple)
    # Haakpunten als (punt, "module:naam"); uit = niet geïmporteerd
    hooks: tuple[tuple[HookPoint, str], ...] = field(default_factory=tuple)
    # Instellingen die /beheer toont
    options: tuple[Option, ...] = field(default_factory=tuple)
    # Ingebouwd maar standaard uit (bv. iets dat een poort opent): eerst bewust aanzetten
    off_by_default: bool = False
    # Alembic-revisies van deze plugin. Ze staan in de gewone keten (één head): de tabellen
    # blijven er als de plugin uit staat, zodat er nooit data verloren gaat.
    migrations: tuple[str, ...] = field(default_factory=tuple)
    # De sleutel van de optie (een url) met het eigen adres van de plugin (haakpunt own_host): de
    # hostnaam daarvan is van de plugin zolang hij aan staat. Leeg: geen eigen hostnaam.
    own_host_option: str = ""
    # De kop binnen de categorie van `menu` (SUBGROUPS); leeg: zonder kop
    subgroup: str = ""
    # Eigen mappen onder data_dir (plugins.state_dir): het platform zet ze klaar bij het aanzetten
    # en Platform bijwerken maakt ze in het cluster met eigenaar 10001 (bugfixronde 8/12, punt 1;
    # api/tests/test_plugins.py controleert dat het script ze kent)
    data_dirs: tuple[str, ...] = ()
    # De sleutel van de optie (een http(s)-adres) die de web-app in een iframe toont (plugins
    # home-assistant en homepage, bugfixronde 8/12 punt 18; gaming, Jonas 8-12): zolang de plugin
    # aan staat, komt de origin daarvan in frame-src van de CSP (plugins.frame_sources,
    # main.web_csp). Leeg: niets.
    frame_option: str = ""

    @property
    def experimental(self) -> bool:
        """Nog niet stabiel (label 'Experimental' in Beheer → Plugins): alles wat niet in STABLE
        staat, dus ook elke nieuwe plugin tot hij daar bewust bij komt."""
        return self.id not in STABLE

    @property
    def builtin(self) -> bool:
        """Zit de code helemaal in het image (geen download)?"""
        return self.asset is None

    @property
    def default_on(self) -> bool:
        """Zonder rij in de stand: ingebouwd = geïnstalleerd en aan (behalve off_by_default:
        geïnstalleerd maar uit), met download = niet."""
        return self.builtin and not self.off_by_default


# Stabiele plugins (Jonas 14/12, GitHub-startpagina): al langer in dagelijks gebruik en uitgerold.
# De rest krijgt in de app het label 'Experimental' (kan nog veranderen of verdwijnen). Een plugin
# komt hier pas bij als hij een tijd zonder grote wijzigingen draait.
STABLE: frozenset[str] = frozenset(
    {
        "nas",
        "nas-shares",
        "nas-sftp",
        "agenda",
        "dashboard",
        "inzichten",
        "uitleg",
        "apps",
        "iptv",
        "sport",
        "youtube",
        "lidarr",
        "upscale",
        "mediabeheer",
        "tpb",
        "filminfo",
        "muziekmappen",
        "whisper",
        "ondertitelbronnen",
        "statusadres",
        "gezichten",
        "tools",
        "nextcloud",
        "blobinfo",
        "virusscan",
        "ntfy-media",
        "ntfy",
    }
)

# De plugins, in de volgorde van /beheer. Elke ombouw van een bestaande feature voegt hier zijn
# regel toe (docs/plugins.md, "Volgorde van het werk").
PLUGINS: tuple[Plugin, ...] = (
    # Video monteren in de browser: FilmCraft (github.com/storytold/filmcraft, MIT of Apache-2.0).
    # De naam en het logo van ArtCraft gebruiken we niet. Web: web/src/tools/video.
    Plugin(
        id="video-edit",
        category="editor",
        menu="studio",
        subgroup="video",
        name="Video monteren",
        name_en="Video editing",
        description="Video's en clips knippen en monteren in de browser (FilmCraft). Opent en "
        "bewaart in Bestanden; de server doet niets.",
        description_en="Cut and edit videos and clips in the browser (FilmCraft). Opens and "
        "saves in Files; the server does nothing.",
        version="0.21.0",
        asset=Asset(
            version="0.21.0",
            url="https://github.com/storytold/filmcraft/releases/download/v0.21.0/"
            "filmcraft-web-0.21.0.zip",
            sha256="7d4106842646bcd68401a7ccab31cf129e2c3171ed7c18a58a5dfca891869a1f",
            size=23_520_826,
            root="filmcraft-web-0.21.0",
            required=("index.html", "filmcraft_web_bg.wasm"),
        ),
        routers=("app.routers.editors:video",),
        permissions=("bestanden-lezen", "bestanden-schrijven"),
    ),
    # Tekenen in de browser: VectorCraft (github.com/storytold/vectorcraft, MIT of Apache-2.0).
    # De wasm is groot (±200 MB uitgepakt): daarom een download, niet in het image.
    Plugin(
        id="vector-edit",
        category="editor",
        menu="studio",
        subgroup="image",
        name="Tekenen",
        name_en="Drawing",
        description="Vectortekeningen en logo's maken en bewerken (svg, eps, ai) in de browser "
        "(VectorCraft). Opent en bewaart in Bestanden.",
        description_en="Create and edit vector drawings and logos (svg, eps, ai) in the browser "
        "(VectorCraft). Opens and saves in Files.",
        version="0.25.1",
        asset=Asset(
            version="0.25.1",
            url="https://github.com/storytold/vectorcraft/releases/download/v0.25.1/"
            "vectorcraft-web-0.25.1.zip",
            sha256="30d177e3ca8aa37ed88ea2d3ea2518b52b1d96edc47e7b5cfbed3bc616515b53",
            size=68_668_329,
            root="vectorcraft-web-0.25.1",
        ),
        routers=("app.routers.editors:vector",),
        permissions=("bestanden-lezen", "bestanden-schrijven"),
    ),
    # De andere editors uit dezelfde familie (github.com/storytold, MIT of Apache-2.0;
    # docs/tools.md, "De andere editors"). Met de bridge ?host=parent: openen en opslaan in
    # Bestanden. Los: alleen in de browser. Versies en sha256 vast, nagekeken op 1-12-2026.
    Plugin(
        id="doc-edit",
        category="editor",
        menu="studio",
        subgroup="document",
        name="Tekstverwerker",
        name_en="Word processor",
        description=(
            "Word-documenten (docx, doc, odt, rtf) schrijven en opmaken in de browser "
            "(WordCraft). Opent en bewaart in Bestanden."
        ),
        description_en=(
            "Write and format Word documents (docx, doc, odt, rtf) in the browser (WordCraft). "
            "Opens and saves in Files."
        ),
        version="0.19.1",
        asset=Asset(
            version="0.19.1",
            url=f"{_STORYTOLD}/wordcraft/releases/download/v0.19.1/wordcraft-web-0.19.1.zip",
            sha256="4124c4979e85619f00c12129b87164c841befeffafd752ab07cfe6ddc02a051a",
            size=24_860_696,
            root="wordcraft-web-0.19.1",
        ),
        routers=("app.routers.editors:word",),
        permissions=("bestanden-lezen", "bestanden-schrijven"),
    ),
    Plugin(
        id="sheet-edit",
        category="editor",
        menu="studio",
        subgroup="document",
        name="Rekenblad",
        name_en="Spreadsheet",
        description=(
            "Rekenbladen (xlsx, xls, ods, csv) met formules in de browser (GridCraft). Opent en "
            "bewaart in Bestanden."
        ),
        description_en=(
            "Spreadsheets (xlsx, xls, ods, csv) with formulas in the browser (GridCraft). Opens "
            "and saves in Files."
        ),
        version="0.20.0",
        asset=Asset(
            version="0.20.0",
            url=f"{_STORYTOLD}/gridcraft/releases/download/v0.20.0/gridcraft-web-0.20.0.zip",
            sha256="0ae1cc078775c692fcdb1f034367024d56f41cd143d9e47086f1b63796f07e4e",
            size=14_452_431,
            root="gridcraft-web-0.20.0",
        ),
        routers=("app.routers.editors:sheet",),
        permissions=("bestanden-lezen", "bestanden-schrijven"),
    ),
    Plugin(
        id="slides-edit",
        category="editor",
        menu="studio",
        subgroup="document",
        name="Presentaties",
        name_en="Presentations",
        description=(
            "Presentaties (pptx, ppt) maken en geven in de browser (DeckCraft). Opent en bewaart "
            "in Bestanden."
        ),
        description_en=(
            "Make and give presentations (pptx, ppt) in the browser (DeckCraft). Opens and saves "
            "in Files."
        ),
        version="0.20.0",
        asset=Asset(
            version="0.20.0",
            url=f"{_STORYTOLD}/deckcraft/releases/download/v0.20.0/deckcraft-web-0.20.0.zip",
            sha256="43df09982a8472b7abf3519b9018c049f3b5024e77f7983ed7fd9644860e0551",
            size=14_201_850,
            root="deckcraft-web-0.20.0",
        ),
        routers=("app.routers.editors:slides",),
        permissions=("bestanden-lezen", "bestanden-schrijven"),
    ),
    Plugin(
        id="pdf-edit",
        category="editor",
        menu="studio",
        subgroup="document",
        name="PDF-editor",
        name_en="PDF editor",
        description=(
            "PDF's lezen, ordenen, aantekenen en bewerken in de browser (PdfCraft). Opent en "
            "bewaart in Bestanden."
        ),
        description_en=(
            "Read, organize, annotate and edit PDFs in the browser (PdfCraft). Opens and saves in"
            " Files."
        ),
        version="0.23.1",
        asset=Asset(
            version="0.23.1",
            url=f"{_STORYTOLD}/pdfcraft/releases/download/v0.23.1/pdfcraft-web-0.23.1.zip",
            sha256="8d21491560e09f699fe20f4925abd8c729e4162ce441e1fd14ace1e9c639afd3",
            size=49_206_799,
            root="pdfcraft-web-0.23.1",
        ),
        routers=("app.routers.editors:pdf",),
        permissions=("bestanden-lezen", "bestanden-schrijven"),
    ),
    Plugin(
        id="photo-edit",
        category="editor",
        menu="studio",
        subgroup="image",
        name="Foto bewerken",
        name_en="Photo editing",
        description=(
            "Lagen, maskers en retoucheren in de browser (PhotoCraft). "
            "Openen en opslaan: je pc of Bestanden."
        ),
        description_en=(
            "Layers, masks and retouching in the browser (PhotoCraft). "
            "Open and save: your computer or Files."
        ),
        version="0.23.1",
        asset=Asset(
            version="0.23.1",
            url=f"{_STORYTOLD}/photocraft/releases/download/v0.23.1/photocraft-web-0.23.1.zip",
            sha256="3a498eb517bca6cec89f9c6b1fc6448269a05428c8a3a4637c16817da157f03c",
            size=16_064_050,
            root="photocraft-web-0.23.1",
        ),
        routers=("app.routers.editors:photo",),
        permissions=(),
    ),
    Plugin(
        id="layout-edit",
        category="editor",
        menu="studio",
        subgroup="document",
        name="Opmaak",
        name_en="Layout",
        description=(
            "Folders, brochures en pagina's opmaken in de browser (DesignCraft). "
            "Openen en opslaan: je pc of Bestanden."
        ),
        description_en=(
            "Lay out flyers, brochures and pages in the browser (DesignCraft). "
            "Open and save: your computer or Files."
        ),
        version="0.22.0",
        asset=Asset(
            version="0.22.0",
            url=f"{_STORYTOLD}/designcraft/releases/download/v0.22.0/designcraft-web-0.22.0.zip",
            sha256="8c7359147ee37299e06c3b3a1bac14bdae28abe1f69f6c0a05522358959ddaa9",
            size=32_451_081,
            root="designcraft-web-0.22.0",
        ),
        routers=("app.routers.editors:layout",),
        permissions=(),
    ),
    Plugin(
        id="effects-edit",
        category="editor",
        menu="studio",
        subgroup="video",
        name="Effecten",
        name_en="Effects",
        description=(
            "Motion graphics en visuele effecten in de browser (EffectCraft). "
            "Openen en opslaan: je pc of Bestanden."
        ),
        description_en=(
            "Motion graphics and visual effects in the browser (EffectCraft). "
            "Open and save: your computer or Files."
        ),
        version="0.26.0",
        asset=Asset(
            version="0.26.0",
            url=f"{_STORYTOLD}/effectcraft/releases/download/v0.26.0/effectcraft-web-0.26.0.zip",
            sha256="90a61a506926a33ea283c4949bbb3eb0856373e91dae989dd5ce2b213e663c9a",
            size=28_492_575,
            root="effectcraft-web-0.26.0",
        ),
        routers=("app.routers.editors:effects",),
        permissions=(),
    ),
    Plugin(
        id="raw-edit",
        category="editor",
        menu="studio",
        subgroup="image",
        name="RAW ontwikkelen",
        name_en="RAW development",
        description=(
            "Foto's en RAW-bestanden ontwikkelen in de browser (LightCraft). "
            "Openen en opslaan: je pc of Bestanden."
        ),
        description_en=(
            "Develop photos and RAW files in the browser (LightCraft). "
            "Open and save: your computer or Files."
        ),
        version="0.22.0",
        asset=Asset(
            version="0.22.0",
            url=f"{_STORYTOLD}/lightcraft/releases/download/v0.22.0/lightcraft-web-0.22.0.zip",
            sha256="396e1bc37c89a9066aa11ecc7362aea3842fd9c4cb85c9f8d6e1f2143cd23d28",
            size=79_720_557,
            root="lightcraft-web-0.22.0",
        ),
        routers=("app.routers.editors:raw",),
        permissions=(),
    ),
    Plugin(
        id="audio-edit",
        category="editor",
        menu="studio",
        subgroup="video",
        name="Audio monteren",
        name_en="Audio editing",
        description=(
            "Audio opnemen, knippen en mixen in de browser (SoundCraft). "
            "Openen en opslaan: je pc of Bestanden."
        ),
        description_en=(
            "Record, cut and mix audio in the browser (SoundCraft). "
            "Open and save: your computer or Files."
        ),
        version="0.21.0",
        asset=Asset(
            version="0.21.0",
            url=f"{_STORYTOLD}/soundcraft/releases/download/v0.21.0/soundcraft-web-0.21.0.zip",
            sha256="ab702786b24d2fcfde729825b606500f7ff602bd5c41552599e052a82eadd4e7",
            size=11_978_345,
            root="soundcraft-web-0.21.0",
        ),
        routers=("app.routers.editors:audio",),
        permissions=(),
    ),
    Plugin(
        id="cad-edit",
        category="editor",
        menu="studio",
        subgroup="3d",
        name="CAD-tekenen",
        name_en="CAD drawing",
        description=(
            "Technische 2D-tekeningen maken in de browser (CADCraft). "
            "Openen en opslaan: je pc of Bestanden."
        ),
        description_en=(
            "Technical 2D drawings in the browser (CADCraft). "
            "Open and save: your computer or Files."
        ),
        version="0.21.0",
        asset=Asset(
            version="0.21.0",
            url=f"{_STORYTOLD}/cadcraft/releases/download/v0.21.0/cadcraft-web-0.21.0.zip",
            sha256="196dcb94489b088079790378ee331765d7abf4738da262563ceb08019b408ee3",
            size=17_897_992,
            root="cadcraft-web-0.21.0",
        ),
        routers=("app.routers.editors:cad",),
        permissions=(),
    ),
    Plugin(
        id="ui-design",
        category="editor",
        menu="studio",
        subgroup="image",
        name="UI-ontwerp",
        name_en="UI design",
        description=(
            "Schermen en prototypes ontwerpen in de browser (FigCraft). "
            "Openen en opslaan: je pc of Bestanden."
        ),
        description_en=(
            "Design screens and prototypes in the browser (FigCraft). "
            "Open and save: your computer or Files."
        ),
        version="0.19.0",
        asset=Asset(
            version="0.19.0",
            url=f"{_STORYTOLD}/figcraft/releases/download/v0.19.0/figcraft-web-0.19.0.zip",
            sha256="db0ac66af79f44a65d6f797d9687b82f0318f1d8d0e82f0ed6902d4874658302",
            size=12_602_506,
            root="figcraft-web-0.19.0",
        ),
        routers=("app.routers.editors:ui",),
        permissions=(),
    ),
    Plugin(
        id="material-edit",
        category="editor",
        menu="studio",
        subgroup="3d",
        name="Materialen",
        name_en="Materials",
        description=(
            "PBR-materialen maken met een nodegraaf in de browser (MaterialCraft). "
            "Openen en opslaan: je pc of Bestanden."
        ),
        description_en=(
            "Build PBR materials with a node graph in the browser (MaterialCraft). "
            "Open and save: your computer or Files."
        ),
        version="0.4.1",
        asset=Asset(
            version="0.4.1",
            url=f"{_STORYTOLD}/materialcraft/releases/download/v0.4.1/materialcraft-web-0.4.1.zip",
            sha256="73b8c319881fd7218737d30b5eeb033801a17427bcf3d31920da32a1fbb1ffec",
            size=5_245_824,
            root="materialcraft-web-0.4.1",
        ),
        routers=("app.routers.editors:material",),
        permissions=(),
    ),
    Plugin(
        id="texture-paint",
        category="editor",
        menu="studio",
        subgroup="3d",
        name="Texturen schilderen",
        name_en="Texture painting",
        description=(
            "Texturen op 3D-modellen schilderen in de browser (TextureCraft). "
            "Openen en opslaan: je pc of Bestanden."
        ),
        description_en=(
            "Paint textures onto 3D models in the browser (TextureCraft). "
            "Open and save: your computer or Files."
        ),
        version="0.6.1",
        asset=Asset(
            version="0.6.1",
            url=f"{_STORYTOLD}/texturecraft/releases/download/v0.6.1/texturecraft-web-0.6.1.zip",
            sha256="6dea6a9f77a161cba3258ab4c6db591bdb4dd32b7385d16a7db997ab671a5f3b",
            size=9_488_618,
            root="texturecraft-web-0.6.1",
        ),
        routers=("app.routers.editors:texture",),
        permissions=(),
    ),
    # Een extra zoekbron bij Media → Torrents: The Pirate Bay via de JSON-API van apibay (zoals
    # de proxy UnblockedPiratebayClean), zonder container. Ingebouwd: app/arr/tpb.py.
    Plugin(
        id="tpb",
        requires=("mediabeheer",),
        category="integratie",
        menu="media",
        name="The Pirate Bay",
        name_en="The Pirate Bay",
        description=(
            "Zoekt bij Torrents ook op The Pirate Bay, naast de sites van Prowlarr. Werkt ook "
            "zonder Prowlarr (alleen qBittorrent nodig)."
        ),
        description_en=(
            "Also searches The Pirate Bay on Torrents, next to the Prowlarr sites. Also works "
            "without Prowlarr (only qBittorrent needed)."
        ),
        hooks=(("torrent_search", "app.arr.tpb:SOURCE"),),
        options=(
            Option(
                key="url",
                label="Adres van de API",
                label_en="API address",
                kind="url",
                default="https://apibay.org",
                help="apibay.org of een spiegel ervan, als je provider het blokkeert",
                help_en="apibay.org or a mirror of it, if your provider blocks it",
            ),
        ),
        permissions=("netwerk",),
    ),
    # Het platform als NAS (docs/nas-protocollen.md): wie mag wat, en Beheer → NAS-toegang.
    Plugin(
        id="nas",
        category="functie",
        menu="bestanden",
        name="NAS-toegang",
        name_en="NAS access",
        description=(
            "Per gebruiker kiezen wie via SFTP, FTP, NFS of SMB bij zijn bestanden mag (lezen, of "
            "lezen en schrijven). De protocollen zelf zijn aparte plugins."
        ),
        description_en=(
            "Choose per user who may reach their files over SFTP, FTP, NFS or SMB (read, or read "
            "and write). The protocols themselves are separate plugins."
        ),
        routers=("app.routers.nas_access:router",),
        permissions=("beheer",),
    ),
    # NAS-shares (Jonas 6-12): één map als eigen SMB-/NFS-share, met het verbindingspad, vanuit
    # Bestanden of per bibliotheek. Geen migratie (setting nas_shares).
    Plugin(
        id="nas-shares",
        category="functie",
        menu="bestanden",
        name="NAS-shares",
        name_en="NAS shares",
        description=(
            "Een map als eigen share: \\\\server\\naam (SMB) en server:/naam (NFS), met het "
            "verbindingspad erbij. Rechtsklik op een map in Bestanden of de knop bij een "
            'bibliotheek. Met "Alleen shares" bieden SMB en NFS de hele boom niet meer aan.'
        ),
        description_en=(
            "A folder as its own share: \\\\server\\name (SMB) and server:/name (NFS), with the "
            "connection path. Right-click a folder in Files or the button on a library. With "
            '"Only shares", SMB and NFS no longer offer the whole tree.'
        ),
        requires=("nas",),
        routers=("app.routers.nas_shares:router",),
        options=(
            Option(
                key="only_shares",
                label="Alleen shares (niet de hele boom via SMB en NFS)",
                label_en="Only shares (not the whole tree over SMB and NFS)",
                kind="bool",
                default=False,
            ),
        ),
        permissions=("bestanden-lezen",),
    ),
    Plugin(
        id="nas-sftp",
        category="functie",
        menu="bestanden",
        name="SFTP",
        name_en="SFTP",
        description=(
            "Je bestanden via SFTP (WinSCP, FileZilla, Cyberduck, sshfs). Inloggen met je "
            "e-mailadres en een app-wachtwoord; alleen SFTP, geen shell. Opent een poort."
        ),
        description_en=(
            "Your files over SFTP (WinSCP, FileZilla, Cyberduck, sshfs). Log in with your email "
            "address and an app password; SFTP only, no shell. Opens a port."
        ),
        requires=("nas",),
        tasks=("app.nas.sftp:serve",),
        options=(
            Option(
                key="port",
                label="Poort",
                label_en="Port",
                kind="number",
                default=2222,
                help="In de container; publiceer dezelfde poort in compose of ClusterForge",
                help_en="Inside the container; publish the same port in compose or ClusterForge",
            ),
        ),
        permissions=("bestanden-lezen", "bestanden-schrijven", "netwerk"),
        off_by_default=True,
        data_dirs=("nas",),
    ),
    Plugin(
        id="nas-ftp",
        category="functie",
        menu="bestanden",
        name="FTP en FTPS",
        name_en="FTP and FTPS",
        description=(
            "Je bestanden via FTP, voor oude apparaten en programma's (scanners, camera's, "
            "FileZilla). Standaard alleen versleuteld (FTPS). Opent een poort en een kleine "
            "reeks passieve poorten."
        ),
        description_en=(
            "Your files over FTP, for older devices and programs (scanners, cameras, FileZilla). "
            "Encrypted only (FTPS) by default. Opens a port and a small range of passive ports."
        ),
        requires=("nas",),
        tasks=("app.nas.ftp:serve",),
        options=(
            Option(key="port", label="Poort", label_en="Port", kind="number", default=2121),
            Option(
                key="passive",
                label="Passieve poorten",
                label_en="Passive ports",
                default="30000-30009",
                help="Van-tot; publiceer ze allemaal",
                help_en="From-to; publish all of them",
            ),
            Option(
                key="public_ip",
                label="Extern adres (IPv4)",
                label_en="External address (IPv4)",
                help="Het IP dat clients bereiken (de server of de VIP); leeg = automatisch",
                help_en="The IP clients reach (the server or the VIP); empty = automatic",
            ),
            Option(
                key="tls_only",
                label="Alleen versleuteld (FTPS)",
                label_en="Encrypted only (FTPS)",
                kind="bool",
                default=True,
            ),
        ),
        permissions=("bestanden-lezen", "bestanden-schrijven", "netwerk"),
        off_by_default=True,
        data_dirs=("nas",),
    ),
    Plugin(
        id="nas-nfs",
        category="functie",
        menu="bestanden",
        name="NFS",
        name_en="NFS",
        description=(
            "Je bestanden koppelen als NFS-share (NFSv3 met portmapper en sloten: Linux, macOS en "
            "Proxmox). Geen wachtwoord: je koppelt een IP-adres of subnet aan een gebruiker. "
            "Opent poort 2049 en 111."
        ),
        description_en=(
            "Mount your files as an NFS share (NFSv3 with portmapper and locks: Linux, macOS and "
            "Proxmox). No password: you map an IP address or subnet to a user. Opens ports 2049 "
            "and 111."
        ),
        requires=("nas",),
        tasks=("app.nas.nfs:serve",),
        options=(
            Option(key="port", label="Poort", label_en="Port", kind="number", default=2049),
            Option(
                key="portmapper",
                label="Poort van de portmapper",
                label_en="Portmapper port",
                kind="number",
                default=111,
                help="Voor Proxmox, showmount en koppelen zonder extra opties; 0 = uit",
                help_en="For Proxmox, showmount and mounting without extra options; 0 = off",
            ),
            Option(
                key="address",
                label="Extern adres",
                label_en="External address",
                help="Het IP waarop clients NFS bereiken (de VIP of het IP van de server)",
                help_en="The IP clients use to reach NFS (the VIP or the server IP)",
            ),
            Option(
                key="clients",
                label="Clients",
                label_en="Clients",
                help="Per regel: IP of subnet en e-mailadres, bv. 192.168.1.0/24 jo@voorbeeld.be",
                help_en="One per line: IP or subnet and email, e.g. 192.168.1.0/24 jo@example.com",
            ),
        ),
        permissions=("bestanden-lezen", "bestanden-schrijven", "netwerk"),
        off_by_default=True,
    ),
    Plugin(
        id="nas-smb",
        category="functie",
        menu="bestanden",
        name="SMB (Windows-share)",
        name_en="SMB (Windows share)",
        description=(
            "Je bestanden als netwerkschijf in Windows, macOS en Linux (\\\\server\\platform). "
            "Eigen SMB2-server, ondertekend. Inloggen met je e-mailadres of naam en je gewone "
            "wachtwoord (na één keer aanmelden op de website) of een app-wachtwoord. "
            "Opent poort 445."
        ),
        description_en=(
            "Your files as a network drive in Windows, macOS and Linux (\\\\server\\platform). "
            "Own SMB2 server, signed. Log in with your email or name and your normal password "
            "(after signing in on the website once) or an app password. Opens port 445."
        ),
        requires=("nas",),
        tasks=("app.nas.smb:serve",),
        hooks=(
            ("app_password_created", "app.nas.smb:remember"),
            ("password_verified", "app.nas.smb:remember_account"),
        ),
        options=(Option(key="port", label="Poort", label_en="Port", kind="number", default=445),),
        permissions=("bestanden-lezen", "bestanden-schrijven", "netwerk"),
        off_by_default=True,
    ),
    # Printserver (Jonas 13-12, docs/printserver.md): CUPS in een eigen container
    # (infra/printserver) voor de drivers; de voordeur is eigen code in het API-proces: IPP en
    # AirPrint (631, ook ipps), LPD (515), raw 9100-9109 per printer en print-shares via nas-smb.
    # Standaard uit: hij opent poorten en vraagt de container (PRINTSERVER=aan in .env).
    Plugin(
        id="printserver",
        category="functie",
        menu="tools",
        subgroup="netwerk",
        name="Printserver",
        name_en="Print server",
        description=(
            "Je printers delen in het netwerk: IPP en AirPrint (iPhone, Mac, Android, Windows), "
            "LPD, raw 9100 en via SMB. Per printer een driver (zonder driver met IPP "
            "Everywhere, uit de lijst, een eigen PPD of algemeen) en wie erop mag printen. "
            "Vraagt de container printserver (CUPS, PRINTSERVER=aan in .env). Opent poorten."
        ),
        description_en=(
            "Share your printers on the network: IPP and AirPrint (iPhone, Mac, Android, "
            "Windows), LPD, raw 9100 and over SMB. Per printer a driver (driverless with IPP "
            "Everywhere, from the list, your own PPD or generic) and who may print. Needs the "
            "printserver container (CUPS, PRINTSERVER=aan in .env). Opens ports."
        ),
        routers=("app.routers.printserver:router", "app.routers.printserver:admin"),
        tasks=("app.printserver.serve:serve",),
        hooks=(("smb_printer", "app.printserver.smbprint:HOOK"),),
        options=(
            Option(
                key="ipp_port",
                label="Poort voor IPP en AirPrint",
                label_en="IPP and AirPrint port",
                kind="number",
                default=631,
                help="631 is de standaard (ook ipps); 0 = uit",
                help_en="631 is the default (ipps too); 0 = off",
            ),
            Option(
                key="lpd_port",
                label="Poort voor LPD",
                label_en="LPD port",
                kind="number",
                default=515,
                help="0 = uit",
                help_en="0 = off",
            ),
            Option(
                key="address",
                label="Extern adres",
                label_en="External address",
                help="Het IP waarop toestellen de printers bereiken (de VIP of het IP van de "
                "server); leeg = automatisch",
                help_en="The IP devices use to reach the printers (the VIP or the server IP); "
                "empty = automatic",
            ),
            Option(
                key="mdns_name",
                label="Naam in het netwerk",
                label_en="Network name",
                default="printserver",
                help="Zo heet de server in AirPrint en Bonjour (printserver.local)",
                help_en="The server name in AirPrint and Bonjour (printserver.local)",
            ),
            Option(
                key="clients",
                label="Toestellen zonder login",
                label_en="Devices without login",
                help="LPD en raw kennen geen login, Windows vraagt bij IPP geen wachtwoord. Een "
                "IP of subnet en een e-mailadres, gescheiden door ; bv. 192.168.1.20 "
                "jo@voorbeeld.be; 192.168.1.0/24 an@voorbeeld.be: dat toestel print als die "
                'gebruiker. Voor printers met toegang "iedereen in het LAN" niet nodig',
                help_en="LPD and raw have no login, Windows asks no password for IPP. An IP or "
                "subnet and an email, separated by ; e.g. 192.168.1.20 jo@example.com; "
                "192.168.1.0/24 an@example.com: that device prints as that user. Not needed "
                "for printers open to the whole LAN",
            ),
            Option(
                key="socket_dir",
                label="Map met de socket van CUPS",
                label_en="CUPS socket folder",
                default="/run/printserver",
                help="Gedeeld met de container printserver (compose.printserver.yaml)",
                help_en="Shared with the printserver container (compose.printserver.yaml)",
            ),
        ),
        permissions=("bestanden-lezen", "netwerk", "achtergrond"),
        off_by_default=True,
        data_dirs=("printserver",),
    ),
    # Inzichten (docs/inzichten.md): dashboards en monitoring over de gegevens van het platform,
    # zoals Power BI maar eigen code (geen Grafana of Metabase). Ingebouwd en aan; uit = geen
    # routes, geen meter, geen JS. De meetpunten en dashboards blijven bewaard.
    Plugin(
        id="inzichten",
        category="functie",
        menu="systeem",
        name="Inzichten",
        name_en="Insights",
        description=(
            "Dashboards met grafieken over je platform: systeem, opslag, kijken, downloads, "
            "taken, beveiliging en sport. Eigen dashboards maken, filteren per periode en "
            "gebruiker. Meet elke minuut processor, geheugen en schijf."
        ),
        description_en=(
            "Dashboards with charts about your platform: system, storage, watching, downloads, "
            "jobs, security and sport. Make your own dashboards, filter by period and user. "
            "Measures CPU, memory and disk every minute."
        ),
        routers=("app.routers.insights:router",),
        tasks=("app.insights.meter:serve",),
        migrations=("0041",),
        permissions=("achtergrond",),
    ),
    # Agenda, contacten en taken (BACKLOG punt 11 en verder): de web-pagina /agenda, CalDAV en
    # CardDAV voor DAVx⁵ en Thunderbird, gedeelde agenda's, abonnementen en herinneringen.
    # Vervangt de losse Agenda-app (docs/agenda-plugin.md). Ingebouwd: standaard aan, zodat
    # bijwerken niets verandert; uit = geen routes, geen taken, de gegevens blijven.
    Plugin(
        id="agenda",
        category="functie",
        menu="start",
        name="Agenda",
        name_en="Calendar",
        description="Agenda's, taken en contacten: in de web-app, en op je telefoon of in "
        "Thunderbird via CalDAV en CardDAV. Delen met anderen, abonnementen op iCal-adressen "
        "(met naam, kleur en verversinterval) en herinneringen. Uit: ook de synchronisatie met "
        "je apps stopt; je gegevens blijven.",
        description_en="Calendars, tasks and contacts: in the web app, and on your phone or in "
        "Thunderbird via CalDAV and CardDAV. Sharing, iCal subscriptions and reminders. Off: "
        "syncing with your apps stops too; your data stays.",
        routers=(
            "app.routers.agenda:router",
            "app.routers.agenda_feed:router",
            "app.routers.admin_agenda:router",
            "app.routers.caldav:router",
        ),
        tasks=("app.subscriptions:loop", "app.reminders:loop"),
        # Het iCal-adres (dav_collection.feed_key) en het verversinterval per abonnement
        # (dav_collection.refresh_minutes); de tabellen van de agenda zelf zijn ouder
        migrations=("0042", "0047"),
        permissions=("netwerk", "achtergrond"),
    ),
    # Afvalkalender (Jonas 7-12, docs/afvalkalender.md): de ophaaldagen van recycleapp.be als
    # agenda-abonnement (app/afval.py, haak agenda_source), zoals de losse Agenda-app. Bouwt op
    # de agenda. Uit = geen routes, geen ophalen; de agenda blijft met de laatste ophaaldagen.
    Plugin(
        id="afvalkalender",
        category="functie",
        menu="start",
        name="Afvalkalender",
        name_en="Waste collection calendar",
        description="De ophaaldagen van je afval (recycleapp.be) in de agenda: kies postcode, "
        "straat en huisnummer bij Agenda → Verbinden. Elke dag bijgewerkt, 180 dagen vooruit, "
        "met een herinnering de avond ervoor om 18:00.",
        description_en="Your waste collection days (recycleapp.be) in the calendar: pick postcode, "
        "street and house number under Calendar → Connect. Updated daily, 180 days ahead, with a "
        "reminder at 18:00 the evening before.",
        requires=("agenda",),
        routers=("app.routers.afval:router",),
        hooks=(("agenda_source", "app.afval:source"),),
        permissions=("netwerk", "achtergrond"),
    ),
    # Taken (Jonas 7-12, vervangt Microsoft To Do; docs/taken.md): lijsten, Mijn dag,
    # belangrijk, gepland, stappen, herhalen, herinneringen, bijlagen en gedeelde lijsten. Bouwt
    # op de agenda: een lijst is een agenda met alleen taken, een taak een VTODO, dus Tasks.org
    # en Thunderbird blijven synchroniseren. Geen eigen tabellen; Mijn dag en de voorkeuren in
    # setting taken:<gebruiker>. Uit = geen routes, geen herinneringen; de taken blijven.
    Plugin(
        id="taken",
        category="functie",
        menu="start",
        name="Taken",
        name_en="Tasks",
        description="Takenlijsten zoals Microsoft To Do: Mijn dag, belangrijk, gepland, stappen, "
        "herhalen, herinneringen (bel, ntfy, mail), bijlagen en gedeelde lijsten. Dezelfde "
        "taken als in de agenda en in Tasks.org of Thunderbird (CalDAV). Overnemen uit "
        "Microsoft To Do (aanmelden met een code), JSON, CSV of iCalendar.",
        description_en="Task lists like Microsoft To Do: My Day, important, planned, steps, "
        "repeat, reminders (bell, ntfy, mail), attachments and shared lists. The same tasks as "
        "in the calendar and in Tasks.org or Thunderbird (CalDAV). Import from Microsoft To Do "
        "(sign in with a code), JSON, CSV or iCalendar.",
        requires=("agenda",),
        routers=("app.routers.taken:router",),
        tasks=("app.taken.herinneringen:loop",),
        options=(
            Option(
                key="ms_client_id",
                label="Microsoft-app voor overnemen (client-id)",
                label_en="Microsoft app for import (client ID)",
                default="",
                help="Leeg: de publieke app Microsoft Graph Command Line Tools. Of een eigen "
                "app-registratie in Azure (persoonlijke accounts, openbare clientstromen aan, "
                "machtiging Tasks.Read).",
                help_en="Empty: the public Microsoft Graph Command Line Tools app. Or your own "
                "app registration in Azure (personal accounts, public client flows on, "
                "permission Tasks.Read).",
            ),
        ),
        permissions=("netwerk", "achtergrond"),
    ),
    # Live tv (IPTV, docs/iptv.md): kanalen uit een m3u, een gids (XMLTV) en kijken via de
    # media-worker (op `live`). Was kern; ingebouwd en standaard aan. Uit = geen routes (web,
    # beheer, Android en webOS), het verversen van lijst en gids stopt; kanalen, gids, favorieten
    # en de instellingen (met de m3u) blijven bewaard.
    Plugin(
        id="iptv",
        category="functie",
        menu="media",
        name="Live tv",
        name_en="Live TV",
        description="Live tv kijken in de browser en in de apps: kanalen uit je m3u-lijst, een "
        "programmagids (XMLTV) en favorieten. Ververst lijst en gids elke 6 uur. Uit: de "
        "pagina Live tv verdwijnt; je kanalen en instellingen blijven bewaard.",
        description_en="Watch live TV in the browser and the apps: channels from your m3u "
        "playlist, a programme guide (XMLTV) and favourites. Refreshes playlist and guide every "
        "6 hours. Off: the Live TV page goes away; your channels and settings are kept.",
        routers=("app.routers.iptv:router", "app.routers.admin_iptv:router"),
        migrations=("0022",),
        permissions=("netwerk", "achtergrond"),
    ),
    # Sport (docs/sport.md, vervangt Endurain): activiteiten uit GPX en TCX, met kaart en
    # hoogtefilter. Was kern; ingebouwd en standaard aan. Uit = geen routes (ook de kaarttegels
    # en rechtsklik → Importeren in Sport niet), geen menu-item; de activiteiten blijven.
    Plugin(
        id="sport",
        category="functie",
        menu="media",
        name="Sport",
        name_en="Sport",
        description="Je eigen sportactiviteiten uit GPX-, TCX- en FIT-bestanden (of een export "
        "van Strava), of zelf ingevoerd: afstand, tempo, hoogte en een kaart. Importeren via "
        "rechtsklik in Bestanden. Uit: de pagina Sport verdwijnt; je activiteiten blijven "
        "bewaard.",
        description_en="Your own sport activities from GPX, TCX and FIT files (or a Strava "
        "export), or entered by hand: distance, pace, elevation and a map. Import with "
        "right-click in Files. Off: the Sport page goes away; your activities are kept.",
        routers=(
            "app.routers.sport:router",
            "app.routers.sport_gear:router",
            "app.routers.sport_fittrackee:router",
        ),
        migrations=("0021", "0060", "0061"),
        permissions=("bestanden-lezen", "netwerk"),
    ),
    # Workouts (Jonas 8-12, vervangt wger; docs/workouts.md): het tabblad Workouts in Sport,
    # naast Activiteiten. Oefeningen, schema's, trainingen met sets, herhalingen en gewicht,
    # voortgang per oefening en lichaamsgewicht; overnemen uit wger. Staat los van de plugin
    # sport: elk kan aan of uit. Uit = geen routes, geen tabblad; de gegevens blijven.
    Plugin(
        id="workouts",
        category="functie",
        menu="media",
        name="Workouts",
        name_en="Workouts",
        description="Krachttraining bijhouden in Sport → Workouts, zoals wger: oefeningen, "
        "schema's per dag, trainingen met sets, herhalingen en gewicht, je voortgang en records "
        "per oefening, en je lichaamsgewicht. Overnemen uit wger met je API-sleutel. Uit: het "
        "tabblad verdwijnt; je trainingen blijven bewaard.",
        description_en="Track strength training in Sport → Workouts, like wger: exercises, "
        "routines per day, sessions with sets, reps and weight, your progress and records per "
        "exercise, and your body weight. Import from wger with your API key. Off: the tab goes "
        "away; your sessions are kept.",
        routers=("app.routers.workouts:router", "app.routers.workouts_meer:router"),
        migrations=("0058", "0063"),
        permissions=("netwerk",),
    ),
    # Voeding (Jonas 13-12, het voedingsdeel van wger; docs/voeding.md): het tabblad Voeding in
    # Sport. Voedingsmiddelen (eigen, Open Food Facts, streepjescode), plannen met doelen en vaste
    # maaltijden, en het dagboek met totalen. Los aan of uit; uit = geen routes, geen tabblad.
    Plugin(
        id="voeding",
        category="functie",
        menu="media",
        name="Voeding",
        name_en="Nutrition",
        description="Bijhouden wat je eet in Sport → Voeding, zoals wger: voedingsmiddelen "
        "zoeken in Open Food Facts of met de streepjescode, plannen met doelen (kcal, eiwit, "
        "koolhydraten, vet) en vaste maaltijden, en een dagboek met je totalen. Overnemen uit "
        "wger. Uit: het tabblad verdwijnt; je gegevens blijven.",
        description_en="Track what you eat in Sport → Nutrition, like wger: find foods in Open "
        "Food Facts or by barcode, plans with goals (kcal, protein, carbs, fat) and set meals, "
        "and a diary with your totals. Import from wger. Off: the tab goes away; your data is "
        "kept.",
        routers=("app.routers.voeding:router",),
        migrations=("0064",),
        permissions=("netwerk",),
    ),
    # YouTube (fixlijst 26-11, punt 7): zoeken, kijken en als mp3/mp4 bewaren in Muziek →
    # YouTube, met abonnementen. Het zware werk doet de eigen container youtube (yt-dlp, ffmpeg;
    # YOUTUBE_URL in .env). Was kern; ingebouwd en standaard aan. Uit = geen routes, geen taak,
    # geen tab; je bewaarde bestanden en abonnementen blijven.
    Plugin(
        id="youtube",
        category="integratie",
        menu="media",
        name="YouTube",
        name_en="YouTube",
        description="Video's zoeken en kijken in Muziek → YouTube, en bewaren als mp3 of mp4 in "
        "Bestanden. Abonnementen op kanalen met automatisch bewaren. Vraagt de container "
        "youtube (yt-dlp). Uit: de tab verdwijnt; bewaarde bestanden en abonnementen blijven.",
        description_en="Search and watch videos in Music → YouTube, and save them as mp3 or mp4 "
        "in Files. Channel subscriptions with automatic saving. Needs the youtube container "
        "(yt-dlp). Off: the tab goes away; saved files and subscriptions are kept.",
        routers=("app.routers.youtube:router",),
        tasks=("app.youtube.subs:serve",),
        permissions=("bestanden-schrijven", "netwerk", "achtergrond"),
    ),
    # Lidarr (fixlijst 26-11, punt 8): albums downloaden via de eigen container lidarr
    # (ARR=aan), klaar in de muziekbibliotheek. Was kern; ingebouwd en standaard aan. Uit = geen
    # ronde in de mediabeheer-taak en geen beheerroutes; de koppeling blijft bewaard.
    Plugin(
        id="lidarr",
        category="integratie",
        menu="media",
        name="Lidarr (muziek downloaden)",
        name_en="Lidarr (music downloads)",
        description="Albums downloaden met Lidarr (de container lidarr) via Prowlarr en "
        "qBittorrent; een klaar album komt in je muziekbibliotheek. Instellen in Beheer → "
        "Downloaden. Uit: geen nieuwe albums; de koppeling blijft bewaard.",
        description_en="Download albums with Lidarr (the lidarr container) via Prowlarr and "
        "qBittorrent; a finished album lands in your music library. Set up in Admin → "
        "Downloads. Off: no new albums; the link is kept.",
        permissions=("bestanden-schrijven", "netwerk", "achtergrond"),
    ),
    # AI-upscaling (fase 11, stap 5): foto's en video's vergroten op de RTX 3060 Ti. Het werk doet
    # de eigen container upscaler op de GPU-node (infra/ondertitelaar), die werk ophaalt bij de app
    # binnen het venster (:20-:35). Was kern; ingebouwd en standaard aan. Uit = geen routes (de
    # upscaler krijgt 404 en wacht), geen knop, geen rechtsklik; de rij en klare bestanden blijven.
    Plugin(
        id="upscale",
        category="functie",
        menu="media",
        name="AI-upscaling",
        name_en="AI upscaling",
        description="Foto's en video's vergroten met AI op de grafische kaart (RTX 3060 Ti), "
        "binnen een vast venster. Rechtsklik → AI-vergroten in Bestanden en een knop bij films. "
        "Vraagt de container upscaler op de GPU-node. Uit: geen nieuw werk; de rij en de "
        "vergrote bestanden blijven.",
        description_en="Enlarge photos and videos with AI on the graphics card (RTX 3060 Ti), "
        "within a fixed window. Right-click → AI upscale in Files and a button on movies. Needs "
        "the upscaler container on the GPU node. Off: no new work; the queue and upscaled files "
        "are kept.",
        routers=(
            "app.routers.arr_upscale:router",
            "app.routers.arr_upscale:user_router",
            "app.routers.arr_upscale:admin_router",
            "app.routers.arr_upscale:worker_router",
        ),
        permissions=("bestanden-lezen", "bestanden-schrijven", "gpu", "achtergrond"),
    ),
    # Films en series downloaden (fase 11, mediabeheer): volgen en kalender, verzoeken van
    # gezinsleden, de pagina Torrents (Prowlarr + qBittorrent, eigen containers met ARR=aan) en
    # de torrentsites in Beheer → Downloaden. Was kern; ingebouwd en standaard aan. Uit = geen
    # routes, en de ronde van mediabeheer volgt, zoekt en importeert niets meer (ondertitels,
    # intro's en opruimen lopen door). Gevolgde titels, verzoeken en de koppeling blijven.
    Plugin(
        id="mediabeheer",
        category="integratie",
        menu="media",
        name="Films en series downloaden",
        name_en="Movie and series downloads",
        description="Films en series volgen en vanzelf downloaden, verzoeken van gezinsleden, "
        "en de pagina Torrents: zoeken over de torrentsites van Prowlarr en downloaden met "
        "qBittorrent, met de downloadbalk. Vraagt de containers prowlarr en qbittorrent "
        "(ARR=aan). Uit: niets wordt nog gezocht of gedownload; je lijsten blijven bewaard.",
        description_en="Follow movies and series and download them automatically, requests "
        "from family members, and the Torrents page: search Prowlarr's torrent sites and "
        "download with qBittorrent, with the download bar. Needs the prowlarr and qbittorrent "
        "containers (ARR=aan). Off: nothing is searched or downloaded; your lists are kept.",
        routers=(
            "app.routers.arr_wanted:router",
            "app.routers.arr_requests:router",
            "app.routers.arr_requests:admin_router",
            "app.routers.torrents:router",
            "app.routers.admin_indexers:router",
        ),
        permissions=("bestanden-schrijven", "netwerk", "achtergrond"),
    ),
    # Tools op de server (docs/tools.md): PDF-tools, afbeeldingen omzetten, archieven in- en
    # uitpakken, tekst uit afbeeldingen (OCR) en vertalen. Het zware werk loopt in eigen
    # processen met grenzen (app/toolslots.py). De tools in de browser (JSON, base64, …) en de
    # snelkoppelingen blijven kern. Was kern; ingebouwd en standaard aan. Uit = geen routes, geen
    # tools of rechtsklik-acties die de server nodig hebben; bestanden blijven.
    Plugin(
        id="tools",
        category="functie",
        menu="tools",
        name="Tools op de server",
        name_en="Server tools",
        description="PDF-tools (samenvoegen, splitsen, comprimeren, OCR, …), afbeeldingen, "
        "audio en video omzetten, collages, archieven (zip, 7z, rar, tar) in- en uitpakken, "
        "tekst uit afbeeldingen en vertalen. In Tools en via rechtsklik in Bestanden. Uit: die "
        "tools en acties verdwijnen; de tools in de browser blijven.",
        description_en="PDF tools (merge, split, compress, OCR, …), image, audio and video "
        "conversion, collages, packing and unpacking archives (zip, 7z, rar, tar), text from "
        "images and "
        "translation. In Tools and via right-click in Files. Off: those tools and actions go "
        "away; the in-browser tools stay.",
        routers=(
            "app.routers.pdf_tools:router",
            "app.routers.ocr_tools:router",
            "app.routers.translate:router",
            "app.routers.convert_tools:router",
            "app.routers.archive_tools:router",
            "app.routers.media_convert:router",
            "app.routers.mac_vendor:router",
        ),
        permissions=("bestanden-lezen", "bestanden-schrijven"),
        data_dirs=("tools",),
    ),
    # Nextcloud- en WebDAV-koppeling (docs/nextcloud.md): de Nextcloud-apps (inlogflow v2,
    # status.php, OCS) en WebDAV onder /remote.php/dav/files en /remote.php/webdav (rclone,
    # Windows, TrueNAS). Was kern; ingebouwd en standaard aan. Uit = geen routes; de
    # app-wachtwoorden (kern: ook voor de agenda en SMB) en CalDAV blijven werken.
    Plugin(
        id="nextcloud",
        category="integratie",
        menu="bestanden",
        name="Nextcloud-apps en WebDAV",
        name_en="Nextcloud apps and WebDAV",
        description="Inloggen met de Nextcloud-apps (telefoon, desktop-sync) en je bestanden "
        "via WebDAV (rclone, Windows-netwerkschijf, TrueNAS). Werkt met app-wachtwoorden. Uit: "
        "die apps kunnen niet meer verbinden; agenda-apps (CalDAV) blijven werken.",
        description_en="Log in with the Nextcloud apps (phone, desktop sync) and reach your "
        "files over WebDAV (rclone, Windows network drive, TrueNAS). Uses app passwords. Off: "
        "those apps can no longer connect; calendar apps (CalDAV) keep working.",
        routers=("app.routers.nc_ocs:router", "app.routers.dav:router"),
        permissions=("bestanden-lezen", "bestanden-schrijven", "netwerk"),
    ),
    # Client-apps (fase 11, stap 9-11): de pagina /apps met Android, webOS, Windows, Linux en
    # macOS, en het ophalen van nieuwe versies van GitHub (release "clients"). Was kern;
    # ingebouwd en standaard aan. Uit = geen pagina, geen downloads, de apps zien geen update.
    Plugin(
        id="apps",
        category="functie",
        menu="systeem",
        name="Client-apps",
        name_en="Client apps",
        description="De pagina Apps: de apps voor Android, tv (webOS), Windows, Linux en macOS "
        "downloaden, en nieuwe versies vanzelf van GitHub ophalen. Uit: de pagina verdwijnt en "
        "de apps krijgen geen updates meer; ze blijven wel werken.",
        description_en="The Apps page: download the apps for Android, TV (webOS), Windows, "
        "Linux and macOS, and fetch new versions from GitHub automatically. Off: the page goes "
        "away and the apps get no updates; they keep working.",
        routers=("app.routers.client_apps:router",),
        tasks=("app.routers.client_apps:fetch_loop",),
        permissions=("netwerk", "achtergrond"),
    ),
    # Gezichten en zoeken op beeld (fase 6, X2 en X3): gezichten automatisch herkennen en
    # groeperen, en foto's zoeken op wat erop staat. Het rekenwerk doet de container analyse
    # (PLATFORM_ANALYSE_ENABLED); zonder die staat het al stil. Was kern; ingebouwd en standaard
    # aan. Uit = geen routes, geen voorstellen of gezichten in de foto-info, geen zoeken op
    # beeld; personen die je zelf maakt en tagt blijven (kern), net als de gegevens.
    Plugin(
        id="gezichten",
        category="functie",
        menu="bestanden",
        name="Gezichten en zoeken op beeld",
        name_en="Faces and image search",
        description='Gezichten op je foto\'s automatisch herkennen en groeperen ("Is dit …?"), '
        'en foto\'s zoeken op wat erop staat ("strand", "hond"). Vraagt de container analyse '
        "met AI-modellen (veel processor en geheugen). Uit: geen voorstellen en geen zoeken op "
        "beeld; je eigen personen en tags blijven.",
        description_en='Recognise and group faces on your photos automatically ("Is this …?"), '
        'and search photos by what is on them ("beach", "dog"). Needs the analyse container '
        "with AI models (lots of CPU and memory). Off: no suggestions and no image search; your "
        "own people and tags stay.",
        routers=("app.routers.people_faces:router", "app.routers.beeld:router"),
        permissions=("bestanden-lezen", "achtergrond"),
    ),
    # Ondertitels met Whisper (fase 11): ondertitels maken of vertalen op de RTX 3060 Ti. Het
    # werk doet de eigen container ondertitelaar op de GPU-node (infra/ondertitelaar), die werk
    # ophaalt bij de app binnen het venster. Was kern; ingebouwd en standaard aan. Uit = geen
    # routes (de ondertitelaar krijgt 404 en wacht), geen automatische ronde, geen knop; de
    # gemaakte ondertitels en de instellingen blijven.
    Plugin(
        id="whisper",
        category="functie",
        menu="media",
        name="Ondertitels met Whisper",
        name_en="Subtitles with Whisper",
        description="Ondertitels maken of naar het Nederlands vertalen met Whisper op de "
        "grafische kaart (RTX 3060 Ti), binnen een vast venster; ook automatisch voor films "
        "zonder ondertitels. Vraagt de container ondertitelaar op de GPU-node. Uit: geen nieuw "
        "werk; gemaakte ondertitels blijven.",
        description_en="Create or translate subtitles with Whisper on the graphics card (RTX "
        "3060 Ti), within a fixed window; also automatically for movies without subtitles. "
        "Needs the subtitler container on the GPU node. Off: no new work; created subtitles "
        "are kept.",
        routers=(
            "app.routers.arr_whisper:router",
            "app.routers.arr_whisper:admin_router",
            "app.routers.arr_whisper:worker_router",
        ),
        permissions=("bestanden-lezen", "bestanden-schrijven", "gpu", "achtergrond"),
    ),
    # Meer ondertitelbronnen (bugfixronde 1 van 8/12, punt 3: "bijna geen Nederlandse
    # ondertitels, tegenover Plex"): Podnapisi, Addic7ed via Gestdown en SubDL, naast OpenSubtitles
    # (kern). Ingebouwd en standaard aan; uit = alleen OpenSubtitles, deze code niet geladen.
    Plugin(
        id="ondertitelbronnen",
        category="integratie",
        menu="media",
        name="Extra ondertitelbronnen",
        name_en="Extra subtitle sources",
        description="Zoekt ondertitels ook bij Podnapisi, Addic7ed (via Gestdown, alleen series) "
        "en SubDL (met een gratis API-sleutel), naast OpenSubtitles. Meer Nederlandse "
        "ondertitels, ook voor films zonder id, en de daggrens van OpenSubtitles (20 downloads "
        "per dag) raakt minder snel op. Uit: alleen OpenSubtitles.",
        description_en="Also searches Podnapisi, Addic7ed (through Gestdown, series only) and "
        "SubDL (with a free API key) for subtitles, next to OpenSubtitles. More Dutch subtitles, "
        "also for movies without an id, and the daily limit of OpenSubtitles (20 downloads a "
        "day) runs out less quickly. Off: OpenSubtitles only.",
        hooks=(("subtitle_source", "app.arr.bronnen:sources"),),
        options=(
            Option(
                key="podnapisi",
                label="Podnapisi",
                label_en="Podnapisi",
                kind="bool",
                default=True,
                help="Films en series, zonder account.",
                help_en="Movies and series, no account needed.",
            ),
            Option(
                key="gestdown",
                label="Addic7ed (via Gestdown)",
                label_en="Addic7ed (through Gestdown)",
                kind="bool",
                default=True,
                help="Alleen series, zonder account.",
                help_en="Series only, no account needed.",
            ),
            Option(
                key="subdl_key",
                label="API-sleutel van SubDL",
                label_en="SubDL API key",
                kind="secret",
                help="Gratis: maak een account op subdl.com en kies daar API. Leeg: SubDL niet "
                "gebruiken.",
                help_en="Free: create an account on subdl.com and pick API there. Empty: do not "
                "use SubDL.",
            ),
        ),
        permissions=("netwerk", "achtergrond"),
    ),
    # Statusadres in het LAN (Jonas 8-12, voor de tegel "API-sleutels en verbruik" van zijn
    # homepage; docs/statusadres.md): GET /api/v1/status/opensubtitles zonder login, alleen vanuit
    # het eigen netwerk, gecachet. Standaard aan; uit = geen route.
    Plugin(
        id="statusadres",
        category="integratie",
        menu="media",
        name="Statusadres in het LAN",
        name_en="Status address on the LAN",
        description="Een klein adres zonder login voor je eigen dashboard of homepage, alleen "
        "vanuit je eigen netwerk: hoeveel downloads van OpenSubtitles er vandaag nog over zijn "
        "(http://<adres van het platform>/api/v1/status/opensubtitles). Gecachet, nooit de "
        "sleutel of het account.",
        description_en="A small address without login for your own dashboard or homepage, only "
        "from your own network: how many OpenSubtitles downloads are left today "
        "(http://<platform address>/api/v1/status/opensubtitles). Cached, never the key or the "
        "account.",
        routers=("app.routers.statusadres:router",),
        permissions=("netwerk",),
    ),
    # Virusscan (fase 2, open punt): nieuwe bestanden op de achtergrond nakijken met ClamAV
    # (docs/virusscan.md). Ingebouwd maar standaard uit: ClamAV is een eigen container van ±1 GB
    # geheugen (VIRUSSCAN=aan in /opt/platform/.env). Uit = geen taak, geen route; niets in het
    # uploadpad.
    Plugin(
        id="virusscan",
        category="functie",
        menu="systeem",
        name="Virusscan",
        name_en="Virus scan",
        description=(
            "Kijkt nieuwe bestanden op de achtergrond na met ClamAV. Een besmet bestand gaat naar "
            "de prullenbak van de eigenaar, en de eigenaar en de beheerders krijgen een melding. "
            "Uploaden wordt er niet trager van. Vraagt een eigen ClamAV-container met ongeveer "
            "1 GB geheugen voor de virusdefinities: zet VIRUSSCAN=aan in .env en voer het "
            "installatiecommando opnieuw uit."
        ),
        description_en=(
            "Scans new files in the background with ClamAV. An infected file goes to its owner's "
            "trash, and the owner and admins get a notification. Uploads do not get slower. "
            "Needs its own ClamAV container with about 1 GB of memory for the virus definitions: "
            "put VIRUSSCAN=aan in .env and run the install command again."
        ),
        routers=("app.routers.virusscan:router", "app.routers.virusscan:files"),
        tasks=("app.virusscan:loop",),
        options=(
            Option(key="host", label="ClamAV-adres", label_en="ClamAV host", default="clamav"),
            Option(key="port", label="Poort", label_en="Port", kind="number", default=3310),
            Option(
                key="max_mb",
                label="Grootste bestand (MB)",
                label_en="Largest file (MB)",
                kind="number",
                default=100,
                help="Groter wordt niet gescand.",
                help_en="Larger files are not scanned.",
            ),
            Option(
                key="quarantine",
                label="Besmet naar de prullenbak",
                label_en="Move infected to trash",
                kind="bool",
                default=True,
            ),
            Option(
                key="existing",
                label="Ook bestaande bestanden",
                label_en="Existing files too",
                kind="bool",
                default=False,
                help="Alleen bij de eerste keer aanzetten: ook alles van vroeger nakijken.",
                help_en="Only when first turned on: also scan everything from before.",
            ),
        ),
        permissions=("bestanden-lezen", "bestanden-schrijven", "netwerk", "achtergrond"),
        off_by_default=True,
    ),
    # Eigen vertaalmotor (docs/vertalen-lokaal.md): OPUS-MT op de processor in plaats van een
    # LibreTranslate-server. Standaard uit: aanzetten haalt de rekenkern (~50 MB) en per taal
    # twee modellen (~300 MB elk). Uit = Vertalen gebruikt weer LibreTranslate (als ingesteld).
    Plugin(
        id="vertalen-lokaal",
        requires=("tools",),
        category="functie",
        menu="tools",
        name="Vertalen (eigen motor)",
        name_en="Translate (own engine)",
        description="Vertalen op je eigen server, zonder LibreTranslate: open vertaalmodellen "
        "(OPUS-MT) op de processor. Per taal ongeveer 600 MB; andere talen gaan via het Engels. "
        "Werkt in Tools → Vertalen en met rechtsklik → Vertalen in Bestanden.",
        description_en="Translate on your own server, without LibreTranslate: open translation "
        "models (OPUS-MT) on the CPU. About 600 MB per language; other pairs go via English. "
        "Works in Tools → Translate and with right-click → Translate in Files.",
        tasks=("app.translate.local_fetch:serve",),
        off_by_default=True,
        permissions=("netwerk", "achtergrond"),
        options=(
            Option(
                key="languages",
                label="Talen",
                label_en="Languages",
                default="nl",
                help="Codes met komma's, bv. nl, fr, de. Engels zit er altijd bij. Wordt binnen "
                "het uur opgehaald.",
                help_en="Codes separated by commas, e.g. nl, fr, de. English is always included. "
                "Fetched within the hour.",
            ),
        ),
    ),
    # Meldingen op je telefoon (feature 6/12, "Meldingscentrum (ntfy)"; docs/ntfy.md): eigen code
    # die praat zoals een ntfy-server, zodat de ntfy-app de meldingen van het belletje toont. Geen
    # container. Uit = geen routes, geen import; de onderwerpen (setting ntfy_topics) blijven.
    # Meldingen naar de centrale ntfy (handleiding 8/12/2026, docs/ntfy-media.md): de ntfy van
    # het Mailrelay-cluster, topic media, token van ClusterForge (env NTFY_URL/NTFY_TOKEN/
    # NTFY_TOPIC). Alleen meldingen over het platform zelf. Zonder token kost hij niets.
    Plugin(
        id="ntfy-media",
        category="integratie",
        menu="communicatie",
        name="Meldingen naar ntfy (beheer)",
        name_en="Notifications to ntfy (admin)",
        description="Meldingen over het platform zelf (disk bijna vol, reservekopie mislukt, "
        "drempels van Inzichten, virus gevonden, systeemproblemen, update) naar de centrale "
        "ntfy-server, topic media. URL, token en topic komen van ClusterForge (NTFY_URL, "
        "NTFY_TOKEN, NTFY_TOPIC) of staan hieronder. Zonder token: uit. Nooit persoonlijke "
        "gegevens in een melding.",
        description_en="Notifications about the platform itself (disk nearly full, backup "
        "failed, Insights thresholds, virus found, system problems, update) to the central ntfy "
        "server, topic media. URL, token and topic come from ClusterForge (NTFY_URL, NTFY_TOKEN, "
        "NTFY_TOPIC) or are set below. Without a token: off. Never personal data in a "
        "notification.",
        routers=("app.routers.ntfy_media:router",),
        tasks=("app.ntfy_media:loop",),
        hooks=(("notification_added", "app.ntfy_media:forward"),),
        options=(
            Option(
                key="url",
                label="ntfy-server",
                label_en="ntfy server",
                kind="url",
                help="Leeg: NTFY_URL uit de omgeving, anders uit.",
                help_en="Empty: NTFY_URL from the environment, else off.",
            ),
            Option(
                key="token",
                label="Token (alleen schrijven)",
                label_en="Token (publish only)",
                kind="secret",
                help="Leeg: NTFY_TOKEN uit de omgeving (ClusterForge zet het).",
                help_en="Empty: NTFY_TOKEN from the environment (set by ClusterForge).",
            ),
            Option(
                key="topic",
                label="Topic",
                label_en="Topic",
                help="Leeg: NTFY_TOPIC, anders media.",
                help_en="Empty: NTFY_TOPIC, else media.",
            ),
            Option(
                key="min_priority",
                label="Minimale prioriteit (1-5)",
                label_en="Minimum priority (1-5)",
                kind="number",
                default=3,
                help="3 = ter info en hoger, 4 = alleen wat vandaag bekeken moet worden.",
                help_en="3 = info and up, 4 = only what needs a look today.",
            ),
            Option(
                key="platform_url",
                label="Adres van het platform",
                label_en="Platform address",
                kind="url",
                help="Voor de link in een melding, bv. https://media.example.com.",
                help_en="For the link in a notification.",
            ),
        ),
        permissions=("netwerk",),
    ),
    Plugin(
        id="ntfy",
        category="functie",
        menu="communicatie",
        name="Meldingen op je telefoon",
        name_en="Notifications on your phone",
        description="De meldingen van het belletje ook als pushmelding op je telefoon of "
        "computer, met de gratis ntfy-app (Android, iOS) of een browser. Elke gebruiker zet het "
        "zelf aan in Account en krijgt een geheim adres. Geen eigen ntfy-server nodig.",
        description_en="The notifications of the bell also as push notifications on your phone "
        "or computer, with the free ntfy app (Android, iOS) or a browser. Each user turns it on "
        "in Account and gets a secret address. No ntfy server needed.",
        routers=(
            "app.routers.ntfy:router",
            "app.routers.ntfy:stream_router",
            "app.routers.ntfy:root_router",
        ),
        # Ook naar een eigen ntfy-server, bv. die van het relaycluster (ClusterForge postfix-relay
        # 1.1.0): leeg = alleen het ingebouwde adres /ntfy
        hooks=(("notification_added", "app.ntfy:forward"),),
        options=(
            Option(
                key="server",
                label="Eigen ntfy-server",
                label_en="Own ntfy server",
                kind="url",
                help="Bv. http://<VIP van het relaycluster>. Leeg: alleen het ingebouwde adres.",
                help_en="E.g. http://<relay cluster VIP>. Empty: only the built-in address.",
            ),
            Option(
                key="token",
                label="Token om te sturen",
                label_en="Publish token",
                kind="secret",
                help="Een token van die server dat mag sturen (ntfy token add).",
                help_en="A token of that server that may publish (ntfy token add).",
            ),
            Option(
                key="public_url",
                label="Adres voor de app",
                label_en="Address for the app",
                kind="url",
                help="Wat gebruikers in de ntfy-app invullen, bv. https://ntfy.jouwdomein.be. "
                "Leeg: hetzelfde als de server.",
                help_en="What users enter in the ntfy app. Empty: same as the server.",
            ),
            Option(
                key="platform_url",
                label="Adres van het platform",
                label_en="Platform address",
                kind="url",
                help="Voor de link in een melding, bv. https://media.jouwdomein.be.",
                help_en="For the link in a notification.",
            ),
        ),
        permissions=("netwerk",),
    ),
    # Mail (feature 6/12, "Meldingscentrum + mailclient"; docs/mail.md): een eigen mailclient voor
    # je bestaande mailbox via IMAP en SMTP (standaardbibliotheek, geen container). Uit = geen
    # routes, geen JS; de accounts (setting mail_accounts) blijven.
    Plugin(
        id="mail",
        category="functie",
        menu="communicatie",
        name="Mail",
        name_en="Mail",
        description="Een eenvoudige mailclient in de web-app voor je eigen mailbox (IMAP en "
        "SMTP: Gmail, Outlook, je provider). Lezen als tekst, bijlagen downloaden, beantwoorden "
        "en versturen. De mails blijven op je mailserver.",
        description_en="A simple mail client in the web app for your own mailbox (IMAP and "
        "SMTP: Gmail, Outlook, your provider). Read as text, download attachments, reply and "
        "send. Mail stays on your mail server.",
        routers=("app.routers.mail:router",),
        # Meldingen per mail via een relay (bv. de Postfix-relay van ClusterForge, poort 25 van
        # het VIP, zonder login): alleen als notify_mail aan staat
        hooks=(("notification_added", "app.mail:notify_by_mail"),),
        options=(
            Option(
                key="relay_host",
                label="Mailrelay",
                label_en="Mail relay",
                help="Bv. het VIP van het Postfix-relaycluster. Gebruikers kunnen hem ook kiezen "
                "als SMTP-server.",
                help_en="E.g. the VIP of the Postfix relay cluster. Users can pick it as their "
                "SMTP server too.",
            ),
            Option(
                key="relay_port",
                label="Poort van de relay",
                label_en="Relay port",
                kind="number",
                default=25,
            ),
            Option(
                key="sender",
                label="Afzender van meldingen",
                label_en="Sender of notifications",
                help="Bv. servers@jouwdomein.be (de relay zet er meestal zijn eigen afzender op).",
                help_en="E.g. servers@yourdomain (the relay usually sets its own sender).",
            ),
            Option(
                key="notify_mail",
                label="Meldingen ook per mail",
                label_en="Notifications by mail too",
                kind="bool",
                default=False,
                help="Elke melding van het belletje ook als mail naar de gebruiker, via de relay.",
                help_en="Every notification of the bell also by mail to the user, via the relay.",
            ),
            Option(
                key="platform_url",
                label="Adres van het platform",
                label_en="Platform address",
                kind="url",
                help="Voor de link in een mail, bv. https://media.jouwdomein.be.",
                help_en="For the link in a mail.",
            ),
        ),
        permissions=("netwerk",),
    ),
    # Meldingscentrum (centraal meldingsysteem, Jonas 8/12; app/meldingen.py, docs/meldingen.md):
    # leest de kanalen (een topic per applicatie) van de centrale ntfy op het Mailrelay-cluster,
    # bundelt op probleem-ID (ntfy sequence_id), "Opgelost" sluit, prioriteit 1-5, gelezen per
    # gebruiker, statusbord per app. Eigen tabellen (0059); uit = geen routes, geen taak, geen JS.
    Plugin(
        id="meldingen",
        category="functie",
        # Jonas 8/12: Communicatie → Meldingen, de ene plek voor alle meldingen van de cluster
        menu="communicatie",
        name="Meldingscentrum",
        name_en="Notification center",
        description="Eén plek om te zien of er ergens brandjes zijn: een statusbord per "
        "applicatie (groen/rood en open problemen) en daaronder alle meldingen van de centrale "
        "ntfy (een kanaal per app; ClusterForge meldt de infra). Gebundeld per probleem, "
        "Opgelost sluit, filteren op prioriteit 1-5 en kanaal, gelezen per gebruiker.",
        description_en="One place to see whether anything is on fire: a status board per "
        "application (green/red and open problems) and below it all notifications from the "
        "central ntfy (one channel per app; ClusterForge reports infrastructure). Bundled per "
        "problem, Resolved closes, filter on priority 1-5 and channel, read status per user.",
        routers=("app.routers.meldingen:router",),
        tasks=("app.meldingen:loop",),
        migrations=("0059",),
        options=(
            Option(
                key="url",
                label="ntfy-server",
                label_en="ntfy server",
                kind="url",
                help="Leeg: NTFY_URL uit de omgeving, anders uit.",
                help_en="Empty: NTFY_URL from the environment, else off.",
            ),
            Option(
                key="token",
                label="Token (lezen)",
                label_en="Token (read)",
                kind="secret",
                help="Een token dat de kanalen mag lezen. Leeg: NTFY_READ_TOKEN uit de omgeving.",
                help_en="A token that may read the channels. Empty: NTFY_READ_TOKEN.",
            ),
            Option(
                key="kanalen",
                label="Kanalen (topic=Naam, ...)",
                label_en="Channels (topic=Name, ...)",
                default="",
                help="Een topic per applicatie, bv. media=Media, clusterforge=ClusterForge, "
                "vaultx=VaultX. Leeg: NTFY_KANALEN, anders media en clusterforge.",
                help_en="One topic per application, e.g. media=Media, clusterforge=ClusterForge.",
            ),
            Option(
                key="iedereen",
                label="Ook voor gewone gebruikers",
                label_en="Also for regular users",
                kind="bool",
                default=False,
                help="Uit: alleen de beheerder ziet het Meldingscentrum.",
                help_en="Off: only the admin sees the notification center.",
            ),
            Option(
                key="stil_uren",
                label="Waarschuwen als een kanaal zo lang stil is (uren)",
                label_en="Warn when a channel is silent this long (hours)",
                kind="number",
                default=24,
                help="Komt er zo lang niets binnen op een kanaal (of lukt ophalen niet), dan een "
                "melding in het belletje. 0 = nooit.",
                help_en="No message on a channel for this long (or fetching fails): a "
                "notification in the bell. 0 = never.",
            ),
        ),
        permissions=("netwerk", "achtergrond"),
    ),
    # ntfy-client (Jonas 7/12): de web-app als ntfy-app. Servers toevoegen (meerdere), topics
    # volgen, berichten lezen, als gelezen markeren, wissen en sturen (docs/ntfy-client.md). Los
    # van de plugin ntfy (die stuurt meldingen van het platform naar ntfy). Eigen tabel (0045);
    # uit = geen routes, geen taak, geen JS; de berichten blijven.
    Plugin(
        id="ntfy-client",
        category="functie",
        menu="communicatie",
        name="ntfy-client",
        name_en="ntfy client",
        description="Je ntfy-meldingen in de web-app, zoals in de ntfy-app op je gsm: servers "
        "toevoegen, topics volgen, berichten lezen, als gelezen markeren, wissen en zelf sturen.",
        description_en="Your ntfy notifications in the web app, like the ntfy app on your phone: "
        "add servers, follow topics, read, mark as read, delete and send messages.",
        routers=("app.routers.ntfy_client:router",),
        tasks=("app.ntfy_client:loop",),
        migrations=("0045",),
        permissions=("netwerk", "achtergrond"),
    ),
    # RustDesk (Jonas 6-12, docs/rustdesk.md): eigen ID/relayserver (infra/rustdesk, losse
    # containers) en een tab "Op afstand" met de instellingen voor toestellen en de webclient.
    # Uit: geen tab, geen route.
    Plugin(
        id="rustdesk",
        category="integratie",
        menu="tools",
        subgroup="netwerk",
        name="RustDesk (op afstand)",
        name_en="RustDesk (remote)",
        description="Computers op afstand bedienen met RustDesk over je eigen server "
        "(infra/rustdesk). Tab Op afstand met de ID-server, relay en sleutel om toestellen in "
        "te stellen, of de server antwoordt, en RustDesk in de browser (infra/rustdesk-web).",
        description_en="Control computers remotely with RustDesk over your own server "
        "(infra/rustdesk). Remote tab with the ID server, relay and key to set up devices, "
        "whether the server answers, and RustDesk in the browser (infra/rustdesk-web).",
        routers=("app.routers.rustdesk:router",),
        options=(
            Option(
                key="id_server",
                label="ID-server (IP of naam)",
                label_en="ID server (IP or name)",
                kind="text",
                help="De machine met hbbs/hbbr, bv. 192.168.1.20 of rustdesk.example.com.",
                help_en="The machine running hbbs/hbbr, e.g. 192.168.1.20.",
            ),
            Option(
                key="key",
                label="Sleutel (id_ed25519.pub)",
                label_en="Key (id_ed25519.pub)",
                kind="text",
                help="De inhoud van data/id_ed25519.pub van de RustDesk-server.",
                help_en="The contents of the RustDesk server's data/id_ed25519.pub.",
            ),
            Option(
                key="web_url",
                label="Adres van RustDesk in de browser (optioneel)",
                label_en="RustDesk in the browser address (optional)",
                kind="url",
                help="De container uit infra/rustdesk-web, bv. https://192.168.1.20:3001; "
                "leeg = geen knop.",
                help_en="The container from infra/rustdesk-web, e.g. "
                "https://192.168.1.20:3001; empty = no button.",
            ),
        ),
        permissions=("netwerk",),
        off_by_default=True,
    ),
    # Gaming (Jonas 6-12 en 7-12, docs/gaming.md): streamen naar Sunshine in de browser via een
    # losse container Moonlight Web (infra/gaming). Het platform toont de tab, het adres en of
    # het antwoordt; het protocol zit in de container. Uit: geen tab, geen route.
    # Jonas 8-12: Moonlight Web ingebed in de tab (frame_option: de origin in frame-src).
    Plugin(
        id="gaming",
        category="integratie",
        menu="media",
        name="Gaming (Moonlight)",
        name_en="Gaming (Moonlight)",
        description="Spellen streamen van je Sunshine-pc's naar de browser, met Moonlight Web "
        "(een losse container, infra/gaming). Tab Gaming met Moonlight Web in de pagina: klik in "
        "het beeld voor volledig scherm met de muis vast. Moonlight Web moet UDP-poorten "
        "openzetten (WebRTC).",
        description_en="Stream games from your Sunshine PCs to the browser, with Moonlight Web "
        "(a separate container, infra/gaming). Gaming tab with Moonlight Web in the page: click "
        "the picture for fullscreen with the mouse captured. Moonlight Web needs open UDP ports "
        "(WebRTC).",
        routers=("app.routers.gaming:router",),
        options=(
            Option(
                key="url",
                label="Adres van Moonlight Web",
                label_en="Moonlight Web address",
                kind="url",
                help="Het https-adres op hetzelfde domein als media, bv. "
                "https://moonlight.<jouw domein> (de container uit infra/gaming achter je proxy). "
                "Een http-adres in het LAN werkt alleen in een eigen venster.",
                help_en="The https address on the same domain as media, e.g. "
                "https://moonlight.<your domain> (the container from infra/gaming behind your "
                "proxy). An http address in the LAN only works in its own window.",
            ),
        ),
        permissions=("netwerk",),
        frame_option="url",
        off_by_default=True,
    ),
    # Home Assistant in media (bugfixronde 8/12 punt 18, docs/inbedden.md): het dashboard van Home
    # Assistant als pagina in Thuis, ingebed (iframe). Inloggen gebeurt in Home Assistant zelf,
    # ook met de SSO-knop daar: niets van SSO voor andere apps in het platform (besluit 6-12).
    Plugin(
        id="home-assistant",
        category="integratie",
        menu="thuis",
        name="Home Assistant",
        name_en="Home Assistant",
        description="Je Home Assistant als pagina in Thuis (ingebed), met een knop om het in een "
        "eigen venster te openen. Inloggen gebeurt in Home Assistant zelf. Home Assistant moet "
        "inbedden toestaan: Instellingen → Systeem → Netwerk, Send X-Frame-Options uit (vóór "
        "2026.8: http: use_x_frame_options: false in configuration.yaml).",
        description_en="Your Home Assistant as a page in Home (embedded), with a button to open "
        "it in its own window. You log in on Home Assistant itself. Home Assistant has to allow "
        "embedding: Settings → System → Network, turn off Send X-Frame-Options (before 2026.8: "
        "http: use_x_frame_options: false in configuration.yaml).",
        routers=("app.routers.inbedden:home_assistant",),
        options=(
            Option(
                key="url",
                label="Adres van Home Assistant",
                label_en="Home Assistant address",
                kind="url",
                help="Het https-adres, bv. https://homeassistant.<jouw domein>. Een http-adres "
                "toont een https-pagina niet ingebed (wel in een eigen venster).",
                help_en="The https address, e.g. https://homeassistant.<your domain>. An https "
                "page does not embed an http address (it does open in its own window).",
            ),
        ),
        frame_option="url",
        off_by_default=True,
    ),
    # Eigen homepage (bugfixronde 8/12 punt 18, docs/inbedden.md): een eigen startpagina of
    # website (bv. een Homepage-dashboard) als pagina in Start, ingebed zoals Home Assistant.
    Plugin(
        id="homepage",
        category="integratie",
        menu="start",
        name="Eigen homepage",
        name_en="Own homepage",
        description="Je eigen startpagina of website (bv. een Homepage-dashboard) als pagina in "
        "Start (ingebed), met een knop om ze in een eigen venster te openen. De site moet "
        "inbedden toestaan.",
        description_en="Your own start page or website (e.g. a Homepage dashboard) as a page in "
        "Start (embedded), with a button to open it in its own window. The site has to allow "
        "embedding.",
        routers=("app.routers.inbedden:homepage",),
        options=(
            Option(
                key="url",
                label="Adres van de homepage",
                label_en="Homepage address",
                kind="url",
                help="Het https-adres van je startpagina, bv. https://home.<jouw domein>.",
                help_en="The https address of your start page, e.g. https://home.<your domain>.",
            ),
        ),
        frame_option="url",
        off_by_default=True,
    ),
    # Dashboard met widgets (Jonas 6-12, docs/dashboard.md): een eigen startpagina per gebruiker
    # met widgets (klok, verder kijken, recente bestanden, agenda, meldingen, opslag, links,
    # notitie, systeemstatus, ...). Indeling in setting "dashboards", geen migratie.
    Plugin(
        id="dashboard",
        category="functie",
        menu="start",
        name="Dashboard",
        name_en="Dashboard",
        description="Een eigen dashboard met widgets: klok, verder kijken, nieuw in media, "
        "recente bestanden, agenda en taken, meldingen, opslag, snelkoppelingen, een notitie en "
        "(voor beheerders) de systeemstatus. Elke gebruiker kiest en schikt zijn eigen widgets.",
        description_en="Your own dashboard with widgets: clock, continue watching, new in media, "
        "recent files, calendar and tasks, notifications, storage, shortcuts, a note and (for "
        "admins) the system status. Every user picks and arranges their own widgets.",
        routers=("app.routers.dashboard:router",),
    ),
    # Film- en serie-info (Jonas 6-12, docs/filminfo.md): makers, acteurs met foto, trailer en
    # meer uit TMDB bij een gekoppelde film of serie. Opgehaald bij het openen van de pagina
    # (cache 6 uur), geen migratie. Uit = geen routes, geen blok op de pagina, geen verkeer.
    Plugin(
        id="filminfo",
        category="functie",
        menu="media",
        name="Film- en serie-info",
        name_en="Movie and show info",
        description="Meer info bij films en series uit TMDB: regie, scenario, acteurs met foto en "
        "rol, trailer, tagline, studio, land en kijkcijfers. Gebruikt de TMDB-sleutel van Media "
        "(gratis); de browser praat nooit rechtstreeks met TMDB.",
        description_en="More info on movies and shows from TMDB: director, writers, cast with "
        "photo and role, trailer, tagline, studio, country and rating. Uses the TMDB key from "
        "Media (free); the browser never talks to TMDB directly.",
        routers=("app.routers.filminfo:router",),
        permissions=("bestanden-lezen", "netwerk"),
    ),
    # Opslag per bestand (Jonas 7-12): de blobs van een bestand of map, met grootte, plek en
    # aantal kopieën (app/blobinfo.py). Rechtsklik "Opslag" in Bestanden; eigen chunk. Geen
    # migratie, geen taak. Uit = geen route, geen menu-item.
    Plugin(
        id="blobinfo",
        category="functie",
        menu="bestanden",
        name="Opslag per bestand",
        name_en="Storage per file",
        description='Rechtsklik "Opslag" in Bestanden: welke blobs (de inhoud op de schijf) een '
        "bestand of map gebruikt, ook die van eerdere versies, hoe groot ze zijn, waar ze staan "
        "en met hoeveel kopieën. Dezelfde inhoud staat maar één keer op de schijf.",
        description_en='Right-click "Storage" in Files: which blobs (the content on disk) a file '
        "or folder uses, including earlier versions, how large they are, where they are stored "
        "and with how many copies. Identical content is stored only once.",
        routers=("app.routers.blobinfo:router",),
        permissions=("bestanden-lezen",),
    ),
    # Technische uitleg (docs/uitleg.md): een knop "Hoe werkt dit?" in de paginakop met wat er
    # achter de pagina gebeurt en waar je kijkt bij problemen. Alleen web (eigen chunk); geen
    # routes, taken of migraties. Uit = geen knop.
    Plugin(
        id="uitleg",
        category="functie",
        menu="systeem",
        name="Technische uitleg",
        name_en="Technical explanations",
        description='Een knop "Hoe werkt dit?" bij elke pagina: welke onderdelen meedoen (bv. '
        "Prowlarr en qBittorrent bij Verzoeken), hoe het verloopt, waar je het instelt en wat je "
        "doet als het niet werkt. Handig bij het zoeken naar fouten.",
        description_en='A "How does this work?" button on every page: which parts take part (e.g. '
        "Prowlarr and qBittorrent for Requests), how it flows, where to set it up and what to do "
        "when it does not work. Handy for troubleshooting.",
    ),
    # Games (Jonas 6-12, feature "Nieuwe bibliotheek Games"): een bibliotheek Games (eigen
    # kopieën in het cluster) met een pagina Games, en Games als soort bij Torrents. Geen
    # migratie, geen taak. Uit = geen routes, geen pagina; de map en zijn bestanden blijven.
    Plugin(
        id="games",
        category="functie",
        menu="media",
        name="Games",
        name_en="Games",
        description="Een bibliotheek voor spellen: maak van een map een bibliotheek Games, kies "
        "hoeveel kopieën het cluster bewaart, en download games via Torrents naar die "
        "bibliotheek. Pagina Games met per spel de grootte en het hoesje.",
        description_en="A library for games: turn a folder into a Games library, choose how many "
        "copies the cluster keeps, and download games with Torrents into it. Games page with "
        "size and cover per game.",
        routers=("app.routers.games:router",),
        permissions=("bestanden-lezen",),
    ),
    # Boeken (Jonas 7-12, vervangt Readarr, docs/boeken.md): een bibliotheek Boeken (eigen
    # kopieën in het cluster) met schrijvers en boeken van Open Library, gevolgde boeken vanzelf
    # zoeken (Prowlarr) en downloaden (qBittorrent), e-books en luisterboeken, overnemen uit
    # Readarr. Eigen tabellen (0056); uit = geen routes, geen taak, geen pagina; de bibliotheek,
    # de bestanden en de lijsten blijven.
    Plugin(
        id="boeken",
        category="functie",
        menu="media",
        name="Boeken",
        name_en="Books",
        description="Boeken zoals Readarr: maak van een map een bibliotheek Boeken (kies hoeveel "
        "kopieën het cluster bewaart), volg schrijvers en boeken (gegevens en hoezen van Open "
        "Library), en laat ontbrekende e-books en luisterboeken vanzelf zoeken via Prowlarr "
        "(ook RSS) en downloaden met qBittorrent of usenet (SABnzbd, NZBGet). Profielen voor "
        "formaten, upgrades en releases, lijsten (Goodreads, Open Library, CSV), hernoemen, "
        "samenvoegen, bulk, kalender met iCal, status, en overnemen uit Readarr. Lezen in de "
        "browser (EPUB), luisteren in de muziekspeler, Mijn boeken (ook uit Goodreads of "
        "StoryGraph), een OPDS-catalogus, naar je e-reader mailen en een melding bij een nieuw "
        "boek.",
        description_en="Books like Readarr: turn a folder into a Books library (choose how many "
        "copies the cluster keeps), follow authors and books (data and covers from Open "
        "Library), and have missing e-books and audiobooks searched with Prowlarr (also RSS) "
        "and downloaded with qBittorrent or usenet (SABnzbd, NZBGet). Profiles for formats, "
        "upgrades and releases, lists (Goodreads, Open Library, CSV), renaming, merging, bulk "
        "edits, calendar with iCal, status, and take over from Readarr. Read in the browser "
        "(EPUB), listen in the music player, My books (also from Goodreads or StoryGraph), an "
        "OPDS catalogue, mail to your e-reader and a notification for a new book.",
        routers=(
            "app.routers.boeken:router",
            "app.routers.boeken:covers_router",
            "app.routers.boeken_meer:router",
            "app.routers.boeken_lezen:router",
            "app.routers.boeken_opds:router",
        ),
        tasks=("app.boeken.engine:loop",),
        permissions=("bestanden-lezen", "bestanden-schrijven", "netwerk", "achtergrond"),
        migrations=("0056", "0065"),
        data_dirs=("boeken",),
    ),
    # Muziek per map (Jonas 6-12, docs/muziekmappen.md): de submappen van een muziekbibliotheek
    # met een afbeelding en eigen naam/volgorde per map, profielen met afspeellijsten, en een
    # map of lijst in één keer downloaden (de bestaande zip). Geen migratie (settings
    # music_folders en music_public). Uit = geen routes, geen tabbladen.
    Plugin(
        id="muziekmappen",
        category="functie",
        menu="media",
        name="Muziek per map",
        name_en="Music by folder",
        description="Muziek per submap: elke map met een afbeelding (cover.jpg of zelf gekozen), "
        "eigen naam en volgorde. Profielen: zet afspeellijsten op je profiel en bekijk die van "
        "anderen. Een map of afspeellijst in één keer downloaden als zip.",
        description_en="Music by subfolder: each folder with an image (cover.jpg or chosen), its "
        "own name and order. Profiles: put playlists on your profile and browse those of others. "
        "Download a folder or playlist at once as a zip.",
        routers=("app.routers.muziekmappen:router",),
        permissions=("bestanden-lezen",),
    ),
    # VaultX-ontvangst (Jonas 6-12, docs/vaultx.md): VaultX zet versleutelde alleen-lezen
    # snapshots van kluizen en notities op media (protocol van VaultX, /api/vaultx-sync/v1).
    # Media bewaart de bytes en toont de viewer van VaultX in een sandbox. Geen migratie
    # (bestanden in data_dir/vaultx). Standaard uit: zonder token kan niemand sturen.
    Plugin(
        id="vaultx",
        category="integratie",
        menu="tools",
        subgroup="netwerk",
        name="VaultX-snapshots",
        name_en="VaultX snapshots",
        description="Ontvangt de versleutelde alleen-lezen snapshots van VaultX (kluizen en "
        "notities). Ligt VaultX plat, dan open je ze hier in de viewer van VaultX, met je "
        "wachtzin en master password (alles in je browser).",
        description_en="Receives VaultX's encrypted read-only snapshots (vaults and notes). If "
        "VaultX is down, open them here in VaultX's viewer with your passphrase and master "
        "password (all in your browser).",
        routers=("app.routers.vaultx:router",),
        options=(
            Option(
                key="token",
                label="Token voor VaultX",
                label_en="Token for VaultX",
                kind="secret",
                help="Een lang willekeurig token (bv. openssl rand -hex 32); hetzelfde in "
                "VaultX → Integraties → Sync met media.",
                help_en="A long random token (e.g. openssl rand -hex 32); the same in "
                "VaultX → Integrations → Sync with media.",
            ),
            Option(
                key="max_mb",
                label="Grootste snapshot (MB)",
                label_en="Largest snapshot (MB)",
                kind="number",
                default=1024,
            ),
        ),
        permissions=("bestanden-schrijven", "netwerk"),
        off_by_default=True,
        data_dirs=("vaultx",),
    ),
    # Websites volgen (Jonas 7-12, vervangt changedetection.io; docs/websites.md): websites om de
    # zoveel tijd ophalen, een snapshot bij elke wijziging, de verschillen tonen, meldingen. De
    # Chrome-extensie van changedetection.io werkt mee (zelfde API onder /websites/api/v1).
    # Eigen tabellen (0046); uit = geen routes, geen taak, geen tab; de gegevens blijven.
    Plugin(
        id="websites",
        category="functie",
        menu="tools",
        subgroup="web",
        name="Websites volgen",
        name_en="Website changes",
        description="Websites om de zoveel tijd laten ophalen, elke versie bewaren en zien wat er "
        "veranderde, met een melding bij een wijziging. Ook een deel van een pagina (CSS-selector "
        "of XPath). Werkt met de Chrome-extensie van changedetection.io.",
        description_en="Fetch websites every so often, keep every version and see what changed, "
        "with a notification on a change. Also part of a page (CSS selector or XPath). Works with "
        "the changedetection.io Chrome extension.",
        routers=("app.routers.websites:router", "app.routers.websites:compat_router"),
        tasks=("app.websites:loop",),
        migrations=("0046",),
        options=(
            Option(
                key="alleen_internet",
                label="Alleen adressen op internet",
                label_en="Internet addresses only",
                kind="bool",
                default=False,
                help="Aan: de server haalt geen pagina's uit het eigen netwerk (192.168.…, "
                "localhost) op.",
                help_en="On: the server does not fetch pages from the local network "
                "(192.168.…, localhost).",
            ),
        ),
        permissions=("netwerk", "achtergrond"),
    ),
    # Webscraper (Jonas 7-12, vervangt Harvester; docs/webscraper.md): opdrachten die items uit
    # pagina's halen (CSS-selector, XPath of JSON-pad per veld), ook de volgende pagina's en de
    # detailpagina's, om de zoveel tijd; ziet wat nieuw is, veranderde of verdween. Export (CSV,
    # JSON), feed (RSS, JSON Feed), webhook. Bovenop de selectors van Websites volgen, maar los
    # van die plugin aan of uit. Eigen tabellen (0054); uit = geen routes, geen taak, geen tab.
    Plugin(
        id="webscraper",
        category="functie",
        menu="tools",
        subgroup="web",
        name="Webscraper",
        name_en="Web scraper",
        description="Gegevens van websites verzamelen: per opdracht de items op een pagina "
        "(producten, advertenties, tabelrijen, een JSON-API) met hun velden, ook over meerdere "
        "pagina's en detailpagina's, om de zoveel tijd. Toont wat nieuw is of veranderde, met "
        "een melding, export naar CSV of JSON, een RSS-feed en een webhook.",
        description_en="Collect data from websites: per job the items on a page (products, "
        "listings, table rows, a JSON API) with their fields, also across several pages and "
        "detail pages, every so often. Shows what is new or changed, with a notification, "
        "export to CSV or JSON, an RSS feed and a webhook.",
        routers=("app.routers.webscraper:router",),
        tasks=("app.scraper:loop",),
        migrations=("0054",),
        options=(
            Option(
                key="alleen_internet",
                label="Alleen adressen op internet",
                label_en="Internet addresses only",
                kind="bool",
                default=False,
                help="Aan: de server haalt geen pagina's uit het eigen netwerk (192.168.…, "
                "localhost) op en stuurt er geen webhook naartoe.",
                help_en="On: the server does not fetch pages from the local network "
                "(192.168.…, localhost) and sends no webhook there.",
            ),
        ),
        permissions=("netwerk", "achtergrond"),
    ),
    # Camera's (Jonas 7-12, vervangt motionEye; docs/camera.md): RTSP- en ONVIF-camera's opnemen
    # met bewegingsdetectie en een tijdlijn. De opnemer draait LOS (infra/camera, ook op arm64 zoals
    # de Raspberry Pi met de SSD) en houdt de video op zijn eigen schijf, niet in SeaweedFS. De app
    # bewaart niets: ze geeft door met het token. Uit = geen routes, geen taak, geen tab.
    Plugin(
        id="camera",
        category="functie",
        menu="camera",
        name="Camera's",
        name_en="Cameras",
        description="Bewakingscamera's (RTSP en ONVIF) opnemen met bewegingsdetectie: live beeld, "
        "een tijdlijn per dag en meldingen bij beweging. De opnames staan op de schijf van de "
        "losse camera-opnemer (niet in de replicatie), met een bewaartijd per camera.",
        description_en="Record security cameras (RTSP and ONVIF) with motion detection: live view, "
        "a timeline per day and notifications on motion. Recordings live on the disk of the "
        "separate camera recorder (not replicated), with a retention time per camera.",
        routers=(
            "app.routers.camera:router",
            "app.routers.camera:media_router",
            "app.routers.camera:admin_router",
        ),
        tasks=("app.camera:watch",),
        options=(
            Option(
                key="recorder_url",
                label="Adres van de opnemer",
                label_en="Recorder address",
                kind="url",
                help="Bv. http://192.168.1.50:8640 (de camera-opnemer, infra/camera).",
                help_en="E.g. http://192.168.1.50:8640 (the camera recorder, infra/camera).",
            ),
            Option(
                key="token",
                label="Token van de opnemer",
                label_en="Recorder token",
                kind="secret",
                help="Hetzelfde als CAMERA_TOKEN van de opnemer.",
                help_en="The same as the recorder's CAMERA_TOKEN.",
            ),
        ),
        permissions=("netwerk", "achtergrond"),
        off_by_default=True,
    ),
    # Overdracht (Jonas 7-12, vervangt Gokapi; docs/overdracht.md): WeTransfer-achtig bestanden
    # versturen met een downloadlink (maximum aantal downloads, vervaldatum, wachtwoord, log van
    # elke download) en ontvangstlinks. Geen grens op de bestandsgrootte (hervatbaar uploaden).
    # De bestanden staan in Bestanden onder Overdrachten/. Uit: geen routes, geen taak, geen tab;
    # de links geven 404 en de bestanden blijven staan.
    Plugin(
        id="overdracht",
        category="functie",
        menu="bestanden",
        name="Bestandsoverdracht",
        name_en="File transfer",
        description="Bestanden versturen zoals met WeTransfer of Gokapi: uploaden zonder grens op "
        "de grootte en een downloadlink delen, met een maximum aantal downloads, een vervaldatum "
        "en een wachtwoord, en een log van elke download. Ook ontvangstlinks waarmee iemand "
        "zonder account bestanden bij je zet.",
        description_en="Send files like with WeTransfer or Gokapi: upload without a size limit "
        "and share a download link, with a maximum number of downloads, an expiry date and a "
        "password, and a log of every download. Also request links that let someone without an "
        "account send files to you.",
        routers=("app.routers.overdracht:router",),
        tasks=("app.overdracht:loop",),
        migrations=("0048", "0066"),
        permissions=("bestanden-schrijven", "achtergrond"),
    ),
    # Downloader (Jonas 13-12, vervangt pyLoad; docs/downloader.md): alles downloaden. Links
    # plakken (of een linklijst), per pakket naar een map in Bestanden of naar je eigen pc (de
    # browser haalt het op als het klaar is). http(s) en ftp(s) hervatbaar en in stukken tegelijk,
    # video's van sites via de YouTube-helper (yt-dlp), torrents via Media → Torrents (mediabeheer,
    # beheerder). Per pakket een vinkje voor ClamAV (plugin virusscan) en voor uitpakken (tools).
    # Eigen tabellen (0062); uit = geen routes, geen taak, geen tab; de gegevens blijven.
    Plugin(
        id="downloader",
        category="functie",
        menu="bestanden",
        name="Downloader",
        name_en="Downloader",
        description="Alles downloaden zoals met pyLoad: links of een linklijst plakken, en het "
        "komt in een map in Bestanden of op je eigen pc. Hervat na een onderbreking, downloadt "
        "in stukken tegelijk, ook ftp, video's van websites (yt-dlp) en torrents (via Media → "
        "Torrents). Per download een vinkje om eerst met ClamAV te scannen en om archieven uit "
        "te pakken.",
        description_en="Download anything like with pyLoad: paste links or a link list, and it "
        "lands in a folder in Files or on your own PC. Resumes after an interruption, downloads "
        "in parallel chunks, also ftp, videos from websites (yt-dlp) and torrents (via Media → "
        "Torrents). Per download a checkbox to scan with ClamAV first and to unpack archives.",
        routers=("app.routers.downloader:router",),
        tasks=("app.downloader.service:loop",),
        migrations=("0062",),
        data_dirs=("downloader",),
        options=(
            Option(
                key="parallel",
                label="Downloads tegelijk",
                label_en="Downloads at once",
                kind="number",
                default=3,
            ),
            Option(
                key="parts",
                label="Stukken per download",
                label_en="Chunks per download",
                kind="number",
                default=4,
                help="Grote bestanden in zoveel stukken tegelijk (als de server het kan).",
                help_en="Large files in this many chunks at once (if the server allows it).",
            ),
            Option(
                key="speed_kb",
                label="Snelheidsgrens (KB/s)",
                label_en="Speed limit (KB/s)",
                kind="number",
                default=0,
                help="Voor alle downloads samen; 0 = geen grens.",
                help_en="For all downloads together; 0 = no limit.",
            ),
            Option(
                key="max_gb",
                label="Grootste download (GB)",
                label_en="Largest download (GB)",
                kind="number",
                default=0,
                help="0 = geen grens.",
                help_en="0 = no limit.",
            ),
            Option(
                key="keep_days",
                label="Bestanden voor de pc bewaren (dagen)",
                label_en="Keep files for the PC (days)",
                kind="number",
                default=7,
                help="Daarna haalt de server ze weg.",
                help_en="After that the server deletes them.",
            ),
            Option(
                key="lan",
                label="Ook adressen in het eigen netwerk",
                label_en="Local network addresses too",
                kind="bool",
                default=False,
                help="Uit: de server downloadt niets van 192.168.…, localhost en dergelijke.",
                help_en="Off: the server downloads nothing from 192.168.…, localhost and such.",
            ),
        ),
        permissions=("bestanden-schrijven", "netwerk", "achtergrond"),
    ),
    # Thuis (Jonas 7-12, docs/thuis.md): een eigen hoofdcategorie in het menu. De basis (thuis)
    # heeft het overzicht, de herinneringen (melding via belletje/ntfy/mail en de agenda "Thuis")
    # en de tabellen (0049, ook voor de onderdelen); elk onderdeel is een eigen plugin die thuis
    # vraagt. Uit: geen routes, geen taak, geen tab; de gegevens blijven.
    Plugin(
        id="thuis",
        category="functie",
        menu="thuis",
        subgroup="huishouden",
        name="Thuis",
        name_en="Home",
        description="De basis van Thuis: een overzicht van alles in huis en de herinneringen "
        "(keuring, water geven, garantie, betalingen, …) als melding (belletje, ntfy, mail) en "
        'in de agenda "Thuis". Nodig voor de onderdelen van Thuis.',
        description_en="The base of Home: an overview of everything in the house and the "
        "reminders (inspection, watering, warranty, payments, …) as notification (bell, ntfy, "
        'mail) and in the "Home" calendar. Needed by the parts of Home.',
        routers=("app.routers.thuis:router",),
        tasks=("app.thuis.herinneringen:loop",),
        migrations=("0049",),
        options=(
            Option(
                key="agenda",
                label="Herinneringen in de agenda",
                label_en="Reminders in the calendar",
                kind="bool",
                default=True,
                help='Een agenda "Thuis" met elke herinnering op haar vervaldag (plugin Agenda).',
                help_en='A "Home" calendar with every reminder on its due date (Agenda plugin).',
            ),
        ),
        permissions=("bestanden-schrijven", "achtergrond"),
    ),
    # Weer (Jonas 8-12, vervangt een losse weer-app; docs/weer.md): Open-Meteo (gratis,
    # zonder sleutel), radar van RainViewer, waarschuwingen van MeteoAlarm, alles server-side uit
    # een cache die de taak ververst. Start-tegel, meldingen met probleem-ID, adviezen voor Thuis.
    # Uit = geen routes, geen taak, geen tegel; de cache blijft in setting weer:*.
    Plugin(
        id="weer",
        category="functie",
        menu="thuis",
        subgroup="huishouden",
        name="Weer",
        name_en="Weather",
        description="Het weer zoals een losse weer-app, maar uitgebreid: nu, per uur, 14 dagen, "
        "regen binnen het uur, neerslagradar, waarschuwingen (geel/oranje/rood) per provincie, "
        "UV, luchtkwaliteit, pollen en maanfase. Meldingen bij waarschuwingen en eigen drempels "
        "(vorst, storm, regen, hitte), een tegel op Start en adviezen voor Thuis. Weerdata: "
        "Open-Meteo.com (CC BY 4.0), radar RainViewer, waarschuwingen MeteoAlarm.",
        description_en="The weather like a separate weather app, but more: now, hourly, 14 days, "
        "rain "
        "within the hour, precipitation radar, warnings (yellow/orange/red) per province, UV, air "
        "quality, pollen and moon phase. Notifications for warnings and your own thresholds "
        "(frost, storm, rain, heat), a tile on Start and advice for Home. Weather data: "
        "Open-Meteo.com (CC BY 4.0), radar RainViewer, warnings MeteoAlarm.",
        routers=("app.routers.weer:router",),
        tasks=("app.weer.dienst:loop",),
        options=(
            Option(
                key="standaardlocatie",
                label="Standaardlocatie",
                label_en="Default location",
                default="",
                help="Naam, breedtegraad, lengtegraad, bv. Gent, 51.054, 3.717. Voor wie zelf nog "
                "niets koos. Leeg: Brussel.",
                help_en="Name, latitude, longitude, e.g. Ghent, 51.054, 3.717. For users who did "
                "not pick one yet. Empty: Brussels.",
            ),
            Option(
                key="meldingen",
                label="Meldingen",
                label_en="Notifications",
                kind="bool",
                default=True,
                help="Waarschuwingen en eigen drempels als melding (belletje, ntfy).",
                help_en="Warnings and own thresholds as notifications (bell, ntfy).",
            ),
            Option(
                key="radar",
                label="Neerslagradar",
                label_en="Precipitation radar",
                kind="bool",
                default=True,
                help="RainViewer (gratis, persoonlijk gebruik): afgelopen 2 uur.",
                help_en="RainViewer (free, personal use): last 2 hours.",
            ),
            Option(
                key="ochtend_uur",
                label="Uur van de ochtendsamenvatting",
                label_en="Hour of the morning summary",
                kind="number",
                default=7,
                help="Standaard voor wie de ochtendsamenvatting aanzet (4-11).",
                help_en="Default for users who turn on the morning summary (4-11).",
            ),
            Option(
                key="bron",
                label="Weerbron",
                label_en="Weather source",
                default="open-meteo",
                help="open-meteo (gratis, zonder sleutel). Een andere bron kan later zonder "
                "herbouw.",
                help_en="open-meteo (free, no key). Another source can be added later.",
            ),
            Option(
                key="sleutel",
                label="Sleutel van de weerbron",
                label_en="Weather source key",
                kind="secret",
                default="",
                help="Leeg laten voor Open-Meteo. Nooit in de browser.",
                help_en="Leave empty for Open-Meteo. Never sent to the browser.",
            ),
        ),
        permissions=("netwerk", "achtergrond"),
    ),
    Plugin(
        id="navigatie",
        category="functie",
        menu="thuis",
        subgroup="huishouden",
        name="Navigatie",
        name_en="Navigation",
        description="Een eigen gps: kaart van OpenStreetMap (MapLibre, vectortegels) die offline "
        "op het platform staat, routes voor auto, fiets en te voet via een eigen routeserver "
        "(Valhalla, infra/valhalla) en verkeersinfo van het Vlaams Verkeerscentrum. Regio's "
        "(België, Benelux, landen, wereld) installeer je hier, met de grootte vooraf. Ontworpen "
        "om later ook offline in de Android-app en in de auto te werken.",
        description_en="Your own GPS: an OpenStreetMap map (MapLibre, vector tiles) stored "
        "offline on the platform, routes by car, bike and on foot via your own routing server "
        "(Valhalla, infra/valhalla) and traffic info from the Flemish Traffic Centre. Install "
        "regions (Belgium, Benelux, countries, world) here, with their size shown first. "
        "Designed to work offline in the Android app and in the car later.",
        routers=("app.routers.navigatie:router",),
        data_dirs=("navigatie",),
        options=(
            Option(
                key="routeserver",
                label="Adres van de routeserver (Valhalla)",
                label_en="Routing server address (Valhalla)",
                kind="url",
                help="De container uit infra/valhalla in het LAN, bv. http://192.168.1.20:8002. "
                "Leeg: kaart zonder routes.",
                help_en="The container from infra/valhalla on the LAN, e.g. "
                "http://192.168.1.20:8002. Empty: map without routes.",
            ),
            Option(
                key="opslag",
                label="Opslagmap voor kaarten",
                label_en="Storage folder for maps",
                help="Een map in de container van het platform. Leeg: <datamap>/navigatie. Een "
                "regio is honderden MB tot (wereld) ± 120 GB.",
                help_en="A folder inside the platform container. Empty: <data folder>/navigatie. "
                "A region is hundreds of MB up to (world) about 120 GB.",
            ),
            Option(
                key="verkeer",
                label="Verkeersinfo",
                label_en="Traffic info",
                kind="bool",
                default=True,
                help="Files, ongevallen, werken en afsluitingen op de kaart en langs je route; "
                "afgesloten wegen vermijden.",
                help_en="Jams, accidents, roadworks and closures on the map and along your route; "
                "avoid closed roads.",
            ),
            Option(
                key="verkeer_bronnen",
                label="Verkeersbronnen",
                label_en="Traffic sources",
                default="vvc",
                help="Met komma's. vvc = Vlaams Verkeerscentrum (DATEX II). Andere landen en "
                "TomTom/HERE komen later.",
                help_en="Comma separated. vvc = Flemish Traffic Centre (DATEX II). Other "
                "countries and TomTom/HERE come later.",
            ),
            Option(
                key="vvc_url",
                label="Adres van de DATEX II-feed",
                label_en="DATEX II feed address",
                kind="url",
                help="Leeg: https://www.verkeerscentrum.be/uitwisseling/datex2v3full",
                help_en="Empty: https://www.verkeerscentrum.be/uitwisseling/datex2v3full",
            ),
            Option(
                key="zoekdienst",
                label="Adressen zoeken (Nominatim)",
                label_en="Address search (Nominatim)",
                kind="url",
                help="Leeg: de publieke Nominatim van OpenStreetMap (max. 1 zoekopdracht per "
                "seconde). Een eigen Nominatim kan hier.",
                help_en="Empty: OpenStreetMap's public Nominatim (max 1 search per second). Your "
                "own Nominatim can go here.",
            ),
            Option(
                key="tegelbron",
                label="Bron van de wereldkaart",
                label_en="World map source",
                kind="url",
                help="Leeg: de dagelijkse build van Protomaps (https://build.protomaps.com/"
                "{datum}.pmtiles). Elk PMTiles v3-bestand met de Protomaps-indeling werkt.",
                help_en="Empty: the Protomaps daily build (https://build.protomaps.com/"
                "{datum}.pmtiles). Any PMTiles v3 file with the Protomaps schema works.",
            ),
            Option(
                key="maxzoom",
                label="Hoogste zoomniveau",
                label_en="Highest zoom level",
                kind="number",
                default=15,
                help="15 = alle details (elke straat, elk huis). 14 is ± de helft kleiner; de "
                "kaart vergroot dan zelf.",
                help_en="15 = all detail. 14 is about half the size; the map then overzooms.",
            ),
            Option(
                key="assets",
                label="Bron van lettertypes en iconen",
                label_en="Fonts and icons source",
                kind="url",
                help="Leeg: https://protomaps.github.io/basemaps-assets (één keer opgehaald en "
                "daarna lokaal).",
                help_en="Empty: https://protomaps.github.io/basemaps-assets (fetched once, then "
                "local).",
            ),
        ),
        permissions=("netwerk",),
        off_by_default=True,
    ),
    Plugin(
        id="thuis-voertuigen",
        category="functie",
        menu="thuis",
        subgroup="huishouden",
        name="Voertuigen",
        name_en="Vehicles",
        description="Auto's en moto's: tanken met verbruik, onderhoud, herstellingen, kosten en "
        "kilometerstanden, met herinneringen voor keuring, verzekering en onderhoud. Vervangt "
        "LubeLogger (overnemen via zijn API of CSV).",
        description_en="Cars and motorbikes: fuel-ups with consumption, maintenance, repairs, "
        "costs and odometer readings, with reminders for inspection, insurance and service. "
        "Replaces LubeLogger (import via its API or CSV).",
        requires=("thuis",),
        routers=("app.routers.thuis_voertuigen:router",),
    ),
    Plugin(
        id="thuis-planten",
        category="functie",
        menu="thuis",
        subgroup="huishouden",
        name="Planten",
        name_en="Plants",
        description="Je planten met een dagboek, status, verzorging, foto's, groei en "
        "herinneringen (water, bemesten, sproeien, verpotten, winterrust), een ingebouwde "
        "plantengids en een overzicht. Vervangt Plant-it (overnemen via zijn API, met foto's en "
        "herinneringen).",
        description_en="Your plants with a diary, status, care, photos, growth and reminders "
        "(watering, fertilizing, misting, repotting, winter rest), a built-in plant guide and an "
        "overview. Replaces Plant-it (import via its API, with photos and reminders).",
        requires=("thuis",),
        routers=("app.routers.thuis_planten:router",),
    ),
    Plugin(
        id="thuis-inventaris",
        category="functie",
        menu="thuis",
        subgroup="huishouden",
        name="Inventaris",
        name_en="Inventory",
        description="Alles wat je in huis hebt, zoals Homebox: locatie, aankoop, serienummer, "
        "waarde, foto's en bonnetjes, met een herinnering voor de garantie afloopt.",
        description_en="Everything you own, like Homebox: location, purchase, serial number, "
        "value, photos and receipts, with a reminder before the warranty ends.",
        requires=("thuis",),
        routers=("app.routers.thuis_overig:inventaris",),
    ),
    Plugin(
        id="thuis-onderhoud",
        category="functie",
        menu="thuis",
        subgroup="huishouden",
        name="Huisonderhoud",
        name_en="Home maintenance",
        description="Terugkerende klussen in huis (filters, dakgoot, ketel, rookmelders) met een "
        "herinnering om de zoveel tijd.",
        description_en="Recurring chores around the house (filters, gutters, boiler, smoke "
        "alarms) with a reminder every so often.",
        requires=("thuis",),
        routers=("app.routers.thuis_overig:onderhoud",),
    ),
    Plugin(
        id="thuis-kosten",
        category="functie",
        menu="thuis",
        subgroup="geld",
        name="Vaste kosten",
        name_en="Fixed costs",
        description="Abonnementen en vaste kosten met het totaal per maand en per jaar, "
        "betaaldata en een herinnering voor een contract afloopt.",
        description_en="Subscriptions and fixed costs with the total per month and year, payment "
        "dates and a reminder before a contract ends.",
        requires=("thuis",),
        routers=("app.routers.thuis_overig:kosten",),
    ),
    Plugin(
        id="thuis-recepten",
        category="functie",
        menu="thuis",
        subgroup="keuken",
        name="Recepten",
        name_en="Recipes",
        description="Recepten (ook overnemen van een receptensite), categorieën en labels, "
        "porties schalen, kookwekker, een weekmenu en een boodschappenlijst, zoals Mealie. "
        "Vervangt Nextcloud Cookbook (overnemen uit de map Recipes of via zijn API, exporteren "
        "als Cookbook-zip).",
        description_en="Recipes (also imported from a recipe site), categories and labels, "
        "scaling servings, kitchen timer, a weekly menu and a shopping list, like Mealie. "
        "Replaces Nextcloud Cookbook (import from the Recipes folder or via its API, export as a "
        "Cookbook zip).",
        requires=("thuis",),
        routers=(
            "app.routers.thuis_recepten:recepten",
            "app.routers.thuis_recepten:boodschappen",
            "app.routers.thuis_recepten:menu",
        ),
    ),
    Plugin(
        id="thuis-documenten",
        category="functie",
        menu="bestanden",
        name="Documentenkluis",
        name_en="Document vault",
        description="Belangrijke papieren (identiteitskaart, paspoort, polissen, "
        "garantiebewijzen) met de bestanden in Bestanden en een herinnering voor ze vervallen.",
        description_en="Important papers (ID card, passport, policies, warranties) with the files "
        "in Files and a reminder before they expire.",
        requires=("thuis",),
        routers=("app.routers.thuis_overig:documenten",),
    ),
    Plugin(
        id="thuis-verbruik",
        category="functie",
        menu="thuis",
        subgroup="huishouden",
        name="Verbruik",
        name_en="Energy use",
        description="Stroom (P1-meter), gas en water uit Home Assistant: verbruik per uur, dag, "
        "week, maand en jaar, met kosten.",
        description_en="Electricity (P1 meter), gas and water from Home Assistant: usage per "
        "hour, day, week, month and year, with costs.",
        requires=("thuis",),
        routers=(
            "app.routers.thuis_verbruik:router",
            "app.routers.thuis_verbruik:meters",
        ),
        tasks=("app.thuis.verbruik:loop",),
        options=(
            Option(
                key="ha_url",
                label="Adres van Home Assistant",
                label_en="Home Assistant address",
                kind="url",
                help="Bv. http://192.168.1.30:8123",
                help_en="E.g. http://192.168.1.30:8123",
            ),
            Option(
                key="ha_token",
                label="Long-lived token",
                label_en="Long-lived token",
                kind="secret",
                help="In Home Assistant: je profiel → Beveiliging → Long-lived access tokens.",
                help_en="In Home Assistant: your profile → Security → Long-lived access tokens.",
            ),
        ),
        permissions=("netwerk", "achtergrond"),
    ),
    # Budget (Jonas 7-12, docs/budget.md): vervangt Actual Budget. Een envelopbudget met
    # rekeningen, transacties, bankimport, regels, vaste transacties en rapporten; overnemen uit
    # de export van Actual. Migratie 0050; taak = vaste transacties boeken.
    Plugin(
        id="budget",
        category="functie",
        menu="thuis",
        subgroup="geld",
        name="Budget",
        name_en="Budget",
        description="Een envelopbudget zoals Actual Budget: rekeningen, transacties (ook "
        "gesplitst en overschrijvingen), enveloppen per maand met doelen, bankafschriften "
        "inlezen (CSV, OFX, QIF, CAMT.053), regels, vaste transacties en rapporten. Neemt een "
        "budget uit Actual over (de zip van Exporteren).",
        description_en="An envelope budget like Actual Budget: accounts, transactions (also "
        "split and transfers), envelopes per month with goals, bank statement import (CSV, "
        "OFX, QIF, CAMT.053), rules, scheduled transactions and reports. Imports a budget from "
        "Actual (the Export zip).",
        routers=("app.routers.budget:router",),
        tasks=("app.budget.schedules:loop",),
        migrations=("0051",),
        permissions=("achtergrond",),
    ),
    # Netwerk testen (Jonas 7-12, docs/netwerk.md): een eigen hoofdcategorie in het menu.
    Plugin(
        id="netwerk-snelheid",
        category="functie",
        menu="tools",
        subgroup="netwerk",
        name="Snelheidstest",
        name_en="Speed test",
        description="Meet de snelheid tussen je apparaat en de server (download, upload, ping en "
        "jitter), zoals OpenSpeedTest, en bewaart de uitslagen.",
        description_en="Measures the speed between your device and the server (download, "
        "upload, ping and jitter), like OpenSpeedTest, and keeps the results.",
        routers=("app.routers.netwerk_snelheid:router",),
        migrations=("0049",),
    ),
    Plugin(
        id="netwerk-sitecheck",
        category="functie",
        menu="tools",
        subgroup="netwerk",
        name="Site-check",
        name_en="Site check",
        description="Alles over een website van buitenaf, zoals Web-Check: DNS, certificaat, "
        "beveiligingsheaders, doorverwijzingen, cookies, open poorten, techniek en domein.",
        description_en="Everything about a website from the outside, like Web-Check: DNS, "
        "certificate, security headers, redirects, cookies, open ports, technology and domain.",
        routers=("app.routers.netwerk_sitecheck:router",),
        migrations=("0049",),
        options=(
            Option(
                key="doh_url",
                label="DNS-over-HTTPS",
                label_en="DNS over HTTPS",
                kind="url",
                default="https://cloudflare-dns.com/dns-query",
                help="De resolver voor de DNS-records (JSON-API).",
                help_en="The resolver for the DNS records (JSON API).",
            ),
            Option(
                key="ports",
                label="Poorten controleren",
                label_en="Check ports",
                kind="bool",
                default=True,
            ),
        ),
        permissions=("netwerk",),
    ),
    # AI-assistent (Jonas 7-12; docs/assistent.md): een chatbot die meekijkt met wat je op het
    # scherm hebt (pagina, selectie, tekst: geen screenshots) en meehelpt via de eigen API, met een
    # bevestiging bij elke wijziging. Draait op de bestaande Ollama op CT 151 met het model dat daar
    # al geladen is: het platform laadt zelf geen model en maakt keep_alive nooit korter.
    # Wachtrij en time-outs: de GPU is in tijdsloten verdeeld. Standaard uit. Geen tabellen.
    Plugin(
        id="assistent",
        category="functie",
        menu="systeem",
        name="AI-assistent",
        name_en="AI assistant",
        description="Een chatbot rechtsboven, naast de meldingen, die meekijkt met de pagina "
        "waarop je bent en meehelpt: bestanden zoeken en ordenen, teksten lezen, foto's en "
        "documenten bekijken, afspraken maken. Elke wijziging vraagt eerst je bevestiging. "
        "Draait op je eigen Ollama-server met het model dat daar al geladen is; is er niets "
        "geladen, dan laad je het met één knop.",
        description_en="A chatbot at the top right, next to the notifications, that looks at "
        "the page you are on and helps: find and organise files, read texts, look at photos and "
        "documents, make appointments. Every change asks for your confirmation first. Runs on "
        "your own Ollama server with the model already loaded there; if nothing is loaded, you "
        "load it with one button.",
        routers=("app.routers.assistent:router",),
        options=(
            Option(
                key="url",
                label="Adres van Ollama",
                label_en="Ollama address",
                kind="url",
                default="",
                help="De Ollama-server, bv. http://192.168.1.60:11434. Het platform past er niets "
                "aan.",
                help_en="The Ollama server, e.g. http://192.168.1.60:11434. The platform changes "
                "nothing there.",
            ),
            Option(
                key="model",
                label="Model",
                label_en="Model",
                help="Leeg: het model dat Ollama nu geladen heeft. Ingevuld: alleen dat model; "
                "staat er een ander geladen, dan wacht de assistent (hij laadt nooit een ander).",
                help_en="Empty: the model Ollama has loaded now. Filled in: only that model; if "
                "another is loaded the assistant waits (it never loads another one).",
            ),
            Option(
                key="laden_toestaan",
                label="Model vanzelf laden bij een vraag",
                label_en="Load the model automatically on a question",
                kind="bool",
                default=False,
                help="Staat er niets geladen, dan laadt de assistent het model zelf bij een "
                'vraag. Uit: alleen met de knop "Model laden" in het paneel. Nooit naast of '
                "in plaats van een ander model.",
                help_en="If nothing is loaded, the assistant loads the model itself on a "
                'question. Off: only with the "Load model" button in the panel. Never next '
                "to or instead of another model.",
            ),
            Option(
                key="laden_keep_alive",
                label="Geladen houden na laden (keep_alive)",
                label_en="Keep loaded after loading (keep_alive)",
                help="Alleen als de assistent het model zelf laadt: bv. 30m, 24h of -1 (altijd). "
                "Leeg: de standaard van de Ollama-server zelf.",
                help_en="Only when the assistant loads the model itself: e.g. 30m, 24h or -1 "
                "(always). Empty: the Ollama server's own default.",
            ),
            Option(
                key="tegelijk",
                label="Vragen tegelijk",
                label_en="Requests at once",
                kind="number",
                default=1,
                help="Hoeveel vragen tegelijk naar de GPU gaan; de rest wacht in de rij.",
                help_en="How many requests go to the GPU at once; the rest wait in line.",
            ),
            Option(
                key="wachten_s",
                label="Hoogstens wachten in de rij (s)",
                label_en="Max wait in line (s)",
                kind="number",
                default=180,
            ),
            Option(
                key="eerste_woord_s",
                label="Hoogstens wachten op een antwoord (s)",
                label_en="Max wait for an answer (s)",
                kind="number",
                default=180,
                help="Zolang de GPU met iets anders bezig is, kan het eerste woord even duren.",
                help_en="While the GPU is busy with something else, the first word can take "
                "a while.",
            ),
            Option(
                key="totaal_s",
                label="Hoogstens per antwoord (s)",
                label_en="Max per answer (s)",
                kind="number",
                default=600,
            ),
            Option(
                key="nadenken",
                label="Eerst nadenken (trager)",
                label_en="Think first (slower)",
                kind="bool",
                default=False,
                help="Voor een model dat kan nadenken (zoals Qwen3): eerst redeneren, dan "
                "antwoorden. Uit: sneller, beter om live mee te helpen.",
                help_en="For a model that can think (like Qwen3): reason first, then answer. "
                "Off: faster, better for live help.",
            ),
            Option(
                key="pauzevensters",
                label="Pauzevensters (minuten van elk uur)",
                label_en="Pause windows (minutes of each hour)",
                help="Bv. 20-35 om de upscaling voor te laten gaan: vragen wachten dan tot het "
                "venster voorbij is. Leeg: altijd.",
                help_en="E.g. 20-35 to let upscaling go first: requests wait until the window is "
                "over. Empty: always.",
            ),
            Option(
                key="kennis_map",
                label="Map met eigen notities (kennisbank)",
                label_en="Folder with own notes (knowledge base)",
                default="Kennisbank",
                help="De kennisbank doorzoekt de handleiding, de uitleg en de plugins, en ook de "
                "tekst- en markdownbestanden in deze map in Mijn bestanden van elke gebruiker "
                "(met submappen). Op trefwoorden, zonder extra model.",
                help_en="The knowledge base searches the manual, the explanations and the "
                "plugins, and also the text and markdown files in this folder in each user's My "
                "files (with subfolders). By keywords, without an extra model.",
            ),
        ),
        permissions=("bestanden-lezen", "bestanden-schrijven", "netwerk", "gpu"),
        off_by_default=True,
    ),
    # Jarvis (Jonas 13-12; docs/jarvis.md): de AI-assistent met spraak, handsfree. Een eigen
    # hoofdtabblad Jarvis, het wekwoord ("Jarvis"), spraak naar tekst en voorlezen, in het
    # Nederlands en het Engels. Het gesprek is dat van de assistent (dezelfde Ollama, hetzelfde
    # model: nooit een ander laden). Spraak gaat via de eigen spraakdienst infra/spraak
    # (whisper.cpp en Piper op de processor, geen grafische kaart). Uit: geen routes, geen tab,
    # geen JavaScript, geen microfoon (Permissions-Policy). Geen tabellen: er wordt niets bewaard.
    Plugin(
        id="jarvis",
        category="functie",
        menu="jarvis",
        name="Jarvis (spraak)",
        name_en="Jarvis (voice)",
        description='Praat met de AI-assistent: zeg "Jarvis" en stel je vraag, handsfree. Jarvis '
        "verstaat Nederlands en Engels, leest zijn antwoord voor en vraagt een wijziging met "
        '"ja" of "nee" te bevestigen. Een eigen tabblad, en ook in de Android-app (ook als '
        "assistent van je telefoon). Spraak wordt omgezet door je eigen spraakdienst "
        "(infra/spraak); er wordt niets bewaard.",
        description_en='Talk to the AI assistant: say "Jarvis" and ask your question, hands '
        "free. Jarvis understands Dutch and English, reads its answer aloud and asks you to "
        'confirm a change with "yes" or "no". A tab of its own, and in the Android app too '
        "(also as your phone's assistant). Speech is converted by your own speech service "
        "(infra/spraak); nothing is stored.",
        requires=("assistent",),
        routers=("app.routers.jarvis:router",),
        options=(
            Option(
                key="url",
                label="Adres van de spraakdienst",
                label_en="Speech service address",
                kind="url",
                help="De container uit infra/spraak in het LAN, bv. http://192.168.1.20:8089.",
                help_en="The container from infra/spraak on the LAN, e.g. "
                "http://192.168.1.20:8089.",
            ),
            Option(
                key="token",
                label="Token van de spraakdienst",
                label_en="Speech service token",
                kind="secret",
                help="SPRAAK_TOKEN in infra/spraak/.env.",
                help_en="SPRAAK_TOKEN in infra/spraak/.env.",
            ),
            Option(
                key="naam",
                label="Naam en wekwoord",
                label_en="Name and wake word",
                default="Jarvis",
                help='Zeg deze naam om Jarvis te wekken (bv. "Hé Jarvis, ..."). Een naam die '
                "goed klinkt en weinig in gewone zinnen voorkomt, werkt het best.",
                help_en='Say this name to wake Jarvis (e.g. "Hey Jarvis, ..."). A name that '
                "sounds clear and is rare in ordinary sentences works best.",
            ),
            Option(
                key="talen",
                label="Talen",
                label_en="Languages",
                default="nl,en",
                help="nl, en of nl,en. De eerste is de standaard als Jarvis twijfelt.",
                help_en="nl, en or nl,en. The first is the default when Jarvis is unsure.",
            ),
            Option(
                key="stem_server",
                label="Voorlezen met de spraakdienst",
                label_en="Read aloud with the speech service",
                kind="bool",
                default=True,
                help="Aan: dezelfde stem op elk toestel (Piper). Uit: de stem van de browser of "
                "de telefoon zelf.",
                help_en="On: the same voice on every device (Piper). Off: the voice of the "
                "browser or phone itself.",
            ),
            Option(
                key="stem_nl",
                label="Stem in het Nederlands",
                label_en="Dutch voice",
                default="nl_BE-nathalie-medium",
                help="Een Piper-stem, bv. nl_BE-nathalie-medium, nl_BE-rdh-medium of "
                "nl_NL-mls-medium.",
                help_en="A Piper voice, e.g. nl_BE-nathalie-medium, nl_BE-rdh-medium or "
                "nl_NL-mls-medium.",
            ),
            Option(
                key="stem_en",
                label="Stem in het Engels",
                label_en="English voice",
                default="en_GB-alan-medium",
                help="Een Piper-stem, bv. en_GB-alan-medium of en_US-ryan-high.",
                help_en="A Piper voice, e.g. en_GB-alan-medium or en_US-ryan-high.",
            ),
            Option(
                key="opvolgen_s",
                label="Blijven luisteren na een antwoord (s)",
                label_en="Keep listening after an answer (s)",
                kind="number",
                default=8,
                help="Zo lang kun je na een antwoord meteen verder praten, zonder de naam te "
                "zeggen. 0: altijd eerst de naam.",
                help_en="For this long after an answer you can carry on talking without saying "
                "the name. 0: always say the name first.",
            ),
        ),
        permissions=("netwerk",),
        off_by_default=True,
    ),
    # Gesprekken (Jonas 7-12; docs/gesprekken.md): chatten en bellen zoals Nextcloud Talk,
    # WhatsApp of Messenger tussen de gebruikers van het platform. 1-op-1 en groepen, bestanden
    # uit Bestanden delen (een gewone deling met de anderen), gelezen-status, spraak- en
    # video-oproepen (WebRTC tussen de browsers; signalen via de live stroom, geen WebSocket).
    # Buiten het eigen netwerk bellen kan via een TURN-server: infra/turn (eigen, geen coturn).
    # Uit: geen routes, geen taak, geen tab; de berichten blijven bewaard.
    Plugin(
        id="gesprekken",
        category="functie",
        menu="communicatie",
        name="Gesprekken",
        name_en="Conversations",
        description="Chatten en bellen met de andere gebruikers, zoals met WhatsApp, Messenger "
        "of Nextcloud Talk: 1-op-1 en groepen, bestanden uit Bestanden delen, zien wie je "
        "bericht las, en spraak- en video-oproepen in de browser en de Android-app. Een nieuw "
        "bericht of een oproep geeft een melding (ook via ntfy op je telefoon).",
        description_en="Chat and call with the other users, like WhatsApp, Messenger or "
        "Nextcloud Talk: one-to-one and groups, share files from Files, see who read your "
        "message, and voice and video calls in the browser and the Android app. A new message "
        "or a call gives a notification (also via ntfy on your phone).",
        routers=("app.routers.gesprekken:router",),
        tasks=("app.gesprekken:loop",),
        migrations=("0050",),
        permissions=("bestanden-lezen", "netwerk", "achtergrond"),
        options=(
            Option(
                key="turn",
                label="TURN-server(s)",
                label_en="TURN server(s)",
                help="Voor bellen buiten je eigen netwerk (4G, ergens anders): de adressen van je "
                "TURN-server, gescheiden door komma's, bv. "
                "turn:media.example.be:3478?transport=udp,"
                "turn:media.example.be:3478?transport=tcp. "
                "Leeg: bellen werkt alleen als de toestellen elkaar rechtstreeks bereiken (thuis).",
                help_en="For calls outside your own network (4G, elsewhere): your TURN server "
                "addresses, comma separated. Empty: calls only work when the devices reach each "
                "other directly (at home).",
            ),
            Option(
                key="turn_secret",
                label="Geheim van de TURN-server",
                label_en="TURN server secret",
                kind="secret",
                help="Hetzelfde geheim als TURN_SECRET van infra/turn: het platform maakt er per "
                "oproep tijdelijke inloggegevens mee.",
                help_en="The same secret as TURN_SECRET of infra/turn: the platform makes "
                "temporary credentials with it for every call.",
            ),
            Option(
                key="stun",
                label="STUN-server(s)",
                label_en="STUN server(s)",
                help="Optioneel, gescheiden door komma's, bv. stun:media.example.be:3478 (de "
                "TURN-server van infra/turn is ook een STUN-server). Leeg: geen.",
                help_en="Optional, comma separated, e.g. stun:media.example.be:3478 (the TURN "
                "server of infra/turn is also a STUN server). Empty: none.",
            ),
        ),
    ),
    # Externe opslag (Jonas 7-12; docs/externe-opslag.md): de CLIENT-kant van SMB, SFTP, FTP/FTPS
    # en NFS (de servers zijn de plugins nas-*). Eigen SMB2/3- en NFSv3-client, asyncssh voor
    # SFTP, ftplib voor FTP. Verbindingen in de setting "extern" (wachtwoord versleuteld): geen
    # tabel. Tabblad in Bestanden.
    Plugin(
        id="extern",
        category="functie",
        menu="bestanden",
        name="Externe opslag",
        name_en="External storage",
        description="Verbinden met een andere server via SMB (Windows-shares, NAS), SFTP, FTP/FTPS "
        "of NFS, de verbinding bewaren en de bestanden in Bestanden → Externe opslag doorbladeren, "
        "openen, bewerken, uploaden en kopiëren van en naar je eigen bestanden.",
        description_en="Connect to another server via SMB (Windows shares, NAS), SFTP, FTP/FTPS "
        "or NFS, save the connection and browse, open, edit, upload and copy the files to and "
        "from your own files in Files → External storage.",
        routers=("app.routers.extern:router",),
        permissions=("bestanden-lezen", "bestanden-schrijven", "netwerk"),
    ),
    # QR-codes (Jonas 7-12, "andere zaken om over te zetten"; docs/qr.md): een volwaardige
    # QR-code-generator op /qr: tekst/link, wifi, contact (vCard), e-mail, sms, telefoon, locatie
    # en afspraak; kleuren, ronde punten en hoeken, een logo in het midden, SVG of PNG tot 4096 px
    # en opslaan in Bestanden. De server geeft alleen de modules (segno); de browser tekent.
    # De snelle QR-tool bij Tools → IT-tools blijft (die is van de plugin tools).
    Plugin(
        id="qr-codes",
        category="functie",
        menu="tools",
        name="QR-codes",
        name_en="QR codes",
        description="QR-codes maken voor een link, tekst, wifi, contactkaart, e-mail, sms, "
        "telefoonnummer, locatie of afspraak, met eigen kleuren, ronde punten en een logo in het "
        "midden. Bewaren als SVG of PNG in hoge resolutie, of in Bestanden.",
        description_en="Make QR codes for a link, text, wifi, contact card, e-mail, text "
        "message, phone number, location or appointment, with your own colours, round dots and "
        "a logo in the middle. Save as SVG or high-resolution PNG, or in Files.",
        routers=("app.routers.qr_codes:router",),
    ),
    # Boodschappen (Jonas 7-12, "andere zaken om over te zetten"; docs/boodschappen.md): gedeelde
    # boodschappenlijsten per afdeling van de winkel, zoals Bring! of OurGroceries. Neemt de
    # eenvoudige lijst van Thuis → Recepten over (haak shopping_add; de oude boodschappen
    # verhuizen de eerste keer). Uit: geen routes, geen tab; Recepten gebruikt zijn eigen lijst.
    Plugin(
        id="boodschappen",
        category="functie",
        menu="thuis",
        subgroup="keuken",
        name="Boodschappen",
        name_en="Shopping list",
        description="Boodschappenlijsten die je deelt met je huisgenoten: wat de een erop zet, "
        "ziet de ander meteen. Gesorteerd per afdeling van de winkel, met hoeveelheden, "
        "suggesties van wat je vaak koopt en afvinken in de winkel. Recepten zetten hun "
        "ingrediënten erop.",
        description_en="Shopping lists you share with your housemates: what one adds, the "
        "other sees right away. Sorted by shop aisle, with amounts, suggestions of what you "
        "often buy and ticking off in the shop. Recipes add their ingredients.",
        routers=("app.routers.boodschappen:router",),
        hooks=(("shopping_add", "app.routers.boodschappen:hook_add"),),
        migrations=("0052",),
    ),
    # Synchroniseren (Jonas 7-12, vervangt Syncthing; docs/synchroniseren.md): het platform als
    # Syncthing-apparaat (BEP), zodat bestaande Syncthing-apps op telefoon, pc en NAS gewoon
    # koppelen. Tabblad in Bestanden. Opent een poort: standaard uit, zoals SFTP.
    Plugin(
        id="sync",
        category="functie",
        menu="bestanden",
        name="Synchroniseren",
        name_en="Sync",
        description="Mappen synchroniseren met je telefoon, pc en NAS, compatibel met Syncthing: "
        "koppel een apparaat met zijn apparaat-ID, deel mappen (verzenden en ontvangen, alleen "
        "verzenden of alleen ontvangen), met negeerpatronen, conflicten, versies en prullenbak. "
        "Tabblad in Bestanden. Opent poort 22000 (TCP) en voor lokale ontdekking 21027 (UDP).",
        description_en="Sync folders with your phone, PC and NAS, compatible with Syncthing: "
        "pair a device by its device ID, share folders (send and receive, send only or receive "
        "only), with ignore patterns, conflicts, versions and trash. Tab in Files. Opens port "
        "22000 (TCP) and 21027 (UDP) for local discovery.",
        routers=("app.routers.sync:router",),
        tasks=("app.sync.engine:serve",),
        migrations=("0053",),
        options=(
            Option(
                key="port",
                label="Poort",
                label_en="Port",
                kind="number",
                default=22000,
                help="In de container; publiceer dezelfde poort (TCP) in compose of ClusterForge",
                help_en="Inside the container; publish the same port (TCP) in compose or "
                "ClusterForge",
            ),
            Option(
                key="device_name",
                label="Naam van het platform op je apparaten",
                label_en="Name of the platform on your devices",
                default="Platform",
            ),
            Option(
                key="addresses",
                label="Adres voor je apparaten",
                label_en="Address for your devices",
                help="Leeg = automatisch tcp://<VIP>:<poort>, bv. tcp://192.168.1.10:22000 "
                "(meer adressen met een komma); de web-app toont het bij het apparaat-ID",
                help_en="Empty = automatic tcp://<VIP>:<port>, e.g. tcp://192.168.1.10:22000 "
                "(more with a comma); shown next to the device ID",
                auto="app.sync.engine:auto_addresses",
            ),
            Option(
                key="local_discovery",
                label="Lokale ontdekking (UDP 21027)",
                label_en="Local discovery (UDP 21027)",
                kind="bool",
                default=True,
            ),
        ),
        permissions=("bestanden-lezen", "bestanden-schrijven", "netwerk", "achtergrond"),
        off_by_default=True,
        data_dirs=("sync",),
    ),
    # Diagrammen (Jonas 7-12, "visio alternatief om diagrammen te tekenen"; docs/diagrammen.md):
    # stroomschema's, organigrammen en netwerkschema's tekenen in de browser. Zelf gebouwd
    # (web/src/diagram), geen download en niets op de server: daarom geen categorie "editor"
    # (dat zijn de downloads), wel een kaart in Studio. Opent ook draw.io-bestanden.
    Plugin(
        id="diagrammen",
        category="functie",
        menu="studio",
        subgroup="document",
        name="Diagrammen",
        name_en="Diagrams",
        description="Stroomschema's, organigrammen en netwerkschema's tekenen zoals in Visio: "
        "vormen slepen, verbinden met pijlen die netjes rond de hoeken lopen, meerdere pagina's. "
        "Opent ook draw.io-bestanden; bewaart in Bestanden en als PNG of SVG. In Studio.",
        description_en="Draw flowcharts, org charts and network diagrams like in Visio: drag "
        "shapes, connect them with arrows that neatly go around corners, several pages. Also "
        "opens draw.io files; saves in Files and as PNG or SVG. In Studio.",
        permissions=("bestanden-lezen", "bestanden-schrijven"),
    ),
    # Ondertekenen (Jonas 7-12, "libresign digitaal wettelijk ondertekenen met smartcard en eid
    # middleware ..."; docs/ondertekenen.md): vervangt LibreSign. PAdES met de eID via Web eID
    # (het protocol zelf in web/src/ondertekenen/webeid.ts) en pyHanko op de server, in een eigen
    # proces (app/ondertekenen/work.py). Getekende handtekeningen zijn PNG's in Bestanden.
    Plugin(
        id="ondertekenen",
        category="functie",
        menu="bestanden",
        name="Ondertekenen",
        name_en="Signing",
        description="PDF's ondertekenen met je eID: een gekwalificeerde elektronische "
        "handtekening (PAdES), wettelijk gelijk aan een handgeschreven. Of je handtekening "
        "tekenen, bewaren als PNG in hoge resolutie en vrij op de pagina zetten. Kijkt ook de "
        "handtekeningen in een PDF na. Vervangt LibreSign.",
        description_en="Sign PDFs with your eID card: a qualified electronic signature "
        "(PAdES), legally equal to a handwritten one. Or draw your signature, keep it as a "
        "high-resolution PNG and place it anywhere on the page. Also checks the signatures in a "
        "PDF. Replaces LibreSign.",
        routers=("app.routers.ondertekenen:router",),
        options=(
            Option(
                key="tsa_url",
                label="Tijdstempeldienst (RFC 3161)",
                label_en="Timestamp service (RFC 3161)",
                kind="url",
                default="http://timestamp.digicert.com",
                help="Zet een betrouwbare tijd bij elke eID-handtekening (PAdES-B-T), zodat ze "
                "ook na het verlopen van de kaart na te kijken blijft. Alleen een hash gaat naar "
                "de dienst. Leeg = zonder tijdstempel.",
                help_en="Adds a trusted time to every eID signature (PAdES-B-T), so it can "
                "still be checked after the card expires. Only a hash is sent. Empty = no "
                "timestamp.",
            ),
        ),
        permissions=("bestanden-lezen", "bestanden-schrijven", "netwerk"),
        data_dirs=("ondertekenen",),
    ),
    # OPNsense (Jonas 7-12, "mogelijkheid om export te nemen van config en te importeren
    # opnsense systeem"; docs/opnsense.md): de config van de firewall via de API van OPNsense,
    # geplande versies (versleuteld in opnsense_backup, migratie 0055), vergelijken, inlezen
    # (ook versleutelde exports) en terugzetten (API of de webinterface). Alleen beheerders.
    Plugin(
        id="opnsense",
        category="integratie",
        menu="tools",
        subgroup="netwerk",
        name="OPNsense",
        name_en="OPNsense",
        description="De config van je OPNsense-firewall exporteren en bewaren met versies "
        "(gepland en met de hand), vergelijken wat er veranderde, een export inlezen (ook "
        "versleuteld) en een versie terugzetten. Alleen voor beheerders.",
        description_en="Export the config of your OPNsense firewall and keep it with versions "
        "(scheduled and by hand), compare what changed, import an export (also encrypted) and "
        "restore a version. Admins only.",
        routers=("app.routers.opnsense:router",),
        tasks=("app.opnsense.backup:loop",),
        migrations=("0055",),
        options=(
            Option(
                key="url",
                label="Adres van OPNsense",
                label_en="OPNsense address",
                kind="url",
                help="Bv. https://192.168.1.1 (zoals je de webinterface opent).",
                help_en="E.g. https://192.168.1.1 (as you open the web interface).",
            ),
            Option(
                key="api_key",
                label="API-sleutel (key)",
                label_en="API key",
                help="In OPNsense: System → Access → Users → (gebruiker) → API keys. De "
                "gebruiker heeft het recht 'Diagnostics: Configuration History' nodig (en "
                "'Diagnostics: Reboot System' om na terugzetten te herstarten).",
                help_en="In OPNsense: System → Access → Users → (user) → API keys. The user needs "
                "the privilege 'Diagnostics: Configuration History' (and 'Diagnostics: Reboot "
                "System' to reboot after a restore).",
            ),
            Option(
                key="api_secret",
                label="API-geheim (secret)",
                label_en="API secret",
                kind="secret",
                help="Staat in het bestand dat OPNsense geeft bij een nieuwe API-sleutel.",
                help_en="In the file OPNsense gives you with a new API key.",
            ),
            Option(
                key="verify_tls",
                label="Certificaat controleren",
                label_en="Verify certificate",
                kind="bool",
                default=False,
                help="Uit: ook met het zelfondertekende certificaat van OPNsense. Aan als "
                "OPNsense een geldig certificaat heeft.",
                help_en="Off: also with OPNsense's self-signed certificate. On when OPNsense has "
                "a valid certificate.",
            ),
            Option(
                key="interval_hours",
                label="Back-up om de zoveel uur",
                label_en="Backup every so many hours",
                kind="number",
                default=24,
                help="0 = alleen met de hand. Een ongewijzigde config geeft geen nieuwe versie.",
                help_en="0 = by hand only. An unchanged config gives no new version.",
            ),
            Option(
                key="keep",
                label="Aantal versies bewaren",
                label_en="Number of versions to keep",
                kind="number",
                default=60,
                help="Oudere gaan vanzelf weg; vastgezette versies blijven altijd.",
                help_en="Older ones are removed; pinned versions always stay.",
            ),
        ),
        permissions=("netwerk", "achtergrond", "beheer", "bestanden-lezen", "bestanden-schrijven"),
    ),
    # Toestel zoeken (Jonas 7-12, "find my device + integratie android app"): de Android-app
    # (0.4.0) meldt de plek; laten rinkelen en nu zoeken (docs/toestel-zoeken.md)
    Plugin(
        id="toestel-zoeken",
        category="functie",
        menu="tools",
        subgroup="netwerk",
        name="Toestel zoeken",
        name_en="Find my device",
        description="Zie waar je telefoon is op een kaart, laat hem rinkelen (ook op stil) met "
        "een bericht erbij, of vraag nu zijn plek. De Android-app meldt de plek; alleen jij ziet "
        "je eigen toestellen.",
        description_en="See where your phone is on a map, make it ring (also when silent) with "
        "a message, or ask for its location now. The Android app reports the location; only you "
        "see your own devices.",
        routers=("app.routers.toestel_zoeken:router",),
        tasks=("app.toestel.service:loop",),
        migrations=("0057",),
        options=(
            Option(
                key="tiles_url",
                label="Kaarttegels",
                label_en="Map tiles",
                kind="url",
                default="https://tile.openstreetmap.org/{z}/{x}/{y}.png",
                help="Een adres met {z}, {x} en {y}. De server haalt de tegels op en bewaart ze "
                "30 dagen (de browser praat alleen met het platform). Leeg: geen kaart, alleen "
                "een raster met de plek.",
                help_en="An address with {z}, {x} and {y}. The server fetches the tiles and keeps "
                "them 30 days (the browser only talks to the platform). Empty: no map, only a "
                "grid with the location.",
            ),
            Option(
                key="tiles_attribution",
                label="Bronvermelding van de kaart",
                label_en="Map attribution",
                default="© OpenStreetMap-bijdragers",
                help="Staat onderaan op de kaart.",
                help_en="Shown at the bottom of the map.",
            ),
            Option(
                key="keep_days",
                label="Plekken bewaren (dagen)",
                label_en="Keep locations (days)",
                kind="number",
                default=30,
                help="Oudere plekken gaan vanzelf weg; de laatste plek van elk toestel blijft. "
                "0 = alles bewaren.",
                help_en="Older locations are removed; the last location of each device stays. "
                "0 = keep everything.",
            ),
        ),
        permissions=("netwerk", "achtergrond"),
    ),
    # Browser (Jonas 7-12, "ingebouwde chromiumbrowser zodat ik van overal op zelfde
    # browsersessie kan verderdoen, volledig fullscreen zoals proxmox console"): Chromium in een
    # container (infra/browser, linuxserver/chromium met Selkies), op een eigen hostnaam achter de
    # login van het platform (docs/browser.md). Standaard uit; alleen beheerders.
    Plugin(
        id="chromium",
        category="integratie",
        menu="browser",
        name="Browser (Chromium)",
        name_en="Browser (Chromium)",
        description="Eén Chromium die blijft draaien in een container (infra/browser): van "
        "overal verder in dezelfde browsersessie, met je tabbladen en logins, volledig scherm "
        "zoals een console. Met een bestandsbeheer (ook je NAS) en je eigen extensies. Op een "
        "eigen adres (bv. browser.jouwdomein.be) achter de login van het platform. Alleen voor "
        "beheerders.",
        description_en="One Chromium that keeps running in a container (infra/browser): carry "
        "on in the same browser session from anywhere, with your tabs and logins, full screen "
        "like a console. With a file manager (your NAS too) and your own extensions. On its own "
        "address (e.g. browser.yourdomain.com) behind the platform's login. Administrators only.",
        routers=("app.routers.chromium:router",),
        hooks=(("own_host", "app.chromium.host:HOST"),),
        own_host_option="address",
        options=(
            Option(
                key="address",
                label="Eigen adres van de browser",
                label_en="The browser's own address",
                kind="url",
                help="Een eigen (sub)domein dat in Nginx Proxy Manager naar het platform wijst, "
                "met WebSockets aan, bv. https://browser.example.com. Niet het adres van het "
                "platform zelf: alles op dit adres gaat naar de browser.",
                help_en="A (sub)domain of its own that Nginx Proxy Manager points at the "
                "platform, with WebSockets on, e.g. https://browser.example.com. Not the "
                "platform's own address: everything on it goes to the browser.",
            ),
            Option(
                key="url",
                label="Adres van de container",
                label_en="Container address",
                kind="url",
                help="De container uit infra/browser in het LAN, bv. http://192.168.1.20:3000.",
                help_en="The container from infra/browser on the LAN, e.g. "
                "http://192.168.1.20:3000.",
            ),
            Option(
                key="user",
                label="Gebruiker van de container",
                label_en="Container user",
                default="platform",
                help="CUSTOM_USER in infra/browser/.env (BROWSER_USER).",
                help_en="CUSTOM_USER in infra/browser/.env (BROWSER_USER).",
            ),
            Option(
                key="password",
                label="Wachtwoord van de container",
                label_en="Container password",
                kind="secret",
                help="PASSWORD in infra/browser/.env (BROWSER_PASSWORD). Het platform logt "
                "ermee in; je typt het zelf nooit.",
                help_en="PASSWORD in infra/browser/.env (BROWSER_PASSWORD). The platform logs "
                "in with it; you never type it yourself.",
            ),
        ),
        permissions=("netwerk",),
        off_by_default=True,
    ),
    # Over & updates (13/12, docs/updates.md): Beheer → Over & updates met de versie, nieuwe
    # releases op GitHub (bron instelbaar: later een publieke organisatie) met hun notities, en een
    # zelfupdate met back-up en terugrollen voor een installatie ZONDER ClusterForge. In het
    # cluster werkt ClusterForge bij. Geen tabellen; uit = geen routes, geen JS.
    Plugin(
        id="updates",
        category="functie",
        menu="systeem",
        name="Over & updates",
        name_en="About & updates",
        description="Beheer → Over & updates: de versie, commit en builddatum, nieuwe releases "
        "met hun notities, en bijwerken met één klik (eerst een back-up, bij een fout automatisch "
        "terug). Met ClusterForge werkt ClusterForge bij. Links naar de documentatie, en knoppen "
        "'Sponsor on GitHub' en 'Buy me a coffee'.",
        description_en="Admin → About & updates: version, commit and build date, new releases "
        "with their notes, and one-click updating (backup first, automatic rollback on failure). "
        "With ClusterForge, ClusterForge updates. Links to the documentation, and 'Sponsor on "
        "GitHub' and 'Buy me a coffee' buttons.",
        routers=("app.routers.updates:router",),
        options=(
            Option(
                key="releases",
                label="Bron van de releases",
                label_en="Release source",
                default="jbogaert-labs/media",
                help="owner/repo op GitHub, of het adres van de repo. De zelfupdate haalt de "
                "code bij de git-bron van de server; die moet dezelfde tags hebben.",
                help_en="owner/repo on GitHub, or the repo address. Self-update fetches code "
                "from the server's git remote; it must have the same tags.",
            ),
            Option(
                key="api_url",
                label="Adres van de GitHub-API",
                label_en="GitHub API address",
                kind="url",
                default="https://api.github.com",
                help="Alleen anders voor GitHub Enterprise.",
                help_en="Only different for GitHub Enterprise.",
            ),
            Option(
                key="voorversies",
                label="Voorversies tonen",
                label_en="Show pre-releases",
                kind="bool",
                default=False,
            ),
            Option(
                key="docs_url",
                label="Documentatie",
                label_en="Documentation",
                kind="url",
                help="Leeg: de map docs van de bron op GitHub.",
                help_en="Empty: the docs folder of the source on GitHub.",
            ),
            Option(
                key="clusterforge_url",
                label="Adres van ClusterForge",
                label_en="ClusterForge address",
                kind="url",
                help="Alleen in het cluster: de link bij 'Beheerd door ClusterForge'.",
                help_en="Cluster only: the link next to 'Managed by ClusterForge'.",
            ),
            # Jonas 14/12: twee knoppen onderaan (Sponsor on GitHub en Buy me a coffee), nooit
            # een pop-up. Leegmaken haalt de knop weg.
            Option(
                key="sponsor_url",
                label="Sponsor on GitHub",
                label_en="Sponsor on GitHub",
                kind="url",
                default="https://github.com/sponsors/Jonasz1996",
                help="Leeg: geen knop.",
                help_en="Empty: no button.",
            ),
            Option(
                key="koffie_url",
                label="Buy me a coffee",
                label_en="Buy me a coffee",
                kind="url",
                default="https://buymeacoffee.com/jbogaertlabs",
                help="Leeg: geen knop.",
                help_en="Empty: no button.",
            ),
        ),
        permissions=("netwerk", "beheer"),
    ),
)


def by_id() -> dict[str, Plugin]:
    return {p.id: p for p in PLUGINS}
