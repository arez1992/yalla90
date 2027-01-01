/* Articles (blog) — admin tab: write, let AI help, publish under the owner's name. */
(()=>{
const $=id=>document.getElementById(id);
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const tok=()=>{try{return localStorage.getItem('kp_admin')}catch(e){return null}};
async function api(p,o={}){const r=await fetch(p,{...o,headers:{'Content-Type':'application/json',Authorization:'Bearer '+tok()}});let j=null;try{j=await r.json()}catch(e){}if(!r.ok){const e=new Error(j?.detail||r.status);e.code=j?.detail;throw e}return j}
const ERR={title:'ناونیشان کورتە (لانیکەم ٥ پیت).',too_short:'بۆ بڵاوکردنەوە وتار دەبێت لانیکەم ٢٥٠ وشە بێت (Google وتاری کورت بە کەم‌بەها دادەنێت).',
  ai_off:'AI هێشتا چالاک نییە: لە «بەڕێوبەرە AIـەکان ← مۆدێل و بودجە» بودجەی AI پشتڕاست بکەرەوە.',budget:'بودجەی AI ی ئەمڕۆ تەواو بووە.',ai_failed:'AI وەڵامی نەدایەوە، دووبارە هەوڵ بدەرەوە.',topic:'بابەتێک بنووسە (لانیکەم ٥ پیت).',text:'سەرەتا دەقێک بنووسە، یان «✨ وتاری تەواو بە یەک کلیک» دابگرە.',ai_format:'AI وتارێکی تەواوی نەگەڕاندەوە. دووبارە دایبگرەوە.'};
const css=`
#v-bl .blh{background:#111512;color:#f3f6ef;border-radius:20px;padding:22px 20px;margin-bottom:14px}
#v-bl .blh small{color:#c6ff3d;font-weight:800;letter-spacing:.08em;font-size:12px}#v-bl .blh h2{margin:4px 0 6px;font-size:24px;font-weight:900}
#v-bl .blh p{margin:0;color:#b6beb1;font-size:13px;max-width:720px;line-height:1.6}
#v-bl textarea{width:100%;min-height:360px;padding:12px;border-radius:12px;border:1px solid var(--line);background:var(--sf2);color:var(--ink);font:15px/1.7 Inter,Vazirmatn,system-ui,sans-serif;resize:vertical}
#v-bl .row2{display:grid;gap:12px;grid-template-columns:repeat(auto-fit,minmax(220px,1fr))}
#v-bl .ai{display:flex;flex-wrap:wrap;gap:8px;margin:10px 0}#v-bl .ai .btn{background:#111512;color:#c6ff3d}
#v-bl .bls{display:grid;gap:8px}#v-bl .bli{display:flex;align-items:center;gap:10px;padding:12px;border:1px solid var(--line);border-radius:14px;background:var(--sf)}
#v-bl .bli b{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}#v-bl .pill{font-size:12px;padding:3px 9px;border-radius:999px;background:var(--sf2)}
#v-bl .pill.pub{background:var(--accbg,#e3f5ec);color:var(--acc)}#v-bl .msg{margin:8px 0;font-size:14px}#v-bl .msg.bad{color:var(--bad)}#v-bl .msg.ok{color:var(--acc)}
#v-bl .cnt{color:var(--mute);font-size:12.5px}
`;
let D=null,cur=null,aiUsed=false;
function sec(){let s=$('v-bl');if(!s){s=document.createElement('section');s.id='v-bl';s.hidden=true;document.querySelector('main.w').append(s)}
  if(!$('blcss')){const st=document.createElement('style');st.id='blcss';st.textContent=css;document.head.append(st)}return s}
const words=t=>(t||'').replace(/[#*\[\]()>-]/g,' ').split(/\s+/).filter(Boolean).length;
function langOpts(sel){return Object.entries(D.langs).map(([k,v])=>`<option value="${k}" ${k===sel?'selected':''}>${esc(v)}</option>`).join('')}
function list(){const s=sec();
  s.innerHTML=`<div class="blh"><small>ARTICLES</small><h2>نووسینی وتار</h2><p>وتارەکان بە ناوی <b>${esc(D.author||'YALLA90')}</b> بڵاو دەبنەوە. AI دەتوانێت ڕەشنووس، باشترکردن، کورتە و ناونیشان پێشنیار بکات، بەڵام هەمیشە خۆت بیخوێنەوە، بیرۆکە و ئەزموونی خۆتی تێدا بنووسە و ئەو شوێنانەی <b>[ADD: …]</b> پڕ بکەرەوە. وتاری ڕەسەن و دەستکاریکراو گرنگترین شتە بۆ قبوڵکردنی AdSense.</p></div>
  <div class="card"><h2>ناوی نووسەر</h2><div class="row2"><label class="f">ناو (لەسەر هەموو وتارەکان)<input type="text" id="blA" value="${esc(D.author)}" maxlength="80" placeholder="بۆ نموونە: Arez Abubakr Ali"></label>
   <label class="f">کورتەیەک دەربارەی نووسەر<input type="text" id="blB" value="${esc(D.bio)}" maxlength="300" placeholder="بۆ نموونە: دامەزرێنەری YALLA90، شیکەرەوەی تۆپی پێ"></label></div>
   <div class="acts" style="margin-top:10px"><button class="btn sm" id="blAS" type="button">پاشەکەوتکردن</button></div></div>
  <div class="card"><div style="display:flex;align-items:center;gap:10px;margin-bottom:10px"><h2 style="margin:0;flex:1">وتارەکان (${D.posts.length})</h2><button class="btn" id="blAI" type="button" style="background:#c6ff3d;color:#111512">✨ وتاری نوێ بە AI</button><button class="btn ghost" id="blNew" type="button">＋ وتاری نوێ</button></div>
   <div class="bls">${D.posts.map(p=>`<div class="bli"><span class="pill ${p.status==='published'?'pub':''}">${p.status==='published'?'بڵاوکراوە':'ڕەشنووس'}</span><b>${esc(p.title)}</b><span class="cnt">${esc(D.langs[p.lang]||p.lang)} · ${words(p.body)} وشە</span><button class="btn ghost sm" data-ed="${p.id}" type="button">دەستکاری</button></div>`).join('')||'<div class="empty">هێشتا هیچ وتارێک نییە. «وتاری نوێ» دابگرە.</div>'}</div></div>`;
  $('blNew').onclick=()=>edit({lang:'ku',title:'',summary:'',body:'',tags:'',status:'draft'});
  $('blAI').onclick=()=>{edit({lang:'ku',title:'',summary:'',body:'',tags:'',status:'draft'});$('blFull').click()};
  s.querySelectorAll('[data-ed]').forEach(b=>b.onclick=()=>edit(D.posts.find(p=>p.id==b.dataset.ed)));
  $('blAS').onclick=async()=>{try{await api('/api/admin/settings',{method:'POST',body:JSON.stringify({blog_author:$('blA').value,blog_author_bio:$('blB').value})});$('blAS').textContent='پاشەکەوت کرا ✓';await load()}catch(e){alert(e.message)}}}
function edit(p){cur=p;aiUsed=!!p.ai_help;const s=sec();
  s.innerHTML=`<div class="acts" style="margin-bottom:10px"><button class="btn ghost sm" id="blBack" type="button">← گەڕانەوە بۆ لیست</button>${p.id&&p.status==='published'?`<a class="btn ghost sm" target="_blank" rel="noopener" href="${p.lang==='en'?'':'/lang/'+p.lang}/blog/${esc(p.slug)}">بینینی لە سایت ↗</a>`:''}</div>
  <div class="card"><h2>${p.id?'دەستکاریی وتار':'وتاری نوێ'}</h2>
   <div class="row2"><label class="f">زمان<select id="blL">${langOpts(p.lang)}</select></label><label class="f">تاگەکان (بە کۆما جیا بکەرەوە)<input type="text" id="blT" value="${esc(p.tags)}" placeholder="Premier League, Arsenal"></label></div>
   <label class="f" style="margin-top:12px">بابەت بۆ AI (ئارەزوومەندانە)<input type="text" id="blTopic" maxlength="600" placeholder="بۆ نموونە: بۆچی Arsenal ئەم وەرز بەهێزترە لە بەرگریدا؟"></label>
   <button class="btn" id="blFull" type="button" style="width:100%;min-height:54px;font-size:16px;margin:12px 0 4px;background:#c6ff3d;color:#111512">✨ وتاری تەواو بە یەک کلیک — AI هەموو خانەکان پڕ دەکاتەوە</button>
   <div class="cnt">ئەگەر بابەتەکە بەتاڵ بێت، AI خۆی باشترین بابەتی ئەم هەفتەیە هەڵدەبژێرێت لە داتای سایتەوە (یاری و ئەنجامە ڕاستەقینەکان). دوای ئەوە بیخوێنەوە و «بڵاوکردنەوە» دابگرە.</div>
   <div class="ai"><button class="btn sm" data-ai="draft" type="button">✨ ڕەشنووس لە بابەتەوە</button><button class="btn sm" data-ai="improve" type="button">✨ باشترکردنی دەق</button><button class="btn sm" data-ai="titles" type="button">✨ پێشنیاری ناونیشان</button><button class="btn sm" data-ai="summary" type="button">✨ کورتە</button></div>
   <div class="msg" id="blMsg"></div>
   <label class="f">ناونیشان<input type="text" id="blTi" maxlength="160" value="${esc(p.title)}"></label>
   <label class="f" style="margin-top:12px">کورتە (بۆ Google و لیستی وتارەکان)<input type="text" id="blS" maxlength="300" value="${esc(p.summary)}"></label>
   <label class="f" style="margin-top:12px">دەق — ## بۆ سەردێڕ، - بۆ لیست، **ئەستوور**، [لینک](https://…)<textarea id="blBody">${esc(p.body)}</textarea></label>
   <div class="cnt" id="blW"></div>
   <div class="acts" style="margin-top:12px"><button class="btn ghost" id="blSave" type="button">پاشەکەوتکردن وەک ڕەشنووس</button><button class="btn" id="blPub" type="button">${p.status==='published'?'نوێکردنەوەی بڵاوکراوە':'بڵاوکردنەوە'}</button>${p.status==='published'?'<button class="btn ghost" id="blUn" type="button">گەڕاندنەوە بۆ ڕەشنووس</button>':''}${p.id?'<button class="btn ghost" id="blDel" type="button" style="color:var(--bad)">سڕینەوە</button>':''}</div></div>`;
  const wc=()=>{const n=words($('blBody').value);$('blW').textContent=n+' وشە'+(n<250?' · بۆ بڵاوکردنەوە لانیکەم ٢٥٠ وشە پێویستە':n<600?' · ٦٠٠+ وشە باشترە بۆ Google':' ✓')};wc();$('blBody').oninput=wc;
  const msg=(t,k)=>{$('blMsg').textContent=t;$('blMsg').className='msg '+(k||'')};
  $('blBack').onclick=()=>load();
  s.querySelectorAll('[data-ai]').forEach(b=>b.onclick=async()=>{const mode=b.dataset.ai,text=$('blBody').value,topic=$('blTopic').value||$('blTi').value;
    if(mode==='improve'&&text.trim()&&!confirm('دەقەکەت بە وەشانی باشترکراو دەگۆڕدرێت. بەردەوام دەبیت؟'))return;
    s.querySelectorAll('[data-ai]').forEach(x=>x.disabled=true);msg('AI دەنووسێت… (لەوانەیە ٣٠-٦٠ چرکە بخایەنێت)');
    try{const r=await api('/api/admin/blog/ai',{method:'POST',body:JSON.stringify({mode,lang:$('blL').value,topic,text})});aiUsed=true;
      if(mode==='draft'||mode==='improve'){$('blBody').value=r.text;wc();const h=r.text.match(/^#\s*(.+)$/m);if(h&&!$('blTi').value)$('blTi').value=h[1].trim();msg('✓ ئامادەیە. ئێستا بیخوێنەوە و بە بیرۆکەی خۆت دەستکاری بکە، و [ADD: …] پڕ بکەرەوە.','ok')}
      else if(mode==='summary'){$('blS').value=r.text.replace(/^["']|["']$/g,'').slice(0,300);msg('✓ کورتە دانرا.','ok')}
      else{msg('پێشنیار: '+r.text.split('\n').filter(Boolean).slice(0,5).join(' · '),'ok')}}
    catch(e){msg(ERR[e.code]||e.message,'bad')}finally{s.querySelectorAll('[data-ai]').forEach(x=>x.disabled=false)}});
  $('blFull').onclick=async()=>{if(($('blBody').value.trim()||$('blTi').value.trim())&&!confirm('خانەکان بە وتارێکی نوێی AI دەگۆڕدرێن. بەردەوام دەبیت؟'))return;
    const all=[$('blFull'),...s.querySelectorAll('[data-ai]')];all.forEach(x=>x.disabled=true);$('blFull').textContent='✨ AI دەنووسێت… (٣٠-٩٠ چرکە)';msg('');
    try{const r=await api('/api/admin/blog/ai',{method:'POST',body:JSON.stringify({mode:'full',lang:$('blL').value,topic:$('blTopic').value})});const a=r.article;aiUsed=true;
      $('blTi').value=a.title;$('blS').value=a.summary;$('blT').value=a.tags;$('blBody').value=a.body;wc();
      msg('✓ وتارەکە ئامادەیە. بیخوێنەوە (ئەگەر ویستت دەستکاری بکە)، پاشان «بڵاوکردنەوە» دابگرە.','ok');$('blTi').scrollIntoView({behavior:'smooth',block:'center'})}
    catch(e){msg(ERR[e.code]||e.message,'bad')}finally{all.forEach(x=>x.disabled=false);$('blFull').textContent='✨ وتاری تەواو بە یەک کلیک — AI هەموو خانەکان پڕ دەکاتەوە'}};
  const save=async status=>{if(status==='published'&&/\[ADD:/.test($('blBody').value)){msg('هێشتا [ADD: …] لە دەقدا ماوە. پێش بڵاوکردنەوە پڕی بکەرەوە.','bad');return}
    try{const r=await api('/api/admin/blog',{method:'POST',body:JSON.stringify({id:cur.id,lang:$('blL').value,title:$('blTi').value,summary:$('blS').value,body:$('blBody').value,tags:$('blT').value,status,ai_help:aiUsed})});
      cur=r.post;msg(status==='published'?'✓ بڵاوکرایەوە: '+r.url:'✓ پاشەکەوت کرا.','ok');if(status==='published'||!cur.id)setTimeout(()=>{load().then(()=>edit(D.posts.find(p=>p.id===r.post.id)||r.post))},900)}
    catch(e){msg(ERR[e.code]||e.message,'bad')}};
  $('blSave').onclick=()=>save('draft');$('blPub').onclick=()=>save('published');
  if($('blUn'))$('blUn').onclick=()=>save('draft');
  if($('blDel'))$('blDel').onclick=async()=>{if(!confirm('ئەم وتارە بە تەواوی دەسڕدرێتەوە. دڵنیایت؟'))return;try{await api('/api/admin/blog/'+cur.id,{method:'DELETE'});load()}catch(e){msg(e.message,'bad')}}}
async function load(){try{D=await api('/api/admin/blog');list()}catch(e){sec().innerHTML='<div class="card">'+esc(e.message)+'</div>'}}
window.loadBlog=load;
})();
