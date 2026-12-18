"""Web Push for YALLA90 (RFC 8030 / 8291 / 8292) with the standard library and `cryptography` only.

Fans follow clubs from the team pages; they get kick-off, goal, full-time and new-analysis notifications for those
clubs. The VAPID key pair is generated on the server, kept on the private volume, and never shown or logged."""
import base64
import json
import os
import sqlite3
import struct
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from contextlib import closing
from pathlib import Path

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

MAX_TEAMS = 30

TEXT = {
 "en": ("Kick-off", "GOAL!", "Full time", "New analysis", "{h} – {a} has started", "{h} {hg}–{ag} {a}", "{h} {hg}–{ag} {a}", "{h} – {a}: form, stats and key players"),
 "ku": ("دەستپێکی یاری", "گۆڵ!", "کۆتایی یاری", "شیکاریی نوێ", "{h} – {a} دەستی پێکرد", "{h} {hg}–{ag} {a}", "{h} {hg}–{ag} {a}", "{h} – {a}: فۆڕم، ئامار و یاریزانە کاریگەرەکان"),
 "ar": ("انطلاق المباراة", "هدف!", "نهاية المباراة", "تحليل جديد", "بدأت مباراة {h} – {a}", "{h} {hg}–{ag} {a}", "{h} {hg}–{ag} {a}", "{h} – {a}: المستوى والإحصائيات واللاعبون المؤثرون"),
 "es": ("Comienza el partido", "¡GOL!", "Final", "Nuevo análisis", "{h} – {a} ha comenzado", "{h} {hg}–{ag} {a}", "{h} {hg}–{ag} {a}", "{h} – {a}: forma, estadísticas y jugadores clave"),
 "pt": ("Começou", "GOL!", "Fim de jogo", "Nova análise", "{h} – {a} começou", "{h} {hg}–{ag} {a}", "{h} {hg}–{ag} {a}", "{h} – {a}: forma, estatísticas e jogadores-chave"),
 "fr": ("Coup d'envoi", "BUT !", "Fin du match", "Nouvelle analyse", "{h} – {a} a commencé", "{h} {hg}–{ag} {a}", "{h} {hg}–{ag} {a}", "{h} – {a} : forme, stats et joueurs clés"),
 "tr": ("Maç başladı", "GOL!", "Maç sonu", "Yeni analiz", "{h} – {a} başladı", "{h} {hg}–{ag} {a}", "{h} {hg}–{ag} {a}", "{h} – {a}: form, istatistik ve kilit oyuncular"),
 "fa": ("شروع بازی", "گل!", "پایان بازی", "تحلیل جدید", "بازی {h} – {a} شروع شد", "{h} {hg}–{ag} {a}", "{h} {hg}–{ag} {a}", "{h} – {a}: فرم، آمار و بازیکنان کلیدی"),
 "id": ("Kick-off", "GOL!", "Laga selesai", "Analisis baru", "{h} – {a} telah dimulai", "{h} {hg}–{ag} {a}", "{h} {hg}–{ag} {a}", "{h} – {a}: performa, statistik dan pemain kunci"),
 "hi": ("किक-ऑफ़", "गोल!", "फ़ुल टाइम", "नया विश्लेषण", "{h} – {a} शुरू हो गया", "{h} {hg}–{ag} {a}", "{h} {hg}–{ag} {a}", "{h} – {a}: फ़ॉर्म, आँकड़े और मुख्य खिलाड़ी"),
}
TEXT.update({
 "de": ("Anpfiff", "TOR!", "Abpfiff", "Neue Analyse", "{h} – {a} hat begonnen", "{h} {hg}–{ag} {a}", "{h} {hg}–{ag} {a}", "{h} – {a}: Form, Statistiken und Schlüsselspieler"),
 "it": ("Calcio d'inizio", "GOL!", "Fine partita", "Nuova analisi", "{h} – {a} è iniziata", "{h} {hg}–{ag} {a}", "{h} {hg}–{ag} {a}", "{h} – {a}: forma, statistiche e giocatori chiave"),
 "nl": ("Aftrap", "GOAL!", "Einde wedstrijd", "Nieuwe analyse", "{h} – {a} is begonnen", "{h} {hg}–{ag} {a}", "{h} {hg}–{ag} {a}", "{h} – {a}: vorm, statistieken en sleutelspelers"),
 "ja": ("キックオフ", "ゴール！", "試合終了", "新しい分析", "{h} – {a} が始まりました", "{h} {hg}–{ag} {a}", "{h} {hg}–{ag} {a}", "{h} – {a}：調子、データ、注目選手"),
 "ko": ("킥오프", "골!", "경기 종료", "새 분석", "{h} – {a} 경기가 시작됐습니다", "{h} {hg}–{ag} {a}", "{h} {hg}–{ag} {a}", "{h} – {a}: 폼, 통계, 핵심 선수"),
 "pl": ("Początek meczu", "GOL!", "Koniec meczu", "Nowa analiza", "{h} – {a} się rozpoczął", "{h} {hg}–{ag} {a}", "{h} {hg}–{ag} {a}", "{h} – {a}: forma, statystyki i kluczowi gracze"),
 "sv": ("Avspark", "MÅL!", "Slutsignal", "Ny analys", "{h} – {a} har börjat", "{h} {hg}–{ag} {a}", "{h} {hg}–{ag} {a}", "{h} – {a}: form, statistik och nyckelspelare"),
 "vi": ("Bóng lăn", "VÀO!", "Hết trận", "Phân tích mới", "{h} – {a} đã bắt đầu", "{h} {hg}–{ag} {a}", "{h} {hg}–{ag} {a}", "{h} – {a}: phong độ, thống kê và cầu thủ chủ chốt"),
 "th": ("เริ่มเกม", "ประตู!", "จบเกม", "บทวิเคราะห์ใหม่", "{h} – {a} เริ่มแล้ว", "{h} {hg}–{ag} {a}", "{h} {hg}–{ag} {a}", "{h} – {a}: ฟอร์ม สถิติ และผู้เล่นคนสำคัญ"),
 "no": ("Avspark", "MÅL!", "Slutt", "Ny analyse", "{h} – {a} har startet", "{h} {hg}–{ag} {a}", "{h} {hg}–{ag} {a}", "{h} – {a}: form, statistikk og nøkkelspillere"),
})

