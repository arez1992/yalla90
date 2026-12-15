/* Revenue Intelligence — admin tab. Real data only: AdSense (owner OAuth), Premium (payments), AI spend, owner-entered costs.
   A missing source shows "—"; estimates are labelled as estimates. */
(()=>{
const $=id=>document.getElementById(id);
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const tok=()=>{try{return localStorage.getItem('kp_admin')}catch(e){return null}};
async function api(p,o={}){const r=await fetch(p,{...o,headers:{'Content-Type':'application/json',Authorization:'Bearer '+tok()}});let j=null;try{j=await r.json()}catch(e){}if(!r.ok)throw new Error(j?.detail||r.status);return j}
const nf=new Intl.NumberFormat('en-US');
const N=v=>v==null?'—':nf.format(v);
const M=(v,d=2)=>v==null||isNaN(v)?'—':'$'+Number(v).toLocaleString('en-US',{minimumFractionDigits:d,maximumFractionDigits:d});
const P=v=>v==null?'—':v+'%';
const n=s=>`<span class="n">${s}</span>`;
const ROLE={CEO:'CEO',CFO:'CFO',CMO:'CMO',CPO:'CPO',CTO:'CTO',EDITOR:'EDITOR',Growth:'Growth Engine'};
const SEC={home:'سەرەکی',match:'یارییەکان',analysis:'شیکاری',news:'هەواڵ',league:'خولەکان',team:'تیپەکان',player:'یاریزانان',
  compare:'بەراوردکردن',stats:'ئامار',history:'مێژوو',quiz:'کویز',market:'بازاڕی گواستنەوە',transfers:'گواستنەوەکان',
  latest:'نوێترین',leaderboard:'پێشەنگەکان',about:'دەربارە',legal:'یاسایی',other:'هیتر'};
const LANG={en:'English',ar:'العربية',ku:'کوردی',es:'Español',pt:'Português',fr:'Français',tr:'Türkçe',fa:'فارسی',id:'Indonesia',hi:'हिन्दी',
  de:'Deutsch',it:'Italiano',nl:'Nederlands',ja:'日本語',ko:'한국어',pl:'Polski',sv:'Svenska',vi:'Tiếng Việt',th:'ไทย',no:'Norsk'};
const flag=cc=>cc&&/^[A-Z]{2}$/.test(cc)?String.fromCodePoint(...[...cc].map(c=>127397+c.charCodeAt(0))):'🌐';
const ADV={
  connect:a=>['AdSense پەیوەست نەکراوە','بێ پەیوەستکردن داهاتی ڕیکلام، RPM و وڵاتەکان نازانرێن. لە بەشی Growth پەیوەستی بکە.'],
  checkout:a=>['پارەدان تەواو نابێت',`لە ${a.n} داواکاری پارەدان لە ٣٠ ڕۆژدا تەنها ${a.pct}% تەواو بوون. ڕێگای پارەدان و ڕوونکردنەوەی USDT بپشکنە.`],
  conversion:a=>['گۆڕینی هەژمار بۆ پرێمیەم کەمە',`تەنها ${a.pct}% ی هەژمارەکان پرێمیەمیان کڕیوە. خاڵی بەهای پرێمیەم لە پەڕەی شیکاری ڕوونتر بکە.`],
  churn:a=>['ئەندامان نوێی ناکەنەوە',`${a.n} ئەندام لە ٣٠ ڕۆژدا ماوەیان تەواو بوو بێ نوێکردنەوە. بیرخستنەوەی پێش کۆتایی هاتن هەڵبسەنگێنە.`],
  costs:a=>['خەرجییە جێگیرەکان نەنووسراون','خەرجی Railway، API-Football و هیتر بنووسە تا قازانجی ڕاستەقینە دەربکەوێت.'],
  loss:a=>['خەرجی لە داهات زیاترە',`داهاتی ئەم مانگە ${M(a.rev)} و خەرجی ${M(a.cost)}. پێش هەر خەرجییەکی نوێ بڕیاری خاوەن پێویستە.`],
  rpm_country:a=>['بەرزترین RPM',`${flag(a.cc)} ${esc(a.cc)} بە RPM ی ${M(a.rpm)} باشترین وڵاتە. ناوەڕۆکی زیاتر بۆ ئەو بازاڕە بیر لێبکەوە.`],
  lang_concentration:a=>['داهات لەسەر یەک زمان چڕبووەتەوە',`${a.pct}% ی بینینەکان بە ${esc(LANG[a.lang]||a.lang)}ن. گەشەی زمانەکانی تر مەترسی کەم دەکاتەوە.`],
  top_section:a=>['بەهێزترین بەش',`«${esc(SEC[a.sec]||a.sec)}» بە ${N(a.n)} بینین لە ٣٠ ڕۆژدا. ناوەڕۆکی هاوشێوە زیاد بکە.`],
};
const css=`
#v-rv .rvh{background:#111512;color:#f3f6ef;border-radius:20px;padding:22px 20px;margin-bottom:14px;position:relative;overflow:hidden}
#v-rv .rvh::after{content:"";position:absolute;inset:auto -60px -80px auto;width:260px;height:260px;border-radius:50%;background:radial-gradient(#c6ff3d33,transparent 70%)}
#v-rv .rvh small{color:#c6ff3d;font-weight:800;letter-spacing:.08em;font-size:12px}
#v-rv .rvh h2{margin:4px 0 6px;font-size:24px;font-weight:900}
#v-rv .rvh p{margin:0;color:#b6beb1;font-size:13px;max-width:640px}
#v-rv .rvh .acts{margin-top:12px;position:relative;z-index:1}
#v-rv .rvh .btn{background:#c6ff3d;color:#111512}
#v-rv .rvh .btn.ghost{background:transparent;color:#f3f6ef;border:1px solid #ffffff33}
#v-rv .src{display:inline-block;font-size:11px;color:var(--mute);background:var(--sf2);border-radius:6px;padding:1px 7px;margin-inline-start:6px;font-weight:600}
#v-rv .est{background:var(--goldbg);color:var(--gold)}
#v-rv .kpi b{font-size:26px}
#v-rv .kpi.pos b{color:var(--acc)}#v-rv .kpi.neg b{color:var(--bad)}
#v-rv .svgc{width:100%;height:200px;display:block;direction:ltr}
#v-rv .lg{display:flex;gap:14px;flex-wrap:wrap;font-size:12px;color:var(--mute);margin-top:8px}
#v-rv .lg i{display:inline-block;width:10px;height:10px;border-radius:3px;margin-inline-end:5px;vertical-align:-1px}
#v-rv .donut{display:grid;grid-template-columns:150px minmax(0,1fr);gap:16px;align-items:center}
@media(max-width:520px){#v-rv .donut{grid-template-columns:1fr;justify-items:center}}
#v-rv .grid4{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,150px),1fr));gap:10px}
#v-rv .mini{background:var(--sf2);border-radius:12px;padding:10px 12px}
#v-rv .mini span{display:block;font-size:12px;color:var(--mute)}#v-rv .mini b{font-size:19px;font-weight:800}
#v-rv .adv{display:grid;gap:8px}
#v-rv .adv>div{display:grid;grid-template-columns:auto minmax(0,1fr);gap:10px;padding:10px 12px;border-radius:12px;background:var(--sf2);border-inline-start:4px solid var(--line)}
#v-rv .adv>div.warn{border-color:var(--gold)}#v-rv .adv>div.critical{border-color:var(--bad)}#v-rv .adv>div.info{border-color:var(--acc)}
#v-rv .adv>div>.tag{align-self:start}#v-rv .adv b{display:block;font-size:14px}#v-rv .adv p{margin:2px 0 0;font-size:13px;color:var(--mute)}
#v-rv .loop{display:flex;flex-wrap:wrap;gap:6px;align-items:center;font-size:13px;font-weight:700}
#v-rv .loop span{background:var(--accbg);color:var(--acc);border-radius:999px;padding:5px 12px}
#v-rv .loop em{color:var(--mute);font-style:normal}
#v-rv .ms{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,120px),1fr));gap:8px}
#v-rv .ms div{border:1px solid var(--line);border-radius:12px;padding:10px;text-align:center}
#v-rv .ms div.done{background:var(--accbg);border-color:transparent}
#v-rv .ms b{display:block;font-size:17px}#v-rv .ms u{display:block;height:6px;border-radius:3px;background:var(--line);margin-top:6px;overflow:hidden;text-decoration:none}
#v-rv .ms u::after{content:"";display:block;height:100%;width:var(--p);background:var(--acc)}
#v-rv .sl{display:grid;grid-template-columns:minmax(0,1fr) 92px;gap:10px;align-items:center;font-size:13px;margin-bottom:10px}
#v-rv .sl label{display:grid;gap:4px;color:var(--mute);font-weight:600}
#v-rv .sl input[type=range]{width:100%;direction:ltr;accent-color:var(--acc)}
#v-rv .sl output{text-align:end;font-weight:800}
#v-rv .fc{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,140px),1fr));gap:8px;margin-top:6px}
#v-rv .alert{padding:10px 12px;border-radius:12px;font-size:13px;margin-top:10px}
#v-rv .alert.bad{background:var(--badbg);color:var(--bad)}#v-rv .alert.ok{background:var(--accbg);color:var(--acc)}
#v-rv .ex{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,160px),1fr));gap:10px;align-items:end}
#v-rv td.r,#v-rv th.r{text-align:end}
`;
let D=null;
function sec(){let s=$('v-rv');if(!s){s=document.createElement('section');s.id='v-rv';s.hidden=true;document.querySelector('main.w').append(s)}
  if(!$('rvcss')){const st=document.createElement('style');st.id='rvcss';st.textContent=css;document.head.append(st)}return s}

function days30(){const out=[];const t=new Date();for(let i=29;i>=0;i--){const d=new Date(Date.UTC(t.getUTCFullYear(),t.getUTCMonth(),t.getUTCDate()-i));out.push(d.toISOString().slice(0,10))}return out}
function chart(d){const ads=Object.fromEntries((d.adsense.breakdown?.days||[]).map(x=>[x.key,x.earnings]));const pr=d.premium.by_day||{};
  const ds=days30(),rows=ds.map(k=>({k,a:ads[k]||0,p:pr[k]||0}));const mx=Math.max(1,...rows.map(r=>r.a+r.p));
  const W=600,H=180,bw=W/rows.length;
  const bars=rows.map((r,i)=>{const ha=r.a/mx*(H-10),hp=r.p/mx*(H-10),x=i*bw+2,w=bw-4;
    return `<g><title>${r.k}: AdSense ${M(r.a)} · Premium ${M(r.p)}</title><rect x="${x}" y="${H-ha}" width="${w}" height="${ha}" rx="2" fill="var(--acc)"/><rect x="${x}" y="${H-ha-hp}" width="${w}" height="${hp}" rx="2" fill="var(--gold)"/></g>`}).join('');
  const grid=[.25,.5,.75,1].map(f=>`<line x1="0" x2="${W}" y1="${H-f*(H-10)}" y2="${H-f*(H-10)}" stroke="var(--line)" stroke-dasharray="3 4"/><text x="2" y="${H-f*(H-10)-3}" font-size="10" fill="var(--mute)">${M(mx*f,0)}</text>`).join('');
  return `<svg class="svgc" viewBox="0 0 ${W} ${H+2}" preserveAspectRatio="none" role="img" aria-label="داهاتی ڕۆژانە ٣٠ ڕۆژ">${grid}${bars}<line x1="0" x2="${W}" y1="${H}" y2="${H}" stroke="var(--line)"/></svg>
  <div class="axis"><span>${ds[0]}</span><span>ئەمڕۆ</span></div>
  <div class="lg"><span><i style="background:var(--acc)"></i>AdSense${d.adsense.connected?'':' (پەیوەست نەکراوە)'}</span><span><i style="background:var(--gold)"></i>Premium</span></div>`}
function donut(parts){const tot=parts.reduce((s,p)=>s+(p.v||0),0);let off=0;const R=54,C=2*Math.PI*R;
  const arcs=tot?parts.filter(p=>p.v).map(p=>{const l=p.v/tot*C;const s=`<circle r="${R}" cx="70" cy="70" fill="none" stroke="${p.c}" stroke-width="20" stroke-dasharray="${l} ${C-l}" stroke-dashoffset="${-off}" transform="rotate(-90 70 70)"/>`;off+=l;return s}).join(''):`<circle r="${R}" cx="70" cy="70" fill="none" stroke="var(--line)" stroke-width="20"/>`;
  return `<div class="donut"><svg viewBox="0 0 140 140" width="140" height="140" role="img" aria-label="سەرچاوەکانی داهات">${arcs}<text x="70" y="68" text-anchor="middle" font-size="15" font-weight="800" fill="var(--ink)">${tot?M(tot,0):'—'}</text><text x="70" y="86" text-anchor="middle" font-size="10" fill="var(--mute)">ئەم مانگە</text></svg>
  <div>${parts.map(p=>`<div class="kv"><span><i style="display:inline-block;width:10px;height:10px;border-radius:3px;background:${p.c};margin-inline-end:6px"></i>${p.l}</span><b>${n(p.v==null?'—':M(p.v))}${p.v!=null&&tot?` <small class="n" style="color:var(--mute)">${Math.round(p.v/tot*100)}%</small>`:''}</b></div>`).join('')}</div></div>`}
function share(title,sub,obj,est,names,src){const tot=Object.values(obj).reduce((a,b)=>a+b,0)||1;const rows=Object.entries(obj).slice(0,12);
  return `<div class="card"><h2>${title}${src}</h2><p class="sub">${sub}</p>${rows.length?`<table class="stack"><thead><tr><th>ناو</th><th class="r">بینین</th><th class="r">بەش</th><th class="r">داهاتی خەمڵێنراو</th></tr></thead><tbody>${rows.map(([k,v])=>`<tr><td data-l="ناو">${esc(names[k]||k||'—')}</td><td data-l="بینین" class="r">${n(N(v))}</td><td data-l="بەش" class="r">${n(Math.round(v*100/tot)+'%')}</td><td data-l="خەمڵێنراو" class="r">${n(est&&est[k]!=null?M(est[k]):'—')}</td></tr>`).join('')}</tbody></table>`:'<p class="empty">هێشتا داتا نییە</p>'}</div>`}

function render(d){D=d;const s=sec(),S=d.summary,a=d.adsense,p=d.premium,e=d.expenses,t=d.traffic,cur=S.adsense_currency;
  const per=a.periods||{},pr=k=>per[k]||{};
  const badge=x=>`<span class="src">${x}</span>`,est=`<span class="src est">خەمڵاندن</span>`;
  const profitCls=S.month_profit>=0?'pos':'neg';
  const advisor=(d.advisor||[]).map(x=>{const f=ADV[x.key];if(!f)return'';const [h,b]=f(x.args||{});return `<div class="${x.level}"><span class="tag ${x.level==='critical'?'bad':x.level==='warn'?'gold':'ok'}">${esc(ROLE[x.role]||x.role)}</span><div><b>${h}</b><p>${b}</p></div></div>`}).join('');
  const brk=a.breakdown||{};
  const ctr=x=>x.impressions?Math.round(x.clicks*10000/x.impressions)/100:null,cpc=x=>x.clicks?x.earnings/x.clicks:null;
  const periods=[['today','ئەمڕۆ'],['yesterday','دوێنێ'],['last_7_days','٧ ڕۆژ'],['month_to_date','ئەم مانگە'],['last_30_days','٣٠ ڕۆژ']];
  s.innerHTML=`
  <div class="rvh"><small>REVENUE INTELLIGENCE</small><h2>ناوەندی زیرەکی داهات</h2>
    <p>داهات، خەرجی و قازانجی YALLA90 لە یەک شوێن. هەموو ژمارەیەک لە سەرچاوەی ڕاستەقینەوە دێت؛ ئەوەی سەرچاوەی نییە «—» پیشان دەدرێت.</p>
    <div class="acts"><button class="btn sm" id="rvRe" type="button">نوێکردنەوە</button>${a.connected?'':'<button class="btn sm ghost" id="rvCon" type="button">پەیوەستکردنی AdSense</button>'}<button class="btn sm ghost" id="rvMg" type="button">👥 بەڕێوەبەران</button></div></div>
  <div class="kpis">
    <div class="kpi gold"><span>داهاتی ئەمڕۆ</span><b class="n">${M(S.today_revenue)}</b><small>AdSense + Premium</small></div>
    <div class="kpi"><span>داهاتی ئەم مانگە</span><b class="n">${M(S.month_revenue)}</b><small>${a.connected?'AdSense + Premium':'تەنها Premium'}</small></div>
    <div class="kpi"><span>خەرجی ئەم مانگە</span><b class="n">${M(e.total)}</b><small>${e.complete?'هەموو بڕگەکان':'هەندێک بڕگە نەنووسراون'}</small></div>
    <div class="kpi ${profitCls}"><span>قازانجی پوخت</span><b class="n">${M(S.month_profit)}</b><small>داهات − خەرجی</small></div>
    <div class="kpi"><span>Page RPM (٣٠ ڕۆژ)</span><b class="n">${M(S.rpm)}</b><small>${cur&&cur!=='USD'?esc(cur):'AdSense'}</small></div>
    <div class="kpi"><span>ئەندامانی پرێمیەم</span><b class="n">${N(S.premium_active)}</b><small>ئێستا چالاک</small></div>
  </div>
  <div class="cols">
    <div class="card"><h2>گەشەی داهات${badge('٣٠ ڕۆژ')}</h2><p class="sub">داهاتی ڕۆژانە بەپێی سەرچاوە</p>${chart(d)}</div>
    <div class="card"><h2>سەرچاوەکانی داهات</h2><p class="sub">ئەم مانگە</p>${donut([{l:'Google AdSense',v:S.sources.adsense,c:'var(--acc)'},{l:'Premium',v:S.sources.premium,c:'var(--gold)'},{l:'Sponsorship',v:null,c:'#7c8cff'}])}
      <p class="hint">Sponsorship هێشتا سەرچاوەی تۆمارکراوی نییە.</p></div>
  </div>
  <div class="card"><h2>AdSense${badge('Google')}</h2><p class="sub">${a.connected?(a.error?esc(a.error):'داتای ڕاستەوخۆ لە هەژماری AdSense'):'AdSense پەیوەست نەکراوە — هیچ ژمارەیەک پیشان نادرێت.'}</p>
    ${a.connected&&!a.error?`<table class="stack"><thead><tr><th>ماوە</th><th class="r">داهات</th><th class="r">بینین</th><th class="r">ڕیکلام</th><th class="r">کلیک</th><th class="r">CTR</th><th class="r">CPC</th><th class="r">RPM</th></tr></thead><tbody>
      ${periods.map(([k,l])=>{const x=pr(k);return `<tr><td data-l="ماوە">${l}</td><td data-l="داهات" class="r">${n(M(x.earnings))}</td><td data-l="بینین" class="r">${n(N(x.pageviews))}</td><td data-l="ڕیکلام" class="r">${n(N(x.impressions))}</td><td data-l="کلیک" class="r">${n(N(x.clicks))}</td><td data-l="CTR" class="r">${n(P(ctr(x)))}</td><td data-l="CPC" class="r">${n(M(cpc(x)))}</td><td data-l="RPM" class="r">${n(M(x.rpm))}</td></tr>`}).join('')}</tbody></table>
      ${brk.platforms?.length?`<h2 style="margin-top:14px;font-size:15px">ئامێر</h2>${brk.platforms.map(x=>`<div class="kv"><span>${esc(x.key)}</span><b class="n">${M(x.earnings)} · RPM ${M(x.rpm)}</b></div>`).join('')}`:''}
      ${brk.error?`<p class="hint">وردەکاری: ${esc(brk.error)}</p>`:''}`:''}
  </div>
  <div class="card"><h2>داهات بەپێی وڵات${badge(brk.countries?.length?'AdSense':'سەردانیکەران')}</h2><p class="sub">${brk.countries?.length?'داهاتی AdSense، ٣٠ ڕۆژ':'تەنها ژمارەی سەردانیکەر — داهاتی وڵات پاش پەیوەستکردنی AdSense دەردەکەوێت'}</p>
    ${brk.countries?.length?`<table class="stack"><thead><tr><th>وڵات</th><th class="r">داهات</th><th class="r">بینین</th><th class="r">RPM</th></tr></thead><tbody>${brk.countries.map(x=>`<tr><td data-l="وڵات">${flag(x.key)} ${esc(x.key)}</td><td data-l="داهات" class="r">${n(M(x.earnings))}</td><td data-l="بینین" class="r">${n(N(x.pageviews))}</td><td data-l="RPM" class="r">${n(M(x.rpm))}</td></tr>`).join('')}</tbody></table>`
      :(Object.keys(t.countries||{}).length?Object.entries(t.countries).map(([k,v])=>`<div class="kv"><span>${flag(k)} ${esc(k)}</span><b class="n">${N(v)}</b></div>`).join(''):'<p class="empty">هێشتا داتا نییە</p>')}
  </div>
  <div class="cols">
    ${share('داهات بەپێی زمان',`بینینی ٣٠ ڕۆژ؛ داهاتی خەمڵێنراو = RPM ی گشتی × بینین ${S.rpm?'':'(پێویستی بە AdSense هەیە)'}`,t.languages||{},d.estimates.languages,LANG,est)}
    ${share('داهات بەپێی بەشی سایت','کام بەش زۆرترین بینین و داهاتی هەیە',t.sections||{},d.estimates.sections,SEC,est)}
  </div>
  <div class="card"><h2>زیرەکی پرێمیەم${badge('NOWPayments')}</h2><p class="sub">لە پارەدانە پشتڕاستکراوەکانەوە</p><div class="grid4">
    ${[['کۆی هەژمارەکان',N(p.users)],['ئەندامی چالاک',N(p.active)],['کڕیاری نوێ (٣٠ ڕۆژ)',N(p.new30)],['دووبارە کڕین',P(p.repeat_pct)],['ماوە تەواوبوو (٣٠ ڕۆژ)',N(p.churn30)],['گۆڕین بۆ پرێمیەم',P(p.conversion_pct)],['تەواوبوونی پارەدان',P(p.checkout_pct)],['داهاتی ئەم مانگە',M(p.month)],['کۆی داهاتی پرێمیەم',M(p.total)],['داهات بۆ هەر کڕیارێک',M(p.per_member)]].map(([l,v])=>`<div class="mini"><span>${l}</span><b class="n">${v}</b></div>`).join('')}
  </div>${p.plans?.length?`<table style="margin-top:12px"><thead><tr><th>پلان</th><th class="r">پارەدان</th><th class="r">داهات</th></tr></thead><tbody>${p.plans.map(x=>`<tr><td>${esc(x.plan)}</td><td class="r">${n(N(x.n))}</td><td class="r">${n(M(x.amount))}</td></tr>`).join('')}</tbody></table>`:''}</div>
  <div class="card"><h2>زیرەکی دارایی</h2><p class="sub">داهات − خەرجی = قازانجی پوخت. خەرجی AI ڕاستەوخۆ لە ناوەندی کۆمپانیاوە دێت؛ ئەوانی تر خۆت دەینووسیت (دۆلار بۆ هەر مانگێک).</p>
    <form id="rvEx" class="ex">${e.items.map(i=>i.metered?`<label class="f">${esc(i.label)}<input type="text" class="n" value="${i.amount==null?'—':M(i.amount)}" disabled></label>`:`<label class="f">${esc(i.label)}<input type="number" min="0" step="0.01" name="${i.key}" value="${i.amount??''}" placeholder="—"></label>`).join('')}<button class="btn" type="submit">پاشەکەوتکردن</button></form>
    <p class="res" id="rvExMsg" hidden></p>
    <div class="kv"><span>داهاتی ئەم مانگە</span><b class="n">${M(S.month_revenue)}</b></div><div class="kv"><span>خەرجی ئەم مانگە</span><b class="n">${M(e.total)}</b></div><div class="kv"><span>قازانجی پوخت</span><b class="n" style="color:var(${S.month_profit>=0?'--acc':'--bad'})">${M(S.month_profit)}</b></div>
    ${e.total&&S.month_revenue<e.total?`<div class="alert bad">⚠️ CFO: خەرجی لە داهات زیاترە. هیچ خەرجییەکی نوێ بەبێ ڕەزامەندی خاوەن نابێت.</div>`:e.total?`<div class="alert ok">✓ CFO: خەرجی لە ژێر داهاتدایە.</div>`:''}
  </div>
  <div class="card"><h2>ساختکەری پێشبینی داهات</h2><p class="sub">بەهاکانی سەرەتا ژمارە ڕاستەقینەکانی ئێستان؛ بیانگۆڕە بۆ بینینی ئەنجام. ئەمە تەنها حیسابە، بەڵێن نییە.</p><div id="rvSim"></div></div>
  <div class="card" id="rvAds"><h2>شوێنی ڕیکلام (AdSense)</h2><p class="empty">چاوەڕێ بکە…</p></div>
  <div class="card"><h2>ڕاوێژکاری داهات${badge('یاسا لەسەر داتا')}</h2><p class="sub">دۆزینەوەکان و ئەو بەڕێوەبەرەی بەرپرسە</p><div class="adv">${advisor||'<p class="empty">هیچ ئاگادارییەک نییە</p>'}</div></div>
  <div class="card"><h2>خولی قازانجی خۆکار</h2><p class="sub">بەڕێوەبەرەکان ئەم خولە بەردەوام دەکەن</p>
    <div class="loop">${['کۆکردنەوە','شیکردنەوە','دەرفەت','ئەرکدان','جێبەجێکردن','پێوان','فێربوون'].map(x=>`<span>${x}</span>`).join('<em>←</em>')}</div>
    <div class="alert ok" style="margin-top:12px">🔒 هیچ بەڕێوەبەرێک پارە خەرج ناکات، نرخ ناگۆڕێت و دیزاین ناگۆڕێت بەبێ ڕەزامەندی خاوەن.</div></div>
  <div class="card"><h2>قۆناغەکانی داهات</h2><p class="sub">بەپێی داهاتی ٣٠ ڕۆژی ڕابردوو: ${n(M(S.revenue30))}${S.next_milestone?` · ئامانجی داهاتوو ${n('$'+N(S.next_milestone))}/مانگ`:''}</p>
    <div class="ms">${S.milestones.map(m=>`<div class="${m.done?'done':''}"><b class="n">$${N(m.target)}</b><small>${m.done?'✓ گەیشتووین':m.pct+'%'}</small><u style="--p:${m.pct}%"></u></div>`).join('')}</div></div>
  <p class="hint">نوێکراوەتەوە: <span class="n">${esc(d.generated.replace('T',' ').slice(0,16))} UTC</span></p>`;
  $('rvRe').onclick=()=>load(true);
  $('rvMg').onclick=()=>document.querySelector('#tabs [data-v=mg]')?.click();
  if($('rvCon'))$('rvCon').onclick=async()=>{try{const r=await api('/api/admin/growth/oauth/url',{method:'POST'});location.href=r.url}catch(e){alert(e.message)}};
  $('rvEx').onsubmit=async ev=>{ev.preventDefault();const body={};new FormData(ev.target).forEach((v,k)=>body[k]=v);const m=$('rvExMsg');m.hidden=false;
    try{await api('/api/admin/revenue/expenses',{method:'POST',body:JSON.stringify(body)});m.className='res ok';m.textContent='پاشەکەوت کرا.';setTimeout(()=>load(true),600)}catch(e){m.className='res bad';m.textContent='هەڵە: '+e.message}};
  sim(d.forecast_defaults);loadAds()}

const PLACE={news_article:['هەواڵی یاری','دوای پەرەگرافی دووەم (تەنها هەواڵی درێژ)','article'],
  transfer_article:['هەواڵی گواستنەوە','دوای پەرەگرافی دووەم','article'],
  match_analysis:['شیکردنەوەی یاری','کۆتایی شیکردنەوە، پێش دوگمەی پەڕەی یاری (تەنها شیکردنەوەی بێبەرامبەر و پێداچوونەوە)','article'],
  analysis_center:['ناوەندی شیکردنەوە (تەواو)','لە ناوەڕاستی شیکردنەوەی تەواو، دوای بەشی دووەم','display'],
  club_page:['پەڕەی یانە','لە نێوان بەشەکان، تەنها لە پەڕە درێژەکان','display'],
  end_of_page:['کۆتایی پەڕە','پێش «بەردەوام بە لە گەڕان»','multiplex']};
const UNIT={article:'In-article (fluid)',display:'Display (responsive)',multiplex:'Multiplex'};
async function loadAds(){const box=$('rvAds');if(!box)return;let a;try{a=await api('/api/admin/ads')}catch(e){box.innerHTML='<h2>شوێنی ڕیکلام</h2><p class="empty">'+esc(e.message)+'</p>';return}
  box.innerHTML=`<h2>شوێنی ڕیکلام (AdSense)</h2><p class="sub">ڕیکلام بە شێوەیەک دانراوە کە بینەر بێزار نەکات: هەرگیز لە سەرەتای پەڕە یان لە تەنیشت دوگمەکان نییە، زۆرترین ${a.max_per_page} بۆ هەر پەڕەیەک، تەنها کاتێک بار دەبێت کە خوێنەر نزیکی دەبێتەوە، شوێنی خۆی پێشتر دەگرێت (پەڕەکە ناجووڵێت)، و ئەندامانی Premium هیچ ڕیکلامێک نابینن.</p>
   <div class="alert ${a.live?'ok':'bad'}">${a.live?'✓ ڕیکلام چالاکە لە هەموو پەڕەکان (سیاسەتی تایبەتمەندی AdSense ی ئاشکرا کردووە).':'✕ ڕیکلام کوژاوەیە: سیاسەتی تایبەتمەندی بڵاوکراو باسی AdSense ناکات.'}</div>
   <form id="adsF"><div class="ex" style="margin:12px 0">${a.units.map(u=>`<label class="f">${UNIT[u]} — Ad unit ID<input type="text" inputmode="numeric" name="slot_${u}" value="${esc(a.slots[u]||'')}" placeholder="—"></label>`).join('')}</div>
   <table><thead><tr><th>شوێن</th><th>کوێ</th><th>جۆر</th><th>چالاک</th></tr></thead><tbody>${Object.entries(PLACE).map(([k,[n,w,u]])=>`<tr><td><b>${n}</b></td><td>${w}</td><td>${UNIT[u]}${a.slots[u]?'':' <span class="tag no">ID نییە</span>'}</td><td><input type="checkbox" name="on" value="${k}" ${a.off.includes(k)?'':'checked'}></td></tr>`).join('')}</tbody></table>
   <button class="btn" type="submit" style="margin-top:12px">پاشەکەوتکردن</button><p class="res" id="adsMsg" hidden></p></form>
   <p class="hint">ID ـی هەر یەکەیەک لە AdSense ← Ads ← By ad unit دروست دەکرێت (ژمارەی data-ad-slot). بێ ID، تەنها Auto ads ی AdSense کار دەکات ئەگەر لەوێ چالاکت کردبێت. ڕیکلام هەرگیز لە ئەدمین، یاسایی، پرۆفایل، کویز، پارەدان و قفڵی چوونەژوورەوەدا دانانرێت.</p>`;
  $('adsF').onsubmit=async e=>{e.preventDefault();const f=new FormData(e.target),body={off:Object.keys(PLACE).filter(k=>!f.getAll('on').includes(k))};
    a.units.forEach(u=>body['slot_'+u]=f.get('slot_'+u)||'');const m=$('adsMsg');m.hidden=false;
    try{await api('/api/admin/ads',{method:'POST',body:JSON.stringify(body)});m.className='res ok';m.textContent='پاشەکەوت کرا. لە ماوەی چەند خولەکێکدا لە سایتەکە دەردەکەوێت.'}catch(err){m.className='res bad';m.textContent='هەڵە: '+err.message}}}

function sim(f){const box=$('rvSim');const price=f.price||0;
  const def=[['v','سەردانیکەری ڕۆژانە',Math.max(f.visitors||0,0),0,Math.max(50000,(f.visitors||0)*20),10],
    ['p','بینین بۆ هەر سەردانیکەر',f.pages||3,1,15,0.1],['r','RPM ($)',f.rpm||0,0,30,0.1],
    ['m','ئەندامی پرێمیەم',f.premium||0,0,Math.max(2000,(f.premium||0)*20),1],['c','خەرجی مانگانە ($)',f.costs||0,0,Math.max(2000,(f.costs||0)*5),1]];
  box.innerHTML=def.map(([k,l,v,mi,ma,st])=>`<div class="sl"><label>${l}<input type="range" id="rs-${k}" min="${mi}" max="${ma}" step="${st}" value="${v}"></label><output class="n" id="ro-${k}"></output></div>`).join('')+
    `<p class="hint">نرخی پرێمیەمی مانگانە: ${n(price?M(price):'—')}</p><div class="fc" id="rvOut"></div>`;
  const calc=()=>{const g=k=>+$('rs-'+k).value;def.forEach(([k])=>$('ro-'+k).textContent=k==='r'||k==='c'?M(g(k),k==='r'?2:0):N(Math.round(g(k)*10)/10));
    const ads=g('v')*30*g('p')*g('r')/1000,pre=g('m')*price,tot=ads+pre,pro=tot-g('c');
    $('rvOut').innerHTML=[['AdSense / مانگ',ads],['Premium / مانگ',pre],['کۆی داهات / مانگ',tot],['قازانج / مانگ',pro],['قازانج / ساڵ',pro*12]].map(([l,v])=>`<div class="mini"><span>${l}</span><b class="n" style="${v<0?'color:var(--bad)':''}">${M(v,0)}</b></div>`).join('')};
  box.addEventListener('input',calc);calc()}

async function load(force){const s=sec();if(D&&!force){render(D);return}
  s.innerHTML='<div class="card"><p class="empty">چاوەڕێ بکە…</p></div>';
  try{render(await api('/api/admin/revenue'))}catch(e){s.innerHTML=`<div class="card"><p class="empty">هەڵە: ${esc(e.message)}</p></div>`}}
window.loadRevenue=load;
})();
