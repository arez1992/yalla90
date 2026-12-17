"""YALLA90 Fantasy: one widget shared by the website (/fantasy) and the Telegram Mini App, so both look the same."""
import json
from pathlib import Path

COPY = json.loads((Path(__file__).parent / "langpacks" / "fantasy.json").read_text(encoding="utf-8"))


def strings(lang):
    lang = "ku" if lang == "ckb" else lang
    return {**COPY["en"], **(COPY.get(lang) or {})}


CSS = """
.fy,.fy-ov{--fy-ink:#0e1310;--fy-dark:#111512;--fy-dark2:#1a211b;--fy-lime:#c6ff3d;--fy-line:#ffffff14;--fy-mute:#ffffff99}
.fy{max-width:640px;margin:0 auto;color:inherit;font-variant-numeric:tabular-nums}
.fy *,.fy-ov *{box-sizing:border-box}.fy button,.fy-ov button{font:inherit;cursor:pointer}
.fy-card{background:var(--sf,#fff);border:1px solid var(--line,#0000001a);border-radius:22px;padding:16px;margin:12px 0;box-shadow:0 4px 18px #0000000a}
.fy-dark{background:radial-gradient(120% 90% at 100% 0,#2b3d16 0,var(--fy-dark,#111512) 58%);color:#fff;border:0;border-radius:26px;padding:18px 16px;margin:12px 0;position:relative;overflow:hidden}
.fy-dark:before{content:"";position:absolute;right:-70px;top:-70px;width:220px;height:220px;border-radius:50%;border:30px solid #c6ff3d10}
.fy-dark>*{position:relative}
.fy-brand{display:flex;align-items:center;justify-content:space-between;gap:10px}
.fy-brand b{color:var(--fy-lime,#c6ff3d);font-weight:900;font-size:20px;letter-spacing:.02em}.fy-brand small{display:block;color:var(--fy-mute);font-weight:700;font-size:12.5px;margin-top:2px}
.fy-brand svg{width:26px;height:26px;color:var(--fy-lime,#c6ff3d);flex:none}
.fy-sub{color:var(--fy-mute);font-size:14px;line-height:1.45;margin:8px 0 0}
.fy-tiles{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin-top:14px}.fy-tiles.t3{grid-template-columns:repeat(3,1fr)}
.fy-tile{background:#ffffff0d;border:1px solid var(--fy-line);border-radius:16px;padding:10px 6px;text-align:center;min-width:0}
.fy-tile span{display:block;font-size:11px;color:var(--fy-mute);font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.fy-tile b{display:block;font-size:20px;font-weight:900;color:var(--fy-lime,#c6ff3d);margin-top:2px;white-space:nowrap}
.fy-dl{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:4px 8px;margin-top:12px;padding:10px 12px;border-radius:14px;background:#00000040;font-size:13px;color:#ffffffd0}
.fy-dl b{color:#fff;white-space:nowrap}.fy-dl span{white-space:nowrap}
.fy-btn{display:block;width:100%;margin-top:10px;padding:13px;border-radius:16px;border:0;background:var(--fy-lime,#c6ff3d);color:var(--fy-ink,#0e1310);font-weight:900;font-size:15px;text-align:center;text-decoration:none}
.fy-btn.g{background:transparent;color:inherit;border:1px solid var(--line,#0000001f)}.fy-dark .fy-btn.g{border-color:#ffffff33;color:#fff}
.fy-btn.gold{background:linear-gradient(135deg,#ffd76a,#f2b33d);color:#1a1406}.fy-btn:disabled{opacity:.45;cursor:default}
.fy-row2{display:flex;gap:8px}.fy-row2>*{flex:1}
.fy-in{width:100%;padding:13px 14px;border-radius:14px;border:1px solid var(--line,#0000001f);background:var(--sf2,#f2f4f3);color:inherit;font:inherit}
.fy-h{font-weight:900;font-size:17px;margin:0 0 4px;display:flex;align-items:center;gap:8px}.fy-note{color:var(--mute,#667);font-size:13px;line-height:1.45;margin:6px 0 0}
.fy-lgs{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:10px;margin-top:12px}
.fy-lg{display:flex;flex-direction:column;align-items:flex-start;gap:4px;padding:12px;border-radius:18px;border:2px solid var(--line,#0000001a);background:var(--sf2,#f6faf7);color:inherit;text-align:start}
.fy-lg[aria-pressed=true]{border-color:#8fdc3f;background:#c6ff3d26}.fy-lg b{font-size:15px}.fy-lg small{color:var(--mute,#667);font-size:12px}
.fy-lg i{font-style:normal;width:34px;height:34px;border-radius:11px;display:grid;place-items:center;font-weight:900;color:var(--fy-lime,#c6ff3d);background:linear-gradient(135deg,#16241b,#2b4a17);font-size:13px}
.fy-pills{display:flex;gap:8px;overflow-x:auto;padding:2px;margin:10px 0;scrollbar-width:none}.fy-pills::-webkit-scrollbar{display:none}
.fy-pill{flex:none;padding:9px 14px;border-radius:999px;border:1px solid var(--line,#0000001f);background:var(--sf,#fff);color:inherit;font-weight:800;font-size:13.5px;white-space:nowrap}
.fy-pill[aria-pressed=true]{background:var(--fy-dark,#111512);color:var(--fy-lime,#c6ff3d);border-color:var(--fy-dark,#111512)}
.fy-pill.lock{opacity:.7}
.fy-pitch{position:relative;border-radius:20px;padding:14px 6px 10px;margin-top:12px;overflow:hidden;
 background:repeating-linear-gradient(180deg,#2f6b3b 0 44px,#2a6236 44px 88px);border:2px solid #ffffff22}
.fy-pitch:before{content:"";position:absolute;inset:10px;border:2px solid #ffffff38;border-radius:6px;pointer-events:none}
.fy-pitch:after{content:"";position:absolute;left:50%;top:10px;width:120px;height:46px;transform:translateX(-50%);border:2px solid #ffffff38;border-top:0;pointer-events:none}
.fy-line{display:flex;justify-content:space-evenly;gap:2px;margin:8px 0;position:relative;z-index:1}
.fy-p{width:72px;display:flex;flex-direction:column;align-items:center;gap:3px;background:none;border:0;color:#fff;padding:0;position:relative}
.fy-shirt{position:relative;width:46px;height:44px}.fy-shirt svg{width:46px;height:44px;filter:drop-shadow(0 2px 3px #0005)}
.fy-shirt img{position:absolute;left:50%;top:15px;width:18px;height:18px;transform:translateX(-50%);object-fit:contain}
.fy-av{position:relative;width:50px;height:50px;border-radius:50%;background:linear-gradient(180deg,#eef3ee,#cfd9d1);box-shadow:0 0 0 2.5px #c6ff3d,0 4px 10px #0006;margin:2px 0 1px}
.fy-av.gk{box-shadow:0 0 0 2.5px #ffd76a,0 4px 10px #0006}
.fy-av>img:first-child{width:100%;height:100%;border-radius:50%;object-fit:cover;object-position:top}
.fy-av.nf>img:first-child{opacity:0}
.fy-av .cb{position:absolute;bottom:-4px;inset-inline-end:-6px;width:22px;height:22px;padding:2px;border-radius:50%;background:#fff;object-fit:contain;box-shadow:0 1px 4px #0005}
.fy-p.out .fy-av{filter:grayscale(1);opacity:.55}.fy-p.sel .fy-av{box-shadow:0 0 0 3px #ffd76a,0 0 0 6px #ffd76a55}
.fy-p .cap{z-index:2}.fy-p .lv{z-index:2}
.fy-p.empty .fy-shirt svg{opacity:.35}.fy-p .nm{max-width:72px;padding:2px 5px;border-radius:6px 6px 0 0;background:#0e1310e8;font-size:11px;font-weight:800;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;line-height:1.3}
.fy-p .vl{min-width:46px;padding:1px 5px;border-radius:0 0 6px 6px;background:var(--fy-lime,#c6ff3d);color:var(--fy-ink,#0e1310);font-size:11px;font-weight:900;margin-top:-3px}
.fy-p .cap{position:absolute;top:-2px;inset-inline-end:8px;width:18px;height:18px;border-radius:50%;background:#fff;color:#0e1310;font-size:10.5px;font-weight:900;display:grid;place-items:center;box-shadow:0 1px 3px #0005}
.fy-p .cap.v{background:#ffd76a}.fy-p .lv{position:absolute;top:0;inset-inline-start:10px;width:11px;height:11px;border-radius:50%;background:#ff3b30;box-shadow:0 0 0 2px #fff;animation:fylv 1.2s infinite}
@keyframes fylv{50%{opacity:.35}}.fy-live{display:inline-flex;align-items:center;gap:5px;padding:2px 9px;border-radius:999px;background:#ff3b30;color:#fff;font-size:11.5px;font-weight:900}.fy-p.sel .fy-shirt{outline:3px solid #ffd76a;border-radius:12px}.fy-p.out .fy-shirt{opacity:.45}
.fy-bench{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin-top:10px;padding:10px;border-radius:18px;background:var(--fy-dark2)}
.fy-bench .fy-p .nm{background:#ffffff1a}.fy-benchh{color:#ffffff99;font-size:11.5px;font-weight:800;letter-spacing:.06em;margin:12px 4px 0;text-transform:uppercase}
.fy-money{display:flex;justify-content:space-between;margin-top:10px;font-size:13.5px;color:#ffffffcc}.fy-money b{color:var(--fy-lime,#c6ff3d);font-size:17px}.fy-money b.neg{color:#ff8a80}
.fy-chips{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin-top:12px}
.fy-chip{padding:10px 6px;border-radius:14px;border:1px solid var(--line,#0000001f);background:var(--sf2,#f6faf7);color:inherit;text-align:center}
.fy-chip b{display:block;font-size:13px}.fy-chip small{display:block;font-size:11px;color:var(--mute,#667);margin-top:2px}.fy-chip[aria-pressed=true]{background:var(--fy-dark,#111512);color:var(--fy-lime,#c6ff3d);border-color:var(--fy-dark,#111512)}
.fy-chip:disabled{opacity:.4}
.fy-list .r{display:flex;align-items:center;gap:10px;padding:10px 4px;border-top:1px solid var(--line,#0000001a)}.fy-list .r:first-child{border-top:0}
.fy-list .r.me{background:#c6ff3d26;border-radius:12px}.fy-list .r>b:first-child{width:28px;text-align:center}
.fy-list .r .t{flex:1;min-width:0}.fy-list .r .t b,.fy-list .r .t span{display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.fy-list .r .t span{color:var(--mute,#667);font-size:12px}
.fy-list .r .v{font-weight:900;font-size:16px}
.fy-ph{width:38px;height:38px;border-radius:50%;object-fit:cover;background:#e9eeeb;flex:none;display:grid;place-items:center;font-weight:900;color:#2b3a31}
.fy-ov{position:fixed;inset:0;z-index:9999;background:#000a;display:flex;align-items:flex-end;justify-content:center}
.fy-sheet{width:100%;max-width:640px;max-height:88vh;overflow:auto;background:var(--sf,#fff);color:var(--ink,#111);border-radius:24px 24px 0 0;padding:16px 14px 22px;-webkit-overflow-scrolling:touch}
@media (prefers-color-scheme:dark){.fy-sheet{background:#151a16;color:#eef2ef}}
.fy-sheet .x{float:inline-end;border:0;background:var(--sf2,#eef2ef);color:inherit;width:34px;height:34px;border-radius:50%;font-size:18px}
.fy-flt{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin:10px 0}.fy-flt select{padding:10px;border-radius:12px;border:1px solid var(--line,#0000001f);background:var(--sf2,#f2f4f3);color:inherit;font:inherit}
.fy-pl{display:flex;align-items:center;gap:10px;width:100%;padding:9px 6px;border:0;border-top:1px solid var(--line,#0000001a);background:none;color:inherit;text-align:start}
.fy-pl:disabled{opacity:.4}.fy-pl .t{flex:1;min-width:0}.fy-pl .t b{display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.fy-pl .t small{color:var(--mute,#667);font-size:12px}
.fy-pl .pr{font-weight:900;text-align:end}.fy-pl .pr small{display:block;font-weight:700;color:var(--mute,#667);font-size:11px}
.fy-xp{display:inline-block;padding:1px 6px;border-radius:999px;background:#c6ff3d40;color:#2d5a12;font-size:11px;font-weight:900;margin-inline-start:4px}
.fy-act{display:grid;gap:8px;margin-top:12px}
.fy-msg{min-height:20px;margin-top:8px;font-weight:800;font-size:13.5px;text-align:center}.fy-msg.err{color:#c0392b}.fy-msg.ok{color:#1f7a4c}
.fy-rk{background:radial-gradient(120% 70% at 100% 0,#2b3d16 0,#111512 55%);color:#fff;border-radius:26px;padding:16px;margin:12px 0}
.fy-rkh{display:flex;align-items:center;gap:12px}.fy-rkh b{display:block;font-size:18px;font-weight:900}.fy-rkh small{display:block;color:#ffffff99;font-size:12.5px;font-weight:700;margin-top:2px}
.fy-rkb{width:46px;height:46px;border-radius:14px;flex:none;display:grid;place-items:center;background:linear-gradient(145deg,#d9ff6b,#8fdc3f);color:#0e1310}.fy-rkb svg{width:24px;height:24px}
.fy-rkp{display:grid;grid-template-columns:repeat(4,1fr);gap:6px;margin:14px 0 6px}
.fy-rkp span{display:flex;align-items:center;justify-content:center;gap:3px;padding:8px 2px;min-width:0;border-radius:12px;background:#ffffff0d;border:1px solid #ffffff17}
.fy-rkp i{font-style:normal;font-size:13px}.fy-rkp b{color:#c6ff3d;font-size:12px;letter-spacing:-.02em;font-weight:900;white-space:nowrap}
.fy-rr{display:flex;align-items:flex-start;gap:12px;padding:12px 0;border-top:1px solid #ffffff12}
.fy-rr .n{width:22px;flex:none;color:#ffffff55;font-weight:900;font-size:13px;padding-top:9px;text-align:center}
.fy-rr .ic{width:38px;height:38px;border-radius:12px;flex:none;display:grid;place-items:center;background:#c6ff3d1a;color:#c6ff3d}.fy-rr .ic svg{width:20px;height:20px}
.fy-rr .tx{flex:1;min-width:0}.fy-rr .tx b{display:block;font-size:15px;font-weight:900}.fy-rr .tx small{display:block;color:#ffffffb8;font-size:13px;line-height:1.5;margin-top:2px}
.fy-rules{margin:8px 0 0;padding-inline-start:18px;font-size:13.5px;line-height:1.55;color:var(--mute,#556)}
.fy-totw .fy-p .vl{background:#ffd76a}
.fy-pw{padding:10px}.fy-pitch{background:linear-gradient(180deg,#ffffff0d,transparent 30%,transparent 70%,#0000001f),repeating-linear-gradient(180deg,#2f6b3b 0 48px,#2b633a 48px 96px)!important;box-shadow:inset 0 0 40px #0000003d}
.fy-mk{position:absolute;pointer-events:none;border:2px solid #ffffff38}
.fy-mk.ml{left:10px;right:10px;top:50%;height:0;border-width:2px 0 0}
.fy-mk.mc{left:50%;top:50%;width:84px;height:84px;margin:-42px 0 0 -42px;border-radius:50%}
.fy-mk.mb{left:50%;bottom:10px;width:120px;height:46px;transform:translateX(-50%);border-bottom:0}
.fy-shirt svg path{filter:none}.fy-p .nm{box-shadow:0 2px 6px #0004}.fy-p .vl{box-shadow:0 2px 6px #0003}
.fy-ph2{display:flex;align-items:center;gap:10px;padding:4px 4px 12px;color:#fff}
.fy-ph2 .ic{width:40px;height:40px;border-radius:12px;display:grid;place-items:center;background:linear-gradient(145deg,#ffe28a,#f2b33d);font-size:20px;flex:none}
.fy-ph2>span:nth-child(2){flex:1;min-width:0}.fy-ph2 b{display:block;font-size:16px;font-weight:900}.fy-ph2 small{display:block;color:#ffffff99;font-size:12px;font-weight:700}
.fy-ph2 em{font-style:normal;font-weight:900;font-size:24px;color:#ffd76a;text-align:end;line-height:1}.fy-ph2 em small{color:#ffffff80;font-size:10.5px;text-transform:uppercase}
.fy-ins{background:var(--sf,#fff);border:1px solid var(--line,#0000001a);border-radius:22px;padding:14px;margin:12px 0;box-shadow:0 4px 18px #0000000a}
.fy-insh{display:flex;align-items:baseline;justify-content:space-between;gap:8px;margin-bottom:10px}.fy-insh b{font-size:17px;font-weight:900}.fy-insh small{color:var(--mute,#667);font-weight:700;font-size:12.5px}
.fy-seg{display:grid;grid-template-columns:1fr 1fr;gap:6px;margin-bottom:8px}
.fy-seg button{padding:9px 6px;border-radius:12px;border:1px solid var(--line,#0000001a);background:var(--sf2,#f4f6f5);color:inherit;font-weight:800;font-size:12.5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.fy-seg button[aria-pressed=true]{background:#111512;color:#c6ff3d;border-color:#111512}
.fy-insr{display:flex;align-items:center;gap:10px;width:100%;padding:10px 4px;border:0;border-top:1px solid var(--line,#0000001a);background:none;color:inherit;text-align:start}
.fy-insr:first-child{border-top:0}.fy-insr .rk{width:26px;height:26px;border-radius:8px;display:grid;place-items:center;font-weight:900;font-size:12.5px;background:var(--sf2,#eef2ef);flex:none}
.fy-insr .rk.r1{background:#ffd76a;color:#3b2d05}.fy-insr .rk.r2{background:#e3e7ea}.fy-insr .rk.r3{background:#f0c9a5}
.fy-insr .t{flex:1;min-width:0}.fy-insr .t b{display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.fy-insr .t small{color:var(--mute,#667);font-size:12px}
.fy-insr .v{padding:4px 10px;border-radius:999px;background:#111512;color:#c6ff3d;font-weight:900;font-size:13px}
.fy-insx{text-align:center;padding:18px 10px 8px}.fy-insx span{display:inline-grid;place-items:center;width:52px;height:52px;border-radius:16px;background:var(--sf2,#eef2ef);font-size:24px}
.fy-insx p{margin:10px auto 0;max-width:300px;color:var(--mute,#667);font-size:13.5px;line-height:1.5}
.fy-pl2{display:flex;align-items:center;gap:12px;padding:14px;border-radius:20px;margin:12px 0;background:linear-gradient(135deg,#2a2208,#16130a);color:#fff;border:1px solid #f2c14e55}
.fy-pl2 .cr{width:42px;height:42px;border-radius:13px;display:grid;place-items:center;background:linear-gradient(145deg,#ffe28a,#f2b33d);font-size:20px;flex:none}
.fy-pl2 .tx{flex:1;min-width:0}.fy-pl2 b{display:block;color:#ffd76a;font-size:14.5px}.fy-pl2 small{display:block;color:#ffffffb8;font-size:12px;line-height:1.45;margin-top:2px}
.fy-pl2 button{flex:none;padding:10px 12px;border-radius:12px;border:0;background:linear-gradient(135deg,#ffd76a,#f2b33d);color:#1a1406;font-weight:900;font-size:12.5px}
.fy-hist{display:flex;gap:6px;overflow-x:auto;margin-top:10px}.fy-hist div{flex:none;min-width:58px;text-align:center;padding:8px 6px;border-radius:12px;background:#ffffff0d;border:1px solid var(--fy-line)}
.fy-hist span{display:block;font-size:10.5px;color:var(--fy-mute);font-weight:800}.fy-hist b{color:#fff}
.fy-share{display:flex;gap:8px;margin-top:12px}.fy-share button{flex:1;margin:0;padding:10px 8px;font-size:13.5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.fy-empty{text-align:center;color:var(--mute,#667);padding:14px 0}
.fy-lock{display:flex;align-items:center;gap:10px;padding:12px;border-radius:16px;background:linear-gradient(135deg,#fff6da,#ffefc2);color:#3b2d05;font-size:13.5px;font-weight:700;margin-top:10px}
"""

