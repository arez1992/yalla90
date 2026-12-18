/* Telegram — admin tab: channel subscribers, Mini App users, launch sources and countries (real totals only). */
(()=>{
const $=id=>document.getElementById(id);
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const tok=()=>{try{return localStorage.getItem('kp_admin')}catch(e){return null}};
async function api(p,o={}){const r=await fetch(p,{...o,headers:{'Content-Type':'application/json',Authorization:'Bearer '+tok()}});let j=null;try{j=await r.json()}catch(e){}if(!r.ok)throw new Error(j?.detail||r.status);return j}
const N=v=>v==null?'—':new Intl.NumberFormat('en-US').format(v);
const sign=v=>v==null?'—':(v>0?'+':'')+N(v);
let RN=null;try{RN=new Intl.DisplayNames(['ckb','en'],{type:'region'})}catch(e){try{RN=new Intl.DisplayNames(['en'],{type:'region'})}catch(_){}}
const flag=cc=>/^[A-Z]{2}$/.test(cc)?String.fromCodePoint(...[...cc].map(c=>127397+c.charCodeAt(0))):'🌐';
const cname=cc=>{if(!/^[A-Z]{2}$/.test(cc))return 'نەزانراو';try{return RN?RN.of(cc):cc}catch(e){return cc}};
const SRC={bot:['🤖','دوگمەی بۆت (چاتی بۆت)'],channel:['📣','پۆستەکانی کەناڵ'],fantasy:['🛡','لینکی Fantasy'],league_invite:['👥','بانگهێشتی لیگ']};
const KIND={free:'شیکاری بەخۆڕایی',premium:'Premium teaser',lineups:'پێکهاتە',kickoff:'دەستپێک',result:'ئەنجام',news:'هەواڵ',results:'ئەنجامەکانی ڕۆژ',digest:'پوختەی ڕۆژ',
  record:'تۆماری هەفتە',fans:'باشترین هاندەران',awards:'Awards',power:'Power Rankings',wonderkids:'Wonderkids',fantasy:'Fantasy',quiz:'کویز',goal:'گۆڵ',halftime:'نیوەی یەکەم',app:'پۆستی ئەپ (pin)',
  premium_ad:'ڕیکلامی Premium',premium_proof:'Premium ڕاستدەرچوو',preview:'Premium ی بەخۆڕایی',compare:'بەراورد',round:'کۆتایی گەڕ',matchday:'MATCHDAY',
  stats:'باشترین گۆڵکاران',history:'مێژوو',transfer:'گواستنەوە',miniapp:'Mini App',other:'تر'};
const css=`
#v-tg .tgh{background:radial-gradient(120% 90% at 100% 0,#123a5a 0,#0d1a24 60%);color:#eef5fb;border-radius:20px;padding:22px 20px;margin-bottom:14px}
#v-tg .tgh small{color:#5ec8ff;font-weight:800;letter-spacing:.08em;font-size:12px}#v-tg .tgh h2{margin:4px 0 6px;font-size:24px;font-weight:900}
#v-tg .tgh p{margin:0;color:#a9bccb;font-size:13px;max-width:720px}
#v-tg .kpi b{font-size:26px}#v-tg .kpi small.up{color:var(--acc);font-weight:700}#v-tg .kpi small.dn{color:var(--bad);font-weight:700}
#v-tg .bars{direction:ltr;display:flex;align-items:flex-end;gap:3px;height:120px;padding:8px 0;border-bottom:1px solid var(--line)}
#v-tg .bars i{flex:1;min-width:3px;border-radius:4px 4px 0 0;background:linear-gradient(180deg,#2aabee,#1d7fb8);position:relative}
#v-tg .bars i:hover:after{content:attr(data-t);position:absolute;bottom:100%;left:50%;transform:translateX(-50%);white-space:nowrap;background:#0d1a24;color:#fff;font-size:11px;padding:3px 6px;border-radius:6px;margin-bottom:4px;z-index:2}
#v-tg .bx{display:flex;justify-content:space-between;font-size:11px;color:var(--mute);margin-top:4px;direction:ltr}
#v-tg .hb{display:grid;grid-template-columns:minmax(0,1fr) 120px auto;gap:10px;align-items:center;padding:8px 0;border-bottom:1px solid var(--line);font-size:14px}
#v-tg .hb .t{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}#v-tg .hb .g{height:8px;border-radius:9px;background:var(--sf2);overflow:hidden}
#v-tg .hb .g b{display:block;height:100%;background:#2aabee;border-radius:9px}#v-tg .hb .v{font-weight:800;min-width:56px;text-align:end;direction:ltr}
#v-tg .warn{background:var(--badbg);color:var(--bad);border-radius:12px;padding:10px 12px;font-size:13px;margin-bottom:12px}
#v-tg .rep{width:100%;border-collapse:collapse;font-size:13.5px}#v-tg .rep th,#v-tg .rep td{padding:9px 6px;border-bottom:1px solid var(--line);text-align:center}
#v-tg .rep th{color:var(--mute);font-size:12px;font-weight:700}#v-tg .rep td:first-child,#v-tg .rep th:first-child{text-align:start}
#v-tg .rep td b{font-weight:900}#v-tg .rep tr.best td{background:var(--accbg)}#v-tg .gap{display:flex;flex-wrap:wrap;gap:8px}
#v-tg .gap span{background:var(--badbg);color:var(--bad);border-radius:999px;padding:6px 12px;font-size:13px;font-weight:700}
`;
function report(r){if(!r)return '';const rows=r.rows||[];
  const t=rows.length?`<table class="rep"><thead><tr><th>جۆری پۆست</th><th>پۆست</th><th>سەردانی سایت</th><th>بۆ هەر پۆستێک</th><th>ئەکاونتی نوێ</th><th>👑 Premium</th></tr></thead><tbody>${
    rows.map(x=>`<tr class="${x.kind===r.best?'best':''}"><td>${esc(KIND[x.kind]||x.kind)}</td><td class="n">${N(x.posts)}</td><td class="n"><b>${N(x.visits)}</b></td><td class="n">${x.per_post==null?'—':x.per_post}</td><td class="n">${N(x.signups)}</td><td class="n"><b>${N(x.premium)}</b></td></tr>`).join('')
  }</tbody></table>`:'<p class="empty">هێشتا داتا نییە — لە ئێستاوە هەر سەردانێک لە پۆستێکی کەناڵەوە تۆمار دەکرێت</p>';
  const hs=r.hours||[],mx=Math.max(1,...hs.map(h=>h[1]));
  const hb=hs.length?`<div class="bars">${Array.from({length:24},(_,i)=>{const k=String(i).padStart(2,'0'),v=(hs.find(h=>h[0]===k)||[0,0])[1];return `<i style="height:${Math.max(2,v*100/mx)}%" data-t="${k}:00 · ${v}"></i>`}).join('')}</div><div class="bx"><span>00:00</span><span>12:00</span><span>23:00</span></div>`:'<p class="empty">هێشتا داتا نییە</p>';
  const gaps=(r.gaps||[]).length?`<div class="gap">${r.gaps.map(g=>`<span>${esc(g.label)} · ${g.posts}/${g.need}</span>`).join('')}</div>`:'<p class="empty" style="color:var(--acc)">✓ هەموو بەشەکانی سایت لەم هەفتەیەدا پۆست کراون</p>';
  return `<div class="card"><h2>📈 ڕاپۆرتی هەفتانە — کام پۆست کاری کرد (٧ ڕۆژ)</h2><p class="sub">سەردان، ئەکاونتی نوێ و کڕینی Premium بەپێی جۆری ئەو پۆستەی کەسەکە لێیەوە هات (بێ کووکی، تەنها هاشی ڕۆژانە). بینینی پۆست لە Bot API دا نییە.</p>${t}</div>
  <div class="cols"><div class="card"><h2>🕒 کاتی کلیککردن (کاتی بەغدا)</h2><p class="sub">ئەو کاتانەی خەڵک زۆرتر لە پۆستەکانەوە دێنە سایت</p>${hb}</div>
  <div class="card"><h2>🧭 بەشە لەبیرکراوەکان</h2><p class="sub">ئەو بەشانەی لەم هەفتەیەدا کەمتر لە پلان پۆست کراون</p>${gaps}</div></div>`}
function sec(){let s=$('v-tg');if(!s){s=document.createElement('section');s.id='v-tg';s.hidden=true;document.querySelector('main.w').append(s)}
  if(!$('tgcss')){const st=document.createElement('style');st.id='tgcss';st.textContent=css;document.head.append(st)}return s}
function bars(series,label){if(!series||!series.length)return '<p class="empty">هێشتا داتا نییە — ژمارەکان لە ئەمڕۆوە کۆ دەکرێنەوە</p>';
  const max=Math.max(...series.map(x=>x.n),1);
  return `<div class="bars">${series.map(x=>`<i style="height:${Math.max(3,Math.round(x.n/max*100))}%" data-t="${esc(x.day)} · ${N(x.n)} ${esc(label)}"></i>`).join('')}</div><div class="bx"><span>${esc(series[0].day)}</span><span>${esc(series[series.length-1].day)}</span></div>`}
function hbars(rows,name){if(!rows||!rows.length)return '<p class="empty">هێشتا داتا نییە</p>';const tot=rows.reduce((a,r)=>a+r[1],0)||1,max=Math.max(...rows.map(r=>r[1]),1);
  return rows.map(r=>`<div class="hb"><span class="t">${name(r[0])}</span><span class="g"><b style="width:${Math.round(r[1]/max*100)}%"></b></span><span class="v">${N(r[1])} · ${Math.round(r[1]*100/tot)}%</span></div>`).join('')}
function kpi(label,v,sub,cls){return `<div class="kpi"><span>${label}</span><b class="n">${v}</b>${sub?`<small class="${cls||''}">${sub}</small>`:''}</div>`}
function render(d){const s=sec(),c=d.channel,a=d.app;
  const cl=v=>v==null?'':v>0?'up':v<0?'dn':'';
  s.innerHTML=`<div class="tgh"><small>TELEGRAM</small><h2>کەناڵ و Mini App</h2>
    <p>ژمارەی ڕاستەقینەی بەشداربووانی کەناڵ (ڕۆژانە لە Telegram Bot API)، بەکارهێنەرانی Mini App بە بێ دووبارەبوونەوە، لە کوێوە هاتوون و لە چ وڵاتێکەوە. هیچ ژمارەیەک خەمڵێنراو نییە؛ وڵات لە IP ـی پەیوەندییەوەیە و نەزانراو وەک نەزانراو دەمێنێتەوە.</p></div>
  ${d.channel_configured?'':'<div class="warn">TELEGRAM_CHANNEL_ID دانەنراوە — ژمارەی بەشداربووان ناخوێندرێتەوە.</div>'}
  <div class="kpis">
   ${kpi('📣 بەشداربووانی کەناڵ',N(c.members),c.at?'نوێکراوەتەوە '+esc(c.at):'یەکەم خوێندنەوە لە ماوەی ٣٠ خولەکدا')}
   ${kpi('گەشەی ٧ ڕۆژ',sign(c.week),'بەشداربوو',cl(c.week))}
   ${kpi('گەشەی ٣٠ ڕۆژ',sign(c.month),'بەشداربوو',cl(c.month))}
   ${kpi('پۆستی کەناڵ (٧ ڕۆژ)',N(c.posts7),'بڵاوکراوە')}
  </div>
  <div class="kpis">
   ${kpi('📱 بەکارهێنەری Mini App ئەمڕۆ',N(a.dau),'بێ دووبارە (DAU)')}
   ${kpi('٧ ڕۆژ',N(a.wau),'بێ دووبارە (WAU)')}
   ${kpi('٣٠ ڕۆژ',N(a.mau),'بێ دووبارە (MAU)')}
   ${kpi('کردنەوەی ئەپ (٧ ڕۆژ)',N(a.launches7),'هەموو کردنەوەکان')}
  </div>
  <div class="kpis">
   ${kpi('ئەکاونتی تێلێگرام',N(a.accounts),'بەستراو بە YALLA90')}
   ${kpi('ئەکاونتی نوێ',N(a.signups7),'٧ ڕۆژ · '+N(a.signups30)+' لە ٣٠ ڕۆژ')}
   ${kpi('👑 Premium لە تێلێگرام',N(a.premium),'ئێستا چالاک')}
   ${kpi('🔔 ئاگادارکردنەوە',N(a.notify),'هەڵیانکردووە')}
  </div>
  <div class="kpis">
   ${kpi('🔗 سەردانی سایت لە تێلێگرامەوە',N(a.site_visits7),'٧ ڕۆژ · '+N(a.site_visits30)+' لە ٣٠ ڕۆژ')}
   ${kpi('↗ لە Mini App ـەوە بۆ سایت',N(a.handoffs7),'٧ ڕۆژ (Premium، شیکاری…)')}
  </div>
  <div class="card"><h2>🛑 وەستاندنی خێرای پۆستەکان</h2><p class="sub">${d.stopped?'<b style="color:var(--bad)">پۆستی ئۆتۆماتیکی ئێستا وەستاوە.</b> هیچ پۆستێک ناچێتە کەناڵ تا دەستی پێدەکەیتەوە.':'ئەگەر شتێکی هەڵە بینی، بە یەک کلیک هەموو پۆستە ئۆتۆماتیکییەکانی کەناڵ دەوەستێنرێن — بێ دیپلۆی.'}</p>
   <button type="button" class="btn ${d.stopped?'':'danger'}" id="tgStop" data-stop="${d.stopped?'0':'1'}">${d.stopped?'▶️ دەستپێکردنەوەی پۆستەکان':'🛑 وەستاندنی هەموو پۆستەکان'}</button></div>
  ${ownerCard(d.owner_report||{})}
  ${report(d.report)}
  <div class="cols">
   <div class="card"><h2>📣 بەشداربووانی کەناڵ — ٣٠ ڕۆژ</h2>${bars(c.series,'بەشداربوو')}</div>
   <div class="card"><h2>📱 بەکارهێنەری ڕۆژانەی Mini App — ٣٠ ڕۆژ</h2>${bars(a.series,'بەکارهێنەر')}</div>
  </div>
  <div class="cols">
   <div class="card"><h2>🌍 وڵاتی بەکارهێنەران (٣٠ ڕۆژ)</h2><p class="sub">یەک جار بۆ هەر بەکارهێنەرێک لە ڕۆژێکدا، بەپێی IP ـی پەیوەندی</p>${hbars(d.countries,cc=>flag(cc)+' '+esc(cname(cc)))}</div>
   <div class="card"><h2>🚪 لە کوێوە دێنە ناو ئەپ (٣٠ ڕۆژ)</h2><p class="sub">بەپێی لینکی کردنەوە (start parameter)</p>${hbars(d.sources,k=>(SRC[k]||['•',k])[0]+' '+esc((SRC[k]||['',k])[1]))}</div>
  </div>
  <div class="cols">
   <div class="card"><h2>🏳 وڵاتی ئەکاونت</h2><p class="sub">ئەو وڵاتەی بەکارهێنەری تێلێگرام لە کاتی دروستکردنی ئەکاونت هەڵیبژاردووە</p>${hbars(d.account_countries,cc=>flag(cc)+' '+esc(cname(cc)))}</div>
   <div class="card"><h2>🗣 زمانی تێلێگرام</h2><p class="sub">زمانی ئەپی تێلێگرامی بەکارهێنەران</p>${hbars(d.langs,l=>esc(l))}</div>
  </div>
  <div class="card"><h2>📰 پۆستەکانی کەناڵ بەپێی جۆر (٣٠ ڕۆژ)</h2>${hbars(c.by_kind,k=>esc(KIND[k]||k))}</div>
  <p class="hint">بینینی پۆستەکان (views) لە Bot API ـی تێلێگرامدا نییە؛ بۆیە لێرە نین. ژمارەی بەشداربووان هەر ٣٠ خولەک دەپشکنرێت و ڕۆژانە پاشەکەوت دەکرێت.</p>`}
function ownerCard(o){const err={owner_not_linked:'ئەکاونتی ئەدمین هێشتا بە تەلەگرام نەبەستراوە: یەک جار Mini App بکەرەوە و بە ئەکاونتی ئەدمین بچۆ ژوورەوە.',no_bot:'بۆتی تەلەگرام ڕێکنەخراوە.'};
  return `<div class="card"><h2>📊 ڕاپۆرتی ڕۆژانەی بەڕێوبەرەکان بۆ تەلەگرامی تۆ</h2><p class="sub">هەموو ڕۆژێک کاتژمێر ٩ی بەیانی (بەغدا) بۆتی YALLA90 کورتەی دوێنێ بۆت دەنێرێت، و کێشەی 🔴 گرنگ دەستبەجێ. تەنها ژمارە — هیچ زانیاریی تایبەتی بەکارهێنەران نانێردرێت.</p>
   <p>${o.linked?'✅ تەلەگرامی تۆ بەستراوە':'⚠️ '+err.owner_not_linked}${o.sent?' · دوایین ناردن: '+esc(o.sent):''}${o.error&&o.error!=='owner_not_linked'?' · <b style="color:var(--bad)">هەڵە: '+esc(err[o.error]||o.error)+'</b>':''}</p>
   <button type="button" class="btn" id="ownerSend" ${o.linked&&o.bot?'':'disabled'}>📨 ئێستا ناردنی تاقیکردنەوە</button></div>`}
document.addEventListener('click',async e=>{const b=e.target.closest('#ownerSend');if(!b)return;b.disabled=true;
  try{const r=await api('/api/admin/owner-report/send',{method:'POST',body:'{}'});alert(r.sent?'نێردرا — تەلەگرامەکەت بپشکنە.':'نەنێردرا: '+(r.error||''))}catch(err){alert(err.message)}load()});
async function load(){const s=sec();if(!s.innerHTML)s.innerHTML='<div class="card"><p class="empty">چاوەڕێ بکە…</p></div>';
  try{render(await api('/api/admin/telegram'))}catch(e){s.innerHTML=`<div class="card"><p class="empty">هەڵە: ${esc(e.message)}</p></div>`}}
document.addEventListener('click',async e=>{const b=e.target.closest('#tgStop');if(!b)return;const stop=b.dataset.stop==='1';
  if(stop&&!confirm('هەموو پۆستە ئۆتۆماتیکییەکانی کەناڵ بوەستێنرێن؟'))return;b.disabled=true;
  try{await api('/api/admin/telegram/stop',{method:'POST',body:JSON.stringify({stop})})}catch(err){alert(err.message)}load()});
window.loadTelegram=load;
})();
