import { beforeAll, describe, expect, it } from "vitest";
import { loadAreas, resetI18nForTests } from "../i18n";
import { badge, groupOf, type Notice, noticeText } from "./api";

function n(kind: string, params: Record<string, unknown>): Notice {
  return { id: "1", at: "2026-11-30T18:00:00Z", kind, params, link: null, read: false };
}

beforeAll(async () => {
  resetI18nForTests("nl");
  await loadAreas(["notify"]);
});

describe("meldingen", () => {
  it("maakt de zin bij elke soort", () => {
    expect(noticeText(n("share", { by: "Ines", name: "Vakantie" }))).toBe("Ines deelde “Vakantie” met je");
    expect(noticeText(n("quota", { percent: 95 }))).toBe("Je opslag is voor 95% vol");
    expect(noticeText(n("request", { state: "declined", title: "Inception", reason: "Al gezien" }))).toBe(
      "Je verzoek “Inception” is afgewezen (Al gezien)",
    );
    expect(noticeText(n("request", { state: "available", title: "Inception" }))).toBe("“Inception” staat klaar om te kijken");
    expect(noticeText(n("insight", { name: "Geheugen bijna vol", node: "n1", value: "97%", state: "firing" }))).toBe(
      "Inzichten: Geheugen bijna vol op n1 (97%)",
    );
    expect(noticeText(n("insight", { name: "Wachtrij", node: "", value: "3", state: "resolved" }))).toBe(
      "Inzichten: Wachtrij is weer normaal (3)",
    );
    expect(noticeText(n("disk", { node: "jbogaertmedia", percent: 85 }))).toBe("De datadisk van jbogaertmedia is voor 85% vol");
    expect(noticeText(n("systeem", { state: "open", level: "degraded", text: "node3: etcd onbereikbaar." }))).toBe(
      "Systeem: node3: etcd onbereikbaar.",
    );
    expect(noticeText(n("systeem", { state: "open", level: "down", text: "De database heeft geen primary." }))).toBe(
      "Platform plat: De database heeft geen primary.",
    );
    expect(noticeText(n("systeem", { state: "resolved", level: "down", text: "De database heeft geen primary." }))).toBe(
      "Systeem weer in orde: De database heeft geen primary.",
    );
    expect(groupOf("systeem")).toBe("system");
    expect(noticeText(n("task", { task: "whisper", state: "done", title: "Inception.en.whisper.srt" }))).toBe(
      "Ondertitels klaar: “Inception.en.whisper.srt”",
    );
    expect(noticeText(n("task", { task: "upscale", state: "failed", title: "Inception.mkv", reason: "CUDA" }))).toBe(
      "Upscaling mislukt: “Inception.mkv” (CUDA)",
    );
    expect(noticeText(n("reminder", { title: "Tandarts", at: "2026-12-10T18:00:00Z", calendar: "Persoonlijk" }))).toMatch(
      /^Herinnering: Tandarts, .*2026.* \(Persoonlijk\)$/,
    );
    expect(noticeText(n("book", { author: "Terry Pratchett", title: "Mort", count: 1 }))).toBe("Nieuw boek van Terry Pratchett: “Mort”");
    expect(noticeText(n("book", { author: "Terry Pratchett", title: "Mort", count: 3 }))).toBe(
      "3 nieuwe boeken van Terry Pratchett, o.a. “Mort”",
    );
    expect(noticeText(n("iets-nieuws", {}))).toBe("Melding");
  });

  it("het getal op het belletje", () => {
    expect(badge(0)).toBe("");
    expect(badge(3)).toBe("3");
    expect(badge(12)).toBe("9+");
  });
});

describe("het meldingencentrum (UX 1-12)", () => {
  it("downloads, virusscan en back-ups als zin", () => {
    expect(noticeText(n("download", { release: "Film (2020)", state: "done", where: "Films" }))).toBe(
      "Download klaar: Film (2020) staat in Films",
    );
    expect(noticeText(n("download", { release: "Film", state: "failed", reason: "kapot" }))).toBe("Download mislukt: Film (kapot)");
    expect(noticeText(n("virus", { name: "a.exe", virus: "Eicar" }))).toBe("Virusscan: in “a.exe” zit Eicar");
    expect(noticeText(n("backup", { state: "failed" }))).toBe("Reservekopie mislukt");
    // Testronde 8-12: geen ruwe bestandsnaam van de dump
    expect(noticeText(n("backup", { state: "done", where: "platform-20261207-235326-3f3e4323653b.dump" }))).toBe(
      "Reservekopie van de database gelukt",
    );
    expect(noticeText(n("backup", { state: "done", where: "TrueNAS" }))).toBe("Reservekopie gelukt (TrueNAS)");
    expect(noticeText(n("backup", { state: "done" }))).toBe("Reservekopie gelukt");
  });

  it("beschadigde bestanden in media (bugfixronde 1 van 8/12)", () => {
    expect(noticeText(n("media_damaged", { state: "open", count: 30, new: 30, names: "The Bear S01E01 …", auto: "paused" }))).toBe(
      "Beschadigde bestanden in media: 30 (nieuw: The Bear S01E01 …); automatisch herstel staat op pauze (te veel tegelijk)",
    );
    expect(noticeText(n("media_damaged", { state: "open", count: 1, names: "Film", auto: "started" }))).toBe(
      "Beschadigde bestanden in media: 1 (nieuw: Film); opnieuw downloaden is gestart",
    );
    expect(noticeText(n("media_damaged", { state: "open", count: 1, names: "Film", auto: "off" }))).toBe(
      "Beschadigde bestanden in media: 1 (nieuw: Film)",
    );
    expect(noticeText(n("media_damaged", { state: "resolved" }))).toBe("Geen beschadigde bestanden meer in media");
    expect(groupOf("media_damaged")).toBe("system");
  });

  it("systeem of mensen", () => {
    expect(["download", "virus", "backup", "insight", "disk", "book"].map(groupOf)).toEqual(Array(6).fill("system"));
    expect(["share", "comment", "mention", "request", "reminder"].map(groupOf)).toEqual(Array(5).fill("people"));
  });
});

describe("nieuwe aanmelding in de taal van de app (tweetaligheid 14/12)", () => {
  it("vertaalt het apparaat, ook in oude meldingen met alleen het Nederlandse label", async () => {
    resetI18nForTests("en");
    await loadAreas(["notify"]);
    expect(noticeText(n("new_device", { device: "Onbekend apparaat" }))).toContain("from an unknown device.");
    expect(noticeText(n("new_device", { device: "Firefox op Windows" }))).toContain("from Firefox on Windows.");
    expect(noticeText(n("new_device", { device: "x", browser: "Safari", os: "iPhone" }))).toContain("from Safari on iPhone.");
    expect(noticeText(n("new_device", { device: "PlatformApp" }))).toContain("from PlatformApp.");
    resetI18nForTests("nl");
    await loadAreas(["notify"]);
    expect(noticeText(n("new_device", { device: "Onbekend apparaat", unknown: true }))).toContain("vanaf een onbekend apparaat.");
  });
});
