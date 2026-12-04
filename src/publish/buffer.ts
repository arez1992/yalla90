// TikTok publishing through Buffer's API (https://developers.buffer.com).
// The image is uploaded to Buffer, then posted to the TikTok channel.
import type { Env } from "../env";

const GQL = "https://api.buffer.com";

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

/** Fills BUFFER_ORG_ID / BUFFER_TIKTOK_CHANNEL_ID from the account when they are not set. */
async function findTikTok(env: Env) {
  if (env.BUFFER_TIKTOK_CHANNEL_ID) return;
  for (const { organization, channels } of await bufferChannels(env)) {
    const tiktok = (channels as { id: string; service: string }[]).find((c) => c.service?.toLowerCase() === "tiktok");
    if (tiktok) { env.BUFFER_ORG_ID = organization.id; env.BUFFER_TIKTOK_CHANNEL_ID = tiktok.id; return; }
  }
  throw new Error("Buffer: no TikTok channel connected to this Buffer account");
}

/**
 * Posts an image or a video to TikTok. Buffer has no upload for API users: it fetches the file from a public link
 * (https://developers.buffer.com/guides/hosting-media), here the copy Facebook already hosts. Posted right away.
 */
export async function postToTikTok(env: Env, media: { image?: string; video?: string }, caption: string, channelId?: string): Promise<string> {
  if (!channelId) await findTikTok(env);
  const asset = media.video ? { video: { url: media.video, metadata: { thumbnailOffset: 5000 } } } : { image: { url: media.image } };
  const d = await gql(env, `mutation($input: CreatePostInput!) {
    createPost(input: $input) {
      ... on PostActionSuccess { post { id } }
      ... on MutationError { message }
    }
  }`, {
    input: {
      channelId: channelId ?? env.BUFFER_TIKTOK_CHANNEL_ID,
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

/** Views, likes, comments, shares of a Buffer post (needs a personal API key). Names in lower case. */
export async function bufferPostMetrics(env: Env, id: string): Promise<Record<string, number>> {
  const d = await gql(env, `query { post(input: { id: ${JSON.stringify(id)} }) { metrics { name value } metricsUpdatedAt } }`);
  const out: Record<string, number> = {};
  if (d?.post?.metricsUpdatedAt) out.updated_at_ms = Date.parse(d.post.metricsUpdatedAt) || 0;
  for (const m of d?.post?.metrics ?? []) out[String(m.name).toLowerCase()] = Number(m.value) || 0;
  return out;
}

/** All TikTok channels in the Buffer account. */
export async function tiktokChannels(env: Env): Promise<{ id: string; name: string }[]> {
  const out: { id: string; name: string }[] = [];
  for (const { channels } of await bufferChannels(env)) {
    for (const c of channels as { id: string; name: string; service: string }[]) if (c.service?.toLowerCase() === "tiktok") out.push({ id: c.id, name: c.name });
  }
  return out;
}

/** Buffer's status of a post ("sending", "sent", "error", ...) and the error TikTok gave, if any. */
export async function bufferPostStatus(env: Env, id: string): Promise<{ status: string; error?: string }> {
  const d = await gql(env, `query { post(input: { id: ${JSON.stringify(id)} }) { status error { message } } }`);
  return { status: String(d?.post?.status ?? "").toLowerCase(), error: d?.post?.error?.message ?? undefined };
}
