"""Social accounts, evidence-bound editorial workflow and fail-closed publishing."""
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo
from hashlib import sha256
from pathlib import Path
import json
import os
import re
import sqlite3
import shutil
import struct
import subprocess

import archive_policy
import seo

from . import core, providers, social_provider

PLATFORMS = ("facebook","instagram","buffer")
MODES = ("disabled","draft","manual","automatic")
CATEGORY = "verified_result"
STEPS = {"draft":("QA","validated"),"validated":("CRO","reviewed")}
LIVE_STATES = {"publishing","checking"}
POLICY_DAYS = timedelta(days=30)
LANGUAGES = tuple(seo.LANGUAGES)
WORDS = {
    "en":"Verified final result", "ku":"ئەنجامی کۆتایی پشتڕاستکراوە", "ar":"النتيجة النهائية المؤكدة",
    "es":"Resultado final verificado","pt":"Resultado final confirmado","fr":"Résultat final vérifié",
    "tr":"Doğrulanmış maç sonucu","fa":"نتیجه نهایی تأییدشده","id":"Hasil akhir terverifikasi","hi":"सत्यापित अंतिम परिणाम",
}
SAFE_TAGS = frozenset(("#yalla90","#football","#matchresult","#كرة_القدم","#تۆپی_پێ"))


def platform_of(value):
    if value not in PLATFORMS:
        raise core.Issue("Unknown social platform")
    return value


def identifier(value):
    if value in (None,""):
        return None
    try:
        return social_provider.safe_id(value)
    except social_provider.DeliveryError:
        raise core.Issue("Invalid account or channel identifier") from None


def public_accounts(db):
    rows=[]
    for item in db.execute("SELECT platform,credential IS NOT NULL AS configured,account,organization,"
                           "name,mode,checks,checked,categories FROM social_accounts ORDER BY platform"):
        row=dict(item)
        row["checks"]=core.decode(row["checks"]) or {}
        row["categories"]=core.decode(row["categories"])
        if not row["checked"] or row["checked"]<core.stamp(core.clock()-timedelta(days=1)):
            if row["checks"]:
                row["checks"]["identity"]="stale"
        rows.append(row)
    return rows


def status(db):
    def decode_fields(row, fields):
        out=dict(row)
        for field in fields:
            out[field]=core.decode(out[field])
        return out
    posts=[decode_fields(r,("hashtags","media")) for r in db.execute(
        "SELECT p.*, e.category FROM social_posts p JOIN social_events e ON p.event=e.id ORDER BY p.created DESC LIMIT 100")]
    metrics=[]
    for row in db.execute("SELECT m.* FROM social_metrics m WHERE m.id=(SELECT MAX(id) FROM social_metrics "
                          "WHERE platform=m.platform AND post IS m.post) ORDER BY id DESC LIMIT 100"):
        entry=decode_fields(row,("metrics",))
        if entry["status"]=="verified" and entry["measured"]<core.stamp(core.clock()-timedelta(hours=24)):
            entry["status"]="stale"
        metrics.append(entry)
    return {"accounts":public_accounts(db),"posts":posts,
            "metrics":metrics,"moves":[dict(r) for r in db.execute("SELECT * FROM social_moves ORDER BY id DESC LIMIT 60")],
            "counts":{r[0]:r[1] for r in db.execute("SELECT state,COUNT(*) FROM social_posts GROUP BY state")},
            "live_runtime":os.environ.get("CORPORATE_SOCIAL_PUBLISH")=="1"}


def account(db, name):
    return db.execute("SELECT * FROM social_accounts WHERE platform=?",(platform_of(name),)).fetchone()


def verified_event(root, fixture_id, now=None, *, include_ids=False, league=False):
    now=now or core.clock()
    if not seo.MATCH_ID.fullmatch(fixture_id):
        raise core.Issue("Invalid football fixture")
    path=Path(os.environ.get("PUBLIC_DIR",str(Path(root)/"public")))/"data.json"
    try:
        if path.stat().st_size>5*1024*1024:
            raise ValueError
        data=json.loads(path.read_bytes())
        eligible=[r for r in data["past"] if str(r.get("id"))==fixture_id and archive_policy.eligible(r,now)]
        if len(eligible)!=1:
            raise ValueError
        row=eligible[0]
        settlement=row["settlement"]
        # Nothing from the private archive or prediction probability fields is used.
        names=[]
        for key in ("hk","ak"):
            team=data["teams"][row[key]]
            names.append(core.short(team[0],90))
        score=[row["hg"],row["ag"]]
        if type(score[0]) is not int or type(score[1]) is not int or min(score)<0:
            raise ValueError
        return {"fixture":fixture_id,"home":names[0],"away":names[1],
                "score":score,"kickoff":row["kickoff"],"terminal_status":settlement["status"],
                **({"home_id":str(row["hk"]),"away_id":str(row["ak"])} if include_ids else {}),
                **({"competition":str(row["league"])} if include_ids and
                   str(row.get("league")) in data.get("leagues",{}) else {}),
                **({"league_name":core.short(str((data.get("leagues",{}).get(str(row.get("league"))) or {}).get("name") or ""),90)}
                   if league else {})}
    except (OSError,ValueError,KeyError,TypeError):
        raise core.Issue("Only uniquely verified and settled public results can be drafted",409) from None


def jpeg_size(path):
    with path.open("rb") as stream:
        if stream.read(2)!=b"\xff\xd8":
            raise core.Issue("Media is not a JPEG")
        while stream.tell()<65536:
            marker=stream.read(2)
            if len(marker)!=2 or marker[0]!=255 or marker[1] in (218,217):
                break
            if marker[1]==255:
                stream.seek(-1,1)
                continue
            size=int.from_bytes(stream.read(2),"big")
            if size<2:
                break
            if marker[1] in (192,193,194):
                body=stream.read(5)
                if len(body)==5:
                    return struct.unpack(">HH",body[1:])[::-1]
                break
            stream.seek(size-2,1)
    raise core.Issue("JPEG dimensions could not be verified")


