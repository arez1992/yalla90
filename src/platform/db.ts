// Postgres (Neon) wrapper with the shape the code uses: prepare(sql).bind(...).first/all/run, batch.
// SQL is written with ? placeholders; they become $1, $2, ... here.
import postgres from "postgres";

type Value = string | number | null | Buffer;
type Sql = ReturnType<typeof postgres>;

const toDollar = (q: string) => { let i = 0; return q.replace(/\?/g, () => `$${++i}`); };

class Statement {
  constructor(private sql: Sql, readonly query: string, readonly params: Value[] = []) {}
  bind(...params: Value[]) { return new Statement(this.sql, this.query, params); }
  private exec(sql: Sql = this.sql) { return sql.unsafe(toDollar(this.query), this.params as never[]); }
  async first<T = Record<string, unknown>>(): Promise<T | null> { return ((await this.exec())[0] as T | undefined) ?? null; }
  async all<T = Record<string, unknown>>(): Promise<{ results: T[] }> { return { results: [...(await this.exec())] as T[] }; }
  async run(): Promise<{ meta: { changes: number } }> { return { meta: { changes: (await this.exec()).count } }; }
  runIn(tx: Sql) { return this.exec(tx); }
}

export class Db {
  readonly sql: Sql;
  constructor(url: string) {
    this.sql = postgres(url, { ssl: /localhost|127\.0\.0\.1/.test(url) ? false : "require", max: 3, onnotice: () => {}, idle_timeout: 20 });
  }
  prepare(query: string) { return new Statement(this.sql, query); }
  async batch(statements: Statement[]) {
    await this.sql.begin(async (tx) => { for (const s of statements) await s.runIn(tx as unknown as Sql); });
  }
  close() { return this.sql.end({ timeout: 5 }); }
}
