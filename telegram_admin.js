/* Telegram — admin tab: channel subscribers, Mini App users, launch sources and countries (real totals only). */
(()=>{
const $=id=>document.getElementById(id);
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const tok=()=>{try{return localStorage.getItem('kp_admin')}catch(e){return null}};
async function api(p){const r=await fetch(p,{headers:{Authorization:'Bearer '+tok()}});let j=null;try{j=await r.json()}catch(e){}if(!r.ok)throw new Error(j?.detail||r.status);return j}
const N=v=>v==null?'—':new Intl.NumberFormat('en-US').format(v);
const sign=v=>v==null?'—':(v>0?'+':'')+N(v);
let RN=null;try{RN=new Intl.DisplayNames(['ckb','en'],{type:'region'})}catch(e){try{RN=new Intl.DisplayNames(['en'],{type:'region'})}catch(_){}}
const flag=cc=>/^[A-Z]{2}$/.test(cc)?String.fromCodePoint(...[...cc].map(c=>127397+c.charCodeAt(0))):'🌐';
const cname=cc=>{if(!/^[A-Z]{2}$/.test(cc))return 'نەزانراو';try{return RN?RN.of(cc):cc}catch(e){return cc}};
const SRC={bot:['🤖','دوگمەی بۆت (چاتی بۆت)'],channel:['📣','پۆستەکانی کەناڵ'],fantasy:['🛡','لینکی Fantasy'],league_invite:['👥','بانگهێشتی لیگ']};
const KIND={free:'شیکاری بەخۆڕایی',premium:'Premium teaser',lineups:'پێکهاتە',kickoff:'دەستپێک',result:'ئەنجام',news:'هەواڵ',results:'ئەنجامەکانی ڕۆژ',digest:'پوختەی ڕۆژ',
  record:'تۆماری هەفتە',fans:'باشترین هاندەران',awards:'Awards',power:'Power Rankings',wonderkids:'Wonderkids',fantasy:'Fantasy',quiz:'کویز',goal:'گۆڵ',halftime:'نیوەی یەکەم',app:'پۆستی ئەپ (pin)'};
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
`;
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
async function load(){const s=sec();if(!s.innerHTML)s.innerHTML='<div class="card"><p class="empty">چاوەڕێ بکە…</p></div>';
  try{render(await api('/api/admin/telegram'))}catch(e){s.innerHTML=`<div class="card"><p class="empty">هەڵە: ${esc(e.message)}</p></div>`}}
window.loadTelegram=load;
})();
