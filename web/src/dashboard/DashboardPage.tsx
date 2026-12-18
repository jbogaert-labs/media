// /dashboard (plugin dashboard, docs/dashboard.md): je eigen startpagina met widgets. Elke widget
// laadt los; een fout in één widget laat de rest staan. Bewerken: widgets toevoegen, verschuiven,
// groter/kleiner, opties (snelkoppelingen, notitie) en weghalen. De indeling bewaart de server
// per gebruiker (GET/PUT /api/v1/dashboard).
import { type JSX, lazy, type ReactNode, Suspense, useEffect, useState } from "react";
import { api, type SystemStatus } from "../api";
import { type AgendaEvent, tasks } from "../agenda/api";
import { isGuest, useCurrentUser } from "../currentUser";
import { errorText, fmt, loadAreas, t } from "../i18n";
import { Link } from "../links";
import { getHome } from "../media/api";
import { cardHref } from "../media/grid";
import { showMediaNav, useMediaStatus } from "../media/index";
import type { Card } from "../media/types";
import { list as notices, type Notice, noticeText } from "../notify/api";
import { usePlugins } from "../plugins";
import { recent } from "../recent/api";
import { todayRange, todaysEvents, todaysTasks } from "../recent/TodayPage";
import type { RouteProps } from "../router";
import { parentHref } from "../search/hits";
import { Button, IconButton } from "../ui/Button";
import { Icon } from "../ui/Icon";
import { PageTitle } from "../ui/PageTitle";
import { Spinner } from "../ui/Spinner";
import { toast } from "../ui/toast";
import {
  collapseSame,
  type Context,
  defaults,
  KINDS,
  kindOf,
  make,
  move,
  parseLinks,
  type Size,
  visible,
  type Widget,
} from "./layout";
import "./dashboard.css";

const API = "/api/v1/dashboard";
// De tegel Weer (plugin weer): een eigen chunk, alleen als hij op je Start staat
const WeerTile = lazy(() => Promise.all([import("../weer/WeerTile"), loadAreas(["weer"])]).then(([m]) => m));

type Loaded<T> = { data: T } | { error: string } | null;

function useLoad<T>(load: () => Promise<T>, every = 0): Loaded<T> {
  const [state, setState] = useState<Loaded<T>>(null);
  useEffect(() => {
    let live = true;
    const run = () =>
      load()
        .then((data) => live && setState({ data }))
        .catch((e) => live && setState({ error: errorText(e) }));
    void run();
    const timer = every ? window.setInterval(run, every) : 0;
    return () => {
      live = false;
      if (timer) window.clearInterval(timer);
    };
    // één keer (of op de klok): load is elke render een nieuwe functie
  }, []);
  return state;
}

function Show<T>({ state, children }: { state: Loaded<T>; children: (data: T) => ReactNode }): JSX.Element {
  if (state === null) return <Spinner />;
  if ("error" in state) return <p className="muted">{state.error}</p>;
  return <>{children(state.data)}</>;
}

function Empty({ text }: { text: string }): JSX.Element {
  return <p className="muted">{text}</p>;
}

function Clock(): JSX.Element {
  const [now, setNow] = useState(() => new Date());
  useEffect(() => {
    const timer = window.setInterval(() => setNow(new Date()), 15_000);
    return () => window.clearInterval(timer);
  }, []);
  return (
    <div className="dash-clock">
      <span className="dash-time">{fmt.time(now.toISOString())}</span>
      <span className="muted">{fmt.date(now.toISOString(), "long")}</span>
    </div>
  );
}

function Cards({ cards }: { cards: readonly Card[] }): JSX.Element {
  if (cards.length === 0) return <Empty text={t("dashboard.empty.media")} />;
  return (
    <ul className="dash-cards">
      {cards.slice(0, 12).map((c, i) => {
        const href = cardHref(c);
        const body = (
          <>
            <span className="dash-poster" aria-hidden="true">
              {c.poster ? <img src={c.poster} alt="" loading="lazy" decoding="async" /> : <Icon name="video" size={24} />}
            </span>
            <span className="dash-card-title">{c.title}</span>
          </>
        );
        return <li key={`${c.node_id ?? c.show_id ?? i}`}>{href ? <Link to={href}>{body}</Link> : body}</li>;
      })}
    </ul>
  );
}

