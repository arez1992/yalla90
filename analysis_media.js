// Admin: attach an Instagram post (official embed) to each of the day's five analyses.
(() => {
  const root = document.querySelector('#v-corp');
  if (!root) return;
  const ku = () => (root.querySelector('.cc-shell')?.lang || document.documentElement.lang) === 'ckb';
  const tr = (en, k) => ku() ? k : en;
  const el = (tag, text) => { const n = document.createElement(tag); if (text !== undefined) n.textContent = text; return n; };
  async function call(path, method = 'GET', body) {
    const r = await fetch('/api/admin/analysis-media' + path, { method, cache: 'no-store',
      headers: { Authorization: 'Bearer ' + localStorage.getItem('kp_admin'), 'Content-Type': 'application/json' },
      body: body === undefined ? undefined : JSON.stringify(body) });
    let data = {}; try { data = await r.json(); } catch (e) {}
    if (!r.ok) throw Error(typeof data.detail === 'string' ? data.detail : 'Error ' + r.status);
    return data;
  }
  function install() {
    if (root.hidden || !root.firstElementChild || root.querySelector('#analysis-media')) return;
    const box = el('details'); box.id = 'analysis-media'; box.className = 'card';
    const list = el('div'), status = el('p'); status.setAttribute('role', 'status');
    box.append(el('summary', tr('Instagram photos for the 5 daily analyses', 'وێنەی Instagram بۆ ٥ شیکارییەکەی ڕۆژ')),
      el('p', tr('Paste the link of a post from the club\'s official Instagram. It is shown with Instagram\'s official embed (no download).',
                 'لینکی پۆستێک لە Instagram ـی فەرمیی یانەکە دابنێ. بە Embed ـی فەرمیی Instagram پیشان دەدرێت (دانابەزێنرێت).')),
      status, list);
    async function load() {
      list.textContent = '…';
      try {
        const { fixtures } = await call('');
        list.replaceChildren();
        if (!fixtures.length) { list.textContent = tr('No analyses scheduled.', 'هیچ شیکارییەک نییە.'); return; }
        for (const f of fixtures) {
          const row = el('div'); row.style.cssText = 'border:1px solid var(--line,#ddd);border-radius:12px;padding:10px;margin:8px 0';
          const head = el('p', f.match + ' · ' + f.kickoff.replace('T', ' ').slice(0, 16) + ' UTC · ' + (f.free ? tr('Free', 'بەخۆڕایی') : 'Premium'));
          head.style.cssText = 'font-weight:700;margin:0 0 6px';
          const input = el('input'); input.type = 'url'; input.value = f.url; input.placeholder = 'https://www.instagram.com/p/…';
          input.style.cssText = 'width:100%;box-sizing:border-box;padding:8px;border-radius:8px;border:1px solid var(--line,#ccc)';
          const save = el('button', tr('Save', 'پاشەکەوتکردن')); save.type = 'button'; save.className = 'btn';
          save.onclick = async () => { status.textContent = ''; save.disabled = true;
            try { const r = await call('/' + f.fixture, 'PUT', { url: input.value }); input.value = r.url; status.textContent = '✓ ' + f.match; }
            catch (e) { status.textContent = e.message; } finally { save.disabled = false; } };
          const view = el('a', tr('Open analysis', 'بینینی شیکاری')); view.href = '/analysis/match/' + f.fixture; view.target = '_blank';
          view.style.marginInlineStart = '10px';
          row.append(head, input, save, view); list.append(row);
        }
      } catch (e) { list.textContent = e.message; }
    }
    box.addEventListener('toggle', () => { if (box.open) load(); });
    root.append(box);
  }
  document.addEventListener('corporate:section', install);
  new MutationObserver(install).observe(root, { childList: true });
})();
