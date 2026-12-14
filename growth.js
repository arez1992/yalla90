// Admin: YALLA90 Growth Center + its keys in "Settings & API".
(() => {
  const el = (tag, text, cls) => { const n = document.createElement(tag); if (text !== undefined && text !== null) n.textContent = text; if (cls) n.className = cls; return n; };
  const token = () => localStorage.getItem('kp_admin');
  async function call(url, method = 'GET', body) {
    const r = await fetch(url, { method, cache: 'no-store', headers: { Authorization: 'Bearer ' + token(), ...(body ? { 'Content-Type': 'application/json' } : {}) },
      body: body ? JSON.stringify(body) : undefined });
    let d = {}; try { d = await r.json(); } catch (e) {}
    if (!r.ok) throw Error(typeof d.detail === 'string' ? d.detail : 'هەڵە ' + r.status);
    return d;
  }
  const n = v => v == null ? '—' : Number(v).toLocaleString('en-US');
  const card = (title, sub) => { const c = el('div', null, 'card'); if (title) c.append(el('h2', title)); if (sub) c.append(el('p', sub, 'sub')); return c; };
  const grid = items => { const g = el('div'); g.style.cssText = 'display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:8px'; g.append(...items); return g; };
  const tile = (label, v, sub, tone) => { const d = el('div'); d.style.cssText = 'background:var(--sf2);border:1px solid var(--line);border-radius:12px;padding:12px;text-align:center';
    const b = el('b', v); b.style.cssText = 'display:block;font-size:22px;' + (tone ? 'color:' + tone : ''); d.append(b, el('span', label, 'hint')); if (sub) d.append(el('div', sub, 'hint')); return d; };
  const table = (head, rows) => { const wrap = el('div'); wrap.style.overflowX = 'auto'; const t = el('table'); t.style.cssText = 'width:100%;border-collapse:collapse;font-size:13px';
    const tr = el('tr'); head.forEach(h => { const th = el('th', h); th.style.cssText = 'text-align:start;padding:8px 6px;border-bottom:1px solid var(--line);color:var(--mute);font-weight:600'; tr.append(th); }); t.append(tr);
    rows.forEach(r => { const row = el('tr'); r.forEach(v => { const td = el('td', v); td.style.cssText = 'padding:8px 6px;border-bottom:1px solid var(--line)'; row.append(td); }); t.append(row); });
    wrap.append(t); return wrap; };
  const empty = text => el('p', text, 'empty');
  const delta = (a, b) => (a == null || !b) ? '' : (a >= b ? '▲ ' : '▼ ') + Math.abs(Math.round((a - b) * 100 / b)) + '%';
  const ROLE = { CEO: 'CEO', CMO: 'بازاڕگەری (CMO)', EDITOR: 'نووسەران (EDITOR)', CDO: 'داتا (CDO)', CTO: 'تەکنیکی (CTO)', BD: 'گەشەپێدانی بازرگانی (BD)', CPO: 'بەرهەم (CPO)', CFO: 'دارایی (CFO)' };
  const SRC = { tiktok: 'TikTok', instagram: 'Instagram', facebook: 'Facebook', whatsapp: 'WhatsApp', telegram: 'Telegram', youtube: 'YouTube', x: 'X', google: 'Google', direct: 'ڕاستەوخۆ', bing: 'Bing', other: 'تر', campaign: 'کەمپەین', yandex: 'Yandex' };

  // ---------------------------------------------------------------- Settings & API card
  function settingsCard() {
    const host = document.querySelector('#v-se');
    if (!host || host.querySelector('#growthKeys')) return;
    const c = card('🤖 Autonomous Growth Center — Google', 'Search Console و PageSpeed Insights بەخۆڕایین. کلیلەکان بە شێوەی کۆدکراو (encrypted) هەڵدەگیرێن و هەرگیز دووبارە پیشان نادرێنەوە.');
    c.id = 'growthKeys';
    const st = el('div', '…', 'res');
    const help = el('details'); help.append(el('summary', 'چۆن Search Console ببەستمەوە؟ (٥ هەنگاو)'));
    const ol = el('ol'); ol.style.cssText = 'font-size:13px;line-height:1.8;margin:8px 0;padding-inline-start:20px';
    ['console.cloud.google.com ← پڕۆژەیەک دروست بکە (بەخۆڕایی).', 'APIs & Services ← Library ← «Google Search Console API» و «PageSpeed Insights API» چالاک بکە.',
     'IAM ← Service Accounts ← Create ← پاشان Keys ← Add key ← JSON. فایلێک دادەبەزێت.', 'لە Search Console ← Settings ← Users and permissions ← Add user: ئیمەیڵی service account ـەکە (client_email) بە Restricted.',
     'ناوەڕۆکی فایلی JSON ـەکە لێرە دابنێ. بۆ PageSpeed: Credentials ← Create credentials ← API key.'].forEach(t => ol.append(el('li', t)));
    help.append(ol);
    const lab = (t, input) => { const l = el('label', null, 'f'); l.append(t, input); l.style.marginTop = '10px'; return l; };
    const sa = el('textarea'); sa.rows = 4; sa.placeholder = '{"type":"service_account", ... }'; sa.dir = 'ltr'; sa.spellcheck = false; sa.autocomplete = 'off';
    sa.style.cssText = 'width:100%;font:12px ui-monospace,monospace;padding:10px;border:1px solid var(--line);border-radius:12px;background:var(--sf2);color:var(--ink)';
    const pick = el('input'); pick.type = 'file'; pick.accept = '.json,application/json'; pick.hidden = true;
    const pickBtn = el('button', '📄 هەڵبژاردنی فایلی JSON لە مۆبایل', 'btn ghost sm'); pickBtn.type = 'button'; pickBtn.style.marginTop = '8px';
    pickBtn.onclick = () => pick.click();
    pick.onchange = async () => { const f = pick.files[0]; if (!f) return;
      try { const text = await f.text(); const j = JSON.parse(text);
        if (j.type !== 'service_account' || !j.client_email) throw Error();
        sa.value = text; pickBtn.textContent = '✓ ' + j.client_email + ' — ئێستا «پاشەکەوتکردن» دابگرە'; }
      catch (e) { pickBtn.textContent = '✗ ئەمە فایلی JSON ـی Service Account نییە'; } };
    const box = el('div'); box.style.cssText = 'margin-top:14px;padding:12px;border:1px dashed var(--line);border-radius:12px';
    box.append(el('b', 'ڕێگای ٢: Sign in with Google (بێ Service Account)'), el('p', 'ئەگەر گووگڵ ڕێگەی نەدا Service Account زیاد بکەیت، Client ID و Client secret ـی OAuth لێرە دابنێ، پاشەکەوتی بکە، پاشان «Sign in with Google» دابگرە.', 'hint'));
    const cid = el('input'); cid.dir = 'ltr'; cid.autocomplete = 'off'; cid.placeholder = '…apps.googleusercontent.com';
    const csec = el('input'); csec.type = 'password'; csec.dir = 'ltr'; csec.autocomplete = 'off'; csec.placeholder = 'GOCSPX-…';
    const gbtn = el('button', 'Sign in with Google', 'btn'); gbtn.type = 'button'; gbtn.style.marginTop = '10px';
    gbtn.onclick = async () => { try { const r = await call('/api/admin/growth/oauth/url', 'POST'); location.href = r.url; } catch (e) { st.className = 'res bad'; st.textContent = e.message; } };
    const site = el('input'); site.dir = 'ltr'; site.placeholder = 'sc-domain:yalla90.app'; site.style.cssText = 'width:100%;min-height:44px;padding:0 12px;border:1px solid var(--line);border-radius:12px;background:var(--sf2);color:var(--ink);font:inherit'; cid.style.cssText = csec.style.cssText = site.style.cssText;
    const psi = el('input'); psi.type = 'password'; psi.dir = 'ltr'; psi.autocomplete = 'off'; psi.placeholder = 'AIza…';
    const rivals = el('textarea'); rivals.rows = 3; rivals.dir = 'ltr'; rivals.placeholder = 'https://www.fotmob.com/\nhttps://www.sofascore.com/';
    rivals.style.cssText = sa.style.cssText;
    const save = el('button', 'پاشەکەوتکردن و پەیوەستکردن', 'btn'); save.type = 'button';
    const clear = el('button', 'سڕینەوەی کلیلی Search Console', 'btn ghost sm'); clear.type = 'button';
    const acts = el('div', null, 'acts'); acts.style.marginTop = '12px'; acts.append(save, clear);
    c.append(st, help, lab('Service account JSON (Search Console)', sa), pickBtn, pick, (box.append(lab('OAuth Client ID', cid), lab('OAuth Client secret', csec), gbtn), box), lab('Search Console property', site), lab('PageSpeed Insights API key', psi),
      lab('ماڵپەڕی ڕکابەرەکان بۆ بەراوردی خێرایی (هەتا ٥، هەر یەکێک لە دێڕێک)', rivals),
      el('p', 'تەنها خێرایی پەڕەی سەرەکی ڕکابەرەکان لە ڕێگەی PageSpeed ـی گووگڵەوە بەراورد دەکرێت؛ هیچ داتایەکیان کۆپی ناکرێت.', 'hint'), acts);
    host.append(c);
    const show = s => {
      st.className = 'res ' + (s.gsc ? 'ok' : '');
      st.textContent = (s.gsc ? '✓ Search Console پەیوەستە (' + (s.gsc_mode === 'google_sign_in' ? 'Sign in with Google' : s.gsc_email) + ')' : '○ Search Console پەیوەست نییە') + ' · ' +
        (s.oauth && s.oauth.client ? '✓ OAuth client ' + (s.oauth.connected ? '(چوویتە ژوورەوە)' : '(هێشتا Sign in نەکراوە)') + ' · ' : '') +
        (s.psi ? '✓ کلیلی PageSpeed هەیە' : '○ کلیلی PageSpeed نییە') + (s.last_sync ? ' · دوایین نوێکردنەوە: ' + s.last_sync.replace('T', ' ').slice(0, 16) : '');
      site.value = s.site || ''; rivals.value = (s.competitors || []).join('\n');
      const errs = Object.entries(s.errors || {}); if (errs.length) { st.className = 'res bad'; st.textContent += ' · هەڵە: ' + errs.map(([k, v]) => k + ': ' + v).join(' | '); }
    };
    const load = () => call('/api/admin/growth/settings').then(show).catch(e => { st.className = 'res bad'; st.textContent = e.message; });
    save.onclick = async () => {
      const body = { gsc_site: site.value.trim(), competitors: rivals.value.split('\n').map(x => x.trim()).filter(Boolean) };
      if (sa.value.trim()) body.gsc_json = sa.value.trim();
      if (psi.value.trim()) body.psi_key = psi.value.trim();
      if (cid.value.trim() || csec.value.trim()) { body.oauth_client_id = cid.value.trim(); body.oauth_client_secret = csec.value.trim(); }
      save.disabled = true;
      try { show(await call('/api/admin/growth/settings', 'PUT', body)); sa.value = ''; psi.value = ''; cid.value = ''; csec.value = ''; st.textContent += ' · نوێکردنەوەی داتا دەستی پێکرد (١-٢ خولەک).'; }
      catch (e) { st.className = 'res bad'; st.textContent = e.message; } finally { save.disabled = false; }
    };
    clear.onclick = async () => { if (!confirm('کلیلی Search Console بسڕدرێتەوە؟')) return; try { show(await call('/api/admin/growth/settings', 'PUT', { gsc_json: '' })); } catch (e) { st.textContent = e.message; } };
    load();
  }
  document.addEventListener('corporate:section', e => { if (e.detail === 'se') settingsCard(); });
  const back = (location.hash.match(/growth-oauth=(\w+)/) || [])[1];
  if (back) { const msg = { ok: '✓ Search Console بە Sign in with Google پەیوەست بوو. داتاکان لە ١-٢ خولەکدا دێن.', cancelled: 'Sign in لابرا.', expired: 'کاتەکەی بەسەرچوو، دووبارە هەوڵ بدەرەوە.', failed: 'پەیوەستکردن سەرکەوتوو نەبوو؛ دووبارە هەوڵ بدەرەوە.' }[back];
    history.replaceState(null, '', location.pathname); if (msg) setTimeout(() => alert(msg), 600); }

  // ---------------------------------------------------------------- Growth Center
  const root = document.querySelector('#v-gr');
  if (!root) return;
  const SECTIONS = [['en', '🧠 Growth Engine'], ['ov', '📊 Growth Overview'], ['seo', '🔍 SEO Intelligence'], ['tr', '📈 Football Trends'], ['so', '🔗 Social Media Traffic'],
    ['au', '👥 Audience Intelligence'], ['co', '🎯 Competitor Intelligence'], ['mk', '🌍 Global Markets'], ['op', '💡 Growth Opportunities'], ['al', '🔔 Growth Alerts']];
  const head = el('div', null, 'card'); head.style.cssText = 'background:#0f1f17;color:#e9f7ee;border-color:#1f3a2b';
  const h = el('h2', '🤖 YALLA90 Autonomous Growth Center'); h.style.color = '#c8f04a';
  const sub = el('p', 'هەموو ژمارەکان ڕاستەقینەن: ژمارەکانی سایتەکەت + Google Search Console + PageSpeed. بەڕێوەبەرەکانی ناوەندی کۆمپانیا هەمان داتا وەردەگرن و کاری لەسەر دەکەن.', 'sub'); sub.style.color = '#b9cfc1';
  const meta = el('p', '', 'hint'); meta.style.color = '#b9cfc1';
  const refresh = el('button', '↻ نوێکردنەوەی داتای گووگڵ', 'btn sm'); refresh.type = 'button'; refresh.style.marginTop = '8px';
  head.append(h, sub, meta, refresh);
  const tabs = el('div', null, 'tabs'); tabs.setAttribute('role', 'tablist'); tabs.style.cssText = 'display:flex;flex-wrap:wrap;gap:6px;margin-bottom:12px';
  const body = el('div');
  root.append(head, tabs, body);
  let current = 'en', data = null, engine = null;
  for (const [k, label] of SECTIONS) { const b = el('button', label); b.type = 'button'; b.setAttribute('role', 'tab'); b.dataset.k = k; b.onclick = () => { current = k; draw(); }; tabs.append(b); }
  refresh.onclick = async () => { refresh.disabled = true; try { await call('/api/admin/growth/sync', 'POST'); meta.textContent = 'نوێکردنەوە دەستی پێکرد؛ دوای ١-٢ خولەک دووبارە ئەم بەشە بکەرەوە.'; } catch (e) { meta.textContent = e.message; } finally { setTimeout(() => refresh.disabled = false, 5000); } };

  const owners = list => list.map(x => { const p = el('div'); p.style.cssText = 'padding:10px 0;border-bottom:1px solid var(--line)';
    const t = el('div', (x.level === 'high' || x.impact === 'high' ? '🔴 ' : x.level === 'setup' ? '⚙️ ' : '🟢 ') + (x.ku || x.text));
    p.append(t, el('div', 'بەرپرس: ' + (ROLE[x.owner] || x.owner), 'hint')); return p; });

  function draw() {
    tabs.querySelectorAll('button').forEach(b => b.setAttribute('aria-selected', b.dataset.k === current));
    body.replaceChildren();
    if (!data) { body.append(empty('…')); return; }
    const d = data, g = d.overview.google, st = d.status || {};
    meta.textContent = (st.gsc ? '✓ Search Console' : '○ Search Console پەیوەست نییە') + ' · ' + (st.psi ? '✓ PageSpeed' : '○ PageSpeed (بێ کلیل)') +
      (st.last_sync ? ' · دوایین نوێکردنەوە ' + st.last_sync.replace('T', ' ').slice(0, 16) + ' UTC' : '') + (g.range ? ' · Google: ' + g.range[0] + ' → ' + g.range[1] : '');
    const need = () => { const c = card('Search Console پەیوەست نییە'); c.append(el('p', 'لە «ڕێکخستنەکان و API» ← بەشی Growth Center، فایلی JSON ـی service account دابنێ. ئەو بەشانەی پێویستیان بە گووگڵ نییە هەر ئێستا کار دەکەن.', 'hint')); return c; };
    if (current === 'ov') {
      const c = card('کورتەی گەشە', '٧ ڕۆژی کۆتایی لە سایتەکەت · ٢٨ ڕۆژ لە گووگڵ');
      c.append(grid([tile('سەردانکەر (٧ ڕۆژ)', n(d.overview.visitors_7d)), tile('پەڕە بینراو', n(d.overview.pageviews_7d)), tile('تۆماربوونی نوێ', n(d.overview.registrations_7d)),
        tile('پارەدان', n(d.overview.paid_7d)), tile('کلیکی گووگڵ', n(g.now.clicks), delta(g.now.clicks, g.previous.clicks)),
        tile('دەرکەوتن لە گووگڵ', n(g.now.impressions), delta(g.now.impressions, g.previous.impressions)), tile('CTR', g.now.ctr == null ? '—' : g.now.ctr + '%'),
        tile('پلەی ناوەند', g.now.position ?? '—')]));
      body.append(c);
      const days = d.overview.daily_clicks || [];
      if (days.length) {
        const ch = card('کلیکی ڕۆژانە لە گووگڵ'); const max = Math.max(1, ...days.map(x => x.clicks)); const bars = el('div'); bars.style.cssText = 'display:flex;direction:ltr;align-items:flex-end;gap:3px;height:120px';
        days.forEach(x => { const b = el('div'); b.title = x.day + ' · ' + x.clicks; b.style.cssText = `flex:1;background:var(--acc);border-radius:3px 3px 0 0;height:${Math.max(2, x.clicks * 100 / max)}%`; bars.append(b); });
        ch.append(bars); body.append(ch);
      }
      const al = card('🔔 ئاگادارکردنەوەکان'); al.append(...(d.alerts.length ? owners(d.alerts.slice(0, 5)) : [empty('هیچ ئاگادارکردنەوەیەک نییە ✓')])); body.append(al);
    }
    if (current === 'seo') {
      if (!st.gsc) body.append(need());
      const s = d.seo;
      const q = card('زۆرترین گەڕان کە سایتەکەت تێیدا دەردەکەوێت (٢٨ ڕۆژ)'); q.append(s.top_queries.length ? table(['گەڕان', 'کلیک', 'دەرکەوتن', 'CTR', 'پلە'], s.top_queries.map(r => [r.keys[0], n(r.clicks), n(r.impressions), r.ctr + '%', r.position])) : empty('هێشتا داتا نییە'));
      const p2 = card('لاپەڕەی ٢ ـی گووگڵ — نزیکترین دەرفەت', 'پلە ٨-٢٠: بە باشترکردنی پەڕەکە دەچنە لاپەڕەی یەکەم'); p2.append(s.page2.length ? table(['گەڕان', 'دەرکەوتن', 'پلە'], s.page2.map(r => [r.keys[0], n(r.impressions), r.position])) : empty('—'));
      const lc = card('پلەی باش بەڵام کلیکی کەم', 'ناونیشان و وەسفی پەڕەکە ڕاکێشەر نییە'); lc.append(s.low_ctr.length ? table(['گەڕان', 'پلە', 'CTR'], s.low_ctr.map(r => [r.keys[0], r.position, r.ctr + '%'])) : empty('—'));
      const pg = card('باشترین پەڕەکان لە گووگڵ'); pg.append(s.top_pages.length ? table(['پەڕە', 'کلیک', 'دەرکەوتن', 'پلە'], s.top_pages.map(r => [r.keys[0].replace(/^https?:\/\/[^/]+/, ''), n(r.clicks), n(r.impressions), r.position])) : empty('—'));
      body.append(q, p2, lc, pg);
    }
    if (current === 'tr') {
      const t = d.trends;
      const e = card('یانە و لیگە زۆر گەڕاوەکان', 'لە گەڕانەکانی گووگڵ کە سایتەکەت تێیدا دەرکەوتووە'); e.append(t.searched_entities.length ? table(['ناو', 'دەرکەوتن', 'کلیک', 'گەڕان'], t.searched_entities.map(r => [r.name, n(r.impressions), n(r.clicks), r.queries])) : empty(st.gsc ? '—' : 'پێویستی بە Search Console ـە'));
      const r = card('گەڕانە بەرزبووەوەکان', 'بەراورد بە ٢٨ ڕۆژی پێشوو'); r.append(t.rising_queries.length ? table(['گەڕان', 'ئێستا', 'پێشتر', 'گۆڕان'], t.rising_queries.map(x => [x.keys[0], n(x.impressions), n(x.previous_impressions), x.growth == null ? 'نوێ' : '+' + x.growth + '%'])) : empty('—'));
      const m = card('زۆرترین یاری بینراو لە سایتەکەت (٧ ڕۆژ)'); m.append(t.top_match_pages.length ? table(['یاری', 'بینین'], t.top_match_pages.map(x => [x.match || '#' + x.fixture, n(x.views)])) : empty('—'));
      body.append(e, r, m);
    }
    if (current === 'so') {
      const s = d.social; const c = card('سەردان لە سۆشیال میدیاوە (٧ ڕۆژ)');
      const entries = Object.entries(s.visits_7d);
      c.append(entries.length ? grid(entries.map(([k, v]) => tile(SRC[k] || k, n(v)))) : empty('هێشتا هیچ سەردانێک لە سۆشیال میدیاوە تۆمار نەکراوە'));
      c.append(grid([tile('کارتی شەیرکراو', n(s.share_cards_7d)), tile('هاتوو بە بانگهێشت', n(s.referral_signups_7d))]));
      const all = card('هەموو سەرچاوەکان'); all.append(table(['سەرچاوە', 'سەردان'], Object.entries(s.sources_7d).map(([k, v]) => [SRC[k] || k, n(v)])));
      body.append(c, all);
    }
    if (current === 'au') {
      const a = d.audience;
      const c = card('وڵاتی سەردانکەران (٧ ڕۆژ)'); c.append(table(['وڵات', 'سەردانکەر'], Object.entries(a.countries_site_7d).map(([k, v]) => [k, n(v)])));
      c.append(el('p', 'ڕێژەی سەردانکەر ← تۆماربوون: ' + (a.visitor_to_signup_pct == null ? '—' : a.visitor_to_signup_pct + '%'), 'hint'));
      const gc = card('وڵاتەکان لە گووگڵ (٢٨ ڕۆژ)'); gc.append(a.countries_google.length ? table(['وڵات', 'کلیک', 'دەرکەوتن'], a.countries_google.map(r => [r.country, n(r.clicks), n(r.impressions)])) : empty(st.gsc ? '—' : 'پێویستی بە Search Console ـە'));
      body.append(c, gc);
    }
    if (current === 'co') competitorView();
    if (current === 'mk') marketView();
    if (current === 'op') { const c = card('💡 دەرفەتەکانی گەشە', 'ڕیزکراو بەپێی گرنگی؛ هەر دەرفەتێک بەرپرسێکی هەیە لە ناوەندی کۆمپانیا'); c.append(...(d.opportunities.length ? owners(d.opportunities) : [empty('دوای کۆبوونەوەی داتا دەردەکەون')])); body.append(c); }
    if (current === 'al') { const c = card('🔔 Growth Alerts'); c.append(...(d.alerts.length ? owners(d.alerts) : [empty('هیچ کێشەیەک نییە ✓')])); body.append(c); }
    if (current === 'en') engineView();
  }

  const delta2 = (a, b) => b ? ((a >= b ? '▲ ' : '▼ ') + Math.abs(Math.round((a - b) * 100 / b)) + '%') : '';
  function competitorView() {
    const e = engine && engine.competitors;
    if (!e || !e.rows.length) { body.append(empty('هێشتا تاقیکردنەوە نەکراوە. «↻ نوێکردنەوە» دابگرە.')); return; }
    const k = card('🎯 YALLA90 بەرامبەر ڕکابەرەکان', 'PageSpeed ـی گووگڵ لەسەر پەڕەی سەرەکی، مۆبایل و کۆمپیوتەر · ڕۆژانە · بێ کۆپیکردنی داتا · ' + (e.measured || ''));
    k.append(table(['#', 'ماڵپەڕ', 'مۆبایل', 'کۆمپیوتەر', 'LCP', 'TBT', 'قەبارە'], e.rows.map(r => ['#' + r.rank, (r.ours ? '⭐ ' : '') + r.site, r.mobile ?? '—', r.desktop ?? '—', r.lcp_s != null ? r.lcp_s + 's' : '—', r.tbt_ms != null ? r.tbt_ms + 'ms' : '—', r.kb != null ? n(r.kb) + ' KB' : '—'])));
    if (e.ours) k.append(el('p', `YALLA90 لە نێوان ${e.rows.length} ماڵپەڕدا پلەی ${e.ours.rank} ـە لە خێرایی مۆبایل.`, 'sub'));
    body.append(k);
    const g = card('⚠️ لە کوێدا لە دواوەین', 'هەر خاڵێک دەبێتە ئەرکێک بۆ CTO لە Growth Engine');
    g.append(e.gaps.length ? table(['ڕکابەر', 'پێوەر', 'ئەوان', 'ئێمە'], e.gaps.map(x => [x.site, x.metric, x.theirs + x.unit, x.ours + x.unit])) : empty('لە هیچ پێوەرێکدا بە ڕوونی لە دواوە نین ✓'));
    body.append(g);
    const ch = card('🔄 گۆڕانکاریی ئەم هەفتە', 'ئەو ماڵپەڕانەی خێراییان ٨ خاڵ یان زیاتر گۆڕاوە');
    ch.append(e.changes.length ? table(['ماڵپەڕ', 'پێشتر', 'ئێستا'], e.changes.map(x => [x.site, x.before, x.now])) : empty('هێشتا مێژووی ٧ ڕۆژ کۆ نەبووەتەوە، یان هیچ گۆڕانێکی گەورە نییە.'));
    body.append(ch);
    const hs = card('📈 مێژووی خێرایی مۆبایل (١٤ ڕۆژ)');
    const box = el('div'); box.style.cssText = 'display:grid;gap:6px';
    Object.entries(e.history).forEach(([site, pts]) => { const line = el('div'); line.style.cssText = 'display:grid;grid-template-columns:140px 1fr 40px;gap:8px;align-items:center;font-size:13px';
      const sp = el('div'); sp.style.cssText = 'display:flex;gap:2px;align-items:flex-end;height:26px;direction:ltr';
      pts.forEach(p => { const b = el('i'); b.title = p.day + ' · ' + p.score; b.style.cssText = `display:block;flex:1;max-width:14px;height:${Math.max(3, p.score * 0.26)}px;background:${site === 'yalla90.app' ? '#1f9d63' : '#8a94a3'};border-radius:2px`; sp.append(b); });
      line.append(el(site === 'yalla90.app' ? 'b' : 'span', site), sp, el('span', String(pts[pts.length - 1].score))); box.append(line); });
    hs.append(box); body.append(hs);
  }

  function marketView() {
    const m = engine && engine.markets;
    if (!m) { body.append(empty('…')); return; }
    const f = card('🌍 Global Market Intelligence', 'سایتەکە بە ١٠ زمانە. هەر بازاڕێک بە پێی داتای ڕاستەقینە: سەردانی ٧ ڕۆژ (ژمارەکانی سایت) و دەرکەوتن/کلیک لە گووگڵ (٢٨ ڕۆژ).');
    if (m.focus.length) f.append(el('p', '🎯 بازاڕە پێشنیارکراوەکان بۆ ئەم هەفتە: ' + m.focus.map(x => `${x.name} (${x.language_ku})`).join('، '), 'sub'));
    f.append(el('p', 'سەردانکەری ڕاستەقینە = وێبگەڕێکی ڕاستەقینە پەڕەکەی بۆ چەند چرکەیەک نیشان داوە (bot و سێرڤەر نایژمێرن). چالاک = ڕاستەقینە و ٢ پەڕە یان زیاتر.', 'sub'));
    f.append(table(['بازاڕ', 'زمان', 'سەردان ٧ ڕۆژ', 'ڕاستەقینە', 'چالاک', 'دەرکەوتن لە گووگڵ', 'کلیک', 'قۆناغ'], m.markets.map(x => [x.code + ' · ' + x.name, x.language_ku, n(x.visitors_7d),
      x.real_7d == null ? '…' : n(x.real_7d) + (x.real_share != null ? ' (' + x.real_share + '٪)' : ''), x.engaged_7d == null ? '…' : n(x.engaged_7d), n(x.google_impressions), n(x.google_clicks), x.stage])));
    body.append(f);
    const l = card('🗣️ زمانی سەردانیکەران (٧ ڕۆژ)');
    const langs = Object.entries(m.languages_7d || {}).sort((a, b) => b[1] - a[1]);
    l.append(langs.length ? table(['زمان', 'سەردان'], langs.map(([k, v]) => [k, n(v)])) : empty('—'));
    body.append(l);
  }

  function engineView() {
    const e = engine;
    if (!e) { body.append(empty('…')); return; }
    const b = e.ceo_brief;
    if (b) {
      const c = card('📋 ڕاپۆرتی ڕۆژانەی CEO');
      const gv = b.growth.visitors, gr = b.growth.registrations;
      c.append(grid([tile('سەردانیکەری ئەمڕۆ', n(gv.today), 'دوێنێ ' + n(gv.yesterday) + ' · هەفتەی پێشوو ' + n(gv.last_week) + ' ' + delta2(gv.today, gv.last_week)),
        tile('هەژماری نوێی ئەمڕۆ', n(gr.today), 'دوێنێ ' + n(gr.yesterday) + ' · هەفتەی پێشوو ' + n(gr.last_week)),
        tile('کاری تەواوکراوی بەڕێوەبەران', b.managers ? n(b.managers.completed) : '—', b.managers ? 'هاوکاری: ' + b.managers.collaboration : ''),
        tile('زۆرترین کار', b.managers && b.managers.top ? b.managers.top.role : '—', b.managers && b.managers.top ? n(b.managers.top.completed) + ' کار' : '')]));
      const qa = (q, items) => { c.append(el('h3', q)); const ul = el('ul'); (items.length ? items : ['—']).forEach(x => { const li = el('li', x); li.dir = 'auto'; ul.append(li); }); c.append(ul); };
      qa('کام بەڕێوەبەر چ کارێکی کرد؟', b.managers ? b.managers.work.map(w => `${w.role} · ${w.name}: ${w.did.join('، ')}`) : []);
      qa('کام ستراتیژی سەرکەوتوو بووە؟', b.worked.map(w => `${w.kind}: ${w.rate}% سەرکەوتن (${w.evaluated} ئەرک)`));
      qa('چی ڕێگری لە گەشە دەکات؟', b.blockers);
      qa('سبەینێ چی بکەین؟', b.tomorrow);
      body.append(c);
    }
    const flow = card('🧠 YALLA90 Growth Engine', 'ڕۆژانە: کۆکردنەوەی داتا ← شیکردنەوە ← دابەشکردنی ئەرک بۆ بەڕێوەبەران ← هەڵسەنگاندنی ئەنجام دوای ٧ ڕۆژ ← فێربوون: ئەو جۆرە کارانەی سەرکەوتوو بوون پێشتر دەخرێن.');
    const steps = el('div'); steps.style.cssText = 'display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin:8px 0';
    ['📥 کۆکردنەوە', '🔎 شیکردنەوە', '👔 CEO و بەڕێوەبەران', '✅ جێبەجێکردن', '📏 هەڵسەنگاندن', '🔁 فێربوون'].forEach((x, i) => { if (i) steps.append(el('span', '←', 'hint')); const b = el('span', x); b.style.cssText = 'background:var(--sf2);border:1px solid var(--line);border-radius:999px;padding:5px 10px;font-size:13px'; steps.append(b); });
    flow.append(steps);
    const lr = e.last_run;
    flow.append(el('p', lr ? `دوایین کارکردن: ${n(lr.assigned)} ئەرکی نوێ دابەش کرا · ${n(lr.evaluated)} ئەرک هەڵسەنگێنرا` : 'یەکەم کارکردن لەگەڵ نوێکردنەوەی داهاتووی داتای گووگڵ دەبێت.', 'hint'));
    body.append(flow);

    const src = card('📥 سەرچاوەکانی داتا');
    src.append(grid(e.sources.map(s => tile(s.name, s.ok === true ? '✓' : s.ok === false ? '○' : '•', s.note, s.ok === true ? '#1f9d63' : s.ok === false ? 'var(--mute)' : '#3b82c4'))));
    body.append(src);

    const r = e.retention || {};
    const ret = card('🔁 Retention Intelligence', 'ئەندامانی چالاک (پێشبینی یان چات) لە ٧ ڕۆژدا، و چەندیان لە ٢ ڕۆژی جیاواز یان زیاتر گەڕانەوە.');
    ret.append(grid([tile('ئەندامی چالاک', n(r.active_members_7d)), tile('گەڕاونەتەوە', n(r.returning_members_7d)), tile('ڕێژەی گەڕانەوە', r.returning_pct == null ? '—' : r.returning_pct + '%')]));
    body.append(ret);

    const asg = card('👔 ئەرکە دابەشکراوەکان (Autonomous Task Management)', 'هەر دۆزینەوەیەک دەبێتە ئەرکێکی ڕاستەقینە لە ناوەندی کۆمپانیا بۆ بەڕێوەبەری بەرپرس. دوای ٧ ڕۆژ ئەنجامەکەی دەپێورێت.');
    if (e.assignments.length) asg.append(table(['جۆر', 'بەرپرس', 'ئەرک', 'کات', 'ئەنجام'], e.assignments.slice(0, 40).map(x => [x.kind_ku, ROLE[x.role] || x.role, x.text, x.created.slice(0, 10), x.outcome_ku])));
    else asg.append(empty('هێشتا هیچ ئەرکێک دابەش نەکراوە.'));
    body.append(asg);

    const lc = card('🔁 Continuous Optimization — ئەوەی سیستەمەکە فێری بووە', 'ڕێژەی سەرکەوتنی هەر جۆرە ئەرکێک. جۆرە سەرکەوتووەکان لە دابەشکردنی داهاتوودا یەکەم دەبن.');
    const l = Object.values(e.learned || {});
    lc.append(l.length ? table(['جۆر', 'هەڵسەنگێنراو', 'باشتر بوو', 'ڕێژەی سەرکەوتن'], l.map(x => [x.kind_ku, n(x.evaluated), n(x.improved), x.rate + '%'])) : empty('دوای ٧ ڕۆژ یەکەم ئەنجامەکان لێرە دەردەکەون.'));
    body.append(lc);
  }

  window.loadGrowth = async () => {
    body.replaceChildren(empty('…'));
    try { [data, engine] = await Promise.all([call('/api/admin/growth'), call('/api/admin/growth/engine').catch(() => null)]); draw(); } catch (e) { body.replaceChildren(el('p', e.message, 'res bad')); }
  };
})();