def probe_tiktok_video(item):
    probe=shutil.which("ffprobe")
    try:
        if not probe or item.suffix.lower()!=".mp4" or not 1024<=item.stat().st_size<=64*1024*1024:
            raise ValueError
        run=subprocess.run([probe,"-v","error","-protocol_whitelist","file","-show_entries",
                            "format=duration,format_name:format_tags=major_brand:"
                            "stream=codec_type,codec_name,width,height,pix_fmt,r_frame_rate,avg_frame_rate,"
                            "sample_aspect_ratio,display_aspect_ratio:stream_tags=rotate:stream_side_data=rotation",
                            "-of","json",str(item)],timeout=4,capture_output=True,check=True)
        spec=json.loads(run.stdout)
        media_format=spec["format"]
        duration=float(media_format["duration"])
        brand=media_format.get("tags",{}).get("major_brand","").strip()
        videos=[stream for stream in spec["streams"] if stream.get("codec_type")=="video"]
        audio=[stream for stream in spec["streams"] if stream.get("codec_type")=="audio"]
        v,=videos
        if ("mp4" not in media_format["format_name"].split(",") or not brand or brand=="qt" or brand.startswith("3g")
                or (v["width"],v["height"])!=(1080,1920) or v["codec_name"]!="h264" or v["pix_fmt"]!="yuv420p"
                or v["r_frame_rate"]!="30/1" or v["avg_frame_rate"]!="30/1"
                or v["sample_aspect_ratio"]!="1:1" or v["display_aspect_ratio"]!="9:16"
                or float(v.get("tags",{}).get("rotate",0))!=0
                or any(float(side.get("rotation",0))!=0 for side in v.get("side_data_list",[]))
                or any(stream.get("codec_name")!="aac" for stream in audio)
                or not 3<=duration<=180):
            raise ValueError
    except (OSError,ValueError,KeyError,TypeError,AttributeError,subprocess.SubprocessError):
        raise core.Issue("Video must be an MP4 with 1080 × 1920 square pixels, 30 FPS, H.264 yuv420p and AAC if audio is present") from None
    return v["width"],v["height"],duration


def media_check(platform, supplied, docs):
    if not supplied:
        if platform!="facebook":
            raise core.Issue("This platform requires an authorized media asset")
        return None
    if not isinstance(supplied,dict) or supplied.get("authorized") is not True:
        raise core.Issue("Explicit existing media authorization required")
    rel=core.short(supplied.get("path"),220)
    root=Path(docs).resolve()
    item=(root/rel).resolve()
    if not re.fullmatch(r"[A-Za-z0-9._/-]+",rel) or rel.startswith("/") or not item.is_relative_to(root):
        raise core.Issue("Media must be an existing public asset")
    try:
        size=item.stat().st_size
        if not item.is_file():
            raise ValueError
    except (OSError,ValueError):
        raise core.Issue("Media file unavailable") from None
    suffix=item.suffix.lower()
    if platform!="buffer":
        if suffix not in (".jpg",".jpeg") or not 64<=size<=8*1024*1024:
            raise core.Issue("Use a JPEG no larger than eight MiB")
        width,height=jpeg_size(item)
        if not width or not height or platform=="instagram" and (
            not 320<=width<=1440 or not .8<=width/height<=1.91):
            raise core.Issue("JPEG dimensions do not meet publishing constraints")
        asset=None
    else:
        asset=identifier(supplied.get("buffer_asset"))
        if not asset:
            raise core.Issue("TikTok requires an authorized Buffer asset ID")
        probe_tiktok_video(item)
    hashed=sha256()
    with item.open("rb") as stream:
        while block:=stream.read(65536):
            hashed.update(block)
    return {"path":rel,"sha256":hashed.hexdigest(),"bytes":size,"buffer_asset":asset}


REPORTS="Match reports"      # campaign whose caption is the News report summary
ANALYSIS="match_analysis"    # category: the daily pre-match analyses (owner policy must include it)
ANALYSES="Match analyses"    # campaign for those posts
CATEGORIES=(CATEGORY,ANALYSIS)
ANALYSIS_WORDS={
    "en":("Match analysis","Form, team comparison, tactics and key players","Kick-off"),
    "ku":("شیکاری یاری","فۆڕم، بەراوردی تیمەکان، تاکتیک و یاریزانە کاریگەرەکان","دەستپێک"),
    "ar":("تحليل المباراة","الأداء، مقارنة الفريقين، التكتيك واللاعبون المؤثرون","الانطلاق"),
    "es":("Análisis del partido","Forma, comparación, táctica y jugadores clave","Inicio"),
    "pt":("Análise da partida","Forma, comparação, tática e jogadores-chave","Início"),
    "fr":("Analyse du match","Forme, comparaison, tactique et joueurs clés","Coup d'envoi"),
    "tr":("Maç analizi","Form, karşılaştırma, taktik ve kilit oyuncular","Başlama"),
    "fa":("تحلیل بازی","فرم، مقایسه دو تیم، تاکتیک و بازیکنان کلیدی","شروع"),
    "id":("Analisis laga","Performa, perbandingan tim, taktik dan pemain kunci","Kick-off"),
    "hi":("मैच विश्लेषण","फ़ॉर्म, टीम तुलना, रणनीति और मुख्य खिलाड़ी","किक-ऑफ़"),
}


def preview_event(root, fixture_id, now=None):
    """Evidence for a pre-match analysis post: one of today's published analyses, not yet kicked off."""
    import auto_analysis
    now=now or core.clock()
    if not seo.MATCH_ID.fullmatch(fixture_id):
        raise core.Issue("Invalid football fixture")
    path=Path(os.environ.get("PUBLIC_DIR",str(Path(root)/"public")))/"data.json"
    try:
        data=json.loads(path.read_bytes())
        rows=[m for m in data["matches"] if str(m.get("id"))==fixture_id]
        if len(rows)!=1 or fixture_id not in auto_analysis.picked_ids(data):
            raise ValueError
        m=rows[0]
        kickoff=datetime.fromisoformat(m["kickoff"].replace("Z","+00:00"))
        if kickoff<=now:
            raise ValueError
        names=[core.short(data["teams"][str(m[k])][0],90) for k in ("hk","ak")]
        league=core.short(str((data.get("leagues",{}).get(str(m.get("league"))) or {}).get("name") or ""),90)
        return {"fixture":fixture_id,"home":names[0],"away":names[1],"kickoff":m["kickoff"],"home_id":str(m["hk"]),
                "away_id":str(m["ak"]),"league_name":league}
    except (OSError,ValueError,KeyError,TypeError):
        raise core.Issue("Only today's published analyses before kick-off can be posted",409) from None


