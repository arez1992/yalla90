"""Higher or Lower: one game widget shared by the website page (/higher-lower) and the Telegram Mini App."""
import json
from pathlib import Path

COPY = json.loads((Path(__file__).parent / "langpacks" / "higher_lower.json").read_text(encoding="utf-8"))

CSS = """
.hl{max-width:520px;margin:0 auto}.hl-top{display:flex;justify-content:space-between;align-items:center;font-weight:800;margin:4px 2px 10px}
.hl-top b{font-size:20px}.hl-stat{text-align:center;font-weight:800;opacity:.8;margin:2px 0 10px;font-size:14px}
.hl-card{display:flex;align-items:center;gap:14px;padding:14px;border-radius:18px;background:var(--hl-card,#fff);border:1px solid var(--hl-line,#0001);
 box-shadow:0 6px 20px #0000000d;margin-bottom:10px;transition:background .25s}
.hl-card img,.hl-card .ph{width:68px;height:68px;border-radius:50%;object-fit:cover;background:#e9eeeb;flex:none;display:grid;place-items:center;font-weight:900;font-size:24px;color:#2b3a31}
.hl-card .nm{font-weight:900;font-size:17px;line-height:1.2}.hl-card .tm{opacity:.65;font-size:12.5px;margin-top:2px}
.hl-card .v{margin-inline-start:auto;font-size:34px;font-weight:900;min-width:54px;text-align:center}
.hl-card.ok{background:#d9f7e4}.hl-card.no{background:#fde2e0}
.hl-vs{text-align:center;font-weight:900;opacity:.55;margin:-2px 0 8px}
.hl-btns{display:flex;gap:10px}.hl-btns button,.hl-go{flex:1;padding:14px;border-radius:14px;border:0;font:inherit;font-weight:900;font-size:16px;cursor:pointer}
.hl-hi{background:#2faf62;color:#fff}.hl-lo{background:#1f2a24;color:#fff}.hl-go{display:block;width:100%;background:#2faf62;color:#fff;margin-top:10px}
.hl-go.alt{background:transparent;color:inherit;border:1px solid #8885}
.hl-over{text-align:center;padding:10px 0}.hl-over .big{font-size:46px;font-weight:900}.hl-msg{text-align:center;font-weight:900;min-height:22px;margin:4px 0}
.hl-lb{margin-top:16px}.hl-lb .r{display:flex;gap:10px;padding:9px 4px;border-top:1px solid #8883}.hl-lb .r.me{background:#2faf6218;border-radius:10px}
.hl-lb .r b{width:30px}.hl-lb .r span{flex:1}.hl-tabs{display:flex;gap:8px;margin:10px 0}.hl-tabs button{flex:1;padding:8px;border-radius:10px;border:1px solid #8885;background:transparent;color:inherit;font:inherit;font-weight:800;cursor:pointer}
.hl-tabs button[aria-pressed=true]{background:#2faf62;color:#fff;border-color:#2faf62}
"""