# Y90Fantasy(root, G, o): o = {api(path, body?), signedIn(), login(), premium(), share(url,text), sitePath(path), leagues(), onEvent(k), origin, prefix}
JS = r"""window.Y90Fantasy=function(root,G,o){
const esc=s=>String(s==null?'':s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const f=(s,v)=>String(s||'').replace(/[{](\w+)[}]/g,(m,k)=>v[k]??m);
const ev=k=>{try{o.onEvent&&o.onEvent(k)}catch(e){}};
const m1=t=>(t/10).toFixed(1)+'M';
const lang=document.documentElement.lang||'en';
const POS=['G','D','M','F'],PN={G:G.gk,D:G.def,M:G.mid,F:G.fwd},NEED={G:2,D:5,M:5,F:3};
const TROPHY='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M8 21h8M12 17v4M7 4h10v5a5 5 0 0 1-10 0V4z"/><path d="M17 5h3v2a3 3 0 0 1-3 3M7 5H4v2a3 3 0 0 0 3 3"/></svg>';
const SHIRT=c=>'<svg viewBox="0 0 46 44"><path d="M15 3 4 9l4 10 5-2v24h20V17l5 2 4-10L31 3c-1.5 3-4.5 5-8 5s-6.5-2-8-5z" fill="'+c+'" stroke="#0e1310" stroke-width="1.6" stroke-linejoin="round"/></svg>';
const crest=t=>t?'<img loading="lazy" alt="" src="https://media.api-sports.io/football/teams/'+(+t)+'.png">':'';
const photo=p=>p&&p.photo&&/^https:[/][/]media[.]api-sports[.]io[/]/.test(p.photo)?'<img class="fy-ph" loading="lazy" alt="" src="'+esc(p.photo)+'">':'<span class="fy-ph">'+esc(((p&&p.name)||'?')[0])+'</span>';
const err=e=>G['e_'+String(e&&e.message||'')]||G.e_error;
let META=null,ME=null,CUR=null,VIEW=null,TAB='points',POOL={},XP=null,DRAFT=null,LINE=null,SEL=null,busy=false;
async function load(){
  try{META=await o.api('/api/fantasy/leagues')}catch(e){META={leagues:[]}}
  if(!o.signedIn()){return welcome()}
  try{ME=await o.api('/api/fantasy/me')}catch(e){ME=null}
  if(!ME||!ME.teams.length)return welcome();
  if(!CUR||!ME.teams.some(t=>t.id===CUR))CUR=(ME.teams.find(t=>t.active)||ME.teams[0]).id;
  await openTeam(CUR)}
function head(sub){return '<div class="fy-brand"><div><b>YALLA90 FANTASY</b><small>'+esc(sub||G.sub_short)+'</small></div>'+TROPHY+'</div>'}
function lgName(id){const l=(META.leagues||[]).find(x=>x.id===id);return l?l.name:id}
function dl(iso){if(!iso)return G.no_gw;const d=new Date(iso),ms=d-Date.now();let s;try{s=d.toLocaleString(lang,{weekday:'short',day:'numeric',month:'short',hour:'2-digit',minute:'2-digit'})}catch(e){s=iso}
  if(ms>0&&ms<36e5*72){const h=Math.floor(ms/36e5),m=Math.floor(ms%36e5/6e4);s+=' · '+(h?h+G.h+' ':'')+m+G.m}return s}
function welcome(){
  let pick=(ME&&ME.teams&&ME.teams[0])?null:'39';
  const free=!ME||!ME.teams.length;
  root.innerHTML='<div class="fy"><div class="fy-dark">'+head()+'<p class="fy-sub">'+esc(G.sub)+'</p>'+
   '<div class="fy-tiles t3"><div class="fy-tile"><span>'+esc(G.budget)+'</span><b>100M</b></div><div class="fy-tile"><span>'+esc(G.squad)+'</span><b>15</b></div><div class="fy-tile"><span>'+esc(G.leagues)+'</span><b>5</b></div></div></div>'+
   '<div class="fy-card"><div class="fy-h">'+esc(o.signedIn()?G.pick_league:G.leagues_title)+'</div><p class="fy-note">'+esc(G.free_note)+'</p><div class="fy-lgs">'+
   (META.leagues||[]).map(l=>'<button type="button" class="fy-lg" data-lg="'+l.id+'" aria-pressed="'+(l.id===pick)+'"><i>'+esc(l.name.split(' ').map(w=>w[0]).join('').slice(0,3))+'</i><b>'+esc(l.name)+'</b><small>'+
     (l.gw_no?esc(G.gw)+' '+l.gw_no+' · ':'')+esc(f(G.n_teams,{n:l.teams}))+'</small></button>').join('')+'</div>'+
   (o.signedIn()?'<input class="fy-in" id="fyn" maxlength="30" placeholder="'+esc(G.team_name)+'" style="margin-top:12px"><button class="fy-btn" id="fyc">'+esc(G.create)+'</button><div class="fy-msg" id="fym"></div>'
     :'<button class="fy-btn" id="fyl">'+esc(G.login)+'</button>')+'</div>'+rulesCard()+'</div>';
  root.querySelectorAll('[data-lg]').forEach(b=>b.onclick=()=>{pick=b.dataset.lg;root.querySelectorAll('[data-lg]').forEach(x=>x.setAttribute('aria-pressed',String(x===b)))});
  const l=root.querySelector('#fyl');if(l)l.onclick=()=>o.login();
  const c=root.querySelector('#fyc');if(c)c.onclick=async()=>{const name=root.querySelector('#fyn').value.trim(),msg=root.querySelector('#fym');
    if(!pick){msg.className='fy-msg err';msg.textContent=G.pick_league;return}
    c.disabled=true;try{const r=await o.api('/api/fantasy/teams',{league:pick,name});ev('fantasy_new');CUR=r.id;TAB='transfers';await load()}catch(e){msg.className='fy-msg err';msg.textContent=err(e);c.disabled=false}}}
const RIC=['<path d="M17 20v-2a4 4 0 0 0-4-4H7a4 4 0 0 0-4 4v2"/><circle cx="10" cy="7" r="4"/><path d="M21 20v-2a4 4 0 0 0-3-3.9M16 3.1a4 4 0 0 1 0 7.8"/>',
 '<circle cx="12" cy="12" r="9"/><path d="M12 7l3 2-1 4h-4l-1-4z"/>','<path d="M12 3l2.7 5.5 6 .9-4.4 4.2 1 6-5.3-2.8-5.3 2.8 1-6L3.3 9.4l6-.9z"/>',
 '<circle cx="12" cy="12" r="9"/><path d="M15 9.5a3.5 3.5 0 1 0 0 5"/>','<path d="M7 7h11l-3-3M17 17H6l3 3"/>','<circle cx="12" cy="13" r="8"/><path d="M12 9v4l2.5 2M9 2h6"/>',
 '<path d="M8 21h8M12 17v4M7 4h10v5a5 5 0 0 1-10 0V4z"/><path d="M17 5h3v2a3 3 0 0 1-3 3M7 5H4v2a3 3 0 0 0 3 3"/>'];
const PTS=[['⚽','10·6·5·4'],['🎯','+3'],['🧱','4·4·1'],['⭐','3·2·1'],['🧤','+5'],['🟨','−1'],['🟥','−3'],['🔁','−4']];
function rulesCard(){return '<div class="fy-rk"><div class="fy-rkh"><span class="fy-rkb">'+'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20V3H6.5A2.5 2.5 0 0 0 4 5.5z"/><path d="M4 19.5V21h16"/></svg>'+
  '</span><span><b>'+esc(G.rules)+'</b><small>'+esc(G.rules_sub)+'</small></span></div>'+
  '<div class="fy-rkp">'+PTS.map(p=>'<span><i>'+p[0]+'</i><b dir="ltr">'+p[1]+'</b></span>').join('')+'</div>'+
  [1,2,3,4,5,6,7].map(i=>'<div class="fy-rr"><span class="n">'+i+'</span><span class="ic"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'+RIC[i-1]+'</svg></span><span class="tx"><b>'+esc(G['rt'+i])+'</b><small>'+esc(G['r'+i])+'</small></span></div>').join('')+'</div>'}
async function openTeam(id){CUR=id;try{VIEW=await o.api('/api/fantasy/team/'+id)}catch(e){root.innerHTML='<div class="fy"><p class="fy-msg err">'+esc(err(e))+'</p></div>';return}
  if(!POOL[VIEW.league]){try{const r=await o.api('/api/fantasy/players/'+VIEW.league);POOL[VIEW.league]=r.players;XP=r.xpts}catch(e){POOL[VIEW.league]=[]}}
  if(!VIEW.squad||VIEW.squad.length<15)TAB='transfers';
  else if(TAB==='transfers'&&!DRAFT)TAB=VIEW.live?'points':'team';
  DRAFT=null;LINE=null;SEL=null;draw()}
function pmap(){const m={};(POOL[VIEW.league]||[]).forEach(p=>m[p.id]=p);return m}
function draw(){
  const v=VIEW,live=v.live;
  const teams=(ME&&ME.teams)||[];
  let h='<div class="fy">';
  if(teams.length>1||(ME&&ME.can_create)||(ME&&!ME.premium))h+='<div class="fy-pills">'+teams.map(t=>'<button class="fy-pill'+(t.active?'':' lock')+'" data-team="'+t.id+'" aria-pressed="'+(t.id===CUR)+'">'+(t.active?'':'🔒 ')+esc(t.league_name)+'</button>').join('')+
    (teams.length<5?'<button class="fy-pill" id="fyadd">＋ '+esc(G.add_team)+'</button>':'')+'</div>';
  h+='<div class="fy-dark">'+head(v.league_name)+'<div style="font-size:22px;font-weight:900;margin-top:10px"><bdi>'+esc(v.name)+'</bdi></div>'+
   '<div class="fy-tiles"><div class="fy-tile"><span>'+esc(G.total)+'</span><b>'+v.total+'</b></div><div class="fy-tile"><span>'+esc(G.rank)+'</span><b>'+(v.rank?'#'+v.rank:'—')+'</b></div>'+
   '<div class="fy-tile"><span>'+esc(live?G.gw+' '+live.gw_no:G.gw_pts)+'</span><b>'+(live?live.pts-live.hits:'—')+'</b></div><div class="fy-tile"><span>'+esc(G.bank)+'</span><b>'+m1(v.bank)+'</b></div></div>'+
   '<div class="fy-dl"><span>⏱ '+esc(v.gw_no?G.deadline+' · '+G.gw+' '+v.gw_no:G.deadline)+'</span><b>'+esc(dl(v.deadline))+'</b></div>'+
   (v.history&&v.history.length?'<div class="fy-hist">'+v.history.slice(-10).map(x=>'<div><span>'+esc(G.gw)+' '+x.gw_no+'</span><b>'+(x.pts-x.hits)+'</b></div>').join('')+'</div>':'')+
   '<div class="fy-share"><button class="fy-btn g" id="fysh">↗ '+esc(G.share)+'</button><button class="fy-btn g" id="fysc">💬 '+esc(G.share_chat)+'</button></div></div>';
  if(!v.active)h+='<div class="fy-lock">🔒 <span>'+esc(G.paused)+'</span></div><button class="fy-btn gold" id="fyprem">'+esc(G.get_premium)+'</button>';
  const tabs=[['points',G.t_points],['team',G.t_team],['transfers',G.t_transfers],['table',G.t_table],['stats',G.t_stats]];
  h+='<div class="fy-pills">'+tabs.map(t=>'<button class="fy-pill" data-tab="'+t[0]+'" aria-pressed="'+(TAB===t[0])+'">'+esc(t[1])+'</button>').join('')+'</div><div id="fybody"></div></div>';
  root.innerHTML=h;
  root.querySelectorAll('[data-team]').forEach(b=>b.onclick=()=>{TAB='points';openTeam(+b.dataset.team)});
  const add=root.querySelector('#fyadd');if(add)add.onclick=()=>ME.can_create?addTeam():premiumSheet();
  const pr=root.querySelector('#fyprem');if(pr)pr.onclick=()=>o.premium();
  root.querySelector('#fysh').onclick=()=>shareOut();root.querySelector('#fysc').onclick=()=>shareChat();
  root.querySelectorAll('[data-tab]').forEach(b=>b.onclick=()=>{TAB=b.dataset.tab;DRAFT=null;LINE=null;SEL=null;draw()});
  const body=root.querySelector('#fybody');
  ({points:tabPoints,team:tabTeam,transfers:tabTransfers,table:tabTable,stats:tabStats}[TAB]||tabPoints)(body)}
function player(p,val,extra){if(!p)return '<button class="fy-p empty" '+(extra||'')+'><div class="fy-shirt">'+SHIRT('#ffffff')+'</div><span class="nm">＋</span><span class="vl">&nbsp;</span></button>';
  const ph=p.photo&&/^https:[/][/]media[.]api-sports[.]io[/]/.test(p.photo);
  const face=ph?'<div class="fy-av'+(p.pos==='G'?' gk':'')+'"><img loading="lazy" alt="" src="'+esc(p.photo)+'" onerror="this.parentNode.classList.add(\'nf\')">'+(p.team?'<img class="cb" loading="lazy" alt="" src="https://media.api-sports.io/football/teams/'+(+p.team)+'.png">':'')+'</div>'
    :'<div class="fy-shirt">'+SHIRT(p.pos==='G'?'#ffd76a':'#c6ff3d')+crest(p.team)+'</div>';
  return '<button class="fy-p'+(p._cls||'')+'" '+(extra||'')+'>'+face+(p.captain?'<span class="cap">C</span>':p.vice?'<span class="cap v">V</span>':'')+
    (p.live?'<span class="lv"></span>':'')+'<span class="nm"><bdi>'+esc(short(p.name))+'</bdi></span><span class="vl">'+esc(val)+'</span></button>'}
function short(n){n=String(n||'');const s=n.split(' ');return s.length>1&&n.length>11?s[s.length-1]:n}
function pitch(xi,bench,val,attr,head){const lines=POS.map(k=>xi.filter(p=>p&&p.pos===k));
  return '<div class="fy-dark fy-pw">'+(head||'')+'<div class="fy-pitch"><i class="fy-mk ml"></i><i class="fy-mk mc"></i><i class="fy-mk mb"></i>'+lines.map(l=>'<div class="fy-line">'+l.map(p=>player(p,val(p),attr(p))).join('')+'</div>').join('')+'</div>'+
   (bench?'<div class="fy-benchh">'+esc(G.subs)+'</div><div class="fy-bench">'+bench.map(p=>player(p,val(p),attr(p))).join('')+'</div>':'')+'<div id="fymoney"></div></div>'}
function tabPoints(el){const L=VIEW.live;if(!L){el.innerHTML='<div class="fy-card fy-empty">'+esc(VIEW.squad&&VIEW.squad.length?G.points_soon:G.build_first)+'</div>';return}
  const xi=L.picks.filter(p=>p.slot<=11),b=L.picks.filter(p=>p.slot>11);xi.forEach(p=>p._cls=p.played?'':' out');
  el.innerHTML='<div class="fy-card" style="padding:12px"><div class="fy-h">'+esc(G.gw)+' '+L.gw_no+' · '+(L.pts-L.hits)+' '+esc(G.pts)+(L.live?' <span class="fy-live">● LIVE</span>':L.final?'':' · '+esc(G.live))+'</div>'+(L.live?'<p class="fy-note">'+esc(G.live_note)+'</p>':'')+
   (L.hits?'<p class="fy-note">'+esc(f(G.hit_note,{n:L.hits}))+'</p>':'')+(L.chip?'<p class="fy-note">⚡ '+esc(G['c_'+L.chip])+'</p>':'')+'</div>'+
   pitch(xi,b,p=>p.counted!=null?p.counted:p.pts,p=>'data-info="'+p.id+'"');
  el.querySelectorAll('[data-info]').forEach(b=>b.onclick=()=>info(+b.dataset.info));
  clearTimeout(window.__fylive);if(L.live)window.__fylive=setTimeout(async()=>{if(TAB!=='points'||!document.body.contains(el))return;try{VIEW=await o.api('/api/fantasy/team/'+CUR);draw()}catch(e){}},60000)}
function lineFromSquad(){const s=VIEW.squad.map(p=>({...p}));return {xi:s.filter(p=>p.slot<=11),bench:s.filter(p=>p.slot>11).sort((a,b)=>a.slot-b.slot),captain:(s.find(p=>p.captain)||{}).id,vice:(s.find(p=>p.vice)||{}).id}}
function validXI(xi){const c={G:0,D:0,M:0,F:0};xi.forEach(p=>c[p.pos]++);return c.G===1&&c.D>=3&&c.D<=5&&c.M>=2&&c.M<=5&&c.F>=1&&c.F<=3}
function tabTeam(el){if(!VIEW.squad||VIEW.squad.length<15){el.innerHTML='<div class="fy-card fy-empty">'+esc(G.build_first)+'</div>';return}
  if(!LINE)LINE=lineFromSquad();const L=LINE;
  const mark=p=>({...p,captain:p.id===L.captain,vice:p.id===L.vice,_cls:SEL===p.id?' sel':''});
  const xp=XP||{};
  el.innerHTML=pitch(L.xi.map(mark),L.bench.map(mark),p=>xp[p.id]!=null?xp[p.id]+' xP':m1(p.price),p=>'data-pid="'+p.id+'"')+
   '<div class="fy-card"><div class="fy-h">⚡ '+esc(G.chips)+'</div><div class="fy-chips">'+['wc','tc','bb'].map(k=>'<button class="fy-chip" data-chip="'+k+'" aria-pressed="'+(VIEW.chip===k)+'" '+(!VIEW.gw||(VIEW.chips[k]<=0&&VIEW.chip!==k)||(VIEW.chip&&VIEW.chip!==k)?'disabled':'')+'><b>'+esc(G['c_'+k])+'</b><small>'+esc(VIEW.chip===k?G.active:f(G.left,{n:VIEW.chips[k]}))+'</small></button>').join('')+'</div><p class="fy-note">'+esc(G.chips_note)+'</p></div>'+
   '<p class="fy-note" style="text-align:center">'+esc(SEL?G.tap_swap:G.tap_player)+'</p><button class="fy-btn" id="fysave">'+esc(G.save)+'</button><div class="fy-msg" id="fym"></div>';
  el.querySelectorAll('[data-pid]').forEach(b=>b.onclick=()=>tapLine(+b.dataset.pid));
  el.querySelectorAll('[data-chip]').forEach(b=>b.onclick=()=>chip(b.dataset.chip));
  el.querySelector('#fysave').onclick=()=>saveLine(null)}
function tapLine(id){const L=LINE,all=[...L.xi,...L.bench],p=all.find(x=>x.id===id);
  if(SEL&&SEL!==id){const a=all.find(x=>x.id===SEL);const inXI=x=>L.xi.some(y=>y.id===x.id);
    if(inXI(a)!==inXI(p)){const s=inXI(a)?a:p,b=inXI(a)?p:a;const xi=L.xi.map(x=>x.id===s.id?b:x);
      if(!validXI(xi)){msg(G.e_formation,1);SEL=null;return draw()}
      const bench=L.bench.map(x=>x.id===b.id?s:x);if(bench[0].pos!=='G'){msg(G.e_bench_gk,1);SEL=null;return draw()}
      L.xi=xi;L.bench=bench;if(!xi.some(x=>x.id===L.captain))L.captain=xi.filter(x=>x.id!==L.vice).sort((x,y)=>y.price-x.price)[0].id;
      if(!xi.some(x=>x.id===L.vice))L.vice=xi.filter(x=>x.id!==L.captain).sort((x,y)=>y.price-x.price)[0].id}
    else if(!inXI(a)&&a.pos!=='G'&&p.pos!=='G'){const i=L.bench.indexOf(a),j=L.bench.indexOf(p);L.bench[i]=p;L.bench[j]=a}
    SEL=null;return draw()}
  if(SEL===id){SEL=null;return draw()}
  const inXI=L.xi.some(x=>x.id===id);
  sheet('<div class="fy-h">'+photo(p)+' <bdi>'+esc(p.name)+'</bdi></div><p class="fy-note">'+esc(p.team_name)+' · '+esc(PN[p.pos])+' · '+m1(p.price)+'</p><div class="fy-act">'+
    (inXI?'<button class="fy-btn" data-a="c">'+esc(G.make_c)+'</button><button class="fy-btn g" data-a="v">'+esc(G.make_v)+'</button>':'')+
    '<button class="fy-btn g" data-a="s">'+esc(G.substitute)+'</button><button class="fy-btn g" data-a="i">'+esc(G.details)+'</button></div>',s=>{
    s.querySelectorAll('[data-a]').forEach(b=>b.onclick=()=>{close();const a=b.dataset.a;
      if(a==='c'){if(L.vice===id)L.vice=L.captain;L.captain=id}else if(a==='v'){if(L.captain===id)L.captain=L.vice;L.vice=id}else if(a==='s'){SEL=id}else return info(id);draw()})})}
async function chip(k){if(busy)return;if(VIEW.chip===k){try{await o.api('/api/fantasy/team/'+CUR+'/chip/cancel',{});await openTeam(CUR);TAB='team';draw()}catch(e){msg(err(e),1)}return}
  sheet('<div class="fy-h">⚡ '+esc(G['c_'+k])+'</div><p class="fy-note">'+esc(G['c_'+k+'_d'])+'</p><button class="fy-btn" id="fyok">'+esc(G.use_chip)+'</button>',s=>s.querySelector('#fyok').onclick=()=>{close();saveLine(k)})}
async function saveLine(ch){if(busy)return;busy=true;const L=LINE||lineFromSquad();
  try{await o.api('/api/fantasy/team/'+CUR+'/save',{xi:L.xi.map(p=>p.id),bench:L.bench.map(p=>p.id),captain:L.captain,vice:L.vice,chip:ch||VIEW.chip||null});ev(ch?'fantasy_chip':'fantasy_save');busy=false;await openTeam(CUR);TAB='team';draw();msg(G.saved)}
  catch(e){busy=false;msg(err(e),1)}}
function msg(t,bad){const m=root.querySelector('#fym');if(m){m.className='fy-msg '+(bad?'err':'ok');m.textContent=t}}
// ---- transfers: 15 slots by position; a slot holds a player id or null
function startDraft(){const s=VIEW.squad||[];DRAFT={};POS.forEach(k=>DRAFT[k]=Array(NEED[k]).fill(null));
  const by={G:[],D:[],M:[],F:[]};s.forEach(p=>by[p.pos].push(p));POS.forEach(k=>by[k].forEach((p,i)=>DRAFT[k][i]=p.id))}
function draftIds(){return POS.flatMap(k=>DRAFT[k].filter(Boolean))}
function money(){const P=pmap(),own={};(VIEW.squad||[]).forEach(p=>own[p.id]=p);const ids=draftIds();
  let bank=VIEW.bank;Object.keys(own).forEach(id=>{if(!ids.includes(+id))bank+=own[id].sell});ids.forEach(id=>{if(!own[id])bank-=(P[id]||{}).price||0});
  const value=ids.reduce((a,id)=>a+(own[id]?own[id].sell:(P[id]||{}).price||0),0);
  const outs=Object.keys(own).filter(id=>!ids.includes(+id)).length;return {bank,value,outs,full:ids.length===15}}
function tabTransfers(el){if(!DRAFT)startDraft();const P=pmap(),own={};(VIEW.squad||[]).forEach(p=>own[p.id]=p);
  const show=k=>DRAFT[k].map((id,i)=>{const p=id&&(own[id]||P[id]);return p?{...p,_slot:k+i}:{pos:k,_slot:k+i,_empty:1}});
  const all=POS.flatMap(show),M=money(),first=!VIEW.squad||!VIEW.squad.length||VIEW.free==null;
  const lines=POS.map(k=>all.filter(p=>p.pos===k));
  el.innerHTML='<div class="fy-dark" style="padding:10px"><div class="fy-tiles t3"><div class="fy-tile"><span>'+esc(G.bank)+'</span><b style="'+(M.bank<0?'color:#ff8a80':'')+'">'+m1(M.bank)+'</b></div>'+
   '<div class="fy-tile"><span>'+esc(G.squad)+'</span><b>'+draftIds().length+'/15</b></div><div class="fy-tile"><span>'+esc(G.free_tr)+'</span><b>'+(first?'∞':VIEW.free)+'</b></div></div>'+
   '<div class="fy-pitch"><i class="fy-mk ml"></i><i class="fy-mk mc"></i><i class="fy-mk mb"></i>'+lines.map(l=>'<div class="fy-line">'+l.map(p=>p._empty?player(null,'','data-slot="'+p._slot+'"'):player(p,m1(own[p.id]?own[p.id].sell:p.price),'data-slot="'+p._slot+'"')).join('')+'</div>').join('')+'</div>'+
   '<div class="fy-money"><span>'+esc(G.value)+'</span><b>'+m1(M.value)+'</b></div></div>'+
   '<div class="fy-row2"><button class="fy-btn g" id="fyauto">✨ '+esc(G.autopick)+'</button><button class="fy-btn g" id="fyreset">↺ '+esc(G.reset)+'</button></div>'+
   '<button class="fy-btn" id="fygo" '+(M.full&&M.bank>=0?'':'disabled')+'>'+esc(M.full?G.review:f(G.need,{n:15-draftIds().length}))+'</button><div class="fy-msg" id="fym"></div>'+
   (XP?'':premLock());
  const pl=el.querySelector('#fypl');if(pl)pl.onclick=()=>{ev('fantasy_premium');o.premium()};
  el.querySelectorAll('[data-slot]').forEach(b=>b.onclick=()=>slotTap(b.dataset.slot));
  el.querySelector('#fyauto').onclick=autopick;el.querySelector('#fyreset').onclick=()=>{startDraft();draw()};
  el.querySelector('#fygo').onclick=review}
function slotTap(slot){const k=slot[0],i=+slot.slice(1),id=DRAFT[k][i];
  if(!id)return picker(k,i);const P=pmap(),p=P[id]||{};
  sheet('<div class="fy-h">'+photo(p)+' <bdi>'+esc(p.name)+'</bdi></div><p class="fy-note">'+esc(p.team_name)+' · '+m1(p.price)+'</p><div class="fy-act"><button class="fy-btn" data-a="r">'+esc(G.replace)+'</button><button class="fy-btn g" data-a="x">'+esc(G.remove)+'</button><button class="fy-btn g" data-a="i">'+esc(G.details)+'</button></div>',s=>
    s.querySelectorAll('[data-a]').forEach(b=>b.onclick=()=>{close();if(b.dataset.a==='i')return info(id);DRAFT[k][i]=null;if(b.dataset.a==='r')return picker(k,i);draw()}))}
function clubCount(){const P=pmap(),c={};draftIds().forEach(id=>{const t=(P[id]||{}).team;c[t]=(c[t]||0)+1});return c}
function picker(k,i){const P=POOL[VIEW.league]||[],xp=XP||{};const clubs=[...new Map(P.map(p=>[p.team,p.team_name])).entries()].sort((a,b)=>String(a[1]).localeCompare(String(b[1])));
  let q='',club='',sort=XP?'xp':'price';
  const body=s=>{const M=money(),cc=clubCount(),ids=draftIds();
    let rows=P.filter(p=>p.pos===k&&!ids.includes(p.id)&&(!club||String(p.team)===club)&&(!q||p.name.toLowerCase().includes(q)||String(p.team_name).toLowerCase().includes(q)));
    rows.sort(sort==='own'?(a,b)=>b.own-a.own:sort==='xp'?(a,b)=>(xp[b.id]||0)-(xp[a.id]||0):sort==='form'?(a,b)=>((b.stats.g||0)+(b.stats.a||0))-((a.stats.g||0)+(a.stats.a||0)):(a,b)=>b.price-a.price);
    s.querySelector('#fyrows').innerHTML=rows.slice(0,120).map(p=>{const no=p.price>M.bank||(cc[p.team]||0)>=3;
      return '<button class="fy-pl" data-add="'+p.id+'" '+(no?'disabled':'')+'>'+photo(p)+'<span class="t"><b><bdi>'+esc(p.name)+'</bdi>'+(xp[p.id]!=null?'<span class="fy-xp">'+xp[p.id]+' xP</span>':'')+'</b><small><bdi>'+esc(p.team_name)+'</bdi> · '+
       esc(f(G.stat_line,{apps:p.stats.apps||0,g:p.stats.g||0,a:p.stats.a||0}))+(p.stats.rating?' · ★'+Number(p.stats.rating).toFixed(1):'')+'</small></span><span class="pr">'+m1(p.price)+'<small>'+esc(p.own)+'%</small></span></button>'}).join('')||'<p class="fy-empty">—</p>';
    s.querySelectorAll('[data-add]').forEach(b=>b.onclick=()=>{DRAFT[k][i]=+b.dataset.add;close();draw()})};
  sheet('<div class="fy-h">'+esc(f(G.choose,{pos:PN[k]}))+'</div><p class="fy-note">'+esc(G.bank)+': '+m1(money().bank)+'</p>'+
   '<input class="fy-in" id="fyq" placeholder="'+esc(G.search)+'"><div class="fy-flt"><select id="fycl"><option value="">'+esc(G.all_clubs)+'</option>'+clubs.map(c=>'<option value="'+c[0]+'">'+esc(c[1])+'</option>').join('')+'</select>'+
   '<select id="fyso"><option value="price">'+esc(G.s_price)+'</option><option value="form">'+esc(G.s_form)+'</option><option value="own">'+esc(G.s_own)+'</option>'+(XP?'<option value="xp" selected>'+esc(G.s_xp)+'</option>':'')+'</select></div><div id="fyrows"></div>',s=>{
    body(s);s.querySelector('#fyq').oninput=e=>{q=e.target.value.trim().toLowerCase();body(s)};s.querySelector('#fycl').onchange=e=>{club=e.target.value;body(s)};s.querySelector('#fyso').onchange=e=>{sort=e.target.value;body(s)}})}
function autopick(){const P=(POOL[VIEW.league]||[]).slice(),xp=XP||{};const score=p=>xp[p.id]!=null?xp[p.id]:((p.stats.g||0)*2+(p.stats.a||0)+(p.stats.rating||6)-6+(p.stats.min||0)/900);
  const floor={};POS.forEach(k=>floor[k]=Math.min(...P.filter(p=>p.pos===k).map(p=>p.price).concat([999])));
  const slots=[];POS.forEach(k=>DRAFT[k].forEach((id,i)=>{if(!id)slots.push([k,i])}));
  slots.sort((a,b)=>'FMDG'.indexOf(a[0])-'FMDG'.indexOf(b[0]));
  slots.forEach(([k,i],n)=>{const M=money(),cc=clubCount(),ids=draftIds();
    const keep=slots.slice(n+1).reduce((a,s)=>a+floor[s[0]],0),room=M.bank-keep;
    const ok=P.filter(p=>p.pos===k&&!ids.includes(p.id)&&(cc[p.team]||0)<3);
    const c=ok.filter(p=>p.price<=room).sort((a,b)=>score(b)/Math.sqrt(b.price)-score(a)/Math.sqrt(a.price))[0]||ok.sort((a,b)=>a.price-b.price)[0];
    if(c)DRAFT[k][i]=c.id});draw()}
async function review(){const ids=draftIds(),own={};(VIEW.squad||[]).forEach(p=>own[p.id]=p);const P=pmap();
  // keep the old line-up for players who stay; a newcomer takes the place of the player he replaces
  const old=VIEW.squad&&VIEW.squad.length?lineFromSquad():null;let xi=[],bench=[];
  if(old){const role={};old.xi.forEach(p=>role[p.id]='x');old.bench.forEach((p,i)=>role[p.id]='b'+i);
    const outs={G:[],D:[],M:[],F:[]};Object.values(own).forEach(p=>{if(!ids.includes(p.id))outs[p.pos].push(role[p.id])});
    const slot={};ids.forEach(id=>{const pos=(own[id]||P[id]).pos;slot[id]=role[id]||outs[pos].shift()||'x'});
    xi=ids.filter(id=>slot[id]==='x');bench=ids.filter(id=>slot[id]!=='x').sort((a,b)=>slot[a].localeCompare(slot[b]))}
  else{xi=[...DRAFT.G.slice(0,1),...DRAFT.D.slice(0,4),...DRAFT.M.slice(0,4),...DRAFT.F.slice(0,2)];bench=[DRAFT.G[1],DRAFT.D[4],DRAFT.M[4],DRAFT.F[2]]}
  const byP=id=>own[id]||P[id];
  let cap=old&&xi.includes(old.captain)?old.captain:null,vice=old&&xi.includes(old.vice)?old.vice:null;
  const rich=xi.slice().sort((a,b)=>byP(b).price-byP(a).price);cap=cap||rich.find(x=>x!==vice);vice=vice||rich.find(x=>x!==cap);
  const body={xi,bench,captain:cap,vice,chip:VIEW.chip||null};
  let pv;try{pv=await o.api('/api/fantasy/team/'+CUR+'/save?dry=1',body)}catch(e){return msg(err(e),1)}
  sheet('<div class="fy-h">'+esc(G.review)+'</div><div class="fy-list"><div class="r"><span class="t"><b>'+esc(G.transfers_n)+'</b></span><span class="v">'+pv.transfers+'</span></div>'+
   '<div class="r"><span class="t"><b>'+esc(G.cost)+'</b></span><span class="v" style="color:'+(pv.hits?'#c0392b':'inherit')+'">'+(pv.hits?'-'+pv.hits+' '+esc(G.pts):'0')+'</span></div>'+
   '<div class="r"><span class="t"><b>'+esc(G.bank)+'</b></span><span class="v">'+m1(pv.bank)+'</span></div></div>'+
   (VIEW.gw?'':'<p class="fy-note">'+esc(G.no_gw)+'</p>')+'<button class="fy-btn" id="fyok">'+esc(G.confirm)+'</button><button class="fy-btn g" id="fyno">'+esc(G.cancel)+'</button>',s=>{
    s.querySelector('#fyno').onclick=close;
    s.querySelector('#fyok').onclick=async()=>{s.querySelector('#fyok').disabled=true;try{await o.api('/api/fantasy/team/'+CUR+'/save',body);ev(pv.transfers?'fantasy_transfer':'fantasy_squad');close();DRAFT=null;TAB='team';
      ME=await o.api('/api/fantasy/me').catch(()=>ME);await openTeam(CUR);msg(G.saved)}catch(e){close();msg(err(e),1)}}})}
async function tabTable(el,period){period=period||'season';let rows=[];try{rows=(await o.api('/api/fantasy/table/'+VIEW.league+'?period='+period)).rows}catch(e){}
  el.innerHTML='<div class="fy-card"><div class="fy-h">🏆 '+esc(f(G.table_title,{l:VIEW.league_name}))+'</div><div class="fy-pills">'+[['season',G.season],['month',G.month],['week',G.week]].map(p=>'<button class="fy-pill" data-per="'+p[0]+'" aria-pressed="'+(p[0]===period)+'">'+esc(p[1])+'</button>').join('')+'</div>'+
   '<div class="fy-list">'+(rows.length?rows.map(r=>'<div class="r'+(r.id===CUR?' me':'')+'" data-tm="'+r.id+'" style="cursor:pointer"><b>'+r.position+'</b><span class="t"><b><bdi>'+esc(r.name)+'</bdi></b><span><bdi>'+esc(r.manager||G.manager)+'</bdi></span></span><span class="v">'+r.total+'</span></div>').join(''):'<p class="fy-empty">'+esc(G.table_empty)+'</p>')+'</div>'+
   '<p class="fy-note">'+esc(G.reward_note)+'</p></div>';
  el.querySelectorAll('[data-per]').forEach(b=>b.onclick=()=>tabTable(el,b.dataset.per));
  el.querySelectorAll('[data-tm]').forEach(b=>b.onclick=()=>peek(+b.dataset.tm))}
async function tabStats(el){let r=null;try{r=await o.api('/api/fantasy/insights/'+VIEW.league)}catch(e){}
  if(!r){el.innerHTML='<div class="fy-card fy-empty">—</div>';return}
  let h='';
  if(r.totw&&r.totw.xi&&r.totw.xi.length){const xi=r.totw.xi.map(p=>({...p})),tot=xi.reduce((a,p)=>a+p.pts,0);
    h+='<div class="fy-totw">'+pitch(xi,null,p=>p.pts,p=>'data-info="'+p.id+'"','<div class="fy-ph2"><span class="ic">⭐</span><span><b>'+esc(G.totw)+'</b><small>'+esc(G.gw)+' '+r.totw.gw_no+' · '+esc(VIEW.league_name)+'</small></span><em>'+tot+'<small>'+esc(G.pts)+'</small></em></div>')+'</div>'}
  const T=[['own',G.most_own,'%','👥'],['captain',G.most_cap,'%','©️'],['in',G.most_in,'','📈'],['out',G.most_out,'','📉']];
  const any=T.some(t=>(r[t[0]]||[]).length);
  h+='<div class="fy-ins"><div class="fy-insh"><b>📊 '+esc(G.t_stats)+'</b><small>'+esc(VIEW.league_name)+'</small></div>';
  if(!any)h+='<div class="fy-insx"><span>📊</span><p>'+esc(G.stats_empty)+'</p></div>';
  else h+='<div class="fy-seg">'+T.map((t,i)=>'<button data-ins="'+t[0]+'" aria-pressed="'+(i===0)+'">'+t[3]+' '+esc(t[1])+'</button>').join('')+'</div><div id="fyinsl"></div>';
  h+='</div>'+(XP?'':premLock())+rulesCard();
  el.innerHTML=h;
  const show=k=>{const t=T.find(x=>x[0]===k),rows=r[k]||[],box=el.querySelector('#fyinsl');if(!box)return;
    box.innerHTML=rows.length?rows.map((p,i)=>'<button class="fy-insr" data-info="'+p.id+'"><span class="rk r'+(i+1)+'">'+(i+1)+'</span>'+photo(p)+'<span class="t"><b><bdi>'+esc(p.name)+'</bdi></b><small><bdi>'+esc(p.team_name)+'</bdi> · '+esc(PN[p.pos])+' · '+m1(p.price)+'</small></span><span class="v">'+esc(p.v)+esc(t[2])+'</span></button>').join(''):'<div class="fy-insx"><span>'+t[3]+'</span><p>'+esc(G.stats_empty)+'</p></div>';
    box.querySelectorAll('[data-info]').forEach(b=>b.onclick=()=>info(+b.dataset.info))};
  el.querySelectorAll('[data-ins]').forEach(b=>b.onclick=()=>{el.querySelectorAll('[data-ins]').forEach(x=>x.setAttribute('aria-pressed',String(x===b)));show(b.dataset.ins)});
  if(any)show((T.find(t=>(r[t[0]]||[]).length)||T[0])[0]),el.querySelectorAll('[data-ins]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.ins===(T.find(t=>(r[t[0]]||[]).length)||T[0])[0])));
  const pl=el.querySelector('#fypl');if(pl)pl.onclick=()=>{ev('fantasy_premium');o.premium()};
  el.querySelectorAll('.fy-totw [data-info]').forEach(b=>b.onclick=()=>info(+b.dataset.info))}
function premLock(){return '<div class="fy-pl2"><span class="cr">👑</span><span class="tx"><b>'+esc(G.s_xp)+' · xP</b><small>'+esc(G.xp_lock)+'</small></span><button id="fypl">'+esc(G.get_premium)+'</button></div>'}
function info(id){const p=pmap()[id];if(!p)return;const s=p.stats||{};
  sheet('<div class="fy-h">'+photo(p)+' <bdi>'+esc(p.name)+'</bdi></div><p class="fy-note"><bdi>'+esc(p.team_name)+'</bdi> · '+esc(PN[p.pos])+' · '+m1(p.price)+' · '+esc(f(G.selected_by,{n:p.own}))+'</p>'+
   '<div class="fy-list">'+[[G.i_apps,s.apps],[G.i_min,s.min],[G.i_g,s.g],[G.i_a,s.a],[G.i_rating,s.rating!=null?Number(s.rating).toFixed(2):null],[G.s_xp,XP&&XP[id]!=null?XP[id]:null]].map(x=>'<div class="r"><span class="t"><b>'+esc(x[0])+'</b></span><span class="v">'+(x[1]==null?'—':esc(x[1]))+'</span></div>').join('')+'</div>'+
   '<p class="fy-note">'+esc(G.source)+'</p>')}
async function peek(id){let v;try{v=await o.api('/api/fantasy/team/'+id)}catch(e){return}
  const L=v.live;sheet('<div class="fy-h">🛡 <bdi>'+esc(v.name)+'</bdi></div><p class="fy-note"><bdi>'+esc(v.manager||G.manager)+'</bdi> · '+esc(G.total)+' '+v.total+(v.rank?' · #'+v.rank:'')+'</p>'+
   (L?'<p class="fy-note">'+esc(G.gw)+' '+L.gw_no+' · '+(L.pts-L.hits)+' '+esc(G.pts)+'</p>'+pitch(L.picks.filter(p=>p.slot<=11),L.picks.filter(p=>p.slot>11),p=>p.counted!=null?p.counted:p.pts,()=>''):'<p class="fy-empty">'+esc(G.points_soon)+'</p>'))}
function sheet(html,bind){close();const d=document.createElement('div');d.className='fy-ov';d.id='fyov';d.innerHTML='<div class="fy-sheet" role="dialog"><button class="x" aria-label="×">×</button>'+html+'</div>';
  d.onclick=e=>{if(e.target===d)close()};document.body.appendChild(d);d.querySelector('.x').onclick=close;if(bind)bind(d)}
function close(){const d=document.getElementById('fyov');if(d)d.remove()}
function teamUrl(){return (o.origin||location.origin)+(o.prefix||'')+'/fantasy/t/'+CUR}
function shareOut(){ev('fantasy_share');let fm='post';const txt=f(G.share_text,{name:VIEW.name,l:VIEW.league_name,pts:VIEW.total});
  const src=()=>'/share/fantasy/'+CUR+'.png?lang='+encodeURIComponent(o.lang||lang)+'&f='+fm+'&v='+(VIEW.total)+'-'+((VIEW.live&&VIEW.live.pts)||0);
  sheet('<div class="fy-h">↗ '+esc(G.share)+'</div><div class="fy-pills"><button class="fy-pill" data-fm="post" aria-pressed="true">'+esc(G.f_post)+' · 4:5</button><button class="fy-pill" data-fm="story" aria-pressed="false">'+esc(G.f_story)+' · 9:16</button></div>'+
   '<img id="fyci" alt="" style="width:100%;border-radius:16px;background:#111512;min-height:200px">'+
   '<div class="fy-act"><button class="fy-btn" id="fysi">'+esc(G.share_img)+'</button><button class="fy-btn g" id="fysl">🔗 '+esc(G.share_link)+'</button><a class="fy-btn g" id="fysv" download="yalla90-fantasy.jpg">↓ '+esc(G.save_img)+'</a></div>',s=>{
    const show=()=>{s.querySelector('#fyci').src=src();s.querySelector('#fysv').href=src()};show();
    s.querySelectorAll('[data-fm]').forEach(b=>b.onclick=()=>{fm=b.dataset.fm;s.querySelectorAll('[data-fm]').forEach(x=>x.setAttribute('aria-pressed',String(x===b)));show()});
    s.querySelector('#fysl').onclick=()=>o.share(teamUrl(),txt);
    s.querySelector('#fysi').onclick=async()=>{try{const r=await fetch(src());const bl=await r.blob();const file=new File([bl],'yalla90-fantasy.jpg',{type:'image/jpeg'});
      if(navigator.canShare&&navigator.canShare({files:[file]})){await navigator.share({files:[file],text:txt+' '+teamUrl()});return}}catch(e){}o.share(teamUrl(),txt)}})}
async function shareChat(){let ls=[];try{ls=await o.leagues()}catch(e){}
  if(!ls.length)return sheet('<div class="fy-h">💬 '+esc(G.share_chat)+'</div><p class="fy-note">'+esc(G.no_leagues)+'</p><button class="fy-btn" id="fygl">'+esc(G.open_leagues)+'</button>',s=>s.querySelector('#fygl').onclick=()=>{close();o.sitePath('/leagues')});
  sheet('<div class="fy-h">💬 '+esc(G.share_chat)+'</div><div class="fy-list">'+ls.map(l=>'<button class="fy-pl" data-code="'+esc(l.code)+'"><span class="fy-ph">'+esc((l.name||'?')[0])+'</span><span class="t"><b><bdi>'+esc(l.name)+'</bdi></b></span><span class="pr">›</span></button>').join('')+'</div><div class="fy-msg" id="fym2"></div>',s=>
    s.querySelectorAll('[data-code]').forEach(b=>b.onclick=async()=>{b.disabled=true;try{await o.api('/api/leagues/'+encodeURIComponent(b.dataset.code)+'/chat',{body:f(G.chat_text,{name:VIEW.name,pts:VIEW.total})+' yalla90.app/fantasy/t/'+CUR});ev('fantasy_chat');
      const m=s.querySelector('#fym2');m.className='fy-msg ok';m.textContent=G.shared}catch(e){const m=s.querySelector('#fym2');m.className='fy-msg err';m.textContent=err(e);b.disabled=false}}))}
function addTeam(){const have=(ME.teams||[]).map(t=>t.league);let pick=null;
  sheet('<div class="fy-h">＋ '+esc(G.add_team)+'</div><div class="fy-lgs">'+(META.leagues||[]).filter(l=>!have.includes(l.id)).map(l=>'<button class="fy-lg" data-lg="'+l.id+'" aria-pressed="false"><b>'+esc(l.name)+'</b><small>'+esc(f(G.n_teams,{n:l.teams}))+'</small></button>').join('')+'</div>'+
   '<input class="fy-in" id="fyn2" maxlength="30" placeholder="'+esc(G.team_name)+'" style="margin-top:12px"><button class="fy-btn" id="fyc2">'+esc(G.create)+'</button><div class="fy-msg" id="fym2"></div>',s=>{
    s.querySelectorAll('[data-lg]').forEach(b=>b.onclick=()=>{pick=b.dataset.lg;s.querySelectorAll('[data-lg]').forEach(x=>x.setAttribute('aria-pressed',String(x===b)))});
    s.querySelector('#fyc2').onclick=async()=>{const m=s.querySelector('#fym2');if(!pick){m.className='fy-msg err';m.textContent=G.pick_league;return}
      try{const r=await o.api('/api/fantasy/teams',{league:pick,name:s.querySelector('#fyn2').value.trim()});ev('fantasy_new');close();CUR=r.id;TAB='transfers';await load()}catch(e){m.className='fy-msg err';m.textContent=err(e)}}})}
function premiumSheet(){sheet('<div class="fy-h">👑 '+esc(G.premium_title)+'</div><p class="fy-note">'+esc(G.premium_more)+'</p><button class="fy-btn gold" id="fyp">'+esc(G.get_premium)+'</button>',s=>s.querySelector('#fyp').onclick=()=>{close();ev('fantasy_premium');o.premium()})}
load();return {reload:load}};"""