def analysis_caption(evidence, language):
    when=datetime.fromisoformat(evidence["kickoff"].replace("Z","+00:00"))
    def block(lang):
        t=ANALYSIS_WORDS[lang]
        return (f'🔎 {t[0]}: {evidence["home"]} vs {evidence["away"]}\n🏆 {evidence["league_name"]} · {t[2]} '
                f'{when:%d.%m.%Y %H:%M} UTC\n{t[1]}')
    parts=[block("en")]+([block(language)] if language!="en" else [])
    link=("" if language=="en" else "/lang/"+language)+"/analysis/match/"+evidence["fixture"]
    return "\n\n".join(parts)+"\n\n📊 yalla90.app"+link


def event_for(root, row_or_category, fixture):
    """Fresh evidence for a post, by its category."""
    if row_or_category==ANALYSIS:
        return preview_event(root,fixture)
    return verified_event(root,fixture,include_ids=True,league=True)


def report_summary(evidence, language):
    """The News report summary for a verified result, rebuilt from the published report at every stage.
    None unless the report exists, passed QA and matches the verified result exactly (teams by id and score)."""
    import news
    db_path=os.environ.get("DB_PATH")
    if not db_path:
        return None
    try:
        con=sqlite3.connect(f"file:{db_path}?mode=ro",uri=True,timeout=3)
        con.row_factory=sqlite3.Row
        try:
            f=news.report(con,evidence["fixture"])
        finally:
            con.close()
    except sqlite3.Error:
        return None
    if not f or news.check(f) or list(f["score"])!=list(evidence["score"]):
        return None
    ids=(evidence.get("home_id"),evidence.get("away_id"))
    if ids[0] and (str(f["home"]["id"]),str(f["away"]["id"]))!=(str(ids[0]),str(ids[1])):
        return None
    def block(lang):
        lines=["⚽ "+news.headline(f,lang)]
        lines+=[x for x in news.story(f,lang)[1:] if "YALLA90" not in x and "%" not in x][:3]   # half-time, scorers, red cards
        return "\n".join(lines)
    # English first; the league's own language underneath (once only when the league is English-speaking)
    parts=[block("en")]+([block(language)] if language!="en" else [])
    return "\n\n".join(parts)+"\n\n📊 yalla90.app"+news.path(language,f)


def tags_for(evidence):
    """Hashtags derived only from the verified result: the clubs and the competition."""
    out=[]
    for name in (evidence.get("home"),evidence.get("away"),evidence.get("league_name")):
        tag="#"+re.sub(r"[^\w]","",str(name or ""),flags=re.UNICODE)
        if 3<=len(tag)<=40 and tag not in out:
            out.append(tag)
    return out


def caption(evidence, language, tags, campaign=None):
    if campaign==ANALYSES:
        return analysis_caption(evidence,language)+("\n\n"+" ".join(tags) if tags else "")
    if campaign==REPORTS:
        summary=report_summary(evidence,language)
        if not summary:
            raise core.Issue("The News report is missing or does not match the verified result",409)
        return summary+("\n\n"+" ".join(tags) if tags else "")
    line=f'{WORDS[language]}\n{evidence["home"]} {evidence["score"][0]}–{evidence["score"][1]} {evidence["away"]}'
    return line+("\n"+" ".join(tags) if tags else "")


def move(db,post,role,stage,actor,*,previous=None,finished=True):
    row=db.execute("SELECT task,event FROM social_posts WHERE id=?",(post,)).fetchone()
    previous_task=row["task"]
    if previous_task:
        db.execute("UPDATE tasks SET state='completed',updated=?,validation='verified workflow transition' "
                   "WHERE id=? AND state NOT IN ('completed','failed','cancelled')",(core.stamp(),previous_task))
    task=core.create_task(db,{"role":role,"title":f"Social · {stage}",
                         "objective":"Review the verified result and publication workflow",
                         "sources":[row["event"],post]},actor,occurrence=f"social:{post}:{stage}")
    db.execute("UPDATE tasks SET state=?,updated=?,validation=? WHERE id=?",
               ("completed" if finished else "queued",core.stamp(),"verified workflow transition" if finished else None,task))
    db.execute("UPDATE social_posts SET task=?,updated=? WHERE id=?",(task,core.stamp(),post))
    db.execute("INSERT INTO social_moves(post,previous_role,next_role,stage,task,stamp,actor) VALUES(?,?,?,?,?,?,?)",
               (post,previous,role,stage,task,core.stamp(),actor))
    core.audit(db,actor,"social-"+stage,post)
    return task


def post_row(db, ident):
    row=db.execute("SELECT p.*,e.category,e.evidence FROM social_posts p JOIN social_events e ON p.event=e.id WHERE p.id=?",
                   (core.short(ident,64),)).fetchone()
    if row is None:
        raise core.Issue("Social post not found",404)
    return row


def publication_params(row, configured):
    return {"post":row["id"],"event":row["event"],"platform":row["platform"],"fingerprint":row["fingerprint"],
            "due":row["due"],"account":configured["account"],"organization":configured["organization"],
            "credential":core.digest(configured["credential"]),"category":row["category"]}


def current_policy(db, configured, row):
    mode=configured["mode"]
    checks=core.decode(configured["checks"]) or {}
    policy=db.execute("SELECT status,expires,params FROM approvals WHERE id=? AND action='social-policy'",
                      (configured["policy"],)).fetchone()
    if (mode not in ("manual","automatic") or not configured["account"] or not configured["credential"]
            or checks.get("identity")!="verified" or checks.get("publishing")!="verified"
            or not configured["checked"] or configured["checked"]<core.stamp(core.clock()-timedelta(days=1))
            or (checks.get("expires") and checks["expires"]<=core.stamp())
            or row["category"] not in core.decode(configured["categories"])
            or not policy or policy["status"]!="consumed" or policy["expires"]<=core.stamp()):
        raise core.Issue("Publishing identity, permission or approved policy is unavailable",409)
    params=core.decode(policy["params"])
    expected={"platform":configured["platform"],"account":configured["account"],
              "organization":configured["organization"],"credential":core.digest(configured["credential"]),
              "mode":mode,"categories":core.decode(configured["categories"])}
    if params!=expected:
        raise core.Issue("Publishing policy changed",409)
    return mode


def _normalize(text):
    return set(re.findall(r"[\w]+",text.casefold()))


