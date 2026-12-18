// Meldingen (api/app/routers/notifications.py): het belletje bovenaan (BACKLOG punt 7).

import { api } from "../api";
import { fmt, locale, type MessageKey, t } from "../i18n";

const API = "/api/v1/notifications";

export interface Notice {
  id: string;
  at: string;
  kind: string;
  params: Record<string, unknown>;
  link: string | null;
  read: boolean;
}

export interface Notices {
  items: Notice[];
  unread: number;
}

export function list(): Promise<Notices> {
  return api.request<Notices>("GET", API);
}

export function markRead(ids: string[] | "all"): Promise<void> {
  return api.request<void>("POST", `${API}/read`, ids === "all" ? { all: true } : { ids });
}

export function remove(id: string): Promise<void> {
  return api.request<void>("DELETE", `${API}/${encodeURIComponent(id)}`);
}

function str(v: unknown): string {
  return typeof v === "string" || typeof v === "number" ? String(v) : "";
}

/** Een bestand van een databasekopie: het cluster geeft het bestand als --waar mee (bijv.
 * platform-20261207-235326-3f3e4323653b.dump); geen ruwe bestandsnaam in de melding (testronde
 * 8-12). Zelfde regel als DB_FILE in api/app/notify_text.py. */
const DB_FILE = /\.(dump|db|sql|sqlite3?|bak)(\.(gz|zst|xz|bz2))?$/i;

function backupDone(where: string): string {
  const name = where.trim().split(/[\\/]/).pop() ?? "";
  if (DB_FILE.test(name)) return t("notify.backup.database");
  return where.trim() ? t("notify.backup.done", { where }) : t("notify.backup.plain");
}

