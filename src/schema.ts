// Creates the D1 tables on first run, so no manual migration step is needed.
import type { Env } from "./env";
import SQL from "../migrations/0001_init.sql";

let done = false;
export async function ensureSchema(env: Env) {
  if (done) return;
  const statements = SQL.split(";").map((s) => s.replace(/--.*$/gm, "").trim()).filter(Boolean);
  await env.DB.batch(statements.map((s) => env.DB.prepare(s)));
  done = true;
}
