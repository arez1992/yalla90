// File storage on the server's disk (data/media), same shape as before (put/get).
import { mkdir, readFile, writeFile } from "node:fs/promises";
import { dirname, join, normalize } from "node:path";

export interface StoredObject { body: Buffer; httpMetadata: { contentType: string }; arrayBuffer(): Promise<ArrayBuffer> }

export class Storage {
  constructor(private root: string) {}

  private path(key: string) {
    const p = normalize(join(this.root, key));
    if (!p.startsWith(normalize(this.root))) throw new Error("bad key");
    return p;
  }

  async put(key: string, data: ArrayBuffer | Uint8Array | ReadableStream | null, opts?: { httpMetadata?: { contentType?: string } }) {
    const p = this.path(key);
    await mkdir(dirname(p), { recursive: true });
    const buf = data instanceof ReadableStream ? Buffer.from(await new Response(data).arrayBuffer())
      : data instanceof ArrayBuffer ? Buffer.from(data) : Buffer.from(data ?? new Uint8Array());
    await writeFile(p, buf);
    await writeFile(p + ".type", opts?.httpMetadata?.contentType ?? "application/octet-stream");
  }

  async get(key: string): Promise<StoredObject | null> {
    try {
      const p = this.path(key);
      const body = await readFile(p);
      const contentType = await readFile(p + ".type", "utf8").catch(() => "application/octet-stream");
      return { body, httpMetadata: { contentType }, arrayBuffer: async () => body.buffer.slice(body.byteOffset, body.byteOffset + body.byteLength) as ArrayBuffer };
    } catch {
      return null;
    }
  }
}
