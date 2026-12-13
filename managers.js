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
      const r = await fetch('/api/admin/corporate/daily' + (day ? '?day=' + day : ''), { cache: 'no-store', headers: { Authorization: 'Bearer ' + token() } });
      if (!r.ok) throw Error('هەڵە ' + r.status);
      render(host, await r.json());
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

  function render(host, d) {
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

    host.replaceChildren(head, sum, top, collab, people, time);
  }

  window.loadManagers = () => {
    load();
    clearInterval(timer);
    timer = setInterval(() => { const host = document.querySelector('#v-mg'); if (host && !host.hidden && !document.hidden && !day) load(); else if (!host || host.hidden) clearInterval(timer); }, 30000);
  };
})();