def _boot(g, prefix):
    return ("const G=" + json.dumps(g, ensure_ascii=False).replace("<", "\\u003c") + ",P=" + json.dumps(prefix) + ";"
            "const esc=s=>String(s==null?'':s).replace(/[&<>\"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;',\"'\":'&#39;'}[c]));"
            "const tok=()=>{try{return localStorage.getItem('kp_tok')}catch(e){return null}};"
            "const get=u=>fetch(u,{headers:tok()?{Authorization:'Bearer '+tok()}:{}}).then(r=>r.ok?r.json():null).catch(()=>null);")


CARD_CSS = """
.fyc{background:radial-gradient(120% 90% at 100% 0,#2b3d16 0,#111512 58%);color:#fff;border-radius:26px;padding:16px;margin:14px 0;overflow:hidden}
.fyc h2{margin:0;display:flex;align-items:center;justify-content:space-between;gap:8px;font-size:17px;font-weight:900}.fyc h2 b{color:#c6ff3d;letter-spacing:.02em}
.fyc h2 a{color:#c6ff3d;font-size:13px;text-decoration:none;font-weight:800}
.fyc .pl{display:flex;gap:6px;overflow-x:auto;margin:12px 0 6px;scrollbar-width:none}.fyc .pl::-webkit-scrollbar{display:none}
.fyc .pl button{flex:none;padding:7px 12px;border-radius:999px;border:1px solid #ffffff26;background:transparent;color:#fff;font:inherit;font-weight:800;font-size:12.5px;cursor:pointer}
.fyc .pl button[aria-pressed=true]{background:#c6ff3d;color:#0e1310;border-color:#c6ff3d}
.fyc .r{display:flex;align-items:center;gap:10px;padding:9px 2px;border-top:1px solid #ffffff14;color:#fff;text-decoration:none}.fyc .r:first-child{border-top:0}
.fyc .r>b:first-child{width:24px;text-align:center;color:#c6ff3d}.fyc .r span{flex:1;min-width:0}.fyc .r span b,.fyc .r span small{display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.fyc .r small{color:#ffffff99;font-size:12px}.fyc .r em{font-style:normal;font-weight:900;font-size:17px}
.fyc .go{display:block;margin-top:12px;padding:12px;border-radius:15px;background:#c6ff3d;color:#0e1310;text-align:center;font-weight:900;text-decoration:none}
.fyc .no{color:#ffffffa8;font-size:13.5px;padding:8px 0}
"""


