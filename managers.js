// Admin: "👥 کاری بەڕێوەبەران" — what each Corporate Centre manager did on a day, who did most, and how they worked together.
(() => {
  const el = (tag, text, cls) => { const n = document.createElement(tag); if (text !== undefined && text !== null) n.textContent = text; if (cls) n.className = cls; return n; };
  const token = () => localStorage.getItem('kp_admin');
  const n = v => Number(v || 0).toLocaleString('en-US');
  const card = (title, sub) => { const c = el('div', null, 'card'); if (title) c.append(el('h2', title)); if (sub) c.append(el('p', sub, 'sub')); return c; };
  const tile = (label, v, sub, tone) => { const d = el('div'); d.style.cssText = 'background:var(--sf2);border:1px solid var(--line);border-radius:12px;padding:12px;text-align:center';
    const b = el('b', v); b.style.cssText = 'display:block;font-size:22px;' + (tone ? 'color:' + tone : ''); d.append(b, el('span', label, 'hint')); if (sub) d.append(el('div', sub, 'hint')); return d; };
  const grid = (items, min = 130) => { const g = el('div'); g.style.cssText = `display:grid;grid-template-columns:repeat(auto-fit,minmax(${min}px,1fr));gap:8px`; g.append(...items); return g; };
  const bar = (value, max, color) => { const o = el('div'); o.style.cssText = 'height:8px;background:var(--sf2);border-radius:6px;overflow:hidden;min-width:60px';
    const i = el('i'); i.style.cssText = `display:block;height:100%;width:${max ? Math.max(3, value * 100 / max) : 0}%;background:${color || 'var(--acc, #00875a)'}`; o.append(i); return o; };
  const TONE = { 'باش': '#1f9d63', 'مامناوەند': '#c98a00', 'لاواز': '#d0553b' };
  let day = '', timer = null, busy = false;

  async function load() {
    const host = document.querySelector('#v-mg');
    if (!host || busy) return;
    busy = true;
    try {
      const h = { cache: 'no-store', headers: { Authorization: 'Bearer ' + token() } };
      const [r, g, v] = await Promise.all([fetch('/api/admin/corporate/daily' + (day ? '?day=' + day : ''), h), fetch('/api/admin/growth/goals', h).catch(() => null),
        fetch('/api/admin/corporate/v2', h).catch(() => null)]);
      if (!r.ok) throw Error('هەڵە ' + r.status);
      render(host, await r.json(), g && g.ok ? await g.json() : null, v && v.ok ? await v.json() : null);
    } catch (e) {
      host.replaceChildren(controls(), Object.assign(card('نەتوانرا ڕاپۆرتەکە بهێنرێت'), {}), el('p', e.message, 'empty'));
    } finally { busy = false; }
  }

  function controls() {
    const c = card('👥 کاری بەڕێوەبەران', 'هەموو ژمارەکان لە تۆمارە ڕاستەقینەکانی ناوەندی کۆمپانیا دەژمێردرێن: کارە تەواوکراوەکان، گواستنەوەی کار لە نێوان بەشەکان و پۆستەکان. هەر ٣٠ چرکە نوێ دەبێتەوە.');
    const row = el('div'); row.style.cssText = 'display:flex;gap:8px;flex-wrap:wrap;align-items:center';
    const pick = (label, value) => { const b = el('button', label, 'btn sm' + (day === value ? '' : ' ghost')); b.type = 'button'; b.onclick = () => { day = value; load(); }; return b; };
    const y = new Date(Date.now() - 864e5); const ymd = d => d.toLocaleDateString('en-CA', { timeZone: 'Asia/Baghdad' });
    const input = el('input'); input.type = 'date'; input.value = day || ymd(new Date()); input.max = ymd(new Date());
    input.onchange = () => { day = input.value === ymd(new Date()) ? '' : input.value; load(); };
    const refresh = el('button', '↻ نوێکردنەوە', 'btn sm ghost'); refresh.type = 'button'; refresh.onclick = load;
    row.append(pick('ئەمڕۆ', ''), pick('دوێنێ', ymd(y)), input, refresh);
    c.append(row); return c;
  }

  function render(host, d, goals, v2) {
    const t = d.totals, co = d.collaboration;
    const head = controls();
    head.append(el('p', 'ڕۆژی ' + d.day + ' (کاتی بەغدا) · دوایین نوێکردنەوە ' + new Date(d.generated).toLocaleTimeString('en-GB', { timeZone: 'Asia/Baghdad', hour: '2-digit', minute: '2-digit' }), 'hint'));

    const sum = card('کورتەی ڕۆژ');
    sum.append(grid([
      tile('کاری تەواوکراو', n(t.completed), null, '#1f9d63'),
      tile('بەڕێوەبەری چالاک', n(t.active) + ' / ' + n(t.enabled)),
      tile('گواستنەوەی کار لە نێوان بەشەکان', n(t.handoffs)),
      tile('پۆستی گەیشتوو بە بڵاوکردنەوە', n(t.posts_done) + ' / ' + n(t.posts)),
      tile('کاری سەرنەکەوتوو', n(t.failed), null, t.failed ? '#d0553b' : ''),
      tile('هاوکاری', co.score + '٪', co.verdict, TONE[co.verdict]),
    ]));

    const top = card('🏆 زۆرترین کار');
    top.append(d.top ? el('p', `${d.top.role} — ${d.top.name}: ${n(d.top.completed)} کاری تەواوکراو`, 'sub') : el('p', 'ئەم ڕۆژە هێشتا هیچ بەڕێوەبەرێک کاری تەواو نەکردووە.', 'empty'));
    const max = Math.max(1, ...d.roles.map(r => r.completed));
    const list = el('div'); list.style.cssText = 'display:grid;gap:6px;margin-top:8px';
    d.roles.forEach(r => {
      const line = el('div'); line.style.cssText = 'display:grid;grid-template-columns:28px minmax(120px,190px) 1fr auto;gap:8px;align-items:center;font-size:13px' + (r.enabled ? '' : ';opacity:.5');
      line.append(el('b', '#' + r.rank), el('span', r.role + ' · ' + r.name), bar(r.completed, max, r.rank === 1 && r.completed ? '#c98a00' : null),
        el('span', `${n(r.completed)} تەواو · ${n(r.sent)} نێردراو · ${n(r.received)} وەرگیراو${r.failed ? ' · ' + n(r.failed) + ' هەڵە' : ''}${r.last_time ? ' · ' + r.last_time : ''}`, 'hint'));
      list.append(line);
    });
    top.append(list);

    const collab = card('🤝 پەیوەندی و هاوکاری نێوان بەڕێوەبەران');
    const score = el('p'); score.style.cssText = 'font-size:18px;font-weight:700;margin:0 0 6px;color:' + TONE[co.verdict];
    score.textContent = 'هاوکاری: ' + co.verdict + ' (' + co.score + '٪)';
    const reasons = el('ul'); co.reasons.forEach(x => reasons.append(el('li', x)));
    collab.append(score, reasons);
    if (d.links.length) {
      collab.append(el('h3', 'کێ کاری دایە دەستی کێ'));
      const lmax = Math.max(...d.links.map(l => l.count));
      const box = el('div'); box.style.cssText = 'display:grid;gap:6px';
      d.links.forEach(l => { const row = el('div'); row.style.cssText = 'display:grid;grid-template-columns:minmax(150px,260px) 1fr 40px;gap:8px;align-items:center;font-size:13px';
        row.append(el('span', `${l.src} (${l.src_name}) ← ${l.dst} (${l.dst_name})`), bar(l.count, lmax, '#3b82c4'), el('b', '×' + l.count)); box.append(row); });
      collab.append(box);
    } else collab.append(el('p', 'ئەم ڕۆژە هیچ کارێک لە بەشێکەوە بۆ بەشێکی تر نەگوازرایەوە.', 'empty'));
    if (d.idle.length) collab.append(el('p', '⚠️ ئەم بەڕێوەبەرانە ئەم ڕۆژە هیچ کارێکیان نەکردووە: ' + d.idle.join('، '), 'hint'));

    const people = card('📋 هەر بەڕێوەبەرێک چی کرد');
    const cards = grid(d.roles.filter(r => r.work.length || r.recommendation).map(r => {
      const c = el('div'); c.style.cssText = 'background:var(--sf2);border:1px solid var(--line);border-radius:12px;padding:12px';
      c.append(el('b', r.role + ' · ' + r.name));
      const ul = el('ul'); ul.style.cssText = 'margin:6px 0;padding-inline-start:18px;font-size:13px';
      r.work.forEach(w => ul.append(el('li', w.text + (w.count > 1 ? ' ×' + w.count : ''))));
      c.append(ul);
      if (r.recommendation) { const p = el('p', '💡 ' + r.recommendation, 'hint'); p.dir = 'auto'; c.append(p); }
      return c;
    }), 240);
    people.append(cards.children.length ? cards : el('p', 'هیچ کارێک تۆمار نەکراوە.', 'empty'));

    const time = card('🕒 هێڵی کات');
    if (d.timeline.length) {
      const ol = el('ol'); ol.style.cssText = 'list-style:none;margin:0;padding:0;display:grid;gap:4px;max-height:420px;overflow:auto;font-size:13px';
      d.timeline.forEach(x => { const li = el('li'); li.style.cssText = 'display:grid;grid-template-columns:48px 70px 1fr auto;gap:8px;padding:5px 6px;border-bottom:1px solid var(--line)';
        const s = el('span', x.state_ku, 'hint'); if (x.state === 'failed') s.style.color = '#d0553b';
        li.append(el('b', x.time), el('span', x.role), el('span', x.text), s); ol.append(li); });
      time.append(ol);
    } else time.append(el('p', 'هیچ چالاکییەک نییە.', 'empty'));

    host.replaceChildren(head, ...(v2 ? v2Cards(v2) : []), ...(goals ? growthCards(goals) : []), aiCard(d), sum, top, collab, people, time);
  }


  // ---- Managers V2: monitors, alerts, incidents, KPIs, scores, permissions
  const ICON = { CEO: '👑', COO: '⚙️', CFO: '💼', CTO: '🛠️', CMO: '📣', CDO: '🗄️', CCO: '📜', CPO: '🧩', CRO: '🛡️', EDITOR: '📰', QA: '✅', BD: '🤝' };
  const LV = { critical: ['گرنگ', '#d0553b'], warn: ['ئاگاداری', '#c98a00'], info: ['زانیاری', '#3b82c4'] };
  const tone = s => s == null ? 'var(--mute)' : s >= 80 ? '#1f9d63' : s >= 60 ? '#c98a00' : '#d0553b';
  const when = iso => iso ? new Date(iso).toLocaleString('en-GB', { timeZone: 'Asia/Baghdad', day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' }) : '';
  function v2Cards(v) {
    const out = [];
    const top = card('🚀 بەڕێوەبەرانی V2', 'هەر ٣٠ خولەک هەموو بەڕێوەبەران بەشەکەی خۆیان لە داتای ڕاستەقینەوە دەپشکنن. کێشەکان دەبنە ئەرک، کێشەی گرنگ ڕووداو دەکاتەوە و بەڕێوەبەرانی پەیوەندیدار پێکەوە لێکۆڵینەوە دەکەن. هیچ شتێک بڵاو ناکەنەوە و پارە خەرج ناکەن بێ ڕەزامەندی تۆ.');
    const crit = v.alerts.filter(a => a.level === 'critical').length;
    top.append(grid([
      tile('نمرەی کۆمپانیا', v.company == null ? '—' : v.company + '/100', null, tone(v.company)),
      tile('کێشەی گرنگ', n(crit), null, crit ? '#d0553b' : '#1f9d63'),
      tile('ئاگاداری', n(v.alerts.length - crit), null, v.alerts.length - crit ? '#c98a00' : ''),
      tile('ڕووداوی کراوە', n(v.incidents.filter(i => !i.closed).length)),
      tile('دوایین پشکنین', v.last_run ? when(v.last_run.at) : 'هێشتا نەکراوە', v.last_run ? v.last_run.checks + ' پشکنین' : ''),
    ], 140));
    out.push(top);

    const alerts = card('🔔 ئاگادارییە زیرەکەکان', 'تەنها ئەو کێشانەی پێویستیان بە سەرنجە. کاتێک چارەسەر دەبن خۆیان لادەچن و لە بیرگەدا دەمێننەوە.');
    if (v.alerts.length) v.alerts.forEach(a => { const [lab, col] = LV[a.level] || LV.info;
      const row = el('div'); row.style.cssText = `border-inline-start:4px solid ${col};background:var(--sf2);border-radius:10px;padding:10px 12px;margin-top:8px`;
      const h = el('b', `${ICON[a.role] || ''} ${a.role} · ${a.title}`); const tag = el('span', ' ' + lab, 'hint'); tag.style.color = col; h.append(tag);
      row.append(h, el('div', a.detail, 'hint'), el('div', 'لە ' + when(a.first_seen) + 'ەوە', 'hint')); alerts.append(row); });
    else alerts.append(el('p', '✓ ئێستا هیچ کێشەیەک نییە.', 'empty'));
    out.push(alerts);

    const team = card('👥 بەڕێوەبەران — نمرە، پێوەر و ئەرک');
    team.append(grid(v.roles.map(r => {
      const c = el('div'); c.style.cssText = 'background:var(--sf2);border:1px solid var(--line);border-radius:14px;padding:12px;display:grid;gap:6px;align-content:start';
      const head = el('div'); head.style.cssText = 'display:flex;justify-content:space-between;align-items:center;gap:8px';
      head.append(el('b', `${ICON[r.role]} ${r.role} V2 · ${r.name}`));
      const sc = el('b', r.score == null ? '—' : String(r.score)); sc.style.cssText = `font-size:20px;color:${tone(r.score)}`; head.append(sc);
      c.append(head);
      if (r.trend.length > 1) { const t = el('div'); t.style.cssText = 'display:flex;gap:2px;align-items:end;height:22px;direction:ltr'; t.title = 'نمرەی ٧ ڕۆژ';
        r.trend.forEach(x => { const i = el('i'); i.style.cssText = `display:block;width:8px;height:${Math.max(2, x * .22)}px;background:${tone(x)};border-radius:2px`; t.append(i); }); c.append(t); }
      r.kpis.forEach(k => { const good = k.target == null ? null : (k.better === 'down' ? k.value <= k.target : k.value >= k.target);
        const line = el('div'); line.style.cssText = 'display:flex;justify-content:space-between;gap:8px;font-size:12.5px';
        const val = el('b', (k.value == null ? '—' : n(k.value)) + (k.target != null ? ' / ' + n(k.target) : '')); if (good != null) val.style.color = good ? '#1f9d63' : '#d0553b';
        line.append(el('span', k.label), val); c.append(line); });
      r.signals.forEach(x => { const [lab, col] = LV[x.level] || LV.info; const p = el('div', '● ' + x.title, 'hint'); p.style.color = col; c.append(p); });
      const d = el('details'); d.append(el('summary', 'ئەرکەکان'), ...r.duties.map(x => el('div', '✓ ' + x, 'hint'))); c.append(d);
      return c;
    }), 250));
    out.push(team);

    const inc = card('🤝 ڕووداو و هاوکاری', 'کاتێک کێشەیەکی گرنگ دەردەکەوێت (وەک کەمبوونەوەی سەردانیکەر)، بەڕێوەبەرانی پەیوەندیدار بەشەکانی خۆیان دەپشکنن و CEO بڕیار دەدات. بڕیاری گرنگ بۆ تۆ دەمێنێتەوە.');
    if (v.incidents.length) v.incidents.forEach(i => { const box = el('div'); box.style.cssText = 'background:var(--sf2);border-radius:12px;padding:12px;margin-top:8px';
      box.append(el('b', (i.closed ? '✓ ' : '🔴 ') + i.title), el('div', 'کرایەوە ' + when(i.opened) + (i.closed ? ' · داخرا ' + when(i.closed) : ''), 'hint'));
      Object.entries(i.findings).forEach(([role, f]) => box.append(el('div', `${ICON[role] || ''} ${role}: ${f.join(' · ')}`, 'hint')));
      const c = el('p', '👑 CEO: ' + i.conclusion); c.style.cssText = 'margin:6px 0 0;font-weight:600'; box.append(c); inc.append(box); });
    else inc.append(el('p', 'هیچ ڕووداوێک تا ئێستا.', 'empty'));
    if (v.resolved.length) { inc.append(el('h3', 'دوایین کێشە چارەسەرکراوەکان (بیرگە)'));
      v.resolved.slice(0, 6).forEach(x => inc.append(el('div', `✓ ${x.role} · ${x.title} — ${when(x.first_seen)} → ${when(x.resolved)}`, 'hint'))); }
    out.push(inc);

    const perm = card('🔐 دەسەڵاتی بەڕێوەبەران', 'هەموو بەڕێوەبەران بە هەمان خشتە سنووردارن.');
    perm.append(grid([['✅ خۆیان دەیکەن', v.permissions.auto, '#1f9d63'], ['⏳ تەنها بە ڕەزامەندی تۆ', v.permissions.approval, '#c98a00'], ['⛔ هەرگیز', v.permissions.never, '#d0553b']].map(([t, xs, col]) => {
      const c = el('div'); c.style.cssText = `background:var(--sf2);border-radius:12px;padding:12px;border-top:3px solid ${col}`; c.append(el('b', t)); xs.forEach(x => c.append(el('div', '• ' + x, 'hint'))); return c; }), 200));
    const caps = el('details'); caps.append(el('summary', 'هەشت تواناکەی V2'), ...v.capabilities.map(([a, b]) => el('div', `${a} — ${b}`, 'hint'))); perm.append(caps);
    out.push(perm);
    return out;
  }

  const STATUS = { ahead: ['لە پێش ئامانج', '#1f9d63'], 'on-track': ['گەشە دەکات', '#3b82c4'], behind: ['لە دواوە', '#d0553b'], 'no-data': ['داتا نییە', 'var(--mute)'] };
  function growthCards(g) {
    const out = [];
    const goals = card('📈 ئامانجەکانی گەشەی ئەم هەفتە', `${g.week.from} تا ${g.week.to} بەراورد بە ${g.previous.from} تا ${g.previous.to}. ئامانج: +١٠٪ لە هەفتەی پێشوو. هەر ئامانجێک بەڕێوەبەرێکی بەرپرسی هەیە.`);
    goals.append(grid(g.kpis.map(k => {
      const [label, color] = STATUS[k.status];
      const c = el('div'); c.style.cssText = 'background:var(--sf2);border:1px solid var(--line);border-radius:12px;padding:12px;display:grid;gap:6px';
      const v = el('b', k.now == null ? '—' : n(k.now)); v.style.fontSize = '20px';
      const tgt = el('span', k.target == null ? 'ئامانج: —' : 'ئامانج: ' + n(k.target) + (k.change != null ? ` · ${k.change >= 0 ? '▲' : '▼'} ${Math.abs(k.change)}٪` : ''), 'hint');
      const st = el('span', label + ' · ' + k.owner + ' (' + k.owner_name + ')', 'hint'); st.style.color = color;
      c.append(el('span', k.label), v, bar(Math.min(100, k.progress || 0), 100, color), tgt, st); return c;
    }), 170));
    if (g.summary.length) { const ul = el('ul'); g.summary.forEach(x => ul.append(el('li', x))); goals.append(ul); }
    out.push(goals);

    const daily = card('📊 گەشەی ڕۆژانە — ١٤ ڕۆژی دوایی', 'سەردانیکەری هەر ڕۆژێک (سەوز) و ئەوانەی لە گووگڵەوە هاتوون (شین).');
    const mx = Math.max(1, ...g.series.map(x => x.visitors));
    const chart = el('div'); chart.style.cssText = 'display:grid;grid-template-columns:repeat(14,1fr);gap:4px;align-items:end;height:150px;direction:ltr';
    g.series.forEach(x => { const col = el('div'); col.style.cssText = 'display:flex;flex-direction:column;justify-content:end;height:100%;gap:2px'; col.title = `${x.day}: ${x.visitors} سەردانیکەر، ${x.google} لە گووگڵ، ${x.registrations} هەژماری نوێ`;
      const a = el('i'); a.style.cssText = `display:block;height:${x.visitors * 100 / mx}%;background:#1f9d63;border-radius:4px 4px 0 0;min-height:2px`;
      const b = el('i'); b.style.cssText = `display:block;height:${x.google * 100 / mx}%;background:#3b82c4;border-radius:2px;min-height:${x.google ? 2 : 0}px`;
      col.append(a, b); chart.append(col); });
    const axis = el('div'); axis.style.cssText = 'display:flex;justify-content:space-between;direction:ltr'; axis.append(el('span', g.series[0].day.slice(5), 'hint'), el('span', 'ئەمڕۆ', 'hint'));
    const last = g.series[g.series.length - 1], prev = g.series[g.series.length - 2];
    daily.append(chart, axis, el('p', `ئەمڕۆ تا ئێستا: ${n(last.visitors)} سەردانیکەر (دوێنێ ${n(prev.visitors)}) · ${n(last.google)} لە گووگڵ · ${n(last.registrations)} هەژماری نوێ`, 'sub'));
    out.push(daily);

    const more = card('🤖 Autonomous Growth Center', 'گووگڵ و SEO، چاودێریی ڕکابەرەکان، بازاڕە جیهانییەکان، Growth Engine و ڕاپۆرتی ڕۆژانەی CEO لەو بەشەدان.');
    const go = el('button', 'بڕۆ بۆ Autonomous Growth Center ←', 'btn sm'); go.type = 'button'; go.onclick = () => document.querySelector('[data-v="gr"]')?.click();
    more.append(go); out.push(more);

    return out;
  }

  const FIELD = { owner: 'بەرپرس', step: 'هەنگاو', page: 'پەڕە', language: 'زمان', title: 'ناونیشان', description: 'وەسف', why: 'بۆچی',
    fixture: 'یاری', ku: 'کوردی', ar: 'عەرەبی', en: 'ئینگلیزی', pt: 'پورتوگالی', es: 'ئیسپانی', hashtags: 'هاشتاگ', name: 'ناو', change: 'گۆڕانکاری', measure: 'پێوانە',
    country: 'وڵات', how_to_reach: 'چۆن بگەینە خەڵکەکەی' };
  function aiCard(d) {
    const c = card('🤖 کاری AI ـی بەڕێوەبەران — ئەمڕۆ', 'هەر بەڕێوەبەرێک ڕۆژانە یەک کاری گەشە بە AI دەکات (دوای کاتژمێر ١٠ ـی بەیانی). ئەمانە پێشنیارن؛ هیچ شتێک بە خۆکاری لە سایتەکەدا ناگۆڕدرێت. تێچووی AI ـی ئەمڕۆ: $' + ((d.ai_cost_micro_usd || 0) / 1e6).toFixed(4));
    if (!d.ai || !d.ai.length) { c.append(el('p', 'ئەمڕۆ هێشتا هیچ کارێکی AI نەکراوە. دوای پشتڕاستکردنەوەی بودجە لە «مۆدێل و بەکارهێنان»، لە کاتژمێر ١٠ ـی بەیانییەوە دەست پێ دەکەن.', 'empty')); return c; }
    d.ai.forEach(job => {
      const box = el('div'); box.style.cssText = 'background:var(--sf2);border:1px solid var(--line);border-radius:12px;padding:12px;margin-top:8px';
      box.append(el('b', job.role + ' · ' + job.title + (job.cost_micro_usd != null ? ' · $' + (job.cost_micro_usd / 1e6).toFixed(4) : '')));
      if (job.state !== 'completed' || !job.result) { box.append(el('p', 'نەکرا: ' + (job.reason || job.state), 'hint')); c.append(box); return; }
      job.result.items.forEach(item => {
        const it = el('div'); it.style.cssText = 'border-top:1px solid var(--line);margin-top:8px;padding-top:8px;display:grid;gap:3px;font-size:13px';
        Object.entries(item).forEach(([k, v]) => { const line = el('div'); line.dir = 'auto';
          const label = el('b', (FIELD[k] || k) + ': '); line.append(label, document.createTextNode(Array.isArray(v) ? v.join(' ') : String(v)));
          if (['ku', 'ar', 'en', 'pt', 'es', 'title', 'description'].includes(k)) { const cp = el('button', 'کۆپی', 'btn sm ghost'); cp.type = 'button'; cp.style.marginInlineStart = '6px';
            cp.onclick = () => navigator.clipboard?.writeText(String(v)).then(() => { cp.textContent = '✓'; }); line.append(cp); }
          it.append(line); });
        box.append(it);
      });
      if (job.result.customer_ideas?.length) { box.append(el('h3', 'ڕێگای دۆزینەوەی مشتەری')); const ul = el('ul'); job.result.customer_ideas.forEach(x => ul.append(el('li', x))); box.append(ul); }
      c.append(box);
    });
    return c;
  }

  window.loadManagers = () => {
    load();
    clearInterval(timer);
    timer = setInterval(() => { const host = document.querySelector('#v-mg'); if (host && !host.hidden && !document.hidden && !day) load(); else if (!host || host.hidden) clearInterval(timer); }, 30000);
  };
})();
