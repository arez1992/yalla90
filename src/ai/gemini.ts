import type { Env } from "../env";

type Part = { text: string } | { inline_data: { mime_type: string; data: string } };

/** Asks Gemini for JSON. Busy (429/5xx): waits and retries, then tries a lighter model. */
// A model whose daily free quota is used up (429 "exceeded your current quota") is skipped for the rest of the run.
const outOfQuota = new Set<string>();

export async function geminiJson<T>(env: Env, system: string, parts: Part[], schema: object, opts: { timeoutMs?: number; attempts?: number; lite?: boolean } = {}): Promise<T> {
  const [a, b] = opts.lite ? ["gemini-flash-lite-latest", env.GEMINI_MODEL] : [env.GEMINI_MODEL, "gemini-flash-lite-latest"];
  const all = [a, b, a, b].filter((m) => !outOfQuota.has(m));
  const models = all.slice(0, opts.attempts ?? 4);
  if (!models.length) throw new Error("Gemini: today's free quota is used up");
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
  throw last;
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