function MediaRow({ pick }: { pick: "continue" | "newmedia" }): JSX.Element {
  const home = useLoad(getHome);
  return (
    <Show state={home}>
      {(h) => <Cards cards={pick === "continue" ? [...h.continue, ...h.next_up] : h.recent} />}
    </Show>
  );
}

function RecentFiles(): JSX.Element {
  const files = useLoad(() => recent(8));
  return (
    <Show state={files}>
      {(page) =>
        page.results.length === 0 ? (
          <Empty text={t("dashboard.empty.files")} />
        ) : (
          <ul className="dash-list">
            {page.results.map((hit) => (
              <li key={hit.node.id}>
                <Link to={parentHref(hit)}>{hit.node.name}</Link>{" "}
                <span className="muted">{fmt.dateTime(hit.node.modified_at)}</span>
              </li>
            ))}
          </ul>
        )
      }
    </Show>
  );
}

function Agenda(): JSX.Element {
  const events = useLoad(() => {
    const { start, end } = todayRange();
    return api
      .request<AgendaEvent[]>("GET", `/api/v1/agenda/events?${new URLSearchParams({ start, end })}`)
      .then(todaysEvents);
  });
  return (
    <Show state={events}>
      {(list) =>
        list.length === 0 ? (
          <Empty text={t("dashboard.empty.agenda")} />
        ) : (
          <ul className="dash-list">
            {list.map((e) => (
              <li key={`${e.id}-${e.starts_at}`}>
                <span className="muted">{e.all_day ? t("dashboard.allDay") : fmt.time(e.starts_at)}</span>{" "}
                {e.summary || t("dashboard.untitled")}
              </li>
            ))}
          </ul>
        )
      }
    </Show>
  );
}

function Tasks(): JSX.Element {
  const todo = useLoad(() => tasks().then((l) => todaysTasks(l)));
  return (
    <Show state={todo}>
      {(list) =>
        list.length === 0 ? (
          <Empty text={t("dashboard.empty.tasks")} />
        ) : (
          <ul className="dash-list">
            {list.map((task) => (
              <li key={task.id}>{task.summary}</li>
            ))}
          </ul>
        )
      }
    </Show>
  );
}

/** Wat op het dashboard samenvalt: dezelfde tekst en link, en bij een stand die wisselt (camera
 * onbereikbaar / weer bereikbaar, testronde 13/12) alleen de nieuwste per camera. */
function noticeKey(x: Notice): string {
  if (x.kind === "camera_offline") return `camera_offline\n${String(x.params.id ?? x.params.camera ?? "")}`;
  if (x.kind === "systeem") return `systeem\n${String(x.params.id ?? x.params.code ?? "")}`;
  return `${noticeText(x)}\n${x.link ?? ""}`;
}

function Notices(): JSX.Element {
  const list = useLoad(() => notices(), 60_000);
  return (
    <Show state={list}>
      {(n) =>
        n.items.length === 0 ? (
          <Empty text={t("dashboard.empty.notices")} />
        ) : (
          <ul className="dash-list">
            {collapseSame(n.items, noticeKey)
              .slice(0, 8)
              .map(({ item: x, count }) => (
                <li key={x.id}>
                  {x.link ? <Link to={x.link}>{noticeText(x)}</Link> : noticeText(x)}
                  {count > 1 && <span className="muted"> ×{count}</span>}{" "}
                  <span className="muted">{fmt.relative(x.at)}</span>
                </li>
              ))}
          </ul>
        )
      }
    </Show>
  );
}

function Storage(): JSX.Element {
  const user = useCurrentUser();
  if (!user) return <Spinner />;
  const share = user.quota_bytes > 0 ? Math.min(1, user.used_bytes / user.quota_bytes) : 0;
  return (
    <div className="dash-storage">
      <span className="dash-big">{fmt.bytes(user.used_bytes)}</span>
      <span className="muted">
        {user.quota_bytes > 0 ? t("dashboard.of", { total: fmt.bytes(user.quota_bytes) }) : t("dashboard.noQuota")}
      </span>
      {user.quota_bytes > 0 && (
        <span className="dash-bar" aria-hidden="true">
          <span style={{ transform: `scaleX(${share})` }} />
        </span>
      )}
    </div>
  );
}

