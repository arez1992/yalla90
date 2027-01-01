"""The YALLA90 Telegram Mini App page (served at /tg). One file: markup, style and script.

Everything shown comes from the site's own APIs (no invented numbers: an empty value is shown as "—").
No ads and no payments inside the app; Premium and the deep pages open in the phone's browser, signed in.
"""
import json

from pathlib import Path

T = json.loads((Path(__file__).parent / "langpacks" / "tgapp.json").read_text(encoding="utf-8"))   # 20 languages
import hl_page
import potw
import league_chat
import fantasy_page
LG = json.loads((Path(__file__).parent / "langpacks" / "leagues.json").read_text(encoding="utf-8"))   # friends leagues

HTML = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,viewport-fit=cover">
<meta name="robots" content="noindex"><title>YALLA90</title>
<script src="https://telegram.org/js/telegram-web-app.js"></script>
<style>
:root{--bg:#f1f3f2;--sf:#ffffff;--sf2:#f2f4f3;--line:#e2e7e4;--ink:#111512;--mute:#6b766f;--acc2:#3d7a10;--lime:#c6ff3d;--gold:#f5b301;--red:#e1483c;--green:#2faf62}
*{box-sizing:border-box;-webkit-tap-highlight-color:transparent}html,body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.45 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
body{padding:0 0 calc(74px + env(safe-area-inset-bottom))}button{font:inherit;color:inherit;border:0;background:none;cursor:pointer}
.top{position:sticky;top:0;z-index:5;display:flex;align-items:center;gap:10px;padding:12px 16px;background:linear-gradient(var(--bg) 70%,#f1f3f200)}
.logo{display:flex;align-items:center}.logo img{height:38px;width:auto;display:block;border-radius:9px;background:#0b0f0c;padding:3px 8px;box-sizing:border-box}.logo b{color:var(--acc2)}.chips{margin-inline-start:auto;display:flex;gap:6px}
.chip{background:var(--sf);border:1px solid var(--line);border-radius:999px;padding:5px 10px;font-size:13px;font-weight:700;white-space:nowrap}
main{padding:0 14px}.card{background:var(--sf);border:1px solid var(--line);border-radius:18px;padding:14px;margin:0 0 12px}
h2{font-size:13px;letter-spacing:.06em;text-transform:uppercase;color:var(--mute);margin:18px 4px 8px}
.mis{display:grid;gap:10px}.mi{display:flex;align-items:center;gap:10px}.mi i{font-style:normal;width:26px;height:26px;border-radius:50%;display:grid;place-items:center;background:var(--sf2);font-size:13px}
.mi.ok i{background:var(--lime);color:#0a0d0b;font-weight:900}.mi span{flex:1}.bar{height:6px;border-radius:9px;background:var(--sf2);overflow:hidden}.bar b{display:block;height:100%;background:var(--lime)}
.prize{margin-top:10px;font-size:13px;color:#a86a00;font-weight:700}.hero2 .prize{color:var(--gold)}
.m{display:grid;grid-template-columns:1fr auto 1fr;align-items:center;gap:8px;padding:12px;border-radius:16px;background:var(--sf);border:1px solid var(--line);margin-bottom:8px;width:100%;text-align:start}
.m .t{display:flex;align-items:center;gap:8px;min-width:0}.m .t.a{flex-direction:row-reverse;text-align:end}
.m .t span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-weight:700;font-size:14px}
.cr{width:30px;height:30px;border-radius:50%;background:#fff;box-shadow:0 0 0 1px var(--line);display:grid;place-items:center;flex:none;overflow:hidden}.cr img{width:76%;height:76%;object-fit:contain}
.mid{text-align:center;min-width:64px}.mid b{display:block;font-size:17px}.mid small{color:var(--mute);font-size:11.5px}
.lv{color:var(--red);font-weight:800}.tag{display:inline-block;font-size:10px;font-weight:900;padding:1px 6px;border-radius:6px;margin-top:2px}
.tag.f{background:#c6ff3d22;color:var(--acc2)}.tag.b{background:#f5b30122;color:var(--gold)}
.lg{grid-column:1/-1;font-size:11.5px;color:var(--mute);margin-bottom:-2px}
.btn{display:block;width:100%;padding:14px;border-radius:14px;background:var(--lime);color:#0a0d0b;font-weight:800;font-size:15.5px;text-align:center;margin-top:10px}
.btn.g{background:var(--sf2);color:var(--ink);border:1px solid var(--line)}.btn.gold{background:var(--gold)}.btn:disabled{opacity:.5}
.nav{position:fixed;inset:auto 0 0 0;display:grid;grid-template-columns:repeat(5,1fr);background:#ffffffe6;box-shadow:0 -4px 20px #0000000d;backdrop-filter:blur(14px);border-top:1px solid var(--line);padding:6px 6px calc(6px + env(safe-area-inset-bottom));z-index:9}
.nav button{display:grid;justify-items:center;gap:2px;padding:6px;font-size:11.5px;color:var(--mute);font-weight:700}.nav button svg{width:23px;height:23px}
.nav button[aria-current]{color:var(--acc2)}
.sheet{position:fixed;inset:0;background:var(--bg);z-index:20;overflow:auto;padding:16px 16px 40px;display:none}.sheet.on{display:block}
.hero{display:grid;grid-template-columns:1fr auto 1fr;align-items:center;text-align:center;gap:6px;margin:8px 0 14px}
.hero .cr{width:64px;height:64px;margin:0 auto 6px}.hero b{font-size:15px}.hero .sc{font-size:34px;font-weight:900}
.hero .fl{display:inline-flex;align-items:center;gap:4px;margin:8px auto 0;padding:6px 12px;border-radius:999px;border:1px solid var(--line);background:var(--sf);color:inherit;font:inherit;font-size:12px;font-weight:800;cursor:pointer}
.hero .fl[aria-pressed=true]{background:#c6ff3d;border-color:#c6ff3d;color:#0e1310}
.step{display:flex;justify-content:center;align-items:center;gap:18px;margin:6px 0}.step div{display:grid;gap:6px;justify-items:center}
.step button{width:46px;height:38px;border-radius:12px;background:var(--sf2);border:1px solid var(--line);font-size:18px;font-weight:900}
.step output{font-size:40px;font-weight:900;color:var(--acc2);min-width:40px;text-align:center}.colon{font-size:30px;color:var(--mute)}
.pct{display:flex;gap:4px;margin:10px 0 4px}.pct b{height:8px;border-radius:9px}.pl{display:flex;justify-content:space-between;font-size:12.5px;color:var(--mute)}
.opt{display:block;width:100%;text-align:start;padding:14px;border-radius:14px;background:var(--sf2);border:1px solid var(--line);margin-top:8px;font-weight:700}
.opt.ok{background:#2faf6233;border-color:var(--green)}.opt.no{background:#e1483c33;border-color:var(--red)}
.qh{display:flex;justify-content:space-between;color:var(--mute);font-size:13px}.qt{font-size:19px;font-weight:800;margin:12px 0}
.timer{height:6px;border-radius:9px;background:var(--sf2);overflow:hidden;margin-top:8px}.timer b{display:block;height:100%;background:var(--lime);transition:width .25s linear}
.row{display:flex;align-items:center;gap:10px;padding:10px 4px;border-bottom:1px solid var(--line)}.row:last-child{border:0}
.row .n{width:26px;text-align:center;color:var(--mute);font-weight:800}.row .p{margin-inline-start:auto;font-weight:900}.row.me{background:#c6ff3d14;border-radius:12px}
.av{width:30px;height:30px;border-radius:50%;background:var(--sf2);display:grid;place-items:center;font-weight:900;color:var(--acc2);overflow:hidden}.av img{width:100%;height:100%;object-fit:cover}
.kv{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;text-align:center}.kv div{background:var(--sf2);border-radius:14px;padding:10px 4px}.kv b{display:block;font-size:19px}.kv small{color:var(--mute);font-size:11.5px}
.wayc{position:relative;overflow:hidden;margin:0 0 14px;padding:16px;border-radius:22px;color:#fff;background:radial-gradient(120% 110% at 0% 0%,#2b4a17 0,#0e1310 65%);box-shadow:0 10px 30px #0e131026}
.wayc:after{content:"";position:absolute;inset:auto -40% -70% 30%;height:120%;background:radial-gradient(closest-side,#c6ff3d26,transparent);pointer-events:none}
.wayc .x{position:absolute;top:10px;inset-inline-end:12px;width:28px;height:28px;border-radius:50%;border:0;background:#ffffff1a;color:#ffffffcc;font-size:16px;line-height:1;cursor:pointer;z-index:1}
.wt{display:flex;align-items:center;gap:10px;font-weight:900;font-size:16px;padding-inline-end:34px;position:relative;z-index:1}
.wl{display:grid;place-items:center;width:34px;height:34px;border-radius:10px;background:#c6ff3d;color:#0e1310;font-size:11px;font-weight:900;letter-spacing:-.02em}
.way{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:14px;position:relative;z-index:1}
.wbtn{display:flex;align-items:center;gap:10px;padding:12px;border-radius:16px;border:1px solid #ffffff24;background:#ffffff12;color:#fff;font:inherit;text-align:start;cursor:pointer}
.wbtn:active{transform:scale(.98)}.wbtn b{font-size:13.5px;line-height:1.25}
.wi{display:grid;place-items:center;width:36px;height:36px;border-radius:50%;flex:none;background:#ffffff1f;color:#fff}.wi svg{width:20px;height:20px}
.wi.lime{background:#c6ff3d;color:#0e1310}
.fp{padding:12px;border-radius:16px;background:var(--sf);border:1px solid var(--line);margin-bottom:8px;width:100%;text-align:start}
.fp .tm{display:flex;justify-content:space-between;align-items:center;gap:6px;font-weight:800;font-size:14px}.fp .tm span{display:flex;align-items:center;gap:6px;min-width:0}
.fp .tm span b{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.pk{margin-top:8px;font-size:13.5px}.pk b{color:var(--acc2)}
.pill{display:block;border-radius:16px;overflow:hidden;margin-bottom:10px;border:1px solid var(--line);background:var(--sf)}.pill img{display:block;width:100%;aspect-ratio:4/5;object-fit:cover;background:#111}
.pill span{display:grid;gap:2px;padding:10px 12px;font-weight:800}.pill span i{font-style:normal;color:var(--acc2);font-size:13px}
.ni{display:flex;align-items:center;gap:10px;padding:10px 4px;border-bottom:1px solid var(--line);width:100%;text-align:start}.ni:last-child{border:0}.ni b{font-size:14px;line-height:1.35}.ni small{display:block;color:var(--mute);font-size:12px}
.ni .cr{width:26px;height:26px}.hs{display:flex;gap:10px;overflow-x:auto;scroll-snap-type:x mandatory;padding-bottom:4px}.hs .pill{flex:0 0 72%;scroll-snap-align:start;margin:0}
.seg{display:grid;grid-template-columns:1fr 1fr;gap:4px;background:var(--sf2);border-radius:14px;padding:4px;margin:12px 0}
.seg button{padding:11px 6px;border-radius:11px;font-weight:800;font-size:14px;color:var(--mute)}.seg button[aria-pressed=true]{background:#fff;color:var(--ink);box-shadow:0 1px 4px #0002}
.oc{display:grid;grid-template-columns:repeat(3,1fr);gap:8px}.oc button{display:grid;gap:4px;justify-items:center;padding:14px 6px;border-radius:14px;background:var(--sf2);border:2px solid var(--line);font-weight:800;font-size:13.5px;line-height:1.25;text-align:center}
.oc button i{font-style:normal;color:var(--mute);font-size:13px}.oc button[aria-pressed=true]{border-color:var(--acc2);background:#c6ff3d1a}.oc button[aria-pressed=true] i{color:var(--acc2)}
.rules{color:var(--mute);font-size:12.5px;line-height:1.5;margin:8px 0 0}.mine{display:flex;align-items:center;gap:10px;padding:12px;border-radius:14px;background:#c6ff3d14;border:1px solid #c6ff3d55;font-weight:800}
.sitequiz{--acc:#2faf62;--accbg:#2faf621a;padding-top:4px}.sitequiz h2{font-size:17px;text-transform:none;letter-spacing:0;color:var(--ink);margin:0 0 14px}.sitequiz .qz-play{z-index:30}
.hero2{color:#fff;--acc2:#c6ff3d;--mute:#ffffffa6;background:radial-gradient(120% 90% at 100% 0,#2b3d16 0,#111512 60%);border:1px solid #ffffff12;border-radius:24px;padding:18px 16px;margin:6px 0 12px;position:relative;overflow:hidden}
.hero2:before{content:"";position:absolute;right:-60px;top:-60px;width:200px;height:200px;border-radius:50%;border:28px solid #c6ff3d10}.hero2>*{position:relative}
.h2t{font-weight:900;font-size:20px}.podium{display:grid;grid-template-columns:1fr 1.15fr 1fr;align-items:end;gap:8px;margin-top:18px}
.pd{display:grid;justify-items:center;gap:4px;text-align:center;background:#ffffff0d;border:1px solid #ffffff14;border-radius:18px;padding:12px 6px 10px;position:relative}
.pd.p1{padding-top:20px;background:linear-gradient(180deg,#f5b30126,#ffffff08);border-color:#f5b30155}.pd b{font-size:13px;max-width:100%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.pd span{font-size:12px;color:var(--acc2);font-weight:800}.pd i{position:absolute;top:-12px;font-style:normal;font-size:22px}.pd.me{border-color:var(--acc2)}
.av.big{width:52px;height:52px;font-size:22px}.pd.p1 .av.big{width:62px;height:62px}
.ring{width:84px;height:84px;margin:0 auto;border-radius:50%;display:grid;place-items:center;background:conic-gradient(var(--lime),#2faf62,var(--lime))}.av.big.halo{width:76px;height:76px;font-size:30px;background:#151b14;margin:6px auto 0;box-shadow:0 0 0 4px #c6ff3d,0 0 26px #c6ff3d55}
.prem{border-radius:22px;padding:16px;margin-bottom:10px;color:#111512;background:linear-gradient(135deg,#ffd76a,#f5b301 60%,#e08e00);box-shadow:0 12px 30px #f5b30133}
.muted{color:var(--mute)}.center{text-align:center}.err{color:#c62828;margin-top:8px;font-size:13.5px}
input,select{width:100%;padding:13px;border-radius:12px;border:1px solid var(--line);background:var(--sf2);color:var(--ink);font:inherit;margin-top:6px}
label.ck{display:flex;gap:10px;align-items:flex-start;margin-top:12px;font-size:14px}label.ck input{width:22px;height:22px;margin:2px 0 0;flex:none;accent-color:var(--acc2)}
a{color:var(--acc2)}.big{font-size:24px;font-weight:900;margin:24px 0 6px}
.hero2 .kv div{background:#ffffff12}.hero2 .av{background:#ffffff14}
.card,.m,.fp,.pill{box-shadow:0 1px 3px #0000000a}
.opt.ok{color:var(--ink)}.oc button[aria-pressed=true]{background:#c6ff3d33}.mine{background:#c6ff3d26;border-color:#9fd12f}
.row.me{background:#c6ff3d26}.btn.g{background:#fff}
/* Add to Home Screen promo (shown at launch) */
.promo{position:fixed;inset:0;z-index:50;display:flex;flex-direction:column;background:linear-gradient(180deg,#14361f,#1f7a4c 55%,#3fae6a);color:#fff;padding:20px 22px calc(26px + env(safe-area-inset-bottom));overflow:auto}
.promo .phone{margin:6px auto 0;width:min(78vw,300px);aspect-ratio:9/13;border-radius:38px;border:7px solid #0b0f0c;background:linear-gradient(160deg,#7bd3a1,#2a6d8f 60%,#183b63);position:relative;overflow:hidden;box-shadow:0 30px 60px #0006}
.promo .grid{display:grid;grid-template-columns:repeat(4,1fr);gap:14px 10px;padding:22px 16px}
.promo .grid i{aspect-ratio:1;border-radius:13px;background:#ffffff38;display:block}
.promo .dock{position:absolute;left:10px;right:10px;bottom:12px;height:64px;border-radius:22px;background:#ffffff40;backdrop-filter:blur(6px);display:grid;grid-template-columns:repeat(4,1fr);gap:10px;padding:9px 12px}
.promo .dock i{border-radius:13px;background:#ffffff55;display:block}.promo .dock img{width:100%;height:100%;border-radius:13px;object-fit:cover;box-shadow:0 0 0 3px #c6ff3d,0 0 22px #c6ff3d}
.promo h3{font-size:30px;line-height:1.15;margin:26px 0 8px;font-weight:900}.promo p{margin:0;opacity:.9;font-size:16px;line-height:1.45}
.promo .add{margin-top:22px;background:#fff;color:#1f7a4c;font-size:18px;padding:16px;border-radius:18px;font-weight:900;width:100%}
.promo .later{margin-top:12px;color:#fffc;font-weight:700;padding:10px;width:100%}
/*__HLCSS__*//*__PWCSS__*/
.lgl{display:grid;gap:10px}
.lgc{display:flex;align-items:center;gap:12px;width:100%;padding:12px;border-radius:18px;border:1px solid var(--line);background:linear-gradient(135deg,#ffffff,#f6faf7);font:inherit;color:inherit;text-align:start;cursor:pointer;box-shadow:0 2px 10px #0000000a}
.lgc:active{transform:scale(.99)}
.lgi{width:46px;height:46px;border-radius:14px;display:grid;place-items:center;flex:none;font-weight:900;font-size:20px;color:#c6ff3d;background:linear-gradient(135deg,#16241b,#2b4a17)}
.lgi.pub{color:#16241b;background:linear-gradient(135deg,#c6ff3d,#8fdc3f)}
.lgt{flex:1;min-width:0}.lgt b{display:block;font-size:16px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.lgt small{display:block;color:var(--mute);font-size:12.5px;margin-top:2px}
.lgo{flex:none;padding:9px 14px;border-radius:999px;background:#16241b;color:#c6ff3d;font-weight:900;font-size:13.5px}.lgo.j{background:#c6ff3d;color:#16241b}
.lgtabs{display:flex;gap:6px;overflow-x:auto;margin:0 0 12px;scrollbar-width:none}.lgtabs::-webkit-scrollbar{display:none}
.lgtabs button{flex:1 0 auto;display:flex;flex-direction:column;align-items:center;gap:2px;padding:8px 10px;border-radius:14px;border:1px solid var(--line);background:#fff;font:inherit;font-size:12px;font-weight:800;color:inherit;cursor:pointer}
.lgtabs button[aria-current=page]{background:#16241b;color:#c6ff3d;border-color:#16241b}
.lgm{max-height:55vh;overflow:auto;display:flex;flex-direction:column;gap:8px;padding:2px}
.lgb{background:#f1f3f2;border-radius:14px;padding:8px 12px;max-width:85%;align-self:flex-start;font-size:14px;overflow-wrap:anywhere}
.lgb.mine{align-self:flex-end;background:#e7f8d6}.lgb.vip{background:linear-gradient(135deg,#f2c14e33,#d4a0171a);border:1px solid #e0b43a}
.lgb{display:block!important}.lgb>b,.lgb>div,.lgb>small{display:block}.lgb b{font-size:12.5px}.lgb small{font-size:11px;margin-top:2px}.lgin{display:flex;gap:8px;margin-top:10px}.lgin input{margin:0;flex:1;min-width:0}.lgin .btn{width:auto;margin:0;padding:0 16px}

.hlpromo{display:flex;align-items:center;gap:12px;width:100%;text-align:start;font:inherit;color:inherit;cursor:pointer;border:1px solid var(--line)}
.fypromo{background:radial-gradient(120% 90% at 100% 0,#2b3d16 0,#111512 58%);color:#fff;border:0}.fypromo .muted{color:#ffffffa8}.fypromo b{color:#c6ff3d}.fyi{font-size:26px;width:48px;height:48px;border-radius:14px;display:grid;place-items:center;background:#ffffff14;flex:none}
.hlpromo .go{margin-inline-start:auto;width:38px;height:38px;border-radius:50%;background:#2faf62;color:#fff;display:grid;place-items:center;flex:none}
</style></head><body>
<div class="top"><div class="logo"><img src="/brand/yalla90-sm.webp" alt="YALLA90" width="124" height="36"></div><div class="chips" id="chips"></div></div>
<main id="view"><p class="center muted" style="margin-top:40vh" id="boot">…</p></main>
<div class="sheet" id="sheet"></div>
<nav class="nav" id="nav" hidden></nav>
<script>/*__HLJS__*/</script>
<script>
const T=__T__;const LGT=__LG__;const HLT=__HLT__;const PWT=__PWT__;const FYT=__FYT__;const FYPROMO=__FYPROMO__;
const tg=window.Telegram&&Telegram.WebApp;const O=location.origin;
const user=tg&&tg.initDataUnsafe&&tg.initDataUnsafe.user;
let lc=String((user&&user.language_code)||navigator.language||'en').split('-')[0].toLowerCase();if(lc==='ckb')lc='ku';if(lc==='nb'||lc==='nn')lc='no';if(lc==='in')lc='id';
const L=T[lc]||T.en, lang=T[lc]?lc:'en', apiLang=['en','ar','ku','fa','tr','es','fr','de','pt','id','hi','it','nl','ja','ko','pl','sv','vi','th','no'].includes(lc)?lc:'en';
const G=LGT[lang]||LGT.en;if(['ar','ku','fa'].includes(lang))document.documentElement.dir='rtl';document.documentElement.lang=lang==='ku'?'ckb':lang;
const $=s=>document.querySelector(s);const esc=s=>String(s==null?'':s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const f=(s,o)=>String(s).replace(/\\{(\\w+)\\}/g,(_,k)=>o[k]);
let TOK=null,ME=null,HAND=null,TAB='today',DATA=[];
function beacon(k){try{navigator.sendBeacon('/api/m',new Blob([JSON.stringify({k:'tg_app',s:k})],{type:'application/json'}))}catch(e){}}
async function api(p,o={}){const h={'Content-Type':'application/json'};if(TOK)h.Authorization='Bearer '+TOK;
  const r=await fetch(p,Object.assign({headers:h},o));let j=null;try{j=await r.json()}catch(e){}
  if(!r.ok){const e=new Error((j&&j.detail)||r.status);e.status=r.status;throw e}return j}
function haptic(t){try{tg.HapticFeedback.notificationOccurred(t)}catch(e){}}
function crest(u,n){return '<span class="cr">'+(u?'<img loading="lazy" src="'+esc(u)+'" alt="">':'<b style="color:#0a0d0b;font-size:11px">'+esc((n||'?').slice(0,3))+'</b>')+'</span>'}
function hhmm(iso){try{return new Date(iso).toLocaleTimeString(lang==='ku'?'ckb':lang,{hour:'2-digit',minute:'2-digit'})}catch(e){return ''}}
function dayname(iso){try{return new Date(iso).toLocaleDateString(lang==='ku'?'ckb':lang,{weekday:'short',day:'numeric',month:'short'})}catch(e){return ''}}
const LIVE=s=>s&&!['NS','TBD','FT','AET','PEN','PST','CANC'].includes(s);
/* ---------- hand-off: deep pages open in the phone's browser, already signed in ---------- */
async function refreshHand(){try{const r=await api('/api/tg/handoff',{method:'POST',body:'{}'});HAND={code:r.code,at:Date.now()}}catch(e){HAND=null}}
function openSite(path){const ok=HAND&&Date.now()-HAND.at<150000;const u=ok?O+'/go/'+HAND.code+'?to='+encodeURIComponent(path):O+path+(path.includes('?')?'&':'?')+'utm_source=telegram&utm_medium=miniapp';
  HAND=null;beacon('out');try{tg.openLink(u)}catch(e){location.href=u}setTimeout(refreshHand,400)}
/* ---------- sign-in ---------- */
async function start(){
  if(!tg||!tg.initData){$('#view').innerHTML='<div class="card center" style="margin-top:30vh"><p>'+esc(L.open_in_tg)+'</p><a href="/">YALLA90.app</a></div>';return}
  tg.ready();tg.expand();try{tg.setHeaderColor('#f1f3f2');tg.setBackgroundColor('#f1f3f2');tg.setBottomBarColor&&tg.setBottomBarColor('#ffffff')}catch(e){}
  $('#boot').textContent=L.loading;
  try{const r=await api('/api/tg/auth',{method:'POST',body:JSON.stringify({initData:tg.initData})});
    if(r.need==='consent')return welcome(r);signedIn(r)}catch(e){$('#view').innerHTML='<p class="err center" style="margin-top:30vh">'+esc(L.error)+'</p>'}}
async function welcome(r){
  let pol=null,cc=null;try{pol=await api('/api/legal/policies?lang='+apiLang)}catch(e){}
  if(r.country_required){try{cc=await api('/api/account/countries')}catch(e){}}
  const link=k=>pol&&pol.links&&pol.links[k]?'<a href="#" data-out="'+esc(pol.links[k][0])+'">'+esc(pol.links[k][1])+'</a>':k;
  const text=pol?esc(pol.register).replace('{terms}',link('terms')).replace('{privacy}',link('privacy')).replace('{refunds}',link('refunds')):'';
  let sel='';if(cc&&cc.codes){const sug=r.suggested||'';sel='<label class="muted" style="display:block;margin-top:14px">'+esc(L.country)+'<select id="cty">'+
    (()=>{const nm=(cc.names&&(cc.names[lang]||cc.names.en))||{};return cc.codes.slice().filter(c=>nm[c]||c===sug).sort((a,b)=>String(nm[a]||a).localeCompare(String(nm[b]||b))).map(c=>'<option value="'+c+'"'+(c===sug?' selected':'')+'>'+esc(nm[c]||c)+'</option>').join('')})()+'</select></label>'}
  $('#view').innerHTML='<div style="padding-top:8vh"><div class="big">'+esc(L.welcome)+'</div><p class="muted">'+esc(L.welcome_sub)+'</p>'+
    '<div class="card">'+sel+'<label class="ck"><input type="checkbox" id="ok"><span>'+text+'</span></label>'+
    '<button class="btn" id="go" disabled>'+esc(L.continue)+'</button><p class="err" id="er"></p></div>'+
    '<button class="btn g" id="have">'+esc(L.have_account)+'</button></div>';
  document.querySelectorAll('[data-out]').forEach(a=>a.onclick=e=>{e.preventDefault();try{tg.openLink(O+a.dataset.out)}catch(_){}});
  $('#ok').onchange=()=>$('#go').disabled=!$('#ok').checked;
  $('#go').onclick=async()=>{$('#go').disabled=true;try{const body={initData:tg.initData,consent:{accepted:true,version:pol&&pol.version,language:apiLang}};
      if($('#cty'))body.country=$('#cty').value;signedIn(await api('/api/tg/auth',{method:'POST',body:JSON.stringify(body)}))}
    catch(e){$('#er').textContent=L.error;$('#go').disabled=false}};
  $('#have').onclick=linkForm}
function linkForm(){
  $('#view').innerHTML='<div style="padding-top:8vh"><div class="big">YALLA90</div><div class="card"><input id="em" type="email" autocomplete="email" placeholder="'+esc(L.email)+'">'+
    '<input id="pw" type="password" autocomplete="current-password" placeholder="'+esc(L.password)+'"><button class="btn" id="go">'+esc(L.link)+'</button><p class="err" id="er"></p></div>'+
    '<button class="btn g" id="bk">'+esc(L.back)+'</button></div>';
  $('#bk').onclick=start;
  $('#go').onclick=async()=>{$('#go').disabled=true;try{signedIn(await api('/api/tg/link',{method:'POST',body:JSON.stringify({initData:tg.initData,email:$('#em').value,password:$('#pw').value})}))}
    catch(e){$('#er').textContent=e.message==='wrong email or password'?e.message:L.error;$('#go').disabled=false}}}
async function signedIn(r){TOK=r.token;try{localStorage.setItem('kp_tok',TOK)}catch(e){}
  $('#nav').hidden=false;nav();refreshHand();maybePromo();setInterval(refreshHand,140000);await loadMe();show(TAB);
  const sp=String((tg.initDataUnsafe&&tg.initDataUnsafe.start_param)||'');if(/^lg_[A-Z0-9]{8}$/.test(sp))inviteSheet(sp.slice(3));else if(sp==='fy'){show('rank');fantasyOpen()}
  else if(/^m_[A-Za-z0-9-]{3,40}$/.test(sp)){const id=sp.slice(2);let mm=(DATA||[]).find(x=>x.id===id);
    if(!mm){try{DATA=(await api('/api/tg/today?lang='+apiLang)).matches||[]}catch(e){}mm=(DATA||[]).find(x=>x.id===id)}if(mm)openMatch(mm)}}
async function loadMe(){try{ME=await api('/api/tg/me?lang='+apiLang)}catch(e){ME=null}chips();loadFol()}
let FOL=new Set();async function loadFol(){try{FOL=new Set((await api('/api/tg/follows')).teams||[])}catch(e){}}
const flb=id=>id?'<br><button type="button" class="fl" data-fl="'+esc(id)+'" title="'+esc(L.follow_note||'')+'" aria-pressed="'+FOL.has(id)+'">'+(FOL.has(id)?'✓ '+esc(L.following):'☆ '+esc(L.follow))+'</button>':'';
function wireFol(root){root.querySelectorAll('[data-fl]').forEach(b=>b.onclick=()=>{const id=b.dataset.fl,on=!FOL.has(id);const save=async ok=>{if(!ok)return;b.disabled=true;try{const r=await api('/api/tg/follow',{method:'POST',body:JSON.stringify({team:id,on})});FOL=new Set(r.teams||[]);haptic('success')}catch(e){}b.disabled=false;root.querySelectorAll('[data-fl="'+id+'"]').forEach(x=>{x.setAttribute('aria-pressed',FOL.has(id));x.textContent=FOL.has(id)?'✓ '+L.following:'☆ '+L.follow})};if(on){try{tg.requestWriteAccess(save)}catch(e){save(true)}}else save(true)})}
function chips(){if(!ME){$('#chips').innerHTML='';return}const q=ME.quiz||{};
  $('#chips').innerHTML=(q.streak?'<span class="chip">🔥 '+q.streak+'</span>':'')+'<span class="chip">⚡ '+(q.xp??'—')+' XP</span>'+(ME.premium?'<span class="chip" style="color:var(--gold)">⭐</span>':'')}
/* ---------- navigation ---------- */
const ICON={today:'<path d="M3 10.5 12 3l9 7.5V21H3z"/>',explore:'<circle cx="12" cy="12" r="9"/><path d="m15.5 8.5-2 5-5 2 2-5z"/>',quiz:'<circle cx="12" cy="12" r="9"/><path d="M9.5 9a2.5 2.5 0 1 1 3.5 2.3c-.7.4-1 .9-1 1.7M12 17h.01"/>',
  rank:'<path d="M8 21h8M12 17v4M7 4h10v5a5 5 0 0 1-10 0zM17 6h3a3 3 0 0 1-3 4M7 6H4a3 3 0 0 0 3 4"/>',me:'<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>'};
function nav(){$('#nav').innerHTML=['today','explore','quiz','rank','me'].map(k=>'<button data-t="'+k+'"'+(k===TAB?' aria-current="page"':'')+'><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'+ICON[k]+'</svg>'+esc(L[k])+'</button>').join('');
  document.querySelectorAll('#nav button').forEach(b=>b.onclick=()=>show(b.dataset.t))}
function show(t){TAB=t;nav();window.scrollTo(0,0);beacon('tab_'+t);({today:today,explore:explore,quiz:quiz,rank:rank,me:profile})[t]()}
/* ---------- today ---------- */
async function today(){
  const v=$('#view');const p=ME?ME.picks_today||0:0, qd=ME&&ME.quiz_today;
  const mis='<div class="card"><div style="font-weight:800;margin-bottom:10px">🎯 '+esc(L.missions)+'</div><div class="mis">'+
    '<div class="mi'+(p>=3?' ok':'')+'"><i>'+(p>=3?'✓':Math.min(p,3)+'/3')+'</i><span>'+esc(L.m_pred)+'</span></div>'+
    '<div class="mi'+(qd?' ok':'')+'"><i>'+(qd?'✓':'0/1')+'</i><span>'+esc(L.m_quiz)+'</span></div>'+
    '<div class="bar"><b style="width:'+Math.round((Math.min(p,3)+(qd?1:0))*25)+'%"></b></div></div><div class="prize">🏆 '+esc(L.prize)+'</div></div>';
  v.innerHTML=way()+mis+(ME&&ME.legal_renewal?'<div class="card err">'+esc(L.renew)+'</div>':'')+'<p class="muted center">'+esc(L.loading)+'</p>';
  try{DATA=(await api('/api/tg/today?lang='+apiLang)).matches||[]}catch(e){DATA=[]}
  const live=DATA.filter(m=>LIVE(m.st)),rest=DATA.filter(m=>!LIVE(m.st));
  const fps=DATA.filter(m=>m.pick&&!['FT','AET','PEN'].includes(m.st));
  let h=way()+mis;if(fps.length)h+='<h2>'+esc(L.free_preds)+'</h2>'+fps.map(fp).join('');if(live.length)h+='<h2>🔴 '+esc(L.live)+'</h2>'+live.map(row).join('');
  let day='';h+='<h2>'+esc(L.upcoming)+'</h2>';
  for(const m of rest){const d=dayname(m.kickoff);if(d!==day){day=d;h+='<p class="muted" style="margin:10px 4px 6px;font-size:12.5px">'+esc(d)+'</p>'}h+=row(m)}
  if(!DATA.length)h+='<div class="card muted center">'+esc(L.no_matches)+'</div>';
  v.innerHTML=h;wire();v.querySelectorAll('[data-m]').forEach(b=>b.onclick=()=>openMatch(DATA.find(x=>x.id===b.dataset.m)))}
/* ---------- Safari / Chrome or Home Screen, for people who prefer them to the Mini App ---------- */
let HOME='unknown';try{if(tg&&tg.isVersionAtLeast&&tg.isVersionAtLeast('8.0'))tg.checkHomeScreenStatus(st=>{HOME=st;if(TAB==='today'&&$('#wayc'))$('#wayc').outerHTML=way();wire()})}catch(e){}
function wayHidden(){try{return Date.now()-(+localStorage.getItem('y90tg_way')||0)<7*864e5}catch(e){return false}}
function way(){if(wayHidden())return '';const home=tg&&tg.addToHomeScreen&&tg.isVersionAtLeast&&tg.isVersionAtLeast('8.0')&&HOME!=='added'&&HOME!=='unsupported';
  const clean=t=>{t=String(t||'');return t.codePointAt(0)>0x2500&&t.indexOf(' ')>0?t.slice(t.indexOf(' ')+1):t};
  const IG='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.5 2.8 2.5 15.2 0 18M12 3c-2.5 2.8-2.5 15.2 0 18"/></svg>';
  const IH='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><rect x="6" y="2.5" width="12" height="19" rx="3"/><path d="M12 8v6M9 11h6"/></svg>';
  return '<div class="wayc" id="wayc"><button class="x" id="wx" aria-label="close">×</button><div class="wt"><span class="wl">Y90</span>'+esc(L.your_way)+'</div>'+
    '<div class="way" style="grid-template-columns:'+(home?'1fr 1fr':'1fr')+'">'+
    '<button class="wbtn" id="wb"><span class="wi">'+IG+'</span><b>'+esc(clean(L.open_browser))+'</b></button>'+
    (home?'<button class="wbtn" id="wh"><span class="wi lime">'+IH+'</span><b>'+esc(clean(L.add_home))+'</b></button>':'')+'</div></div>'}
function wire(){const x=$('#wx'),b=$('#wb'),hm=$('#wh');
  if(x)x.onclick=()=>{try{localStorage.setItem('y90tg_way',Date.now())}catch(e){}beacon('way_close');$('#wayc').remove()};
  if(b)b.onclick=()=>{beacon('way_browser');openSite('/')};
  if(hm)hm.onclick=()=>{beacon('way_home');try{tg.addToHomeScreen()}catch(e){}}}
try{tg&&tg.onEvent&&tg.onEvent('homeScreenAdded',()=>{HOME='added';beacon('home_added');const w=$('#wh');if(w)w.remove()})}catch(e){}
/* ---------- launch promo: Add to Home Screen ---------- */
function maybePromo(){try{if(!(tg&&tg.addToHomeScreen&&tg.isVersionAtLeast&&tg.isVersionAtLeast('8.0')))return;
  if(Date.now()-(+localStorage.getItem('y90tg_promo')||0)<3*864e5)return;
  tg.checkHomeScreenStatus(st=>{HOME=st;if(st==='missed'||st==='unknown')showPromo()})}catch(e){}}
function showPromo(){if($('#promo'))return;beacon('promo_show');const d=document.createElement('div');d.className='promo';d.id='promo';
  d.innerHTML='<div class="phone"><div class="grid">'+'<i></i>'.repeat(16)+'</div><div class="dock"><i></i><i></i><i></i><img src="/pwa/icon-192.png" alt="YALLA90"></div></div>'+
    '<h3>'+esc(L.promo_t)+'</h3><p>'+esc(L.promo_s)+'</p><button class="add" id="padd">'+esc(L.add_home)+'</button><button class="later" id="plater">'+esc(L.later)+'</button>';
  document.body.appendChild(d);document.body.style.overflow='hidden';
  const close=()=>{d.remove();document.body.style.overflow=''};
  $('#padd').onclick=()=>{beacon('promo_add');try{tg.addToHomeScreen()}catch(e){}try{localStorage.setItem('y90tg_promo',Date.now())}catch(e){}close()};
  $('#plater').onclick=()=>{beacon('promo_later');try{localStorage.setItem('y90tg_promo',Date.now())}catch(e){}close()}}
function bar3(p){return '<div class="pct"><b style="flex:'+Math.max(1,Math.round((p.pH||0)*100))+';background:#3d7bd9"></b><b style="flex:'+Math.max(1,Math.round((p.pD||0)*100))+';background:#777"></b><b style="flex:'+Math.max(1,Math.round((p.pA||0)*100))+';background:var(--lime)"></b></div>'}
function pctl(m){const p=m.pick,r=x=>x==null?'—':Math.round(x*100)+'%';return '<div class="pl"><span>'+esc(m.home)+' '+r(p.pH)+'</span><span>'+esc(L.draw)+' '+r(p.pD)+'</span><span>'+esc(m.away)+' '+r(p.pA)+'</span></div>'}
function fp(m){return '<button class="fp" data-m="'+esc(m.id)+'"><div class="muted" style="font-size:11.5px;margin-bottom:6px">'+esc(m.league)+' · '+hhmm(m.kickoff)+'</div><div class="tm"><span>'+crest(m.hl,m.home)+'<b>'+esc(m.home)+'</b></span><span style="flex-direction:row-reverse">'+crest(m.al,m.away)+'<b>'+esc(m.away)+'</b></span></div>'+
  bar3(m.pick)+pctl(m)+(m.pick.tip?'<div class="pk">🎯 '+esc(L.our_pick)+': <b>'+esc(m.pick.tip)+'</b>'+(m.pick.p?' · '+Math.round(m.pick.p*100)+'%':'')+'</div>':'')+'</button>'}
function mid(m){if(LIVE(m.st))return '<b>'+(m.hg??'—')+' – '+(m.ag??'—')+'</b><small class="lv">'+(m.st==='HT'?esc(L.ht):(m.el?m.el+"'":'LIVE'))+'</small>';
  if(['FT','AET','PEN'].includes(m.st))return '<b>'+(m.hg??'—')+' – '+(m.ag??'—')+'</b><small>'+esc(L.ft)+'</small>';
  return '<b>'+hhmm(m.kickoff)+'</b>'+(m.free?'<span class="tag f">'+esc(L.free)+'</span>':m.big?'<span class="tag b">'+esc(L.big)+'</span>':'')}
function row(m){return '<button class="m" data-m="'+esc(m.id)+'"><span class="lg">'+esc(m.league)+'</span><span class="t">'+crest(m.hl,m.home)+'<span>'+esc(m.home)+'</span></span><span class="mid">'+mid(m)+'</span><span class="t a">'+crest(m.al,m.away)+'<span>'+esc(m.away)+'</span></span></button>'}
/* ---------- match sheet: fan prediction + community + deep links ---------- */
function closeSheet(){$('#sheet').classList.remove('on');try{tg.BackButton.hide()}catch(e){}document.body.style.overflow=''}
async function openMatch(m){if(!m)return;beacon('match');const s=$('#sheet');s.classList.add('on');document.body.style.overflow='hidden';
  try{tg.BackButton.show();tg.BackButton.onClick(closeSheet)}catch(e){}
  s.innerHTML='<p class="muted center" style="font-size:12.5px">'+esc(m.league)+'</p><div class="hero"><div>'+crest(m.hl,m.home)+'<b>'+esc(m.home)+'</b>'+flb(m.hk)+'</div><div class="sc">'+
    (LIVE(m.st)||['FT','AET','PEN'].includes(m.st)?(m.hg??'—')+'–'+(m.ag??'—'):'<span style="font-size:20px">'+hhmm(m.kickoff)+'</span>')+'</div><div>'+crest(m.al,m.away)+'<b>'+esc(m.away)+'</b>'+flb(m.ak)+'</div></div>'+
    (m.pick?'<div class="card"><div style="font-weight:800">🆓 '+esc(L.our_pick)+'</div>'+bar3(m.pick)+pctl(m)+(m.pick.tip?'<div class="pk">🎯 <b>'+esc(m.pick.tip)+'</b>'+(m.pick.p?' · '+Math.round(m.pick.p*100)+'%':'')+'</div>':'')+'</div>':'')+
    '<div class="card" id="pk"><p class="muted center">'+esc(L.loading)+'</p></div>'+
    (m.analysis?'<button class="btn" id="an">'+esc(L.analysis)+'</button>':'')+'<div class="card" id="room" hidden></div><button class="btn g" id="dc">'+esc(L.discussion)+'</button>'+
    '<button class="btn g" id="x">'+esc(L.back)+'</button>';
  wireFol(s);$('#x').onclick=closeSheet;$('#dc').onclick=()=>{beacon('room_open');openSite(SITEP+'/match/'+m.id+'#fan-matches-discussion')};roomPeek(m);if($('#an'))$('#an').onclick=()=>openSite('/analysis/match/'+m.id);
  let c=null;try{c=await api('/api/community/fan/'+encodeURIComponent(m.id)+'/community')}catch(e){}
  const pk=$('#pk'),win=t=>f(L.to_win,{t});let mode='outcome',choice=null;
  const outcomeOf=x=>x.home>x.away?'1':x.home<x.away?'2':'X',olabel={'1':win(m.home),'X':L.draw2,'2':win(m.away)};
  const comm=()=>{let h='<div style="margin-top:16px;font-weight:800">'+esc(L.community2)+'</div>';const P=c&&c.percent||{},r=x=>x==null?'—':Math.round(x)+'%';
    h+='<div class="pct">'+(c&&c.total?'<b style="flex:'+Math.max(1,P.home||0)+';background:#3d7bd9"></b><b style="flex:'+Math.max(1,P.draw||0)+';background:#777"></b><b style="flex:'+Math.max(1,P.away||0)+';background:var(--lime)"></b>':'<b style="flex:1;background:var(--sf2)"></b>')+'</div>'+
      '<div class="pl"><span>1 '+r(P.home)+'</span><span>X '+r(P.draw)+'</span><span>2 '+r(P.away)+'</span></div><p class="muted" style="font-size:12.5px;margin:6px 0 0">'+esc(f(L.n_preds,{n:(c&&c.total)||0}))+'</p>';return h};
  const draw=()=>{let h='<div style="font-weight:900;font-size:17px">'+esc(L.fp_title)+'</div>';
    if(c&&c.mine){const x=c.mine,o=outcomeOf(x);h+='<div class="mine" style="margin-top:10px">✓ '+esc(L.your_pick)+': '+(x.kind==='outcome'?o+' · '+esc(olabel[o]):x.home+' – '+x.away)+'</div>';if(c.window==='open')h+='<button class="btn" id="chl">'+esc(L.challenge||'⚔️')+'</button>';if(ME&&!ME.notify)h+='<button class="btn g" id="nt2">'+esc(L.notif)+' · '+esc(L.notif_on)+'</button><p class="muted" style="font-size:12.5px;margin:4px 0 0">'+esc(L.notif_sub)+'</p>'}
    else if(c&&c.window==='open'){h+='<p class="muted" style="margin:6px 0 0;font-size:13.5px">'+esc(L.choose)+'</p><div class="seg"><button data-md="outcome" aria-pressed="'+(mode==='outcome')+'">'+esc(L.res_tab)+'</button><button data-md="score" aria-pressed="'+(mode==='score')+'">'+esc(L.exact_tab)+'</button></div>'+
      (mode==='outcome'?'<div class="oc">'+['1','X','2'].map(k=>'<button data-o="'+k+'" aria-pressed="'+(choice===k)+'"><i>'+k+'</i>'+esc(olabel[k])+'</button>').join('')+'</div>'
        :'<div class="step"><div><small class="muted">'+esc(L.home_score)+'</small><button data-s="h" data-d="1">＋</button><output id="h">0</output><button data-s="h" data-d="-1">－</button></div><span class="colon">:</span><div><small class="muted">'+esc(L.away_score)+'</small><button data-s="a" data-d="1">＋</button><output id="a">0</output><button data-s="a" data-d="-1">－</button></div></div>')+
      '<label class="ck"><input type="checkbox" id="cf"><span>'+esc(L.confirm_box)+'</span></label><button class="btn" id="sv" disabled>'+esc(L.submit)+'</button><p class="err" id="er"></p><p class="rules">'+esc(L.rules)+'</p>'}
    else h+='<p class="muted" style="margin:8px 0 0">'+esc(L.closed)+'</p>';
    pk.innerHTML=h+comm();
    const ready=()=>{const sv=$('#sv');if(sv)sv.disabled=!($('#cf').checked&&(mode==='score'||choice))};
    pk.querySelectorAll('[data-md]').forEach(b=>b.onclick=()=>{mode=b.dataset.md;draw()});
    pk.querySelectorAll('[data-o]').forEach(b=>b.onclick=()=>{choice=b.dataset.o;pk.querySelectorAll('[data-o]').forEach(x=>x.setAttribute('aria-pressed',x===b));try{tg.HapticFeedback.selectionChanged()}catch(e){}ready()});
    pk.querySelectorAll('[data-s]').forEach(b=>b.onclick=()=>{const o=$('#'+b.dataset.s);o.textContent=Math.max(0,Math.min(15,+o.textContent+(+b.dataset.d)));try{tg.HapticFeedback.selectionChanged()}catch(e){}});
    if($('#cf'))$('#cf').onchange=ready;
    if($('#chl'))$('#chl').onclick=async()=>{const x=c.mine,o=outcomeOf(x),lab=x.kind==='outcome'?olabel[o]:x.home+'–'+x.away;beacon('challenge');
      let link=null;try{link=(await api('/api/tg/challenge/'+encodeURIComponent(m.id))).link}catch(e){}if(!link)return;
      const text=f(L.challenge_text||'{p} · {m}',{p:lab,m:m.home+' – '+m.away}),u='https://t.me/share/url?url='+encodeURIComponent(link)+'&text='+encodeURIComponent(text);
      try{tg.openTelegramLink(u)}catch(e){location.href=u}};
    if($('#nt2'))$('#nt2').onclick=()=>{const save=async ok=>{if(!ok)return;try{await api('/api/tg/notify',{method:'POST',body:JSON.stringify({on:true})});haptic('success');await loadMe();draw()}catch(e){}};try{tg.requestWriteAccess(save)}catch(e){save(true)}};
    if($('#sv'))$('#sv').onclick=async()=>{const body=mode==='outcome'?{kind:'outcome',outcome:choice,confirmed:true}:{kind:'score',home:+$('#h').textContent,away:+$('#a').textContent,confirmed:true};
      $('#sv').disabled=true;try{await api('/api/community/fan/'+encodeURIComponent(m.id),{method:'POST',body:JSON.stringify(body)});haptic('success');beacon('pick');
        try{c=await api('/api/community/fan/'+encodeURIComponent(m.id)+'/community')}catch(e){}await loadMe();draw()}
      catch(e){haptic('error');$('#er').textContent=e.message==='legal_renewal_required'?L.renew:/already exists/.test(e.message)?L.already:L.error;$('#sv').disabled=false}}};
  draw()}
/* ---------- explore: previews of the site's sections; full pages open in the browser ---------- */
let EX=null;
async function explore(){const v=$('#view');v.innerHTML='<p class="muted center">'+esc(L.loading)+'</p>';
  if(!EX){try{EX=await api('/api/tg/explore?lang='+apiLang)}catch(e){EX={pillars:[],news:[],transfers:[]}}}
  const title={awards:'🏆 '+L.awards,power:'⚡ '+L.power,wonderkids:'⭐ '+L.wonderkids};
  let h='<div class="hs" style="margin-top:6px">'+EX.pillars.map(p=>'<button class="pill" data-p="'+esc(p.path)+'"><img loading="lazy" src="'+esc(p.img)+'" alt="" onerror="this.closest(&quot;.pill&quot;).remove()"><span>'+esc(title[p.key]||p.key)+'<i>'+esc(L.open_full)+' ›</i></span></button>').join('')+'</div>';
  if(EX.news.length)h+='<h2>📰 '+esc(L.news)+'</h2><div class="card">'+EX.news.map(n=>'<button class="ni" data-p="'+esc(n.path)+'"><span style="display:flex">'+crest(n.hl,'')+crest(n.al,'')+'</span><span><b>'+esc(n.title)+'</b><small>'+esc(n.league)+'</small></span></button>').join('')+
    '</div><button class="btn g" data-p="'+esc(EX.news_path)+'">'+esc(L.see_all)+' ›</button>';
  if(EX.transfers.length)h+='<h2>🔄 '+esc(L.transfers)+'</h2><div class="card">'+EX.transfers.map(n=>'<button class="ni" data-p="'+esc(n.path)+'"><span style="display:flex">'+crest(n.fl,n.from)+crest(n.tl,n.to)+'</span><span><b>'+esc(n.player||n.title)+'</b><small>'+esc((n.from||'—')+' → '+(n.to||'—'))+(n.fee?' · '+esc(n.fee):'')+'</small></span></button>').join('')+
    '</div><button class="btn g" data-p="'+esc(EX.transfers_path)+'">'+esc(L.see_all)+' ›</button>';
  v.innerHTML=h;v.querySelectorAll('[data-p]').forEach(b=>b.onclick=()=>{beacon('explore');openSite(b.dataset.p)})}
/* ---------- quiz ---------- */
async function quiz(){const v=$('#view');v.innerHTML='<p class="muted center">'+esc(L.loading)+'</p>';let r=null;
  try{r=await api('/api/tg/quiz?lang='+apiLang)}catch(e){v.innerHTML='<p class="err center">'+esc(L.error)+'</p>';return}
  if(TAB!=='quiz')return;
  v.innerHTML='<button class="card hlpromo" id="hlpromo"><span style="font-size:30px">🎮</span><span><b>'+esc(HG.title)+'</b><br><small class="muted">'+esc(HG.sub)+'</small></span><span class="go">▶</span></button><div class="sitequiz">'+r.html+'</div>';
  $('#hlpromo').onclick=hlGame;
  v.querySelectorAll('script').forEach(o=>{const n=document.createElement('script');n.textContent=o.textContent;o.replaceWith(n)});
  const play=$('#qzPlay');if(play)new MutationObserver(()=>{if(play.hidden)loadMe()}).observe(play,{attributes:true,attributeFilter:['hidden']});
  beacon('quiz')}
/* ---------- ranking ---------- */
async function rank(){const v=$('#view');v.innerHTML='<p class="muted center">'+esc(L.loading)+'</p>';let r=null;
  try{r=await api('/api/community/fan-rank/week')}catch(e){}
  const rows=(r&&r.rankings)||[],nm=x=>x.is_me?L.you:(x.name||L.anon),av=(x,cls)=>'<span class="av'+(cls||'')+'">'+(x.avatar&&/^https?:|^\\//.test(x.avatar)?'<img src="'+esc(x.avatar)+'" alt="">':esc((nm(x)[0]||'?').toUpperCase()))+'</span>';
  const top=rows.slice(0,3),rest=rows.filter(x=>x.position>3&&(x.position<=20||x.is_me));
  let h='<section class="hero2"><div class="h2t">🏆 '+esc(L.week)+'</div><div class="prize" style="margin:6px 0 0">'+esc(L.prize)+'</div>';
  if(top.length){h+='<div class="podium">'+[1,0,2].filter(i=>top[i]).map(i=>{const x=top[i];return '<div class="pd p'+(i+1)+(x.is_me?' me':'')+'">'+av(x,' big')+'<b>'+esc(nm(x))+'</b><span>'+x.points+' '+esc(L.pts)+'</span><i>'+['🥇','🥈','🥉'][i]+'</i></div>'}).join('')+'</div>'}
  else h+='<p class="muted center" style="margin:18px 0 6px">—</p>';
  h+='</section>';
  if(rest.length)h+='<div class="card">'+rest.map(x=>'<div class="row'+(x.is_me?' me':'')+'"><span class="n">'+x.position+'</span>'+av(x)+'<span>'+esc(nm(x))+'</span><span class="p">'+x.points+' '+esc(L.pts)+'</span></div>').join('')+'</div>';
  const FG=FYT[lang]||FYT.en;
  v.innerHTML=FYPROMO[lang]+h+'<section class="card" id="potw" hidden></section><div id="lgs"></div>';leaguesBox();
  $('#fypromo').onclick=()=>fantasyOpen();
  Y90POTW($('#potw'),PWT[lang]||PWT.en,{api:(u,b)=>api(u,b?{method:'POST',body:JSON.stringify(b)}:{}),signedIn:()=>!!TOK,login:()=>{},awards:()=>openSite(SITEP+'/awards'),onEvent:k=>beacon(k)})}
/* ---------- live discussion: a peek here, the real conversation on the website ---------- */
const SITEP=apiLang==='en'?'':'/lang/'+apiLang;
async function roomPeek(m){const box=$('#room');if(!box)return;let msgs=null,act=null;
  try{msgs=await api('/api/community/discussion/'+encodeURIComponent(m.id)+'/'+apiLang)}catch(e){return}
  try{act=(await api('/api/tg/room/'+encodeURIComponent(m.id)+'?lang='+apiLang)).active}catch(e){}
  if(!$('#room'))return;const last=(msgs||[]).filter(x=>!x.pending).slice(-3);
  box.innerHTML='<div style="display:flex;justify-content:space-between;align-items:center;font-weight:800"><span>'+esc(L.discussion)+'</span>'+
    (act?'<span class="muted" style="font-size:12.5px">🟢 '+act+'</span>':'')+'</div>'+
    (last.length?last.map(x=>'<div style="margin-top:8px;font-size:13.5px"><b><bdi>'+esc(x.username||G.fan)+'</bdi>'+(x.vip?' ⭐':'')+'</b> <span class="muted">·</span> <bdi>'+esc(String(x.body||'').slice(0,140))+'</bdi></div>').join(''):'<p class="muted" style="font-size:13px;margin:8px 0 0">—</p>');
  box.hidden=false}
/* ---------- Higher or Lower: played here, the ranking lives on the website ---------- */
const HG=HLT[lang]||HLT.en;
function hlGame(){beacon('hl');const s=sheetOpen('<div id="hlg"></div><button class="btn g" id="x">'+esc(G.back)+'</button>');$('#x').onclick=()=>{closeSheet();loadMe()};
  Y90HL($('#hlg'),HG,{api:(u,b)=>api(u,b?{method:'POST',body:JSON.stringify(b)}:{}),signedIn:()=>!!TOK,login:()=>{},ranking:()=>openSite(SITEP+'/higher-lower'),onEvent:k=>beacon(k)}).start()}
/* ---------- friends leagues ---------- */
const gerr=e=>{const k=String(e&&e.message||'');return G[k.startsWith('too_many')?'too_many':k]||G.error};
function fantasyOpen(){beacon('fantasy');const FG=FYT[lang]||FYT.en;const s=sheetOpen('<div id="fyw"></div><button class="btn g" id="x">'+esc(G.back)+'</button>');$('#x').onclick=()=>{closeSheet();if(TAB==='rank')rank()};
  Y90Fantasy($('#fyw'),FG,{api:(u,b)=>api(u,b?{method:'POST',body:JSON.stringify(b)}:{}),signedIn:()=>!!TOK,login:()=>{},premium:()=>{beacon('fantasy_premium');openSite('/#premium')},
    share:(url,text)=>{const u='https://t.me/share/url?url='+encodeURIComponent(url)+'&text='+encodeURIComponent(text);try{tg.openTelegramLink(u)}catch(e){location.href=u}},
    sitePath:p=>{closeSheet();show('rank')},leagues:async()=>{try{return (await api('/api/leagues')).leagues||[]}catch(e){return []}},
    origin:O,prefix:SITEP,lang:apiLang,onEvent:k=>beacon(k)})}
function lgName(x){return x.is_me?G.you:(x.name||(G.fan+' #'+x.tag))}
async function leaguesBox(){const box=$('#lgs');if(!box)return;let r=null;try{r=await api('/api/leagues')}catch(e){}
  const rows=(r&&r.leagues)||[];
  box.innerHTML='<section class="card"><div style="font-weight:900;font-size:17px">👥 '+esc(G.title)+'</div><p class="muted" style="margin:4px 0 10px;font-size:13px">'+esc(G.sub)+'</p>'+
    (rows.length?'<div class="lgl">'+rows.map(x=>'<button class="lgc" data-lg="'+esc(x.code)+'"><span class="lgi">'+esc((x.name||'?').trim()[0].toUpperCase())+'</span>'+
      '<span class="lgt"><b>'+esc(x.name)+'</b><small>👥 '+esc(f(G.members,{n:x.members}))+' · '+(x.position?'#'+x.position:'—')+' · '+x.points+' '+esc(G.pts)+'</small></span>'+
      '<span class="lgo">'+esc(G.open_league)+'</span></button>').join('')+'</div>'
      :'<p class="muted center" style="font-size:13px">'+esc(G.empty)+'</p>')+
    (r&&r.can_create===false?'<p class="muted" style="font-size:13px;margin:12px 0 0">'+esc(r.can_join===false?G.premium_join:G.premium_required)+'</p><button class="btn" id="lgp" style="background:#f2c14e;color:#1a1406">'+esc(G.go_premium)+'</button>'
      :'<input id="lgn" maxlength="30" placeholder="'+esc(G.name_ph)+'" style="margin-top:10px"><label class="ck"><input type="checkbox" id="lgpub"><span><b>'+esc(G.public)+'</b> · '+esc(G.public_hint)+'</span></label><button class="btn" id="lgc">'+esc(G.create)+'</button><p class="err" id="lge"></p>')+'</section>'+
    '<section class="card"><div style="font-weight:900">🔎 '+esc(G.discover)+'</div><div style="display:flex;gap:8px;align-items:center;margin-top:8px"><input id="lgcode" maxlength="8" placeholder="'+esc(G.code_ph)+'" style="text-transform:uppercase;margin:0" dir="ltr"><button class="btn" id="lgj" style="width:auto;margin:0;padding:12px 16px;white-space:nowrap">'+esc(G.join_code)+'</button></div><div id="lgpl"></div></section><section class="card" id="lgrk" hidden></section>';
  api('/api/leagues/ranking').then(r=>{const l=(r&&r.leagues)||[];if(!l.length||!$('#lgrk'))return;$('#lgrk').hidden=false;
    $('#lgrk').innerHTML='<div style="font-weight:900">🏅 '+esc(G.ranking)+'</div><p class="muted" style="font-size:12px;margin:2px 0 6px">'+esc(G.ranking_hint)+'</p>'+
      l.map(x=>'<button class="row'+(x.member?' me':'')+'" style="width:100%;background:none;border-left:0;border-right:0;border-top:0;font:inherit;color:inherit;text-align:start" data-rk="'+esc(x.code)+'"><span class="n">'+x.position+'</span><span><b>'+esc(x.name)+'</b><br><small class="muted">'+esc(f(G.members,{n:x.members}))+' · '+x.points+' '+esc(G.pts)+'</small></span><span class="p">'+x.avg+' <small class="muted">'+esc(G.avg)+'</small></span></button>').join('');
    $('#lgrk').querySelectorAll('[data-rk]').forEach(b=>b.onclick=()=>inviteSheet(b.dataset.rk))}).catch(()=>{});
  $('#lgj').onclick=()=>{const c=String($('#lgcode').value||'').trim().toUpperCase();if(/^[A-Z0-9]{8}$/.test(c))inviteSheet(c);else $('#lgcode').focus()};
  api('/api/leagues/public').then(p=>{const l=(p&&p.leagues)||[];$('#lgpl').innerHTML=l.length?'<div class="lgl" style="margin-top:10px">'+l.map(x=>'<button class="lgc" data-pl="'+esc(x.code)+'"><span class="lgi pub">'+esc((x.name||'?').trim()[0].toUpperCase())+'</span><span class="lgt"><b>'+esc(x.name)+'</b><small>👥 '+esc(f(G.members,{n:x.members}))+' · '+esc(G.public)+'</small></span><span class="lgo'+(x.member?'':' j')+'">'+esc(x.member?G.open_league:G.join)+'</span></button>').join('')+'</div>':'<p class="muted" style="font-size:13px">'+esc(G.none_public)+'</p>';
    $('#lgpl').querySelectorAll('[data-pl]').forEach(b=>b.onclick=()=>openLeague(b.dataset.pl))}).catch(()=>{});
  box.querySelectorAll('[data-lg]').forEach(b=>b.onclick=()=>openLeague(b.dataset.lg));
  if($('#lgp')){$('#lgp').onclick=()=>{beacon('league_premium');openSite('/#premium')};return}
  $('#lgc').onclick=async()=>{$('#lgc').disabled=true;$('#lge').textContent='';
    try{const r=await api('/api/leagues',{method:'POST',body:JSON.stringify({name:$('#lgn').value,public:$('#lgpub').checked})});haptic('success');beacon('league_new');openLeague(r.code)}
    catch(e){if(e.message==='premium_required'||e.message==='premium_join')return leaguesBox();$('#lge').textContent=gerr(e);$('#lgc').disabled=false}}}
function sheetOpen(html){const s=$('#sheet');s.classList.add('on');document.body.style.overflow='hidden';try{tg.BackButton.show();tg.BackButton.onClick(closeSheet)}catch(e){}s.innerHTML=html;return s}
let LGPOLL=null;
const lgLink=t=>esc(t).replace(/(?:https?:[/][/])?(?:www[.])?yalla90[.]app([/][^\\s<&]*)?/gi,(m,p)=>'<a href="#" data-site="'+(p||'/')+'" style="color:var(--acc2);font-weight:700">yalla90.app'+(p||'')+'</a>');
async function openLeague(code,tab){const s=sheetOpen('<p class="muted center">'+esc(L.loading)+'</p>');let d=null;clearInterval(LGPOLL);
  try{d=await api('/api/leagues/'+encodeURIComponent(code))}catch(e){s.innerHTML='<p class="err center">'+esc(gerr(e))+'</p><button class="btn g" id="x">'+esc(G.back)+'</button>';$('#x').onclick=closeSheet;return}
  if(!d.member)return inviteSheet(code,d);
  const T5=[['table','🏆',G.t_table],['chat','💬',G.t_chat],['predict','🎯',G.t_predict],['results','⚽',G.t_results],['vote','⭐',G.t_vote],['fantasy','🛡',(FYT[lang]||FYT.en).league_tab]];
  s.innerHTML='<div class="big" style="font-size:22px">👥 '+esc(d.name)+'</div><p class="muted" style="margin:2px 0 10px">'+esc(f(G.members,{n:d.members}))+' · '+esc(d.public?G.public:G.private)+'</p>'+
    '<div class="lgtabs">'+T5.map(([k,i,t])=>'<button data-lt="'+k+'">'+i+'<span>'+esc(t)+'</span></button>').join('')+'</div><div id="lgpanel"></div><button class="btn g" id="x">'+esc(G.back)+'</button>';
  $('#x').onclick=()=>{clearInterval(LGPOLL);closeSheet();if(TAB==='rank')rank()};
  const show=k=>{clearInterval(LGPOLL);s.querySelectorAll('[data-lt]').forEach(b=>b.setAttribute('aria-current',b.dataset.lt===k?'page':'false'));beacon('league_'+k);
    ({table:lgTable,chat:lgChat,predict:lgPredict,results:lgResults,vote:lgVote,fantasy:lgFantasy})[k](code,d,$('#lgpanel'))};
  s.querySelectorAll('[data-lt]').forEach(b=>b.onclick=()=>show(b.dataset.lt));show(tab||'table')}
function lgTable(code,d,box){const link=(d.links&&(d.links.telegram||d.links.web))||'',text=f(G.invite_text,{name:d.name});
  box.innerHTML='<div class="card">'+d.table.map(x=>'<div class="row'+(x.is_me?' me':'')+'"><span class="n">'+x.position+'</span><span>'+esc(lgName(x))+(x.owner?' <small class="muted">· '+esc(G.owner)+'</small>':'')+'</span><span class="p">'+x.points+' '+esc(G.pts)+'</span></div>').join('')+
    '<p class="muted" style="font-size:12px;margin:10px 0 0">'+esc(G.since)+'</p></div>'+
    '<button class="btn" id="lsh">📨 '+esc(G.share_tg)+'</button><button class="btn g" id="lcp">'+esc(G.copy)+'</button>'+
    (d.owner?'<button class="btn g" id="lpub">'+esc(d.public?G.make_private:G.make_public)+'</button>':'')+'<button class="btn g" id="llv" style="color:#c0392b">'+esc(d.owner?G.delete:G.leave)+'</button>';
  $('#lsh').onclick=()=>{beacon('league_share');const u='https://t.me/share/url?url='+encodeURIComponent(link)+'&text='+encodeURIComponent(text);try{tg.openTelegramLink(u)}catch(e){location.href=u}};
  $('#lcp').onclick=async()=>{try{await navigator.clipboard.writeText(link);$('#lcp').textContent=G.copied;haptic('success')}catch(e){$('#lcp').textContent=link}};
  if($('#lpub'))$('#lpub').onclick=async()=>{try{await api('/api/leagues/'+encodeURIComponent(code)+'/visibility',{method:'POST',body:JSON.stringify({public:!d.public})});openLeague(code)}catch(e){$('#lpub').textContent=gerr(e)}};
  let sure=false;$('#llv').onclick=async()=>{if(!sure){sure=true;$('#llv').textContent=d.owner?G.confirm_delete:G.confirm_leave;return}
    try{await api('/api/leagues/'+encodeURIComponent(code)+'/leave',{method:'POST',body:'{}'});clearInterval(LGPOLL);closeSheet();if(TAB==='rank')rank()}catch(e){$('#llv').textContent=gerr(e)}}}
async function lgFantasy(code,d,box,lg){lg=lg||'39';const FG=FYT[lang]||FYT.en;box.innerHTML='<p class="muted center">'+esc(L.loading)+'</p>';let r=null;
  try{r=await api('/api/leagues/'+encodeURIComponent(code)+'/fantasy?league='+lg)}catch(e){}
  const rows=(r&&r.rows)||[],LS=[['39','Premier League'],['140','La Liga'],['135','Serie A'],['78','Bundesliga'],['61','Ligue 1']];
  box.innerHTML='<div class="fy-pills">'+LS.map(x=>'<button class="fy-pill" data-fl="'+x[0]+'" aria-pressed="'+(x[0]===lg)+'">'+esc(x[1])+'</button>').join('')+'</div><div class="card">'+
    (rows.length?rows.map(x=>'<div class="row'+(x.is_me?' me':'')+'" data-ft="'+x.id+'" style="cursor:pointer"><span class="n">'+x.position+'</span><span><b>'+esc(x.name)+'</b><br><small class="muted">'+esc(x.manager||FG.manager)+'</small></span><span class="p">'+x.total+' '+esc(FG.pts)+'</span></div>').join(''):'<p class="muted center">'+esc(FG.league_none)+'</p>')+'</div>'+
    '<button class="btn" id="fygo2">🛡 '+esc(FG.home_cta)+'</button>';
  box.querySelectorAll('[data-fl]').forEach(b=>b.onclick=()=>lgFantasy(code,d,box,b.dataset.fl));
  box.querySelectorAll('[data-ft]').forEach(b=>b.onclick=()=>openSite(SITEP+'/fantasy/t/'+b.dataset.ft));
  $('#fygo2').onclick=()=>fantasyOpen()}
function lgChat(code,d,box){box.innerHTML='<div id="lgwa"></div>';
  Y90LGChat($('#lgwa'),G,{api:(u,b)=>api(u,b?{method:'POST',body:JSON.stringify(b)}:{}),code:encodeURIComponent(code),owner:d.owner,
    openPath:p=>openSite(p),openMatch:fx=>openSite(SITEP+'/match/'+fx+'#fan-matches-picks'),onEvent:k=>beacon(k)})}
async function lgPredict(code,d,box){box.innerHTML='<p class="muted center">'+esc(L.loading)+'</p>';let r=null;
  try{r=await api('/api/tg/today?lang='+apiLang)}catch(e){}
  const ms=((r&&r.matches)||[]).filter(m=>!m.st||m.st==='NS'||m.st==='TBD').slice(0,25);
  box.innerHTML='<p class="muted" style="font-size:13px;margin:0 0 8px">'+esc(G.predict_hint)+'</p>'+(ms.length?'<div class="card" style="padding:4px 8px">'+ms.map(row).join('')+'</div>':'<p class="muted center">'+esc(G.no_matches)+'</p>');
  box.querySelectorAll('[data-m]').forEach(b=>b.onclick=()=>openMatch(ms.find(m=>m.id===b.dataset.m)))}
async function lgResults(code,d,box){box.innerHTML='<p class="muted center">'+esc(L.loading)+'</p>';let r=null;
  try{r=await api('/api/leagues/results?lang='+apiLang)}catch(e){}
  const ms=(r&&r.matches)||[];
  box.innerHTML=ms.length?'<div class="card" style="padding:4px 8px">'+ms.map(m=>'<button class="m" data-r="'+esc(m.id)+'"><span class="lg">'+esc(m.league)+' · '+dayname(m.kickoff)+'</span><span class="t">'+crest(m.hl,m.home)+'<span>'+esc(m.home)+'</span></span><span class="mid"><b>'+m.hg+'–'+m.ag+'</b></span><span class="t a">'+crest(m.al,m.away)+'<span>'+esc(m.away)+'</span></span></button>').join('')+'</div>'
    :'<p class="muted center">'+esc(G.no_matches)+'</p>';
  box.querySelectorAll('[data-r]').forEach(b=>b.onclick=()=>openSite(SITEP+'/match/'+b.dataset.r))}
async function lgVote(code,d,box){box.innerHTML='<section class="card" id="lgpw"></section><section class="card" id="lgpt" hidden></section>';
  const PW=PWT[lang]||PWT.en,url='/api/leagues/'+encodeURIComponent(code)+'/vote';
  const tally=st=>{const t=$('#lgpt');if(!t||!st||!st.mine||!st.candidates)return;t.hidden=false;
    t.innerHTML='<div style="font-weight:900">👥 '+esc(G.league_votes)+'</div>'+st.candidates.map(p=>'<div class="row"><span><bdi>'+esc(p.name)+'</bdi></span><span class="p">'+(p.league_pct||0)+'%</span></div>').join('')+'<p class="muted" style="font-size:12px;margin:6px 0 0">'+esc(f(PW.votes,{n:st.league_total||0}))+'</p>'};
  const lapi=async(u,b)=>{if(b){await api('/api/potw',{method:'POST',body:JSON.stringify(b)});beacon('potw_vote')}const st=await api(url);tally(st);return st};
  Y90POTW($('#lgpw'),PW,{api:lapi,signedIn:()=>!!TOK,login:()=>{},awards:()=>openSite(SITEP+'/awards')})}
async function inviteSheet(code,d){const s=sheetOpen('<p class="muted center">'+esc(L.loading)+'</p>');
  if(!d){try{d=await api('/api/leagues/'+encodeURIComponent(code))}catch(e){s.innerHTML='<p class="err center">'+esc(gerr(e))+'</p><button class="btn g" id="x">'+esc(G.back)+'</button>';$('#x').onclick=closeSheet;return}}
  if(d.member)return openLeague(code);
  s.innerHTML='<div style="padding-top:10vh" class="center"><div style="font-size:44px">👥</div><p class="muted">'+esc(G.invited)+'</p><div class="big" style="font-size:24px">'+esc(d.name)+'</div><p class="muted">'+esc(f(G.members,{n:d.members}))+'</p>'+
    '<p style="font-size:13.5px">'+esc(G.sub)+'</p>'+(d.full?'<p class="err">'+esc(G.full)+'</p>':'<button class="btn" id="lj">'+esc(G.join)+'</button>')+'<p class="err" id="lje"></p><button class="btn g" id="x">'+esc(G.back)+'</button></div>';
  $('#x').onclick=closeSheet;
  if($('#lj'))$('#lj').onclick=async()=>{$('#lj').disabled=true;try{await api('/api/leagues/'+encodeURIComponent(code)+'/join',{method:'POST',body:'{}'});haptic('success');beacon('league_join');openLeague(code)}
    catch(e){$('#lje').textContent=gerr(e);$('#lj').disabled=false;if(e.message==='premium_join'){$('#lj').textContent=G.go_premium;$('#lj').style.background='#f2c14e';$('#lj').onclick=()=>{beacon('league_premium');openSite('/#premium')}}}}}
/* ---------- profile ---------- */
function profile(){const v=$('#view');const q=(ME&&ME.quiz)||{};const name=(user&&(user.first_name||user.username))||'YALLA90';
  v.innerHTML='<section class="hero2 center"><span class="av big halo">'+(user&&user.photo_url?'<img src="'+esc(user.photo_url)+'" alt="">':esc(name[0]))+'</span><div class="h2t" style="margin-top:12px">'+esc(name)+'</div>'+
    (q.level_title?'<div class="muted" style="font-size:13px">'+esc(L.level)+' '+(q.level??'')+' · '+esc(q.level_title)+'</div>':'')+
    '<button class="muted" id="pflg" style="font-size:13px;background:none;border:0;color:inherit;font:inherit;cursor:pointer" hidden></button>'+
    '<div class="kv" style="margin-top:14px"><div><b>'+(q.xp??'—')+'</b><small>'+esc(L.xp)+'</small></div><div><b>🔥 '+(q.streak??0)+'</b><small>'+esc(L.streak)+'</small></div><div><b>'+(q.rank?'#'+q.rank:'—')+'</b><small>'+esc(L.rank_q)+'</small></div></div></section>'+
    (window.Y90_FREE?'':'<section class="prem"><div style="font-weight:900;font-size:18px">⭐ Premium</div><p style="margin:4px 0 0;opacity:.85">'+esc(ME&&ME.premium?f(L.premium_on,{d:String(ME.until||'').slice(0,10)}):L.premium_off)+'</p><button class="btn" id="pr" style="background:#0a0d0b;color:var(--gold)">'+esc(L.premium)+'</button></section>')+
    '<div class="card" style="display:flex;align-items:center;gap:12px"><div style="flex:1"><b>'+esc(L.notif)+'</b><div class="muted" style="font-size:13px">'+esc(L.notif_sub)+'</div></div>'+
    '<button class="btn'+(ME&&ME.notify?' g':'')+'" id="nt" style="width:auto;margin:0;padding:10px 14px;font-size:14px">'+esc(ME&&ME.notify?L.notif_done:L.notif_on)+'</button></div>'+
    '<button class="btn g" id="st">'+esc(L.site)+'</button><button class="btn g" id="ch">'+esc(L.channel)+'</button>';
  $('#nt').onclick=()=>{const on=!(ME&&ME.notify);const save=async ok=>{if(!ok)return;try{await api('/api/tg/notify',{method:'POST',body:JSON.stringify({on})});haptic('success');await loadMe();profile()}catch(e){haptic('error')}};
    if(on){try{tg.requestWriteAccess(save)}catch(e){save(true)}}else save(true)};
  if($('#pr'))$('#pr').onclick=()=>{beacon('premium');openSite('/#premium')};$('#st').onclick=()=>openSite('/');
  api('/api/leagues').then(r=>{const n=((r&&r.leagues)||[]).length,b=$('#pflg');if(!b)return;b.textContent='👥 '+f(G.member_of,{n:n});b.hidden=false;b.onclick=()=>show('rank')}).catch(()=>{});
  $('#ch').onclick=()=>{beacon('channel');try{tg.openTelegramLink('https://t.me/YALLA90Global')}catch(e){}}}
start();
</script></body></html>""".replace("__T__", json.dumps(T, ensure_ascii=False)).replace("__LG__", json.dumps(LG, ensure_ascii=False)).replace("__HLT__", json.dumps(hl_page.COPY, ensure_ascii=False)).replace("/*__HLCSS__*/", hl_page.CSS).replace("/*__HLJS__*/", hl_page.JS + potw.JS + league_chat.JS + fantasy_page.JS).replace("__PWT__", json.dumps(potw.COPY, ensure_ascii=False)).replace("/*__PWCSS__*/", potw.CSS + league_chat.CSS + fantasy_page.CSS + fantasy_page.PROMO_CSS + "[dir=rtl] .fyp{--fy-dir:-1}").replace("__FYT__", json.dumps({k: fantasy_page.strings(k) for k in fantasy_page.COPY}, ensure_ascii=False)).replace("__FYPROMO__", json.dumps({k: fantasy_page.promo(fantasy_page.strings(k), "button", 'type="button" id="fypromo"') for k in fantasy_page.COPY}, ensure_ascii=False))
