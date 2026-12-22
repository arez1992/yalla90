// Control commands (GitHub "Control" workflow, or `npm run job -- <command> [post id]` locally):
// status | pause | resume | stop <id> | retry <id> | fixtures | tables | news | live | queue | buffer-channels
import { appendFile } from "node:fs/promises";
await import("./net");
const { env } = await import("./server-env");
const { dailyFixtures, newsJob, weeklyTables } = await import("./jobs");
const { watchLive } = await import("./live/watcher");
const { processQueue } = await import("./pipeline");
const { setState, writeSummary } = await import("./state");
const { bufferChannels } = await import("./publish/buffer");
const { applySettings } = await import("./settings");
await applySettings(env);

const [command = "", arg = ""] = process.argv.slice(2);
const postId = () => { if (!/^\d+$/.test(arg)) throw new Error("give the post id (number), see the status table"); return Number(arg); };

const commands: Record<string, () => Promise<unknown>> = {
  status: async () => {},
  pause: () => setState(env, "paused", "true"),
  resume: () => setState(env, "paused", "false"),
  "publish-on": () => setState(env, "auto_publish", "true"),
  "publish-off": () => setState(env, "auto_publish", "false"),
  stop: () => env.DB.prepare("UPDATE posts SET status = 'stopped', updated_at = now() WHERE id = ? AND status IN ('queued','ready')").bind(postId()).run(),
  retry: () => env.DB.prepare("UPDATE posts SET status = 'queued', attempts = 0, error = NULL, updated_at = now() WHERE id = ? AND status IN ('failed','stopped')").bind(postId()).run(),
  fixtures: () => dailyFixtures(env),
  tables: () => weeklyTables(env),
  news: () => newsJob(env),
  live: () => watchLive(env),
  // Today's matches in the followed leagues straight from API-Football (1 request); adds any missing ones to the
  // matches the live watcher follows, and prints the list on the run page.
  "af-today": async () => {
    const { fixturesOn } = await import("./sources/football");
    const date = new Intl.DateTimeFormat("en-CA", { timeZone: env.TIMEZONE || "Asia/Baghdad" }).format(new Date());
    const ms = (await fixturesOn(env, date)).sort((a, b) => a.kickoff.localeCompare(b.kickoff));
    const t = (iso: string) => new Intl.DateTimeFormat("en-GB", { hour: "2-digit", minute: "2-digit", timeZone: env.TIMEZONE || "Asia/Baghdad" }).format(new Date(iso));
    for (const m of ms) {
      await env.DB.prepare("INSERT INTO matches (id, status, home_goals, away_goals, kickoff, json) VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT (id) DO UPDATE SET kickoff = EXCLUDED.kickoff, json = EXCLUDED.json, status = CASE WHEN matches.status IN ('live','halftime','finished') THEN matches.status ELSE EXCLUDED.status END, updated_at = now()")
        .bind(m.id, m.status, m.homeGoals, m.awayGoals, m.kickoff, JSON.stringify(m)).run();
    }
    const lines = ms.map((m) => `| ${t(m.kickoff)} | ${m.home.name} – ${m.away.name} | ${m.leagueName} | ${m.status} | ${m.id} |`);
    const out = `### API-Football, ${date}: ${ms.length} matches\n\n| Baghdad | Match | League | Status | Id |\n|---|---|---|---|---|\n${lines.join("\n")}\n`;
    console.log(out);
    if (process.env.GITHUB_STEP_SUMMARY) await appendFile(process.env.GITHUB_STEP_SUMMARY, out);
  },
  queue: () => processQueue(env),
  // Sample sheet: the photo used now (Wikipedia lead photo) next to the newest photos found, for a few players.
  "photo-test": async () => {
    const { findPlayerPhotos, findWikimediaPhoto } = await import("./graphics/assets");
    const { renderPng } = await import("./graphics/render");
    const { mkdir, writeFile } = await import("node:fs/promises");
    const players = (arg || "Lamine Yamal|Barcelona,Kylian Mbappe|Real Madrid,Bukayo Saka|Arsenal,Mohamed Salah|Liverpool,Cole Palmer|Chelsea").split(",").map((x) => x.split("|"));
    const esc = (t: string) => t.replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]!);
    const cell = (url: string | undefined, label: string) => `<div style="width:210px"><div style="height:280px;background:#222 center/cover no-repeat;${url ? `background-image:url('${url}')` : ""}"></div><div style="font:12px sans-serif;color:#ddd;padding:4px;height:58px;overflow:hidden">${esc(label)}</div></div>`;
    const rows: string[] = [];
    const report: unknown[] = [];
    for (const [name, team] of players) {
      const old = await findWikimediaPhoto(name, team ?? "").catch(() => null);
      const found = await findPlayerPhotos(name, team ?? "");
      report.push({ name, old: old?.url, found: found.slice(0, 5) });
      rows.push(`<div style="display:flex;gap:10px;align-items:flex-start;margin-bottom:14px"><div style="width:110px;font:bold 18px sans-serif;color:#fff">${esc(name)}</div>
${cell(old?.url, `NOW: Wikipedia lead photo · ${old?.width ?? "-"} px`)}<div style="width:6px;align-self:stretch;background:#7CE21A"></div>
${found.slice(0, 3).map((f) => cell(f.url, `NEW: ${f.taken?.slice(0, 7) ?? "date ?"} · ${f.width}px · ${f.source} · ${f.credit}`)).join("")}</div>`);
    }
    const html = `<!doctype html><html><body style="margin:0;padding:20px;background:#0A0D0A;width:1040px">${rows.join("")}</body></html>`;
    await mkdir("samples", { recursive: true });
    await writeFile("samples/photos.jpg", Buffer.from(await renderPng(env, html, 370 * players.length + 40)));
    await writeFile("samples/photos.json", JSON.stringify(report, null, 2));
    console.log(JSON.stringify(report, null, 2));
  },
  // Samples of the two long player videos (quiz with 3 rounds, player comparison) with real data and photos.
  "video-sample": async () => {
    const { quizRoundsData, compareData } = await import("./live/players");
    const { quizRoundsVideo, compareVideo } = await import("./graphics/players");
    const { playerPhotoCredit, brandLogo } = await import("./graphics/assets");
    const { crests } = await import("./pipeline");
    const { recordVideo, HOOK_SKIP } = await import("./graphics/video");
    const { renderPng } = await import("./graphics/render");
    const { musicWav, hashSeed } = await import("./graphics/music");
    const { mkdir, writeFile } = await import("node:fs/promises");
    await mkdir("samples", { recursive: true });
    const logo = await brandLogo(env);
    const report: Record<string, unknown> = {};
    const out = async (name: string, v: { html: string; seconds: number; fps?: number }, still: string) => {
      const secs = Math.round(v.seconds);
      await writeFile(`samples/${name}.mp4`, await recordVideo(v.html, secs, v.fps ?? 30, 1080, 1920, { skip: HOOK_SKIP, music: musicWav(secs, hashSeed(name), "normal", "a") }));
      await writeFile(`samples/${name}.jpg`, Buffer.from(await renderPng(env, still)));
    };
    const q = await quizRoundsData(env, { mark: false, league: arg || undefined });
    if (q) {
      const a = { logo, crests: await crests(env, q.rounds.map((r) => r.team)), photos: await Promise.all(q.rounds.map((r) => playerPhotoCredit(env, r.player, r.team.name))) };
      report.quiz = q.rounds.map((r, i) => ({ name: r.player.name, team: r.team.name, credit: a.photos[i]?.credit }));
      await out("quiz", quizRoundsVideo(q, a), quizRoundsVideo(q, a, true).html);
    }
    const c = await compareData(env, { mark: false });
    if (c) {
      const a = { logo, crests: await crests(env, [c.a.team, c.b.team]), photos: [await playerPhotoCredit(env, c.a.player, c.a.team.name), await playerPhotoCredit(env, c.b.player, c.b.team.name)] };
      report.compare = { a: c.a, b: c.b, credits: a.photos.map((p) => p?.credit) };
      await out("compare", compareVideo(c, a), compareVideo(c, a, true).html);
    }
    await writeFile("samples/videos.json", JSON.stringify(report, null, 2));
    console.log(JSON.stringify(report, null, 2));
  },
  // The latest news posts rendered again with the current design (picture sheet + one video), into samples/.
  "news-sample": async () => {
    const { buildHtml, buildVideo } = await import("./pipeline");
    const { renderPng } = await import("./graphics/render");
    const { recordVideo, HOOK_SKIP } = await import("./graphics/video");
    const { mkdir, writeFile } = await import("node:fs/promises");
    await mkdir("samples", { recursive: true });
    const { results } = await env.DB.prepare("SELECT key, data FROM posts WHERE kind = 'news' ORDER BY id DESC LIMIT 6").all<{ key: string; data: string }>();
    const cells: string[] = [];
    for (const r of results) {
      const d = JSON.parse(r.data);
      const png = Buffer.from(await renderPng(env, await buildHtml(env, "news", d, true, r.key)));
      cells.push(`<img src="data:image/png;base64,${png.toString("base64")}" style="width:340px;height:425px">`);
      console.log("news sample:", d.headline, "|", d.player, "|", d.club);
    }
    await writeFile("samples/news.jpg", Buffer.from(await renderPng(env, `<!doctype html><body style="margin:0;background:#000;display:flex;flex-wrap:wrap;gap:6px;width:1080px">${cells.join("")}</body>`, 870)));
    const first = results.find((r) => JSON.parse(r.data).player) ?? results[0];
    if (first) {
      const v = await buildVideo(env, "news", JSON.parse(first.data), true, first.key);
      await writeFile("samples/news.mp4", await recordVideo(v.html, Math.round(v.seconds), v.fps ?? 30, 1080, 1920, { skip: HOOK_SKIP }));
    }
  },
  // FOOTVORA "fan question" sample (~10 s) in FOOTVORA's design, into samples/question.mp4 (+ a frame).
  "question-sample": async () => {
    const { questionVideo } = await import("./graphics/question");
    const { teamByName, brandLogo, backdrop, variantOf } = await import("./graphics/assets");
    const { crests, ALT_THEME } = await import("./pipeline");
    const { footvora } = await import("./graphics/footvora");
    const { applyTheme } = await import("./graphics/templates");
    const { recordVideo, HOOK_SKIP } = await import("./graphics/video");
    const { musicWav, hashSeed } = await import("./graphics/music");
    const { renderPng } = await import("./graphics/render");
    const { mkdir, writeFile } = await import("node:fs/promises");
    await mkdir("samples", { recursive: true });
    const clubName = "Manchester United";
    const club = (await teamByName(env, clubName)) ?? { id: "33", name: clubName, short: "MUN", logo: "https://media.api-sports.io/football/teams/33.png" };
    const a = { logo: await brandLogo(env), crests: await crests(env, [club]), variant: variantOf("q1"), word: "UNITED",
      backdrop: await backdrop(env, "question:mun", { teams: [clubName] }).catch(() => undefined) };
    const v = questionVideo({ question: "What's gone wrong at Man United this season?", club, options: ["The manager", "The signings", "The owners", "The players"] }, a);
    const html = footvora(applyTheme(v.html, ALT_THEME));
    await writeFile("samples/question.mp4", await recordVideo(html, v.seconds, 30, 1080, 1920, { skip: HOOK_SKIP, music: musicWav(v.seconds, hashSeed("q"), "normal", "b") }));
    await writeFile("samples/question.jpg", Buffer.from(await renderPng(env, html.replace("</head>", "<style>*{animation-delay:-60s!important;animation-play-state:paused!important}</style></head>"), 1920)));
  },
  // FOOTVORA's 4 daily videos, made from today's data like the real posts (nothing is posted): samples/ + report.
  "footvora-sample": async () => {
    const { buildVideo, ALT_THEME } = await import("./pipeline");
    const { footvora } = await import("./graphics/footvora");
    const { applyTheme } = await import("./graphics/templates");
    const { recordVideo, HOOK_SKIP } = await import("./graphics/video");
    const { musicWav, hashSeed } = await import("./graphics/music");
    const { mp4Seconds } = await import("./publish/social");
    const { quizRoundsData, compareData } = await import("./live/players");
    const { topicData } = await import("./live/topic");
    const { mkdir, writeFile } = await import("node:fs/promises");
    await mkdir("samples", { recursive: true });
    const report: Record<string, unknown> = {};
    // Is the OpenAI key there and working? (model and answer only, never the key)
    try {
      const { openaiFirstJson } = await import("./ai/gemini");
      report.openaiKeySet = Boolean(process.env.OPENAI_API_KEY);
      report.openai = await openaiFirstJson<{ ok: string }>(env, "Answer with JSON {\"ok\":\"yes\"}.", [{ text: "test" }], { type: "OBJECT", properties: { ok: { type: "STRING" } } });
    } catch (e) { report.openai = { error: String(e).slice(0, 200) }; }
    const make = async (name: string, kind: string, data: unknown) => {
      try {
        const v = await buildVideo(env, kind, data, true, `tt2:${name}`);
        const secs = Math.round(v.seconds);
        const mp4 = await recordVideo(footvora(applyTheme(v.html, ALT_THEME)), secs, v.fps ?? 30, 1080, 1920, { skip: HOOK_SKIP, music: musicWav(secs, hashSeed(name), "normal", "b") });
        await writeFile(`samples/footvora-${name}.mp4`, mp4);
        report[name] = { seconds: mp4Seconds(mp4), overOneMinute: mp4Seconds(mp4) > 60 };
      } catch (e) { report[name] = { error: String(e).slice(0, 300) }; }
    };
    const only = (k: string) => !arg || arg === k; // e.g. "footvora-sample quiz": just that one
    const c = only("comparison") ? await compareData(env, { mark: false, shift: 2 }).catch(() => null) : null;
    if (!only("comparison")) { /* skipped */ } else if (c) await make("comparison", "compare", c); else report.comparison = { error: "no pair found" };
    const t = only("topic") ? await topicData(env, false).catch((e) => { report.topic = { error: String(e) }; return null; }) : null;
    if (t) { await make("topic", "topic", t.data); (report.topic as any).title = t.data.title; }
    const { results: rows } = await env.DB.prepare("SELECT json, home_goals, away_goals FROM matches WHERE status = 'finished' AND kickoff >= ? ORDER BY kickoff").bind(new Date(Date.now() - 30 * 3600e3).toISOString()).all<{ json: string; home_goals: number; away_goals: number }>();
    const items = [];
    for (const r of rows) {
      const m = { ...JSON.parse(r.json), homeGoals: r.home_goals, awayGoals: r.away_goals, status: "finished" };
      const ft = await env.DB.prepare("SELECT data FROM posts WHERE key = ?").bind(`fulltime:${m.id}`).first<{ data: string }>();
      items.push({ match: m, goals: ft ? JSON.parse(ft.data).goals ?? [] : [] });
    }
    const { matchRank } = await import("./clubs-rank");
    items.sort((a, b) => matchRank(env, b.match) - matchRank(env, a.match));
    if (!only("results")) { /* skipped */ } else if (items.length >= 3) await make("results", "results_roundup", { date: new Date().toISOString().slice(0, 10), items: items.slice(0, 14) }); else report.results = { error: "fewer than 3 finished matches" };
    const q = only("quiz") ? await quizRoundsData(env, { mark: false, shift: 3 }).catch(() => null) : null;
    if (!only("quiz")) { /* skipped */ } else if (q) { q.reveal = 1; await make("quiz", "quiz", q); (report as any).quizPlayers = q.rounds.map((r) => r.player.name); } else report.quiz = { error: "no players found" };
    await writeFile("samples/footvora.json", JSON.stringify(report, null, 2));
    console.log(JSON.stringify(report, null, 2));
  },
  "goal3d-sample": async () => {
    // Goal replay Reel sample from a real goal post (post id, default the latest big-match goal).
    const { goal3dHtml, goal3dAudio, goal3dScript, GOAL3D_SECONDS } = await import("./graphics/goal3d");
    const { recordVideo } = await import("./graphics/video");
    const { crests } = await import("./pipeline");
    const { brandLogo } = await import("./graphics/assets");
    const { mkdir, writeFile } = await import("node:fs/promises");
    await mkdir("samples", { recursive: true });
    const row = await env.DB.prepare(arg ? "SELECT data FROM posts WHERE id = ?" : "SELECT data FROM posts WHERE kind = 'goal' AND data LIKE '%assist%' ORDER BY id DESC LIMIT 1").bind(...(arg ? [Number(arg)] : [])).first<{ data: string }>();
    if (!row) throw new Error("no goal post");
    const d = JSON.parse(row.data);
    const c = await crests(env, [d.match.home, d.match.away]);
    const script = goal3dScript(d.event);
    const audio = await goal3dAudio(script, d.event.id ?? "g");
    const mp4 = await recordVideo(goal3dHtml(d.match, d.event, { home: c[d.match.home.id], away: c[d.match.away.id] }, await brandLogo(env)), GOAL3D_SECONDS, 30, 1080, 1920, { music: audio });
    await writeFile("samples/goal3d.mp4", mp4);
    await writeFile("samples/goal3d.json", JSON.stringify({ script, voice: Boolean(process.env.OPENAI_API_KEY), crests: [Boolean(c[d.match.home.id]), Boolean(c[d.match.away.id])] }, null, 2));
    console.log(script);
  },
  "breakdown-sample": async () => {
    // 65-second match breakdown sample from a finished match (post id of its full-time post, default the latest).
    const B = await import("./graphics/breakdown");
    const { recordVideo } = await import("./graphics/video");
    const { crests } = await import("./pipeline");
    const { brandLogo } = await import("./graphics/assets");
    const { mkdir, writeFile } = await import("node:fs/promises");
    await mkdir("samples", { recursive: true });
    const row = await env.DB.prepare(arg ? "SELECT data FROM posts WHERE id = ?" : "SELECT data FROM posts WHERE kind = 'fulltime' AND data LIKE '%rawEvents%' ORDER BY id DESC LIMIT 1").bind(...(arg ? [Number(arg)] : [])).first<{ data: string }>();
    if (!row) throw new Error("no full-time post");
    const m = JSON.parse(row.data).match;
    const events = B.breakdownEvents(m);
    const script = await B.breakdownScript(env, m, events);
    const b = { match: m, events, ...script };
    const c = await crests(env, [m.home, m.away]);
    const [ch, ca] = await Promise.all([B.celebrationCharacter(env, B.KIT.home, "red"), B.celebrationCharacter(env, B.KIT.away, "green")]);
    const audio = await B.breakdownAudio(b, m.id);
    const mp4 = await recordVideo(B.breakdownHtml(b, { home: c[m.home.id], away: c[m.away.id] }, await brandLogo(env), { home: ch, away: ca }), B.breakdownSeconds(), 30, 1080, 1920, { music: audio });
    await writeFile("samples/breakdown.mp4", mp4);
    const report = { script, goals: events.filter((e) => e.kind !== "red" && e.kind !== "yellow").length, cards: events.length, characters: [Boolean(ch), Boolean(ca)] };
    await writeFile("samples/breakdown.json", JSON.stringify(report, null, 2));
    console.log(JSON.stringify(report, null, 2));
  },
  // The database is 1 GB at most. Library images are re-saved small (see platform/shrink.ts) and the files table is
  // rebuilt, which gives the space of every deleted file back. Every row is kept (posts' images unchanged), with its date.
  // A row that cannot be written back is dropped from the image library list, so it is simply fetched again when needed.
  "compact-media": async () => {
    const { shrinkImage, LIBRARY } = await import("./platform/shrink");
    const size = async () => (await env.DB.prepare("SELECT pg_total_relation_size('files')::bigint AS t, pg_database_size(current_database())::bigint AS d").first<{ t: string; d: string }>())!;
    const before = await size();
    const rows = (await env.DB.sql`SELECT key, type, data, created_at FROM files ORDER BY key`) as unknown as { key: string; type: string; data: Buffer; created_at: Date }[];
    let from = 0, to = 0;
    const out: typeof rows = [];
    for (const r of rows) {
      from += r.data.length;
      const s = LIBRARY.test(r.key) ? await shrinkImage(r.data, r.type) : { data: r.data, type: r.type };
      to += s.data.length;
      out.push({ ...r, data: s.data, type: s.type });
    }
    if (out.length !== rows.length || out.some((r) => !r.data.length)) throw new Error("rows do not add up: nothing changed");
    await env.DB.sql`TRUNCATE files`;
    let put = 0;
    for (const r of out) {
      try {
        await env.DB.sql`INSERT INTO files (key, type, data, created_at) VALUES (${r.key}, ${r.type}, ${r.data}, ${r.created_at})`;
        put++;
      } catch (e) {
        console.warn(`${r.key}: not written back (${String(e).slice(0, 120)})`);
      }
    }
    await env.DB.sql`DELETE FROM assets WHERE r2_key IS NOT NULL AND NOT EXISTS (SELECT 1 FROM files f WHERE f.key = assets.r2_key)`;
    const after = await size();
    const mb = (b: number | string) => `${(Number(b) / 1048576).toFixed(0)} MB`;
    const text = `## Media compacted\n\n| | Before | After |\n|---|---|---|\n| Files | ${rows.length} | ${put} |\n| Image bytes | ${mb(from)} | ${mb(to)} |\n| files table | ${mb(before.t)} | ${mb(after.t)} |\n| Database | ${mb(before.d)} | ${mb(after.d)} |\n`;
    console.log(text);
    if (process.env.GITHUB_STEP_SUMMARY) await appendFile(process.env.GITHUB_STEP_SUMMARY, text + "\n");
  },
  "buffer-channels": async () => {
    const text = JSON.stringify(await bufferChannels(env), null, 2);
    console.log(text);
    if (process.env.GITHUB_STEP_SUMMARY) await appendFile(process.env.GITHUB_STEP_SUMMARY, "## Buffer\n\n```json\n" + text + "\n```\n\n");
  },
};

if (!commands[command]) {
  console.log(`usage: npm run job -- ${Object.keys(commands).join(" | ")} [post id]`);
  process.exit(1);
}
try {
  await commands[command]();
} catch (err) {
  console.error(err);
  if (process.env.GITHUB_STEP_SUMMARY) await appendFile(process.env.GITHUB_STEP_SUMMARY, `## ❌ ${command} failed\n\n\`\`\`\n${String(err)}\n\`\`\`\n\n`);
  process.exitCode = 1;
}
await writeSummary(env);
const { closeBrowser } = await import("./graphics/render");
await closeBrowser();
await env.DB.close();
process.exit();