function System(): JSX.Element {
  const status = useLoad<SystemStatus>(() => api.adminStatus(), 60_000);
  return (
    <Show state={status}>
      {(s) => (
        <div className="dash-list">
          <p className={`dash-status dash-${s.status}`}>{t(`dashboard.status.${s.status}`)}</p>
          <p className="muted">
            {t("dashboard.nodes", { n: s.nodes.length })} · {t("dashboard.users", { n: s.users })} ·{" "}
            {fmt.bytes(s.stored_bytes)}
          </p>
          {s.messages.slice(0, 4).map((m) => (
            <p key={m} className="muted">
              {m}
            </p>
          ))}
          <Link to="/beheer">{t("dashboard.toAdmin")}</Link>
        </div>
      )}
    </Show>
  );
}

function Links({ w }: { w: Widget }): JSX.Element {
  const links = parseLinks(w.options.links ?? "");
  if (links.length === 0) return <Empty text={t("dashboard.empty.links")} />;
  return (
    <ul className="dash-links">
      {links.map((l) => (
        <li key={l.href + l.label}>
          {l.href.startsWith("/") ? (
            <Link to={l.href}>{l.label}</Link>
          ) : (
            <a href={l.href} target="_blank" rel="noopener noreferrer">
              {l.label}
            </a>
          )}
        </li>
      ))}
    </ul>
  );
}

function body(w: Widget): JSX.Element {
  switch (w.type) {
    case "clock":
      return <Clock />;
    case "continue":
    case "newmedia":
      return <MediaRow pick={w.type} />;
    case "recent":
      return <RecentFiles />;
    case "agenda":
      return <Agenda />;
    case "tasks":
      return <Tasks />;
    case "notices":
      return <Notices />;
    case "storage":
      return <Storage />;
    case "system":
      return <System />;
    case "links":
      return <Links w={w} />;
    case "weer":
      return (
        <Suspense fallback={<Spinner />}>
          <WeerTile />
        </Suspense>
      );
    case "note":
      return w.options.text ? <p className="dash-note">{w.options.text}</p> : <Empty text={t("dashboard.empty.note")} />;
    default:
      return <></>;
  }
}

function titleOf(w: Widget): string {
  return w.options.title?.trim() || t(`dashboard.kinds.${w.type}` as "dashboard.kinds.clock");
}

const SIZES: readonly Size[] = ["s", "m", "l"];

function Editor({ w, onChange }: { w: Widget; onChange(w: Widget): void }): JSX.Element {
  const opts = kindOf(w.type)?.options ?? [];
  const set = (key: string, value: string) => onChange({ ...w, options: { ...w.options, [key]: value } });
  return (
    <div className="dash-editor stack">
      <label>
        {t("dashboard.size")}{" "}
        <select value={w.size} onChange={(e) => onChange({ ...w, size: e.target.value as Size })}>
          {SIZES.map((s) => (
            <option key={s} value={s}>
              {t(`dashboard.sizes.${s}`)}
            </option>
          ))}
        </select>
      </label>
      {opts.includes("title") && (
        <label>
          {t("dashboard.title")}
          <input value={w.options.title ?? ""} maxLength={80} onChange={(e) => set("title", e.target.value)} />
        </label>
      )}
      {opts.includes("links") && (
        <label>
          {t("dashboard.linksLabel")}
          <textarea rows={4} value={w.options.links ?? ""} maxLength={4000} placeholder={t("dashboard.linksHint")} onChange={(e) => set("links", e.target.value)} />
        </label>
      )}
      {opts.includes("text") && (
        <label>
          {t("dashboard.textLabel")}
          <textarea rows={4} value={w.options.text ?? ""} maxLength={4000} onChange={(e) => set("text", e.target.value)} />
        </label>
      )}
    </div>
  );
}

