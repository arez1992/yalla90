"""Wonderkids follow: signed-in fans follow young players; when a followed player's Talent Index rises by at least
RISE points since the last notification, the fan gets a Web Push notification (if they allowed notifications) and
sees the change in "My followed talents". Only real Talent Index values are used."""
import json
import sys
from html import escape

MAX_FOLLOWS = 50
RISE = 1.0

SCHEMA = """
CREATE TABLE IF NOT EXISTS wk_follows(user INTEGER NOT NULL, player INTEGER NOT NULL, base REAL, notified REAL,
    created TEXT, PRIMARY KEY(user, player));
CREATE INDEX IF NOT EXISTS wk_follows_player ON wk_follows(player);
CREATE TABLE IF NOT EXISTS wk_push(user INTEGER PRIMARY KEY, endpoint TEXT NOT NULL, p256dh TEXT NOT NULL, auth TEXT NOT NULL,
    lang TEXT NOT NULL DEFAULT 'en', fails INTEGER NOT NULL DEFAULT 0);
"""


def ensure(c):
    c.executescript(SCHEMA)


def ids(c, uid):
    ensure(c)
    return [r[0] for r in c.execute("SELECT player FROM wk_follows WHERE user=? ORDER BY created DESC", (uid,))]


def set_follow(c, uid, pid, on, idx, now):
    """Follow or unfollow one player. Returns the user's followed ids. Raises ValueError past MAX_FOLLOWS."""
    ensure(c)
    if on:
        n = c.execute("SELECT COUNT(*) FROM wk_follows WHERE user=?", (uid,)).fetchone()[0]
        if n >= MAX_FOLLOWS and not c.execute("SELECT 1 FROM wk_follows WHERE user=? AND player=?", (uid, pid)).fetchone():
            raise ValueError("too many")
        c.execute("INSERT OR IGNORE INTO wk_follows(user,player,base,notified,created) VALUES(?,?,?,?,?)", (uid, pid, idx, idx, now))
    else:
        c.execute("DELETE FROM wk_follows WHERE user=? AND player=?", (uid, pid))
    return ids(c, uid)


def set_push(c, uid, sub, lang):
    """Remember the fan's browser push subscription (validated like the club notifications)."""
    import webpush
    keys = (sub or {}).get("keys") or {}
    endpoint, p256dh, auth = (sub or {}).get("endpoint"), keys.get("p256dh"), keys.get("auth")
    if not (webpush.valid_endpoint(endpoint) and isinstance(p256dh, str) and isinstance(auth, str)):
        return False
    try:
        if len(webpush.unb64u(p256dh)) != 65 or len(webpush.unb64u(auth)) != 16:
            return False
    except (ValueError, TypeError):
        return False
    ensure(c)
    c.execute("INSERT INTO wk_push(user,endpoint,p256dh,auth,lang) VALUES(?,?,?,?,?) ON CONFLICT(user) DO UPDATE SET "
              "endpoint=excluded.endpoint,p256dh=excluded.p256dh,auth=excluded.auth,lang=excluded.lang,fails=0",
              (uid, endpoint, p256dh, auth, lang))
    return True


def mine_html(lang, c, uid, rows):
    """The fan's followed players with their current index and the change since they followed."""
    import wonderkids as wk
    ensure(c)
    by = {r["id"]: r for r in rows}
    items = []
    for pid, base in c.execute("SELECT player, base FROM wk_follows WHERE user=? ORDER BY created DESC", (uid,)):
        r = by.get(pid)
        if not r:
            continue
        ch = ""
        if base is not None and abs(r["idx"] - base) >= 0.1:
            up = r["idx"] > base
            ch = (f'<u class="{"up" if up else "dn"}" dir="ltr">{"▲" if up else "▼"} {abs(r["idx"] - base):.1f}</u>'
                  f'<small>{escape(wk.tr(lang, "since_follow"))}</small>')
        href = wk._player_href(lang, r)
        tag, attr = ("a", f' href="{escape(href, quote=True)}" data-ln="hub"') if href else ("div", "")
        items.append(f'<{tag}{attr}>{wk._photo(r)}<b><bdi>{escape(r["name"])}</bdi></b><small><bdi>{escape(r["team_name"])}</bdi></small>'
                     f'<em class="{r["cls"]}">{r["idx"]:.1f}</em>{ch}</{tag}>')
    if not items:
        return ""
    return (f'<section class="wk-card"><h2>{wk.STAR}{escape(wk.tr(lang, "my_follows"))}</h2>'
            f'<div class="wk-rise wk-mine">{"".join(items)}</div></section>')


