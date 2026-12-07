// AI designer's image library: team logos and player photos, cached on disk (data/media) and listed in SQLite.
// Player photos come only from free, licensed sources (Wikipedia/Wikimedia Commons),
// never from social media or news sites.
import type { Env } from "../env";
import type { Player, Team } from "../types";
import { readFileSync } from "node:fs";
import { sportTeamImage } from "../sources/sportapi";

const LOGO = readFileSync(new URL("./logo.png", import.meta.url));

const UA = { "User-Agent": "yalla90-bot/1.0 (football news graphics)" };
const ALLOWED_LICENSES = /^(cc0|cc by(-sa)?( \d\.\d)?|public domain|pd)/i;

interface AssetRow { id: string; r2_key: string | null; width: number | null }

async function cached(env: Env, id: string): Promise<AssetRow | null> {
  // Found images are kept 30 days; "nothing found" only 3 days, so a new photo (or a search that failed) is tried again soon.
  return env.DB.prepare("SELECT id, r2_key, width FROM assets WHERE id = ? AND checked_at > now() - CASE WHEN r2_key IS NULL THEN interval '3 days' ELSE interval '30 days' END").bind(id).first<AssetRow>();
}

async function store(env: Env, id: string, kind: string, url: string | null, width: number | null, height: number | null, source: string, credit: string) {
  let key: string | null = null;
  if (url) {
    // An image that cannot be downloaded quickly is skipped (the template works without it).
    try {
      const res = url.startsWith("sportapi:") ? await sportTeamImage(env, url.slice(9)) : await fetch(url, { headers: UA, signal: AbortSignal.timeout(15_000) });
      if (res?.ok) {
        const bytes = new Uint8Array(await res.arrayBuffer());
        key = `${kind}/${encodeURIComponent(id)}`;
        await env.MEDIA.put(key, bytes, { httpMetadata: { contentType: res.headers.get("content-type") ?? "image/png" } });
        console.log(`image ${url}: ok`);
      } else console.warn(`image ${url}: ${res?.status}`);
    } catch (e) {
      console.warn(`image ${url} skipped:`, String(e));
      return null; // not cached, so it is tried again next time
    }
  }
  await env.DB.prepare(
    "INSERT INTO assets (id, kind, r2_key, width, height, source, credit) VALUES (?, ?, ?, ?, ?, ?, ?) ON CONFLICT (id) DO UPDATE SET kind = EXCLUDED.kind, r2_key = EXCLUDED.r2_key, width = EXCLUDED.width, height = EXCLUDED.height, source = EXCLUDED.source, credit = EXCLUDED.credit, checked_at = now()",
  ).bind(id, kind, key, width, height, source, credit).run();
  return key;
}

/** Stored image as a data: URI, so the renderer needs no network access to our own files. */
export async function dataUri(env: Env, key: string | null | undefined): Promise<string | undefined> {
  if (!key) return undefined;
  const obj = await env.MEDIA.get(key);
  if (!obj) return undefined;
  return `data:${obj.httpMetadata.contentType};base64,${obj.body.toString("base64")}`;
}

export async function teamLogo(env: Env, team: Team): Promise<string | undefined> {
  const id = `team:${team.id}`;
  const hit = await cached(env, id);
  let key = hit ? hit.r2_key : team.logo ? await store(env, id, "logo", team.logo, null, null, team.logo.startsWith("sportapi:") ? "sportapi" : "football-api", "") : null;
  // No crest from this source: the same club from the other data source (SportAPI <-> API-Football) often has one.
  if (!key && team.name) key = await logoOfSameName(env, team).catch(() => null);
  return dataUri(env, key);
}

/** A stored crest of a team with the same name but another id (other data source); kept under this id too. */
async function logoOfSameName(env: Env, team: Team): Promise<string | null> {
  const { results } = await env.DB.prepare("SELECT data FROM posts WHERE data LIKE ? ORDER BY id DESC LIMIT 20")
    .bind(`%"name":${JSON.stringify(team.name)}%`).all<{ data: string }>();
  const ids = new Set<string>();
  for (const r of results) JSON.parse(r.data, (_k, v) => { if (v && typeof v === "object" && v.name === team.name && v.id && v.id !== team.id && "short" in v) ids.add(String(v.id)); return v; });
  for (const other of ids) {
    const row = await env.DB.prepare("SELECT r2_key FROM assets WHERE id = ? AND r2_key IS NOT NULL").bind(`team:${other}`).first<{ r2_key: string }>();
    if (row?.r2_key) {
      await env.DB.prepare("INSERT INTO assets (id, kind, r2_key, source, credit) VALUES (?, 'logo', ?, 'same-name', '') ON CONFLICT (id) DO UPDATE SET r2_key = EXCLUDED.r2_key, source = EXCLUDED.source, checked_at = now()")
        .bind(`team:${team.id}`, row.r2_key).run();
      return row.r2_key;
    }
  }
  return null;
}

