import type { Translation } from "../types";
import type nl from "./notify.nl";

const en: Translation<typeof nl> = {
  bell: "Notifications, {n} unread",
  title: "Notifications",
  empty: "No notifications.",
  allRead: "Mark all read",
  remove: "Remove",
  share: "{by} shared “{name}” with you",
  newDevice: "New sign-in to your account from {device}. Wasn't you? Change your password.",
  deviceOn: "{browser} on {os}",
  unknownDevice: "an unknown device",
  quota: "Your storage is {percent}% full",
  request: {
    approved: "Your request “{title}” was approved",
    declined: "Your request “{title}” was declined",
    available: "“{title}” is ready to watch",
  },
  disk: "The data disk of {node} is {percent}% full",
  task: {
    whisper: "Subtitles",
    upscale: "Upscaling",
    camera: "Camera clip",
    done: "{what} done: “{title}”",
    failed: "{what} failed: “{title}”",
  },
  comment: "{by} commented on “{name}”: {text}",
  mention: "{by} mentioned you on “{name}”: {text}",
  // Inzichten: een drempel is overschreden of weer normaal (alleen beheerders)
  insight: { firing: "Insights: {name}{node} ({value})", resolved: "Insights: {name}{node} is back to normal ({value})", on: " on {node}" },
  reminder: "Reminder: {title}, {when} ({calendar})",
  // Notification centre (UX 1-12)
  download: { done: "Download finished: {release} is in {where}", failed: "Download failed: {release}" },
  virus: "Virus scan: “{name}” contains {virus}",
  backup: {
    done: "Backup succeeded ({where})",
    database: "Database backup succeeded",
    plain: "Backup succeeded",
    failed: "Backup failed",
  },
  camera: "Motion on camera {camera}",
  cameraOffline: "Camera {camera} unreachable since {since}",
  cameraBack: "Camera {camera} is reachable again",
  recorderOffline: "The camera recorder is unreachable since {since}",
  recorderBack: "The camera recorder is reachable again",
  damaged: "Damaged files in media: {count} (new: {names})",
  damagedStarted: "; downloading them again",
  damagedPaused: "; automatic repair is paused (too many at once)",
  damagedResolved: "No more damaged files in media",
  upscalerGpu: "AI upscaling is waiting: no usable GPU ({reason}). Nothing is picked up until the GPU works.",
  meldingenSilent: "Notification center: nothing received from {kanaal} for {uren} hours",
  website: "Website changed: {title}",
  gear: "Gear “{name}” is at {km} km (limit {limit} km): time to replace it?",
  todo: "{by} assigned you a task: “{title}” ({list})",
  // Plugin boeken: a monitored author has a new book (part 2, 13-12)
  book: { one: "New book by {author}: “{title}”", more: "{count} new books by {author}, including “{title}”" },
  scrape: {
    new: "Web scraper “{name}”: {new} new",
    changed: "Web scraper “{name}”: {new} new, {changed} changed",
  },
  transfer: {
    download: "Transfer “{title}”: {name} downloaded",
    upload: "Transfer “{title}”: {name} received",
    expiring: "Transfer “{title}” expires within a day",
    ended: "Transfer “{title}” has ended (used up or expired)",
  },
  // System watch: a problem from /beheer (admins only), or back to normal
  systeem: { open: "System: {text}", down: "Platform down: {text}", resolved: "System back to normal: {text}" },
  weer: { open: "{title}: {text}", resolved: "Over: {title}" },
  thuis: { today: "Today: {title}", soon: "{title} on {due}", late: "Overdue: {title} (since {due})" },
  chat: { one: "{from}: {text}", group: "{from} in {group}: {text}" },
  call: {
    audio: "{from} is calling you",
    video: "{from} is video calling you",
    group: "{from} is calling in {group}",
    missed: "Missed call from {from}",
  },
  filter: { label: "Kind of notifications", all: "All", system: "System", people: "People" },
  test: "Test notification: your notifications arrive",
  unknown: "Notification",
};

export default en;
