/* Internal Linking — admin tab: real crawl results (broken links, orphan pages) and real click counters. */
(()=>{
const $=id=>document.getElementById(id);
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const tok=()=>{try{return localStorage.getItem('kp_admin')}catch(e){return null}};
async function api(p,o={}){const r=await fetch(p,{...o,headers:{'Content-Type':'application/json',Authorization:'Bearer '+tok()}});let j=null;try{j=await r.json()}catch(e){}if(!r.ok)throw new Error(j?.detail||r.status);return j}
const N=v=>v==null?'—':new Intl.NumberFormat('en-US').format(v);
const CTX={text:'لینک لە ناو دەق',hub:'پەڕەی ناوەندی یانە/یاریزان',related:'بەردەوام بە لە گەڕان',nav:'گۆڕینی خول/جۆر',search:'گەڕان (پەڕەی سەرەکی)'};
const css=`
#v-ln .lnh{background:#111512;color:#f3f6ef;border-radius:20px;padding:22px 20px;margin-bottom:14px}
#v-ln .lnh small{color:#c6ff3d;font-weight:800;letter-spacing:.08em;font-size:12px}#v-ln .lnh h2{margin:4px 0 6px;font-size:24px;font-weight:900}
#v-ln .lnh p{margin:0;color:#b6beb1;font-size:13px;max-width:680px}#v-ln .lnh .btn{background:#c6ff3d;color:#111512;margin-top:12px}
#v-ln .kpi b{font-size:26px}#v-ln .kpi.bad b{color:var(--bad)}#v-ln .kpi.ok b{color:var(--acc)}
#v-ln .lst{max-height:360px;overflow:auto;border:1px solid var(--line);border-radius:12px}
#v-ln .lst div{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:8px;padding:8px 10px;border-bottom:1px solid var(--line);font-size:13px}
#v-ln .lst code{direction:ltr;text-align:left;overflow-wrap:anywhere}#v-ln .lst small{color:var(--mute)}
`;
function sec(){let s=$('v-ln');if(!s){s=document.createElement('section');s.id='v-ln';s.hidden=true;document.querySelector('main.w').append(s)}
  if(!$('lncss')){const st=document.createElement('style');st.id='lncss';st.textContent=css;document.head.append(st)}return s}
let poll=null;
function render(d){const s=sec(),a=d.audit,st=d.stats;
  s.innerHTML=`<div class="lnh"><small>INTERNAL LINKING</small><h2>زیرەکی لینکی ناوخۆیی</h2>
   <p>لینکی خۆکار لە ناو هەواڵ و شیکردنەوەکان (زۆرترین ${d.max_per_article} بۆ هەر وتارێک، تەنها بۆ پەڕەی هەبوو)، پەڕەی ناوەندی بۆ هەر یانە و یاریزانێک، پێوانی کلیک و پشکنینی ڕۆژانەی لینکە شکاوەکان. هەموو ژمارەکان ڕاستەقینەن.</p>
   <button class="btn sm" id="lnScan" type="button" ${d.running?'disabled':''}>${d.running?'پشکنین بەردەوامە…':'پشکنینی ئێستا'}</button></div>
  <div class="kpis">
   <div class="kpi"><span>پەڕەی پشکنراو</span><b class="n">${N(a?.pages)}</b><small>${a?esc(a.at.replace('T',' ').slice(0,16))+' UTC':'هێشتا پشکنین نەکراوە'}</small></div>
   <div class="kpi"><span>لینکی ناوخۆیی دۆزراوە</span><b class="n">${N(a?.links)}</b><small>تێکڕا ${a?a.per_page:'—'} بۆ هەر پەڕەیەک</small></div>
   <div class="kpi ${a&&a.broken_n?'bad':'ok'}"><span>لینکی شکاو</span><b class="n">${N(a?.broken_n)}</b><small>404 / 5xx</small></div>
   <div class="kpi ${a&&a.orphans_n?'bad':'ok'}"><span>پەڕەی بێ لینک (Orphan)</span><b class="n">${N(a?.orphans_n)}</b><small>لە ${N(a?.sitemap)} پەڕەی sitemap</small></div>
   <div class="kpi"><span>کلیکی لینک (٢٨ ڕۆژ)</span><b class="n">${N(st.clicks)}</b><small>${N(st.views)} جار بینراون</small></div>
  </div>
  <div class="card"><h2>کارایی بەپێی جۆری لینک</h2><p class="sub">بینین = ئەو پەڕانەی ئەم جۆرە لینکەیان تێدا بووە؛ ڕێژەی کلیک = کلیک ÷ بینین (٢٨ ڕۆژ)</p>
   <table><thead><tr><th>جۆر</th><th>بینین</th><th>کلیک</th><th>CTR</th></tr></thead><tbody>${st.contexts.map(r=>`<tr><td>${esc(CTX[r.ctx]||r.ctx)}</td><td class="n">${N(r.views)}</td><td class="n">${N(r.clicks)}</td><td class="n">${r.ctr==null?'—':r.ctr+'%'}</td></tr>`).join('')}</tbody></table></div>
  <div class="cols">
   <div class="card"><h2>زۆرترین کلیک بۆ</h2><p class="sub">سیستەمەکە بەم ڕیزبەندییە کارتەکانی «بەردەوام بە» و پەڕەی ناوەندی ڕیز دەکات</p>
    ${st.targets.length?st.targets.map(([k,n])=>`<div class="kv"><span><code>${esc(k)}</code></span><b class="n">${N(n)}</b></div>`).join(''):'<p class="empty">هێشتا کلیک نییە</p>'}</div>
   <div class="card"><h2>لینکی شکاو</h2><p class="sub">ئەو لینکانەی لە پەڕەکانی سایتەکەدا هەن بەڵام هەڵە دەگەڕێننەوە</p>
    ${a&&a.broken.length?`<div class="lst">${a.broken.map(b=>`<div><code>${esc(b.path)}</code><b class="n">${b.status}</b><small>لە: <code>${esc(b.from||'—')}</code></small></div>`).join('')}</div>`:`<p class="empty">${a?'✓ هیچ لینکێکی شکاو نییە':'—'}</p>`}</div>
  </div>
  <div class="cols">
   <div class="card"><h2>🔎 زۆرترین گەڕان</h2><p class="sub">ئەوەی سەردانیکەران لە پەڕەی سەرەکی بەدوایدا گەڕاون (٢٨ ڕۆژ) · کۆ: ${N(d.search.total)}${Object.keys(d.search.picks).length?' · هەڵبژاردن: '+Object.entries(d.search.picks).map(([k,v])=>({player:'یاریزان',team:'یانە',league:'خول'}[k]||k)+' '+N(v)).join(' · '):''}</p>
    ${d.search.top.length?d.search.top.map(([q,n])=>`<div class="kv"><span><bdi>${esc(q)}</bdi></span><b class="n">${N(n)}</b></div>`).join(''):'<p class="empty">هێشتا گەڕان نییە</p>'}</div>
   <div class="card"><h2>❗ گەڕانی بێ ئەنجام</h2><p class="sub">ئەوەی خەڵک دەیەوێت بەڵام لە سایتەکەدا نییە — دەرفەتی ناوەڕۆکی نوێ</p>
    ${d.search.none.length?d.search.none.map(([q,n])=>`<div class="kv"><span><bdi>${esc(q)}</bdi></span><b class="n">${N(n)}</b></div>`).join(''):'<p class="empty">✓ هیچ</p>'}</div>
  </div>
  <div class="card"><h2>پەڕەی بێ لینک (Orphan)</h2><p class="sub">لە sitemap ـدان بەڵام هیچ پەڕەیەکی پشکنراو لینکی بۆ نەکردوون. بەشێکی ئاسایییە بۆ پەڕە قووڵەکان؛ پەڕە گرنگەکان دەبێت لینکیان هەبێت.</p>
   ${a&&a.orphans.length?`<div class="lst">${a.orphans.map(p=>`<div><code>${esc(p)}</code><span></span></div>`).join('')}</div>`:`<p class="empty">${a?'✓ هیچ':'—'}</p>`}</div>
  <p class="hint">پشکنین ڕۆژانە خۆکار دەکرێت (تا ٢٥٠ پەڕە و ١٢٠٠ لینک) لە ناو سێرڤەرەکەوە؛ هیچ خەرجییەکی نییە.</p>`;
  $('lnScan').onclick=async()=>{try{await api('/api/admin/links/scan',{method:'POST'});load()}catch(e){alert(e.message)}};
  clearTimeout(poll);if(d.running)poll=setTimeout(load,6000)}
async function load(){const s=sec();if(!s.innerHTML)s.innerHTML='<div class="card"><p class="empty">چاوەڕێ بکە…</p></div>';
  try{render(await api('/api/admin/links'))}catch(e){s.innerHTML=`<div class="card"><p class="empty">هەڵە: ${esc(e.message)}</p></div>`}}
window.loadLinks=load;
})();
