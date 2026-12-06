// Player names as fans know them: API-Football sometimes gives the full legal name ("Pablo Martín Páez Gavira",
// "Raphael Dias Belloli") instead of the name on the shirt ("Gavi", "Raphinha").
// Names of 3+ words are looked up once on Wikipedia (the article title is the common name: a search for the full
// name lands on "Gavi (footballer)"), then kept in the state table. PLAYER_NAMES (dashboard) can set any name by hand:
// "Pablo Martín Páez Gavira=Gavi; Raphael Dias Belloli=Raphinha".
import type { Env } from "./env";
import { getState, setState } from "./state";

const UA = { "User-Agent": "Yalla90Bot/1.0 (football page; contact via GitHub)" };
const plain = (s: string) => s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
const words = (s: string) => plain(s).split(/[^a-z]+/).filter((w) => w.length >= 2);

/** Built in: well-known players whose API name is the long legal one. */
const KNOWN: Record<string, string> = {
  "pablo martin paez gavira": "Gavi", "raphael dias belloli": "Raphinha", "pedro gonzalez lopez": "Pedri",
  "vinicius jose paixao de oliveira junior": "Vinícius Júnior", "rodrigo hernandez cascante": "Rodri",
  "neymar da silva santos junior": "Neymar", "casemiro": "Casemiro", "carlos henrique casimiro": "Casemiro",
  "gabriel fernando de jesus": "Gabriel Jesus", "gabriel teodoro martinelli silva": "Gabriel Martinelli",
  "bruno miguel borges fernandes": "Bruno Fernandes", "bernardo mota veiga de carvalho e silva": "Bernardo Silva",
  "ruben santos gato alves dias": "Rúben Dias", "lamine yamal nasraoui ebana": "Lamine Yamal",
  "fermin lopez marin": "Fermín López", "pau cubarsi paredes": "Pau Cubarsí", "alejandro balde martinez": "Alejandro Balde",
  "marc casado torras": "Marc Casadó", "francisco roman alarcon suarez": "Isco", "jorge resurreccion merodio": "Koke",
  "rodrygo silva de goes": "Rodrygo", "eder gabriel militao": "Éder Militão", "endrick felipe moreira de sousa": "Endrick",
  "ederson santana de moraes": "Ederson", "alisson ramses becker": "Alisson", "fabio henrique tavares": "Fabinho",
  "joao pedro junqueira de jesus": "João Pedro", "antony matheus dos santos": "Antony", "savio moreira de oliveira": "Sávio",
  "nicolas gonzalez iglesias": "Nico González", "mikel oyarzabal ugarte": "Mikel Oyarzabal", "inaki williams dannis": "Iñaki Williams",
};

let memo: Record<string, string> | null = null;
async function cache(env: Env): Promise<Record<string, string>> {
  if (memo) return memo;
  try { memo = JSON.parse((await getState(env, "player_names")) ?? "{}"); } catch { memo = {}; }
  return memo!;
}
function manual(env: Env): Record<string, string> {
  const out: Record<string, string> = {};
  for (const pair of (env.PLAYER_NAMES ?? "").split(/[;\n]/)) {
    const [k, v] = pair.split("=").map((x) => x?.trim());
    if (k && v) out[plain(k)] = v;
  }
  return out;
}

async function wikipedia(name: string): Promise<string | null> {
  const q = new URL("https://en.wikipedia.org/w/api.php");
  q.search = new URLSearchParams({ action: "query", format: "json", list: "search", srsearch: `${name} footballer`, srlimit: "1" }).toString();
  const res = await fetch(q, { headers: UA, signal: AbortSignal.timeout(10_000) });
  if (!res.ok) return null;
  const title: string = ((await res.json()) as any)?.query?.search?.[0]?.title ?? "";
  const short = title.replace(/\s*\(.*\)\s*$/, "").trim();
  if (!short || short.length > 30) return null;
  // Must be the same person: a word of the short name starts like a word of the full name ("Gavi"/"Gavira", "Raphinha"/"Raphael").
  const full = words(name);
  const ok = words(short).some((w) => full.some((f) => f.slice(0, 4) === w.slice(0, 4) && w.length >= 3));
  return ok ? short : null;
}

/** The name fans use. Short names (1-2 words) are kept as they are. Never throws. */
export async function commonName(env: Env, name: string): Promise<string> {
  const key = plain(name ?? "").trim();
  if (!key) return name;
  const set = manual(env)[key] ?? KNOWN[key];
  if (set) return set;
  if (key.split(/\s+/).length < 3) return name;
  const c = await cache(env).catch(() => ({} as Record<string, string>));
  if (c[key]) return c[key];
  let found: string | null = null;
  try { found = await wikipedia(name); } catch { /* keep the API name */ }
  c[key] = found ?? name;
  await setState(env, "player_names", JSON.stringify(c)).catch(() => {});
  return c[key];
}
