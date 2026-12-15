/* YALLA90 home search: players, clubs, leagues -> their page. Light: loads results only while typing (debounced). */
(()=>{const L=__L__;const box=document.getElementById('srch');if(!box||window.__y90s)return;window.__y90s=1;
const lg=()=>{const l=(document.documentElement.lang||'en').split('-')[0];return l==='ckb'?'ku':(L[l]?l:'en')};
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const st=document.createElement('style');st.textContent=`#srch{position:relative;margin:0 0 14px}
#srch .sf{display:flex;align-items:center;gap:10px;background:var(--sf);border:1px solid var(--line);border-radius:16px;padding:0 14px;min-height:52px;box-shadow:0 1px 3px #0000000d;transition:border-color .15s,box-shadow .15s}
#srch .sf:focus-within{border-color:var(--acc);box-shadow:0 0 0 4px color-mix(in srgb,var(--acc) 15%,transparent)}
#srch .sf svg{width:20px;height:20px;color:var(--acc);flex:none}#srch input{all:unset;flex:1;min-width:0;font-size:16px;color:var(--ink);min-height:50px}
#srch input::placeholder{color:var(--mute)}#srch .clr{all:unset;cursor:pointer;color:var(--mute);font-size:20px;padding:4px;line-height:1}
#srch .sr-res{position:absolute;inset-inline:0;top:calc(100% + 6px);z-index:30;background:var(--sf);border:1px solid var(--line);border-radius:16px;box-shadow:0 18px 40px #0000002a;max-height:min(70vh,520px);overflow:auto;padding:6px}
#srch .sr-g{padding:8px 10px 4px;font-size:11.5px;font-weight:800;letter-spacing:.06em;text-transform:uppercase;color:var(--mute)}
#srch .sr-res a{display:grid;grid-template-columns:36px minmax(0,1fr) auto;gap:10px;align-items:center;padding:8px 10px;border-radius:12px;text-decoration:none;color:var(--ink)}
#srch .sr-res a:hover,#srch .sr-res a.on{background:var(--sf2)}#srch .sr-res a i{width:36px;height:36px;border-radius:10px;background:var(--sf2);display:grid;place-items:center;font-style:normal;font-weight:800;overflow:hidden}
#srch .sr-res a i img{width:26px;height:26px;object-fit:contain}#srch .sr-res b{display:block;font-size:14.5px;line-height:1.3;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
#srch .sr-res small{display:block;color:var(--mute);font-size:12.5px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}#srch .sr-res em{font-style:normal;color:var(--mute)}
[dir=rtl] #srch .sr-res em{transform:scaleX(-1)}#srch .sr-res a.sr-live{margin:-2px 0 4px;background:color-mix(in srgb,#e23b3b 7%,transparent)}#srch .sr-live i{background:none}#srch .sr-live u{width:10px;height:10px;border-radius:50%;background:#e23b3b;animation:srlv 1.6s infinite}
@keyframes srlv{0%{box-shadow:0 0 0 0 #e23b3b88}70%{box-shadow:0 0 0 8px #e23b3b00}}#srch .sr-live .lm{color:#d93636;font-weight:800}#srch .sr-none{padding:18px;text-align:center;color:var(--mute);font-size:14px}`;document.head.appendChild(st);
let t=null,lt=null,last='',n=0,items=[],sel=-1,ctl=null;
const ICON='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>';
const send=(b)=>{try{navigator.sendBeacon('/api/search/log',new Blob([JSON.stringify(b)],{type:'application/json'}))}catch(e){}};
function render(){const T=L[lg()];box.innerHTML=`<div class="sf">${ICON}<input type="text" enterkeyhint="search" autocomplete="off" spellcheck="false" aria-label="${esc(T[0])}" placeholder="${esc(T[0])}"><button class="clr" type="button" aria-label="×" hidden>×</button></div><div class="sr-res" role="listbox" hidden></div>`;
 const inp=box.querySelector('input'),res=box.querySelector('.sr-res'),clr=box.querySelector('.clr');
 const close=()=>{res.hidden=true;sel=-1};
 const show=(j,q)=>{const T=L[lg()];items=[];const grp=(k,label,ini)=>j[k].length?`<div class="sr-g">${esc(label)}</div>`+j[k].map(r=>{items.push(r);return `<a role="option" data-ln="search" data-k="${k.slice(0,-1)}" href="${esc(r.href)}"><i>${r.img?`<img src="${esc(r.img)}" alt="" loading="lazy" referrerpolicy="no-referrer" onerror="this.remove()">`:''}</i><span><b><bdi>${esc(r.name)}</bdi></b><small><bdi>${esc(r.sub||'')}</bdi></small></span><em>→</em></a>`+(r.live?`<a class="sr-live" data-ln="search" data-k="live" href="${esc(r.live.href)}"><i><u></u></i><span><b><bdi>${esc(r.live.h)}</bdi> <bdi dir="ltr">${esc(r.live.hg)} – ${esc(r.live.ag)}</bdi> <bdi>${esc(r.live.a)}</bdi></b><small class="lm">LIVE${r.live.min?' · '+esc(r.live.min):''}</small></span><em>→</em></a>`:'')}).join(''):'';
  n=j.players.length+j.teams.length+j.leagues.length;res.innerHTML=n?grp('teams',T[2])+grp('players',T[1])+grp('leagues',T[3]):`<div class="sr-none">${esc(T[4])}</div>`;res.hidden=false;sel=-1;
  clearTimeout(lt);lt=setTimeout(()=>send({q,n}),1400)};
 inp.addEventListener('input',()=>{const q=inp.value.trim();clr.hidden=!q;clearTimeout(t);if(q.length<2){close();return}
  t=setTimeout(async()=>{if(q===last&&!res.hidden)return;last=q;try{ctl&&ctl.abort();ctl=new AbortController();const r=await fetch('/api/search?'+new URLSearchParams({q,lang:lg()}),{signal:ctl.signal});if(r.ok&&inp.value.trim()===q)show(await r.json(),q)}catch(e){}},220)});
 inp.addEventListener('keydown',e=>{const as=[...res.querySelectorAll('a')];if(e.key==='Escape'){close();return}
  if(e.key==='ArrowDown'||e.key==='ArrowUp'){e.preventDefault();if(!as.length)return;sel=(sel+(e.key==='ArrowDown'?1:-1)+as.length)%as.length;as.forEach((a,i)=>a.classList.toggle('on',i===sel));as[sel].scrollIntoView({block:'nearest'})}
  if(e.key==='Enter'){const a=as[Math.max(0,sel)];if(a){e.preventDefault();a.click()}}});
 res.addEventListener('click',e=>{const a=e.target.closest('a');if(a){clearTimeout(lt);send({q:inp.value.trim(),n,pick:a.dataset.k})}});
 clr.onclick=()=>{inp.value='';clr.hidden=true;close();inp.focus()};
 document.addEventListener('click',e=>{if(!box.contains(e.target))close()});inp.addEventListener('focus',()=>{if(res.innerHTML&&inp.value.trim().length>1)res.hidden=false})}
render();let cur=lg();new MutationObserver(()=>{if(lg()!==cur){cur=lg();render()}}).observe(document.documentElement,{attributes:true,attributeFilter:['lang']});
})();
