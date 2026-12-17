"""The league chat widget, WhatsApp style, shared by the website league page and the Telegram Mini App.

Y90LGChat(root, G, {api, code, owner, openPath(path), openMatch(fixture), onEvent})
  api(path, body?) -> Promise of JSON (throws Error with .message = server key)
"""

CSS = """
.wa{display:flex;flex-direction:column;border-radius:18px;overflow:hidden;border:1px solid #0000001a;background:#efeae2;
 background-image:radial-gradient(#00000010 1px,transparent 1px),radial-gradient(#00000008 1px,transparent 1px);background-size:22px 22px,11px 11px;background-position:0 0,5px 7px}
.wa-own{display:flex;align-items:center;gap:10px;padding:8px 12px;background:#ffffffd9;border-bottom:1px solid #0000000f;font-size:13px;color:#1f2a24}
.wa-own span{flex:1}.wa-sw{position:relative;width:44px;height:26px;border-radius:999px;border:0;background:#c9cfcb;cursor:pointer;flex:none}
.wa-sw:after{content:"";position:absolute;top:3px;inset-inline-start:3px;width:20px;height:20px;border-radius:50%;background:#fff;box-shadow:0 1px 3px #0003;transition:.2s}
.wa-sw[aria-pressed=true]{background:#25d366}.wa-sw[aria-pressed=true]:after{inset-inline-start:21px}
.wa-list{height:min(62vh,560px);overflow-y:auto;padding:10px 10px 14px;display:flex;flex-direction:column;gap:2px;-webkit-overflow-scrolling:touch}
.wa-day{align-self:center;margin:10px 0 6px;padding:5px 12px;border-radius:8px;background:#ffffffe6;color:#54656f;font-size:12px;font-weight:700;box-shadow:0 1px 1px #0000000f}
.wa-m{position:relative;max-width:82%;padding:6px 9px 18px;border-radius:10px;background:#fff;color:#111b21;font-size:14.5px;line-height:1.35;
 box-shadow:0 1px 1px #0000001f;align-self:flex-start;overflow-wrap:anywhere;margin-top:6px;min-width:84px}
.wa-m.cont{margin-top:1px}.wa-m.me{align-self:flex-end;background:#d9fdd3}
.wa-m:not(.cont):before{content:"";position:absolute;top:0;inset-inline-start:-7px;border:7px solid transparent;border-top-color:#fff;border-inline-end-color:#fff}
.wa-m.me:not(.cont):before{inset-inline-start:auto;inset-inline-end:-7px;border-top-color:#d9fdd3;border-inline-end-color:transparent;border-inline-start-color:#d9fdd3}
.wa-m.vip{background:linear-gradient(135deg,#fff6da,#ffefc2)}.wa-m.vip:before{border-top-color:#fff6da!important}
.wa-n{display:flex;align-items:center;gap:6px;flex-wrap:wrap;font-size:12.5px;font-weight:800;margin-bottom:2px}
.wa-x{display:inline-flex;gap:6px;padding:1px 7px;border-radius:999px;background:#00a88414;color:#027a5f;font-size:11px;font-weight:800;white-space:nowrap}
.wa-m.me .wa-x{background:#0000000d;color:#2f5f2a}.wa-mine-x{display:flex;justify-content:flex-end;margin-bottom:2px}
.wa-t{position:absolute;bottom:3px;inset-inline-end:8px;font-size:10.5px;color:#667781;white-space:nowrap}
.wa-t a{color:#667781}.wa-m a.wa-fy{display:flex;align-items:center;gap:10px;margin:2px 0 4px;padding:9px 10px;border-radius:12px;background:#111512;color:#fff;text-decoration:none;min-width:210px}
.wa-fy i{font-style:normal;width:34px;height:34px;border-radius:10px;display:grid;place-items:center;background:#ffffff14;flex:none}.wa-fy span{flex:1;min-width:0}.wa-fy b{display:block;color:#c6ff3d;font-size:14px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.wa-fy small{display:block;color:#ffffffb0;font-size:11.5px}.wa-fy em{font-style:normal;font-weight:900;font-size:18px}.wa-m a.lnk{color:#027eb5;font-weight:600;text-decoration:underline}
.wa-act{align-self:center;width:min(92%,420px);margin:8px 0;padding:10px 12px;border-radius:12px;background:#fffbe9;border:1px solid #f1e3b0;
 color:#3b3320;font-size:13px;box-shadow:0 1px 1px #0000000f}
.wa-act .h{display:flex;align-items:center;gap:6px;font-weight:800}.wa-act .h small{margin-inline-start:auto;font-weight:600;color:#8a7d59}
.wa-act .mm{margin-top:6px;display:flex;flex-wrap:wrap;gap:6px}.wa-act .mm span{background:#fff;border:1px solid #efe2b5;border-radius:999px;padding:2px 9px;font-size:12px}
.wa-act .mm b{color:#1f7a4c;margin-inline-start:4px}.wa-act .ft{margin-top:6px;font-size:11.5px;color:#8a7d59;display:flex;justify-content:space-between;gap:8px}
.wa-act .ft a{color:#1f7a4c;font-weight:800;text-decoration:none}
.wa-empty{align-self:center;margin:auto;padding:8px 14px;border-radius:10px;background:#ffffffd9;color:#54656f;font-size:13px}
.wa-bar{display:flex;align-items:flex-end;gap:8px;padding:8px;background:#f0f2f5}
.wa-in{flex:1;min-width:0;border:0;border-radius:22px;padding:11px 16px;font:inherit;font-size:15px;background:#fff;color:#111b21;outline:none;resize:none;max-height:120px}
.wa-send{width:46px;height:46px;border-radius:50%;border:0;background:#00a884;color:#fff;display:grid;place-items:center;cursor:pointer;flex:none}
.wa-send svg{width:22px;height:22px}[dir=rtl] .wa-send svg{transform:scaleX(-1)}.wa-send:disabled{opacity:.5}
.wa-err{padding:0 12px 8px;background:#f0f2f5;color:#d33;font-size:12.5px}.wa-err:empty{display:none}
.wa-rules{padding:0 14px 8px;background:#f0f2f5;color:#667781;font-size:11px}
"""