def draft(db,p,actor,root,docs):
    name=platform_of(p.get("platform"))
    language=p.get("language")
    if language not in LANGUAGES:
        raise core.Issue("Unsupported content language")
    if db.execute("SELECT COUNT(*) FROM roles WHERE id IN ('CMO','EDITOR') AND enabled=1").fetchone()[0]!=2:
        raise core.Issue("Marketing and Editorial must be enabled",409)
    campaign=core.short(p.get("campaign","Match results"),90)
    category=ANALYSIS if campaign==ANALYSES else CATEGORY
    if category==ANALYSIS:
        evidence=preview_event(root,core.short(p.get("fixture"),64))
    else:
        evidence=verified_event(root,core.short(p.get("fixture"),64),include_ids=campaign==REPORTS,league=campaign==REPORTS)
    event=core.digest(["api-football",evidence["fixture"],category])
    due=core.instant(p.get("due"))
    if not core.stamp(core.clock()-timedelta(minutes=15))<=due<=core.stamp(core.clock()+timedelta(days=15)):
        raise core.Issue("Schedule must be near present time or within fifteen days")
    tags=p.get("hashtags",[])
    allowed=SAFE_TAGS|(frozenset(tags_for(evidence)+["#matchanalysis"]) if campaign in (REPORTS,ANALYSES) else frozenset())
    if not isinstance(tags,list) or len(tags)>8 or any(type(tag) is not str or tag not in allowed for tag in tags):
        raise core.Issue("Select supported hashtags")
    tags=list(dict.fromkeys(tags)) if campaign in (REPORTS,ANALYSES) else sorted(set(tags))
    media=media_check(name,p.get("media"),docs) if p.get("media") else None
    text=caption(evidence,language,tags,campaign)
    fingerprint=core.digest([name,language,text,media])
    existing=db.execute("SELECT id FROM social_posts WHERE event=? AND platform=?",(event,name)).fetchone()
    if existing:
        raise core.Issue("This event already has a post for this platform",409)
    for other in db.execute("SELECT caption,fingerprint FROM social_posts WHERE platform=? AND created>=?",
                            (name,core.stamp(core.clock()-timedelta(days=14)))):
        # Deterministic token similarity. Include both score values to avoid merging different results.
        left,right=_normalize(text),_normalize(other["caption"])
        if (fingerprint==other["fingerprint"] or left==right or
                len(left & right)/max(1,len(left | right))>=.94):
            raise core.Issue("A similar platform post already exists",409)
    db.execute("INSERT OR IGNORE INTO social_events VALUES(?,?,?,?)",
               (event,category,core.encode(evidence),core.stamp()))
    ident=core.digest([event,name])
    db.execute("INSERT INTO social_posts(id,event,platform,language,campaign,caption,hashtags,media,"
               "fingerprint,due,state,created,updated) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
               (ident,event,name,language,campaign,text,core.encode(tags),core.encode(media),
                fingerprint,due,"draft",core.stamp(),core.stamp()))
    move(db,ident,"CMO","campaign-planned",actor)
    move(db,ident,"EDITOR","draft-created",actor,previous="CMO")
    return {"id":ident}


def transition(db,operation,p,actor,root,docs):
    if operation=="credentials":
        name=platform_of(p.get("platform"))
        if p.get("confirm") is not True:
            raise core.Issue("Confirm credential change")
        cipher=None if p.get("remove") is True else providers.encrypt(p.get("key"))
        db.execute("UPDATE social_accounts SET credential=?,account=?,organization=?,name=NULL,mode='disabled',"
                   "checks=NULL,checked=NULL,categories='[]',policy=NULL WHERE platform=?",
                   (cipher,identifier(p.get("account")),identifier(p.get("organization")),name))
        core.audit(db,actor,"social-credentials-replaced" if cipher else "social-credentials-removed",name)
        return {"configured":bool(cipher)}
    if operation=="select-account":
        configured=account(db,p.get("platform"))
        checks=core.decode(configured["checks"]) or {}
        if configured["platform"]!="buffer" or p.get("confirm") is not True or not configured["credential"]:
            raise core.Issue("Confirm a Buffer organization or channel selection")
        org,selected=identifier(p.get("organization")),identifier(p.get("account"))
        if org not in {item["id"] for item in checks.get("organizations",[])}:
            raise core.Issue("Select a discovered organization")
        if selected and (org!=configured["organization"] or selected not in {item["id"] for item in checks.get("channels",[])}):
            raise core.Issue("Select a discovered TikTok channel for this organization")
        db.execute("UPDATE social_accounts SET account=?,organization=?,name=NULL,mode='disabled',checks=NULL,"
                   "checked=NULL,categories='[]',policy=NULL WHERE platform='buffer'",(selected,org))
        core.audit(db,actor,"social-account-selected","buffer")
        return {"mode":"disabled"}
    if operation=="policy":
        configured=account(db,p.get("platform"))
        mode=p.get("mode")
        if mode not in MODES:
            raise core.Issue("Invalid publication mode")
        name=configured["platform"]
        if mode in ("disabled","draft"):
            db.execute("UPDATE social_accounts SET mode=?,categories='[]',policy=NULL WHERE platform=?",(mode,name))
            core.audit(db,actor,"social-mode-"+mode,name)
            return {"mode":mode}
        wanted=p.get("categories")
        if (not isinstance(wanted,list) or not wanted or CATEGORY not in wanted or any(c not in CATEGORIES for c in wanted)
                or p.get("confirm") is not True or not configured["account"]):
            raise core.Issue("Confirm the explicitly permitted category and account")
        cats=[c for c in CATEGORIES if c in wanted]
        params={"platform":name,"account":configured["account"],"organization":configured["organization"],
                "credential":core.digest(configured["credential"]),"mode":mode,"categories":cats}
        if not p.get("approval"):
            # The owner may already have approved this exact policy: use it instead of opening a new request.
            for row in db.execute("SELECT id,params FROM approvals WHERE action='social-policy' AND status='approved' "
                                  "AND expires>? ORDER BY created DESC",(core.stamp(),)):
                if core.decode(row["params"])==params:
                    p=dict(p,approval=row["id"])
                    break
            else:
                pending=[r["id"] for r in db.execute("SELECT id,params FROM approvals WHERE action='social-policy' "
                         "AND status='pending' AND expires>?",(core.stamp(),)) if core.decode(r["params"])==params]
                if pending:
                    return {"approval":pending[0],"state":"waiting for owner approval"}
                return {"approval":core.request_approval(db,None,"social-policy",params,actor)}
        if not core.consume(db,p["approval"],"social-policy",params,core.clock()):
            raise core.Issue("Exact active policy approval required",409)
        db.execute("UPDATE social_accounts SET mode=?,categories=?,policy=? WHERE platform=?",
                   (mode,core.encode(cats),p["approval"],name))
        # The owner approves a publishing policy once a month, not every day.
        db.execute("UPDATE approvals SET expires=? WHERE id=?",(core.stamp(core.clock()+POLICY_DAYS),p["approval"]))
        core.audit(db,actor,"social-policy-activated",name)
        return {"mode":mode}
    if operation=="draft":
        return draft(db,p,actor,root,docs)
    row=post_row(db,p.get("id"))
    name=row["platform"]
    configured=account(db,name)
    if operation=="review":
        step=STEPS.get(row["state"])
        if not step or p.get("confirm") is not True:
            raise core.Issue("Review cannot be recorded from this state",409)
        evidence=(preview_event(root,core.decode(row["evidence"])["fixture"]) if row["category"]==ANALYSIS else
                  verified_event(root,core.decode(row["evidence"])["fixture"],include_ids=row["campaign"]==REPORTS,league=row["campaign"]==REPORTS))
        media=media_check(name,dict(core.decode(row["media"]),authorized=True) if core.decode(row["media"]) else None,docs)
        if core.digest([name,row["language"],caption(evidence,row["language"],core.decode(row["hashtags"]),row["campaign"]),media])!=row["fingerprint"]:
            raise core.Issue("The source evidence or asset changed",409)
        role,phase=step
        if not db.execute("SELECT enabled FROM roles WHERE id=?",(role,)).fetchone()[0]:
            raise core.Issue("Review department is disabled",409)
        db.execute("UPDATE social_posts SET state=? WHERE id=?",(phase,row["id"]))
        move(db,row["id"],role,phase,actor,previous="EDITOR" if role=="QA" else "QA")
        return {"state":phase}
    if operation=="schedule":
        if row["state"]!="reviewed":
            raise core.Issue("QA and compliance review are required",409)
        mode=current_policy(db,configured,row)
        params=publication_params(row,configured)
        policy_expiry=db.execute("SELECT expires FROM approvals WHERE id=?",(configured["policy"],)).fetchone()[0]
        if row["due"]>=policy_expiry:
            raise core.Issue("Schedule closer to the active policy window",409)
        if mode=="manual" and not p.get("approval"):
            req=db.execute("SELECT id FROM approvals WHERE action='social-publish' AND fingerprint=? "
                           "AND status IN ('pending','approved') AND expires>?",(core.digest(params),core.stamp())).fetchone()
            return {"approval":req[0] if req else core.request_approval(db,None,"social-publish",params,actor)}
        if mode=="manual" and not core.consume(db,p["approval"],"social-publish",params,core.clock()):
            raise core.Issue("Exact publication approval required",409)
        if row["due"]<core.stamp(core.clock()-timedelta(minutes=5)):
            raise core.Issue("The approved scheduling window already passed",409)
        stored=core.encode({"request":p.get("approval"),"policy":configured["policy"],"params":params})
        db.execute("UPDATE social_posts SET state='scheduled',approval=? WHERE id=?",(stored,row["id"]))
        move(db,row["id"],"COO","scheduled",actor,previous="CRO",finished=False)
        return {"state":"scheduled"}
    if operation=="cancel":
        if row["state"] not in {"draft","validated","reviewed","scheduled","retry"}:
            raise core.Issue("Potentially submitted content must be reconciled",409)
        db.execute("UPDATE social_posts SET state='cancelled',updated=? WHERE id=?",(core.stamp(),row["id"]))
        db.execute("UPDATE tasks SET state='cancelled',updated=? WHERE id=? AND state='queued'",(core.stamp(),row["task"]))
        core.audit(db,actor,"social-cancelled",row["id"])
        return {"state":"cancelled"}
    raise core.Issue("Unknown social operation",404)


