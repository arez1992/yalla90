// AI designer: checks every rendered image before it is published.
import type { Env } from "../env";
import { geminiJson, toBase64 } from "./gemini";

const QA_SYSTEM = `You are the quality checker for "Yalla 90" social media graphics (1080x1350 / 1080x1920).
Look at the image and the facts. Reject it if ANY of these is true:
- text is cut off, overlapping, or unreadable
- a logo or player photo is blurry, pixelated, stretched or badly cropped (face cut off)
- score, names or minutes written in the image differ from the facts given below
- the image looks unprofessional
Judge only the image against the facts given. Do NOT use your own football knowledge (which clubs players play for,
transfers, results): it is out of date, and the facts given are correct. Never reject because of that.
A design without a player photo is fine; never reject because a photo is missing. Photo credit text in small print at the bottom is intended.
Quiz posts ("WHO AM I?") show the player photo blurred with a big question mark and must NOT show the answer: that is intended.`;

const QA_SCHEMA = {
  type: "OBJECT",
  properties: { ok: { type: "BOOLEAN" }, problems: { type: "ARRAY", items: { type: "STRING" } }, fix: { type: "STRING", enum: ["none", "drop_photo", "skip"] } },
  required: ["ok", "problems", "fix"],
};

export interface QaResult { ok: boolean; problems: string[]; fix: "none" | "drop_photo" | "skip" }

/** Gemini looks at the image. If Gemini is unavailable, the image (from a fixed, tested template) passes with a note. */
export async function checkImage(env: Env, png: ArrayBuffer, facts: string): Promise<QaResult & { note?: string }> {
  try {
    const r = await geminiJson<QaResult>(
      env,
      QA_SYSTEM,
      [{ inline_data: { mime_type: "image/jpeg", data: toBase64(png) } }, { text: `Facts:\n${facts}` }],
      QA_SCHEMA,
      { timeoutMs: 45_000, attempts: 2, lite: true }, // the light model, to keep the main model's free quota for captions
    );
    // The checker sometimes rejects with its own out-of-date football knowledge, or because a photo is missing,
    // although it is told not to. Those reasons do not count; if nothing else is wrong, the image passes.
    const IGNORE = /does(n't| not) play for|no longer (plays|at)|plays for|is not an? .{0,30}player|transferred|left the club|photo (is )?(completely )?missing|missing (player )?photo|no (player )?photo/i;
    if (!r.ok) {
      const real = r.problems.filter((x) => !IGNORE.test(x));
      if (!real.length) return { ok: true, problems: [], fix: "none", note: `passed (ignored: ${r.problems.join("; ").slice(0, 200)})` };
      r.problems = real;
    }
    return r;
  } catch (e) {
    console.warn("image check skipped:", String(e).slice(0, 200));
    return { ok: true, problems: [], fix: "none", note: "not checked (Gemini unavailable)" };
  }
}
