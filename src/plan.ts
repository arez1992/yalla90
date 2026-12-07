// What each account gets (admin dashboard, "Accounts"): the post kinds per account, and for the two TikTok
// accounts the number per day and the hours of their own videos. One setting ("account_plan", JSON) is the single
// source; without it the plan below (the owner's choices of 6 Dec) is used.
// Hard rules stay in code whatever is chosen here: TikTok gets videos only; FOOTVORA only videos over 1 minute;
// a post meant as a video is never sent as a picture.
import type { Env } from "./env";

export type Account = "instagram" | "facebook" | "tiktok" | "tiktok2";
export interface AccountPlan { kinds: string[]; perDay?: number; hours?: Record<string, number>; reels?: number; posts?: number; stories?: number }
export type Plan = Record<Account, AccountPlan>;

/** Every post kind the system makes. */
export const ALL_KINDS = ["goal", "fulltime", "lineups", "preview", "poll", "potm", "news", "fixtures", "standings", "scorers", "assists",
  "results_roundup", "news_roundup", "quiz", "compare", "topic", "bigmatch", "breakdown"];
/** Kinds FOOTVORA can make itself (all over 1 minute). */
export const TT2_KINDS = ["compare", "topic", "results_roundup", "quiz", "breakdown"];

export const DEFAULT_PLAN: Plan = {
  instagram: { kinds: ALL_KINDS.filter((k) => !["topic", "bigmatch"].includes(k)), reels: 3, posts: 5, stories: 10 },
  facebook: { kinds: ALL_KINDS.filter((k) => !["topic", "bigmatch"].includes(k)) },
  tiktok: { kinds: ["goal", "fulltime", "results_roundup", "news_roundup", "compare", "breakdown"], perDay: 12 },
  tiktok2: { kinds: [...TT2_KINDS], perDay: 5, hours: { compare: 14, topic: 18, results_roundup: 23, quiz: 1 } },
};

let cache: { raw: string; plan: Plan } | null = null;
export function accountPlan(env: Env): Plan {
  const raw = env.ACCOUNT_PLAN ?? "";
  if (cache?.raw === raw) return cache.plan;
  let p: Partial<Plan> = {};
  try { p = raw ? JSON.parse(raw) : {}; } catch { p = {}; }
  const plan = Object.fromEntries((Object.keys(DEFAULT_PLAN) as Account[]).map((a) => {
    const d = DEFAULT_PLAN[a], x = p[a] ?? ({} as AccountPlan);
    const kinds = Array.isArray(x.kinds) ? x.kinds.filter((k) => (a === "tiktok2" ? TT2_KINDS : ALL_KINDS).includes(k)) : d.kinds;
    return [a, { kinds, perDay: Number.isFinite(Number(x.perDay)) && x.perDay !== undefined ? Math.max(0, Math.min(a === "tiktok2" ? 12 : 20, Number(x.perDay))) : d.perDay,
      ...(a === "instagram" ? Object.fromEntries((["reels", "posts", "stories"] as const).map((f) => [f, Number.isFinite(Number(x[f])) && x[f] !== undefined ? Math.max(0, Math.min(25, Number(x[f]))) : d[f]])) : {}),
      hours: { ...(d.hours ?? {}), ...Object.fromEntries(Object.entries(x.hours ?? {}).filter(([, h]) => Number.isInteger(Number(h)) && Number(h) >= 0 && Number(h) <= 23).map(([k, h]) => [k, Number(h)])) } }];
  })) as Plan;
  cache = { raw, plan };
  return plan;
}

/** Does this account take this kind of post? (Copies made for one platform keep their own kind.) */
export function takes(env: Env, account: Account, kind: string): boolean {
  return accountPlan(env)[account].kinds.includes(kind);
}
