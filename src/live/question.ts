// Daily "fan question" on FOOTVORA (~10 s video): one debate question about a big club, taken from the day's
// news ("What's gone wrong at Man United this season?") with 4 short answers, made for comments.
// TT2_QUESTION_HOUR (default 18 local), QUESTION=off turns it off. A club is not asked about again for 5 days.
import type { Env } from "../env";
import { geminiJson } from "../ai/gemini";
import { clubTier } from "../clubs-rank";
import { teamByName } from "../graphics/assets";
import { enqueue } from "../queue";
import { getState, setState } from "../state";
import type { QuestionData } from "../graphics/question";

const SYSTEM = `You write one short debate question for football fans on TikTok, in English, from today's football news.
Pick the story about a big club that fans will argue about most (bad form, a manager under pressure, a star's future, a title race...).
The question must be fair and true to the news, never insulting, max 60 characters. Give exactly 4 short possible answers (max 18 characters each).
"club" is the club's usual English name as written in the news (for example "Manchester United", "Real Madrid").`;
const SCHEMA = {
  type: "OBJECT",
  properties: { question: { type: "STRING" }, club: { type: "STRING" }, options: { type: "ARRAY", items: { type: "STRING" } } },
  required: ["question", "club", "options"],
};

export async function questionJob(env: Env, day: string) {
  if (env.QUESTION === "off" || !env.TIKTOK2_CHANNEL || env.TIKTOK2_CHANNEL === "off") return;
  const { results } = await env.DB.prepare("SELECT data FROM posts WHERE kind = 'news' AND created_at > now() - interval '36 hours' ORDER BY id DESC LIMIT 40").all<{ data: string }>();
  let recent: Record<string, string> = {};
  try { recent = JSON.parse((await getState(env, "question_clubs")) ?? "{}"); } catch { /* none */ }
  const fresh = (club: string) => !(recent[club] && Date.now() - Date.parse(recent[club]) < 5 * 86400e3);
  const stories = results.map((r) => JSON.parse(r.data)).filter((n) => n.club && clubTier(env, n.club) > 0 && fresh(n.club));
  if (!stories.length) { console.log("fan question: no big-club story today"); return; }
  const q = await geminiJson<{ question: string; club: string; options: string[] }>(env, SYSTEM,
    [{ text: "Today's stories:\n" + stories.map((n) => `- ${n.headline} (club: ${n.club})`).join("\n") }], SCHEMA);
  if (!q.question || !q.club || (q.options ?? []).length < 2) return;
  const club = await teamByName(env, q.club);
  const data: QuestionData = { question: q.question.slice(0, 80), club, options: q.options.slice(0, 4).map((o) => o.slice(0, 22)) };
  await enqueue(env, "question", `tt2:question:${day}`, data,
    `FAN QUESTION for comments: "${data.question}" Possible answers: ${data.options!.join(" / ")}. Club: ${q.club}. `
    + `Ask people to answer in the comments (A, B, C or D, or their own reason).`);
  recent[q.club] = new Date().toISOString();
  await setState(env, "question_clubs", JSON.stringify(recent));
}