# Y90HL(root, G, {api, login, signedIn, ranking, onEvent}) — api(path, body) returns a promise of JSON or throws {message,status}
JS = r"""window.Y90HL=function(root,G,o){
const esc=s=>String(s==null?'':s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const ev=k=>{try{o.onEvent&&o.onEvent(k)}catch(e){}};
const err=e=>G[String(e&&e.message||'')]||G.error;
let S=null,busy=false,best=0;
const pic=p=>p.photo&&/^https:[/][/]media[.]api-sports[.]io[/]/.test(p.photo)?'<img loading="lazy" src="'+esc(p.photo)+'" alt="">':'<span class="ph">'+esc((p.name||'?')[0])+'</span>';
const card=(p,v,id)=>'<div class="hl-card" id="'+id+'">'+pic(p)+'<div><div class="nm">'+esc(p.name)+'</div><div class="tm">'+esc(p.team)+(p.league?' · '+esc(p.league):'')+'</div></div><div class="v">'+(v==null?'?':esc(v))+'</div></div>';
function intro(){root.innerHTML='<div class="hl"><p style="text-align:center;opacity:.8">'+esc(G.sub)+'</p><button class="hl-go" id="hlp">'+esc(o.signedIn()?G.play:G.login)+'</button></div>';
  root.querySelector('#hlp').onclick=()=>o.signedIn()?start():o.login()}
async function start(){if(busy)return;busy=true;try{S=await o.api('/api/hl/start',{});best=S.best||0;ev('hl_start');draw()}catch(e){root.innerHTML='<p class="hl-msg">'+esc(err(e))+'</p>'}busy=false}
function draw(msg,cls){root.innerHTML='<div class="hl"><div class="hl-top"><span>🔥 '+esc(G.streak)+' <b>'+S.streak+'</b></span><span>🏆 '+esc(G.best)+' <b>'+Math.max(best,S.streak)+'</b></span></div>'+
  '<div class="hl-stat">'+esc(G[S.stat])+'</div>'+card(S.a,S.a.v,'hla')+'<div class="hl-vs">'+esc(G.q)+'</div>'+card(S.b,null,'hlb')+
  '<div class="hl-msg">'+(msg?esc(msg):'')+'</div><div class="hl-btns"><button class="hl-hi" id="hlh">▲ '+esc(G.higher)+'</button><button class="hl-lo" id="hll">▼ '+esc(G.lower)+'</button></div></div>';
  root.querySelector('#hlh').onclick=()=>pick('higher');root.querySelector('#hll').onclick=()=>pick('lower')}
async function pick(p){if(busy)return;busy=true;let r;try{r=await o.api('/api/hl/'+encodeURIComponent(S.id)+'/guess',{pick:p})}catch(e){busy=false;root.querySelector('.hl-msg').textContent=err(e);return}
  const b=root.querySelector('#hlb');if(r.revealed)b.querySelector('.v').textContent=r.revealed.v;b.classList.add(r.right?'ok':'no');
  root.querySelector('.hl-msg').textContent=r.right?G.right:G.wrong;root.querySelectorAll('.hl-btns button').forEach(x=>x.disabled=true);
  try{window.Telegram&&Telegram.WebApp&&Telegram.WebApp.HapticFeedback.notificationOccurred(r.right?'success':'error')}catch(e){}
  setTimeout(()=>{busy=false;if(r.over)return over(r);S.streak=r.streak;S.a=r.a;S.b=r.b;draw()},r.right?900:1300)}
function over(r){best=Math.max(best,r.best||0,r.streak);ev('hl_over');
  root.innerHTML='<div class="hl hl-over"><div style="font-weight:900;font-size:20px">'+esc(G.over)+'</div><div class="big">🔥 '+r.streak+'</div><div style="opacity:.75">🏆 '+esc(G.best)+' '+best+'</div>'+
  '<button class="hl-go" id="hla2">'+esc(G.again)+'</button>'+(o.ranking?'<button class="hl-go alt" id="hlr">'+esc(G.see_ranking)+'</button>':'')+'</div>';
  root.querySelector('#hla2').onclick=start;if(o.ranking)root.querySelector('#hlr').onclick=o.ranking}
intro();return {start}};
window.Y90HLBoard=function(root,G,o){
const esc=s=>String(s==null?'':s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
async function load(period){let r=null;try{r=await o.api('/api/hl/top?period='+period)}catch(e){}
  const rows=(r&&r.top)||[];
  root.innerHTML='<div class="hl hl-lb"><h2 style="margin:0">🏆 '+esc(G.ranking)+'</h2><div class="hl-tabs"><button data-p="week" aria-pressed="'+(period==='week')+'">'+esc(G.week)+'</button><button data-p="all" aria-pressed="'+(period==='all')+'">'+esc(G.all)+'</button></div>'+
   (rows.length?rows.map(x=>'<div class="r'+(x.is_me?' me':'')+'"><b>'+x.position+'</b><span><bdi>'+esc(x.is_me?G.you:(x.name||(G.fan+' #'+x.tag)))+'</bdi></span><b style="width:auto">🔥 '+x.streak+'</b></div>').join(''):'<p style="opacity:.6;text-align:center">—</p>')+'</div>';
  root.querySelectorAll('[data-p]').forEach(b=>b.onclick=()=>load(b.dataset.p))}
load('week');return {load}};"""


def strings(lang):
    return COPY.get("ku" if lang == "ckb" else lang) or COPY["en"]
