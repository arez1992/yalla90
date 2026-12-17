"""Fans' Player of the Week: a vote among the top 5 of the latest published global Awards week.

Candidates come only from the published Awards (real match ratings). One vote per account per week, final.
Vote shares are shown only after voting, so early votes don't steer the rest.
"""
import awards

SCHEMA = """CREATE TABLE IF NOT EXISTS potw_votes (
 week TEXT NOT NULL, user_id INT NOT NULL, account_created TEXT NOT NULL, player TEXT NOT NULL, created TEXT NOT NULL,
 PRIMARY KEY(week, user_id, account_created));"""
CANDIDATES = 5
PHOTO = "https://media.api-sports.io/football/players/%s.png"


class VoteError(Exception):
    def __init__(self, status, key):
        super().__init__(key)
        self.status, self.key = status, key


def ensure(c):
    c.executescript(SCHEMA)


def candidates(c):
    data = awards.load(c)
    if not data:
        return None, []
    rows = ((data.get("scopes") or {}).get("global") or {}).get("ranking") or []
    out = [{"id": str(p["id"]), "name": p["name"], "team": p.get("team_name") or "", "logo": p.get("logo"),
            "photo": PHOTO % p["id"] if str(p["id"]).isdigit() else None,
            "score": p.get("score"), "g": p.get("g"), "a": p.get("a"), "matches": p.get("matches")} for p in rows[:CANDIDATES]]
    return data["week"], out


def mine(c, week, user):
    if not user:
        return None
    r = c.execute("SELECT player FROM potw_votes WHERE week=? AND user_id=? AND account_created=?",
                  (week, user["id"], user["created"])).fetchone()
    return r[0] if r else None


def state(c, user=None):
    ensure(c)
    week, cands = candidates(c)
    if not week:
        return {"week": None, "candidates": []}
    my = mine(c, week, user)
    out = {"week": week, "candidates": cands, "mine": my}
    if my:
        counts = dict(c.execute("SELECT player,COUNT(*) FROM potw_votes WHERE week=? GROUP BY player", (week,)).fetchall())
        total = sum(counts.values())
        out["total"] = total
        for p in cands:
            n = counts.get(p["id"], 0)
            p["votes"], p["pct"] = n, round(n * 100 / total) if total else 0
    return out


def vote(c, user, player, now):
    ensure(c)
    week, cands = candidates(c)
    if not week:
        raise VoteError(409, "no_week")
    if str(player) not in {p["id"] for p in cands}:
        raise VoteError(400, "bad_player")
    if mine(c, week, user):
        raise VoteError(409, "already")
    c.execute("INSERT INTO potw_votes(week,user_id,account_created,player,created) VALUES(?,?,?,?,?)",
              (week, user["id"], user["created"], str(player), now.isoformat()))
    return state(c, user)


# ---------------------------------------------------------------- one vote widget for the website and the Mini App
import json as _json
from pathlib import Path as _Path

COPY = _json.loads((_Path(__file__).parent / "langpacks" / "potw.json").read_text(encoding="utf-8"))


def strings(lang):
    return COPY.get("ku" if lang == "ckb" else lang) or COPY["en"]


CSS = """
.pw{display:grid;gap:8px}.pw-h{font-weight:900;font-size:18px}.pw-s{opacity:.75;font-size:13.5px;margin:2px 0 8px}
.pw-c{display:flex;align-items:center;gap:12px;padding:10px;border-radius:14px;border:1px solid #8884;position:relative;overflow:hidden}
.pw-c img.ph,.pw-c .ph{width:50px;height:50px;border-radius:50%;object-fit:cover;background:#e9eeeb;flex:none;display:grid;place-items:center;font-weight:900;color:#2b3a31}
.pw-c .nm{font-weight:900}.pw-c .tm{opacity:.65;font-size:12px}.pw-c .bt{margin-inline-start:auto;border:0;border-radius:12px;padding:9px 14px;white-space:nowrap;flex:none;background:#2faf62;color:#fff;font:inherit;font-weight:900;cursor:pointer}
.pw-c .bar{position:absolute;inset:0;background:#2faf621f;transform-origin:left;z-index:0}.pw-c>*:not(.bar){position:relative;z-index:1}
[dir=rtl] .pw-c .bar{transform-origin:right}.pw-c.me{border-color:#2faf62}.pw-c .pc{margin-inline-start:auto;font-weight:900;font-size:17px}
.pw-n{text-align:center;opacity:.7;font-size:13px}.pw-go{display:block;width:100%;padding:12px;border-radius:12px;border:1px solid #8885;background:transparent;color:inherit;font:inherit;font-weight:800;cursor:pointer;margin-top:4px}
"""

JS = r"""window.Y90POTW=function(root,G,o){
const esc=s=>String(s==null?'':s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const f=(s,v)=>String(s).replace(/[{](\w+)[}]/g,(m,k)=>v[k]??m);
const pic=p=>p.photo&&/^https:[/][/]media[.]api-sports[.]io[/]/.test(p.photo)?'<img class="ph" loading="lazy" src="'+esc(p.photo)+'" alt="">':'<span class="ph">'+esc((p.name||'?')[0])+'</span>';
const line=p=>[p.g!=null?G.g+' '+p.g:'',p.a!=null?G.a+' '+p.a:'',p.score!=null?G.rating+' '+p.score:''].filter(Boolean).join(' · ');
function draw(s,msg){if(!s||!s.week||!s.candidates.length){root.innerHTML='';root.hidden=true;return}root.hidden=false;
  const done=!!s.mine;
  root.innerHTML='<div class="pw"><div class="pw-h">⭐ '+esc(G.title)+'</div><div class="pw-s">'+esc(G.sub)+' · '+esc(f(G.week,{w:+s.week.slice(-2)}))+'</div>'+
   s.candidates.map(p=>'<div class="pw-c'+(s.mine===p.id?' me':'')+'">'+(done?'<i class="bar" style="transform:scaleX('+(p.pct||0)/100+')"></i>':'')+pic(p)+
    '<div><div class="nm"><bdi>'+esc(p.name)+'</bdi>'+(s.mine===p.id?' ✓':'')+'</div><div class="tm"><bdi>'+esc(p.team)+'</bdi> · '+esc(line(p))+'</div></div>'+
    (done?'<span class="pc">'+(p.pct||0)+'%</span>':'<button class="bt" data-v="'+esc(p.id)+'">'+esc(o.signedIn()?G.vote:G.login)+'</button>')+'</div>').join('')+
   '<div class="pw-n">'+esc(msg||(done?f(G.votes,{n:s.total||0}):''))+'</div>'+(o.awards?'<button class="pw-go" id="pwa">🏆 '+esc(G.awards)+'</button>':'')+'</div>';
  root.querySelectorAll('[data-v]').forEach(b=>b.onclick=async()=>{if(!o.signedIn())return o.login();
    root.querySelectorAll('[data-v]').forEach(x=>x.disabled=true);
    try{const r=await o.api('/api/potw',{player:b.dataset.v});try{o.onEvent&&o.onEvent('potw_vote')}catch(e){}draw(r,G.voted)}
    catch(e){draw(s,G[String(e&&e.message)]||G.error)}});
  if(o.awards)root.querySelector('#pwa').onclick=o.awards}
o.api('/api/potw').then(s=>draw(s)).catch(()=>{root.hidden=true})};"""