def notify(c, rows, subject, origin=""):
    """Push a notification for every followed player whose index rose RISE+ since the last one. Returns how many were sent."""
    import webpush
    import wonderkids as wk
    ensure(c)
    by = {r["id"]: r for r in rows if r.get("official")}
    sent = 0
    pending = c.execute("SELECT f.user, f.player, f.notified, p.endpoint, p.p256dh, p.auth, p.lang FROM wk_follows f "
                        "LEFT JOIN wk_push p ON p.user=f.user").fetchall()
    for uid, pid, notified, endpoint, p256dh, auth, lang in pending:
        r = by.get(pid)
        if not r:
            continue
        if notified is None or r["idx"] < notified:            # fell back: measure the next rise from here
            c.execute("UPDATE wk_follows SET notified=? WHERE user=? AND player=?", (r["idx"], uid, pid))
            continue
        if r["idx"] - notified < RISE:
            continue
        c.execute("UPDATE wk_follows SET notified=? WHERE user=? AND player=?", (r["idx"], uid, pid))
        if not endpoint:
            continue
        lang = lang or "en"
        url = origin + (wk._player_href(lang, r) or wk.path(lang))
        msg = {"title": wk.tr(lang, "push_title", name=r["name"]),
               "body": wk.tr(lang, "push_body", a=f"{notified:.1f}", b=f'{r["idx"]:.1f}'),
               "url": url, "icon": wk.PHOTO % int(pid), "tag": f"wk-{pid}"}
        code = webpush.send({"endpoint": endpoint, "p256dh": p256dh, "auth": auth}, msg, subject)
        if code in (404, 410):
            c.execute("DELETE FROM wk_push WHERE user=?", (uid,))
        elif 200 <= code < 300:
            sent += 1
        else:
            c.execute("UPDATE wk_push SET fails=fails+1 WHERE user=?", (uid,))
    c.execute("DELETE FROM wk_push WHERE fails>=20")
    if sent:
        print(f"wonderkids push: {sent} sent", file=sys.stderr)
    return sent


# Shared by the Wonderkids pages and the player pages' talent card.
CSS = """
.wk-fl{flex:none;width:36px;height:36px;border-radius:50%;border:1px solid var(--line,#dde3de);background:var(--sf,#fff);color:#8a94a6;
font-size:18px;line-height:1;cursor:pointer;display:grid;place-items:center;padding:0}
.wk-fl[aria-pressed=true]{background:#c6ff3d;border-color:#c6ff3d;color:#0c100d}
.wk-flb{display:inline-flex;align-items:center;gap:8px;min-height:44px;padding:0 16px;border-radius:999px;border:0;cursor:pointer;
font:inherit;font-weight:900;font-size:14px;background:#ffffff1f;color:#fff}
.wk-flb[aria-pressed=true]{background:#c6ff3d;color:#0c100d}
.wk-pro .wk-flb{background:#0c100d;color:#c6ff3d;justify-self:start}.wk-pro .wk-flb[aria-pressed=true]{background:#c6ff3d;color:#0c100d}
.wk-mine em{font-style:normal;font-weight:900;font-size:14px;border-radius:999px;padding:2px 9px;background:var(--cc);color:#0c100d}
.wk-mine u.dn{color:#c0392b}
.wk-toast{position:fixed;inset-inline:16px;bottom:90px;z-index:95;background:#0c100d;color:#fff;border-radius:16px;padding:12px 14px;font-size:14px;
box-shadow:0 12px 30px #0006;text-align:center}
"""