JS = r"""window.Y90LGChat=function(root,G,o){
const esc=s=>String(s==null?'':s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const f=(s,v)=>String(s).replace(/[{](\w+)[}]/g,(m,k)=>v[k]??m);
const lang=document.documentElement.lang||'en';
const hhmm=iso=>{try{return new Date(iso).toLocaleTimeString(lang,{hour:'2-digit',minute:'2-digit'})}catch(e){return ''}};
const dayKey=iso=>{try{const d=new Date(iso);return d.getFullYear()+'-'+d.getMonth()+'-'+d.getDate()}catch(e){return ''}};
const dayLabel=iso=>{const d=new Date(iso),t=new Date(),y=new Date(Date.now()-864e5);
  if(dayKey(iso)===dayKey(t.toISOString()))return G.today;if(dayKey(iso)===dayKey(y.toISOString()))return G.yesterday;
  try{return d.toLocaleDateString(lang,{weekday:'long',day:'numeric',month:'long'})}catch(e){return iso.slice(0,10)}};
const COL=['#1f7a4c','#c0392b','#2a6fdb','#8e44ad','#d35400','#16a085','#b7950b','#7f5539','#e84393','#0984e3'];
const colorOf=k=>{let h=0;for(const c of String(k))h=(h*31+c.charCodeAt(0))>>>0;return COL[h%COL.length]};
const who=m=>m.me||m.mine?G.you:(m.name||G.fan+' #'+m.tag);
const badge=m=>{const a=m.act;if(!a||(!a.p&&!a.v))return '';const parts=[];if(a.p)parts.push('<span title="'+esc(G.t_predict)+'">🎯 '+a.p+'</span>');if(a.v)parts.push('<span title="'+esc(G.t_vote)+'">⭐ '+a.v+'</span>');return '<span class="wa-x">'+parts.join('·')+'</span>'};
const linkify=t=>esc(t).replace(/(?:https?:[/][/])?(?:www[.])?yalla90[.]app([/][^\s<&]*)?/gi,(m,p)=>'<a href="'+(p||'/')+'" class="lnk" data-path="'+(p||'/')+'">yalla90.app'+(p||'')+'</a>');
const send='<svg viewBox="0 0 24 24" fill="currentColor"><path d="M3.4 20.4 21 12 3.4 3.6l-.01 6.53L15.99 12 3.39 13.87z"/></svg>';
root.innerHTML='<div class="wa">'+(o.owner?'<div class="wa-own"><span>⚙️ '+esc(G.act_toggle)+'<br><small style="color:#667781">'+esc(G.act_on_hint)+'</small></span><button type="button" class="wa-sw" id="wasw" aria-pressed="false" aria-label="'+esc(G.act_toggle)+'"></button></div>':'')+
  '<div class="wa-list" id="wal"></div><div class="wa-bar"><textarea class="wa-in" id="wat" rows="1" maxlength="300" placeholder="'+esc(G.chat_ph)+'"></textarea><button type="button" class="wa-send" id="was" aria-label="'+esc(G.send)+'">'+send+'</button></div>'+
  '<div class="wa-err" id="wae"></div><div class="wa-rules">'+esc(G.chat_rules)+'</div></div>';
const list=root.querySelector('#wal'),inp=root.querySelector('#wat'),btn=root.querySelector('#was'),err=root.querySelector('#wae'),sw=root.querySelector('#wasw');
let last='',stop=false;
function render(r){const items=[...(r.messages||[]).map(m=>({...m,_t:'msg'})),...(r.activity||[]).map(a=>({...a,_t:'act'}))].sort((a,b)=>String(a.sent).localeCompare(String(b.sent)));
  const sig=JSON.stringify([items.map(i=>[i._t,i.id||i.fixture||i.week,i.sent,(i.members||[]).length,i.started]),r.activity_on]);if(sig===last)return;last=sig;
  if(sw){sw.setAttribute('aria-pressed',String(!!r.activity_on));sw.title=r.activity_on?G.on:G.off}
  const near=list.scrollHeight-list.scrollTop-list.clientHeight<80;let h='',day='',prev=null;
  for(const i of items){const dk=dayKey(i.sent);if(dk!==day){day=dk;h+='<div class="wa-day">'+esc(dayLabel(i.sent))+'</div>';prev=null}
    if(i._t==='msg'){const key=i.mine?'me':(i.name||i.tag),cont=prev===key;prev=key;
      h+='<div class="wa-m'+(i.mine?' me':'')+(i.vip?' vip':'')+(cont?' cont':'')+'">'+(!i.mine&&!cont?'<span class="wa-n" style="color:'+colorOf(key)+'"><bdi>'+esc(who(i))+'</bdi>'+(i.vip?' 👑':'')+badge(i)+'</span>':'')+
        (i.mine&&!cont&&badge(i)?'<div class="wa-mine-x">'+badge(i)+'</div>':'')+
        '<bdi>'+linkify(i.body)+'</bdi><span class="wa-t">'+(i.can_delete?'<a href="#" data-del="'+i.id+'">'+esc(G.del)+'</a> · ':'')+hhmm(i.sent)+(i.mine?' ✓':'')+'</span></div>'}
    else{prev=null;const ms=i.members||[],shown=ms.slice(0,8),more=ms.length-shown.length;
      const title=i.type==='pred'?'🎯 <bdi>'+esc(i.home)+' – '+esc(i.away)+'</bdi>':'⭐ '+esc(G.t_vote);
      const line=i.type==='pred'?G.act_pred:G.act_vote;
      h+='<div class="wa-act"><div class="h">'+title+'<small>'+hhmm(i.sent)+'</small></div><div class="mm">'+
        shown.map(m=>'<span><bdi>'+esc(who(m))+'</bdi>'+(m.pick?'<b>'+esc(m.pick)+'</b>':'')+'</span>').join('')+(more>0?'<span>'+esc(f(G.and_more,{n:more}))+'</span>':'')+'</div>'+
        '<div class="ft"><span>'+esc(ms.length+' · '+line)+(i.type==='pred'&&!i.started?' · '+esc(G.picks_hidden):'')+'</span>'+(i.type==='pred'?'<a href="#" data-fx="'+esc(i.fixture)+'">'+esc(G.open_match)+' ›</a>':'')+'</div></div>'}}
  list.innerHTML=h||'<div class="wa-empty">'+esc(G.chat_empty)+'</div>';
  list.querySelectorAll('[data-path]').forEach(a=>{const m=/^(?:[/]lang[/][a-z]{2})?[/]fantasy[/]t[/](\d+)/.exec(a.dataset.path);if(m)fyCard(a,m[1])});
  list.querySelectorAll('[data-path]').forEach(a=>a.onclick=e=>{if(o.openPath){e.preventDefault();o.openPath(a.dataset.path)}});
  list.querySelectorAll('[data-fx]').forEach(a=>a.onclick=e=>{e.preventDefault();o.openMatch&&o.openMatch(a.dataset.fx)});
  list.querySelectorAll('[data-del]').forEach(a=>a.onclick=async e=>{e.preventDefault();try{await o.api('/api/leagues/'+o.code+'/chat/'+a.dataset.del+'/delete',{});load()}catch(_){}});
  if(near||!list.dataset.ready){list.scrollTop=list.scrollHeight;list.dataset.ready=1}}
const FYC={};
async function fyCard(a,id){a.classList.remove('lnk');a.classList.add('wa-fy');a.innerHTML='<i>🛡</i><span><b>Fantasy</b><small>…</small></span>';
  try{const t=FYC[id]||(FYC[id]=await fetch('/api/fantasy/team/'+id+'/summary').then(r=>r.ok?r.json():null));if(!t)return;
    a.innerHTML='<i>🛡</i><span><b><bdi>'+esc(t.name)+'</bdi></b><small>'+esc(t.league_name)+(t.rank?' · #'+t.rank:'')+(t.gw_no?' · GW '+t.gw_no+': '+t.gw_pts:'')+'</small></span><em>'+t.total+'</em>'}catch(e){}}
async function load(){if(stop||!document.body.contains(root))return stop=true;try{render(await o.api('/api/leagues/'+o.code+'/chat'))}catch(e){}}
async function go(){const t=inp.value.trim();if(!t)return;btn.disabled=true;err.textContent='';
  try{await o.api('/api/leagues/'+o.code+'/chat',{body:t});inp.value='';inp.style.height='';try{o.onEvent&&o.onEvent('league_msg')}catch(e){}list.dataset.ready='';await load()}
  catch(e){err.textContent=G[String(e&&e.message||'')]||G.error}btn.disabled=false;inp.focus()}
btn.onclick=go;inp.onkeydown=e=>{if(e.key==='Enter'&&!e.shiftKey){e.preventDefault();go()}};
inp.oninput=()=>{inp.style.height='auto';inp.style.height=Math.min(inp.scrollHeight,120)+'px'};
if(sw)sw.onclick=async()=>{const on=sw.getAttribute('aria-pressed')!=='true';try{await o.api('/api/leagues/'+o.code+'/activity',{on});last='';load()}catch(e){err.textContent=G.error}};
load();const t=setInterval(()=>{if(stop||!document.body.contains(root)){clearInterval(t);return}load()},6000);
return {stop:()=>{stop=true;clearInterval(t)}}};"""