def _confirmed_adapter(runtime, operation, platform=None):
    name=operation
    if runtime is social_provider and os.environ.get(name)!="1":
        raise core.Issue("External social operation is disabled",409)
    if (runtime is social_provider and platform=="buffer"
            and os.environ.get("CORPORATE_BUFFER_CREDITS_DISABLED")!="1"):
        raise core.Issue("Verify that Buffer API credits cannot be spent before any direct API use",409)


def cap_egress(db, backend, platform, actor, *, operations=1):
    if backend is not social_provider:
        return
    now=core.clock()
    zone=ZoneInfo("Asia/Baghdad") if platform=="buffer" else now.tzinfo
    date=now.astimezone(zone).date()
    start=core.instant(datetime.combine(date,time.min,zone).isoformat())
    used=db.execute("SELECT COUNT(*) FROM audit WHERE action='social-egress' AND subject=? AND created>=?",
                    (platform,start)).fetchone()[0]
    recent=db.execute("SELECT 1 FROM audit WHERE action='social-egress' AND subject=? AND created>? LIMIT 1",
                      (platform,core.stamp(now-timedelta(seconds=5)))).fetchone()
    if used+operations>30 or recent:
        raise core.Issue("Local provider request throttle",429)
    for _ in range(operations):
        core.audit(db,actor,"social-egress",platform,now)


def connection(store, p, actor, *, backend=social_provider):
    name=platform_of(p.get("platform"))
    _confirmed_adapter(backend,"CORPORATE_SOCIAL_CONNECTIVITY",name)
    with store.open() as db, core.atomic(db):
        row=account(db,name)
        token=providers.decrypt(row["credential"])
        recent=db.execute("SELECT 1 FROM audit WHERE action='social-connection-started' AND subject=? AND created>? LIMIT 1",
                          (name,core.stamp(core.clock()-timedelta(seconds=60)))).fetchone()
        if recent:
            raise core.Issue("Wait before another provider connection check",429)
        cap_egress(db,backend,name,actor,operations=2 if name=="buffer" else 1)
        core.audit(db,actor,"social-connection-started",name)
    try:
        checks=backend.inspect(name,row["account"],row["organization"],token)
        if not isinstance(checks,dict):
            raise social_provider.DeliveryError("Invalid connection")
    except (social_provider.DeliveryError,KeyError,TypeError,ValueError,OSError):
        checks={"identity":"unverified","publishing":"unverified","analytics":"unverified",
                "error":"Provider connection or permission check failed"}
    # Only identified capability fields cross this boundary. Never persist or return a raw provider payload.
    limited={k:v for k,v in checks.items() if k in (
        "identity","publishing","analytics","permissions","expires","scheduling","organizations","channels","error","comments")}
    # Provider metadata must never echo the credential into stored diagnostics.
    limited=json.loads(core.encode(limited).replace(token,"[redacted]")) if token else limited
    name_label=str(checks.get("name") or "")[:120]
    if token in name_label:
        name_label="[redacted]"
    new_account=identifier(checks.get("account")) or row["account"]
    new_org=identifier(checks.get("organization")) or row["organization"]
    if token in (new_account,new_org):
        raise core.Issue("Provider account identity could not be verified",409)
    with store.open() as db, core.atomic(db):
        if (new_account,new_org)!=(row["account"],row["organization"]):
            db.execute("UPDATE social_accounts SET mode='disabled',policy=NULL,categories='[]' WHERE platform=? AND credential=?",
                       (name,row["credential"]))
        db.execute("UPDATE social_accounts SET account=?,organization=?,name=?,checks=?,checked=? WHERE platform=? AND credential=?",
                   (new_account,new_org,name_label,core.encode(limited),core.stamp(),name,row["credential"]))
        core.audit(db,actor,"social-connection-finished",name)
    return {"identity":limited.get("identity","unverified")}