export async function brandLogo(_env: Env): Promise<string> {
  return `data:image/png;base64,${LOGO.toString("base64")}`;
}

export const BUNDLED_LOGO = LOGO;

/** Largest licensed photo of the player, or undefined if none is big enough (then the template uses no photo). */
export async function playerPhoto(env: Env, player: Player, teamName: string): Promise<string | undefined> {
  const id = `player:${player.id ?? player.name.toLowerCase()}`;
  const min = Number(env.MIN_PHOTO_WIDTH || 1080);
  const hit = await cached(env, id);
  if (hit) return hit.r2_key && (hit.width ?? 0) >= min ? dataUri(env, hit.r2_key) : undefined;

  let found: Awaited<ReturnType<typeof findWikimediaPhoto>>;
  try { found = (await findPlayerPhotos(player.name, teamName, min))[0] ?? await findWikimediaPhoto(player.name, teamName); } catch (e) {
    console.warn("photo lookup failed:", String(e));
    return undefined; // try again next time
  }
  if (found && found.width >= min) {
    return dataUri(env, await store(env, id, "player", found.url, found.width, found.height, "wikimedia", found.credit));
  }
  await store(env, id, "player", null, found?.width ?? null, found?.height ?? null, "wikimedia", "");
  return undefined;
}

export interface PhotoCandidate { url: string; width: number; height: number; credit: string; taken?: string; source: string; title: string }
const plainName = (s: string) => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
const yearsAgo = (d?: string) => (d ? (Date.now() - Date.parse(d)) / (365.25 * 864e5) : 6);

/**
 * The newest good photos of a player, best first: every free-licensed photo of them on Wikimedia Commons (not only
 * the Wikipedia lead photo, which is often years old), plus Flickr photos under CC licences found through Openverse.
 * A photo must be at least `min` px wide and name the player; newer photos rank first, then bigger ones.
 * Licences: CC0, CC BY, CC BY-SA, public domain only; the credit is shown on the post.
 */
/** The player's photo and its credit (for the credit line), or undefined. */
export async function playerPhotoCredit(env: Env, player: Player, teamName: string): Promise<{ src: string; credit: string } | undefined> {
  const src = await playerPhoto(env, player, teamName);
  if (!src) return undefined;
  const row = await env.DB.prepare("SELECT credit FROM assets WHERE id = ?").bind(`player:${player.id ?? player.name.toLowerCase()}`).first<{ credit: string }>();
  return { src, credit: row?.credit || "Wikimedia Commons" };
}

