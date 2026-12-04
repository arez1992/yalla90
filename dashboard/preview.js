"use strict";
var Y90 = (() => {
  var __defProp = Object.defineProperty;
  var __getOwnPropDesc = Object.getOwnPropertyDescriptor;
  var __getOwnPropNames = Object.getOwnPropertyNames;
  var __hasOwnProp = Object.prototype.hasOwnProperty;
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

  // dashboard/preview-entry.ts
  var preview_entry_exports = {};
  __export(preview_entry_exports, {
    DEFAULT_THEME: () => DEFAULT_THEME,
    FONTS: () => FONTS,
    KINDS: () => KINDS,
    sample: () => sample
  });

  // src/graphics/templates.ts
  var esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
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
.crest img{width:70px;height:70px;object-fit:contain}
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
  var crest = (a, id, short) => `<div class="crest">${a.crests[id] ? `<img src="${a.crests[id]}" alt="">` : esc(short)}</div>`;
  var scoreBar = (m2, a) => `<div class="bar"><div class="team">${crest(a, m2.home.id, m2.home.short)}${esc(m2.home.name)}</div><div class="score">${m2.homeGoals}<span>\u2013</span>${m2.awayGoals}</div><div class="team" style="justify-content:flex-end">${esc(m2.away.name)}${crest(a, m2.away.id, m2.away.short)}</div></div>`;
  var background = (a) => a.photo ? `<img class="photo" src="${a.photo}" alt=""><div class="shade"></div>` : `<div class="bg"></div>`;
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
  function fixturesTemplate(dateLabel, matches, tz, a) {
    const byLeague = /* @__PURE__ */ new Map();
    for (const m2 of matches) byLeague.set(m2.leagueName, [...byLeague.get(m2.leagueName) ?? [], m2]);
    const time = (iso) => new Intl.DateTimeFormat("en-GB", { hour: "2-digit", minute: "2-digit", timeZone: tz }).format(new Date(iso));
    const fs = matches.length > 8 ? 36 : 46;
    const rows = [...byLeague].map(([lg, ms]) => `<div class="lg">${upper(lg)}</div>` + ms.map((m2) => `<div class="row"><div class="c" style="font-weight:700;font-size:${fs}px;text-align:right">${esc(m2.home.name)}</div><div class="pill" style="text-align:center;font-size:36px">${time(m2.kickoff)}</div><div class="c" style="font-weight:700;font-size:${fs}px">${esc(m2.away.name)}</div></div>`).join("")).join("");
    return page(`<div class="bg"></div><div class="content">${top(a, "MATCH DAY", dateLabel)}
<div class="c" style="margin-top:40px;font-style:italic;font-weight:900;font-size:112px;line-height:1">TODAY'S <span style="color:#7CE21A">MATCHES</span></div>
<div style="margin-top:28px;display:flex;flex-direction:column;gap:12px">${rows}<div style="font-weight:600;font-size:22px;color:#C9D1C4;margin-top:4px">Kick-off times: Baghdad (UTC+3)</div></div>
<div style="margin-top:auto"></div>${foot}</div>`);
  }
  function standingsTemplate(leagueName, rows, a) {
    const r = rows.slice(0, 10).map((s) => `<div style="display:grid;grid-template-columns:60px 70px 1fr 90px 90px 100px;align-items:center;gap:12px;background:rgba(255,255,255,${s.rank <= 4 ? ".1" : ".05"});border-radius:10px;padding:10px 20px;font-size:34px;font-weight:600">
<div class="c" style="font-weight:800;color:#7CE21A">${s.rank}</div>${crest(a, s.team.id, s.team.short).replace('class="crest"', 'class="crest" style="width:56px;height:56px;font-size:20px;border-width:2px"')}<div class="c" style="font-weight:700;font-size:38px">${esc(s.team.name)}</div><div style="text-align:center">${s.played}</div><div style="text-align:center">${s.goalDiff > 0 ? "+" : ""}${s.goalDiff}</div><div class="c" style="text-align:center;font-weight:800;font-size:40px">${s.points}</div></div>`).join("");
    return page(`<div class="bg"></div><div class="content">${top(a, leagueName.toUpperCase(), "Top 10")}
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
  function newsTemplate(headline, source, a, emblem) {
    return page(`${background(a)}${emblemFill(a, emblem)}<div class="content">${top(a, "BREAKING NEWS", source)}
<div style="margin-top:auto"><div class="pill" style="display:inline-block;font-size:34px">NEWS</div>
<div class="c" style="margin-top:24px;margin-bottom:36px;font-weight:800;font-size:${headline.length > 40 ? 88 : 110}px;line-height:.98">${upper(headline)}</div></div>${foot}</div>`);
  }
  function lineupsTemplate(m2, lineups, tz, a) {
    const time = new Intl.DateTimeFormat("en-GB", { hour: "2-digit", minute: "2-digit", timeZone: tz }).format(new Date(m2.kickoff));
    const col = (l) => `<div style="display:flex;flex-direction:column;gap:8px">
<div style="display:flex;align-items:center;gap:14px">${crest(a, l.team.id, l.team.short).replace('class="crest"', 'class="crest" style="width:72px;height:72px;font-size:24px"')}<div><div class="c" style="font-weight:800;font-size:38px;line-height:1">${esc(l.team.name)}</div><div style="color:#7CE21A;font-weight:700;font-size:24px">${esc(l.formation ?? "")}</div></div></div>
${l.players.map((p) => `<div style="display:flex;gap:12px;align-items:center;background:rgba(255,255,255,.06);border-radius:8px;padding:6px 12px;font-size:28px;font-weight:600"><span class="c" style="color:#7CE21A;font-weight:800;width:40px">${esc(p.number ?? "")}</span>${esc(p.name)}</div>`).join("")}
${l.coach ? `<div style="font-size:22px;color:#C9D1C4;margin-top:4px">Coach: ${esc(l.coach)}</div>` : ""}</div>`;
    return page(`<div class="bg"></div><div class="content">${top(a, m2.leagueName.toUpperCase(), time + " Baghdad")}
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
    const extra = `<style>.bg{background:${bgCss}!important}.bar{border-radius:${t2.radius}px}.row,.pill{border-radius:${Math.round(t2.radius * 0.7)}px}</style></head>`;
    return html.replace(/<link href="https:\/\/fonts\.googleapis\.com[^>]+>/, link).replace(/#7CE21A/gi, t2.accent).replace(/124,226,26/g, a).replace(/#0A0D0A/gi, t2.bg).replace(/10,13,10/g, b).replace(/#d5dccf|#C9D1C4/gi, t2.muted).replace(/color:#fff\b/g, `color:${t2.text}`).replace(/'Barlow Condensed'/g, `'${t2.heading}'`).replace(/font-family:Barlow,sans-serif/, `font-family:'${t2.body}',sans-serif`).replace("Football Never Stops", esc(t2.tagline)).replace("</head>", extra);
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
  var KINDS = ["fixtures", "lineups", "goal", "fulltime", "standings", "scorers", "news"];
  function sample(kind, logo, theme) {
    const a = { logo, crests: {} };
    const big = m("1", "Premier League", MU, LIV, 19, 2, 1);
    const html = {
      fixtures: () => fixturesTemplate("Saturday 5 December", [m("1", "Premier League", MU, LIV, 19), m("2", "La Liga", RM, BAR, 22), m("3", "Bundesliga", BAY, BVB, 17)], "Asia/Baghdad", a),
      goal: () => goalTemplate(big, goal, a),
      fulltime: () => fulltimeTemplate(big, [goal, { ...goal, minute: 23, player: { name: "Rasmus Hojlund" } }, { ...goal, team: "away", minute: 81, player: { name: "Mohamed Salah" } }], "Bruno Fernandes", a),
      standings: () => standingsTemplate("Premier League", [MU, LIV, RM, BAR, BAY, BVB].map((x, i) => ({ rank: i + 1, team: x, played: 15, points: 36 - i * 3, goalDiff: 20 - i * 4 })), a),
      scorers: () => leadersTemplate("Premier League", "TOP SCORERS", [["Erling Haaland", "Man City", 17], ["Mohamed Salah", "Liverpool", 13], ["Bruno Fernandes", "Man United", 10], ["Bukayo Saka", "Arsenal", 9], ["Cole Palmer", "Chelsea", 9]].map(([n, c, v], i) => ({ rank: i + 1, player: { name: n }, team: t(String(i), c, ""), value: v })), a),
      lineups: () => lineupsTemplate(big, [MU, LIV].map((x) => ({ team: x, formation: "4-3-3", coach: "Coach Name", players: Array.from({ length: 11 }, (_, i) => ({ name: ["Andre Onana", "Diogo Dalot", "Harry Maguire", "Lisandro Martinez", "Luke Shaw", "Kobbie Mainoo", "Manuel Ugarte", "Amad Diallo", "Bruno Fernandes", "Alejandro Garnacho", "Rasmus Hojlund"][i], number: i + 1 })) })), "Asia/Baghdad", a),
      news: () => newsTemplate("Barcelona agree new deal with Lamine Yamal", "FC Barcelona", a)
    }[kind] ?? (() => "");
    return applyTheme(html(), theme);
  }
  return __toCommonJS(preview_entry_exports);
})();
