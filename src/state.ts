// Small key/value state (last run times, pause switch) and the run summary shown on GitHub.
import { appendFile } from "node:fs/promises";
import type { Env } from "./env";

export async function getState(env: Env, name: string) {
  return (await env.DB.prepare("SELECT value FROM state WHERE name = ?").bind(name).first<{ value: string }>())?.value ?? null;
}

export async function setState(env: Env, name: string, value: string) {
  await env.DB.prepare("INSERT INTO state (name, value) VALUES (?, ?) ON CONFLICT (name) DO UPDATE SET value = EXCLUDED.value, updated_at = now()")
    .bind(name, value).run();
}

interface Row { id: number; kind: string; status: string; caption_en: string | null; context: string; error: string | null; results: string | null; updated_at: Date }

/** Latest posts as a table: on the GitHub run page (Actions tab), or in the terminal. */
export async function writeSummary(env: Env) {
  const { results } = await env.DB.prepare("SELECT id, kind, status, caption_en, context, error, results, updated_at FROM posts ORDER BY id DESC LIMIT 20").all<Row>();
  const paused = (await getState(env, "paused")) === "true";
  const cell = (s: string | null) => (s ?? "").replace(/\s+/g, " ").replace(/\|/g, "/").slice(0, 90);
  const lines = [
    `## Yalla 90 ${paused ? "⏸ PAUSED" : "▶ running"}`,
    "",
    "| id | type | status | post | when (UTC) |",
    "| --- | --- | --- | --- | --- |",
    ...results.map((r) => `| ${r.id} | ${r.kind} | ${r.status} | ${cell(r.error ? `${r.error}` : r.caption_en ?? r.context)} | ${new Date(r.updated_at).toISOString().slice(0, 16).replace("T", " ")} |`),
  ];
  const text = lines.join("\n") + "\n";
  if (process.env.GITHUB_STEP_SUMMARY) await appendFile(process.env.GITHUB_STEP_SUMMARY, text);
  else console.log(text);
}
