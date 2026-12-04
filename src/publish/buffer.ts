// TikTok publishing through Buffer's API (https://developers.buffer.com).
// The image is uploaded to Buffer from its public URL, then posted to the TikTok channel.
import type { Env } from "../env";

const GQL = "https://api.buffer.com";
const UPLOADS = "https://uploads.buffer.com/uploads/url";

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

async function uploadImage(env: Env, imageUrl: string): Promise<string> {
  const res = await fetch(UPLOADS, {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${env.BUFFER_API_KEY}`, Prefer: "wait=30" },
    body: JSON.stringify({ url: imageUrl, metadata: { name: imageUrl.split("/").pop() ?? "post.jpg", organizationId: env.BUFFER_ORG_ID } }),
  });
  if (res.status === 422) throw new Error("Buffer could not download the image");
  const asset = ((await res.json()) as any);
  if (!res.ok || !asset.id) throw new Error(`Buffer upload: ${res.status}`);
  if (res.status === 202) await waitReady(env, asset.id);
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

export async function postToTikTok(env: Env, imageUrl: string, caption: string): Promise<string> {
  await findTikTok(env);
  const assetId = await uploadImage(env, imageUrl);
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
      assets: [{ image: { id: assetId } }],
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
