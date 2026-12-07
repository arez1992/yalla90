// What makes the pages look like a big sports outlet: news labels that mean something, clean source names,
// and a designed badge (never three letters) when a club crest cannot be found.

/**
 * News label (owner, 7 Dec):
 * - OFFICIAL: the club itself announced it (only from a club's own account).
 * - BREAKING: one of the biggest stories of the day (at most BREAKING_PER_DAY a day).
 * - NEWS: everything else.
 */
export type NewsTier = "OFFICIAL" | "BREAKING" | "NEWS";
export const BREAKING_PER_DAY = 2;

export function tierOf(v: unknown): NewsTier {
  const t = String(v ?? "").toUpperCase();
  return t === "OFFICIAL" || t === "BREAKING" ? t : "NEWS";
}

/** True when the item comes from a club's own account (the only source that can be OFFICIAL). */
export const isClubSource = (source: string) => /^@[a-z0-9._]+ \(instagram\)$/i.test(source.trim());

const CLUBS: Record<string, string> = {
  fcbarcelona: "FC Barcelona", realmadrid: "Real Madrid", atleticodemadrid: "Atlético Madrid", manchesterunited: "Manchester United",
  liverpoolfc: "Liverpool FC", chelseafc: "Chelsea FC", arsenal: "Arsenal", mancity: "Manchester City", spursofficial: "Tottenham Hotspur",
  fcbayern: "FC Bayern", bvb09: "Borussia Dortmund", juventus: "Juventus", acmilan: "AC Milan", inter: "Inter", officialsscnapoli: "SSC Napoli",
  psg: "Paris Saint-Germain",
};
const SITES: Record<string, string> = {
  "espn.com": "ESPN", "bbc.co.uk": "BBC Sport", "bbc.com": "BBC Sport", "skysports.com": "Sky Sports", "theguardian.com": "The Guardian",
  "goal.com": "GOAL", "marca.com": "MARCA", "as.com": "AS", "mundodeportivo.com": "Mundo Deportivo", "sport.es": "SPORT",
  "kicker.de": "kicker", "lequipe.fr": "L'Équipe", "gazzetta.it": "La Gazzetta dello Sport", "football-italia.net": "Football Italia",
  "uefa.com": "UEFA", "fifa.com": "FIFA", "premierleague.com": "Premier League", "laliga.com": "LaLiga", "bundesliga.com": "Bundesliga",
  "legaseriea.it": "Serie A", "ligue1.com": "Ligue 1", "talksport.com": "talkSPORT", "independent.co.uk": "The Independent",
  "telegraph.co.uk": "The Telegraph", "reuters.com": "Reuters", "apnews.com": "AP",
};

/** "@realmadrid (Instagram)" -> "Real Madrid", "www.espn.com" -> "ESPN", "feeds.bbci.co.uk" -> "BBC Sport". Never a raw link. */
export function sourceLabel(source: string): string {
  const s = String(source ?? "").trim().replace(/\s*\((official )?instagram\)\s*$/i, "");
  const handle = s.match(/^@([a-z0-9._]+)$/i)?.[1]?.toLowerCase();
  if (handle) return CLUBS[handle] ?? handle.replace(/[._]/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
  let host = s.toLowerCase().replace(/^https?:\/\//, "").split("/")[0];
  if (host.includes(".") && !/\s/.test(host)) {
    if (/(^|\.)bbci?\.co\.uk$/.test(host)) return "BBC Sport";
    host = host.replace(/^(www|feeds|rss|api|en|m)\./, "");
    const known = Object.entries(SITES).find(([d]) => host === d || host.endsWith("." + d));
    if (known) return known[1];
    const name = host.split(".").slice(-2, -1)[0] ?? host;
    return name.length <= 4 ? name.toUpperCase() : name.charAt(0).toUpperCase() + name.slice(1);
  }
  return s;
}

/** A designed neutral shield (fits both pages), used when a club crest cannot be found (instead of "MON", "COM"). */
export function crestFallback(accent = "#FFFFFF"): string {
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><path d="M50 6 88 18v30c0 24-16 38-38 46C28 86 12 72 12 48V18Z" fill="#1C1F22" stroke="${accent}" stroke-width="5"/><path d="M50 22 74 30v18c0 15-10 24-24 30-14-6-24-15-24-30V30Z" fill="none" stroke="${accent}" stroke-opacity=".45" stroke-width="3"/><path d="M50 38l3.5 7.2 7.9 1.1-5.7 5.6 1.3 7.9L50 56.1l-7 3.7 1.3-7.9-5.7-5.6 7.9-1.1Z" fill="${accent}"/></svg>`;
  return `data:image/svg+xml;utf8,${encodeURIComponent(svg)}`;
}
