import type { Env } from "../env";

type Part = { text: string } | { inline_data: { mime_type: string; data: string } };

/** Asks Gemini for JSON. Busy (429/5xx): waits and retries, then tries a lighter model. */
// A model whose daily free quota is used up (429 "exceeded your current quota") is skipped for the rest of the run.
const outOfQuota = new Set<string>();

/**
 * Content choices (FOOTVORA topics, comparisons, quiz): OpenAI first (owner's paid key, better writing), Gemini when
 * OpenAI fails. Model: OPENAI_TOPIC_MODEL (default gpt-6.2-sol).
 */
export async function openaiFirstJson<T>(env: Env, system: string, parts: Part[], schema: object): Promise<T> {
  if (process.env.OPENAI_API_KEY) {
    try {
      const r = await openaiFallback<T>(env, system, parts, schema, new Error("OpenAI first"), process.env.OPENAI_TOPIC_MODEL || "gpt-6.2-sol");
      return r;
    } catch (e) { console.warn("OpenAI failed, Gemini instead:", String(e).slice(0, 200)); }
  }
  return geminiJson<T>(env, system, parts, schema, { attempts: 4 });
}

export async function geminiJson<T>(env: Env, system: string, parts: Part[], schema: object, opts: { timeoutMs?: number; attempts?: number; lite?: boolean } = {}): Promise<T> {
  const [a, b] = opts.lite ? ["gemini-flash-lite-latest", env.GEMINI_MODEL] : [env.GEMINI_MODEL, "gemini-flash-lite-latest"];
  const all = [a, b, a, b].filter((m) => !outOfQuota.has(m));
  // With OpenAI as a backup, give up on a busy Gemini sooner.
  const models = all.slice(0, opts.attempts ?? (process.env.OPENAI_API_KEY ? 2 : 4));
  if (!models.length) return openaiFallback<T>(env, system, parts, schema, new Error("Gemini: today's free quota is used up"));
  const timeoutMs = opts.timeoutMs ?? 60_000;
  let last: unknown;
  for (let i = 0; i < models.length; i++) {
    try { return await geminiOnce<T>(env, models[i], system, parts, schema, timeoutMs); } catch (e) {
      last = e;
      console.warn(`Gemini ${models[i]} attempt ${i + 1}: ${String(e).slice(0, 200)}`);
      if (/exceeded your current quota/i.test(String(e))) outOfQuota.add(models[i]);
      const slow = (e as Error)?.name === "TimeoutError";
      if (!(e instanceof Busy) && !slow) throw e;
      if (i < models.length - 1) await new Promise((r) => setTimeout(r, 3000 * (i + 1)));
    }
  }
  return openaiFallback<T>(env, system, parts, schema, last);
}

/**
 * When Gemini is busy or out of free quota, and an OPENAI_API_KEY is set, OpenAI answers instead (paid, but the
 * cheapest model costs a few cents a day here). Text only: the image check is skipped rather than paid for.
 */
async function openaiFallback<T>(env: Env, system: string, parts: Part[], schema: object, geminiError: unknown, modelOverride?: string): Promise<T> {
  const key = process.env.OPENAI_API_KEY;
  if (!key || parts.some((p) => "inline_data" in p)) throw geminiError;
  const model = modelOverride || process.env.OPENAI_MODEL || "gpt-6-luna";
  const text = parts.map((p) => ("text" in p ? p.text : "")).join("\n");
  const res = await fetch("https://api.openai.com/v1/chat/completions", {
    method: "POST",
    headers: { Authorization: `Bearer ${key}`, "Content-Type": "application/json" },
    body: JSON.stringify({
      model,
      response_format: { type: "json_object" },
      messages: [
        { role: "system", content: `${system}\n\nAnswer with one JSON object that follows this schema (Gemini-style schema, types in capitals):\n${JSON.stringify(schema)}` },
        { role: "user", content: text },
      ],
    }),
    signal: AbortSignal.timeout(60_000),
  });
  const body = (await res.json()) as any;
  if (!res.ok) throw new Error(`OpenAI ${model}: ${body?.error?.message ?? res.status} (after Gemini: ${String(geminiError).slice(0, 120)})`);
  console.log(`OpenAI ${model} answered`);
  return JSON.parse(body.choices?.[0]?.message?.content ?? "{}") as T;
}

class Busy extends Error {}

async function geminiOnce<T>(env: Env, model: string, system: string, parts: Part[], schema: object, timeoutMs: number): Promise<T> {
  const url = `${env.GEMINI_BASE_URL.replace(/\/$/, "")}/models/${model}:generateContent`;
  const res = await fetch(url, {
    method: "POST",
    signal: AbortSignal.timeout(timeoutMs),
    headers: { "Content-Type": "application/json", "x-goog-api-key": env.GEMINI_API_KEY },
    body: JSON.stringify({
      systemInstruction: { parts: [{ text: system }] },
      contents: [{ role: "user", parts }],
      generationConfig: { responseMimeType: "application/json", responseSchema: schema, temperature: 0.6 },
    }),
  });
  if (res.status === 429 || res.status >= 500) throw new Busy(`Gemini ${res.status}: ${(await res.text()).slice(0, 300)}`);
  if (!res.ok) throw new Error(`Gemini ${res.status}: ${await res.text()}`);
  const body = ((await res.json()) as any);
  const text = body?.candidates?.[0]?.content?.parts?.map((p: any) => p.text ?? "").join("") ?? "";
  return JSON.parse(text) as T;
}

export function toBase64(buf: ArrayBuffer): string {
  let s = "";
  const bytes = new Uint8Array(buf);
  for (let i = 0; i < bytes.length; i += 0x8000) s += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
  return btoa(s);
}
