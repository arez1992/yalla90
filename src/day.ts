import type { Env } from "./env";

/** Start of today in the page's time zone (Baghdad), as an ISO time. The dashboard's "posts a day" numbers count
 * from here (owner, 7 Dec): a busy evening no longer leaves the next morning empty, as a rolling 24 hours did. */
export function dayStart(env: Env, now = new Date()): string {
  const tz = env.TIMEZONE || "Asia/Baghdad";
  const p = Object.fromEntries(new Intl.DateTimeFormat("en-GB", { timeZone: tz, hourCycle: "h23", year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", second: "2-digit" })
    .formatToParts(now).map((x) => [x.type, x.value]));
  const localAsUtc = Date.UTC(+p.year, +p.month - 1, +p.day, +p.hour, +p.minute, +p.second);
  const offset = localAsUtc - Math.floor(now.getTime() / 1000) * 1000;
  return new Date(Date.UTC(+p.year, +p.month - 1, +p.day) - offset).toISOString();
}
