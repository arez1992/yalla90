"use strict";
var Y90 = (() => {
  var __defProp = Object.defineProperty;
  var __getOwnPropDesc = Object.getOwnPropertyDescriptor;
  var __getOwnPropNames = Object.getOwnPropertyNames;
  var __hasOwnProp = Object.prototype.hasOwnProperty;
  var __esm = (fn, res, err) => function __init() {
    if (err) throw err[0];
    try {
      return fn && (res = (0, fn[__getOwnPropNames(fn)[0]])(fn = 0)), res;
    } catch (e) {
      throw err = [e], e;
    }
  };
  var __export = (target, all) => {
    for (var name in all)
      __defProp(target, name, { get: all[name], enumerable: true });
  };
  var __copyProps = (to, from, except, desc) => {
    if (from && typeof from === "object" || typeof from === "function") {
      for (let key of __getOwnPropNames(from))
        if (!__hasOwnProp.call(to, key) && key !== except)
          __defProp(to, key, { get: () => from[key], enumerable: !(desc = __getOwnPropDesc(from, key)) || desc.enumerable });
    }
    return to;
  };
  var __toCommonJS = (mod) => __copyProps(__defProp({}, "__esModule", { value: true }), mod);

  // dashboard/node-stub.ts
  var no, createRequire;
  var init_node_stub = __esm({
    "dashboard/node-stub.ts"() {
      "use strict";
      no = () => {
        throw new Error("not in the browser");
      };
      createRequire = () => no;
    }
  });

  // dashboard/preview-entry.ts
  var preview_entry_exports = {};
  __export(preview_entry_exports, {
    DEFAULT_THEME: () => DEFAULT_THEME,
    FONTS: () => FONTS,
    FOOTVORA_THEME: () => FOOTVORA_THEME,
    KINDS: () => KINDS,
    hasImage: () => hasImage,
    sample: () => sample
  });

  // src/graphics/brand.ts
  var CLUBS = {
    fcbarcelona: "FC Barcelona",
    realmadrid: "Real Madrid",
    atleticodemadrid: "Atl\xE9tico Madrid",
    manchesterunited: "Manchester United",
    liverpoolfc: "Liverpool FC",
    chelseafc: "Chelsea FC",
    arsenal: "Arsenal",
    mancity: "Manchester City",
    spursofficial: "Tottenham Hotspur",
    fcbayern: "FC Bayern",
    bvb09: "Borussia Dortmund",
    juventus: "Juventus",
    acmilan: "AC Milan",
    inter: "Inter",
    officialsscnapoli: "SSC Napoli",
    psg: "Paris Saint-Germain"
  };
  var SITES = {
    "espn.com": "ESPN",
    "bbc.co.uk": "BBC Sport",
    "bbc.com": "BBC Sport",
    "skysports.com": "Sky Sports",
    "theguardian.com": "The Guardian",
    "goal.com": "GOAL",
    "marca.com": "MARCA",
    "as.com": "AS",
    "mundodeportivo.com": "Mundo Deportivo",
    "sport.es": "SPORT",
    "kicker.de": "kicker",
    "lequipe.fr": "L'\xC9quipe",
    "gazzetta.it": "La Gazzetta dello Sport",
    "football-italia.net": "Football Italia",
    "uefa.com": "UEFA",
    "fifa.com": "FIFA",
    "premierleague.com": "Premier League",
    "laliga.com": "LaLiga",
    "bundesliga.com": "Bundesliga",
    "legaseriea.it": "Serie A",
    "ligue1.com": "Ligue 1",
    "talksport.com": "talkSPORT",
    "independent.co.uk": "The Independent",
    "telegraph.co.uk": "The Telegraph",
    "reuters.com": "Reuters",
    "apnews.com": "AP"
  };
  function sourceLabel(source) {
    const s = String(source ?? "").trim().replace(/\s*\((official )?instagram\)\s*$/i, "");
    const handle = s.match(/^@([a-z0-9._]+)$/i)?.[1]?.toLowerCase();
    if (handle) return CLUBS[handle] ?? handle.replace(/[._]/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
    let host = s.toLowerCase().replace(/^https?:\/\//, "").split("/")[0];
    if (host.includes(".") && !/\s/.test(host)) {
      if (/(^|\.)bbci?\.co\.uk$/.test(host)) return "BBC Sport";
      host = host.replace(/^(www|feeds|rss|api|en|m)\./, "");
      const known = Object.entries(SITES).find(([d5]) => host === d5 || host.endsWith("." + d5));
      if (known) return known[1];
      const name = host.split(".").slice(-2, -1)[0] ?? host;
      return name.length <= 4 ? name.toUpperCase() : name.charAt(0).toUpperCase() + name.slice(1);
    }
    return s;
  }
  function crestFallback(accent = "#FFFFFF") {
    const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><path d="M50 6 88 18v30c0 24-16 38-38 46C28 86 12 72 12 48V18Z" fill="#1C1F22" stroke="${accent}" stroke-width="5"/><path d="M50 22 74 30v18c0 15-10 24-24 30-14-6-24-15-24-30V30Z" fill="none" stroke="${accent}" stroke-opacity=".45" stroke-width="3"/><path d="M50 38l3.5 7.2 7.9 1.1-5.7 5.6 1.3 7.9L50 56.1l-7 3.7 1.3-7.9-5.7-5.6 7.9-1.1Z" fill="${accent}"/></svg>`;
    return `data:image/svg+xml;utf8,${encodeURIComponent(svg)}`;
  }

  // src/graphics/templates.ts
  var clean = (s) => {
    let t2 = String(s ?? "").replace(/&(apos|#0?39|quot|amp|lt|gt);/g, (_, e) => ({ apos: "'", "#39": "'", "#039": "'", quot: '"', amp: "&", lt: "<", gt: ">" })[e] ?? _);
    if (/[ÃÄÅÆÐÑ][\u0080-\u00BF\u0152-\u2122]/.test(t2)) {
      const cp = { "\u20AC": 128, "\u201A": 130, "\u0192": 131, "\u201E": 132, "\u2026": 133, "\u2020": 134, "\u2021": 135, "\u02C6": 136, "\u2030": 137, "\u0160": 138, "\u2039": 139, "\u0152": 140, "\u017D": 142, "\u2018": 145, "\u2019": 146, "\u201C": 147, "\u201D": 148, "\u2022": 149, "\u2013": 150, "\u2014": 151, "\u02DC": 152, "\u2122": 153, "\u0161": 154, "\u203A": 155, "\u0153": 156, "\u017E": 158, "\u0178": 159 };
      const bytes = [...t2].map((c) => cp[c] ?? c.charCodeAt(0));
      if (bytes.every((b) => b < 256)) {
        const u = new TextDecoder("utf-8", { fatal: true });
        try {
          t2 = u.decode(new Uint8Array(bytes));
        } catch {
        }
      }
    }
    return t2;
  };
  var esc = (s) => clean(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
  var CSS = `*{box-sizing:border-box}body{margin:0;width:1080px;height:1350px;overflow:hidden;background:#0A0D0A;color:#fff;font-family:Barlow,sans-serif}
.c{font-family:'Barlow Condensed',sans-serif}.card{position:relative;width:1080px;height:1350px;overflow:hidden}
.bg{position:absolute;inset:0;background:radial-gradient(ellipse 70% 45% at 50% 0%,rgba(124,226,26,.25),transparent 70%),#0A0D0A}
.photo{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;object-position:50% 15%}
.shade{position:absolute;inset:0;background:linear-gradient(180deg,rgba(10,13,10,.6) 0%,rgba(10,13,10,0) 18%,rgba(10,13,10,0) 38%,rgba(10,13,10,.85) 58%,#0A0D0A 72%)}
.content{position:absolute;inset:0;padding:48px 64px 52px;display:flex;flex-direction:column}
.top{display:flex;justify-content:space-between;align-items:center}.top img{width:130px;height:130px;object-fit:contain}
.league{text-align:right}.league .a{font-family:'Barlow Condensed';font-weight:700;font-size:30px;letter-spacing:3px;color:#7CE21A}.league .b{font-weight:600;font-size:24px;color:#d5dccf}
.bar{display:flex;align-items:center;justify-content:space-between;background:rgba(10,13,10,.9);border:2px solid rgba(124,226,26,.7);border-radius:16px;padding:18px 30px}
.team{display:flex;align-items:center;gap:18px;font-family:'Barlow Condensed';font-weight:700;font-size:44px;max-width:360px}
.crest{flex:none;width:92px;height:92px;border-radius:50%;border:3px solid #7CE21A;background:#151A14;display:flex;align-items:center;justify-content:center;font-family:'Barlow Condensed';font-weight:800;font-size:34px;overflow:hidden}
.crest img{width:82%;height:82%;object-fit:contain}
.score{font-family:'Barlow Condensed';font-weight:800;font-size:108px;line-height:1;white-space:nowrap}.score span{color:#7CE21A;padding:0 14px}
.foot{margin-top:28px;display:flex;justify-content:space-between;align-items:center;border-top:2px solid rgba(124,226,26,.5);padding-top:20px}
.foot .l{font-family:'Barlow Condensed';font-weight:800;font-size:34px;letter-spacing:2px}.foot .l span{color:#7CE21A}.foot .r{font-weight:600;font-size:24px;color:#C9D1C4;font-style:italic}
.pill{background:#7CE21A;color:#0A0D0A;font-family:'Barlow Condensed';font-weight:800;font-size:40px;padding:4px 22px;border-radius:8px}
.row{display:grid;grid-template-columns:1fr 150px 1fr;align-items:center;gap:20px;background:rgba(255,255,255,.06);border-radius:12px;padding:16px 28px}
.lg{font-family:'Barlow Condensed';font-weight:700;font-size:30px;letter-spacing:3px;color:#7CE21A;margin-top:10px}`;
  function page(body) {
    return `<!doctype html><html lang="en"><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Barlow+Condensed:ital,wght@0,600;0,700;0,800;1,900&family=Barlow:wght@500;600;700&display=block" rel="stylesheet">
<style>${CSS}</style></head><body><div class="card">${body}</div></body></html>`;
  }
  var top = (a, line1, line2) => `<div class="top"><img src="${a.logo}" alt=""><div class="league"><div class="a">${esc(line1)}</div><div class="b">${esc(line2)}</div></div></div>`;
  var foot = `<div class="foot"><div class="l">YALLA<span>90</span></div><div class="r">Football Never Stops</div></div>`;
  var crest = (a, id, short) => `<div class="crest">${a.crests[id] ? `<img src="${a.crests[id]}" alt="">` : `<img src="${crestFallback()}" alt="${esc(short)}">`}</div>`;
  var scoreBar = (m2, a) => `<div class="bar"><div class="team">${crest(a, m2.home.id, m2.home.short)}${fitName(m2.home.name)}</div><div class="score">${m2.homeGoals}<span>\u2013</span>${m2.awayGoals}</div><div class="team" style="justify-content:flex-end;text-align:right">${fitName(m2.away.name)}${crest(a, m2.away.id, m2.away.short)}</div></div>`;
  var GRAIN = `url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='240' height='240'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='.85' numOctaves='2' stitchTiles='stitch'/><feColorMatrix values='0 0 0 0 1 0 0 0 0 1 0 0 0 0 1 0 0 0 .55 0'/></filter><rect width='100%' height='100%' filter='url(%23n)'/></svg>")`;
  var plainBack = (a) => `<div class="bg"></div>${a.backdrop ? `<img src="${a.backdrop.src}" alt="" style="position:absolute;inset:0;width:100%;height:100%;object-fit:cover;object-position:50% 30%;filter:saturate(1.15) contrast(1.1)">
<div style="position:absolute;inset:0;background:linear-gradient(160deg,rgba(124,226,26,.35),rgba(10,13,10,.2) 55%);mix-blend-mode:color"></div>
<div style="position:absolute;inset:0;background:linear-gradient(180deg,rgba(10,13,10,.55) 0%,rgba(10,13,10,.8) 35%,rgba(10,13,10,.92) 65%,#0A0D0A 100%)"></div>` : ""}
${a.word ? `<div class="c" style="position:absolute;left:-20px;top:${[820, 300, 620, 980, 460][(a.variant ?? 0) % 5]}px;white-space:nowrap;font-weight:900;font-style:italic;font-size:330px;line-height:1;color:transparent;-webkit-text-stroke:3px rgba(124,226,26,.2)">${esc(a.word.toUpperCase())}</div>` : ""}
<div style="position:absolute;inset:0;background:radial-gradient(ellipse at 50% 45%,transparent 55%,rgba(0,0,0,.55) 100%)"></div>
<style>.grain{position:absolute;inset:0;background-image:${GRAIN};opacity:.07;mix-blend-mode:overlay;z-index:4;pointer-events:none}</style><div class="grain"></div>
${a.backdrop ? `<div style="position:absolute;right:64px;bottom:14px;font-size:16px;color:rgba(255,255,255,.5);z-index:5;white-space:nowrap">Photo: ${esc(a.backdrop.credit)}</div>` : ""}`;
  var background = (a) => a.photo ? `<img class="photo" src="${a.photo}" alt=""><div class="shade"></div>${a.photos?.[0] ? `<div style="position:absolute;right:64px;bottom:14px;font-size:16px;color:rgba(255,255,255,.5);z-index:5;white-space:nowrap">Photo: ${esc(a.photos[0].credit)}</div>` : ""}` : plainBack(a);
  var emblemFill = (a, emblem) => a.photo ? "" : `<div style="position:absolute;inset:0;background:repeating-linear-gradient(90deg,rgba(124,226,26,.06) 0 120px,transparent 120px 240px)"></div>
<img src="${emblem ?? a.logo}" alt="" style="position:absolute;left:50%;top:180px;transform:translateX(-50%);width:420px;height:420px;object-fit:contain;filter:drop-shadow(0 0 60px rgba(124,226,26,.35))">
<div style="position:absolute;inset:0;background:linear-gradient(180deg,transparent 42%,#0A0D0A 62%)"></div>`;
  var upper = (s) => esc(s.toUpperCase());
  function goalTemplate(m2, e, a) {
    const label = e.type === "own_goal" ? "OWN GOAL" : e.type === "penalty" ? "PENALTY GOAL" : "GOAL!";
    const size = label === "GOAL!" ? 250 : 150;
    const scorerTeam = e.type === "own_goal" ? e.team === "home" ? m2.away : m2.home : e.team === "home" ? m2.home : m2.away;
    return page(`${background(a)}${emblemFill(a, a.crests[scorerTeam.id])}<div class="content">${top(a, m2.leagueName.toUpperCase(), m2.round ?? "")}
<div style="margin-top:auto">
<div class="c" style="font-style:italic;font-weight:900;font-size:${size}px;line-height:.82;color:#7CE21A;letter-spacing:-3px">${label}</div>
<div class="c" style="margin-top:18px;font-weight:800;font-size:${e.player.name.length > 18 ? 84 : 112}px;line-height:.95">${upper(e.player.name)}</div>
<div style="margin-top:20px;margin-bottom:30px;display:flex;align-items:center;gap:16px"><div class="pill">${e.minute}'</div>${e.assist ? `<div style="font-weight:600;font-size:30px;color:#d5dccf">Assist: ${esc(e.assist.name)}</div>` : ""}</div>
</div>${scoreBar(m2, a)}${foot}</div>`);
  }
  function fulltimeTemplate(m2, goals, potm, a) {
    const list = (side) => goals.filter((g) => g.team === side).map((g) => `<div>${esc(g.player.name)} <span style="color:#7CE21A">${g.minute}'${g.type === "penalty" ? " (P)" : g.type === "own_goal" ? " (OG)" : ""}</span></div>`).join("");
    const winner = m2.homeGoals > m2.awayGoals ? m2.home : m2.awayGoals > m2.homeGoals ? m2.away : null;
    return page(`${background(a)}${emblemFill(a, winner ? a.crests[winner.id] : void 0)}<div class="content">${top(a, m2.leagueName.toUpperCase(), m2.venue ?? "")}
<div style="margin-top:auto"><div style="display:inline-block;background:#7CE21A;color:#0A0D0A;font-family:'Barlow Condensed';font-style:italic;font-weight:900;font-size:92px;line-height:1;padding:8px 34px;border-radius:12px">FULL TIME</div></div>
<div style="margin-top:28px">${scoreBar(m2, a)}</div>
<div style="margin-top:26px;display:grid;grid-template-columns:1fr 1fr;gap:24px;font-size:32px;font-weight:600"><div style="display:flex;flex-direction:column;gap:10px">${list("home")}</div><div style="display:flex;flex-direction:column;gap:10px;text-align:right">${list("away")}</div></div>
${potm ? `<div style="margin-top:22px;display:flex;align-items:center;gap:14px"><div style="font-weight:700;font-size:22px;letter-spacing:3px;color:#7CE21A">PLAYER OF THE MATCH</div><div class="c" style="font-weight:800;font-size:44px">${upper(potm)}</div></div>` : ""}
${foot}</div>`);
  }
  var FIXTURES_IMAGE_MAX = 7;
  function fixturesForImage(matches) {
    const sorted = [...matches].sort((x, y) => x.kickoff.localeCompare(y.kickoff));
    const byLeague = /* @__PURE__ */ new Map();
    for (const m2 of sorted) byLeague.set(m2.leagueName, [...byLeague.get(m2.leagueName) ?? [], m2]);
    const shown = [];
    let lines = 0;
    for (const ms of byLeague.values()) for (let j = 0; j < ms.length; j++) {
      const cost = 1 + (j === 0 ? 1 : 0);
      if (shown.length >= FIXTURES_IMAGE_MAX || lines + cost > 11) break;
      shown.push(ms[j]);
      lines += cost;
    }
    return { shown, more: matches.length - shown.length };
  }
  function fixturesTemplate(dateLabel, matches, tz, a) {
    const { shown, more } = fixturesForImage(matches);
    const byLeague = /* @__PURE__ */ new Map();
    for (const m2 of shown) byLeague.set(m2.leagueName, [...byLeague.get(m2.leagueName) ?? [], m2]);
    const time = (iso) => new Intl.DateTimeFormat("en-GB", { hour: "2-digit", minute: "2-digit", timeZone: tz }).format(new Date(iso));
    const tight = shown.length + byLeague.size + (more ? 1 : 0) > 9;
    const fs = tight ? 36 : 46;
    const rows = [...byLeague].map(([lg, ms]) => `<div class="lg">${upper(lg)}</div>` + ms.map((m2) => `<div class="row"><div class="c" style="font-weight:700;font-size:${fs}px;text-align:right">${esc(m2.home.name)}</div><div class="pill" style="text-align:center;font-size:36px">${time(m2.kickoff)}</div><div class="c" style="font-weight:700;font-size:${fs}px">${esc(m2.away.name)}</div></div>`).join("")).join("") + (more ? `<div class="c" style="margin-top:10px;text-align:center;font-weight:800;font-size:40px;color:#7CE21A">+${more} MORE MATCHES IN THE VIDEO</div>` : "");
    return page(`${plainBack(a)}<div class="content">${top(a, "MATCH DAY", dateLabel)}
<div class="c" style="margin-top:${tight ? 24 : 40}px;font-style:italic;font-weight:900;font-size:${tight ? 88 : 112}px;line-height:1">TODAY'S <span style="color:#7CE21A">MATCHES</span></div>
<div style="margin-top:${tight ? 16 : 28}px;display:flex;flex-direction:column;gap:${tight ? 8 : 12}px">${rows}</div>
<div style="margin-top:auto"></div>${foot}</div>`);
  }
  function standingsTemplate(leagueName, rows, a) {
    const r = rows.slice(0, 10).map((s) => `<div style="display:grid;grid-template-columns:60px 70px 1fr 90px 90px 100px;align-items:center;gap:12px;background:rgba(255,255,255,${s.rank <= 4 ? ".1" : ".05"});border-radius:10px;padding:10px 20px;font-size:34px;font-weight:600">
<div class="c" style="font-weight:800;color:#7CE21A">${s.rank}</div>${crest(a, s.team.id, s.team.short).replace('class="crest"', 'class="crest" style="width:56px;height:56px;font-size:20px;border-width:2px"')}<div class="c" style="font-weight:700;font-size:38px">${esc(s.team.name)}</div><div style="text-align:center">${s.played}</div><div style="text-align:center">${s.goalDiff > 0 ? "+" : ""}${s.goalDiff}</div><div class="c" style="text-align:center;font-weight:800;font-size:40px">${s.points}</div></div>`).join("");
    return page(`${plainBack(a)}<div class="content">${top(a, leagueName.toUpperCase(), "Top 10")}
<div class="c" style="margin-top:30px;font-style:italic;font-weight:900;font-size:104px;line-height:1">LEAGUE <span style="color:#7CE21A">TABLE</span></div>
<div style="margin-top:24px;display:grid;grid-template-columns:60px 70px 1fr 90px 90px 100px;gap:12px;padding:0 20px;font-size:22px;font-weight:700;letter-spacing:2px;color:#C9D1C4"><div>#</div><div></div><div>TEAM</div><div style="text-align:center">P</div><div style="text-align:center">GD</div><div style="text-align:center">PTS</div></div>
<div style="margin-top:10px;display:flex;flex-direction:column;gap:8px">${r}</div><div style="margin-top:auto"></div>${foot}</div>`);
  }
  function leadersTemplate(leagueName, title, rows, a) {
    const [w1, w2] = title.split(" ");
    const r = rows.slice(0, a.photo ? 5 : 8).map((l) => `<div style="display:grid;grid-template-columns:60px 1fr 120px;align-items:center;gap:16px;background:rgba(255,255,255,${l.rank === 1 ? ".12" : ".05"});border-radius:10px;padding:11px 24px">
<div class="c" style="font-weight:800;font-size:40px;color:#7CE21A">${l.rank}</div><div><div class="c" style="font-weight:700;font-size:42px;line-height:1">${esc(l.player.name)}</div><div style="font-size:24px;color:#C9D1C4;margin-top:4px">${esc(l.team.name)}</div></div><div class="c" style="text-align:right;font-weight:800;font-size:56px">${l.value}</div></div>`).join("");
    return page(`${background(a)}<div class="content">${top(a, leagueName.toUpperCase(), "This season")}
<div class="c" style="margin-top:${a.photo ? "auto" : "30px"};font-style:italic;font-weight:900;font-size:104px;line-height:1">${w1} <span style="color:#7CE21A">${w2}</span></div>
<div style="margin-top:24px;display:flex;flex-direction:column;gap:10px">${r}</div>${a.photo ? "" : '<div style="margin-top:auto"></div>'}${foot}</div>`);
  }
  var TIER_TOP = { OFFICIAL: "OFFICIAL", BREAKING: "BREAKING NEWS", NEWS: "FOOTBALL NEWS" };
  var TIER_PILL = { OFFICIAL: "\u2713 OFFICIAL", BREAKING: "BREAKING", NEWS: "NEWS" };
  var TIER_CLASS = { OFFICIAL: "t-off", BREAKING: "t-brk", NEWS: "t-news" };
  var TIER_CSS = `.pill.t-brk{background:#E10600!important;color:#fff!important}
.pill.t-news{background:#fff!important;color:#0A0D0A!important}
.pill.t-off,.pill.t-brk{font-size:54px!important;padding:6px 30px!important;letter-spacing:2px}
body:has(.pill.t-brk) .league .a{color:#FF2A22!important}body:has(.pill.t-news) .league .a{color:#fff!important}`;
  var TIER_CSS_VIDEO = `${TIER_CSS}
.pill.t-brk{animation-name:pop,pulse;animation-duration:.45s,1.6s;animation-iteration-count:1,infinite;animation-fill-mode:both}
@keyframes pulse{0%{box-shadow:0 0 0 0 rgba(225,6,0,.7)}70%{box-shadow:0 0 0 26px rgba(225,6,0,0)}100%{box-shadow:0 0 0 0 rgba(225,6,0,0)}}`;
  function newsTemplate(headline, source, a, emblem, tier = "NEWS") {
    return page(`<style>${TIER_CSS}</style>${background(a)}${emblemFill(a, emblem)}<div class="content">${top(a, TIER_TOP[tier], `SOURCE: ${sourceLabel(source)}`)}
<div style="margin-top:auto"><div class="pill ${TIER_CLASS[tier]}" style="display:inline-block;font-size:34px">${TIER_PILL[tier]}</div>
<div class="c" style="margin-top:24px;margin-bottom:36px;font-weight:800;font-size:${headline.length > 40 ? 88 : 110}px;line-height:.98">${upper(headline)}</div></div>${foot}</div>`);
  }
  function lineupsTemplate(m2, lineups, tz, a) {
    const time = new Intl.DateTimeFormat("en-GB", { hour: "2-digit", minute: "2-digit", timeZone: tz }).format(new Date(m2.kickoff));
    const col = (l) => `<div style="display:flex;flex-direction:column;gap:8px">
<div style="display:flex;align-items:center;gap:14px">${crest(a, l.team.id, l.team.short).replace('class="crest"', 'class="crest" style="width:72px;height:72px;font-size:24px"')}<div><div class="c" style="font-weight:800;font-size:38px;line-height:1">${esc(l.team.name)}</div><div style="color:#7CE21A;font-weight:700;font-size:24px">${esc(l.formation ?? "")}</div></div></div>
${l.players.map((p) => `<div style="display:flex;gap:12px;align-items:center;background:rgba(255,255,255,.06);border-radius:8px;padding:6px 12px;font-size:28px;font-weight:600"><span class="c" style="color:#7CE21A;font-weight:800;width:40px">${esc(p.number ?? "")}</span>${esc(p.name)}</div>`).join("")}
${l.coach ? `<div style="font-size:22px;color:#C9D1C4;margin-top:4px">Coach: ${esc(l.coach)}</div>` : ""}</div>`;
    return page(`${plainBack(a)}<div class="content">${top(a, m2.leagueName.toUpperCase(), time)}
<div class="c" style="margin-top:24px;font-style:italic;font-weight:900;font-size:96px;line-height:1">STARTING <span style="color:#7CE21A">LINEUPS</span></div>
<div style="margin-top:22px;display:grid;grid-template-columns:1fr 1fr;gap:28px">${lineups.slice(0, 2).map(col).join("")}</div>
<div style="margin-top:auto"></div>${foot}</div>`);
  }
  var DEFAULT_THEME = {
    accent: "#7CE21A",
    accent2: "#1E7A3C",
    bg: "#0A0D0A",
    text: "#FFFFFF",
    muted: "#C9D1C4",
    heading: "Barlow Condensed",
    body: "Barlow",
    background: "glow",
    tagline: "Football Never Stops",
    radius: 16
  };
  var FONTS = {
    "Barlow Condensed": ":ital,wght@0,600;0,700;0,800;1,900",
    "Oswald": ":wght@500;600;700",
    "Bebas Neue": "",
    "Anton": "",
    "Teko": ":wght@500;600;700",
    "Russo One": "",
    "Archivo Black": "",
    "Saira Condensed": ":wght@600;700;800;900",
    "Big Shoulders Display": ":wght@700;800;900",
    "Barlow": ":wght@500;600;700",
    "Inter": ":wght@500;600;700",
    "Roboto Condensed": ":wght@500;700",
    "Cairo": ":wght@600;700"
  };
  var hex = (c, fallback) => /^#[0-9a-f]{6}$/i.test(c ?? "") ? c : fallback;
  var rgb = (c) => [1, 3, 5].map((i) => parseInt(c.slice(i, i + 2), 16)).join(",");
  var fontName = (f, fallback) => typeof f === "string" && /^[A-Za-z0-9 ]{2,40}$/.test(f) ? f : fallback;
  function normalTheme(raw) {
    const t2 = { ...DEFAULT_THEME, ...raw && typeof raw === "object" ? raw : {} };
    return {
      accent: hex(t2.accent, DEFAULT_THEME.accent),
      accent2: hex(t2.accent2, DEFAULT_THEME.accent2),
      bg: hex(t2.bg, DEFAULT_THEME.bg),
      text: hex(t2.text, DEFAULT_THEME.text),
      muted: hex(t2.muted, DEFAULT_THEME.muted),
      heading: fontName(t2.heading, DEFAULT_THEME.heading),
      body: fontName(t2.body, DEFAULT_THEME.body),
      background: ["glow", "stripes", "diagonal", "solid", "duotone", "grid"].includes(t2.background) ? t2.background : "glow",
      tagline: String(t2.tagline ?? "").slice(0, 40),
      radius: Math.max(0, Math.min(40, Number(t2.radius) || 0))
    };
  }
  function applyTheme(html, raw) {
    const t2 = normalTheme(raw);
    const a = rgb(t2.accent), b = rgb(t2.bg), a2 = rgb(t2.accent2);
    const fam = (f) => `family=${f.replace(/ /g, "+")}${FONTS[f] ?? ""}`;
    const link = `<link href="https://fonts.googleapis.com/css2?${fam(t2.heading)}${t2.body !== t2.heading ? "&" + fam(t2.body) : ""}&display=block" rel="stylesheet">`;
    const bgCss = {
      glow: `radial-gradient(ellipse 70% 45% at 50% 0%,rgba(${a},.25),transparent 70%),${t2.bg}`,
      stripes: `repeating-linear-gradient(90deg,rgba(${a},.07) 0 120px,transparent 120px 240px),${t2.bg}`,
      diagonal: `repeating-linear-gradient(135deg,rgba(${a},.08) 0 60px,transparent 60px 140px),${t2.bg}`,
      solid: t2.bg,
      duotone: `linear-gradient(160deg,rgba(${a2},1) 0%,${t2.bg} 55%)`,
      grid: `linear-gradient(rgba(${a},.08) 2px,transparent 2px) 0 0/90px 90px,linear-gradient(90deg,rgba(${a},.08) 2px,transparent 2px) 0 0/90px 90px,${t2.bg}`
    }[t2.background];
    const extra = `<style>${html.includes("<body data-video") ? "" : `.bg{background:${bgCss}!important}`}.bar{border-radius:${t2.radius}px}.row,.pill{border-radius:${Math.round(t2.radius * 0.7)}px}</style></head>`;
    return html.replace(/<link href="https:\/\/fonts\.googleapis\.com[^>]+>/, link).replace(/#7CE21A/gi, t2.accent).replace(/124,226,26/g, a).replace(/#0A0D0A/gi, t2.bg).replace(/10,13,10/g, b).replace(/#d5dccf|#C9D1C4/gi, t2.muted).replace(/color:#fff\b/g, `color:${t2.text}`).replace(/'Barlow Condensed'/g, `'${t2.heading}'`).replace(/font-family:Barlow,sans-serif/, `font-family:'${t2.body}',sans-serif`).replace("Football Never Stops", esc(t2.tagline)).replace("</head>", extra);
  }
  function applyEdits(html, raw, key) {
    const edits = raw?.edits?.[key];
    if (!edits || typeof edits !== "object") return html;
    const num = (v, lo, hi, d5) => {
      const n = Number(v);
      return Number.isFinite(n) ? Math.max(lo, Math.min(hi, n)) : d5;
    };
    const css = Object.entries(edits).flatMap(([sel, e]) => {
      if (!/^[\w\s.#>:()\-\[\]="',]{1,240}$/.test(sel) || !e || typeof e !== "object") return [];
      const x = num(e.x, -1500, 1500, 0), y = num(e.y, -2e3, 2e3, 0), s = num(e.s, 0.2, 4, 1);
      const rules = [x || y ? `translate:${x}px ${y}px!important` : "", s !== 1 ? `scale:${s}!important` : "", e.h ? "visibility:hidden!important" : ""].filter(Boolean);
      return rules.length ? [`${sel}{${rules.join(";")}}`] : [];
    }).join("\n");
    if (!css) return html;
    const i = html.lastIndexOf("</body>");
    const tag = `<style data-edits>
${css}
</style>`;
    return i < 0 ? html + tag : html.slice(0, i) + tag + html.slice(i);
  }
  function fitName(name) {
    const w = Math.max(...clean(name).split(/\s+/).map((x) => x.length));
    const k = w > 11 ? 0.62 : clean(name).length > 12 || w > 8 ? 0.8 : 1;
    return `<span style="min-width:0;overflow-wrap:anywhere;line-height:1.05${k < 1 ? `;font-size:${k}em` : ""}">${esc(name)}</span>`;
  }
  var VOTE_ICON = {
    like: `<svg viewBox="0 0 64 64" width="78" height="78"><circle cx="32" cy="32" r="32" fill="#1877F2"/><path d="M18 30h7v18h-7zM28 48V30l7-13c3 0 5 2 4 6l-2 6h10c3 0 4 3 3 5l-4 11c-1 2-2 3-4 3z" fill="#fff"/></svg>`,
    love: `<svg viewBox="0 0 64 64" width="78" height="78"><circle cx="32" cy="32" r="32" fill="#F33E58"/><path d="M32 47S16 38 16 27c0-5 4-9 9-9 3 0 5 2 7 4 2-2 4-4 7-4 5 0 9 4 9 9 0 11-16 20-16 20z" fill="#fff"/></svg>`,
    wow: `<svg viewBox="0 0 64 64" width="78" height="78"><circle cx="32" cy="32" r="32" fill="#FFC93C"/><ellipse cx="23" cy="25" rx="4" ry="6" fill="#4b2a0a"/><ellipse cx="41" cy="25" rx="4" ry="6" fill="#4b2a0a"/><ellipse cx="32" cy="45" rx="7" ry="9" fill="#4b2a0a"/></svg>`
  };
  function pollTemplate(m2, tz, a) {
    const when = new Date(m2.kickoff);
    const time = new Intl.DateTimeFormat("en-GB", { hour: "2-digit", minute: "2-digit", timeZone: tz }).format(when);
    const day = new Intl.DateTimeFormat("en-GB", { weekday: "long", day: "numeric", month: "short", timeZone: tz }).format(when);
    const big = (t2) => `<div style="width:340px;height:340px;display:flex;align-items:center;justify-content:center;background:radial-gradient(circle,rgba(124,226,26,.28),rgba(124,226,26,0) 68%)">
${a.crests[t2.id] ? `<img src="${a.crests[t2.id]}" alt="" style="width:290px;height:290px;object-fit:contain;filter:drop-shadow(0 14px 24px rgba(0,0,0,.6))">` : `<img src="${crestFallback()}" alt="${esc(t2.short)}" style="width:240px;height:240px">`}</div>`;
    const opt = (icon, key, label) => `<div style="flex:1;display:flex;flex-direction:column;align-items:center;gap:12px;background:rgba(14,18,13,.9);border:2px solid rgba(124,226,26,.45);border-radius:22px;padding:22px 12px 20px">
${icon}<div class="c" style="font-weight:800;font-size:64px;line-height:1;color:#7CE21A">${key}</div><div class="c" style="font-weight:700;font-size:${label.length > 14 ? 28 : 34}px;line-height:1.05;text-align:center;text-transform:uppercase;max-width:280px">${esc(label)}</div></div>`;
    return page(`${plainBack(a)}<div class="content">${top(a, m2.leagueName.toUpperCase(), m2.round ?? "")}
<div style="text-align:center;margin-top:18px"><div class="c" style="font-style:italic;font-weight:900;font-size:120px;line-height:.9;letter-spacing:-2px">YOUR <span style="color:#7CE21A">PREDICTION?</span></div></div>
<div style="display:flex;align-items:center;justify-content:space-between;margin-top:46px">${big(m2.home)}<div class="c" style="font-style:italic;font-weight:900;font-size:96px;color:#7CE21A">VS</div>${big(m2.away)}</div>
<div style="display:flex;justify-content:space-between;margin-top:22px;gap:20px"><div class="c" style="width:400px;text-align:center;font-weight:800;font-size:${fitSize(m2.home.name)}px;line-height:1">${esc(m2.home.name.toUpperCase())}</div><div class="c" style="width:400px;text-align:center;font-weight:800;font-size:${fitSize(m2.away.name)}px;line-height:1">${esc(m2.away.name.toUpperCase())}</div></div>
<div style="text-align:center;margin-top:24px"><span class="pill" style="font-size:46px">${esc(time)}</span><span style="margin-left:18px;font-weight:700;font-size:30px;color:#C9D1C4">${esc(day)}</span></div>
<div style="display:flex;gap:22px;margin-top:auto">${opt(VOTE_ICON.like, "1", `${m2.home.short || m2.home.name} win`)}${opt(VOTE_ICON.love, "X", "Draw")}${opt(VOTE_ICON.wow, "2", `${m2.away.short || m2.away.name} win`)}</div>
<div class="c" style="text-align:center;margin-top:22px;font-weight:800;font-size:44px;letter-spacing:1px">REACT TO VOTE <span style="color:#7CE21A">\xB7</span> COMMENT YOUR EXACT SCORE</div>
${foot}</div>`);
  }
  var fitSize = (name) => name.length > 18 ? 40 : name.length > 12 ? 50 : 60;

  // src/graphics/videos.ts
  var clean2 = (s) => {
    let t2 = String(s ?? "").replace(/&(apos|#0?39|quot|amp|lt|gt);/g, (_, e) => ({ apos: "'", "#39": "'", "#039": "'", quot: '"', amp: "&", lt: "<", gt: ">" })[e] ?? _);
    if (/[ÃÄÅÆÐÑ][\u0080-\u00BF\u0152-\u2122]/.test(t2)) {
      const cp = { "\u20AC": 128, "\u201A": 130, "\u0192": 131, "\u201E": 132, "\u2026": 133, "\u2020": 134, "\u2021": 135, "\u02C6": 136, "\u2030": 137, "\u0160": 138, "\u2039": 139, "\u0152": 140, "\u017D": 142, "\u2018": 145, "\u2019": 146, "\u201C": 147, "\u201D": 148, "\u2022": 149, "\u2013": 150, "\u2014": 151, "\u02DC": 152, "\u2122": 153, "\u0161": 154, "\u203A": 155, "\u0153": 156, "\u017E": 158, "\u0178": 159 };
      const bytes = [...t2].map((c) => cp[c] ?? c.charCodeAt(0));
      if (bytes.every((b) => b < 256)) {
        const u = new TextDecoder("utf-8", { fatal: true });
        try {
          t2 = u.decode(new Uint8Array(bytes));
        } catch {
        }
      }
    }
    return t2;
  };
  var esc2 = (s) => clean2(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
  var up = (s) => esc2(String(s ?? "").toUpperCase());
  var d = (s) => `animation-delay:${s.toFixed(2)}s`;
  var CSS2 = `*{box-sizing:border-box;margin:0}
body{width:1080px;height:1920px;overflow:hidden;background:#0A0D0A;color:#fff;font-family:Barlow,sans-serif}
.c{font-family:'Barlow Condensed',sans-serif}
.bg{position:absolute;inset:-200px;background:repeating-linear-gradient(115deg,rgba(124,226,26,.07) 0 90px,transparent 90px 200px);animation:drift 14s linear both}
.glow{position:absolute;left:50%;top:420px;width:1600px;height:1200px;margin:-600px 0 0 -800px;border-radius:50%;background:radial-gradient(ellipse,rgba(124,226,26,.28),transparent 62%);animation:fadeIn 1s .5s both}
.wipe{position:absolute;inset:0;background:#7CE21A;z-index:50;transform-origin:left;animation:wipe .9s cubic-bezier(.7,0,.3,1) both}
.top{position:absolute;top:70px;left:70px;right:70px;display:flex;justify-content:space-between;align-items:center;animation:down .6s .6s both}
.top img{width:140px;height:140px;object-fit:contain}
.league{text-align:right}.league .a{font-family:'Barlow Condensed';font-weight:800;font-size:38px;letter-spacing:4px;color:#7CE21A}.league .b{font-weight:600;font-size:30px;color:#d5dccf}
.title{position:absolute;left:70px;right:70px;top:270px;font-family:'Barlow Condensed';font-style:italic;font-weight:900;font-size:150px;line-height:.9;animation:slam .6s .8s cubic-bezier(.2,1.5,.4,1) both}
.title span{color:#7CE21A}
.foot{position:absolute;left:70px;right:70px;bottom:70px;display:flex;justify-content:space-between;align-items:center;border-top:3px solid rgba(124,226,26,.5);padding-top:24px;animation:fadeUp .5s 1s both}
.foot .l{font-family:'Barlow Condensed';font-weight:800;font-size:46px;letter-spacing:3px}.foot .l span{color:#7CE21A}.foot .r{font-weight:600;font-size:30px;color:#C9D1C4;font-style:italic}
.pill{background:#7CE21A;color:#0A0D0A;font-family:'Barlow Condensed';font-weight:800;font-size:44px;padding:4px 22px;border-radius:10px;display:inline-block}
.crest{flex:none;width:84px;height:84px;border-radius:50%;border:3px solid #7CE21A;background:#151A14;display:flex;align-items:center;justify-content:center;font-family:'Barlow Condensed';font-weight:800;font-size:30px;overflow:hidden}
.crest img{width:82%;height:82%;object-fit:contain;filter:drop-shadow(0 4px 10px rgba(0,0,0,.45))}
.in{animation:fadeUp .5s both}.inR{animation:slideR .5s cubic-bezier(.2,1,.3,1) both}.pop{animation:pop .45s cubic-bezier(.2,1.6,.4,1) both}
@keyframes wipe{0%{transform:scaleX(0)}45%{transform:scaleX(1);transform-origin:left}55%{transform:scaleX(1);transform-origin:right}100%{transform:scaleX(0);transform-origin:right}}
@keyframes slam{0%{transform:scale(2.6);opacity:0}100%{transform:none;opacity:1}}
@keyframes fadeUp{0%{transform:translateY(50px);opacity:0}100%{transform:none;opacity:1}}
@keyframes slideR{0%{transform:translateX(-120px);opacity:0}100%{transform:none;opacity:1}}
@keyframes pop{0%{transform:scale(0);opacity:0}100%{transform:none;opacity:1}}
@keyframes down{0%{transform:translateY(-60px);opacity:0}100%{transform:none;opacity:1}}
@keyframes drift{0%{transform:translateX(0)}100%{transform:translateX(260px)}}
@keyframes fadeIn{0%{opacity:0}100%{opacity:1}}
@keyframes zoom{0%{transform:scale(1.15)}100%{transform:scale(1)}}`;
  var PATTERNS = [
    "repeating-linear-gradient(115deg,rgba(124,226,26,.07) 0 90px,transparent 90px 200px)",
    "repeating-linear-gradient(45deg,rgba(124,226,26,.07) 0 50px,transparent 50px 130px)",
    "linear-gradient(rgba(124,226,26,.07) 2px,transparent 2px) 0 0/90px 90px,linear-gradient(90deg,rgba(124,226,26,.07) 2px,transparent 2px) 0 0/90px 90px",
    "repeating-radial-gradient(circle at 50% 30%,rgba(124,226,26,.08) 0 3px,transparent 3px 70px)",
    "repeating-linear-gradient(90deg,rgba(124,226,26,.06) 0 120px,transparent 120px 240px)"
  ];
  var GRAIN2 = `url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='240' height='240'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='.85' numOctaves='2' stitchTiles='stitch'/><feColorMatrix values='0 0 0 0 1 0 0 0 0 1 0 0 0 0 1 0 0 0 .55 0'/></filter><rect width='100%' height='100%' filter='url(%23n)'/></svg>")`;
  function backLayer(a) {
    const v = a.variant ?? 0;
    const parts = Array.from({ length: 26 }, (_, i) => {
      const x = (i * 37 + v * 13) % 100, size = 4 + i * 7 % 9, dur = 7 + i % 5 * 1.5, delay = -(i * 1.3 % dur);
      return `<i style="left:${x}%;width:${size}px;height:${size}px;animation-duration:${dur}s;animation-delay:${delay.toFixed(1)}s;opacity:${(0.25 + i % 4 * 0.15).toFixed(2)}"></i>`;
    }).join("");
    const word = a.word ? `<div class="bigword c">${esc2(a.word.toUpperCase())}</div>` : "";
    const photo = a.backdrop ? `<img class="bgph" src="${a.backdrop.src}" alt=""><div class="grade"></div><div class="bgsh"></div>` : `<div class="orb o1"></div><div class="orb o2"></div>`;
    return `<style>.bg{background:${PATTERNS[v % PATTERNS.length]}}
.bgph{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;object-position:50% 25%;filter:saturate(1.15) contrast(1.1);animation:zoom 14s linear both,fadeIn 1.2s .6s both}
.grade{position:absolute;inset:0;background:linear-gradient(160deg,rgba(124,226,26,.35),rgba(10,13,10,.2) 55%);mix-blend-mode:color;animation:fadeIn 1.2s .6s both}
.bgsh{position:absolute;inset:0;background:linear-gradient(180deg,rgba(10,13,10,.45) 0%,rgba(10,13,10,.62) 30%,rgba(10,13,10,.88) 62%,#0A0D0A 100%)}
.orb{position:absolute;border-radius:50%;filter:blur(90px);opacity:.55}
.o1{width:820px;height:820px;left:-260px;top:120px;background:rgba(124,226,26,.55);animation:orb1 14s ease-in-out infinite alternate}
.o2{width:700px;height:700px;right:-240px;top:1000px;background:rgba(124,226,26,.32);animation:orb2 12s ease-in-out infinite alternate}
.bigword{position:absolute;left:0;top:${[1180, 260, 980, 1420, 640][v % 5]}px;white-space:nowrap;font-weight:900;font-style:italic;font-size:420px;line-height:1;color:transparent;-webkit-text-stroke:3px rgba(124,226,26,.22);animation:wordDrift 14s linear both}
.parts i{position:absolute;bottom:-30px;border-radius:50%;background:#7CE21A;box-shadow:0 0 12px rgba(124,226,26,.9);animation-name:floatUp;animation-timing-function:linear;animation-iteration-count:infinite}
.sweep{position:absolute;top:-20%;left:-60%;width:40%;height:140%;background:linear-gradient(90deg,transparent,rgba(255,255,255,.13),transparent);transform:skewX(-20deg);animation:sweep 1.3s 1.1s ease-in-out both,sweep2 1.6s 5.5s ease-in-out both;z-index:4;pointer-events:none}
.vig{position:absolute;inset:0;background:radial-gradient(ellipse at 50% 45%,transparent 55%,rgba(0,0,0,.55) 100%);pointer-events:none}
.grain{position:absolute;inset:0;background-image:${GRAIN2};opacity:.07;mix-blend-mode:overlay;z-index:4;pointer-events:none}
.credit{position:absolute;right:70px;bottom:28px;font-size:18px;color:rgba(255,255,255,.55);z-index:5;max-width:900px;text-align:right;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
@keyframes orb1{0%{transform:translate(0,0)}100%{transform:translate(240px,180px)}}
@keyframes orb2{0%{transform:translate(0,0)}100%{transform:translate(-220px,-260px)}}
@keyframes wordDrift{0%{transform:translateX(5%)}100%{transform:translateX(-35%)}}
@keyframes floatUp{0%{transform:translateY(0)}100%{transform:translateY(-2000px)}}
@keyframes sweep{0%{left:-60%}100%{left:130%}}
@keyframes sweep2{0%{left:-60%}100%{left:130%}}
@keyframes zoom{0%{transform:scale(1.15)}100%{transform:scale(1)}}
@keyframes fadeIn{0%{opacity:0}100%{opacity:1}}</style>
${photo}${word}<div class="parts">${parts}</div><div class="vig"></div><div class="grain"></div><div class="sweep"></div>${a.backdrop ? `<div class="credit">Photo: ${esc2(a.backdrop.credit)}</div>` : ""}`;
  }
  function page2(a, top1, top2, body, css = "", seconds = 10) {
    return {
      seconds,
      html: `<!doctype html><html><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Barlow+Condensed:ital,wght@0,700;0,800;1,900&family=Barlow:wght@600;700&display=block" rel="stylesheet">
<style>${CSS2}${css}</style></head><body data-video>
<div class="bg"></div>${backLayer(a)}<div class="glow"></div>
<div class="top"><img src="${a.logo}" alt=""><div class="league"><div class="a">${up(top1)}</div><div class="b">${esc2(top2)}</div></div></div>
${body}
<div class="foot"><div class="l">YALLA<span>90</span></div><div class="r">Football Never Stops</div></div>
<div class="wipe"></div></body></html>`
    };
  }
  var crest2 = (a, t2, style = "") => `<div class="crest" style="${style}">${a.crests[t2.id] ? `<img src="${a.crests[t2.id]}" alt="">` : `<img src="${crestFallback()}" alt="${esc2(t2.short)}">`}</div>`;
  function fixturesVideo(dateLabel, matches, tz, a) {
    const time = (iso) => new Intl.DateTimeFormat("en-GB", { hour: "2-digit", minute: "2-digit", timeZone: tz }).format(new Date(iso));
    const sorted = [...matches].sort((x, y) => x.kickoff.localeCompare(y.kickoff));
    const byLeague = /* @__PURE__ */ new Map();
    for (const m2 of sorted) byLeague.set(m2.leagueName, [...byLeague.get(m2.leagueName) ?? [], m2]);
    const ROOM = 960, HEAD = 58, GAP = 12;
    const rowH = (m2) => (Math.max(m2.home.name.length, m2.away.name.length) > 15 ? 122 : 92) + GAP;
    const pages = [];
    let cur = [], used = 0;
    const flush = () => {
      if (cur.length) pages.push(cur);
      cur = [];
      used = 0;
    };
    for (const [lg, ms] of byLeague) {
      for (let j = 0; j < ms.length; j++) {
        const needHead = j === 0 || cur.length === 0;
        const h = rowH(ms[j]) + (needHead ? HEAD : 0);
        if (used + h > ROOM && cur.length) flush();
        if (j === 0 || cur.length === 0) {
          cur.push({ head: j === 0 ? lg : `${lg} (cont.)` });
          used += HEAD;
        }
        cur.push({ m: ms[j] });
        used += rowH(ms[j]);
      }
    }
    flush();
    const PER = Math.max(5.5, Math.min(8, 3.5 + 0.45 * Math.max(...pages.map((pg) => pg.filter((l) => l.m).length))));
    const START = 1.3;
    const body = pages.map((pg, pi) => {
      const t0 = START + pi * PER, t1 = pi === pages.length - 1 ? 999 : t0 + PER;
      let k = 0;
      const lines = pg.map((l) => {
        const delay = d(t0 + 0.15 + k++ * 0.12);
        if (l.head) return `<div class="lg in" style="${delay}">${up(l.head)}</div>`;
        const m2 = l.m;
        return `<div class="row inR" style="${delay}"><div class="t r">${esc2(m2.home.name)}${crest2(a, m2.home, "width:76px;height:76px")}</div><div class="pill">${time(m2.kickoff)}</div><div class="t">${crest2(a, m2.away, "width:76px;height:76px")}${esc2(m2.away.name)}</div></div>`;
      }).join("");
      const counter = pages.length > 1 ? `<div class="pg">${pi + 1}/${pages.length}</div>` : "";
      return `<div class="list" style="${pi === pages.length - 1 ? `animation:sceneIn .5s ${t0.toFixed(2)}s both` : `animation:sceneIn .5s ${t0.toFixed(2)}s both,sceneOut .45s ${(t1 - 0.45).toFixed(2)}s forwards`}">${counter}${lines}</div>`;
    }).join("");
    const seconds = Math.min(90, START + pages.length * PER + 2);
    return page2(
      a,
      "MATCH DAY",
      `${dateLabel} \xB7 ${sorted.length} matches`,
      `<div class="title">TODAY'S<br><span>MATCHES</span></div>${body}`,
      `.list{position:absolute;left:60px;right:60px;top:600px;display:flex;flex-direction:column;gap:${GAP}px}
.pg{position:absolute;right:0;top:-62px;font-family:'Barlow Condensed';font-weight:800;font-size:40px;color:#7CE21A}
.lg{font-family:'Barlow Condensed';font-weight:700;font-size:32px;letter-spacing:4px;color:#7CE21A;height:46px;line-height:46px}
.row{display:grid;grid-template-columns:1fr 160px 1fr;align-items:center;gap:16px;background:rgba(255,255,255,.07);border-radius:14px;padding:14px 20px;min-height:64px}
.row .pill{text-align:center;font-size:38px}.t{display:flex;align-items:center;gap:14px;font-family:'Barlow Condensed';font-weight:700;font-size:44px;line-height:1}.t.r{justify-content:flex-end;text-align:right}
.t .crest img{width:82%;height:82%}
@keyframes sceneIn{0%{opacity:0;transform:translateX(80px)}100%{opacity:1;transform:none}}
@keyframes sceneOut{0%{opacity:1;transform:none}100%{opacity:0;transform:translateX(-80px)}}`,
      seconds
    );
  }
  function fulltimeVideo(m2, goals, potm, a, stats) {
    const ST = 6.5;
    const fmt = (x) => Number.isInteger(x) ? String(x) : x.toFixed(1);
    const statRow = (label, v, i, pct = false) => {
      const sum = v[0] + v[1] || 1, l = Math.round(v[0] / sum * 100);
      return `<div class="st in" style="${d(ST + 0.3 + i * 0.18)}"><div class="sv">${fmt(v[0])}${pct ? "%" : ""}</div><div class="sm"><div class="sl">${label}</div><div class="sb"><i style="width:${l}%"></i><b style="width:${100 - l}%"></b></div></div><div class="sv r">${fmt(v[1])}${pct ? "%" : ""}</div></div>`;
    };
    const statsHtml = stats ? `<div class="stats" style="animation:fadeIn .4s ${ST.toFixed(2)}s both">${[
      statRow("POSSESSION", stats.possession, 0, true),
      statRow("SHOTS", stats.shots, 1),
      statRow("ON TARGET", stats.onTarget, 2),
      stats.xg ? statRow("EXPECTED GOALS (xG)", stats.xg, 3) : statRow("CORNERS", stats.corners, 3)
    ].join("")}</div>` : "";
    const out = stats ? `style="animation:fadeOut .4s ${(ST - 0.5).toFixed(2)}s forwards"` : "";
    const list = (side, base) => goals.filter((g) => g.team === side).map((g, i) => `<div class="in" style="${d(base + i * 0.2)}">${esc2(g.player.name)} <span style="color:#7CE21A">${g.minute}'${g.type === "penalty" ? " (P)" : g.type === "own_goal" ? " (OG)" : ""}</span></div>`).join("");
    const winner = m2.homeGoals > m2.awayGoals ? m2.home : m2.awayGoals > m2.homeGoals ? m2.away : null;
    const emblem = winner && a.crests[winner.id] || a.logo;
    return page2(
      a,
      m2.leagueName,
      m2.venue ?? m2.round ?? "",
      `
<img class="emblem" src="${emblem}" alt="">
<div class="ft"><span class="c">FULL TIME</span></div>
<div class="bar"><div class="team">${crest2(a, m2.home)}${fitName(m2.home.name)}</div><div class="score c">${m2.homeGoals}<span>\u2013</span>${m2.awayGoals}</div><div class="team r">${fitName(m2.away.name)}${crest2(a, m2.away)}</div></div>
<div class="first" ${out}><div class="goals"><div>${list("home", 3.2)}</div><div style="text-align:right">${list("away", 3.3)}</div></div>
${potm ? `<div class="potm in" style="${d(4.6)}"><div>PLAYER OF THE MATCH</div><div class="c">${up(potm)}</div></div>` : ""}</div>${statsHtml}`,
      `.emblem{position:absolute;left:50%;top:290px;width:460px;height:460px;margin-left:-230px;object-fit:contain;filter:drop-shadow(0 0 70px rgba(124,226,26,.45));animation:pop .8s 1s cubic-bezier(.2,1.4,.4,1) both}
.ft{position:absolute;left:0;right:0;top:800px;text-align:center;animation:slam .6s 1.6s cubic-bezier(.2,1.5,.4,1) both}
.ft span{display:inline-block;background:#7CE21A;color:#0A0D0A;font-style:italic;font-weight:900;font-size:130px;line-height:1;padding:6px 40px;border-radius:16px}
.bar{position:absolute;left:60px;right:60px;top:1010px;display:flex;align-items:center;justify-content:space-between;background:rgba(10,13,10,.92);border:3px solid rgba(124,226,26,.75);border-radius:22px;padding:22px 30px;animation:fadeUp .6s 2.3s both}
.team{display:flex;align-items:center;gap:16px;font-family:'Barlow Condensed';font-weight:700;font-size:44px;width:330px;line-height:1}.team.r{justify-content:flex-end;text-align:right}
.score{font-weight:800;font-size:124px;line-height:1;white-space:nowrap}.score span{color:#7CE21A;padding:0 12px}
.goals{position:absolute;left:80px;right:80px;top:1220px;display:grid;grid-template-columns:1fr 1fr;gap:24px;font-size:36px;font-weight:600}.goals>div{display:flex;flex-direction:column;gap:12px}
.potm{position:absolute;left:0;right:0;top:1560px;text-align:center}.potm div:first-child{font-weight:700;font-size:26px;letter-spacing:4px;color:#7CE21A}.potm .c{font-weight:800;font-size:64px}
.stats{position:absolute;left:70px;right:70px;top:1200px;display:flex;flex-direction:column;gap:22px}
.st{display:grid;grid-template-columns:150px 1fr 150px;align-items:center;gap:20px}
.sv{font-family:'Barlow Condensed';font-weight:800;font-size:64px;line-height:1}.sv.r{text-align:right}
.sl{text-align:center;font-weight:700;font-size:26px;letter-spacing:3px;color:#C9D1C4;margin-bottom:10px}
.sb{display:flex;height:16px;border-radius:8px;overflow:hidden;background:rgba(255,255,255,.08)}.sb i{background:#7CE21A}.sb b{background:#fff;opacity:.85}
@keyframes fadeOut{0%{opacity:1}100%{opacity:0}}`,
      stats ? 13 : 10
    );
  }
  function standingsVideo(leagueName, rows, a) {
    const r = rows.slice(0, 10).map((s, i) => `<div class="srow inR ${s.rank <= 4 ? "cl" : ""}" style="${d(1.5 + i * 0.25)}"><div class="c rk">${s.rank}</div>${crest2(a, s.team, "width:62px;height:62px")}<div class="c nm">${esc2(s.team.name)}</div><div>${s.played}</div><div>${s.goalDiff > 0 ? "+" : ""}${s.goalDiff}</div><div class="c pts">${s.points}</div></div>`).join("");
    return page2(
      a,
      leagueName,
      "Top 10",
      `<div class="title">LEAGUE<br><span>TABLE</span></div>
<div class="tbl"><div class="hd in" style="${d(1.3)}"><div>#</div><div></div><div>TEAM</div><div>P</div><div>GD</div><div>PTS</div></div>${r}</div>`,
      `.tbl{position:absolute;left:50px;right:50px;top:600px;display:flex;flex-direction:column;gap:10px}
.hd,.srow{display:grid;grid-template-columns:60px 76px 1fr 80px 90px 100px;align-items:center;gap:10px;padding:0 20px;text-align:center}
.hd{font-size:24px;font-weight:700;letter-spacing:2px;color:#C9D1C4}.hd div:nth-child(3){text-align:left}
.srow{background:rgba(255,255,255,.06);border-radius:12px;padding:12px 20px;font-size:34px;font-weight:600}.srow.cl{background:rgba(124,226,26,.14)}
.srow .crest img{width:82%;height:82%}.rk{font-weight:800;color:#7CE21A;font-size:40px}.nm{text-align:left;font-weight:700;font-size:40px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.pts{font-weight:800;font-size:44px}`,
      11
    );
  }
  function leadersVideo(leagueName, title, rows, a) {
    const [w1, w2] = title.split(" ");
    const first = rows[0];
    const rest = rows.slice(1, 7).map((l, i) => `<div class="lrow inR" style="${d(3.2 + i * 0.25)}"><div class="c rk">${l.rank}</div><div><div class="c nm">${esc2(l.player.name)}</div><div class="tm">${esc2(l.team.name)}</div></div><div class="c v">${l.value}</div></div>`).join("");
    return page2(
      a,
      leagueName,
      "This season",
      `<div class="title">${w1}<br><span>${w2}</span></div>
${first ? `<div class="hero">${a.photo ? `<img class="ph" src="${a.photo}" alt="">` : ""}<div class="hx"><div class="pill pop" style="${d(1.6)}">#1</div><div class="c big in" style="${d(1.8)}">${up(first.player.name)}</div><div class="tm in" style="${d(2)}">${esc2(first.team.name)}</div><div class="c num pop" style="${d(2.3)}">${first.value}<small>${title === "TOP SCORERS" ? " GOALS" : " ASSISTS"}</small></div></div></div>` : ""}
<div class="list">${rest}</div>`,
      `.hero{position:absolute;left:60px;right:60px;top:590px;height:420px;border-radius:22px;overflow:hidden;background:rgba(124,226,26,.12);border:3px solid rgba(124,226,26,.6);animation:fadeUp .6s 1.4s both}
.ph{position:absolute;right:0;top:0;height:100%;width:50%;object-fit:cover;object-position:50% 15%;animation:zoom 10s linear both;-webkit-mask-image:linear-gradient(90deg,transparent,#000 40%)}
.hx{position:absolute;left:36px;top:36px;right:40%}.big{font-weight:800;font-size:82px;line-height:.95;margin-top:16px}.tm{font-size:30px;color:#C9D1C4;margin-top:6px}
.num{font-weight:800;font-size:120px;color:#7CE21A;line-height:1;margin-top:10px}.num small{font-size:40px;color:#fff}
.list{position:absolute;left:60px;right:60px;top:1050px;display:flex;flex-direction:column;gap:10px}
.lrow{display:grid;grid-template-columns:70px 1fr 120px;align-items:center;gap:16px;background:rgba(255,255,255,.06);border-radius:12px;padding:10px 24px}
.lrow .rk{font-weight:800;font-size:42px;color:#7CE21A}.lrow .nm{font-weight:700;font-size:42px;line-height:1}.lrow .v{text-align:right;font-weight:800;font-size:58px}`,
      10
    );
  }
  function newsVideo(headline, source, a, emblem, tier = "NEWS") {
    const words = headline.toUpperCase().split(/\s+/);
    const size = headline.length > 60 ? 92 : headline.length > 40 ? 112 : 132;
    const media = a.photo ? `<img class="ph" src="${a.photo}" alt=""><div class="shade"></div>` : a.backdrop && !emblem ? "" : `<img class="em" src="${emblem ?? a.logo}" alt="">`;
    return page2(
      a,
      TIER_TOP[tier],
      `SOURCE: ${sourceLabel(source)}`,
      `${media}
<div class="nw"><div class="pill pop ${TIER_CLASS[tier]}" style="${d(1.4)}">${TIER_PILL[tier]}</div>
<div class="c hl">${words.map((w, i) => `<span class="in" style="${d(1.8 + i * 0.12)}">${esc2(w)}</span>`).join(" ")}</div></div>`,
      `.ph{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;object-position:50% 15%;animation:zoom 9s linear both}
.shade{position:absolute;inset:0;background:linear-gradient(180deg,rgba(10,13,10,.7) 0%,rgba(10,13,10,0) 18%,rgba(10,13,10,0) 40%,rgba(10,13,10,.9) 62%,#0A0D0A 76%)}
.em{position:absolute;left:50%;top:330px;width:560px;height:560px;margin-left:-280px;object-fit:contain;filter:drop-shadow(0 0 80px rgba(124,226,26,.45));animation:pop .8s 1s cubic-bezier(.2,1.4,.4,1) both}
${TIER_CSS_VIDEO}
.nw{position:absolute;left:70px;right:70px;bottom:230px}.hl{margin-top:26px;font-weight:800;font-size:${size}px;line-height:.98}.hl span{display:inline-block}`,
      9
    );
  }
  function lineupsVideo(m2, lineups, tz, a) {
    const time = new Intl.DateTimeFormat("en-GB", { hour: "2-digit", minute: "2-digit", timeZone: tz }).format(new Date(m2.kickoff));
    const HALF = 7;
    const panel = (l, k) => {
      const t0 = k * HALF;
      const rows = /* @__PURE__ */ new Map();
      for (const p of l.players) {
        const r = Number(p.grid?.split(":")[0]) || 0;
        rows.set(r, [...rows.get(r) ?? [], p]);
      }
      const hasGrid = l.players.every((p) => p.grid) && rows.size >= 3;
      const nRows = Math.max(...rows.keys());
      const dots = hasGrid ? l.players.map((p, i) => {
        const [r, c] = p.grid.split(":").map(Number);
        const inRow = rows.get(r).length;
        const x = (c - 0.5) / inRow * 100, y = 92 - (r - 1) / Math.max(1, nRows - 1) * 80;
        return `<div class="pl pop" style="left:${x}%;top:${y}%;${d(t0 + 1.6 + i * 0.12)}"><div class="num c">${esc2(p.number ?? "")}</div><div class="pn">${esc2(shortPlayer(p.name))}</div></div>`;
      }).join("") : `<div class="plist">${l.players.map((p, i) => `<div class="in" style="${d(t0 + 1.6 + i * 0.1)}"><b class="c">${esc2(p.number ?? "")}</b> ${esc2(p.name)}</div>`).join("")}</div>`;
      return `<div class="panel" style="animation:${k === 0 ? `panelOut .5s ${HALF - 0.3}s both` : `panelIn .5s ${HALF - 0.1}s both`}">
<div class="th" style="${d(k === 0 ? 1.2 : HALF)}">${crest2(a, l.team, "width:96px;height:96px")}<div><div class="c tn">${esc2(l.team.name)}</div><div class="fm">${esc2(l.formation ?? "")}</div></div></div>
<div class="pitch">${dots}</div>
${l.coach ? `<div class="coach in" style="${d(t0 + 3.4)}">Coach: <b>${esc2(l.coach)}</b></div>` : ""}</div>`;
    };
    return page2(
      a,
      m2.leagueName,
      `${m2.home.name} vs ${m2.away.name} \xB7 ${time}`,
      `<div class="title" style="font-size:132px">STARTING<br><span>LINEUPS</span></div>
${lineups.slice(0, 2).map(panel).join("")}`,
      `.panel{position:absolute;left:50px;right:50px;top:540px;bottom:190px}
.th{display:flex;align-items:center;gap:22px;animation:fadeUp .5s both}.tn{font-weight:800;font-size:58px;line-height:1}.fm{font-size:32px;color:#7CE21A;font-weight:700;letter-spacing:2px}
.pitch{position:absolute;left:0;right:0;top:130px;bottom:70px;border:3px solid rgba(255,255,255,.35);border-radius:18px;background:repeating-linear-gradient(180deg,rgba(124,226,26,.10) 0 110px,rgba(124,226,26,.04) 110px 220px)}
.pitch:before{content:"";position:absolute;left:0;right:0;top:50%;border-top:3px solid rgba(255,255,255,.25)}
.pitch:after{content:"";position:absolute;left:50%;top:50%;width:200px;height:200px;margin:-100px;border:3px solid rgba(255,255,255,.25);border-radius:50%}
.pl{position:absolute;width:200px;margin-left:-100px;margin-top:-50px;text-align:center;z-index:2}
.num{width:84px;height:84px;margin:auto;border-radius:50%;background:#7CE21A;color:#0A0D0A;font-weight:800;font-size:44px;display:flex;align-items:center;justify-content:center;box-shadow:0 6px 18px rgba(0,0,0,.5)}
.pn{margin-top:6px;font-weight:700;font-size:26px;line-height:1.05;text-shadow:0 2px 6px #000}
.plist{position:absolute;inset:40px;display:flex;flex-direction:column;gap:14px;font-size:40px;font-weight:600}.plist b{color:#7CE21A;display:inline-block;width:70px}
.coach{position:absolute;left:0;right:0;bottom:0;text-align:center;font-size:32px;color:#C9D1C4}.coach b{color:#fff}
@keyframes panelOut{0%{transform:none;opacity:1}100%{transform:translateX(-140px);opacity:0}}
@keyframes panelIn{0%{transform:translateX(140px);opacity:0}100%{transform:none;opacity:1}}`,
      HALF * Math.min(2, lineups.length)
    );
  }
  function shortPlayer(name) {
    const p = name.split(" ").filter(Boolean);
    if (p.length <= 1 || name.length <= 12) return name;
    return `${p[0][0]}. ${p.slice(1).join(" ")}`.slice(0, 18);
  }

  // src/graphics/video.ts
  init_node_stub();
  init_node_stub();
  init_node_stub();
  init_node_stub();
  init_node_stub();
  init_node_stub();
  var import_meta = {};
  var FFMPEG = (() => {
    try {
      return createRequire(import_meta.url)("ffmpeg-static") || "ffmpeg";
    } catch {
      return "ffmpeg";
    }
  })();
  var clean3 = (s) => {
    let t2 = String(s ?? "").replace(/&(apos|#0?39|quot|amp|lt|gt);/g, (_, e) => ({ apos: "'", "#39": "'", "#039": "'", quot: '"', amp: "&", lt: "<", gt: ">" })[e] ?? _);
    if (/[ÃÄÅÆÐÑ][\u0080-\u00BF\u0152-\u2122]/.test(t2)) {
      const cp = { "\u20AC": 128, "\u201A": 130, "\u0192": 131, "\u201E": 132, "\u2026": 133, "\u2020": 134, "\u2021": 135, "\u02C6": 136, "\u2030": 137, "\u0160": 138, "\u2039": 139, "\u0152": 140, "\u017D": 142, "\u2018": 145, "\u2019": 146, "\u201C": 147, "\u201D": 148, "\u2022": 149, "\u2013": 150, "\u2014": 151, "\u02DC": 152, "\u2122": 153, "\u0161": 154, "\u203A": 155, "\u0153": 156, "\u017E": 158, "\u0178": 159 };
      const bytes = [...t2].map((c) => cp[c] ?? c.charCodeAt(0));
      if (bytes.every((b) => b < 256)) {
        const u = new TextDecoder("utf-8", { fatal: true });
        try {
          t2 = u.decode(new Uint8Array(bytes));
        } catch {
        }
      }
    }
    return t2;
  };
  var esc3 = (s) => clean3(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
  function goalVideoHtml(m2, e, a) {
    const label = e.type === "own_goal" ? "OWN GOAL" : e.type === "penalty" ? "PENALTY" : "GOAL!";
    const scorerSide = e.type === "own_goal" ? e.team === "home" ? "away" : "home" : e.team;
    const before = { h: m2.homeGoals - (scorerSide === "home" ? 1 : 0), a: m2.awayGoals - (scorerSide === "away" ? 1 : 0) };
    const team = scorerSide === "home" ? m2.home : m2.away;
    const emblem = a.crests[team.id] ?? a.logo;
    const tn = (n) => {
      const w = Math.max(...n.split(/\s+/).map((x) => x.length));
      return `<span class="tn${w > 11 ? " xs" : n.length > 12 || w > 8 ? " s" : ""}">${esc3(n)}</span>`;
    };
    const crest3 = (id, short) => `<div class="crest">${a.crests[id] ? `<img src="${a.crests[id]}" alt="">` : `<img src="${crestFallback()}" alt="${esc3(short)}">`}</div>`;
    const name = e.player.name.toUpperCase();
    return `<!doctype html><html><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Barlow+Condensed:ital,wght@0,700;0,800;1,900&family=Barlow:wght@600;700&display=block" rel="stylesheet">
<style>
*{box-sizing:border-box;margin:0}
body{width:1080px;height:1920px;overflow:hidden;background:#0A0D0A;color:#fff;font-family:Barlow,sans-serif}
.c{font-family:'Barlow Condensed',sans-serif}
.stage{position:absolute;inset:0;overflow:hidden;animation:shake .5s 1.05s both}
.bg{position:absolute;inset:-200px;animation:drift 9s linear both}
@keyframes zoom{0%{transform:scale(1.15)}100%{transform:scale(1)}}
.glow{position:absolute;left:50%;top:640px;width:1500px;height:1500px;margin:-750px 0 0 -750px;border-radius:50%;background:radial-gradient(circle,rgba(124,226,26,.45),transparent 60%);animation:pulse 9s ease-out both}
.rays{position:absolute;left:50%;top:640px;width:2400px;height:2400px;margin:-1200px 0 0 -1200px;background:repeating-conic-gradient(rgba(124,226,26,.10) 0 6deg,transparent 6deg 18deg);animation:spin 9s linear both, fadeIn .6s .9s both;mask:radial-gradient(circle,#000 20%,transparent 60%)}
.flash{position:absolute;inset:0;background:#7CE21A;animation:flash .55s .95s both}
.wipe{position:absolute;inset:0;background:#7CE21A;transform-origin:left;animation:wipe .9s cubic-bezier(.7,0,.3,1) both}
.top{position:absolute;top:70px;left:70px;right:70px;display:flex;justify-content:space-between;align-items:center;animation:down .6s 1.3s both}
.top img{width:150px;height:150px;object-fit:contain}
.league{text-align:right}.league .a{font-family:'Barlow Condensed';font-weight:800;font-size:38px;letter-spacing:4px;color:#7CE21A}.league .b{font-weight:600;font-size:30px;color:#d5dccf}
.emblem{position:absolute;left:50%;top:330px;width:560px;height:560px;margin-left:-280px;object-fit:contain;filter:drop-shadow(0 0 80px rgba(124,226,26,.5));animation:emblem 1s 1.1s cubic-bezier(.2,1.4,.4,1) both}
.pcard{position:absolute;left:50%;top:245px;width:700px;height:700px;margin-left:-350px;animation:emblem 1s 1.1s cubic-bezier(.2,1.4,.4,1) both}
.pcard .ph{width:100%;height:100%;object-fit:cover;object-position:50% 18%;border-radius:30px;border:6px solid #7CE21A;box-shadow:0 0 90px rgba(124,226,26,.55),0 30px 60px rgba(0,0,0,.6);filter:saturate(1.1) contrast(1.06)}
.pcard .badge{position:absolute;right:-30px;top:-30px;width:180px;height:180px;object-fit:contain;filter:drop-shadow(0 8px 20px rgba(0,0,0,.7))}
.goal{position:absolute;left:0;right:0;top:880px;text-align:center;font-family:'Barlow Condensed';font-style:italic;font-weight:900;font-size:${label === "GOAL!" ? 330 : 230}px;line-height:.85;color:#7CE21A;letter-spacing:-6px;text-shadow:0 12px 0 rgba(0,0,0,.35);animation:slam .7s .85s cubic-bezier(.2,1.6,.4,1) both}
/* The word keeps moving to the end: a heartbeat pulse with a glow (1.3 s a beat, starts once it has landed). */
.goal .beat{display:inline-block;animation:beat 1.3s 1.6s ease-in-out infinite}
@keyframes beat{0%,100%{transform:scale(1) rotate(0);text-shadow:0 12px 0 rgba(0,0,0,.35),0 0 0 transparent}
18%{transform:scale(1.09) rotate(-1.5deg);text-shadow:0 12px 0 rgba(0,0,0,.35),0 0 60px currentColor}
36%{transform:scale(.98) rotate(.8deg)}55%{transform:scale(1.05) rotate(-.6deg);text-shadow:0 12px 0 rgba(0,0,0,.35),0 0 36px currentColor}}
.name{position:absolute;left:60px;right:60px;top:1180px;text-align:center;white-space:nowrap;font-family:'Barlow Condensed';font-weight:800;font-size:${name.length > 18 ? 104 : 132}px;line-height:.95;overflow:hidden}
.name span{display:inline-block;animation:rise .6s 1.9s cubic-bezier(.2,.9,.3,1) both}
.meta{position:absolute;left:0;right:0;top:1340px;display:flex;justify-content:center;align-items:center;gap:22px;animation:fadeUp .5s 2.4s both}
.pill{background:#7CE21A;color:#0A0D0A;font-family:'Barlow Condensed';font-weight:800;font-size:54px;padding:4px 28px;border-radius:12px}
.assist{font-weight:600;font-size:38px;color:#d5dccf}
.bar{position:absolute;left:60px;right:60px;top:1470px;display:flex;align-items:center;justify-content:space-between;background:rgba(10,13,10,.92);border:3px solid rgba(124,226,26,.75);border-radius:22px;padding:18px 24px;animation:barIn .7s 2.9s cubic-bezier(.2,1,.3,1) both}
.team{display:flex;align-items:center;gap:16px;font-family:'Barlow Condensed';font-weight:700;font-size:44px;width:340px;line-height:1}
.team.r{justify-content:flex-end;text-align:right}
.tn{min-width:0;overflow:hidden;overflow-wrap:anywhere}.tn.s{font-size:36px}.tn.xs{font-size:26px}
.crest{flex:none;width:150px;height:150px;border-radius:50%;border:3px solid #7CE21A;background:#151A14;display:flex;align-items:center;justify-content:center;font-family:'Barlow Condensed';font-weight:800;font-size:36px;overflow:hidden}
.crest img{width:86%;height:86%;object-fit:contain}
.score{position:relative;font-family:'Barlow Condensed';font-weight:800;font-size:120px;line-height:1;white-space:nowrap;width:230px;height:120px;text-align:center}
.score div{position:absolute;inset:0}.score span{color:#7CE21A;padding:0 12px}
.old{animation:out .35s 3.9s both}.new{animation:in .45s 3.95s cubic-bezier(.2,1.6,.4,1) both}
.foot{position:absolute;left:70px;right:70px;bottom:80px;display:flex;justify-content:space-between;align-items:center;border-top:3px solid rgba(124,226,26,.5);padding-top:26px;animation:fadeUp .5s 3.3s both}
.foot .l{font-family:'Barlow Condensed';font-weight:800;font-size:48px;letter-spacing:3px}.foot .l span{color:#7CE21A}.foot .r{font-weight:600;font-size:32px;color:#C9D1C4;font-style:italic}
.spark{position:absolute;width:14px;height:14px;border-radius:50%;background:#7CE21A;animation:spark 1.6s ease-out both}
@keyframes wipe{0%{transform:scaleX(0)}45%{transform:scaleX(1);transform-origin:left}55%{transform:scaleX(1);transform-origin:right}100%{transform:scaleX(0);transform-origin:right}}
@keyframes flash{0%{opacity:.85}100%{opacity:0}}
@keyframes slam{0%{transform:scale(3.2);opacity:0}100%{transform:scale(1);opacity:1}}
@keyframes shake{0%,100%{transform:none}20%{transform:translate(-14px,8px)}40%{transform:translate(12px,-10px)}60%{transform:translate(-8px,6px)}80%{transform:translate(5px,-3px)}}
@keyframes emblem{0%{transform:scale(.2) rotate(-25deg);opacity:0}100%{transform:none;opacity:1}}
@keyframes rise{0%{transform:translateY(110%)}100%{transform:none}}
@keyframes fadeUp{0%{transform:translateY(40px);opacity:0}100%{transform:none;opacity:1}}
@keyframes down{0%{transform:translateY(-60px);opacity:0}100%{transform:none;opacity:1}}
@keyframes barIn{0%{transform:translateY(200px) scale(.9);opacity:0}100%{transform:none;opacity:1}}
@keyframes out{0%{transform:none;opacity:1}100%{transform:translateY(-60px);opacity:0}}
@keyframes in{0%{transform:translateY(60px) scale(1.4);opacity:0}100%{transform:none;opacity:1}}
@keyframes drift{0%{transform:translateX(0)}100%{transform:translateX(220px)}}
@keyframes spin{0%{transform:rotate(0)}100%{transform:rotate(40deg)}}
@keyframes fadeIn{0%{opacity:0}100%{opacity:1}}
@keyframes pulse{0%{opacity:0;transform:scale(.4)}12%{opacity:0}16%{opacity:1;transform:scale(1.1)}30%{transform:scale(1)}100%{opacity:.8;transform:scale(1)}}
@keyframes spark{0%{transform:translate(0,0) scale(1);opacity:1}100%{transform:translate(var(--x),var(--y)) scale(.2);opacity:0}}
</style></head><body data-video><div class="stage">
<div class="bg"></div>${backLayer(a)}<div class="rays"></div><div class="glow"></div>
${Array.from({ length: 28 }, (_, i) => {
      const ang = i / 28 * Math.PI * 2, d5 = 380 + i % 5 * 90;
      return `<div class="spark" style="left:540px;top:1000px;--x:${Math.round(Math.cos(ang) * d5)}px;--y:${Math.round(Math.sin(ang) * d5)}px;animation-delay:${(0.95 + i % 4 * 0.04).toFixed(2)}s"></div>`;
    }).join("")}
<div class="top"><img src="${a.logo}" alt=""><div class="league"><div class="a">${esc3(m2.leagueName.toUpperCase())}</div><div class="b">${esc3(m2.round ?? "")}</div></div></div>
${a.backdrop?.player ? `<div class="pcard"><img class="ph" src="${a.backdrop.src}" alt=""><img class="badge" src="${emblem}" alt=""></div>` : `<img class="emblem" src="${emblem}" alt="">`}
<div class="goal"><span class="beat">${label}</span></div>
<div class="name"><span>${esc3(name)}</span></div>
<div class="meta"><div class="pill">${e.minute}'</div>${e.assist ? `<div class="assist">Assist: ${esc3(e.assist.name)}</div>` : ""}</div>
<div class="bar"><div class="team">${crest3(m2.home.id, m2.home.short)}${tn(m2.home.name)}</div>
<div class="score"><div class="old">${before.h}<span>\u2013</span>${before.a}</div><div class="new">${m2.homeGoals}<span>\u2013</span>${m2.awayGoals}</div></div>
<div class="team r">${tn(m2.away.name)}${crest3(m2.away.id, m2.away.short)}</div></div>
<div class="foot"><div class="l">YALLA<span>90</span></div><div class="r">Football Never Stops</div></div>
<div class="flash"></div>
</div><div class="wipe"></div>
<script>
// Long names or wide fonts: shrink the name until it fits on one line.
document.fonts.ready.then(() => { const n = document.querySelector(".name"), sp = n.querySelector("span");
  let size = parseFloat(getComputedStyle(n).fontSize); while (sp.scrollWidth > n.clientWidth && size > 50) { size -= 4; n.style.fontSize = size + "px"; } });
<\/script></body></html>`;
  }
  var SAFE = { top: 220, bottom: 430, left: 60, right: 150, scale: 0.82, x: 70, y: 150 };
  function safeZone(html) {
    if (!html.includes("data-video") || html.includes("data-safe")) return html;
    const css = `<style>
.safe{position:absolute;left:0;top:0;width:1080px;height:1920px;transform-origin:0 0;transform:translate(${SAFE.x}px,${SAFE.y}px) scale(${SAFE.scale})}
.top{top:${SAFE.top}px!important;left:${SAFE.left}px!important;right:${SAFE.right}px!important}
.top img{width:120px!important;height:120px!important}
.foot{bottom:${SAFE.bottom}px!important;left:${SAFE.left}px!important;right:${SAFE.right}px!important;padding-top:14px!important}${html.includes("data-footvora") ? "" : "\nbody[data-video] .foot{display:none!important}"}
.credit{bottom:${SAFE.bottom - 34}px!important;right:${SAFE.right}px!important;left:${SAFE.left}px!important;max-width:none!important;font-size:16px!important}
</style>`;
    const js = `<script data-safe>(function(){var BG={bg:1,bgph:1,grade:1,bgsh:1,orb:1,bigword:1,parts:1,vig:1,grain:1,sweep:1,glow:1,rays:1,spark:1,wipe:1,flash:1,credit:1,top:1,foot:1};
var root=document.querySelector(".stage")||document.body;var kids=[];
for(var i=0;i<root.children.length;i++){var el=root.children[i];if(el.tagName==="SCRIPT"||el.tagName==="STYLE")continue;var bg=false;for(var j=0;j<el.classList.length;j++)if(BG[el.classList[j]])bg=true;if(!bg)kids.push(el);}
if(!kids.length)return;var w=document.createElement("div");w.className="safe";root.insertBefore(w,kids[0]);kids.forEach(function(k){w.appendChild(k);});})();<\/script>`;
    return html.replace("</head>", css + "</head>").replace(/<\/body>/, js + "</body>");
  }
  var HOOK_END = 4.5;
  var HOOK_SQUEEZE = 0.16;
  var HOOK_START = 0.05;
  var HOOK_CSS = `<style>.wipe,.flash{display:none!important}
.safe{animation:hookPunch .5s cubic-bezier(.15,.85,.35,1.15) both}
@keyframes hookPunch{0%{transform:translate(${SAFE.x - 0.14 * SAFE.scale * 540}px,${SAFE.y - 0.14 * SAFE.scale * 960}px) scale(${(SAFE.scale * 1.14).toFixed(4)});filter:brightness(1.6)}100%{transform:translate(${SAFE.x}px,${SAFE.y}px) scale(${SAFE.scale});filter:none}}</style>`;
  var HOOK_JS = `(function(){
  for (const an of document.getAnimations()) {
    const ef = an.effect;
    if (!ef || an.animationName === "hookPunch") continue;
    const t = ef.getTiming(), delay = Number(t.delay) || 0, dur = Number(t.duration) || 0;
    if (delay <= 0 && dur > 2000) continue; // background loops
    if (delay / 1000 > ${HOOK_END}) continue; // later scenes keep their timing
    ef.updateTiming({ delay: ${HOOK_START * 1e3} + delay * ${HOOK_SQUEEZE}, duration: dur > 1200 ? dur : Math.min(dur, 380) });
  }
})()`;

  // src/graphics/roundups.ts
  var up2 = (s) => esc2(String(s ?? "").toUpperCase());
  var d2 = (s) => `animation-delay:${s.toFixed(2)}s`;
  var scene = (t0, t1) => `animation:sceneIn .5s ${t0.toFixed(2)}s both,sceneOut .45s ${(t1 - 0.45).toFixed(2)}s forwards`;
  var SCENE_CSS = `
.scene{position:absolute;left:0;right:0;top:250px;bottom:170px}
.counter{position:absolute;left:70px;top:40px;font-family:'Barlow Condensed';font-weight:800;font-size:40px;color:#7CE21A;z-index:6}
.intro{position:absolute;left:70px;right:70px;top:520px}
.intro .t{font-family:'Barlow Condensed';font-style:italic;font-weight:900;font-size:170px;line-height:.88}
.intro .t span{color:#7CE21A}.intro .s{margin-top:26px;font-size:40px;font-weight:600;color:#d5dccf}
.outro{position:absolute;left:70px;right:70px;top:640px;text-align:center}
.outro .t{font-family:'Barlow Condensed';font-weight:900;font-style:italic;font-size:120px;line-height:.95}.outro .t span{color:#7CE21A}
.outro .s{margin-top:24px;font-size:38px;color:#d5dccf}
@keyframes sceneIn{0%{opacity:0;transform:translateX(80px)}100%{opacity:1;transform:none}}
@keyframes sceneOut{0%{opacity:1;transform:none}100%{opacity:0;transform:translateX(-80px)}}`;
  var HOOK = 3.6;
  var PROGRESS_CSS = `
.prog{position:absolute;left:70px;right:70px;top:1628px;height:12px;border-radius:6px;background:rgba(255,255,255,.14);overflow:hidden;z-index:8}
.prog i{display:block;height:100%;background:#7CE21A;transform-origin:left;transform:scaleX(0)}
@keyframes prog{0%{transform:scaleX(0)}100%{transform:scaleX(1)}}
.hook{position:absolute;left:0;right:0;top:250px;bottom:170px;text-align:center}
.tag{display:inline-block;background:#7CE21A;color:#0A0D0A;font-family:'Barlow Condensed';font-weight:900;font-style:italic;font-size:54px;padding:6px 30px;border-radius:12px;animation:pop .45s .15s cubic-bezier(.2,1.6,.4,1) both}
.tease{position:absolute;left:60px;right:60px;bottom:130px;font-family:'Barlow Condensed';font-weight:800;font-size:60px;line-height:1.05;animation:fadeUp .4s .5s both}
.tease span{color:#7CE21A}
.ask{position:absolute;left:70px;right:70px;top:430px;text-align:center}
.ask .q{font-family:'Barlow Condensed';font-weight:900;font-style:italic;font-size:132px;line-height:.92}.ask .q span{color:#7CE21A}
.ask .c2{margin-top:40px;font-size:54px;font-weight:800}
.ask .f{margin-top:120px;font-family:'Barlow Condensed';font-weight:900;font-size:96px;line-height:1}.ask .f span{color:#7CE21A}
.counter{position:absolute;left:70px;top:40px;font-family:'Barlow Condensed';font-weight:800;font-size:46px;color:#0A0D0A;background:#7CE21A;padding:0 16px;border-radius:8px;z-index:6}`;
  var progress = (total) => `<div class="prog"><i style="animation:prog ${total.toFixed(2)}s linear both"></i></div>`;
  var askOutro = (t0, total, q1, q2) => `<div class="ask" style="${scene(t0, total + 3)}"><div class="q">${up2(q1)}<br><span>${up2(q2)}</span></div><div class="c2">COMMENT \u{1F447}</div><div class="f">FOLLOW <span>YALLA 90</span></div></div>`;
  function weight({ match: m2 }) {
    const diff = Math.abs(m2.homeGoals - m2.awayGoals), tot = m2.homeGoals + m2.awayGoals;
    return diff * 1.2 + tot * 0.6 + (m2.awayGoals > m2.homeGoals ? 1.5 : 0) + (diff === 0 && tot >= 4 ? 1.5 : 0);
  }
  function resultsRoundupVideo(dateLabel, items0, a) {
    const sorted = [...items0].sort((x, y) => weight(x) - weight(y));
    const big = sorted[sorted.length - 1];
    const items = sorted.slice(-12);
    const n = items.length;
    const listLen = Math.min(9, 4 + items0.length * 0.35), askLen = 5;
    const per = Math.max(4.5, Math.min(16, (66 - HOOK - listLen - askLen) / Math.max(1, n)));
    const listAt = HOOK + n * per, askAt = listAt + listLen, total = askAt + askLen;
    const bm = big.match;
    const hook = `<div class="hook" style="${scene(0.05, HOOK)}"><div class="tag">BIGGEST RESULT TODAY</div>
<div class="hd"><div class="side">${crest2(a, bm.home, "width:220px;height:220px")}<div class="tn">${esc2(bm.home.name)}</div></div>
<div class="big c pop" style="${d2(0.3)}">${bm.homeGoals}<span>\u2013</span>${bm.awayGoals}</div>
<div class="side">${crest2(a, bm.away, "width:220px;height:220px")}<div class="tn">${esc2(bm.away.name)}</div></div></div>
<div class="tease">${items0.length} RESULTS IN 60 SECONDS<br><span>FULL STORY AT THE END \u{1F440}</span></div></div>`;
    const scenes = items.map((it, i) => {
      const { match: m2, goals } = it, photo = it.photo;
      const t0 = HOOK + i * per, t1 = t0 + per, last = i === n - 1;
      const sc = (side) => goals.filter((g) => g.team === side).slice(0, 5).map((g, k) => `<div class="in" style="${d2(t0 + 0.9 + k * 0.15)}">${esc2(g.player.name)} <b>${g.minute}'${g.type === "penalty" ? " (P)" : g.type === "own_goal" ? " (OG)" : ""}</b></div>`).join("");
      return `${photo ? `<img class="bgph" src="${photo.src}" alt="" style="${scene(t0, t1)};object-position:50% 18%"><div class="bgsh" style="${scene(t0, t1)};background:linear-gradient(180deg,rgba(10,13,10,.35) 0%,rgba(10,13,10,.15) 22%,rgba(10,13,10,.8) 46%,#0A0D0A 62%)"></div>` : ""}
<div class="scene" style="${scene(t0, t1)}">
<div class="counter">${last ? "BIGGEST" : `${i + 1}/${n}`}</div>
<div class="ms${photo ? " ph" : ""}"><div class="lgn">${up2(m2.leagueName)}</div>
<div class="duel"><div class="side">${crest2(a, m2.home, "width:170px;height:170px")}<div class="tn">${esc2(m2.home.name)}</div></div>
<div class="big c pop" style="${d2(t0 + 0.35)}">${m2.homeGoals}<span>\u2013</span>${m2.awayGoals}</div>
<div class="side">${crest2(a, m2.away, "width:170px;height:170px")}<div class="tn">${esc2(m2.away.name)}</div></div></div>
<div class="goals"><div>${sc("home")}</div><div style="text-align:right">${sc("away")}</div></div></div>
${photo ? `<div class="cr">Photo: ${esc2(photo.credit)}</div>` : ""}</div>`;
    }).join("");
    const list = `<div class="scene" style="${scene(listAt, askAt)}"><div class="lt c">ALL <span>RESULTS</span></div><div class="rl">${sorted.slice().reverse().slice(0, 14).map(({ match: m2 }, i) => `<div class="rr inR" style="${d2(listAt + 0.3 + i * 0.1)}"><div class="t r">${esc2(m2.home.name)}</div><div class="sc c">${m2.homeGoals} - ${m2.awayGoals}</div><div class="t">${esc2(m2.away.name)}</div></div>`).join("")}</div></div>`;
    return {
      fps: 24,
      ...page2(
        a,
        "TODAY'S RESULTS",
        dateLabel,
        hook + scenes + list + askOutro(askAt, total, "WHICH RESULT", "SURPRISED YOU?") + progress(total),
        SCENE_CSS + PROGRESS_CSS + `
.hd{display:grid;grid-template-columns:1fr auto 1fr;align-items:center;gap:16px;margin:150px 40px 0}
.safe{z-index:5}
.ms{position:absolute;left:0;right:0;top:330px}.ms.ph{top:640px}
.lgn{text-align:center;font-family:'Barlow Condensed';font-weight:800;font-size:44px;letter-spacing:5px;color:#7CE21A}
.duel{display:grid;grid-template-columns:1fr auto 1fr;align-items:center;gap:20px;margin:40px 40px 0}
.side{display:flex;flex-direction:column;align-items:center;gap:20px;text-align:center}.side .crest{border-width:5px;font-size:56px}.side .crest img{width:78%;height:78%}
.tn{font-family:'Barlow Condensed';font-weight:800;font-size:50px;line-height:1}
.big{font-weight:800;font-size:190px;line-height:1;white-space:nowrap}.big span{color:#7CE21A;padding:0 10px}
.goals{display:grid;grid-template-columns:1fr 1fr;gap:30px;margin:50px 70px 0;font-size:40px;font-weight:600}.goals>div{display:flex;flex-direction:column;gap:10px}.goals b{color:#7CE21A}
.cr{position:absolute;right:70px;bottom:-60px;font-size:18px;color:rgba(255,255,255,.55)}
.lt{text-align:center;font-weight:900;font-style:italic;font-size:110px;margin-top:20px}.lt span{color:#7CE21A}
.rl{margin:30px 50px 0;display:flex;flex-direction:column;gap:10px}
.rr{display:grid;grid-template-columns:1fr 170px 1fr;align-items:center;gap:14px;background:rgba(255,255,255,.07);border-radius:12px;padding:10px 18px}
.rr .t{font-family:'Barlow Condensed';font-weight:700;font-size:38px;line-height:1;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.rr .t.r{text-align:right}
.rr .sc{text-align:center;font-weight:800;font-size:46px;background:#7CE21A;color:#0A0D0A;border-radius:10px}`,
        total
      )
    };
  }
  function newsRoundupVideo(dateLabel, stories, a) {
    const n = stories.length;
    const askLen = 5;
    const per = Math.max(7, Math.min(18, (62 - HOOK - askLen) / Math.max(1, n)));
    const askAt = HOOK + n * per, total = askAt + askLen;
    const order = stories.map((s, i) => ({ s, rank: i + 1 })).reverse();
    const strip = stories.filter((s) => s.photo).slice(0, 4);
    const hook = `<div class="hook" style="${scene(0.05, HOOK)}"><div class="tag">TODAY'S TOP ${n}</div>
<div class="strip">${strip.map((s, i) => `<div class="tile pop" style="${d2(0.2 + i * 0.12)}"><img src="${s.photo.src}" alt=""></div>`).join("")}</div>
<div class="h1 c">${up2(stories[0]?.headline.split(" ").slice(0, 6).join(" ") ?? "")}\u2026</div>
<div class="tease">${n} STORIES YOU MISSED<br><span>NO. 1 IS AT THE END \u{1F440}</span></div></div>`;
    const scenes = order.map(({ s, rank }, i) => {
      const t0 = HOOK + i * per, t1 = t0 + per;
      const size = s.headline.length > 50 ? 92 : s.headline.length > 32 ? 110 : 130;
      return `${s.photo ? `<img class="bgph" src="${s.photo.src}" alt="" style="${scene(t0, t1)};object-position:50% 22%"><div class="bgsh" style="${scene(t0, t1)};background:linear-gradient(180deg,rgba(10,13,10,.45) 0%,rgba(10,13,10,.2) 25%,rgba(10,13,10,.85) 52%,#0A0D0A 70%)"></div>` : ""}
<div class="scene" style="${scene(t0, t1)}">
<div class="rank c pop" style="${d2(t0 + 0.2)}">#${rank}</div>
<div class="nb"><div class="pill">${esc2(sourceLabel(s.source).slice(0, 40))}</div>
<div class="hl c" style="font-size:${size}px">${up2(s.headline)}</div>
<div class="sm in" style="${d2(t0 + 1)}">${esc2(s.summary.slice(0, 200))}</div></div>
${s.photo ? `<div class="cr">Photo: ${esc2(s.photo.credit)}</div>` : ""}</div>`;
    }).join("");
    return {
      fps: 24,
      ...page2(
        a,
        "TOP NEWS",
        dateLabel,
        hook + scenes + askOutro(askAt, total, "WHICH STORY", "IS THE BIGGEST?") + progress(total),
        SCENE_CSS + PROGRESS_CSS + `
.safe{z-index:5}
.strip{display:flex;justify-content:center;gap:18px;margin-top:70px}
.tile{width:210px;height:300px;border-radius:18px;overflow:hidden;border:4px solid #7CE21A}.tile img{width:100%;height:100%;object-fit:cover;object-position:50% 20%}
.h1{margin:60px 60px 0;font-weight:800;font-size:76px;line-height:1;filter:blur(16px)}
.rank{position:absolute;left:60px;top:30px;font-weight:900;font-style:italic;font-size:200px;line-height:1;color:#7CE21A;text-shadow:0 10px 30px rgba(0,0,0,.6)}
.nb{position:absolute;left:70px;right:70px;bottom:120px}.nb .pill{font-size:34px}
.hl{margin-top:24px;font-weight:800;line-height:.98}
.sm{margin-top:26px;font-size:36px;font-weight:600;color:#d5dccf;line-height:1.3}
.cr{position:absolute;right:70px;bottom:-60px;font-size:18px;color:rgba(255,255,255,.55)}`,
        total
      )
    };
  }
  var R = "#F0222B";
  var INK = "#0B0B0E";
  var sceneB = (t0, t1) => `animation:upIn .45s ${t0.toFixed(2)}s cubic-bezier(.2,1,.3,1) both,upOut .4s ${(t1 - 0.4).toFixed(2)}s forwards`;
  var B_CSS = `
.safe{z-index:5}
@keyframes upIn{0%{opacity:0;transform:translateY(160px)}100%{opacity:1;transform:none}}
@keyframes upOut{0%{opacity:1;transform:none}100%{opacity:0;transform:translateY(-160px)}}
@keyframes seg{0%{transform:scaleX(0)}100%{transform:scaleX(1)}}
@keyframes tick{0%{transform:translateX(0)}100%{transform:translateX(-50%)}}
.segs{position:absolute;left:60px;right:60px;top:20px;display:flex;gap:8px;z-index:9}
.segs b{flex:1;height:10px;background:rgba(255,255,255,.22);overflow:hidden;border-radius:2px}.segs b i{display:block;height:100%;background:#fff;transform-origin:left;transform:scaleX(0)}
.fb{position:absolute;left:0;right:0;top:250px;bottom:170px}
.fb-k{position:absolute;right:60px;top:40px;font-family:'Saira Condensed','Barlow Condensed';font-weight:900;font-size:150px;line-height:1;color:transparent;-webkit-text-stroke:3px ${R}}
.fb-lg{display:inline-block;background:${R};color:#fff;font-weight:800;font-size:34px;letter-spacing:3px;padding:6px 22px;transform:skewX(-12deg)}
.fb-frame{position:relative;margin:0 auto;width:900px;height:660px;border:8px solid #fff;box-shadow:16px 16px 0 ${R};overflow:hidden;transform:rotate(-2deg);background:#222}
.fb-frame img{width:100%;height:100%;object-fit:cover;object-position:50% 20%;filter:grayscale(.15) contrast(1.1)}
.fb-board{margin:0 60px;background:#fff;color:${INK};box-shadow:0 18px 40px rgba(0,0,0,.55)}
.fb-tr{display:grid;grid-template-columns:130px 1fr 170px;align-items:center;height:160px;border-bottom:3px solid #e6e6ea}.fb-tr:last-child{border-bottom:none}
.fb-tr .crest{margin-left:26px;width:92px!important;height:92px!important;border-radius:12px!important}
.fb-tr .nm{font-family:'Saira Condensed','Barlow Condensed';font-weight:800;font-size:68px;line-height:1;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;color:${INK}}
.fb-tr .sc{height:100%;display:flex;align-items:center;justify-content:center;background:${R};color:#fff;font-family:'Saira Condensed','Barlow Condensed';font-weight:900;font-size:116px}
.fb-tr.w .nm{text-decoration:underline;text-decoration-color:${R};text-decoration-thickness:6px;text-underline-offset:8px}
.fb-chips{display:flex;flex-wrap:wrap;gap:12px;margin:26px 60px 0}.fb-chips span{background:rgba(255,255,255,.1);border-left:6px solid ${R};padding:10px 18px;font-size:38px;font-weight:700}.fb-chips b{color:${R}}
.fb-q{position:absolute;inset:0;background:${R};display:flex;flex-direction:column;justify-content:center;padding:0 80px;z-index:6}
.fb-q .a{font-family:'Saira Condensed','Barlow Condensed';font-weight:900;font-size:150px;line-height:.9;color:#fff}.fb-q .a span{color:${INK}}
.fb-q .b{margin-top:40px;font-size:56px;font-weight:800;color:#fff}.fb-q .c{margin-top:110px;display:inline-block;align-self:flex-start;background:${INK};color:#fff;font-family:'Saira Condensed','Barlow Condensed';font-weight:900;font-size:84px;padding:10px 34px}
.fb-hk{padding:0 60px}.fb-hk .t{font-family:'Saira Condensed','Barlow Condensed';font-weight:900;font-size:170px;line-height:.86;color:#fff}.fb-hk .t span{color:${R}}
.fb-hk .s{margin-top:30px;font-size:46px;font-weight:800}.fb-hk .s span{background:${R};color:#fff;padding:0 12px}
.fb-grid{display:grid;grid-template-columns:1fr 1fr;gap:14px;margin:30px 60px 0}
.fb-mini{background:#fff;color:${INK};display:grid;grid-template-columns:1fr 76px;font-family:'Saira Condensed','Barlow Condensed';font-weight:800;font-size:40px}
.fb-mini div{padding:8px 14px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.fb-mini b{background:${R};color:#fff;text-align:center}
.fb-title{font-family:'Saira Condensed','Barlow Condensed';font-weight:900;font-size:110px;line-height:1;margin:0 60px}.fb-title span{color:${R}}
.fb-news-ph{position:relative;margin:0 60px;height:700px;overflow:hidden;border-bottom:10px solid ${R}}.fb-news-ph img{width:100%;height:100%;object-fit:cover;object-position:50% 22%}
.fb-rank{position:absolute;left:0;top:0;background:${R};color:#fff;font-family:'Saira Condensed','Barlow Condensed';font-weight:900;font-size:120px;line-height:1;padding:10px 26px}
.fb-lower{margin:0 60px;background:#fff;color:${INK};padding:22px 28px}.fb-lower .src{display:inline-block;background:${INK};color:#fff;font-size:26px;font-weight:800;letter-spacing:2px;padding:4px 14px}
.fb-lower .hl{margin-top:14px;font-family:'Saira Condensed','Barlow Condensed';font-weight:900;line-height:.98;color:${INK}}
.fb-sum{margin:26px 60px 0;font-size:40px;font-weight:600;line-height:1.3;color:#e8e8ec}
.fb-ticker{position:absolute;left:0;right:0;top:1580px;height:64px;background:#fff;overflow:hidden;z-index:7;display:flex;align-items:center}
.fb-ticker .lb{flex:none;background:${R};color:#fff;font-weight:900;font-size:30px;height:100%;display:flex;align-items:center;padding:0 22px;z-index:2}
.fb-ticker .tx{white-space:nowrap;color:${INK};font-weight:800;font-size:30px;animation:tick 30s linear infinite}
.fb-slots{margin:40px 60px 0;display:flex;flex-direction:column;gap:14px}
.fb-slot{display:grid;grid-template-columns:120px 1fr;background:#fff;color:${INK};height:120px;align-items:center}
.fb-slot b{height:100%;display:flex;align-items:center;justify-content:center;background:${INK};color:#fff;font-family:'Saira Condensed','Barlow Condensed';font-weight:900;font-size:60px}
.fb-slot span{padding:0 20px;font-family:'Saira Condensed','Barlow Condensed';font-weight:800;font-size:40px;filter:blur(9px)}
.fb-slot.one b{background:${R}}.fb-slot.one span{filter:none;color:${R}}`;
  var segs = (times) => `<div class="segs">${times.map(([a, b]) => `<b><i style="animation:seg ${(b - a).toFixed(2)}s ${a.toFixed(2)}s linear both"></i></b>`).join("")}</div>`;
  var askB = (t0, total, a1, a2) => `<div class="fb-q" style="${sceneB(t0, total + 3)}"><div class="a">${up2(a1)}<br><span>${up2(a2)}</span></div><div class="b">DROP IT IN THE COMMENTS \u{1F447}</div><div class="c">FOLLOW FOOTVORA</div></div>`;
  var board = (a, m2) => {
    const hw = m2.homeGoals > m2.awayGoals, aw = m2.awayGoals > m2.homeGoals;
    return `<div class="fb-board"><div class="fb-tr${hw ? " w" : ""}">${crest2(a, m2.home)}<div class="nm">${esc2(m2.home.name)}</div><div class="sc">${m2.homeGoals}</div></div>
<div class="fb-tr${aw ? " w" : ""}">${crest2(a, m2.away)}<div class="nm">${esc2(m2.away.name)}</div><div class="sc">${m2.awayGoals}</div></div></div>`;
  };
  function resultsRoundupVideoB(dateLabel, items0, a) {
    const sorted = [...items0].sort((x, y) => weight(x) - weight(y));
    const big = sorted[sorted.length - 1];
    const items = sorted.slice(-12), n = items.length;
    const listLen = Math.min(9, 4 + items0.length * 0.3), askLen = 5;
    const per = Math.max(4.5, Math.min(16, (66 - HOOK - listLen - askLen) / Math.max(1, n)));
    const listAt = HOOK + n * per, askAt = listAt + listLen, total = askAt + askLen;
    const times = [[0, HOOK], ...items.map((_, i) => [HOOK + i * per, HOOK + (i + 1) * per]), [listAt, askAt], [askAt, total]];
    const hook = `<div class="fb" style="${sceneB(0.05, HOOK)}"><div class="fb-hk"><div class="t">FINAL<br><span>SCORES</span></div>
<div class="s">${items0.length} games \xB7 <span>wait for No. 1</span> \u{1F440}</div></div>
<div style="margin-top:120px;transform:rotate(-2deg)">${board(a, big.match)}</div></div>`;
    const scenes = items.map((it, i) => {
      const { match: m2, goals } = it, photo = it.photo;
      const t0 = HOOK + i * per, t1 = t0 + per, last = i === n - 1;
      const chips = goals.slice(0, 6).map((g) => `<span>${esc2(g.player.name)} <b>${g.minute}'</b></span>`).join("");
      return `<div class="fb" style="${sceneB(t0, t1)}">
<div class="fb-k">${last ? "#1" : String(i + 1).padStart(2, "0")}</div>
<div style="margin:0 60px 26px"><div class="fb-lg">${up2(m2.leagueName)}</div></div>
${photo ? `<div class="fb-frame"><img src="${photo.src}" alt=""></div><div style="height:50px"></div>` : `<div style="height:300px"></div>`}
${board(a, m2)}<div class="fb-chips">${chips}</div>
${photo ? `<div style="position:absolute;right:60px;bottom:-40px;font-size:18px;color:rgba(255,255,255,.55)">Photo: ${esc2(photo.credit)}</div>` : ""}</div>`;
    }).join("");
    const list = `<div class="fb" style="${sceneB(listAt, askAt)}"><div class="fb-title">ALL <span>SCORES</span></div><div class="fb-grid">${sorted.slice().reverse().slice(0, 16).map(({ match: m2 }) => `<div class="fb-mini"><div>${esc2(m2.home.name)}</div><b>${m2.homeGoals}</b><div>${esc2(m2.away.name)}</div><b>${m2.awayGoals}</b></div>`).join("")}</div></div>`;
    return {
      fps: 24,
      ...page2(a, "FINAL SCORES", dateLabel, hook + scenes + list + askB(askAt, total, "Biggest", "surprise?") + segs(times), B_CSS, total)
    };
  }
  function newsRoundupVideoB(dateLabel, stories, a) {
    const n = stories.length, askLen = 5;
    const per = Math.max(7, Math.min(18, (62 - HOOK - askLen) / Math.max(1, n)));
    const askAt = HOOK + n * per, total = askAt + askLen;
    const order = stories.map((s, i) => ({ s, rank: i + 1 })).reverse();
    const times = [[0, HOOK], ...order.map((_, i) => [HOOK + i * per, HOOK + (i + 1) * per]), [askAt, total]];
    const hook = `<div class="fb" style="${sceneB(0.05, HOOK)}"><div class="fb-hk"><div class="t">TOP <span>${n}</span><br>TODAY</div></div>
<div class="fb-slots">${order.map(({ s, rank }) => `<div class="fb-slot${rank === 1 ? " one" : ""}"><b>${rank}</b><span>${rank === 1 ? "??? WAIT FOR IT \u{1F440}" : up2(s.headline)}</span></div>`).join("")}</div></div>`;
    const scenes = order.map(({ s, rank }, i) => {
      const t0 = HOOK + i * per, t1 = t0 + per;
      const size = s.headline.length > 50 ? 70 : s.headline.length > 32 ? 84 : 100;
      return `<div class="fb" style="${sceneB(t0, t1)}">
<div class="fb-news-ph">${s.photo ? `<img src="${s.photo.src}" alt="">` : `<div style="width:100%;height:100%;background:repeating-linear-gradient(135deg,${R} 0 40px,#7A0A10 40px 80px)"></div>`}<div class="fb-rank">#${rank}</div></div>
<div class="fb-lower"><div class="src">${esc2(sourceLabel(s.source).slice(0, 40).toUpperCase())}</div><div class="hl" style="font-size:${size}px">${up2(s.headline)}</div></div>
<div class="fb-sum">${esc2(s.summary.slice(0, 180))}</div>
${s.photo ? `<div style="position:absolute;right:60px;bottom:-40px;font-size:18px;color:rgba(255,255,255,.55)">Photo: ${esc2(s.photo.credit)}</div>` : ""}</div>`;
    }).join("");
    const tickerText = stories.map((s) => up2(s.headline)).join("   \u2022   ");
    const ticker = `<div class="fb-ticker"><div class="lb">FOOTVORA</div><div class="tx">${tickerText}   \u2022   ${tickerText}   \u2022   </div></div>`;
    return {
      fps: 24,
      ...page2(a, "TOP NEWS", dateLabel, hook + scenes + ticker + askB(askAt, total, "Biggest", "story?") + segs(times), B_CSS, total)
    };
  }

  // src/graphics/preview.ts
  var up3 = (s) => esc2(String(s ?? "").toUpperCase());
  function previewVideo(m2, p, tz, a, still = false) {
    const time = new Intl.DateTimeFormat("en-GB", { hour: "2-digit", minute: "2-digit", timeZone: tz }).format(new Date(m2.kickoff));
    const L = 5;
    const scenes = [];
    const S = (i, last) => still ? "" : last ? `animation:sceneIn .5s ${(0.7 + i * L).toFixed(2)}s both` : scene(0.7 + i * L, 0.7 + (i + 1) * L);
    scenes.push({ html: `<div class="duel">${crest2(a, m2.home, "width:330px;height:330px")}<div class="vs c">VS</div>${crest2(a, m2.away, "width:330px;height:330px")}</div>
<div class="names c"><span>${up3(m2.home.name)}</span><span>${up3(m2.away.name)}</span></div>
<div class="ko"><span class="pill">${esc2(time)}</span><div class="kl">Kick-off</div></div>` });
    const dots = (f) => (f || "").split("").map((c) => `<i class="f ${c}">${c}</i>`).join("") || `<span class="kl">no data</span>`;
    if (p.form.home || p.form.away) scenes.push({ html: `<div class="h c">FORM <span>LAST 5</span></div>
<div class="frow">${crest2(a, m2.home, "width:110px;height:110px")}<div><div class="tn">${esc2(m2.home.name)}</div><div class="fs">${dots(p.form.home)}</div></div></div>
<div class="frow">${crest2(a, m2.away, "width:110px;height:110px")}<div><div class="tn">${esc2(m2.away.name)}</div><div class="fs">${dots(p.form.away)}</div></div></div>` });
    if (p.h2h.length) scenes.push({ html: `<div class="h c">LAST <span>MEETINGS</span></div>
<div class="h2h">${p.h2h.map((h) => `<div class="hr"><span class="dt">${esc2(h.date.slice(0, 4))}</span><span class="t r">${esc2(h.home)}</span><b class="c">${h.homeGoals}-${h.awayGoals}</b><span class="t">${esc2(h.away)}</span></div>`).join("")}</div>` });
    const ss = p.season;
    const row = (label, h, w, lowerIsBetter = false, k = 0) => {
      const hb = lowerIsBetter ? h < w : h > w, wb = lowerIsBetter ? w < h : w > h;
      return `<div class="sr" style="${still ? "" : `animation:fadeUp .5s ${(0.9 + scenes.length * L + k * 0.15).toFixed(2)}s both`}"><b class="${hb ? "g" : ""}">${h}</b><span>${label}</span><b class="${wb ? "g" : ""}">${w}</b></div>`;
    };
    scenes.push({ html: ss ? `<div class="h c">THIS <span>SEASON</span></div>
<div class="sh">${crest2(a, m2.home, "width:110px;height:110px")}<span>${esc2(m2.leagueName)}</span>${crest2(a, m2.away, "width:110px;height:110px")}</div>
${row("Played", ss.home.played, ss.away.played, false, 0).replace(/class="g"/g, "")}${row("Wins", ss.home.wins, ss.away.wins, false, 1)}${row("Draws", ss.home.draws, ss.away.draws, false, 2).replace(/class="g"/g, "")}${row("Losses", ss.home.losses, ss.away.losses, true, 3)}${row("Goals scored", ss.home.scored, ss.away.scored, false, 4)}${row("Goals conceded", ss.home.conceded, ss.away.conceded, true, 5)}${row("Clean sheets", ss.home.cleanSheets, ss.away.cleanSheets, false, 6)}
<div class="ask c">COMMENT YOUR SCORE \u{1F447}</div>` : `<div class="duel">${crest2(a, m2.home, "width:330px;height:330px")}<div class="vs c">VS</div>${crest2(a, m2.away, "width:330px;height:330px")}</div>
<div class="names c"><span>${up3(m2.home.name)}</span><span>${up3(m2.away.name)}</span></div>
<div class="ask c">COMMENT YOUR SCORE \u{1F447}</div>` });
    const n = scenes.length;
    const body = `<div class="title" style="font-size:130px">MATCH<br><span>PREVIEW</span></div>
${scenes.map((s, i) => still && i < n - 1 ? "" : `<div class="scene" style="${S(i, i === n - 1)}">${s.html}</div>`).join("")}`;
    const css = `
.scene{position:absolute;left:70px;right:70px;top:560px;bottom:180px}
.duel{display:flex;align-items:center;justify-content:space-between;margin-top:60px}.vs{font-weight:900;font-style:italic;font-size:120px;color:#7CE21A}
.names{display:flex;justify-content:space-between;margin-top:30px;font-weight:800;font-size:54px;line-height:1}.names span{width:44%}.names span:last-child{text-align:right}
.ko{margin-top:90px;text-align:center}.ko .pill{font-size:90px;padding:8px 40px}.kl{margin-top:16px;font-size:34px;color:#C9D1C4;font-weight:600}
.h{font-weight:900;font-style:italic;font-size:110px;line-height:1}.h span{color:#7CE21A}
.frow{display:flex;align-items:center;gap:30px;margin-top:70px}.tn{font-weight:800;font-size:50px}
.fs{display:flex;gap:14px;margin-top:14px}.f{font-style:normal;width:84px;height:84px;border-radius:50%;display:flex;align-items:center;justify-content:center;font-family:'Barlow Condensed';font-weight:800;font-size:46px}
.f.W{background:#7CE21A;color:#0A0D0A}.f.D{background:#8a8f87;color:#0A0D0A}.f.L{background:#e04a3a;color:#fff}
.h2h{margin-top:50px;display:flex;flex-direction:column;gap:18px}
.hr{display:flex;align-items:center;gap:20px;background:rgba(21,26,20,.88);border-radius:14px;padding:20px 26px;font-size:36px;font-weight:700}
.hr .dt{color:#7CE21A;width:90px}.hr .t{flex:1;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.hr .r{text-align:right}.hr b{font-size:54px;width:130px;text-align:center}
.sh{display:flex;align-items:center;justify-content:space-between;margin-top:40px;margin-bottom:10px}.sh span{font-size:34px;font-weight:700;color:#C9D1C4;text-align:center;flex:1}
.sr{display:flex;align-items:center;justify-content:space-between;background:rgba(21,26,20,.88);border-radius:14px;padding:12px 30px;margin-top:12px}
.sr span{font-size:38px;font-weight:700;color:#E6ECE1}.sr b{font-family:'Barlow Condensed';font-weight:800;font-size:58px;width:120px;text-align:center}.sr b.g{color:#7CE21A}
@keyframes fadeUp{0%{opacity:0;transform:translateY(30px)}100%{opacity:1;transform:none}}
.bar{margin-top:46px}.bl{display:flex;justify-content:space-between;font-size:44px;font-weight:700}.bl b{color:#7CE21A;font-size:60px}
.bt{margin-top:10px;height:40px;border-radius:20px;background:rgba(255,255,255,.12);overflow:hidden}.bf{height:100%;background:#7CE21A;border-radius:20px;transform-origin:left}
.ask{position:absolute;left:0;right:0;bottom:20px;text-align:center;font-weight:800;font-size:66px;color:#7CE21A}
@keyframes sceneIn{0%{opacity:0;transform:translateX(80px)}100%{opacity:1;transform:none}}
@keyframes sceneOut{0%{opacity:1;transform:none}100%{opacity:0;transform:translateX(-80px)}}
@keyframes grow{0%{transform:scaleX(0)}100%{transform:scaleX(1)}}
${still ? `*{animation-delay:-60s!important;animation-play-state:paused!important}
.title{top:230px!important;font-size:96px!important}.scene{top:440px!important;bottom:150px!important}
.h{font-size:72px}.sr{padding:2px 26px;margin-top:6px}.sr span{font-size:30px}.sr b{font-size:42px}.sh{margin-top:14px;margin-bottom:4px}.sh>*:not(span){width:72px!important;height:72px!important}.bar{margin-top:22px}.bl{font-size:38px}.bl b{font-size:50px}.bt{height:30px}
.ask{position:static;margin-top:34px;font-size:56px}` : ""}`;
    return { ...page2(a, m2.leagueName, `${m2.home.name} vs ${m2.away.name}`, body, css, 0.7 + n * L + 1.5), fps: 30 };
  }

  // src/graphics/potm.ts
  var up4 = (s) => esc2(String(s ?? "").toUpperCase());
  var d3 = (s) => `animation-delay:${s.toFixed(2)}s`;
  function potmVideo(m2, ps, a, still = false) {
    const [best, ...rest] = ps;
    const stats = (p) => [
      ["GOALS", p.goals],
      ["ASSISTS", p.assists],
      ["SHOTS ON TARGET", p.shots],
      ["KEY PASSES", p.keyPasses],
      ["DRIBBLES", p.dribbles],
      ["TACKLES", p.tackles],
      ["SAVES", p.saves]
    ].filter(([, v]) => v > 0).slice(0, 4);
    const R2 = 9;
    const body = `<div class="title" style="font-size:120px">PLAYER OF<br><span>THE MATCH</span></div>
<div class="score">${crest2(a, m2.home, "width:70px;height:70px")}<b class="c">${m2.homeGoals} - ${m2.awayGoals}</b>${crest2(a, m2.away, "width:70px;height:70px")}</div>
${a.photo ? `<div class="ph"><img src="${a.photo}" alt=""></div>` : ""}
<div class="rt pop c" style="${d3(1.6)}">${best.rating.toFixed(1)}</div>
<div class="who"><div class="nm c in" style="${d3(2)}">${up4(best.player.name)}</div><div class="tm in" style="${d3(2.3)}">${crest2(a, best.team, "width:60px;height:60px")}<span>${esc2(best.team.name)}</span></div>
<div class="st">${stats(best).map(([k, v], i) => `<div class="s pop" style="${d3(3 + i * 0.35)}"><b class="c">${v}</b><span>${k}</span></div>`).join("")}</div></div>
${rest.length ? `<div class="also" style="${still ? "" : `animation:fadeUp .5s ${R2}s both`}"><div class="h c">ALSO <span>RATED</span></div>
${rest.map((p, i) => `<div class="row inR" style="${d3(R2 + 0.4 + i * 0.3)}"><b class="c r2">${p.rating.toFixed(1)}</b><div><div class="n2">${esc2(p.player.name)}</div><div class="t2">${esc2(p.team.name)}</div></div></div>`).join("")}
<div class="ask c">AGREE? COMMENT \u{1F447}</div></div>` : ""}`;
    const css = `
.score{position:absolute;right:70px;top:290px;display:flex;align-items:center;gap:18px;font-size:60px;font-weight:800;animation:fadeUp .5s 1s both}
.ph{position:absolute;left:0;right:0;top:540px;height:830px;overflow:hidden;animation:fadeIn .8s 1s both}
.ph img{width:100%;height:100%;object-fit:cover;object-position:50% 15%;animation:zoom 12s linear both}
.ph:after{content:"";position:absolute;inset:0;background:linear-gradient(180deg,rgba(10,13,10,.5),rgba(10,13,10,0) 30%,rgba(10,13,10,.2) 55%,#0A0D0A 96%)}
.rt{position:absolute;right:70px;top:580px;width:220px;height:220px;border-radius:50%;background:#7CE21A;color:#0A0D0A;font-weight:900;font-size:110px;display:flex;align-items:center;justify-content:center;box-shadow:0 10px 40px rgba(0,0,0,.6);z-index:3}
.who{position:absolute;left:70px;right:70px;top:${a.photo ? 1130 : 860}px}
.nm{font-weight:900;font-style:italic;font-size:110px;line-height:.92}
.tm{display:flex;align-items:center;gap:18px;margin-top:20px;font-size:44px;font-weight:700}
.st{display:flex;gap:16px;margin-top:40px}.s{flex:1;background:rgba(21,26,20,.9);border-top:6px solid #7CE21A;border-radius:14px;padding:16px;text-align:center}
.s b{display:block;font-size:76px;font-weight:900;color:#7CE21A;line-height:1}.s span{font-size:22px;font-weight:700;letter-spacing:1px;color:#C9D1C4}
.also{position:absolute;left:0;right:0;top:1060px;bottom:150px;background:#0A0D0A;padding:40px 70px;z-index:4${still ? ";display:none" : ""}}
.also .h{font-weight:900;font-style:italic;font-size:80px}.also .h span{color:#7CE21A}
.row{display:flex;align-items:center;gap:30px;margin-top:30px;background:rgba(21,26,20,.9);border-radius:16px;padding:20px 28px}
.r2{width:130px;height:130px;border-radius:50%;border:5px solid #7CE21A;display:flex;align-items:center;justify-content:center;font-size:60px;font-weight:900;color:#7CE21A}
.n2{font-size:50px;font-weight:800}.t2{font-size:32px;color:#C9D1C4;font-weight:600}
.ask{margin-top:44px;text-align:center;font-weight:800;font-size:60px;color:#7CE21A}
${still ? `*{animation-delay:-60s!important;animation-play-state:paused!important}
.title{top:230px!important;font-size:96px!important}.score{top:250px;font-size:48px}
.ph{top:400px;height:620px}.rt{top:430px;width:180px;height:180px;font-size:90px}
.who{top:${a.photo ? 820 : 640}px}.nm{font-size:88px}.tm{font-size:38px;margin-top:12px}.st{margin-top:24px}.s b{font-size:60px}` : ""}`;
    return { ...page2(a, m2.leagueName, `${m2.home.name} vs ${m2.away.name}`, body, css, rest.length ? R2 + 6 : 10), fps: 30 };
  }

  // src/graphics/quiz.ts
  var up5 = (s) => esc2(String(s ?? "").toUpperCase());
  var d4 = (s) => `animation-delay:${s.toFixed(2)}s`;
  function quizVideo(q, a, still = false) {
    const i = q.info;
    const clues = [
      ["NATIONALITY", i.nationality],
      ["AGE \xB7 POSITION", [i.age, i.position].filter(Boolean).join(" \xB7 ")],
      ["LEAGUE", q.leagueName],
      ["THIS SEASON", `${i.goals ?? 0} goals \xB7 ${i.assists ?? 0} assists \xB7 ${i.apps ?? "?"} games`]
    ].filter(([, v]) => v);
    const CLUE0 = 2.4, STEP = 2.3;
    const cd0 = CLUE0 + clues.length * STEP + 0.6;
    const reveal = cd0 + 5;
    const total = reveal + 5;
    const silhouette = a.photo ? `<div class="ph"><img class="sil" src="${a.photo}" alt="">${still ? "" : `<img class="real" src="${a.photo}" alt="">`}</div>` : `<div class="ph"></div>`;
    const body = `<div class="title" style="font-size:170px">WHO<br><span>AM I?</span></div>
${silhouette}
<div class="clues">${clues.map(([k, v], n) => `<div class="clue inR" style="${d4(CLUE0 + n * STEP)}"><div class="k">${k}</div><div class="v">${esc2(v)}</div></div>`).join("")}</div>
${still ? `<div class="ask c">COMMENT YOUR ANSWER \u{1F447}</div>` : `
<div class="cd">${[5, 4, 3, 2, 1].map((n, k) => `<div class="n c" style="animation:tick 1s ${(cd0 + k).toFixed(2)}s both">${n}</div>`).join("")}</div>
<div class="ask c" style="animation:fadeUp .4s ${cd0.toFixed(2)}s both,gone .3s ${reveal.toFixed(2)}s forwards">COMMENT YOUR ANSWER \u{1F447}</div>
<div class="ans" style="${d4(reveal + 0.3)}"><div class="lbl c">IT'S</div><div class="nm c">${up5(q.player.name)}</div><div class="tm">${crest2(a, q.team, "width:76px;height:76px")}<span>${esc2(q.team.name)}</span></div></div>`}`;
    const css = `
.ph{position:absolute;z-index:3;right:60px;top:300px;width:460px;height:560px;border-radius:26px;overflow:hidden;border:4px solid #7CE21A;background:#151A14;animation:pop .6s 1.2s both}
.ph img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;object-position:50% 20%}
.sil{filter:blur(34px) grayscale(1) brightness(.55);transform:scale(1.25)}
.ph:after{content:"?";position:absolute;inset:0;display:flex;align-items:center;justify-content:center;font-family:'Barlow Condensed';font-weight:900;font-size:300px;color:#7CE21A;text-shadow:0 0 40px rgba(0,0,0,.6)${still ? "" : `;animation:gone .3s ${reveal.toFixed(2)}s forwards`}}
.real{opacity:0;z-index:2;animation:unveil .8s ${reveal.toFixed(2)}s both}
.q{display:flex;align-items:center;justify-content:center;font-size:400px;font-weight:900;color:#7CE21A}
.clues{position:absolute;left:70px;right:70px;top:920px;display:flex;flex-direction:column;gap:22px}
.clue{background:rgba(21,26,20,.88);border-left:10px solid #7CE21A;border-radius:14px;padding:18px 28px}
.clue .k{font-family:'Barlow Condensed';font-weight:800;font-size:32px;letter-spacing:3px;color:#7CE21A}.clue .v{font-weight:700;font-size:48px;line-height:1.1}
.cd{position:absolute;left:70px;top:620px;width:300px;height:300px}
.cd .n{position:absolute;inset:0;border-radius:50%;background:#7CE21A;color:#0A0D0A;font-weight:900;font-size:220px;display:flex;align-items:center;justify-content:center;opacity:0}
.ask{position:absolute;left:70px;right:70px;bottom:190px;text-align:center;font-weight:800;font-size:64px;color:#7CE21A${still ? "" : ";opacity:0"}}
.ans{position:absolute;left:0;right:0;top:880px;bottom:160px;background:#0A0D0A;padding:60px 70px;z-index:4;animation:fadeUp .5s both}
.ans .lbl{font-weight:800;font-size:60px;color:#7CE21A;letter-spacing:4px}.ans .nm{font-weight:900;font-style:italic;font-size:130px;line-height:.92;margin-top:10px}
.ans .tm{display:flex;align-items:center;gap:20px;margin-top:34px;font-weight:700;font-size:48px}
@keyframes tick{0%{opacity:0;transform:scale(1.6)}15%{opacity:1;transform:scale(1)}85%{opacity:1;transform:scale(1)}100%{opacity:0;transform:scale(.8)}}
@keyframes unveil{0%{opacity:0;transform:scale(1.15)}100%{opacity:1;transform:none}}
@keyframes gone{0%{opacity:1}100%{opacity:0}}
${still ? `*{animation-delay:-60s!important;animation-play-state:paused!important}
.ph{top:250px;width:400px;height:480px}
.clues{top:780px;display:grid;grid-template-columns:1fr 1fr;gap:16px}.clue{padding:14px 22px}.clue .v{font-size:40px}
.ask{bottom:200px;font-size:58px}` : ""}`;
    return { ...page2(a, "QUIZ", q.leagueName, body, css, total), fps: 30 };
  }

  // src/graphics/footvora-skin.ts
  var RED = "#F0222B";
  var INK2 = "#0B0B0E";
  var FOOTVORA_THEME = {
    accent: RED,
    accent2: "#7A0A10",
    bg: INK2,
    text: "#FFFFFF",
    muted: "#D4D4DA",
    heading: "Saira Condensed",
    body: "Inter",
    background: "diagonal",
    tagline: "Football News",
    radius: 0
  };
  var SKIN = `<style data-footvora>
body[data-video] .bg{inset:0!important;animation:none!important;background:
  linear-gradient(118deg,transparent 0 64%,rgba(240,34,43,.85) 64% 71%,transparent 71% 74%,rgba(240,34,43,.35) 74% 76.5%,transparent 76.5%),
  linear-gradient(118deg,rgba(240,34,43,.25) 0 6%,transparent 6%),
  radial-gradient(ellipse 90% 60% at 50% 110%,rgba(240,34,43,.35),transparent 70%),${INK2}!important}
body[data-video] .glow,body[data-video] .orb,body[data-video] .bigword,body[data-video] .grade,body[data-video] .rays{display:none!important}
body[data-video] .bgph{filter:grayscale(1) contrast(1.25) brightness(.8)!important}
body[data-video] .bgsh{background:linear-gradient(180deg,rgba(11,11,14,.55),rgba(11,11,14,.8) 45%,${INK2} 85%)!important}
body[data-video] .wipe{background:#fff!important}
body[data-video] .top{justify-content:center!important;gap:26px}
body[data-video] .top img{width:110px!important;height:110px!important}
body[data-video] .league{text-align:left;flex:none;max-width:none!important;width:auto!important}
body[data-video] .ftb{bottom:120px!important}
body[data-video] .league .a{display:inline-block;background:${RED};color:#fff;padding:4px 18px;transform:skewX(-12deg);letter-spacing:3px}
body[data-video] .league .b{margin-top:6px;color:#fff;white-space:nowrap;overflow:visible!important;max-width:none!important}
body[data-video] .title{text-align:center;font-style:normal;text-transform:uppercase;letter-spacing:2px}
body[data-video]:has(.who) .title,body[data-video]:has(.clues) .title{text-align:left}
body[data-video] .foot{bottom:290px!important}
/* pictures (no safe zone): the band would cover the content at the bottom */
body[data-video]:not(:has(.safe)) .foot{display:none!important}
body[data-video] .title span{display:inline-block;background:${RED};color:#fff;padding:0 24px;margin-top:10px;transform:skewX(-10deg)}
body[data-video] .row,body[data-video] .rr{background:#fff!important;color:${INK2}!important;border-radius:0!important;border-left:12px solid ${RED};box-shadow:0 10px 24px rgba(0,0,0,.45)}
body[data-video] .row .t,body[data-video] .rr .t,body[data-video] .rr .sc{color:${INK2}!important}
body[data-video] .pill{background:${RED}!important;color:#fff!important;border-radius:0!important;transform:skewX(-10deg)}
body[data-video] .lg{display:inline-block;align-self:flex-start;background:#fff;color:${INK2}!important;padding:0 16px;transform:skewX(-12deg)}
body[data-video] .crest{border-radius:14px!important;background:#fff!important;border:3px solid ${RED}!important;color:${INK2}}
body[data-video] .bar{background:#fff!important;color:${INK2}!important;border:none!important;border-radius:0!important;border-bottom:10px solid ${RED}!important}
body[data-video] .bar .team,body[data-video] .bar .score{color:${INK2}!important}
body[data-video] .ft span,body[data-video] .ftb span{background:#fff!important;color:${RED}!important;border-radius:0!important;transform:skewX(-10deg)}
body[data-video] .counter{background:${RED};color:#fff!important;padding:2px 16px}
body[data-video] .foot{background:${RED};border:none!important;padding:14px 30px!important;clip-path:polygon(0 0,100% 0,96% 100%,0 100%)}
body[data-video] .foot .l span{color:${INK2}!important}body[data-video] .foot .r{color:#fff!important}
body[data-video] .credit{color:rgba(255,255,255,.6)!important}
@keyframes slideR{0%{transform:translateY(-36px) scale(.92);opacity:0}100%{transform:none;opacity:1}}
@keyframes fadeUp{0%{transform:scale(.85);opacity:0}100%{transform:none;opacity:1}}
@keyframes sceneIn{0%{opacity:0;transform:scale(1.12)}100%{opacity:1;transform:none}}
@keyframes sceneOut{0%{opacity:1;transform:none}100%{opacity:0;transform:scale(.9)}}
@keyframes slam{0%{transform:translateY(-120px);opacity:0}100%{transform:none;opacity:1}}
</style>`;
  function footvoraWith(html, yallaLogo, fvLogo) {
    return (yallaLogo ? html.split(yallaLogo).join(fvLogo) : html).replace(/YALLA<span>90<\/span>/g, "FOOT<span>VORA</span>").replace(/YALLA 90/g, "FOOTVORA").replace(/Football Never Stops/g, "Football News").replace(/<\/body>/, SKIN + "</body>");
  }

  // dashboard/preview-entry.ts
  var t = (id, name, short) => ({ id, name, short });
  var at = (h) => new Date(Date.UTC(2026, 11, 5, h - 3, 0)).toISOString();
  var m = (id, ln, home, away, h, hg = 0, ag = 0) => ({ id, league: "39", leagueName: ln, round: "Matchday 15", venue: "Old Trafford", kickoff: at(h), status: "finished", home, away, homeGoals: hg, awayGoals: ag });
  var MU = t("1", "Manchester United", "MUN");
  var LIV = t("2", "Liverpool", "LIV");
  var RM = t("3", "Real Madrid", "RMA");
  var BAR = t("4", "Barcelona", "BAR");
  var BAY = t("5", "Bayern Munich", "BAY");
  var BVB = t("6", "Dortmund", "BVB");
  var goal = { id: "e", matchId: "1", type: "goal", minute: 67, team: "home", player: { name: "Bruno Fernandes" }, assist: { name: "Amad Diallo" } };
  var KINDS = ["fixtures", "lineups", "goal", "fulltime", "standings", "scorers", "news", "preview", "potm", "quiz", "results_roundup", "news_roundup", "poll"];
  function imageHtml(kind, a) {
    const big = m("1", "Premier League", MU, LIV, 19, 2, 1);
    const html = {
      fixtures: () => fixturesTemplate("Saturday 5 December", [m("1", "Premier League", MU, LIV, 19), m("2", "La Liga", RM, BAR, 22), m("3", "Bundesliga", BAY, BVB, 17)], "Asia/Baghdad", a),
      goal: () => goalTemplate(big, goal, a),
      fulltime: () => fulltimeTemplate(big, [goal, { ...goal, minute: 23, player: { name: "Rasmus Hojlund" } }, { ...goal, team: "away", minute: 81, player: { name: "Mohamed Salah" } }], "Bruno Fernandes", a),
      standings: () => standingsTemplate("Premier League", [MU, LIV, RM, BAR, BAY, BVB].map((x, i) => ({ rank: i + 1, team: x, played: 15, points: 36 - i * 3, goalDiff: 20 - i * 4 })), a),
      scorers: () => leadersTemplate("Premier League", "TOP SCORERS", [["Erling Haaland", "Man City", 17], ["Mohamed Salah", "Liverpool", 13], ["Bruno Fernandes", "Man United", 10], ["Bukayo Saka", "Arsenal", 9], ["Cole Palmer", "Chelsea", 9]].map(([n, c, v], i) => ({ rank: i + 1, player: { name: n }, team: t(String(i), c, ""), value: v })), a),
      lineups: () => lineupsTemplate(big, [MU, LIV].map((x) => ({ team: x, formation: "4-3-3", coach: "Coach Name", players: Array.from({ length: 11 }, (_, i) => ({ name: ["Andre Onana", "Diogo Dalot", "Harry Maguire", "Lisandro Martinez", "Luke Shaw", "Kobbie Mainoo", "Manuel Ugarte", "Amad Diallo", "Bruno Fernandes", "Alejandro Garnacho", "Rasmus Hojlund"][i], number: i + 1 })) })), "Asia/Baghdad", a),
      news: () => newsTemplate("Barcelona agree new deal with Lamine Yamal", "FC Barcelona", a),
      poll: () => pollTemplate({ ...big, status: "scheduled", homeGoals: 0, awayGoals: 0 }, "Asia/Baghdad", a)
    }[kind];
    return html ? html() : "";
  }
  var pred = {
    percent: { home: 0, draw: 0, away: 0 },
    advice: "",
    form: { home: "WWDLW", away: "WLWWD" },
    h2h: [{ date: "2026-03-01", home: "Liverpool", away: "Manchester United", homeGoals: 2, awayGoals: 2 }, { date: "2025-10-12", home: "Manchester United", away: "Liverpool", homeGoals: 1, awayGoals: 3 }],
    season: { home: { played: 15, wins: 9, draws: 3, losses: 3, scored: 28, conceded: 15, cleanSheets: 6 }, away: { played: 15, wins: 10, draws: 2, losses: 3, scored: 31, conceded: 17, cleanSheets: 5 } }
  };
  var rated = (name, team, rating, goals = 0, assists = 0) => ({ player: { name }, team, rating, minutes: 90, position: "M", goals, assists, shots: 4, keyPasses: 3, dribbles: 2, tackles: 2, saves: 0 });
  function videoHtml(kind, a, b) {
    const big = m("1", "Premier League", MU, LIV, 19, 2, 1);
    const goals = [goal, { ...goal, minute: 23, player: { name: "Rasmus Hojlund" } }, { ...goal, team: "away", minute: 81, player: { name: "Mohamed Salah" } }];
    const v = {
      fixtures: () => fixturesVideo("Saturday 5 December", [m("1", "Premier League", MU, LIV, 19), m("2", "La Liga", RM, BAR, 22), m("3", "Bundesliga", BAY, BVB, 17)], "Asia/Baghdad", a).html,
      goal: () => goalVideoHtml(big, goal, a),
      fulltime: () => fulltimeVideo(big, goals, "Bruno Fernandes", a, { possession: [54, 46], shots: [14, 11], onTarget: [6, 4], corners: [6, 4], xg: [1.9, 1.2] }).html,
      lineups: () => lineupsVideo(big, [MU, LIV].map((x) => ({ team: x, formation: "4-3-3", coach: "Coach Name", players: Array.from({ length: 11 }, (_, i) => ({ name: ["Andre Onana", "Diogo Dalot", "Harry Maguire", "Lisandro Martinez", "Luke Shaw", "Kobbie Mainoo", "Manuel Ugarte", "Amad Diallo", "Bruno Fernandes", "Alejandro Garnacho", "Rasmus Hojlund"][i], number: i + 1 })) })), "Asia/Baghdad", a).html,
      standings: () => standingsVideo("Premier League", [MU, LIV, RM, BAR, BAY, BVB].map((x, i) => ({ rank: i + 1, team: x, played: 15, points: 36 - i * 3, goalDiff: 20 - i * 4 })), a).html,
      scorers: () => leadersVideo("Premier League", "TOP SCORERS", [["Erling Haaland", "Man City", 17], ["Mohamed Salah", "Liverpool", 13], ["Bruno Fernandes", "Man United", 10]].map(([n, c, v2], i) => ({ rank: i + 1, player: { name: n }, team: t(String(i), c, ""), value: v2 })), a).html,
      news: () => newsVideo("Barcelona agree new deal with Lamine Yamal", "FC Barcelona", a).html,
      preview: () => previewVideo({ ...big, status: "scheduled" }, pred, "Asia/Baghdad", a).html,
      potm: () => potmVideo(big, [rated("Bruno Fernandes", MU, 8.9, 1, 1), rated("Mohamed Salah", LIV, 7.8, 1), rated("Kobbie Mainoo", MU, 7.6)], a).html,
      quiz: () => quizVideo({ leagueName: "Premier League", player: { name: "Bukayo Saka" }, team: t("9", "Arsenal", "ARS"), info: { nationality: "England", age: 25, position: "Attacker", apps: 15, goals: 7, assists: 6 } }, a).html,
      results_roundup: () => (b ? resultsRoundupVideoB : resultsRoundupVideo)("Saturday 5 December", [
        { match: big, goals },
        { match: m("2", "La Liga", RM, BAR, 22, 3, 3), goals: [] },
        { match: m("3", "Bundesliga", BAY, BVB, 17, 4, 0), goals: [] }
      ], a).html,
      news_roundup: () => (b ? newsRoundupVideoB : newsRoundupVideo)("Saturday 5 December", [
        { headline: "Barcelona agree new deal with Lamine Yamal", summary: "The forward signs until 2031.", source: "FC Barcelona" },
        { headline: "Liverpool confirm Alisson injury", summary: "The goalkeeper is out for three weeks.", source: "Liverpool FC" },
        { headline: "Bayern sign young defender", summary: "A five-year contract.", source: "FC Bayern" }
      ], a).html
    }[kind];
    return v ? v() : "";
  }
  function sample(kind, logo, theme, opts = {}) {
    const a = { logo, crests: {} };
    const fv = opts.skin === "footvora";
    let html = opts.video ? videoHtml(kind, a, fv) : imageHtml(kind, a);
    if (!html && !opts.video) html = videoHtml(kind, a, fv);
    if (!html) return "";
    html = applyTheme(html, theme ?? (fv ? FOOTVORA_THEME : void 0));
    if (fv) html = footvoraWith(html, logo, opts.fvLogo || logo);
    html = applyEdits(html, theme, `${kind}:${html.includes("data-video") ? "v" : "i"}`);
    return html.includes("data-video") ? safeZone(html) : html;
  }
  var hasImage = (kind) => ["fixtures", "lineups", "goal", "fulltime", "standings", "scorers", "news", "poll"].includes(kind);
  return __toCommonJS(preview_entry_exports);
})();
