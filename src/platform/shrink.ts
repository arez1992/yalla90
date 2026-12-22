// Library images (logos, player photos, background photos, characters) are stored small: Wikimedia originals are often
// several MB, far more than a 1080 px post or video needs, and they filled the 1 GB database (and its data transfer).
// The shorter side is kept at most MAX_SIDE px; PNG stays PNG (transparency), everything else becomes a good JPEG.
// Any problem keeps the original bytes: shrinking never loses an image.
import { spawn } from "node:child_process";
import { createRequire } from "node:module";

const FFMPEG: string = (() => { try { return createRequire(import.meta.url)("ffmpeg-static") || "ffmpeg"; } catch { return "ffmpeg"; } })();
export const MAX_SIDE = 1400;
export const MIN_BYTES = 250_000;
export const LIBRARY = /^(photo|player|char|logo)\//;

function run(input: Buffer, args: string[]): Promise<Buffer> {
  return new Promise((resolve, reject) => {
    const p = spawn(FFMPEG, args, { stdio: ["pipe", "pipe", "pipe"] });
    const out: Buffer[] = [];
    let err = "";
    const timer = setTimeout(() => p.kill("SIGKILL"), 30_000);
    p.stdout.on("data", (d: Buffer) => out.push(d));
    p.stderr.on("data", (d: Buffer) => { err += d.toString(); });
    p.on("error", (e) => { clearTimeout(timer); reject(e); });
    p.on("close", (code) => { clearTimeout(timer); code === 0 ? resolve(Buffer.concat(out)) : reject(new Error(err.slice(0, 200) || `ffmpeg ${code}`)); });
    p.stdin.on("error", () => {});
    p.stdin.end(input);
  });
}

export async function shrinkImage(data: Buffer, type: string): Promise<{ data: Buffer; type: string }> {
  if (!type.startsWith("image/") || data.length < MIN_BYTES || type === "image/svg+xml" || type === "image/gif") return { data, type };
  const png = type === "image/png";
  const vf = `scale='if(gt(iw,ih),-2,min(${MAX_SIDE},iw))':'if(gt(iw,ih),min(${MAX_SIDE},ih),-2)'` + (png ? "" : ",format=yuvj420p");
  try {
    const out = await run(data, ["-v", "error", "-i", "pipe:0", "-vf", vf, "-frames:v", "1", "-f", "image2pipe",
      "-c:v", png ? "png" : "mjpeg", ...(png ? [] : ["-q:v", "3"]), "pipe:1"]);
    if (out.length > 1000 && out.length < data.length) return { data: out, type: png ? "image/png" : "image/jpeg" };
  } catch (e) {
    console.warn("shrink skipped:", String(e).slice(0, 200));
  }
  return { data, type };
}
