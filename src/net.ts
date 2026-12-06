// Every network call gets a time limit. Without one, a connection that never answers (seen on 6 Dec: a news post
// stuck for 40 minutes while being made) holds the whole system. Calls that set their own limit keep it.
const original = globalThis.fetch;
const LIMIT_MS = 3 * 60e3; // video uploads included

globalThis.fetch = ((input: any, init?: RequestInit) => {
  if (init?.signal) return original(input, init);
  return original(input, { ...init, signal: AbortSignal.timeout(LIMIT_MS) });
}) as typeof fetch;

export {};