def home_card(lang, prefix):
    """Home: the Fantasy ranking of each big league (real totals), under the league ranking."""
    g = strings(lang)
    js = ("(()=>{" + _boot(g, prefix) + "const el=document.getElementById('fy-home');"
          "const L=[['39','Premier League'],['140','La Liga'],['135','Serie A'],['78','Bundesliga'],['61','Ligue 1']];"
          "async function show(lg){const r=await get('/api/fantasy/table/'+lg+'?period=season');const rows=((r&&r.rows)||[]).slice(0,5);"
          "el.innerHTML='<h2><span>🛡 <b>'+esc(G.home_title)+'</b></span><a href=\"'+P+'/fantasy\">'+esc(G.open)+' ›</a></h2><div class=\"pl\">'+L.map(l=>'<button data-l=\"'+l[0]+'\" aria-pressed=\"'+(l[0]===lg)+'\">'+esc(l[1])+'</button>').join('')+'</div>'+"
          "(rows.length?rows.map(x=>'<a class=\"r\" href=\"'+P+'/fantasy/t/'+x.id+'\"><b>'+x.position+'</b><span><b><bdi>'+esc(x.name)+'</bdi></b><small><bdi>'+esc(x.manager||G.manager)+'</bdi></small></span><em>'+x.total+'</em></a>').join(''):'<p class=\"no\">'+esc(G.table_empty)+'</p>')+"
          "'<a class=\"go\" href=\"'+P+'/fantasy\">'+esc(G.home_cta)+'</a>';"
          "el.hidden=false;el.querySelectorAll('[data-l]').forEach(b=>b.onclick=()=>show(b.dataset.l))}show('39')})();")
    return '<style>' + CARD_CSS + '</style><section class="fyc" id="fy-home" hidden></section><script>' + js + '</script>'


