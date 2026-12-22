// File storage in the database (table "files"): logos, player photos and post images.
import type { Db } from "./db";
import { LIBRARY, shrinkImage } from "./shrink";

export interface StoredObject { body: Buffer; httpMetadata: { contentType: string }; arrayBuffer(): Promise<ArrayBuffer> }

export class Storage {
  constructor(private db: Db) {}

  async put(key: string, data: ArrayBuffer | Uint8Array | ReadableStream | null, opts?: { httpMetadata?: { contentType?: string } }) {
    const buf = data instanceof ReadableStream ? Buffer.from(await new Response(data).arrayBuffer())
      : data instanceof ArrayBuffer ? Buffer.from(data) : Buffer.from(data ?? new Uint8Array());
    let type = opts?.httpMetadata?.contentType ?? "application/octet-stream";
    let body: Buffer = buf;
    if (LIBRARY.test(key)) ({ data: body, type } = await shrinkImage(buf, type));
    await this.db.prepare("INSERT INTO files (key, type, data) VALUES (?, ?, ?) ON CONFLICT (key) DO UPDATE SET type = EXCLUDED.type, data = EXCLUDED.data, created_at = now()")
      .bind(key, type, body).run();
  }

  async get(key: string): Promise<StoredObject | null> {
    const row = await this.db.prepare("SELECT type, data FROM files WHERE key = ?").bind(key).first<{ type: string; data: Buffer }>();
    if (!row) return null;
    const body = row.data;
    return { body, httpMetadata: { contentType: row.type }, arrayBuffer: async () => body.buffer.slice(body.byteOffset, body.byteOffset + body.byteLength) as ArrayBuffer };
  }
}