export async function findPlayerPhotos(name: string, team: string, min = 1080): Promise<PhotoCandidate[]> {
  const words = plainName(name).split(/[^a-z]+/).filter((w) => w.length >= 3);
  const last = words[words.length - 1] ?? "";
  // Every part of the name (not only the surname: "João Pedro" found other people called Pedro), and a football
  // context (football words or the club's name in the title, description, categories or tags).
  const named = (t: string) => { const x = plainName(t); return Boolean(last) && words.every((w) => x.includes(w)); };
  const clubWords = plainName(team).split(/[^a-z]+/).filter((w) => w.length >= 4 && !["club", "football", "city", "united"].includes(w));
  const football = (t: string) => { const x = plainName(t); return /football|soccer|futbol|futebol|calcio|fussball|voetbal|premier|liga|league|bundesliga|ligue|serie a|uefa|fifa|\bfc\b|\bcf\b|\bsc\b|\bac\b|stadium|stadion|estadio|match|training/.test(x) || clubWords.some((w) => x.includes(w)); };
  const out: PhotoCandidate[] = [];
  let failed = 0; // searches that did not answer (rate limit, time-out): then "nothing found" is not remembered
  // 1. Wikimedia Commons, file search.
  try {
    const u = new URL("https://commons.wikimedia.org/w/api.php");
    u.search = new URLSearchParams({
      action: "query", format: "json", generator: "search", gsrnamespace: "6", gsrsearch: `"${name}" filetype:bitmap`, gsrlimit: "40",
      prop: "imageinfo", iiprop: "url|size|mime|extmetadata", iiurlwidth: "1350", iiextmetadatafilter: "LicenseShortName|Artist|DateTimeOriginal|ImageDescription|Categories",
    }).toString();
    const res = await fetch(u, { headers: UA, signal: AbortSignal.timeout(20_000) });
    if (res.ok) {
      for (const p of Object.values(((await res.json()) as any)?.query?.pages ?? {}) as any[]) {
        const ii = p.imageinfo?.[0], md = ii?.extmetadata ?? {};
        const licence: string = md.LicenseShortName?.value ?? "";
        const about = `${p.title} ${String(md.ImageDescription?.value ?? "").replace(/<[^>]+>/g, " ")} ${md.Categories?.value ?? ""}`;
        if (!ii || !/jpeg|png/.test(ii.mime) || ii.width < min || NOT_PHOTO.test(p.title) || !named(p.title) || !football(about) || !ALLOWED_LICENSES.test(licence)) continue;
        const dt = String(md.DateTimeOriginal?.value ?? "").replace(/<[^>]+>/g, "").match(/(\d{4})(?:[-:](\d{2}))?(?:[-:](\d{2}))?/);
        const artist = String(md.Artist?.value ?? "").replace(/<[^>]+>/g, "").trim();
        const small = ii.thumburl && ii.thumbwidth && ii.thumbwidth < ii.width;
        out.push({ url: small ? ii.thumburl : ii.url, width: small ? ii.thumbwidth : ii.width, height: small ? ii.thumbheight : ii.height,
          credit: `${artist} / ${licence}`, taken: dt ? `${dt[1]}-${dt[2] ?? "06"}-${dt[3] ?? "15"}` : undefined, source: "commons", title: p.title });
      }
    } else { failed++; console.warn("commons photo search:", res.status); }
  } catch (e) { failed++; console.warn("commons photo search:", String(e).slice(0, 120)); }
  // 2. Openverse (Flickr and others, CC licences only).
  try {
    const u = new URL("https://api.openverse.org/v1/images/");
    u.search = new URLSearchParams({ q: `${name} ${team}`, license: "by,by-sa,cc0,pdm", page_size: "20", mature: "false" }).toString();
    const res = await fetch(u, { headers: UA, signal: AbortSignal.timeout(20_000) });
    if (res.ok) {
      for (const r of (((await res.json()) as any)?.results ?? []) as any[]) {
        const about = `${r.title ?? ""} ${(r.tags ?? []).map((t: any) => t.name).join(" ")}`;
        if (!r.url || (r.width ?? 0) < min || !named(about) || !football(about) || NOT_PHOTO.test(r.title ?? "")) continue;
        if (out.some((c) => c.url === r.url)) continue;
        const dt = String(r.title ?? "").match(/20\d{2}/);
        out.push({ url: r.url, width: r.width, height: r.height, credit: `${r.creator ?? "unknown"} / CC ${String(r.license).toUpperCase()} ${r.license_version ?? ""}`.trim(),
          taken: dt ? `${dt[0]}-06-15` : undefined, source: `openverse:${r.source ?? ""}`, title: r.title ?? "" });
      }
    } else { failed++; console.warn("openverse photo search:", res.status); }
  } catch (e) { failed++; console.warn("openverse photo search:", String(e).slice(0, 120)); }
  // Newest first; within the same year, the bigger one.
  // Newest first (by half year); then photos whose title starts with the player's name (usually the player alone,
  // not a duel with someone else); then the bigger one.
  if (!out.length && failed) throw new Error(`photo search did not answer (${failed}x)`); // not remembered as "no photo"
  const first = (c: PhotoCandidate) => (plainName(c.title.replace(/^File:/, "")).startsWith(words[0] ?? "") ? 0 : 1);
  // Club kit first: a photo from a national-team match (Laporte in a Spain shirt on an Athletic post) only when no
  // club photo exists.
  const intl = (c: PhotoCandidate) => (NATIONAL.test(c.title) ? 1 : 0);
  return out.sort((a, b) => intl(a) - intl(b) || Math.floor(yearsAgo(a.taken) * 2) - Math.floor(yearsAgo(b.taken) * 2) || first(a) - first(b) || b.width - a.width);
}

