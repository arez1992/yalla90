"""Progressive Web App: manifest, service worker (offline + push), offline page and the small client script that
shows the install button and the "Follow club" notification buttons."""
import json
import sqlite3
from contextlib import closing
from pathlib import Path

from fastapi import HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response

HERE = Path(__file__).parent / "pwa"
VERSION = "y90-v2"

HEAD = ('<link rel="manifest" href="/manifest.webmanifest"><meta name="theme-color" content="#0b0f14">'
        '<link rel="apple-touch-icon" href="/pwa/apple-touch-icon.png"><meta name="apple-mobile-web-app-capable" content="yes">'
        '<meta name="apple-mobile-web-app-title" content="YALLA90"><script src="/pwa.js" defer></script>')

MANIFEST = {
    "name": "YALLA90 – Football analysis, results & news", "short_name": "YALLA90", "id": "/", "start_url": "/?source=pwa",
    "scope": "/", "display": "standalone", "background_color": "#0b0f14", "theme_color": "#0b0f14", "orientation": "portrait",
    "description": "Match analysis, live scores, results, news and transfers in 10 languages.",
    "categories": ["sports", "news"],
    "icons": [{"src": "/pwa/icon-192.png", "sizes": "192x192", "type": "image/png"},
              {"src": "/pwa/icon-512.png", "sizes": "512x512", "type": "image/png"},
              {"src": "/pwa/maskable-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"}],
    "shortcuts": [{"name": "Analysis", "url": "/analysis", "icons": [{"src": "/pwa/icon-192.png", "sizes": "192x192"}]},
                  {"name": "News", "url": "/news", "icons": [{"src": "/pwa/icon-192.png", "sizes": "192x192"}]},
                  {"name": "Transfers", "url": "/transfers", "icons": [{"src": "/pwa/icon-192.png", "sizes": "192x192"}]}],
}

SW = r"""const V="%s",OFF="/offline",PRE=[OFF,"/pwa/icon-192.png","/pwa/badge-96.png","/brand/yalla90-sm.webp","/favicon.ico"];
self.addEventListener("install",e=>{e.waitUntil(caches.open(V).then(c=>c.addAll(PRE)).then(()=>self.skipWaiting()))});
self.addEventListener("activate",e=>{e.waitUntil(caches.keys().then(k=>Promise.all(k.filter(x=>x!==V).map(x=>caches.delete(x)))).then(()=>self.clients.claim()))});
self.addEventListener("fetch",e=>{const r=e.request,u=new URL(r.url);
 if(r.method!=="GET"||u.origin!==location.origin||u.pathname.startsWith("/api/")||u.pathname.startsWith("/admin"))return;
 if(r.mode==="navigate"){e.respondWith(fetch(r).then(res=>{if(res.ok&&!u.search){const cp=res.clone();caches.open(V).then(c=>c.put(r,cp))}return res})
   .catch(()=>caches.match(r).then(m=>m||caches.match(OFF))));return}
 if(/^\/(pwa|brand|team-logo|logo|favicon)/.test(u.pathname)||/\.(woff2|webp|png|svg)$/.test(u.pathname)){
   e.respondWith(caches.match(r).then(m=>m||fetch(r).then(res=>{if(res.ok){const cp=res.clone();caches.open(V).then(c=>c.put(r,cp))}return res})))}});
self.addEventListener("push",e=>{let d={};try{d=e.data.json()}catch(_){d={title:"YALLA90",body:e.data?e.data.text():""}}
 e.waitUntil(self.registration.showNotification(d.title||"YALLA90",{body:d.body||"",icon:d.icon||"/pwa/icon-192.png",badge:"/pwa/badge-96.png",
  tag:d.tag,renotify:true,data:{url:d.url||"/"}}))});
self.addEventListener("notificationclick",e=>{e.notification.close();const url=(e.notification.data||{}).url||"/";
 e.waitUntil(clients.matchAll({type:"window",includeUncontrolled:true}).then(ws=>{for(const w of ws){if(w.url.endsWith(url)&&"focus"in w)return w.focus()}return clients.openWindow(url)}))});
""" % VERSION