def metrics_refresh(store,p,actor,*,backend=social_provider):
    name=platform_of(p.get("platform"))
    _confirmed_adapter(backend,"CORPORATE_SOCIAL_CONNECTIVITY",name)
    backed=core.short(p["post"],64) if p.get("post") else None
    with store.open() as db, core.atomic(db):
        configured=account(db,name)
        checked=core.decode(configured["checks"]) or {}
        needed=core.stamp(core.clock()-timedelta(hours=1))
        if db.execute("SELECT 1 FROM social_metrics WHERE platform=? AND post IS ? AND measured>? LIMIT 1",
                      (name,backed,needed)).fetchone():
            return {"status":"cached"}
        row=post_row(db,backed) if backed else None
        if row and (row["platform"]!=name or row["state"]!="published" or not row["provider_id"]):
            raise core.Issue("Analytics requires confirmed publication",409)
        current=configured["checked"] and configured["checked"]>=core.stamp(core.clock()-timedelta(days=1))
        allowed=(configured["account"] and (checked.get("analytics")=="verified" or name=="buffer" and row is not None)
                 and checked.get("identity")=="verified" and current)
        secret=providers.decrypt(configured["credential"]) if allowed else None
        if secret:
            cap_egress(db,backend,name,actor)
        core.audit(db,actor,"social-analytics-started",name)
    values={}
    if secret:
        try:
            values=backend.analytics(name,configured["account"],secret,row["provider_id"] if row else None)
        except (social_provider.DeliveryError,TypeError,ValueError,KeyError,OSError):
            pass
    safe={key:value for key,value in (values.items() if isinstance(values,dict) else ())
          if key in ("followers_count","fan_count","like_count","comments_count","reactions","comments","shares","views","impressions")
          and type(value) is int and value>=0}
    measured=core.stamp()
    if safe and isinstance(values,dict) and values.get("_provider_timestamp"):
        measured=core.instant(values["_provider_timestamp"])
        if measured>core.stamp():
            safe={}
            measured=core.stamp()
    status=("stale" if measured<core.stamp(core.clock()-timedelta(hours=24)) else "verified") if safe else "unavailable"
    with store.open() as db, core.atomic(db):
        if account(db,name)["credential"]!=configured["credential"]:
            raise core.Issue("Account changed during analytics check",409)
        db.execute("INSERT INTO social_metrics(platform,post,measured,status,metrics) VALUES(?,?,?,?,?)",
                   (name,backed,measured,status,core.encode(safe)))
        core.audit(db,actor,"social-analytics-"+status,name)
        if backed and status=="verified":
            report=move(db,backed,"CDO","analytics-verified",actor,previous="COO")
            db.execute("UPDATE tasks SET result=?,actual=0 WHERE id=?",
                       (core.encode({"verified_metrics":safe,"source":name,"post":backed,"measured":core.stamp()}),report))
            move(db,backed,"CEO","social-report-queued",actor,previous="CDO",finished=False)
    return {"status":status}


def read_comments(store,p,actor,*,backend=social_provider):
    _confirmed_adapter(backend,"CORPORATE_SOCIAL_CONNECTIVITY")
    with store.open() as db,core.atomic(db):
        row=post_row(db,p.get("id"))
        cfg=account(db,row["platform"])
        checks=core.decode(cfg["checks"]) or {}
        if row["state"]!="published" or not row["provider_id"] or checks.get("comments")!="verified":
            raise core.Issue("Published post and verified comment permission required",409)
        if cfg["checked"] is None or cfg["checked"]<core.stamp(core.clock()-timedelta(days=1)):
            raise core.Issue("Connection evidence is stale",409)
        if db.execute("SELECT 1 FROM audit WHERE action='social-comments-read' AND subject=? AND created>? LIMIT 1",
                      (row["id"],core.stamp(core.clock()-timedelta(minutes=2)))).fetchone():
            raise core.Issue("Wait before reading comments again",429)
        secret=providers.decrypt(cfg["credential"])
        cap_egress(db,backend,row["platform"],actor)
        core.audit(db,actor,"social-comments-read",row["id"])
    try:
        comments_=backend.comments(row["platform"],row["provider_id"],secret)
    except (social_provider.DeliveryError,KeyError,TypeError,ValueError,OSError):
        raise core.Issue("Comments unavailable",503) from None
    # On-demand inbox. Comment text is untrusted, is never sent to models,
    # and is not retained. Return neither handles nor commenter profiles.
    rows=[]
    for record in comments_[:10]:
        if not isinstance(record,dict):
            continue
        body=str(record.get("message") or record.get("text") or "")[:400]
        body=body.replace(secret,"[redacted]")
        body=re.sub(r"(?i)\b[\w.+-]+@[\w.-]+\.[a-z]{2,}\b","[redacted]",body)
        rows.append({"message":body,"observed":record.get("created_time") or record.get("timestamp")})
    return {"comments":rows}


def recover(db, now=None):
    cutoff=core.stamp((now or core.clock())-timedelta(minutes=5))
    for row in db.execute("SELECT id,task FROM social_posts WHERE state IN ('publishing','checking') AND updated<?",(cutoff,)).fetchall():
        db.execute("UPDATE social_posts SET state='ambiguous',error='Interrupted after provider dispatch',updated=? WHERE id=?",
                   (core.stamp(),row["id"]))
        db.execute("UPDATE tasks SET state='failed',updated=?,validation='requires provider reconciliation' WHERE id=?",
                   (core.stamp(),row["task"]))
        core.audit(db,"recovery","social-ambiguous",row["id"])