def profile_block(lang, prefix):
    """Own profile: the member's Fantasy teams (or a way to start) and a button to share the profile card."""
    g = strings(lang)
    js = ("(()=>{" + _boot(g, prefix) + "const el=document.getElementById('fy-prof');if(!tok())return;"
          "(async()=>{const r=await get('/api/fantasy/me');if(!r)return;const t=r.teams||[];"
          "el.innerHTML='<h2><span>🛡 <b>'+esc(G.profile_title)+'</b></span><a href=\"'+P+'/fantasy\">'+esc(G.open)+' ›</a></h2>'+"
          "(t.length?t.map(x=>'<a class=\"r\" href=\"'+P+'/fantasy\"><b>'+(x.active?'⚽':'🔒')+'</b><span><b><bdi>'+esc(x.name)+'</bdi></b><small>'+esc(x.league_name)+(x.rank?' · #'+x.rank:'')+'</small></span><em>'+x.total+'</em></a>').join(''):'<p class=\"no\">'+esc(G.profile_none)+'</p><a class=\"go\" href=\"'+P+'/fantasy\">'+esc(G.profile_cta)+'</a>');"
          "let fp=null;try{fp=await get('/api/community/fan-profile')}catch(e){}const id=fp&&(fp.identity||fp);"
          "if(id&&id.username&&id.public)el.innerHTML+='<a class=\"go\" style=\"background:transparent;color:#fff;border:1px solid #ffffff33\" href=\"/fan-profile/'+encodeURIComponent(id.username)+'?lang='+document.documentElement.lang+'\">↗ '+esc(G.share)+' · <bdi>'+esc(id.username)+'</bdi></a>';"
          "el.hidden=false;const pf=document.getElementById('lg-profile');if(pf&&pf.parentNode)pf.parentNode.insertBefore(el,pf)})()})();")
    return '<style>' + CARD_CSS + '</style><section class="fyc" id="fy-prof" hidden></section><script>' + js + '</script>'