L = {
 "en": ("Install app", "Follow", "Following", "Get kick-off, goal and full-time alerts", "Notifications are blocked in your browser settings", "Tap Share, then “Add to Home Screen”"),
 "ckb": ("دابەزاندنی ئەپ", "فۆڵۆو", "فۆڵۆو دەکەیت", "ئاگادارکردنەوەی دەستپێک، گۆڵ و کۆتایی یاری وەربگرە", "ئاگادارکردنەوەکان لە ڕێکخستنی وێبگەڕەکەتدا داخراون", "Share دابگرە، پاشان «Add to Home Screen»"),
 "ar": ("تثبيت التطبيق", "متابعة", "تتابعه", "تنبيهات الانطلاق والأهداف ونهاية المباراة", "الإشعارات محظورة في إعدادات المتصفح", "اضغط مشاركة ثم «إضافة إلى الشاشة الرئيسية»"),
 "es": ("Instalar app", "Seguir", "Siguiendo", "Avisos de inicio, goles y final", "Las notificaciones están bloqueadas en tu navegador", "Pulsa Compartir y luego «Añadir a inicio»"),
 "pt": ("Instalar app", "Seguir", "Seguindo", "Alertas de início, gols e fim de jogo", "As notificações estão bloqueadas no navegador", "Toque em Compartilhar e depois «Adicionar à Tela de Início»"),
 "fr": ("Installer l'app", "Suivre", "Suivi", "Alertes coup d'envoi, buts et fin de match", "Les notifications sont bloquées dans le navigateur", "Touchez Partager puis « Sur l'écran d'accueil »"),
 "tr": ("Uygulamayı yükle", "Takip et", "Takip ediliyor", "Başlama, gol ve maç sonu bildirimleri", "Bildirimler tarayıcı ayarlarında engellenmiş", "Paylaş'a, sonra «Ana Ekrana Ekle»ye dokunun"),
 "fa": ("نصب اپ", "دنبال کردن", "دنبال می‌کنید", "اعلان شروع، گل و پایان بازی", "اعلان‌ها در تنظیمات مرورگر مسدود است", "روی اشتراک‌گذاری و سپس «افزودن به صفحه اصلی» بزنید"),
 "id": ("Pasang aplikasi", "Ikuti", "Diikuti", "Notifikasi kick-off, gol dan akhir laga", "Notifikasi diblokir di pengaturan browser", "Ketuk Bagikan lalu «Tambah ke Layar Utama»"),
 "hi": ("ऐप इंस्टॉल करें", "फ़ॉलो करें", "फ़ॉलो कर रहे हैं", "किक-ऑफ़, गोल और फ़ुल-टाइम अलर्ट", "ब्राउज़र सेटिंग में सूचनाएँ बंद हैं", "शेयर दबाएँ, फिर “होम स्क्रीन में जोड़ें”"),
}