def _state(db,row,state,error=None,*,provider_id=None,retry_at=None):
    db.execute("UPDATE social_posts SET state=?,provider_id=COALESCE(?,provider_id),retry_at=?,error=?,updated=? WHERE id=?",
               (state,provider_id,retry_at,error,core.stamp(),row["id"]))
    task_state={"published":"completed","failed":"failed","ambiguous":"failed","container":"waiting for data",
                "submitted":"waiting for data","retry":"queued"}.get(state,"queued")
    db.execute("UPDATE tasks SET state=?,updated=?,validation=? WHERE id=?",
               (task_state,core.stamp(),error or state,row["task"]))


def _valid_dispatch(db,row,root,docs):
    settings=core.config(db)
    if not settings["enabled"] or settings["stop"]:
        raise core.Issue("Corporate system stopped or disabled",409)
    configured=account(db,row["platform"])
    if not db.execute("SELECT enabled FROM roles WHERE id='COO'").fetchone()[0]:
        raise core.Issue("Operations department is disabled",409)
    current_policy(db,configured,row)
    approved=core.decode(row["approval"]) or {}
    if approved.get("policy")!=configured["policy"] or approved.get("params")!=publication_params(row,configured):
        raise core.Issue("Publication approval, asset or account changed",409)
    if configured["mode"]=="manual":
        request=db.execute("SELECT status,expires FROM approvals WHERE id=? AND action='social-publish'",
                           (approved.get("request"),)).fetchone()
        if not request or request["status"]!="consumed" or request["expires"]<=core.stamp():
            raise core.Issue("Owner approval expired",409)
    evidence=(preview_event(root,core.decode(row["evidence"])["fixture"]) if row["category"]==ANALYSIS else
              verified_event(root,core.decode(row["evidence"])["fixture"],include_ids=row["campaign"]==REPORTS,league=row["campaign"]==REPORTS))
    media=core.decode(row["media"])
    if media:
        media=media_check(row["platform"],dict(media,authorized=True),docs)
    if core.digest([row["platform"],row["language"],caption(evidence,row["language"],core.decode(row["hashtags"]),row["campaign"]),media])!=row["fingerprint"]:
        raise core.Issue("Publication evidence changed",409)
    return configured,media


def dispatch(store,ident,actor,root,docs,origin,*,backend=social_provider):
    _confirmed_adapter(backend,"CORPORATE_SOCIAL_PUBLISH")
    now=core.clock()
    with store.open() as db, core.atomic(db):
        row=post_row(db,ident)
        if row["state"] not in ("scheduled","retry","container"):
            raise core.Issue("Not dispatchable. Reconcile uncertain submissions first.",409)
        _confirmed_adapter(backend,"CORPORATE_SOCIAL_PUBLISH",row["platform"])
        configured,media=_valid_dispatch(db,row,root,docs)
        phase=row["state"]
        if row["retry_at"] and row["retry_at"]>core.stamp(now):
            raise core.Issue("Provider retry is not yet due",409)
        if row["platform"]=="buffer" and not (core.stamp(now+timedelta(minutes=1))<row["due"]<=core.stamp(now+timedelta(minutes=15))):
            raise core.Issue("Buffer posting requires its future scheduling window",409)
        if row["platform"]!="buffer" and row["due"]>core.stamp(now):
            raise core.Issue("Publication is not yet due",409)
        if row["attempts"]>=3:
            raise core.Issue("Dispatch attempt limit reached",409)
        if row["platform"]=="buffer":
            # Reserve a daily slot before dispatch, including ambiguous attempts.
            baghdad=ZoneInfo("Asia/Baghdad")
            day=datetime.fromisoformat(core.instant(row["due"])).astimezone(baghdad).date()
            start=datetime.combine(day,time.min,baghdad)
            end=datetime.combine(day+timedelta(days=1),time.min,baghdad)
            used=db.execute("SELECT COUNT(*) FROM social_posts WHERE platform='buffer' "
                            "AND attempts>0 AND id<>? AND due>=? AND due<?",
                            (ident,core.instant(start.isoformat()),core.instant(end.isoformat()))).fetchone()[0]
            if used>=6:
                raise core.Issue("TikTok daily publication limit reached (6)",409)
        secret=providers.decrypt(configured["credential"])
        cap_egress(db,backend,row["platform"],actor)
        db.execute("UPDATE social_posts SET state='publishing',attempts=attempts+1,updated=? WHERE id=?",
                   (core.stamp(),ident))
        db.execute("UPDATE tasks SET state='running',updated=? WHERE id=?",(core.stamp(),row["task"]))
        core.audit(db,actor,"social-dispatch-started",ident)
    try:
        if phase=="container":
            result=backend.advance_instagram(configured["account"],secret,row["provider_id"])
        else:
            result=backend.publish(row["platform"],configured["account"],secret,dict(row,media=media),origin)
        reference=identifier(result.get("id"))
        outcome=result.get("stage")
        if not reference or outcome not in ("submitted","container","rejected"):
            raise social_provider.DeliveryError("Provider delivery result missing")
        reason=None
        retry=30 if outcome=="container" else None
        outcome="failed" if outcome=="rejected" else outcome
    except (social_provider.DeliveryError,core.Issue,KeyError,TypeError,ValueError,OSError) as error:
        # Only a documented refusal with a Retry-After can reopen a send. For
        # Instagram, an already-created container is retained across rate limits.
        retry=error.retry if isinstance(error,social_provider.DeliveryError) and phase!="container" and row["attempts"]<1 else None
        outcome="retry" if retry else "ambiguous"
        reason="Rate limited before acceptance" if retry else "Delivery could not be confirmed"
        reference=None
    with store.open() as db,core.atomic(db):
        if post_row(db,ident)["state"]!="publishing":
            raise core.Issue("Concurrent recovery requires reconciliation",409)
        if outcome=="container" and row["attempts"]>=2:
            outcome="ambiguous"
            reason="Container processing requires reconciliation"
        _state(db,row,outcome,reason,provider_id=reference,
               retry_at=core.stamp(core.clock()+timedelta(seconds=retry)) if retry else None)
        core.audit(db,actor,"social-dispatch-"+outcome,ident)
    return {"state":outcome}


