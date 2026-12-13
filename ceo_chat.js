// Admin: "💬 CEO" — a chat with the company CEO, answered by the owner's AI key.
(() => {
  const el = (tag, text, cls) => { const n = document.createElement(tag); if (text != null) n.textContent = text; if (cls) n.className = cls; return n; };
  const token = () => localStorage.getItem('kp_admin');
  const css = `
  #ceoFab{position:fixed;inset-inline-start:18px;bottom:18px;z-index:90;border:0;border-radius:999px;padding:12px 18px;font:600 15px system-ui;
    background:#0f6b4c;color:#fff;box-shadow:0 6px 20px #0004;cursor:pointer}
  #ceoFab[hidden]{display:none}
  #ceoBox{position:fixed;inset-inline-start:18px;bottom:18px;z-index:91;width:min(440px,calc(100vw - 24px));height:min(640px,calc(100vh - 36px));
    background:var(--sf,#fff);color:var(--tx,#111);border:1px solid var(--line,#ddd);border-radius:16px;box-shadow:0 12px 40px #0005;
    display:flex;flex-direction:column;overflow:hidden}
  #ceoBox[hidden]{display:none}
  #ceoBox header{display:flex;align-items:center;gap:8px;padding:12px 14px;background:#0f6b4c;color:#fff}
  #ceoBox header b{flex:1;font-size:15px}
  #ceoBox header small{display:block;font-weight:400;opacity:.85;font-size:12px}
  #ceoBox header button{background:#ffffff22;color:#fff;border:0;border-radius:8px;padding:6px 9px;cursor:pointer}
  #ceoLog{flex:1;overflow:auto;padding:12px;display:flex;flex-direction:column;gap:10px;background:var(--sf2,#f5f7f6)}
  .ceo-msg{max-width:88%;padding:9px 12px;border-radius:14px;white-space:pre-wrap;line-height:1.6;font-size:14px;word-wrap:break-word}
  .ceo-msg.owner{align-self:flex-end;background:#0f6b4c;color:#fff;border-end-end-radius:4px}
  .ceo-msg.ceo{align-self:flex-start;background:var(--sf,#fff);border:1px solid var(--line,#ddd);border-end-start-radius:4px}
  .ceo-msg .ceo-meta{display:flex;gap:6px;align-items:center;margin-top:6px;font-size:11px;opacity:.75;white-space:normal}
  .ceo-msg .ceo-meta button{font-size:11px;padding:3px 7px;border-radius:7px;border:1px solid var(--line,#ccc);background:transparent;color:inherit;cursor:pointer}
  #ceoForm{display:flex;gap:8px;padding:10px;border-top:1px solid var(--line,#ddd);background:var(--sf,#fff)}
  #ceoForm textarea{flex:1;resize:none;min-height:44px;max-height:120px;padding:9px;border-radius:10px;border:1px solid var(--line,#ccc);font:14px system-ui;background:var(--sf2,#fff);color:inherit}
  #ceoForm button{border:0;border-radius:10px;padding:0 16px;background:#0f6b4c;color:#fff;font-weight:700;cursor:pointer}
  #ceoForm button:disabled{opacity:.5}
  .ceo-note{font-size:13px;padding:10px 12px;border-radius:10px;background:#fff4dc;color:#6b4a00;border:1px solid #f0d58c}
  .ceo-chips{display:flex;flex-wrap:wrap;gap:6px}
  .ceo-chips button{font-size:12px;padding:6px 9px;border-radius:999px;border:1px solid var(--line,#ccc);background:var(--sf,#fff);color:inherit;cursor:pointer}`;
  const REASON = {
    budget_not_confirmed: 'CEO هێشتا بە AI پەیوەست نییە: لە «ناوەندی کۆمپانیا ← مۆدێل و بەکارهێنان ← ڕێکخستنی بودجە» هەردوو چوارگۆشەکەی پشتڕاستکردنەوەی بودجە نیشانە بکە و پاشەکەوت بکە.',
    model_update_needed: 'مۆدێلی gpt-5-mini لەلایەن OpenAI داخرا. لە «ڕەزامەندی و بڵاوکردنەوە ← ئەو بڕیارانەی ڕەزامەندیی تۆیان دەوێت» داواکاریی «نوێکردنەوەی مۆدێلی OpenAI» پەسەند بکە.',
    not_connected: 'کلیلی OpenAI پەیوەست نییە یان مۆدێلەکە ناچالاکە («مۆدێل و بەکارهێنان»).',
    stopped: 'ڕاگرتنی فریاکەوتن چالاکە؛ تا لای نەبەیت CEO وەڵام ناداتەوە.',
    ai_disabled: 'AI لە سێرڤەرەکەدا کوژاوەتەوە.',
  };
  const STARTERS = ['ئەمڕۆ دۆخی کۆمپانیا چۆنە؟', 'پلانێکی ٧ ڕۆژە بۆ زیادکردنی سەردانیکەر لە گووگڵ دابنێ', 'بۆچی پرێمیەم نافرۆشرێت و چی بکەین؟', 'کام بەڕێوەبەر پێویستی بە یارمەتییە؟'];
  let csrf = '', busy = false, connected = false;

  function build() {
    if (document.getElementById('ceoFab')) return;
    const style = el('style'); style.textContent = css; document.head.append(style);
    const fab = el('button', '💬 قسە لەگەڵ CEO'); fab.id = 'ceoFab'; fab.type = 'button';
    const box = el('section'); box.id = 'ceoBox'; box.hidden = true; box.setAttribute('aria-label', 'چات لەگەڵ CEO'); box.dir = 'rtl';
    const head = el('header'); const title = el('b', 'CEO · بەڕێوەبەری گشتی'); const sub = el('small', '…'); sub.id = 'ceoState'; title.append(sub);
    const clear = el('button', '🗑'); clear.type = 'button'; clear.title = 'سڕینەوەی گفتوگۆ';
    const close = el('button', '✕'); close.type = 'button'; close.title = 'داخستن';
    head.append(title, clear, close);
    const log = el('div'); log.id = 'ceoLog'; log.setAttribute('aria-live', 'polite');
    const form = el('form'); form.id = 'ceoForm';
    const input = el('textarea'); input.placeholder = 'پرسیار بکە یان پلانێک داوا بکە…'; input.maxLength = 2000; input.rows = 2;
    const send = el('button', 'ناردن'); send.type = 'submit';
    form.append(input, send); box.append(head, log, form); document.body.append(fab, box);
    fab.onclick = () => { fab.hidden = true; box.hidden = false; load(); input.focus(); };
    close.onclick = () => { box.hidden = true; fab.hidden = false; };
    clear.onclick = async () => { if (!confirm('هەموو گفتوگۆکە بسڕدرێتەوە؟ پلانە پاشەکەوتکراوەکان دەمێننەوە.')) return; try { await post('ceo-chat-clear', {}); load(); } catch (e) { note(e.message); } };
    input.addEventListener('keydown', e => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); form.requestSubmit(); } });
    form.onsubmit = async e => {
      e.preventDefault(); const text = input.value.trim(); if (!text || busy || !connected) return;
      busy = true; send.disabled = true; input.value = '';
      add('owner', text); const wait = add('ceo', 'CEO بیر دەکاتەوە…'); wait.style.opacity = .6;
      try { const r = await post('ceo-chat', { text }); wait.remove(); add('ceo', r.text, r); }
      catch (err) { wait.remove(); note(err.message); }
      finally { busy = false; send.disabled = !connected; input.focus(); }
    };
  }

  async function post(op, body) {
    const r = await fetch('/api/admin/corporate/' + op, { method: 'POST', headers: { Authorization: 'Bearer ' + token(), 'Content-Type': 'application/json', 'X-Corporate-CSRF': csrf }, body: JSON.stringify(body) });
    let d = {}; try { d = await r.json(); } catch (_) {}
    if (!r.ok) throw Error(typeof d.detail === 'string' ? d.detail : 'هەڵە ' + r.status);
    return d;
  }

  function note(text) { const n = el('div', text, 'ceo-note'); document.getElementById('ceoLog').append(n); n.scrollIntoView({ block: 'end' }); }

  function add(who, text, m) {
    const log = document.getElementById('ceoLog');
    const b = el('div', text, 'ceo-msg ' + who); b.dir = 'auto';
    if (who === 'ceo' && m && m.id) {
      const meta = el('div', null, 'ceo-meta');
      if (m.cost != null) meta.append(el('span', '$' + (m.cost / 1e6).toFixed(4)));
      const save = el('button', m.saved ? '✓ پاشەکەوتکرا وەک پلان' : '📌 پاشەکەوت وەک پلانی کۆمپانیا'); save.type = 'button'; save.disabled = !!m.saved;
      save.onclick = async () => { try { await post('ceo-chat-plan', { id: m.id }); save.textContent = '✓ پاشەکەوتکرا وەک پلان'; save.disabled = true; } catch (e) { note(e.message); } };
      const copy = el('button', 'کۆپی'); copy.type = 'button'; copy.onclick = () => navigator.clipboard?.writeText(text).then(() => { copy.textContent = '✓'; });
      meta.append(save, copy); b.append(meta);
    }
    log.append(b); b.scrollIntoView({ block: 'end' }); return b;
  }

  async function load() {
    const log = document.getElementById('ceoLog'), state = document.getElementById('ceoState');
    try {
      const r = await fetch('/api/admin/corporate/ceo-chat', { cache: 'no-store', headers: { Authorization: 'Bearer ' + token() } });
      const d = await r.json(); if (!r.ok) throw Error(typeof d.detail === 'string' ? d.detail : 'هەڵە ' + r.status);
      csrf = d.csrf; connected = d.status.connected;
      state.textContent = connected ? '● پەیوەستە بە AI (' + d.status.model + ')' : '○ پەیوەست نییە بە AI';
      document.querySelector('#ceoForm button').disabled = !connected;
      log.replaceChildren();
      if (!connected) note(REASON[d.status.reason] || 'CEO پەیوەست نییە.');
      if (!d.messages.length) {
        add('ceo', 'سڵاو! من CEO ـی YALLA90 ـم. ژمارەکانی گەشە، ئامانجەکانی هەفتە و کاری ئەمڕۆی هەموو بەڕێوەبەرەکان لەبەردەستمدایە. پرسیار بکە یان پلانێک داوا بکە.');
        const chips = el('div', null, 'ceo-chips'); STARTERS.forEach(s => { const c = el('button', s); c.type = 'button'; c.onclick = () => { const t = document.querySelector('#ceoForm textarea'); t.value = s; document.getElementById('ceoForm').requestSubmit(); }; chips.append(c); });
        log.append(chips);
      }
      d.messages.forEach(m => add(m.who, m.text, m));
    } catch (e) { state.textContent = '○'; log.replaceChildren(); note(e.message); }
  }

  const start = () => { if (token()) build(); };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
  const timer = setInterval(() => { if (token() && !document.getElementById('ceoFab') && document.querySelector('#tabs')) build(); if (document.getElementById('ceoFab')) clearInterval(timer); }, 1500);
})();