export async function findWikimediaPhoto(name: string, team: string) {
  const q = new URL("https://en.wikipedia.org/w/api.php");
  q.search = new URLSearchParams({
    action: "query", format: "json", generator: "search", gsrsearch: `${name} footballer ${team}`, gsrlimit: "1",
    prop: "pageimages", piprop: "original|name",
  }).toString();
  const res = await fetch(q, { headers: UA, signal: AbortSignal.timeout(15_000) });
  if (!res.ok) return null;
  const page: any = Object.values((((await res.json()) as any))?.query?.pages ?? {})[0];
  if (!page?.original || !page?.pageimage) return null;
  // The search can land on another player's article (a team mate, a famous opponent): the title must name this player.
  const last = plainName(name).split(/[^a-z]+/).filter((w) => w.length >= 3).pop() ?? "";
  if (!last || !plainName(String(page.title ?? "")).includes(last)) return null;

  // Check the licence on Commons before using it.
  const info = new URL("https://commons.wikimedia.org/w/api.php");
  info.search = new URLSearchParams({ action: "query", format: "json", titles: `File:${page.pageimage}`, prop: "imageinfo", iiprop: "extmetadata|url", iiurlwidth: "1350" }).toString();
  const meta: any = Object.values(((await (await fetch(info, { headers: UA, signal: AbortSignal.timeout(15_000) })).json()) as any)?.query?.pages ?? {})[0];
  const ext = meta?.imageinfo?.[0]?.extmetadata ?? {};
  const licence: string = ext.LicenseShortName?.value ?? "";
  if (!ALLOWED_LICENSES.test(licence)) return null;
  const artist = String(ext.Artist?.value ?? "").replace(/<[^>]+>/g, "").trim();
  // Use a 1350 px wide copy (enough for the 1080 px post), not the multi-megabyte original.
  const ii = meta?.imageinfo?.[0] ?? {};
  const small = ii.thumburl && ii.thumbwidth && ii.thumbwidth < page.original.width;
  return {
    url: (small ? ii.thumburl : page.original.source) as string,
    width: (small ? ii.thumbwidth : page.original.width) as number,
    height: (small ? ii.thumbheight : page.original.height) as number,
    credit: `${artist} / ${licence}`,
  };
}

// ---------- video backgrounds ----------
// Free-licensed photos (CC0 / CC BY / CC BY-SA / public domain) from Wikimedia Commons, so every video can have
// a different real photo behind it without copyright problems. The credit is shown on the video, as the licences ask.
interface Candidate { url: string; width: number; credit: string; stadium?: boolean }
const NATIONAL = /national|selecci|seleç|nationalmannschaft|world cup|wm 20|euro 20|uefa euro|nations league|copa am[eé]rica|africa cup|asian cup|gold cup|friendly|qualif|\b(spain|españa|france|germany|deutschland|england|italy|italia|portugal|brazil|brasil|argentina|netherlands|belgium|croatia|uruguay|colombia|morocco|senegal|nigeria|ghana|egypt|japan|korea|usa|mexico|norway|sweden|denmark|poland|switzerland|austria|serbia|turkey|türkiye|ukraine|scotland|wales|ireland)\b/i;
const NOT_PHOTO = /logo|crest|badge|emblem|kit|shirt|jersey|map|diagram|chart|svg|signature|flag|icon|ticket|coat of arms/i;