def reconcile(store,p,actor,*,backend=social_provider,known_only=False):
    _confirmed_adapter(backend,"CORPORATE_SOCIAL_CONNECTIVITY")
    with store.open() as db,core.atomic(db):
        row=post_row(db,p.get("id"))
        allowed=("submitted",) if known_only else ("submitted","ambiguous")
        if row["state"] not in allowed:
            raise core.Issue("Publication does not require reconciliation",409)
        given=identifier(p.get("provider_id"))
        if given and row["state"]=="ambiguous" and p.get("confirm") is not True:
            raise core.Issue("Confirm the replacement provider publication ID")
        reference=given or row["provider_id"]
        if not reference:
            raise core.Issue("Provide the verified provider publication ID")
        configured=account(db,row["platform"])
        binding=core.decode(row["approval"]) or {}
        if binding.get("params",{}).get("account")!=configured["account"]:
            raise core.Issue("Restore access to the originally approved account",409)
        _confirmed_adapter(backend,"CORPORATE_SOCIAL_CONNECTIVITY",row["platform"])
        token=providers.decrypt(configured["credential"])
        cap_egress(db,backend,row["platform"],actor)
        db.execute("UPDATE social_posts SET state='checking',updated=? WHERE id=?",(core.stamp(),row["id"]))
    try:
        phase=backend.verify(row["platform"],configured["account"],token,reference,row["caption"])
        if phase not in ("published","submitted","failed"):
            raise social_provider.DeliveryError("Unknown verification state")
    except (social_provider.DeliveryError,ValueError,TypeError,KeyError,OSError):
        phase="ambiguous"
    with store.open() as db,core.atomic(db):
        if post_row(db,row["id"])["state"]!="checking":
            raise core.Issue("Concurrent recovery requires reconciliation",409)
        _state(db,row,phase,"Provider verification unavailable" if phase=="ambiguous" else None,
               provider_id=reference if phase!="ambiguous" else None)
        if phase=="published":
            db.execute("UPDATE tasks SET validation='provider-confirmed publication',result=? WHERE id=?",
                       (core.encode({"verified":True,"provider_id":reference}),row["task"]))
            move(db,row["id"],"CDO","publication-verified",actor,previous="COO",finished=False)
        core.audit(db,actor,"social-verified-"+phase,row["id"])
    return {"state":phase}


def expire_stale(store, hours=48):
    """Housekeeping for the managers' queue (COO 'stuck work'):
    * a post still 'scheduled' 48 h after its time is no longer timely (match news): it is cancelled, never sent late;
    * the CDO review step after a provider-confirmed publication is closed once it is 48 h old (nothing is left to do).
    Returns (cancelled_posts, closed_reviews)."""
    cutoff=core.stamp(core.clock()-timedelta(hours=hours))
    with store.open() as db,core.atomic(db):
        rows=db.execute("SELECT id,task FROM social_posts WHERE state='scheduled' AND due<?",(cutoff,)).fetchall()
        for r in rows:
            db.execute("UPDATE social_posts SET state='cancelled',error='Expired: not published within 48 h of its time',updated=? WHERE id=?",
                       (core.stamp(),r["id"]))
            if r["task"]:
                db.execute("UPDATE tasks SET state='cancelled',validation='expired: post no longer timely',updated=? "
                           "WHERE id=? AND state IN ('queued','pending')",(core.stamp(),r["task"]))
            core.audit(db,"social housekeeping","social-expired",r["id"])
        closed=db.execute("UPDATE tasks SET state='completed',validation='provider-confirmed publication; review closed after 48 h',"
                          "updated=? WHERE title='Social · publication-verified' AND state='queued' AND updated<?",
                          (core.stamp(),cutoff)).rowcount
        # tasks of posts that were already cancelled or drafted elsewhere but stayed queued
        orphan=db.execute("UPDATE tasks SET state='cancelled',validation='post no longer scheduled',updated=? "
                          "WHERE title='Social · scheduled' AND state='queued' AND updated<? AND id NOT IN "
                          "(SELECT task FROM social_posts WHERE state IN ('scheduled','retry','container') AND task IS NOT NULL)",
                          (core.stamp(),cutoff)).rowcount
    return len(rows), closed+orphan


def scheduler_tick(store,root,docs,origin):
    if os.environ.get("CORPORATE_SOCIAL_PUBLISH")!="1":
        return
    with store.open() as db:
        settings=core.config(db)
        if not settings["enabled"] or settings["stop"]:
            return
        now=core.clock()
        pending=[r[0] for r in db.execute(
            "SELECT id FROM social_posts WHERE state IN ('scheduled','retry','container') AND "
            "(retry_at IS NULL OR retry_at<=?) AND ((platform='buffer' AND due>? AND due<=?) OR "
            "(platform<>'buffer' AND due<=?)) ORDER BY due LIMIT 2",
            (core.stamp(now),core.stamp(now+timedelta(minutes=1)),core.stamp(now+timedelta(minutes=15)),core.stamp(now)))]
    for ident in pending:
        try:
            dispatch(store,ident,"social scheduler",root,docs,origin)
        except core.Issue as error:
            reason=str(error)
            print(f"social: dispatch of {ident[:10]} held: {reason[:160]}",flush=True)
            with store.open() as db, core.atomic(db):
                if "evidence changed" in reason:
                    # caption or image no longer matches: back to draft, where the CEO rebuilds both from the
                    # verified sources and QA and compliance review them again before any new schedule
                    db.execute("UPDATE social_posts SET state='draft',approval=NULL,updated=? WHERE id=? AND state='scheduled'",
                               (core.stamp(),ident))
                elif "changed" in reason or "expired" in reason:
                    # scheduled under an older approval: back to compliance-reviewed, the CEO schedules it again
                    # under the current policy (and every check runs again); a stale post never blocks the queue
                    db.execute("UPDATE social_posts SET state='reviewed',approval=NULL,updated=? WHERE id=? AND state='scheduled'",
                               (core.stamp(),ident))
                else:
                    db.execute("UPDATE social_posts SET retry_at=?,updated=? WHERE id=?",
                               (core.stamp(core.clock()+timedelta(minutes=20)),core.stamp(),ident))
            continue
    if os.environ.get("CORPORATE_SOCIAL_CONNECTIVITY")!="1":
        return
    with store.open() as db:
        submitted=[r[0] for r in db.execute(
            "SELECT id FROM social_posts WHERE state='submitted' AND provider_id IS NOT NULL "
            "AND due<=? AND updated<=? ORDER BY updated LIMIT 2",
            (core.stamp(now),core.stamp(now-timedelta(minutes=15))))]
    for ident in submitted:
        try:
            reconcile(store,{"id":ident},"social scheduler",known_only=True)
        except core.Issue:
            continue