/** De zin bij een melding, in de taal van de gebruiker. */
export function noticeText(n: Notice): string {
  const p = n.params;
  switch (n.kind) {
    case "share":
      return t("notify.share", { by: str(p.by), name: str(p.name) });
    case "new_device":
      return t("notify.newDevice", { device: deviceText(p) });
    case "quota":
      return t("notify.quota", { percent: str(p.percent) });
    case "request": {
      const state = str(p.state);
      const key: MessageKey =
        state === "available" ? "notify.request.available" : state === "declined" ? "notify.request.declined" : "notify.request.approved";
      const text = t(key, { title: str(p.title) });
      return state === "declined" && p.reason ? `${text} (${str(p.reason)})` : text;
    }
    case "reminder":
      // Testronde 13/12: een afspraak voor de hele dag (bv. een ophaling) toont alleen de dag
      return t("notify.reminder", {
        title: str(p.title),
        when: p.day ? fmt.date(`${str(p.day)}T12:00:00`) : p.at ? fmt.dateTime(str(p.at)) : "",
        calendar: str(p.calendar),
      });
    case "comment":
      return t("notify.comment", { by: str(p.by), name: str(p.name), text: str(p.text) });
    case "mention":
      return t("notify.mention", { by: str(p.by), name: str(p.name), text: str(p.text) });
    case "insight": {
      const node = str(p.node) ? t("notify.insight.on", { node: str(p.node) }) : "";
      const key: MessageKey = str(p.state) === "resolved" ? "notify.insight.resolved" : "notify.insight.firing";
      return t(key, { name: str(p.name), node, value: str(p.value) });
    }
    case "disk":
      return t("notify.disk", { node: str(p.node), percent: str(p.percent) });
    case "download": {
      if (str(p.state) !== "failed") return t("notify.download.done", { release: str(p.release), where: str(p.where) });
      const text = t("notify.download.failed", { release: str(p.release) });
      return p.reason ? `${text} (${str(p.reason)})` : text;
    }
    case "virus":
      return t("notify.virus", { name: str(p.name), virus: str(p.virus) });
    case "backup": {
      if (str(p.state) !== "failed") return backupDone(str(p.where));
      const text = t("notify.backup.failed");
      return p.reason ? `${text} (${str(p.reason)})` : text;
    }
    case "camera":
      return t("notify.camera", { camera: str(p.camera) });
    case "camera_offline": {
      // Bugfixronde 8/12 punt 11: een camera of de opnemer is onbereikbaar, of weer terug
      const since = p.since ? fmt.dateTime(str(p.since)) : "";
      const reason = str(p.reason) ? ` (${str(p.reason)})` : "";
      if (p.recorder) return str(p.state) === "resolved" ? t("notify.recorderBack") : t("notify.recorderOffline", { since }) + reason;
      return str(p.state) === "resolved" ? t("notify.cameraBack", { camera: str(p.camera) }) : t("notify.cameraOffline", { camera: str(p.camera), since }) + reason;
    }
    case "media_damaged": {
      // Bugfixronde 1 van 8/12: bestanden missen stukken in de opslag (api/app/media/integrity.py)
      if (str(p.state) === "resolved") return t("notify.damagedResolved");
      const tail = str(p.auto) === "started" ? t("notify.damagedStarted") : str(p.auto) === "paused" ? t("notify.damagedPaused") : "";
      return t("notify.damaged", { count: str(p.count), names: str(p.names) }) + tail;
    }
    case "meldingen_stil":
      // Testronde 13/12: een kanaal van het Meldingscentrum is al lang stil
      return t("notify.meldingenSilent", { kanaal: str(p.kanaal), uren: str(p.uren) });
    case "upscaler_gpu":
      // Online-test 13/12: de upscaler pakt niets op zonder GPU; één melding per dag
      return t("notify.upscalerGpu", { reason: str(p.reason) });
    case "website":
      return t("notify.website", { title: str(p.title) });
    case "gear":
      return t("notify.gear", { name: str(p.name), km: str(p.km), limit: str(p.limit) });
    case "todo":
      return t("notify.todo", { by: str(p.by), title: str(p.title), list: str(p.list) });
    case "book": {
      // Een gevolgde schrijver heeft een nieuw boek (Boeken, deel 2)
      const count = Number(p.count) || 1;
      return t(count > 1 ? "notify.book.more" : "notify.book.one", { author: str(p.author), title: str(p.title), count });
    }
    case "scrape": {
      const vars = { name: str(p.name), new: Number(p.new) || 0, changed: Number(p.changed) || 0 };
      return t(vars.changed ? "notify.scrape.changed" : "notify.scrape.new", vars);
    }
    case "transfer":
      return t(
        str(p.event) === "upload"
          ? "notify.transfer.upload"
          : str(p.event) === "expiring"
            ? "notify.transfer.expiring"
            : str(p.event) === "ended"
              ? "notify.transfer.ended"
              : "notify.transfer.download",
        {
          title: str(p.title),
          name: str(p.name),
        },
      );
    case "chat":
      return t(str(p.group) ? "notify.chat.group" : "notify.chat.one", {
        from: str(p.from),
        group: str(p.group),
        text: str(p.text),
      });
    case "call": {
      const vars = { from: str(p.from), group: str(p.group) };
      if (p.missed) return t("notify.call.missed", vars);
      if (str(p.group)) return t("notify.call.group", vars);
      return t(str(p.media) === "video" ? "notify.call.video" : "notify.call.audio", vars);
    }
    case "weer": {
      // Titel en tekst van de server, ook in het Engels (title_en, text_en; webcheck 14/12)
      const en = locale() === "en" && Boolean(p.title_en ?? p.text_en);
      const vars = { title: str(en ? p.title_en : p.title), text: str(en ? p.text_en : p.text) };
      return t(str(p.state) === "resolved" ? "notify.weer.resolved" : "notify.weer.open", vars);
    }
    case "systeem": {
      // Systeemwacht (api/app/systeemwacht.py): een probleem van /beheer, of weer in orde
      const vars = { text: str(locale() === "en" && p.text_en ? p.text_en : p.text) };
      if (str(p.state) === "resolved") return t("notify.systeem.resolved", vars);
      return t(str(p.level) === "down" ? "notify.systeem.down" : "notify.systeem.open", vars);
    }
    case "thuis": {
      const stage = str(p.stage);
      const due = str(p.due) ? new Date(`${str(p.due)}T12:00:00`).toLocaleDateString() : "";
      const key = stage === "soon" ? "notify.thuis.soon" : stage === "late" ? "notify.thuis.late" : "notify.thuis.today";
      return t(key, { title: str(p.title), due });
    }
    case "test":
      return t("notify.test");
    case "task": {
      const task = str(p.task);
      const what =
        task === "upscale"
          ? t("notify.task.upscale")
          : task === "camera"
            ? t("notify.task.camera")
            : t("notify.task.whisper");
      if (str(p.state) !== "failed") return t("notify.task.done", { what, title: str(p.title) });
      const text = t("notify.task.failed", { what, title: str(p.title) });
      return p.reason ? `${text} (${str(p.reason)})` : text;
    }
    default:
      return t("notify.unknown");
  }
}

/** Het meldingencentrum (UX 1-12): systeem (downloads, taken, virusscan, back-ups, drempels,
 * opslag, inloggen) of mensen (delen, opmerkingen, verzoeken, herinneringen). */
export type NoticeGroup = "system" | "people";
/** Het apparaat van new_device in de taal van de app (de server bewaart een Nederlands label,
 * "Firefox op Windows" of "Onbekend apparaat"; nieuwere meldingen geven browser en os mee). */
function deviceText(p: Record<string, unknown>): string {
  const device = str(p.device).trim();
  let browser = str(p.browser);
  let os = str(p.os);
  if (!browser && !os) {
    const m = /^(.+) op (.+)$/.exec(device);
    if (m) [browser, os] = [m[1], m[2]];
  }
  if (browser && os) return t("notify.deviceOn", { browser, os });
  if (p.unknown || !device || device === "setup" || device === "Onbekend apparaat") return t("notify.unknownDevice");
  return browser || os || device;
}

const SYSTEM = new Set(["download", "task", "virus", "backup", "camera", "camera_offline", "media_damaged", "meldingen_stil", "upscaler_gpu", "website", "scrape", "book", "insight", "systeem", "disk", "quota", "new_device", "test"]);
export function groupOf(kind: string): NoticeGroup {
  return SYSTEM.has(kind) ? "system" : "people";
}

/** Wat het belletje als getal toont: niets bij 0, "9+" boven 9. */
export function badge(unread: number): string {
  return unread <= 0 ? "" : unread > 9 ? "9+" : String(unread);
}
