/* Smart Analysis Engine — admin tab. Shows the engine's real plan: priority, quality gate, daily volume, accuracy, topics. */
(()=>{
const $=id=>document.getElementById(id);
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const tok=()=>{try{return localStorage.getItem('kp_admin')}catch(e){return null}};
async function api(p,o={}){const r=await fetch(p,{...o,headers:{'Content-Type':'application/json',Authorization:'Bearer '+tok()}});let j=null;try{j=await r.json()}catch(e){}if(!r.ok)throw new Error(j?.detail||r.status);return j}
const N=v=>v==null?'—':new Intl.NumberFormat('en-US').format(v);
const TYPE={worldcup:'🌍 جامی جیهانی',ucl:'⭐ چامپیۆنز لیگ',busy:'🔥 ڕۆژی پڕ یاری',normal:'📅 ڕۆژی ئاسایی',rest:'😴 ڕۆژی ئارام'};
const PART={competition:'گرنگی پاڵەوانێتی',fame:'ناوبانگی یانەکان',demand:'داواکاری سەردانیکەران',stakes:'گرنگی ئەنجام (خشتە)',google:'Google (Search Console)',data:'تەواوی داتا',revenue:'توانای داهات'};
const FAIL={probabilities:'ڕێژەکانی بردنەوە نادروستن',pick:'پێشبینی سەرەکی نییە',xg:'xG نییە',freshness:'داتای مۆدێل کۆنە',teams:'ناوی تیم نییە',form:'فۆڕم نییە',table:'خشتە نییە',averages:'تێکڕای گۆڵ نییە',h2h:'ڕووبەڕووبوونەوە نییە'};
const TOPIC={title_race:'🏆 کێبڕکێی نازناو',relegation:'⬇️ شەڕی دابەزین',form_run:'🔥 زنجیرەی بردنەوە'};
const css=`
#v-ae .aeh{background:#111512;color:#f3f6ef;border-radius:20px;padding:22px 20px;margin-bottom:14px;position:relative;overflow:hidden}
#v-ae .aeh small{color:#c6ff3d;font-weight:800;letter-spacing:.08em;font-size:12px}
#v-ae .aeh h2{margin:4px 0 6px;font-size:24px;font-weight:900}
#v-ae .aeh p{margin:0;color:#b6beb1;font-size:13px;max-width:680px}
#v-ae .flow{display:flex;flex-wrap:wrap;gap:6px;margin-top:12px;font-size:12px;font-weight:700}
#v-ae .flow span{background:#ffffff14;color:#e4ecd9;border-radius:999px;padding:4px 10px}#v-ae .flow em{color:#c6ff3d;font-style:normal}
#v-ae .kpi b{font-size:26px}
#v-ae .pr{border-bottom:1px solid var(--line);padding:10px 0}
#v-ae .pr .prt{display:grid;grid-template-columns:auto minmax(0,1fr) auto;gap:10px;align-items:center}
#v-ae .pr i.r{font-style:normal;color:var(--mute);font-weight:800;width:22px;text-align:center}
#v-ae .pr b.s{font-size:18px;color:var(--acc)}
#v-ae .pr u{display:block;height:6px;border-radius:3px;background:var(--line);margin:6px 0;overflow:hidden;text-decoration:none}
#v-ae .pr u::after{content:"";display:block;height:100%;width:var(--p);background:var(--acc)}
#v-ae .chips{display:flex;flex-wrap:wrap;gap:4px}
#v-ae .chips span{font-size:11px;background:var(--sf2);border-radius:6px;padding:2px 7px;color:var(--mute)}
#v-ae .chips span.miss{opacity:.6;text-decoration:line-through}
#v-ae .days{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,130px),1fr));gap:8px}
#v-ae .days div{border:1px solid var(--line);border-radius:12px;padding:10px}
#v-ae .days b{display:block;font-size:22px}#v-ae .days small{display:block;color:var(--mute);font-size:12px}
#v-ae .q{font-size:12px;font-weight:800;border-radius:6px;padding:2px 8px;background:var(--accbg);color:var(--acc)}
#v-ae .q.bad{background:var(--badbg);color:var(--bad)}
#v-ae .lr{grid-template-columns:130px minmax(0,1fr) 44px}#v-ae .rules li{margin-bottom:4px;font-size:13px}
`;
function sec(){let s=$('v-ae');if(!s){s=document.createElement('section');s.id='v-ae';s.hidden=true;document.querySelector('main.w').append(s)}
  if(!$('aecss')){const st=document.createElement('style');st.id='aecss';st.textContent=css;document.head.append(st)}return s}
const row=(r,i,W)=>`<div class="pr"><div class="prt"><i class="r">${i}</i><div><b><bdi>${esc(r.home)}</bdi> – <bdi>${esc(r.away)}</bdi></b><br><small style="color:var(--mute)" class="n">${esc((r.kickoff||'').slice(0,16).replace('T',' '))} UTC</small></div>
  <div style="text-align:end"><b class="s n">${r.priority}/100</b><br><span class="q ${r.ok?'':'bad'}">کوالیتی ${r.quality}</span></div></div>
  <u style="--p:${r.priority}%"></u><div class="chips">${Object.entries(r.parts).map(([k,v])=>`<span class="${(r.missing||[]).includes(k)?'miss':''}" title="${esc(PART[k])}">${esc(PART[k])} ${v}/${W[k]}</span>`).join('')}</div>
  ${r.fails?.length?`<div class="chips" style="margin-top:4px">${r.fails.map(f=>`<span style="color:var(--bad)">✕ ${esc(FAIL[f]||f)}</span>`).join('')}</div>`:''}</div>`;
function render(d){const s=sec();
  if(!d.ready){s.innerHTML='<div class="card"><p class="empty">مۆدێلی پێشبینی هێشتا داتای ئامادە نەکردووە.</p></div>';return}
  const T=d.today,W=d.weights,LN=d.league_names||{};
  const acc=Object.entries(d.accuracy||{}).sort((a,b)=>b[1].n-a[1].n).slice(0,12);
  s.innerHTML=`
  <div class="aeh"><small>SMART ANALYSIS ENGINE</small><h2>ناوەندی زیرەکی شیکردنەوە</h2>
    <p>سیستەمەکە خۆی بڕیار دەدات کام یاری شیکردنەوەی بۆ بکرێت و چەند دانە لە ڕۆژێکدا، بەپێی گرنگی یارییەکان، داواکاری سەردانیکەران، داتای بەردەست و کوالیتی. هەموو ژمارەکان ڕاستەقینەن.</p>
    <div class="flow">${['داتا','نمرەی گرنگی','پشکنینی کوالیتی','ژمارەی ڕۆژانە','بڵاوکردنەوە بە ٢٠ زمان','پێوان','فێربوون'].map(x=>`<span>${x}</span>`).join('<em>←</em>')}</div></div>
  <div class="kpis">
    <div class="kpi"><span>شیکردنەوەی ${esc(T.day)}</span><b class="n">${N(T.volume)}</b><small>${esc(TYPE[T.type]||'—')}</small></div>
    <div class="kpi"><span>وەشانی زمانەوانی</span><b class="n">${N(T.versions)}</b><small>${d.languages} زمان</small></div>
    <div class="kpi"><span>تێکڕای کوالیتی</span><b class="n">${d.avg_quality??'—'}</b><small>کەمترین بۆ بڵاوکردنەوە: ${d.quality_min}</small></div>
    <div class="kpi"><span>ڕەتکراوە (ئەمڕۆ)</span><b class="n">${N(T.rejected.length)}</b><small>بە هۆکارەوە</small></div>
    <div class="kpi gold"><span>خەرجی AI</span><b class="n">$${d.ai_cost}</b><small>لە مۆدێلەوە دروست دەکرێت</small></div>
  </div>
  <div class="card"><h2>ژمارەی گونجاوی ڕۆژانە</h2><p class="sub">بەپێی جۆری ڕۆژ؛ سنووری خاوەن: <b class="n">${d.cap}</b></p>
    <div class="days">${d.days.map(x=>`<div><small class="n">${esc(x.day)}</small><b class="n">${x.volume}</b><small>${esc(TYPE[x.type]||x.type)}</small><small class="n">${x.range[0]}–${x.range[1]} · ${x.fixtures} یاری${x.rejected?` · ${x.rejected} ڕەتکراوە`:''}</small></div>`).join('')}</div>
    <form id="aeCap" class="bar" style="margin-top:12px"><input type="number" min="5" max="50" name="cap" value="${d.cap}" aria-label="سنووری ڕۆژانە"><button class="btn" type="submit">گۆڕینی سنوور</button></form><p class="res" id="aeMsg" hidden></p></div>
  <div class="card"><h2>ڕیزبەندی گرنگی یارییەکان</h2><p class="sub">ئەو یاریانەی ئەمڕۆ شیکردنەوەیان بۆ دەکرێت. بەشی خەتکێشراو داتای نییە و نمرەی ٠ وەرگرتووە.</p>
    ${T.picks.slice(0,10).map((r,i)=>row(r,i+1,W)).join('')||'<p class="empty">هیچ</p>'}${T.picks.length>10?`<details><summary style="cursor:pointer;padding:10px 0;font-weight:700">${T.picks.length-10} یاری تر</summary>${T.picks.slice(10).map((r,i)=>row(r,i+11,W)).join('')}</details>`:''}</div>
  ${T.next.length?`<div class="card"><h2>لە ڕیزدا</h2><p class="sub">کوالیتیان باشە بەڵام لە سنووری ئەمڕۆ دەرچوون</p>${T.next.map((r,i)=>row(r,i+1,W)).join('')}</div>`:''}
  ${T.rejected.length?`<div class="card"><h2>پشکنینی کوالیتی — ڕەتکراوە</h2><p class="sub">ژێر ${d.quality_min} نمرە یان داتای سەرەکی نییە؛ بڵاو ناکرێنەوە</p>${T.rejected.slice(0,15).map((r,i)=>row(r,i+1,W)).join('')}</div>`:''}
  <div class="cols">
    <div class="card"><h2>فێربوونی خۆکار — ڕاستیی پێشبینی</h2><p class="sub">پێشبینی سەرەکی بەراورد بە ئەنجامی ڕاستەقینە، ٦٠ ڕۆژ</p>
      ${acc.length?acc.map(([k,v])=>`<div class="lr"><span>${esc(LN[k]||k)}</span><u style="--p:${v.pct}%"></u><b class="n">${v.pct}%</b></div><small class="hint n" style="display:block;margin:-6px 0 8px">${v.hits}/${v.n}</small>`).join(''):'<p class="empty">هێشتا ئەنجام نییە</p>'}</div>
    <div class="card"><h2>دۆزینەوەی بابەت${d.topics.length?'':''}</h2><p class="sub">پێشنیار بۆ EDITOR لە داتای خولەکانەوە — خۆکار بڵاو ناکرێنەوە</p>
      ${d.topics.length?d.topics.map(x=>`<div class="kv"><span>${esc(TOPIC[x.kind]||x.kind)}<br><small><bdi>${esc(x.facts)}</bdi></small></span><b class="n">${x.score}</b></div>`).join(''):'<p class="empty">ئێستا بابەتی تایبەت نییە</p>'}</div>
  </div>
  <div class="card rules"><h2>یاساکانی سیستەم</h2><ul>
    <li>نمرەی گرنگی (١٠٠): ${Object.entries(W).map(([k,v])=>`${esc(PART[k])} ${v}`).join(' · ')}.</li>
    <li>داواکاری و توانای داهات لە سەردانی ٢٨ ڕۆژی ڕابردووی سایتەکەوە دێن و هەر ٣٠ خولەک نوێ دەبنەوە (فێربوون).</li>
    <li>Google: ${d.google_connected?'✓ لە Search Console ەوە دێت.':'✕ Search Console پەیوەست نەکراوە یان هێشتا داتای نییە، بۆیە ئەم بەشە ٠ ـە.'}</li>
    <li>کوالیتی: ڕێژەکان ٣٠، پێشبینی ١٥، xG ١٠، نوێیی داتا ١٥، ناوی تیم ١٠، فۆڕم ٨، خشتە ٤، تێکڕا ٤، ڕووبەڕووبوونەوە ٤. ژێر ${d.quality_min} بڵاو ناکرێتەوە.</li>
    <li>کاتی بڵاوکردنەوە: پێش یاری لە ٤٨ کاتژمێر پێش دەستپێکردن، و پێداچوونەوە دوای کۆتایی یاری.</li>
    <li>بودجە: شیکردنەوەکان لە مۆدێلی ئاماری سایتەکەوە دروست دەکرێن و هیچ خەرجی AI یان نییە. ئەگەر داتای ڕۆژێک ئامادە نەبوو، شێوازی پێشووی هەڵبژاردن بەکاردێت.</li></ul>
    <p class="hint">پێوانی دوایین: <span class="n">${esc((d.measured||'—').replace('T',' ').slice(0,16))}</span></p></div>`;
  $('aeCap').onsubmit=async e=>{e.preventDefault();const m=$('aeMsg');m.hidden=false;try{await api('/api/admin/analysis-engine',{method:'POST',body:JSON.stringify({cap:+e.target.cap.value})});m.className='res ok';m.textContent='پاشەکەوت کرا.';setTimeout(load,500)}catch(err){m.className='res bad';m.textContent='هەڵە: '+err.message}};
}
async function load(){const s=sec();s.innerHTML='<div class="card"><p class="empty">چاوەڕێ بکە…</p></div>';
  try{render(await api('/api/admin/analysis-engine'))}catch(e){s.innerHTML=`<div class="card"><p class="empty">هەڵە: ${esc(e.message)}</p></div>`}}
window.loadAnalysisEngine=load;
})();
