// Small SQLite wrapper with the same shape the code already uses (prepare().bind().first/all/run, batch).
import Database from "better-sqlite3";

type Value = string | number | null;

class Statement {
  constructor(private db: Database.Database, private sql: string, private params: Value[] = []) {}
  bind(...params: Value[]) { return new Statement(this.db, this.sql, params); }
  async first<T = Record<string, unknown>>(): Promise<T | null> {
    return (this.db.prepare(this.sql).get(...this.params) as T | undefined) ?? null;
  }
  async all<T = Record<string, unknown>>(): Promise<{ results: T[] }> {
    return { results: this.db.prepare(this.sql).all(...this.params) as T[] };
  }
  async run(): Promise<{ meta: { changes: number } }> {
    const r = this.db.prepare(this.sql).run(...this.params);
    return { meta: { changes: r.changes } };
  }
  exec() { this.db.prepare(this.sql).run(...this.params); }
}

export class Db {
  private db: Database.Database;
  constructor(file: string) {
    this.db = new Database(file);
    this.db.pragma("journal_mode = WAL");
    this.db.pragma("busy_timeout = 5000");
  }
  prepare(sql: string) { return new Statement(this.db, sql); }
  async batch(statements: Statement[]) {
    this.db.transaction(() => statements.forEach((s) => s.exec()))();
  }
}