CLIENT = r"""(()=>{const L=%s,lang=(document.documentElement.lang||"en").split("-")[0],T=L[lang]||L.en,ls={get(k){try{return localStorage.getItem(k)}catch(e){return null}},set(k,v){try{localStorage.setItem(k,v)}catch(e){}}};
const css=document.createElement("style");css.textContent=`.y9-inst{position:fixed;inset-inline-end:14px;bottom:calc(14px + env(safe-area-inset-bottom));z-index:60;display:flex;align-items:center;gap:8px;
padding:10px 12px 10px 14px;border-radius:999px;background:#0b0f14;color:#fff;font:700 13.5px/1 system-ui,sans-serif;box-shadow:0 10px 30px #0005;border:1px solid #ffffff22}
.y9-inst img{width:24px;height:24px;border-radius:7px}.y9-inst button{all:unset;cursor:pointer}.y9-inst .x{opacity:.6;padding:0 4px;font-size:16px}
.y9-tip{position:fixed;inset-inline:14px;bottom:calc(70px + env(safe-area-inset-bottom));z-index:60;background:#0b0f14;color:#fff;padding:12px 14px;border-radius:14px;font:600 13.5px/1.4 system-ui}
.y9-follow{display:inline-flex;align-items:center;gap:6px;padding:9px 16px;border-radius:999px;border:1px solid var(--acc,#00875a);background:var(--acc,#00875a);color:#fff;font-weight:800;font-size:13.5px;cursor:pointer}
.y9-follow.on{background:transparent;color:var(--acc,#00875a)}.y9-follow small{display:block;font-weight:600;font-size:11px;opacity:.8}`;document.head.appendChild(css);
let seen=0;const beacon=()=>{if(seen||document.visibilityState!=="visible")return;seen=1;try{navigator.sendBeacon("/api/v/seen")}catch(e){}};
addEventListener("load",()=>setTimeout(beacon,3000));document.addEventListener("visibilitychange",()=>{if(document.visibilityState==="visible")setTimeout(beacon,3000)});
let reg=null;if("serviceWorker"in navigator)addEventListener("load",()=>navigator.serviceWorker.register("/sw.js").then(r=>reg=r).catch(()=>{}));
const standalone=matchMedia("(display-mode: standalone)").matches||navigator.standalone;let deferred=null;
function chip(onClick){if(standalone||ls.get("y90_inst_x")||document.querySelector(".y9-inst"))return;const d=document.createElement("div");d.className="y9-inst";
 d.innerHTML=`<img src="/pwa/icon-192.png" alt=""><button class="go"></button><button class="x" aria-label="×">×</button>`;d.querySelector(".go").textContent=T[0];
 d.querySelector(".go").onclick=onClick;d.querySelector(".x").onclick=()=>{ls.set("y90_inst_x","1");d.remove();document.querySelector(".y9-tip")?.remove()};
 setTimeout(()=>document.body.appendChild(d),4000)}
const plat=/iphone|ipad|ipod/i.test(navigator.userAgent)?"ios":/android/i.test(navigator.userAgent)?"android":"desktop";
const pev=(e,extra)=>{try{navigator.sendBeacon("/api/pwa/event",new Blob([JSON.stringify(Object.assign({e,p:plat},extra||{}))],{type:"application/json"}))}catch(x){}};
if(standalone){const d=new Date().toISOString().slice(0,10);if(ls.get("y90_app_day")!==d){const first=!ls.get("y90_app_seen");ls.set("y90_app_day",d);ls.set("y90_app_seen","1");pev("launch",{first})}}
addEventListener("appinstalled",()=>pev("installed"));
addEventListener("beforeinstallprompt",e=>{e.preventDefault();deferred=e;chip(async()=>{pev("prompt");deferred.prompt();const c=await deferred.userChoice;pev(c&&c.outcome==="accepted"?"accepted":"dismissed");deferred=null;document.querySelector(".y9-inst")?.remove()})});
if(/iphone|ipad|ipod/i.test(navigator.userAgent)&&!standalone)chip(()=>{if(document.querySelector(".y9-tip"))return;const t=document.createElement("div");t.className="y9-tip";t.textContent="⬆️ "+T[5];document.body.appendChild(t);setTimeout(()=>t.remove(),7000)});
const key=s=>{const p="=".repeat((4-s.length%%4)%%4),b=atob((s+p).replace(/-/g,"+").replace(/_/g,"/"));return Uint8Array.from([...b].map(c=>c.charCodeAt(0)))};
const followed=()=>{try{return JSON.parse(ls.get("y90_follow")||"[]")}catch(e){return[]}};
async function sync(teams){const r=reg||await navigator.serviceWorker.ready;let sub=await r.pushManager.getSubscription();
 if(!teams.length){if(sub){await fetch("/api/push/unsubscribe",{method:"POST",headers:{"content-type":"application/json"},body:JSON.stringify({endpoint:sub.endpoint})});await sub.unsubscribe()}return true}
 if(!sub){const k=await (await fetch("/api/push/key")).json();sub=await r.pushManager.subscribe({userVisibleOnly:true,applicationServerKey:key(k.key)})}
 const res=await fetch("/api/push/subscribe",{method:"POST",headers:{"content-type":"application/json"},body:JSON.stringify({subscription:sub.toJSON(),teams,lang:lang==="ckb"?"ku":lang})});return res.ok}
function paint(b){const on=followed().includes(b.dataset.follow);b.classList.toggle("on",on);b.innerHTML=(on?"🔔 ":"🔕 ")+"<span></span>";b.querySelector("span").textContent=on?T[2]:T[1];b.title=T[3]}
document.addEventListener("DOMContentLoaded",()=>{document.querySelectorAll("[data-follow]").forEach(b=>{
 if(!("serviceWorker"in navigator)||!("PushManager"in window)||!("Notification"in window)){b.remove();return}paint(b);
 b.onclick=async()=>{const id=b.dataset.follow;let list=followed();const on=list.includes(id);
  if(!on){if(Notification.permission==="denied"){alert(T[4]);return}const p=await Notification.requestPermission();if(p!=="granted")return;list=[...new Set([...list,id])].slice(-30)}
  else list=list.filter(x=>x!==id);b.disabled=true;try{if(await sync(list))ls.set("y90_follow",JSON.stringify(list))}catch(e){}b.disabled=false;paint(b)}})});
})();""" % json.dumps(L, ensure_ascii=False)

