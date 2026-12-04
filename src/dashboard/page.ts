export const DASHBOARD_HTML = `<!doctype html><html lang="ckb" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Yalla 90 – داشبۆرد</title>
<style>
body{margin:0;background:#0A0D0A;color:#eef2ea;font-family:system-ui,sans-serif}
header{display:flex;justify-content:space-between;align-items:center;padding:16px 24px;border-bottom:1px solid #253021}
h1{margin:0;font-size:22px}h1 span{color:#7CE21A}
.filters{display:flex;gap:8px;flex-wrap:wrap}
.filters button,.act button{background:#151A14;color:#eef2ea;border:1px solid #2d3a29;border-radius:8px;padding:8px 14px;font:inherit;cursor:pointer;min-height:40px}
.filters button.on{background:#7CE21A;color:#0A0D0A;border-color:#7CE21A}
main{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:16px;padding:24px}
.card{background:#121711;border:1px solid #253021;border-radius:12px;overflow:hidden;display:flex;flex-direction:column}
.card img{width:100%;aspect-ratio:4/5;object-fit:cover;background:#1b2219}
.body{padding:12px;display:flex;flex-direction:column;gap:8px;font-size:14px}
.st{font-weight:700}.st.published{color:#7CE21A}.st.failed{color:#ff8a7a}.st.stopped{color:#c9c9c9}
.cap{white-space:pre-wrap;color:#c9d1c4;max-height:120px;overflow:auto}
.act{display:flex;gap:8px;flex-wrap:wrap}.err{color:#ff8a7a;font-size:12px}
</style></head><body>
<header><h1>YALLA<span>90</span> · داشبۆرد</h1>
<div class="filters" id="f"></div></header>
<main id="list"></main>
<script>
const S={'':'هەموو','queued':'لە ڕیزدا','ready':'ئامادە','published':'بڵاوکراوە','failed':'سەرنەکەوتوو','stopped':'ڕاگیراو'};
let cur='';
function esc(s){return String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))}
function filters(){document.getElementById('f').innerHTML=Object.entries(S).map(([k,v])=>'<button class="'+(k===cur?'on':'')+'" data-k="'+k+'">'+v+'</button>').join('');
document.querySelectorAll('#f button').forEach(b=>b.onclick=()=>{cur=b.dataset.k;load()})}
async function act(id,a){await fetch('/api/posts/'+id+'/'+a,{method:'POST'});load()}
async function load(){filters();const r=await fetch('/api/posts?status='+cur);const posts=await r.json();
document.getElementById('list').innerHTML=posts.map(p=>'<div class="card">'+(p.image_key?'<img src="/media/'+esc(p.image_key)+'" alt="">':'')+
'<div class="body"><div><span class="st '+esc(p.status)+'">'+esc(S[p.status]||p.status)+'</span> · '+esc(p.kind)+' · '+esc(p.created_at)+'</div>'+
(p.caption_ku?'<div class="cap">'+esc(p.caption_ku)+'</div>':'<div class="cap">'+esc(p.context)+'</div>')+
(p.error?'<div class="err">'+esc(p.error)+'</div>':'')+
'<div class="act">'+(['queued','ready'].includes(p.status)?'<button onclick="act('+p.id+',\\'stop\\')">ڕاگرتن</button>':'')+
(['failed','stopped'].includes(p.status)?'<button onclick="act('+p.id+',\\'retry\\')">دووبارە</button>':'')+'</div></div></div>').join('')}
load();setInterval(load,30000);
</script></body></html>`;
