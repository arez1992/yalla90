import type { Env } from "../env";

type Part = { text: string } | { inline_data: { mime_type: string; data: string } };

/** Asks Gemini for JSON. Busy (429/5xx): waits and retries, then tries a lighter model. */
export async function geminiJson<T>(env: Env, system: string, parts: Part[], schema: object): Promise<T> {
  const models = [env.GEMINI_MODEL, env.GEMINI_MODEL, env.GEMINI_MODEL, "gemini-flash-lite-latest"];
  let last: unknown;
  for (let i = 0; i < models.length; i++) {
    try { return await geminiOnce<T>(env, models[i], system, parts, schema); } catch (e) {
      last = e;
      const slow = (e as Error)?.name === "TimeoutError";
      if (!(e instanceof Busy) && !slow) throw e;
      await new Promise((r) => setTimeout(r, 5000 * (i + 1)));
    }
  }
  throw last;
}

class Busy extends Error {}

async function geminiOnce<T>(env: Env, model: string, system: string, parts: Part[], schema: object): Promise<T> {
  const url = `${env.GEMINI_BASE_URL.replace(/\/$/, "")}/models/${model}:generateContent`;
  const res = await fetch(url, {
    method: "POST",
    signal: AbortSignal.timeout(120_000),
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
