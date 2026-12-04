// TikTok publishing through Buffer's API (https://developers.buffer.com).
// The image is uploaded to Buffer, then posted to the TikTok channel.
import type { Env } from "../env";

const GQL = "https://api.buffer.com";
const UPLOADS = "https://uploads.buffer.com/uploads";

async function gql(env: Env, query: string, variables: Record<string, unknown> = {}) {
  const res = await fetch(GQL, {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${env.BUFFER_API_KEY}` },
    body: JSON.stringify({ query, variables }),
  });
  const body = ((await res.json()) as any);
  if (!res.ok || body.errors?.length) throw new Error(`Buffer: ${body.errors?.[0]?.message ?? res.status}`);
  return body.data;
}

/** Uploads the image bytes to Buffer (tus upload, https://developers.buffer.com/guides/hosting-media). */
async function uploadImage(env: Env, image: Buffer): Promise<string> {
  const b64 = (v: string) => Buffer.from(v).toString("base64");
  const res = await fetch(UPLOADS, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${env.BUFFER_API_KEY}`,
      "Tus-Resumable": "1.0.0",
      "Content-Type": "application/offset+octet-stream",
      "Upload-Length": String(image.length),
      "Upload-Metadata": `filename ${b64(`yalla90-${Date.now()}.jpg`)},organizationId ${b64(env.BUFFER_ORG_ID)}`,
    },
    body: new Uint8Array(image),
  });
  const text = await res.text();
  if (!res.ok) throw new Error(`Buffer upload: ${res.status} ${text.slice(0, 200)}`);
  const asset = JSON.parse(text);
  if (!asset.id) throw new Error(`Buffer upload: no asset id`);
  if (asset.status && asset.status !== "ready") await waitReady(env, asset.id);
  return asset.id;
}

async function waitReady(env: Env, id: string) {
  let wait = 5000;
  for (let i = 0; i < 4; i++) {
    await new Promise((r) => setTimeout(r, wait));
    const d = await gql(env, `query($input: AssetsInput!) { assets(input: $input) { id status } }`, { input: { ids: [id], organizationId: env.BUFFER_ORG_ID } });
    const status = d?.assets?.[0]?.status;
    if (status === "ready") return;
    if (status === "failed") throw new Error("Buffer asset failed");
    wait = Math.min(wait * 2, 20000);
  }
  throw new Error("Buffer asset not ready in time");
}

/** Fills BUFFER_ORG_ID / BUFFER_TIKTOK_CHANNEL_ID from the account when they are not set. */
async function findTikTok(env: Env) {
  if (env.BUFFER_ORG_ID && env.BUFFER_TIKTOK_CHANNEL_ID) return;
  for (const { organization, channels } of await bufferChannels(env)) {
    const tiktok = (channels as { id: string; service: string }[]).find((c) => c.service?.toLowerCase() === "tiktok");
    if (tiktok) { env.BUFFER_ORG_ID = organization.id; env.BUFFER_TIKTOK_CHANNEL_ID = tiktok.id; return; }
  }
  throw new Error("Buffer: no TikTok channel connected to this Buffer account");
}

/** Posts an image (uploaded to Buffer) or a video (Buffer fetches it from videoUrl right away). */
export async function postToTikTok(env: Env, image: Buffer | null, caption: string, videoUrl?: string): Promise<string> {
  await findTikTok(env);
  const asset = videoUrl ? { video: { url: videoUrl, metadata: { thumbnailOffset: 2500 } } } : { image: { id: await uploadImage(env, image!) } };
  const d = await gql(env, `mutation($input: CreatePostInput!) {
    createPost(input: $input) {
      ... on PostActionSuccess { post { id } }
      ... on MutationError { message }
    }
  }`, {
    input: {
      channelId: env.BUFFER_TIKTOK_CHANNEL_ID,
      text: caption.slice(0, 2200),
      schedulingType: "automatic",
      mode: "shareNow",
      assets: [asset],
    },
  });
  const r = d?.createPost;
  if (!r?.post?.id) throw new Error(`Buffer createPost: ${r?.message ?? "unknown error"}`);
  return r.post.id;
}

/** Lists the Buffer organizations and their channels, to find BUFFER_ORG_ID and BUFFER_TIKTOK_CHANNEL_ID. */
export async function bufferChannels(env: Env) {
  const orgs = await gql(env, `query { account { organizations { id name } } }`);
  const out = [];
  for (const o of orgs?.account?.organizations ?? []) {
    const ch = await gql(env, `query($input: ChannelsInput!) { channels(input: $input) { id name service } }`, { input: { organizationId: o.id } });
    out.push({ organization: o, channels: ch?.channels ?? [] });
  }
  return out;
}