KINDS = ("kickoff", "goal", "final", "analysis")


def b64u(b):
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def unb64u(s):
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


# ------------------------------------------------------------------ keys
def _key_file():
    return Path(os.environ.get("DB_PATH", "private/app.sqlite")).parent / "vapid-private.pem"


_KEY = []


def private_key():
    if _KEY:
        return _KEY[0]
    f = _key_file()
    if f.is_file():
        key = serialization.load_pem_private_key(f.read_bytes(), None)
    else:
        key = ec.generate_private_key(ec.SECP256R1())
        f.parent.mkdir(parents=True, exist_ok=True)
        tmp = f.with_suffix(".tmp")
        tmp.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
        os.chmod(tmp, 0o600)
        os.replace(tmp, f)
    _KEY.append(key)
    return key


def public_key():
    return b64u(private_key().public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint))


def vapid_header(endpoint, subject):
    u = urllib.parse.urlsplit(endpoint)
    head = b64u(json.dumps({"typ": "JWT", "alg": "ES256"}, separators=(",", ":")).encode())
    body = b64u(json.dumps({"aud": f"{u.scheme}://{u.netloc}", "exp": int(time.time()) + 12 * 3600, "sub": subject},
                           separators=(",", ":")).encode())
    r, s = decode_dss_signature(private_key().sign(f"{head}.{body}".encode(), ec.ECDSA(hashes.SHA256())))
    token = f"{head}.{body}.{b64u(r.to_bytes(32, 'big') + s.to_bytes(32, 'big'))}"
    return f"vapid t={token}, k={public_key()}"


# ------------------------------------------------------------------ RFC 8291 aes128gcm
def encrypt(payload: bytes, p256dh: str, auth: str) -> bytes:
    ua_pub = unb64u(p256dh)
    ua_key = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), ua_pub)
    eph = ec.generate_private_key(ec.SECP256R1())
    as_pub = eph.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    secret = eph.exchange(ec.ECDH(), ua_key)
    ikm = HKDF(hashes.SHA256(), 32, unb64u(auth), b"WebPush: info\x00" + ua_pub + as_pub).derive(secret)
    salt = os.urandom(16)
    cek = HKDF(hashes.SHA256(), 16, salt, b"Content-Encoding: aes128gcm\x00").derive(ikm)
    nonce = HKDF(hashes.SHA256(), 12, salt, b"Content-Encoding: nonce\x00").derive(ikm)
    body = AESGCM(cek).encrypt(nonce, payload + b"\x02", None)
    return salt + struct.pack(">IB", 4096, len(as_pub)) + as_pub + body


def send(sub, message, subject, ttl=3600):
    """POST one notification; returns the HTTP status (0 on network error)."""
    if not valid_endpoint(sub.get("endpoint")):
        return 410                                   # unknown host: drop the subscription, never call it
    data = encrypt(json.dumps(message, ensure_ascii=False).encode(), sub["p256dh"], sub["auth"])
    req = urllib.request.Request(sub["endpoint"], data=data, method="POST", headers={
        "TTL": str(ttl), "Content-Encoding": "aes128gcm", "Content-Type": "application/octet-stream", "Urgency": "high",
        "Authorization": vapid_header(sub["endpoint"], subject)})
    try:
        with _OPENER.open(req, timeout=10) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code
    except (urllib.error.URLError, OSError):
        return 0


# ------------------------------------------------------------------ subscriptions
def ensure(c):
    c.execute("""CREATE TABLE IF NOT EXISTS push_subs(endpoint TEXT PRIMARY KEY, p256dh TEXT NOT NULL, auth TEXT NOT NULL,
                 lang TEXT NOT NULL DEFAULT 'en', teams TEXT NOT NULL DEFAULT '[]', created TEXT, fails INTEGER NOT NULL DEFAULT 0)""")
    c.execute("CREATE TABLE IF NOT EXISTS push_sent(key TEXT PRIMARY KEY, at TEXT)")


