// FOOTVORA "topic of the day" (~65 s, English): one big club or player story from the last day's news, explained
// in 4-6 short points, ending with a question for the comments ("Why is Man United struggling?").
// TT2_TOPIC_HOUR (default 18 local). A club is not used again for 5 days.
import type { Env } from "../env";
import { openaiFirstJson } from "../ai/gemini";
import { clubTier } from "../clubs-rank";
import { teamByName } from "../graphics/assets";
import { enqueue } from "../queue";
import { getState, setState } from "../state";
import type { TopicData } from "../graphics/players";

const SYSTEM = `You write a short football explainer for TikTok, in English, from today's news stories.
Pick the ONE story about a big club or star player that fans will discuss most (bad form, a manager under pressure, a star's future, a title race...).
Write a title that is a question or a strong statement (max 42 characters), e.g. "WHY IS MAN UNITED STRUGGLING?".
Then 5 points explaining it (4 if the stories do not give enough). Each point: "head" (max 26 characters), "text" (one or two sentences, max 120 characters),
and optionally "stat": a short number from the stories (max 7 characters, e.g. "14TH", "3 WINS", "£80M"). Use ONLY facts found in the stories; never invent numbers.
End with "question": a fair, grammatically correct debate question for the comments (max 60 characters) and exactly 4 short answers (max 18 characters each).
"club" is the club's usual English name as written in the news. Never insulting, no rumours presented as facts.`;
const SCHEMA = {
  type: "OBJECT",
  properties: {
    title: { type: "STRING" }, club: { type: "STRING" },
    points: { type: "ARRAY", items: { type: "OBJECT", properties: { head: { type: "STRING" }, text: { type: "STRING" }, stat: { type: "STRING" } }, required: ["head", "text"] } },
    question: { type: "STRING" }, options: { type: "ARRAY", items: { type: "STRING" } },
  },
  required: ["title", "club", "points", "question", "options"],
};

export async function topicJob(env: Env, day: string) {
  if (!env.TIKTOK2_CHANNEL || env.TIKTOK2_CHANNEL === "off") throw new Error("FOOTVORA channel not known yet");
  const r = await topicData(env, true);
  await enqueue(env, "topic", `tt2:topic:${day}`, r.data, r.context);
}

/** Yalla 90's own topic of the day (Instagram, Facebook, TikTok when chosen on the dashboard): another club than FOOTVORA's. */
export async function mainTopicJob(env: Env, day: string) {
  const r = await topicData(env, true);
  await enqueue(env, "topic", `topic:${day}`, r.data, r.context);
}

/** The topic (mark: remember the club so it is not used again for 5 days). */
export async function topicData(env: Env, mark = false): Promise<{ data: TopicData; context: string }> {
  const { results } = await env.DB.prepare("SELECT data, context FROM posts WHERE kind = 'news' AND key NOT LIKE '%:%:%:ig' AND created_at > now() - interval '36 hours' ORDER BY id DESC LIMIT 60").all<{ data: string; context: string }>();
  let recent: Record<string, string> = {};
  try { recent = JSON.parse((await getState(env, "topic_clubs")) ?? "{}"); } catch { /* none */ }
  const fresh = (club: string) => !(recent[club] && Date.now() - Date.parse(recent[club]) < 5 * 86400e3);
  const stories = results.map((r) => ({ ...JSON.parse(r.data), context: r.context })).filter((n) => n.club && clubTier(env, n.club) > 0 && fresh(n.club));
  if (!stories.length) throw new Error("topic of the day: no big-club story in the last 36 hours");
  const t = await openaiFirstJson<{ title: string; club: string; points: { head: string; text: string; stat?: string }[]; question: string; options: string[] }>(env, SYSTEM,
    [{ text: "Today's stories:\n" + stories.slice(0, 30).map((n) => `- ${n.headline} (club: ${n.club})\n  ${String(n.context ?? "").split("\n")[0].slice(0, 300)}`).join("\n") }], SCHEMA);
  const points = (t.points ?? []).filter((p) => p.head && p.text).slice(0, 6)
    .map((p) => ({ head: p.head.slice(0, 30), text: p.text.slice(0, 140), stat: p.stat && p.stat.length <= 8 ? p.stat : undefined }));
  if (!t.title || points.length < 4 || !t.question) throw new Error("topic of the day: the AI answer was incomplete");
  const subject = await teamByName(env, t.club);
  const data: TopicData = { title: t.title.slice(0, 48), subject: subject ?? undefined, points, question: t.question.slice(0, 70), options: (t.options ?? []).slice(0, 4).map((o) => o.slice(0, 22)) };
  const context =
    `TOPIC OF THE DAY (English explainer, ~65 s): "${data.title}" about ${t.club}. Points: ${points.map((p) => p.head).join("; ")}. `
    + `Ends with the question "${data.question}" (${data.options!.join(" / ")}). Ask people to answer in the comments.`;
  if (mark) {
    recent[t.club] = new Date().toISOString();
    await setState(env, "topic_clubs", JSON.stringify(recent));
  }
  return { data, context };
}
