// Club ranking: which matches are worth a post.
// Tier 1 = the biggest clubs of the leagues we cover, tier 2 = the next ones.
// Both lists can be changed in the dashboard (settings "big_clubs" and "big_clubs2", names separated by commas,
// other spellings of one club separated by "/").
import type { Env } from "./env";
import type { Match, PostKind } from "./types";

export const BIG_CLUBS = [
  "Real Madrid", "Barcelona/Barça", "Atletico Madrid/Atlético de Madrid/Atl. Madrid",
  "Manchester United/Man Utd/Man United", "Manchester City/Man City", "Liverpool", "Arsenal", "Chelsea", "Tottenham/Spurs",
  "Bayern/Bayern München/Bayern Munich", "Dortmund/Borussia Dortmund",
  "Juventus", "=Milan/AC Milan", "=Inter/Internazionale/Inter Milan", "Napoli",
  "Paris Saint-Germain/PSG/Paris SG",
].join(",");

export const BIG_CLUBS2 = [
  "Newcastle", "Aston Villa",
  "Sevilla", "Real Sociedad", "Villarreal", "=Athletic Club/Athletic Bilbao", "Real Betis/Betis",
  "Leverkusen", "RB Leipzig/Leipzig",
  "=Roma/AS Roma", "Lazio", "Atalanta",
  "Marseille", "Monaco", "Lyon/Lyonnais",
  "Benfica", "Porto", "Sporting CP/Sporting Lisbon", "Ajax", "PSV", "Galatasaray", "Celtic",
].join(",");

const plain = (s: string) => ` ${s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, " ").trim()} `;

function fits(list: string, team: string): boolean {
  const t = plain(team);
  return list.split(",").some((club) => club.split("/").some((raw, i, all) => {
    // "=" on the first spelling: every spelling of that club must be the whole name ("Milan" is not "Inter Milan").
    const exact = all[0].trim().startsWith("=");
    const a = plain(raw.replace(/^\s*=/, ""));
    if (a.trim().length < 3) return false;
    return exact ? t === a : t.includes(a);
  }));
}

/** 0 = small clubs, 1 = a tier-2 club plays, 2 = a tier-1 club plays, 3 = two tier-1 clubs. */
export function clubTier(env: Env, team: string): 0 | 1 | 2 {
  if (fits(env.BIG_CLUBS || BIG_CLUBS, team)) return 2;
  if (fits(env.BIG_CLUBS2 || BIG_CLUBS2, team)) return 1;
  return 0;
}

export function isChampionsLeague(m: Pick<Match, "league" | "leagueName">): boolean {
  return m.league === "2" || m.league === "s7" || /champions league/i.test(m.leagueName ?? "");
}

/** How big a match is: tier of both clubs plus a little for the Champions League. Higher is bigger. */
export function matchRank(env: Env, m: any): number {
  if (!m?.home?.name || !m?.away?.name) return 0;
  const a = clubTier(env, m.home.name), b = clubTier(env, m.away.name);
  const top = Math.max(a, b);
  const both = a === 2 && b === 2 ? 1 : 0; // e.g. Real Madrid - Barcelona
  return top * 10 + both * 10 + Math.min(a, b) * 2 + (isChampionsLeague(m) ? 3 : 0);
}

/** A big match: a tier-1 club plays, or two tier-2 clubs / a tier-2 club in the Champions League. */
export function bigMatch(env: Env, m: any): boolean {
  if (!m?.home?.name) return false;
  const a = clubTier(env, m.home.name), b = clubTier(env, m.away.name);
  return Math.max(a, b) === 2 || (a === 1 && b === 1) || (Math.max(a, b) === 1 && isChampionsLeague(m));
}

/** Kinds of one match that only big matches get. The rest of the matches still show in the daily roundups. */
const BIG_ONLY = new Set<PostKind>(["lineups"]);

/** Should this match post go out? Lineups: big matches only. Goals, full time, preview, poll, player of the match: any ranked club. */
export function worthPosting(env: Env, kind: PostKind, data: any): boolean {
  const m = data?.match;
  if (!m?.home?.name) return true;
  if (isChampionsLeague(m)) return true; // every Champions League match gets everything (as video)
  if (BIG_ONLY.has(kind)) return bigMatch(env, m);
  if (kind === "goal") return matchRank(env, m) >= 10; // tier 1: video, tier 2: picture (see wantsVideo)
  if (kind === "fulltime" || kind === "preview" || kind === "potm" || kind === "poll") return matchRank(env, m) >= 10 || isChampionsLeague(m);
  return true;
}

/**
 * Video or picture (the user's plan): goals and full time are videos when a tier-1 club plays and pictures for
 * tier-2 clubs (Champions League: always video); the poll is always a picture; everything else (lineups, fixtures, roundups, preview stats...) is a video.
 */
export function wantsVideo(env: Env, kind: string, data: any): boolean {
  if (kind === "poll") return false;
  if (kind === "goal" || kind === "fulltime") {
    const m = data?.match;
    if (!m?.home?.name) return true;
    if (isChampionsLeague(m)) return true; // Champions League: always video
    return Math.max(clubTier(env, m.home.name), clubTier(env, m.away.name)) === 2;
  }
  return true;
}