/** Up to 12 photo candidates for a club (stadium, team, matches); the list is kept for 14 days. */
async function clubPhotoList(env: Env, team: string): Promise<Candidate[]> {
  const name = `bg2:${team.toLowerCase()}`; // bg2: candidates carry `stadium`
  const hit = await env.DB.prepare("SELECT value FROM state WHERE name = ? AND updated_at > now() - interval '14 days'").bind(name).first<{ value: string }>();
  if (hit) return JSON.parse(hit.value);
  const out: Candidate[] = [];
  let failed = 0;
  for (const q of [`${team} stadium`, `${team} football match`, `${team} players`]) {
    if (out.length >= 12) break;
    const u = new URL("https://commons.wikimedia.org/w/api.php");
    u.search = new URLSearchParams({
      action: "query", format: "json", generator: "search", gsrnamespace: "6", gsrsearch: `${q} filetype:bitmap`, gsrlimit: "15",
      prop: "imageinfo", iiprop: "url|size|mime|extmetadata", iiurlwidth: "1080", iiextmetadatafilter: "LicenseShortName|Artist",
    }).toString();
    try {
      const res = await fetch(u, { headers: UA, signal: AbortSignal.timeout(15_000) });
      if (!res.ok) { failed++; continue; }
      const pages: any[] = Object.values(((await res.json()) as any)?.query?.pages ?? {});
      for (const p of pages) {
        const ii = p.imageinfo?.[0];
        const licence: string = ii?.extmetadata?.LicenseShortName?.value ?? "";
        if (!ii || !/jpeg|png/.test(ii.mime) || ii.width < 1000 || NOT_PHOTO.test(p.title) || !ALLOWED_LICENSES.test(licence)) continue;
        if (out.some((c) => c.url === (ii.thumburl ?? ii.url))) continue;
        const artist = String(ii.extmetadata?.Artist?.value ?? "").replace(/<[^>]+>/g, "").trim().slice(0, 40);
        out.push({ url: ii.thumburl ?? ii.url, width: ii.thumbwidth ?? ii.width, credit: `${artist || "Wikimedia Commons"} / ${licence}`, stadium: q.endsWith(" stadium") });
      }
    } catch (e) { failed++; console.warn("commons search failed:", String(e)); }
  }
  if (!out.length && failed) return out; // the search did not answer: try again next time instead of remembering "none"
  await env.DB.prepare("INSERT INTO state (name, value) VALUES (?, ?) ON CONFLICT (name) DO UPDATE SET value = EXCLUDED.value, updated_at = now()").bind(name, JSON.stringify(out)).run();
  return out;
}

const hash = (s: string) => { let h = 2166136261; for (const c of s) h = Math.imul(h ^ c.charCodeAt(0), 16777619); return h >>> 0; };

/**
 * A background photo for a video: the player's photo when there is one, otherwise a photo of one of the clubs
 * (picked by the post key, so each post gets a different one). Undefined when nothing free-licensed was found.
 */
export async function backdrop(env: Env, seed: string, opts: { player?: Player; playerTeam?: string; teams?: string[]; alwaysPlayer?: boolean }): Promise<{ src: string; credit: string; player?: boolean } | undefined> {
  const n = hash(seed);
  // Player photo on about two posts in three when there is one, so the look still changes (goals: always).
  if (opts.player && (opts.alwaysPlayer || n % 3 !== 0)) {
    const src = await playerPhoto(env, opts.player, opts.playerTeam ?? "");
    if (src) {
      const row = await env.DB.prepare("SELECT credit FROM assets WHERE id = ?").bind(`player:${opts.player.id ?? opts.player.name.toLowerCase()}`).first<{ credit: string }>();
      return { src, credit: row?.credit ?? "Wikimedia Commons", player: true };
    }
  }
  const teams = (opts.teams ?? []).filter(Boolean);
  for (let i = 0; i < teams.length; i++) {
    const team = teams[(n + i) % teams.length];
    // A post about one player (a goal) that has no photo of them gets a stadium photo, never a match photo that
    // could show a different player (a Celta goal once showed Cristiano Ronaldo).
    const all = await clubPhotoList(env, team);
    const list = opts.player ? all.filter((c) => c.stadium) : all;
    if (!list.length) continue;
    const c = list[n % list.length];
    const id = `bg:${hash(c.url)}`;
    const hit = await cached(env, id);
    const key = hit?.r2_key ?? await store(env, id, "photo", c.url, c.width, null, "wikimedia", c.credit);
    const src = await dataUri(env, key);
    if (src) return { src, credit: c.credit };
  }
  return undefined;
}

export const variantOf = (seed: string) => hash(seed + "v") % 5;

/** A club as a Team (id, logo) from its name, taken from earlier posts (no API request); undefined if never seen. */
export async function teamByName(env: Env, name: string): Promise<Team | undefined> {
  if (!name) return undefined;
  const row = await env.DB.prepare("SELECT data FROM posts WHERE data LIKE ? ORDER BY id DESC LIMIT 1").bind(`%"name":${JSON.stringify(name)}%`).first<{ data: string }>();
  if (!row) return undefined;
  let found: Team | undefined;
  JSON.parse(row.data, (_k, v) => { if (!found && v && typeof v === "object" && v.name === name && v.id && "short" in v) found = v as Team; return v; });
  return found;
}