PROMO_CSS = """
.fyp{position:relative;display:block;width:100%;text-align:start;border:0;border-radius:24px;padding:16px;margin:0 0 12px;overflow:hidden;cursor:pointer;
 color:#fff;text-decoration:none;font:inherit;background:linear-gradient(135deg,#0f1511 0%,#16241a 55%,#1f3a1c 100%);box-shadow:0 10px 30px #0b120d40}
.fyp:before{content:"";position:absolute;inset:0;background:radial-gradient(70% 90% at 100% 0,#c6ff3d2e,transparent 60%);pointer-events:none}
.fyp .fyp-pi{position:absolute;inset-inline-end:-26px;top:50%;width:150px;height:110px;transform:translateY(-50%) rotate(-8deg);border:2px solid #c6ff3d40;border-radius:12px;opacity:.5}
.fyp .fyp-pi:before{content:"";position:absolute;left:50%;top:0;bottom:0;border-left:2px solid #c6ff3d40}
.fyp .fyp-pi:after{content:"";position:absolute;left:50%;top:50%;width:34px;height:34px;margin:-17px 0 0 -17px;border:2px solid #c6ff3d40;border-radius:50%}
.fyp .fyp-hd{position:relative;display:flex;align-items:center;gap:12px}
.fyp .fyp-bd{width:52px;height:52px;border-radius:16px;flex:none;display:grid;place-items:center;background:linear-gradient(145deg,#d9ff6b,#8fdc3f);box-shadow:0 6px 16px #8fdc3f55}
.fyp .fyp-bd svg{width:28px;height:28px;color:#0e1310}
.fyp .fyp-k{display:block;color:#c6ff3d;font-size:11.5px;font-weight:900;letter-spacing:.12em;text-transform:uppercase}
.fyp .fyp-t{display:block;font-size:21px;font-weight:900;line-height:1.15;margin-top:2px}
.fyp .fyp-ch{position:relative;display:flex;flex-wrap:wrap;gap:6px;margin:12px 0}
.fyp .fyp-ch span{padding:5px 10px;border-radius:999px;background:#ffffff12;border:1px solid #ffffff1f;font-size:12px;font-weight:800;color:#ffffffde}
.fyp .fyp-ch span b{color:#c6ff3d}
.fyp .fyp-go{position:relative;display:flex;align-items:center;justify-content:center;gap:8px;padding:12px;border-radius:15px;background:#c6ff3d;color:#0e1310;font-weight:900;font-size:15px}
.fyp .fyp-go svg{width:18px;height:18px}
"""