export default function DashboardPage(_: RouteProps): JSX.Element {
  const user = useCurrentUser();
  const plugins = usePlugins();
  const guest = isGuest(user);
  const media = showMediaNav(useMediaStatus(), guest);
  const ctx: Context = { plugins, admin: user?.role === "admin", guest, media };
  const [saved, setSaved] = useState<Widget[] | null | undefined>(undefined);
  const [draft, setDraft] = useState<Widget[] | null>(null);
  const [adding, setAdding] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api.request<{ widgets: Widget[] | null }>("GET", API).then(
      (r) => setSaved(r.widgets),
      (e) => {
        toast(errorText(e), { kind: "error" });
        setSaved(null);
      },
    );
  }, []);

  if (saved === undefined || !user) {
    return (
      <main className="wide">
        <PageTitle>{t("dashboard.title")}</PageTitle>
        <Spinner />
      </main>
    );
  }
  const editing = draft !== null;
  const current = draft ?? saved ?? defaults(ctx);
  const shown = visible(current, ctx);
  const addable = KINDS.filter((k) => visible([make(k.type)], ctx).length > 0);

  async function store(widgets: Widget[] | null) {
    setBusy(true);
    try {
      const r = await api.request<{ widgets: Widget[] | null }>("PUT", API, { widgets });
      setSaved(r.widgets);
      setDraft(null);
      toast(t("dashboard.saved"), { kind: "ok" });
    } catch (e) {
      toast(errorText(e), { kind: "error" });
    } finally {
      setBusy(false);
    }
  }

  const change = (w: Widget) => setDraft(current.map((x) => (x.id === w.id ? w : x)));

  return (
    <main className="wide dash-page">
      <PageTitle
        actions={
          editing ? (
            <>
              <Button variant="primary" busy={busy} onClick={() => void store(draft)}>
                {t("dashboard.save")}
              </Button>
              <Button onClick={() => setDraft(null)}>{t("dashboard.cancel")}</Button>
              <Button variant="ghost" onClick={() => void store(null)}>
                {t("dashboard.reset")}
              </Button>
            </>
          ) : (
            <Button icon="settings" onClick={() => setDraft([...current])}>
              {t("dashboard.edit")}
            </Button>
          )
        }
      >
        {t("dashboard.title")}
      </PageTitle>
      {editing && (
        <form
          className="dash-add"
          onSubmit={(e) => {
            e.preventDefault();
            if (adding) setDraft([...current, make(adding)]);
            setAdding("");
          }}
        >
          <select value={adding} onChange={(e) => setAdding(e.target.value)} aria-label={t("dashboard.add")}>
            <option value="">{t("dashboard.choose")}</option>
            {addable.map((k) => (
              <option key={k.type} value={k.type}>
                {t(`dashboard.kinds.${k.type}` as "dashboard.kinds.clock")}
              </option>
            ))}
          </select>
          <Button type="submit" disabled={!adding}>
            {t("dashboard.add")}
          </Button>
        </form>
      )}
      {shown.length === 0 && <p className="muted">{t("dashboard.none")}</p>}
      <div className="dash-grid">
        {shown.map((w) => (
          <section key={w.id} className={`dash-widget dash-${w.size}`} aria-label={titleOf(w)} data-widget={w.type}>
            <header>
              <h2>
                <Icon name={kindOf(w.type)?.icon ?? "info"} size={16} /> {titleOf(w)}
              </h2>
              {editing && (
                <span className="dash-tools">
                  <IconButton icon="chevron-left" label={t("dashboard.earlier")} onClick={() => setDraft(move(current, w.id, -1))} />
                  <IconButton icon="chevron-right" label={t("dashboard.later")} onClick={() => setDraft(move(current, w.id, 1))} />
                  <IconButton icon="trash" label={t("dashboard.remove")} onClick={() => setDraft(current.filter((x) => x.id !== w.id))} />
                </span>
              )}
            </header>
            {editing ? <Editor w={w} onChange={change} /> : body(w)}
          </section>
        ))}
      </div>
    </main>
  );
}