# Only the browsers' own push services (SEC-01): the server never sends a request to any other host.
PUSH_HOSTS = ("fcm.googleapis.com", "android.googleapis.com", "updates.push.services.mozilla.com", "web.push.apple.com")
PUSH_SUFFIXES = (".push.apple.com", ".notify.windows.com", ".push.services.mozilla.com")


def valid_endpoint(endpoint):
    u = urllib.parse.urlsplit(endpoint or "")
    host = (u.hostname or "").lower()
    return (u.scheme == "https" and len(endpoint) < 1024 and u.port in (None, 443) and not u.username and not u.password
            and (host in PUSH_HOSTS or host.endswith(PUSH_SUFFIXES)))


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


_OPENER = urllib.request.build_opener(_NoRedirect)


def subscribe(c, body, lang, now):
    sub = body.get("subscription") or {}
    keys = sub.get("keys") or {}
    endpoint, p256dh, auth = sub.get("endpoint"), keys.get("p256dh"), keys.get("auth")
    if not (valid_endpoint(endpoint) and isinstance(p256dh, str) and isinstance(auth, str)):
        raise ValueError("invalid subscription")
    try:
        if len(unb64u(p256dh)) != 65 or len(unb64u(auth)) != 16:
            raise ValueError
    except (ValueError, TypeError):
        raise ValueError("invalid subscription keys")
    teams = sorted({str(t) for t in body.get("teams") or [] if str(t).isdecimal()})[:MAX_TEAMS]
    ensure(c)
    c.execute("""INSERT INTO push_subs(endpoint,p256dh,auth,lang,teams,created) VALUES(?,?,?,?,?,?)
                 ON CONFLICT(endpoint) DO UPDATE SET p256dh=excluded.p256dh, auth=excluded.auth, lang=excluded.lang,
                 teams=excluded.teams, fails=0""", (endpoint, p256dh, auth, lang, json.dumps(teams), now))
    return teams


def unsubscribe(c, endpoint):
    ensure(c)
    c.execute("DELETE FROM push_subs WHERE endpoint=?", (endpoint,))


# ------------------------------------------------------------------ events
def events(before, fresh):
    """(fixture, kind, hg, ag) for kick-offs, goals and finals between two live snapshots."""
    out = []
    for mid, v in fresh.items():
        old = before.get(mid) or {}
        st, ost = v.get("st"), old.get("st")
        if not old:
            continue
        if ost in ("NS", "TBD", None) and st in ("1H", "LIVE"):
            out.append((mid, "kickoff", 0, 0))
        hg, ag = v.get("hg"), v.get("ag")
        if hg is not None and ag is not None and old.get("hg") is not None and old.get("ag") is not None \
                and hg + ag > old["hg"] + old["ag"] and not v.get("ft"):
            out.append((mid, "goal", hg, ag))
        if v.get("ft") and not old.get("ft"):
            out.append((mid, "final", *v["ft"]))
    return out


def message(lang, kind, home, away, hg, ag, url, icon):
    t = TEXT.get(lang, TEXT["en"])
    i = KINDS.index(kind)
    body = t[4 + i].replace("{h}", home).replace("{a}", away).replace("{hg}", str(hg)).replace("{ag}", str(ag))
    return {"title": t[i], "body": body, "url": url, "icon": icon, "tag": f"{kind}-{url}"}


def dispatch(db_path, items, subject, now):
    """items: [(key, team_ids, build(lang) -> message)]; each subscriber gets each key once."""
    if not items:
        return 0
    sent = 0
    with closing(sqlite3.connect(db_path, timeout=10)) as c, c:
        ensure(c)
        subs = c.execute("SELECT endpoint,p256dh,auth,lang,teams FROM push_subs").fetchall()
        for key, team_ids, build in items:
            if c.execute("SELECT 1 FROM push_sent WHERE key=?", (key,)).fetchone():
                continue
            c.execute("INSERT INTO push_sent VALUES(?,?)", (key, now))
            targets = [s for s in subs if set(json.loads(s[4])) & {str(x) for x in team_ids}]
            for endpoint, p256dh, auth, lang, _ in targets:
                code = send({"endpoint": endpoint, "p256dh": p256dh, "auth": auth}, build(lang), subject)
                if code in (404, 410):
                    c.execute("DELETE FROM push_subs WHERE endpoint=?", (endpoint,))
                elif 200 <= code < 300:
                    sent += 1
                else:
                    c.execute("UPDATE push_subs SET fails=fails+1 WHERE endpoint=?", (endpoint,))
        c.execute("DELETE FROM push_subs WHERE fails>=20")
        c.execute("DELETE FROM push_sent WHERE at < datetime(?, '-10 days')", (now,))
    if sent:
        print(f"push: {sent} notifications sent", file=sys.stderr)
    return sent
