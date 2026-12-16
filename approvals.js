// Admin: one place for the owner — social posts before publishing, and decisions waiting for approval.
(() => {
  const root = document.querySelector('#v-ap');
  if (!root) return;
  const el = (tag, text, cls) => { const n = document.createElement(tag); if (text !== undefined) n.textContent = text; if (cls) n.className = cls; return n; };
  const token = () => localStorage.getItem('kp_admin');
  let csrf = '';
  async function get(url) {
    const r = await fetch(url, { cache: 'no-store', headers: { Authorization: 'Bearer ' + token() } });
    let d = {}; try { d = await r.json(); } catch (e) {}
    if (!r.ok) throw Error(typeof d.detail === 'string' ? d.detail : 'هەڵە ' + r.status);
    return d;
  }
  async function act(operation, body) {
    const r = await fetch('/api/admin/corporate/' + operation, { method: 'POST', cache: 'no-store',
      headers: { Authorization: 'Bearer ' + token(), 'Content-Type': 'application/json', 'X-Corporate-CSRF': csrf }, body: JSON.stringify(body) });
    let d = {}; try { d = await r.json(); } catch (e) {}
    if (!r.ok) throw Error(typeof d.detail === 'string' ? d.detail : 'هەڵە ' + r.status);
    return d;
  }
  const ACTIONS = {
    'social-publish': 'بڵاوکردنەوەی پۆستێک لە سۆشیال میدیا', 'social-policy': 'ڕێگەدان بە بڵاوکردنەوە لە ئەکاونتێک',
    generate: 'بەکارهێنانی AI بۆ ئەرکێک (خەرجی هەیە)', budget: 'گۆڕینی بودجەی AI', assignment: 'گۆڕینی بەشێک یان دابینکەرێک',
    model: 'زیادکردنی مۆدێلی AI', 'openai-model-migration': 'نوێکردنەوەی مۆدێلی OpenAI: gpt-5-mini داخرا ← GPT-6.1 Terra بۆ CEO و GPT-6 Luna بۆ بەڕێوەبەرانی تر', 'creative-editorial': 'پلانی دیزاینی سۆشیال', proposal: 'پێشنیارێکی بەڕێوەبەرێک',
    'creative-instagram-mapping': 'ناساندنی ئەکاونتی Instagram',
  };
  const APPLY = new Set(['budget', 'assignment', 'model', 'creative-editorial', 'openai-model-migration']);
  const STATE = { draft: 'ڕەشنووس · چاوەڕێی QA', validated: 'QA پشکنی · چاوەڕێی CRO', reviewed: 'پشکنراو · چاوەڕێی ڕەزامەندیی تۆ',
    scheduled: 'خشتەکراوە بۆ بڵاوکردنەوە', retry: 'هەوڵدانەوە', cancelled: 'هەڵوەشێنراوە', failed: 'شکستی هێنا', completed: 'بڵاوکرایەوە' };
  const fmt = s => (s || '').replace('T', ' ').slice(0, 16);

  const tabs = el('div', undefined, 'tabs'); tabs.setAttribute('role', 'tablist');
  const t1 = el('button', '📣 پۆستەکانی سۆشیال میدیا پێش بڵاوکردنەوە'), t2 = el('button', '✅ ئەو بڕیارانەی ڕەزامەندیی تۆیان دەوێت'), t3 = el('button', '📊 ژمارەکانی کۆمپانیا');
  for (const b of [t1, t2, t3]) { b.type = 'button'; b.setAttribute('role', 'tab'); tabs.append(b); }
  const p1 = el('div'), p2 = el('div'), p3 = el('div'), status = el('p', '', 'res'); status.hidden = true;
  root.append(tabs, status, p1, p2, p3);
  const say = (m, ok) => { status.hidden = !m; status.textContent = m || ''; status.className = 'res ' + (ok ? 'ok' : 'bad'); };
  const pick = n => { [t1, t2, t3].forEach((b, i) => b.setAttribute('aria-selected', i === n)); p1.hidden = n !== 0; p2.hidden = n !== 1; p3.hidden = n !== 2; if (n === 2) loadMetrics(); };
  t1.onclick = () => pick(0); t2.onclick = () => pick(1); t3.onclick = () => pick(2);

  const SRC = { direct: 'ڕاستەوخۆ', google: 'Google', tiktok: 'TikTok', instagram: 'Instagram', facebook: 'Facebook', whatsapp: 'WhatsApp',
    telegram: 'Telegram', youtube: 'YouTube', x: 'X', bing: 'Bing', yandex: 'Yandex', campaign: 'کەمپەین', other: 'تر' };
  const ROLE = { CEO: 'CEO', CMO: 'بازاڕگەری', CFO: 'دارایی', CPO: 'بەرهەم', CTO: 'تەکنیکی', COO: 'کارگێڕی', EDITOR: 'نووسەران', CDO: 'داتا' };
  const REASON = { pw_short: 'وشەی نهێنی کورت', consent_missing: 'ڕەزامەندی نیشانە نەکرا', country_missing: 'وڵات هەڵنەبژێردرا',
    email_invalid: 'ئیمەیڵی هەڵە', email_exists: 'ئیمەیڵ پێشتر هەیە', wrong_password: 'وشەی نهێنی هەڵە', rate_limited: 'هەوڵی زۆر',
    policies_unpublished: 'مەرجەکان بڵاو نەکراون', google_failed: 'Google سەرکەوتوو نەبوو', google_off: 'Google ڕێکنەخراوە',
    server_error: 'هەڵەی سێرڤەر', network: 'ئینتەرنێت پچڕا' };
  const PAGE = { home: 'سەرەکی', awards: 'Awards', power: 'Power Rankings', wonderkids: 'Wonderkids', compare: 'بەراورد', stats: 'ئامار',
    history: 'مێژوو', quiz: 'کویز', market: 'بازاڕ', analysis: 'شیکاری', match: 'یاری', news: 'هەواڵ', team: 'یانە', player: 'یاریزان', league: 'خول', other: 'تر' };
  const TGK = { digest: 'پێشبینی ڕۆژ', free: 'شیکردنەوەی فری', premium: 'Premium', lineups: 'پێکهاتە', kickoff: 'دەستپێک', goal: 'گۆڵ',
    halftime: 'نیوەی یەکەم', result: 'ئەنجام', results: 'ئەنجامی ڕۆژ', news: 'ڕاپۆرت', transfer: 'گواستنەوە', quiz: 'کویز', history: 'مێژوو',
    compare: 'بەراوردکردن', stats: 'ئامار', awards: 'Awards', power: 'Power', wonderkids: 'Wonderkids', record: 'ڕیکۆرد', fans: 'هاندەران' };
  function telegramCard(tg, tile, grid) {
    const c = card();
    c.append(el('h3', '📣 Telegram Intelligence · چەناڵی ' + (tg.channel || 'تەلەگرام')),
      el('p', 'تەنها ژمارەی ڕاستەقینە (٧ ڕۆژی کۆتایی). ئەندامان لە Telegram خۆیەوە دەخوێنرێنەوە؛ سەردان و ئەکاونت لە سایتەکەوە دەژمێردرێن.', 'hint'));
    c.append(grid([tile('ئەندامانی ئێستا', tg.members_now ?? '—'), tile('گەشە لە ٧ ڕۆژدا', tg.growth == null ? '—' : (tg.growth > 0 ? '+' : '') + tg.growth),
      tile('پۆستی نێردراو', tg.posts), tile('سەردانی سایت لە تەلەگرامەوە', tg.site_visits), tile('سەردان بۆ هەر پۆستێک', tg.visits_per_post ?? '—'),
      tile('ئەکاونتی نوێ لە تەلەگرامەوە', tg.signups)]));
    const row = (title, obj) => { const e = Object.entries(obj || {}); if (e.length) c.append(el('p', title + ': ' + e.map(([k, v]) => (TGK[k] || k) + ' ' + v).join(' · '), 'hint')); };
    row('پۆست بەپێی جۆر', tg.posts_by_kind);
    row('کلیک بەپێی جۆری پۆست', tg.clicks_by_kind);
    if ((tg.best_kinds || []).length) c.append(el('p', '🏆 باشترین جۆری پۆست (کلیک بۆ هەر پۆستێک): ' + tg.best_kinds.map(b => (TGK[b.kind] || b.kind) + ' ' + b.clicks_per_post).join(' · ')));
    const ap = tg.app || {};
    c.append(el('h4', '📱 Mini App'));
    c.append(grid([tile('کردنەوەی ئەپ', ap.open ?? 0), tile('ئەکاونتی تەلەگرام', tg.app_accounts ?? 0), tile('ئەکاونتی نوێ لە ئەپەوە', ap.signup ?? 0),
      tile('پێشبینی لە ئەپدا', ap.pick ?? 0), tile('کویز لە ئەپدا', ap.quiz ?? 0), tile('کلیک لە Premium', ap.premium ?? 0)]));
    row('چوون بۆ سایت لە ئەپەوە (بەپێی بەش)', tg.app_handoffs);
    if ((tg.members || []).length > 1) c.append(el('p', 'ئەندامان ڕۆژ بە ڕۆژ: ' + tg.members.map(m => m.day.slice(5) + ' ' + m.members).join(' · '), 'hint'));
    return c;
  }
  function conversionCard(cv, tile, grid) {
    const c = card(), w = cv.last_7_days, t = cv.today;
    c.append(el('h3', '🧭 User Conversion Intelligence · بۆچی سەردانکەر ئەکاونت دروست ناکات'),
      el('p', 'تەنها ژمارەی ڕاستەقینە. «سەردانکەری ڕاستەقینە» ئەو کەسانەن کە پەیجەکەیان بە وێبگەڕی ڕاستەقینە بینیوە؛ ئەوانی تر بۆتن.', 'hint'));
    const g = el('p', cv.google_on ? '🟢 Google Sign-in چالاکە' : '🔴 Google Sign-in ڕێکنەخراوە (GOOGLE_CLIENT_ID نییە) — تۆمارکردن بە یەک کلیک نییە');
    g.style.fontWeight = '800'; c.append(g);
    const pct = v => v == null ? '—' : v + '%';
    for (const [label, b] of [['٧ ڕۆژی کۆتایی', w], ['ئەمڕۆ', t]]) {
      c.append(el('h4', label));
      c.append(grid([tile('سەردانکەر (هەموو)', b.visitors), tile('سەردانکەری ڕاستەقینە', b.real_visitors), tile('بۆتی ئەگەری', b.likely_bots ?? '—'),
        tile('بانگهێشت بینرا', b.prompt), tile('کلیک لە بانگهێشت', b.click, pct(b.prompt_click_pct)), tile('فۆرمی تۆمارکردن کرایەوە', b.open_signup),
        tile('تۆمارکردن دەستی پێکرد', b.submit_signup + b.submit_google, pct(b.open_submit_pct)), tile('فۆرمی جێهێڵدراو', b.abandoned_forms),
        tile('ئەکاونتی نوێ', b.new_accounts, pct(b.conversion_pct)), tile('بە Google', b.google_accounts), tile('چوونەژوورەوە', b.ok_login),
        tile('هەڵەی تۆمارکردن', b.errors)]));
    }
    const steps = [['سەردانکەری ڕاستەقینە', w.real_visitors], ['بانگهێشت بینرا', w.prompt], ['کلیک', w.click], ['فۆرم کرایەوە', w.open_signup],
      ['دەستی پێکرد', w.submit_signup + w.submit_google], ['ئەکاونتی نوێ', w.new_accounts]];
    const max = Math.max(1, ...steps.map(x => x[1] || 0)), fb = el('div'); fb.style.cssText = 'display:grid;gap:6px;margin:12px 0';
    for (const [l, v] of steps) { const r = el('div'); r.style.cssText = 'display:grid;grid-template-columns:130px 1fr 44px;gap:8px;align-items:center;font-size:13px';
      const bar = el('i'); bar.style.cssText = `display:block;height:12px;border-radius:6px;background:#1f7a4c;width:${Math.max(2, (v || 0) * 100 / max)}%`;
      const wrap = el('span'); wrap.style.cssText = 'background:var(--sf2);border-radius:6px'; wrap.append(bar); r.append(el('span', l), wrap, el('b', String(v ?? 0))); fb.append(r); }
    c.append(el('h4', 'Registration Funnel (٧ ڕۆژ)'), fb);
    const er = Object.entries(w.error_reasons || {});
    c.append(el('h4', 'هۆکاری هەڵەکان'), el('p', er.length ? er.map(([k, v]) => (REASON[k] || k) + ' ' + v).join(' · ') : 'هیچ هەڵەیەک تۆمار نەکراوە.', 'hint'));
    const br = (obj, names) => Object.entries(obj || {}).map(([k, v]) => `${names ? (names[k] || k) : k}: ${v['open:signup'] || 0} فۆرم · ${(v['ok:signup'] || 0) + (v['ok:google'] || 0)} ئەکاونت · ${v.prompt || 0} بانگهێشت`);
    for (const [title, obj, names] of [['بەپێی ئامێر', w.by_device, { mobile: 'مۆبایل', desktop: 'کۆمپیوتەر' }], ['بەپێی زمان', w.by_language], ['بەپێی پەیج', w.by_page, PAGE]]) {
      const rows = br(obj, names); c.append(el('h4', title));
      if (!rows.length) c.append(el('p', 'هێشتا داتا نییە (لە ئەمڕۆوە کۆ دەکرێتەوە).', 'hint')); else { const ul = el('ul'); for (const x of rows) ul.append(el('li', x)); c.append(ul); }
    }
    return c;
  }
  async function loadMetrics() {
    p3.replaceChildren(el('p', '…', 'empty'));
    try {
      const s = await get('/api/admin/company-metrics');
      const tile = (label, v, sub) => { const d = el('div'); d.style.cssText = 'background:var(--sf2);border:1px solid var(--line);border-radius:12px;padding:10px;text-align:center';
        const b = el('b', String(v ?? '—')); b.style.cssText = 'display:block;font-size:22px'; d.append(b, el('span', label, 'hint')); if (sub) d.append(el('div', sub, 'hint')); return d; };
      const grid = items => { const g = el('div'); g.style.cssText = 'display:grid;grid-template-columns:repeat(auto-fit,minmax(110px,1fr));gap:8px'; g.append(...items); return g; };
      const list = [];
      const head = card(); head.append(el('h3', '📊 ژمارە ڕاستەقینەکانی سایت'), el('p', 'تەنها ژمارەی کۆکراوە؛ هیچ IP، ئیمەیڵ یان شوێنپێیەکی کەسی هەڵناگیرێت. بەڕێوەبەرەکانی ناوەندی کۆمپانیا هەمان ئەم ژمارانە وەردەگرن.', 'hint'));
      list.push(head);
      if (s.conversion) list.push(conversionCard(s.conversion, tile, grid));
      if (s.telegram) list.push(telegramCard(s.telegram, tile, grid));
      for (const [label, key] of [['ئەمڕۆ', 'today'], ['دوێنێ', 'yesterday'], ['٧ ڕۆژی کۆتایی', 'last_7_days']]) {
        const b = s[key], c = card(); c.append(el('h3', label));
        c.append(grid([tile('سەردانکەر', b.visitors), tile('پەڕە بینراو', b.pageviews), tile('تۆماربوونی نوێ', b.registrations),
          tile('Premium کرایەوە', b.funnel.premium_opened), tile('پارەدان دەستی پێکرد', b.funnel.payment_started), tile('پارەیان دا', b.funnel.paid,
            b.funnel.open_to_paid_pct != null ? b.funnel.open_to_paid_pct + '%' : ''), tile('داهات (USDT)', b.revenue_usdt),
          tile('نامەی چات', b.community.chat_messages), tile('پێشبینیی هاندەران', b.community.fan_predictions),
          tile('کارتی شەیرکراو', b.community.share_cards), tile('هاتوو بە بانگهێشت', b.community.referral_signups)]));
        const src = Object.entries(b.sources || {});
        if (src.length) { const p = el('p', 'سەرچاوە: ' + src.map(([k, v]) => (SRC[k] || k) + ' ' + v).join(' · '), 'hint'); p.style.marginTop = '10px'; c.append(p); }
        const ss = Object.entries(b.signup_sources || {});
        if (ss.length) c.append(el('p', 'ئەکاونتی نوێ بەپێی سەرچاوە: ' + ss.map(([k, v]) => (SRC[k] || k) + ' ' + v).join(' · '), 'hint'));
        const cc = Object.entries(b.countries || {});
        if (cc.length) c.append(el('p', 'وڵات: ' + cc.map(([k, v]) => k + ' ' + v).join(' · '), 'hint'));
        list.push(c);
      }
      if ((s.top_matches_7d || []).length) {
        const c = card(); c.append(el('h3', '🔥 زۆرترین یاری بینراو (٧ ڕۆژ)'));
        const ol = el('ol'); for (const m of s.top_matches_7d) ol.append(el('li', (m.match || '#' + m.fixture) + ' — ' + m.views));
        c.append(ol); list.push(c);
      }
      const sg = card(); sg.append(el('h3', '💡 دۆزینەوەکانی بەڕێوەبەرەکان'));
      if (!(s.signals || []).length) sg.append(el('p', 'هێشتا داتای پێویست کۆ نەبووەتەوە؛ دوای چەند ڕۆژێک دۆزینەوەکان دەردەکەون.', 'hint'));
      for (const x of s.signals || []) { const p = el('p', (x.level === 'high' ? '🔴 ' : '🟢 ') + (x.ku || x.text)); const r = el('div', 'بەشەکان: ' + x.roles.map(r => ROLE[r] || r).join('، '), 'hint'); sg.append(p, r); }
      list.push(sg);
      p3.replaceChildren(...list);
    } catch (e) { p3.replaceChildren(el('p', e.message, 'res bad')); }
  }

  function copyBtn(text, label) {
    const b = el('button', label || 'کۆپی'); b.type = 'button'; b.className = 'btn ghost';
    b.onclick = async () => { try { await navigator.clipboard.writeText(text); b.textContent = '✓'; setTimeout(() => b.textContent = label || 'کۆپی', 1500); } catch (e) {} };
    return b;
  }
  function card() { const c = el('div', undefined, 'card'); c.style.marginBottom = '12px'; return c; }

  let settings = {};
  function ceoSwitch(name, title, hint) {
    const box = card(); box.style.cssText += ';display:flex;align-items:center;gap:12px;border:2px solid ' + (settings[name] ? '#1f9d55' : 'var(--line)');
    const text = el('div'); text.style.flex = '1';
    text.append(el('b', '🤖 ' + title), el('p', hint, 'hint'));
    const sw = el('button', settings[name] ? 'ON' : 'OFF'); sw.type = 'button';
    sw.style.cssText = 'min-width:78px;min-height:40px;border-radius:999px;border:0;font-weight:900;cursor:pointer;color:#fff;background:' + (settings[name] ? '#1f9d55' : '#9aa1a8');
    sw.setAttribute('aria-pressed', !!settings[name]);
    sw.onclick = async () => { sw.disabled = true; try {
        await act('ceo-mode', { [name]: !settings[name] }); settings[name] = !settings[name];
        say(settings[name] ? '✓ CEO ئێستا ئەم کارانە لە جیاتی تۆ دەکات.' : '✓ ئەم کارانە دووبارە بۆ تۆ گەڕانەوە.', true);
        await window.loadApprovals(true);
      } catch (e) { say(e.message); } finally { sw.disabled = false; } };
    box.append(text, sw); return box;
  }

  async function loadPosts(lang = 'ku') {
    p1.replaceChildren(el('p', '…', 'empty'));
    const head = card();
    const sel = el('select'); for (const [k, v] of [['ku', 'کوردی'], ['en', 'English'], ['ar', 'العربية']]) { const o = el('option', v); o.value = k; o.selected = k === lang; sel.append(o); }
    sel.onchange = () => loadPosts(sel.value);
    head.append(el('h3', 'پۆستە ئامادەکراوەکان بۆ ٥ شیکارییەکەی ڕۆژ'),
      el('p', 'CMO و سەرنووسەر ئەم دەقانە بە ئۆتۆماتیکی ئامادە دەکەن. لینکی شیکارییەکە بۆ یەکەم کۆمێنتە. هیچ شتێک بەبێ ڕەزامەندیی تۆ بڵاو نابێتەوە.', 'hint'), sel);
    const blocks = [ceoSwitch('ceo_posts', 'CEO پۆستەکان بەڕێوە دەبات',
      'کاتێک ON بێت، CEO هەموو پۆستێکی ناو ڕێڕەوی بڵاوکردنەوە لە جیاتی تۆ دەپشکنێت، ڕەزامەندی دەدات و خشتەی دەکات. کاتێک OFF بێت، هەموو پۆستێک چاوەڕێی تۆ دەکات.'), head];
    try {
      const { drafts } = await get('/api/admin/social-drafts?lang=' + lang);
      if (!drafts.length) blocks.push(Object.assign(card(), { textContent: 'هیچ شیکارییەکی داهاتوو نییە.' }));
      for (const d of drafts) {
        const c = card();
        const title = el('p', d.match + ' · ' + fmt(d.kickoff) + ' UTC · ' + (d.free ? 'بەخۆڕایی' : 'Premium')); title.style.fontWeight = '800';
        const cap = el('pre', d.caption); cap.style.cssText = 'white-space:pre-wrap;background:var(--sf2);border-radius:10px;padding:10px;font:inherit;margin:8px 0';
        const com = el('div', undefined, 'copy'); com.append(el('code', d.comment), copyBtn(d.comment, 'کۆپیی کۆمێنت'));
        const row = el('div'); row.style.cssText = 'display:flex;gap:8px;flex-wrap:wrap;margin-top:8px';
        const open = el('a', 'بینینی شیکاری'); open.href = d.url; open.target = '_blank'; open.className = 'btn ghost';
        row.append(copyBtn(d.caption, 'کۆپیی دەق'), open);
        if (d.instagram) { const ig = el('a', 'پۆستی Instagram ـی یانە'); ig.href = d.instagram; ig.target = '_blank'; ig.className = 'btn ghost'; row.append(ig); }
        c.append(title, cap, com, row); blocks.push(c);
      }
    } catch (e) { blocks.push(Object.assign(card(), { textContent: e.message })); }

    // posts in the corporate publishing pipeline
    const pipe = card(); pipe.append(el('h3', 'پۆستەکانی ناو ڕێڕەوی بڵاوکردنەوە'));
    try {
      const social = await get('/api/admin/corporate/social');
      const live = (social.posts || []).filter(x => !['completed', 'cancelled'].includes(x.state));
      if (!social.live_runtime) pipe.append(el('p', 'بڵاوکردنەوەی ڕاستەوخۆ لە سێرڤەر کوژاوەیە، بۆیە پۆستی خشتەکراویش تا چالاکی نەکەیت ناڕوات.', 'hint'));
      if (!live.length) pipe.append(el('p', 'هیچ پۆستێک لە ڕێڕەوەکەدا نییە.', 'empty'));
      for (const x of live) {
        const c = el('div'); c.style.cssText = 'border-top:1px solid var(--line);padding:10px 0';
        const cap = el('pre', x.caption); cap.style.cssText = 'white-space:pre-wrap;font:inherit;margin:6px 0';
        c.append(el('p', x.platform + ' · ' + (STATE[x.state] || x.state) + ' · ' + fmt(x.due)), cap);
        const btns = el('div'); btns.style.cssText = 'display:flex;gap:8px;flex-wrap:wrap';
        const button = (label, fn, ghost) => { const b = el('button', label); b.type = 'button'; b.className = ghost ? 'btn ghost' : 'btn';
          b.onclick = async () => { b.disabled = true; try { await fn(); say('✓ ' + label, true); await loadPosts(sel.value); } catch (e) { say(e.message); } finally { b.disabled = false; } }; return b; };
        if (x.state === 'draft') btns.append(button('پشکنینی QA تۆمار بکە', () => act('social-review', { id: x.id, confirm: true })));
        if (x.state === 'validated') btns.append(button('پشکنینی CRO تۆمار بکە', () => act('social-review', { id: x.id, confirm: true })));
        if (x.state === 'reviewed') btns.append(button('ڕەزامەندی و خشتەکردن', async () => {
          const r = await act('social-schedule', { id: x.id });
          if (r.approval) say('داواکارییەکە چووە تابی «بڕیارەکان». لەوێ پەسەندی بکە و دواتر دووبارە ئەم دوگمەیە دابگرە.', true);
        }));
        if (['draft', 'validated', 'reviewed', 'scheduled', 'retry'].includes(x.state)) btns.append(button('هەڵوەشاندنەوە', () => act('social-cancel', { id: x.id }), true));
        c.append(btns); pipe.append(c);
      }
    } catch (e) { pipe.append(el('p', e.message, 'res bad')); }
    blocks.push(pipe);
    p1.replaceChildren(...blocks);
  }

  async function loadDecisions() {
    p2.replaceChildren(el('p', '…', 'empty'));
    try {
      const data = await get('/api/admin/corporate'); csrf = data.csrf || csrf; settings = data.settings || {};
      const now = new Date().toISOString();
      const pending = (data.approvals || []).filter(a => a.status === 'pending' && a.expires > now);
      const badge = document.getElementById('apBadge'); if (badge) { badge.hidden = !pending.length; badge.textContent = pending.length; }
      const list = [];
      const intro = card(); intro.append(el('h3', 'بڕیارەکانی چاوەڕێی تۆ'), el('p', 'بەڕێوەبەرەکان کاتێک کارێک خەرجی یان مەترسیی هەیە، لێرە ڕەزامەندیی تۆ وەردەگرن.', 'hint'));
      list.push(ceoSwitch('ceo_decisions', 'CEO بڕیار دەدات',
        'کاتێک ON بێت، CEO ئەم جۆرە بڕیارانە لە جیاتی تۆ پەسەند دەکات: پێشنیاری بەڕێوەبەرەکان و ئەرکی AI (لە ناو بودجەی دانراودا). گۆڕینی بودجە، مۆدێلی AI، بەشەکان و ڕێگەدان بە ئەکاونتی سۆشیال هەمیشە بۆ تۆ دەمێننەوە.'), intro);
      if (!pending.length) list.push(Object.assign(card(), { textContent: '✓ ئێستا هیچ بڕیارێک چاوەڕێی تۆ نییە.' }));
      for (const a of pending) {
        const c = card();
        let params = a.params; if (typeof params !== 'string') params = JSON.stringify(params, null, 1); else { try { params = JSON.stringify(JSON.parse(params), null, 1); } catch (e) {} }
        const pre = el('pre', params); pre.style.cssText = 'white-space:pre-wrap;overflow-wrap:anywhere;font-size:12px;background:var(--sf2);border-radius:10px;padding:8px;max-height:220px;overflow:auto';
        c.append(el('h3', ACTIONS[a.action] || a.action), el('p', 'داواکراوە: ' + fmt(a.created) + ' · بەسەردەچێت: ' + fmt(a.expires), 'hint'), pre);
        const row = el('div'); row.style.cssText = 'display:flex;gap:8px;flex-wrap:wrap;margin-top:8px';
        const decide = (label, verdict, ghost) => { const b = el('button', label); b.type = 'button'; b.className = ghost ? 'btn ghost' : 'btn';
          b.onclick = async () => { b.disabled = true; try {
            await act('approve', { id: a.id, verdict, fingerprint: a.fingerprint });
            if (verdict === 'approve' && APPLY.has(a.action)) await act('apply-approval', { id: a.id });
            if (verdict === 'approve' && a.action === 'generate' && a.task) await act('execute', { id: a.task, approval: a.id });
            say('✓ ' + label, true); await loadDecisions();
          } catch (e) { say(e.message); } finally { b.disabled = false; } }; return b; };
        row.append(decide('✓ ڕەزامەندی', 'approve'), decide('✕ ڕەتکردنەوە', 'reject', true));
        c.append(row); list.push(c);
      }
      p2.replaceChildren(...list);
    } catch (e) { p2.replaceChildren(el('p', e.message, 'res bad')); }
  }

  window.loadApprovals = async (keep) => { if (!keep) { say(''); pick(0); } await loadDecisions(); await loadPosts(); };
  // keep the badge fresh on any admin view
  setTimeout(() => loadDecisions().catch(() => {}), 1500);
})();