OFFLINE = """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>YALLA90 · Offline</title><meta name="robots" content="noindex"><meta name="theme-color" content="#0b0f14">
<style>body{margin:0;min-height:100vh;display:grid;place-items:center;background:#0b0f14;color:#fff;font:16px/1.5 system-ui,sans-serif;text-align:center;padding:24px}
img{width:120px;height:120px;border-radius:50%}h1{font-size:22px;margin:18px 0 6px}p{color:#aab3bf;margin:0 0 20px}
button{all:unset;cursor:pointer;background:#c6f700;color:#0b0f14;font-weight:800;padding:12px 22px;border-radius:999px}</style>
<div><img src="/pwa/favicon-192.png" alt="YALLA90"><h1 id="h">You're offline</h1><p id="p">Check your connection — your last visited pages still open.</p>
<button id="b" onclick="location.reload()">Try again</button></div>
<script>const T={ar:["أنت غير متصل","تحقق من الاتصال — الصفحات التي زرتها مؤخرًا ما زالت متاحة.","إعادة المحاولة"],
ckb:["ئینتەرنێت نییە","پەیوەندییەکەت بپشکنە — ئەو پەڕانەی پێشتر کردووتەوە هێشتا دەکرێنەوە.","دووبارە هەوڵبدەوە"],
es:["Sin conexión","Revisa tu conexión: las páginas visitadas siguen disponibles.","Reintentar"],pt:["Você está offline","Verifique a conexão — as páginas visitadas continuam disponíveis.","Tentar de novo"],
fr:["Vous êtes hors ligne","Vérifiez la connexion — les pages déjà vues restent disponibles.","Réessayer"],tr:["Çevrimdışısınız","Bağlantınızı kontrol edin — son ziyaret edilen sayfalar açılabilir.","Tekrar dene"],
fa:["آفلاین هستید","اتصال را بررسی کنید — صفحه‌های بازدیدشده همچنان باز می‌شوند.","تلاش دوباره"],id:["Anda sedang offline","Periksa koneksi — halaman yang pernah dibuka tetap tersedia.","Coba lagi"],
hi:["आप ऑफ़लाइन हैं","कनेक्शन जाँचें — हाल में खोले पेज अभी भी खुलेंगे।","फिर कोशिश करें"]};
const l=(navigator.language||"en").toLowerCase().replace("ku","ckb").split("-")[0],t=T[l];if(t){h.textContent=t[0];p.textContent=t[1];b.textContent=t[2];if(["ar","ckb","fa"].includes(l))document.dir="rtl"}</script></html>"""


def install(app, db_path, origin, languages):
    import webpush

    @app.get("/manifest.webmanifest", include_in_schema=False)
    def manifest():
        return Response(json.dumps(MANIFEST, ensure_ascii=False), media_type="application/manifest+json",
                        headers={"Cache-Control": "public, max-age=86400"})

    @app.get("/sw.js", include_in_schema=False)
    def service_worker():
        return Response(SW, media_type="text/javascript", headers={"Cache-Control": "no-cache", "Service-Worker-Allowed": "/"})

    @app.get("/pwa.js", include_in_schema=False)
    def client():
        return Response(CLIENT, media_type="text/javascript", headers={"Cache-Control": "public, max-age=3600"})

    @app.get("/offline", include_in_schema=False)
    def offline():
        return Response(OFFLINE, media_type="text/html", headers={"Cache-Control": "public, max-age=86400"})

    @app.get("/pwa/{name}", include_in_schema=False)
    def asset(name: str):
        f = HERE / name
        if "/" in name or not name.endswith(".png") or not f.is_file():
            raise HTTPException(404)
        return FileResponse(f, media_type="image/png", headers={"Cache-Control": "public, max-age=604800"})

    @app.get("/api/push/key", include_in_schema=False)
    def push_key():
        return {"key": webpush.public_key()}

    @app.post("/api/push/subscribe", include_in_schema=False)
    async def push_subscribe(request: Request):
        raw = await request.body()
        if len(raw) > 4096:
            raise HTTPException(413)
        try:
            body = json.loads(raw)
            lang = body.get("lang") if body.get("lang") in languages else "en"
            from datetime import datetime, timezone
            with closing(sqlite3.connect(db_path(), timeout=10)) as c, c:
                if c.execute("SELECT COUNT(*) FROM sqlite_master WHERE name='push_subs'").fetchone()[0] and \
                        c.execute("SELECT COUNT(*) FROM push_subs").fetchone()[0] > 200000:
                    raise HTTPException(503)
                teams = webpush.subscribe(c, body, lang, datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
        except (ValueError, AttributeError, TypeError):
            raise HTTPException(400, "invalid subscription")
        return JSONResponse({"ok": True, "teams": teams})

    @app.post("/api/push/unsubscribe", include_in_schema=False)
    async def push_unsubscribe(request: Request):
        try:
            endpoint = (json.loads(await request.body()) or {}).get("endpoint")
        except ValueError:
            raise HTTPException(400)
        if isinstance(endpoint, str):
            with closing(sqlite3.connect(db_path(), timeout=10)) as c, c:
                webpush.unsubscribe(c, endpoint)
        return {"ok": True}