JS = """<script>(()=>{if(window.__wkf)return;window.__wkf=1;const P=__P__,L=__L__,T=__T__;let tok=null;try{tok=localStorage.getItem('kp_tok')}catch(e){}
let mine=new Set();const paint=()=>document.querySelectorAll('[data-wkf]').forEach(b=>{const on=mine.has(+b.dataset.wkf);b.setAttribute('aria-pressed',on);
b.title=on?T[1]:T[0];if(b.classList.contains('wk-flb'))b.lastChild.textContent=' '+(on?T[1]:T[0]);else b.textContent=on?'★':'☆'});
const toast=m=>{const d=document.createElement('div');d.className='wk-toast';d.textContent=m;document.body.appendChild(d);setTimeout(()=>d.remove(),3500)};
const H=()=>({Authorization:'Bearer '+tok,'content-type':'application/json'});
const load=()=>tok&&fetch('/api/wonderkids/follows?lang='+L,{headers:H()}).then(r=>r.ok?r.json():null).then(j=>{if(!j)return;mine=new Set(j.ids);paint();
const m=document.getElementById('wkMine');if(m)m.innerHTML=j.html||''}).catch(()=>{});
async function pushSub(){try{if(!('serviceWorker'in navigator)||!('PushManager'in window)||!('Notification'in window))return null;
if(Notification.permission==='default'&&await Notification.requestPermission()!=='granted')return null;if(Notification.permission!=='granted')return null;
const r=await navigator.serviceWorker.ready;let s=await r.pushManager.getSubscription();if(!s){const k=await(await fetch('/api/push/key')).json();
const raw=atob(k.key.replace(/-/g,'+').replace(/_/g,'/'));s=await r.pushManager.subscribe({userVisibleOnly:true,applicationServerKey:Uint8Array.from(raw,c=>c.charCodeAt(0))})}
return s.toJSON()}catch(e){return null}}
document.addEventListener('click',async e=>{const b=e.target.closest('[data-wkf]');if(!b)return;e.preventDefault();e.stopPropagation();
if(!tok){try{localStorage.setItem('y90_return',location.pathname)}catch(_){}location.href=P+'/#login';return}
const id=+b.dataset.wkf,on=!mine.has(id);b.disabled=true;const sub=on?await pushSub():null;
try{const r=await fetch('/api/wonderkids/follow',{method:'POST',headers:H(),body:JSON.stringify({player:id,on,sub,lang:L})});
if(r.status===401){location.href=P+'/#login';return}const j=await r.json();if(r.ok){mine=new Set(j.ids);paint();if(on)toast(T[2]);load()}}catch(_){}b.disabled=false},true);
window.wkfPaint=paint;paint();load()})()</script>"""


def button(lang, pid, big=False):
    import wonderkids as wk
    if big:
        return f'<button type="button" class="wk-flb" data-wkf="{int(pid)}" aria-pressed="false">★ {escape(wk.tr(lang, "follow"))}</button>'
    return f'<button type="button" class="wk-fl" data-wkf="{int(pid)}" aria-pressed="false" aria-label="{escape(wk.tr(lang, "follow"), quote=True)}">☆</button>'


def assets(lang):
    import wonderkids as wk
    t = [wk.tr(lang, "follow"), wk.tr(lang, "following"), wk.tr(lang, "follow_hint")]
    return (f"<style>{CSS}</style>" + JS.replace("__P__", json.dumps(wk.prefix(lang))).replace("__L__", json.dumps(lang))
            .replace("__T__", json.dumps(t, ensure_ascii=False)))
