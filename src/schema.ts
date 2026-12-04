// Creates the SQLite tables on start.
import { readFileSync } from "node:fs";
import type { Env } from "./env";

export async function ensureSchema(env: Env) {
  const sql = readFileSync(new URL("../migrations/0001_init.sql", import.meta.url), "utf8");
  const statements = sql.split(";").map((s) => s.replace(/--.*$/gm, "").trim()).filter(Boolean);
  await env.DB.batch(statements.map((s) => env.DB.prepare(s)));
}