SHIELD = ('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">'
          '<path d="M12 3l7 3v5c0 4.5-3 8.3-7 10-4-1.7-7-5.5-7-10V6z"/><path d="M9 12l2 2 4-4"/></svg>')
ARROW = ('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round">'
         '<path d="M5 12h14M13 6l6 6-6 6"/></svg>')


def promo(g, tag="button", attrs=""):
    """The Fantasy entry card, the same on the website and in the Mini App."""
    from html import escape as e
    chips = (f'<span><b>100M</b> {e(g["budget"])}</span><span><b>15</b> {e(g["squad"])}</span>'
             f'<span><b>5</b> {e(g["leagues"])}</span><span>⚡ {e(g["t_points"])} LIVE</span>')
    return (f'<{tag} class="fyp" {attrs}><i class="fyp-pi" aria-hidden="true"></i><span class="fyp-hd"><span class="fyp-bd">{SHIELD}</span>'
            f'<span><span class="fyp-k">{e(g["sub_short"])}</span><span class="fyp-t">{e(g["page_title"])}</span></span></span>'
            f'<span class="fyp-ch">{chips}</span><span class="fyp-go">{e(g["home_cta"])} <span style="display:inline-flex;transform:scaleX(var(--fy-dir,1))">{ARROW}</span></span></{tag}>')
