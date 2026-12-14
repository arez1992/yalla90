import json, os, sqlite3, tempfile, unittest
from contextlib import closing
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF


class WebPushTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        os.environ["DB_PATH"] = os.path.join(self.dir.name, "app.sqlite")
        import webpush
        webpush._KEY.clear()
        self.w = webpush

    def tearDown(self):
        self.w._KEY.clear()
        self.dir.cleanup()

    def test_encrypt_round_trip_rfc8291(self):
        w = self.w
        ua = ec.generate_private_key(ec.SECP256R1())
        ua_pub = ua.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
        auth = os.urandom(16)
        blob = w.encrypt(b'{"title":"GOAL!"}', w.b64u(ua_pub), w.b64u(auth))
        salt, idlen = blob[:16], blob[20]
        as_pub, body = blob[21:21 + idlen], blob[21 + idlen:]
        secret = ua.exchange(ec.ECDH(), ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), as_pub))
        ikm = HKDF(hashes.SHA256(), 32, auth, b"WebPush: info\x00" + ua_pub + as_pub).derive(secret)
        cek = HKDF(hashes.SHA256(), 16, salt, b"Content-Encoding: aes128gcm\x00").derive(ikm)
        nonce = HKDF(hashes.SHA256(), 12, salt, b"Content-Encoding: nonce\x00").derive(ikm)
        self.assertEqual(AESGCM(cek).decrypt(nonce, body, None), b'{"title":"GOAL!"}\x02')

    def test_vapid_key_is_private_and_stable(self):
        key = self.w.public_key()
        self.assertEqual(len(self.w.unb64u(key)), 65)
        f = self.w._key_file()
        self.assertEqual(oct(f.stat().st_mode & 0o777), "0o600")
        self.w._KEY.clear()
        self.assertEqual(self.w.public_key(), key)
        header = self.w.vapid_header("https://fcm.googleapis.com/fcm/send/x", "https://yalla90.app")
        self.assertTrue(header.startswith("vapid t=") and key in header)

    def test_events(self):
        before = {"1": {"st": "NS", "hg": None, "ag": None}, "2": {"st": "1H", "hg": 0, "ag": 0}, "3": {"st": "2H", "hg": 1, "ag": 1}}
        fresh = {"1": {"st": "1H", "hg": 0, "ag": 0}, "2": {"st": "1H", "hg": 1, "ag": 0}, "3": {"st": "FT", "hg": 1, "ag": 1, "ft": [1, 1]}}
        self.assertEqual(self.w.events(before, fresh), [("1", "kickoff", 0, 0), ("2", "goal", 1, 0), ("3", "final", 1, 1)])
        self.assertEqual(self.w.events({}, fresh), [])

    def test_subscription_validation_and_once_only_dispatch(self):
        w = self.w
        ua = ec.generate_private_key(ec.SECP256R1())
        pub = w.b64u(ua.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint))
        good = {"subscription": {"endpoint": "https://fcm.googleapis.com/fcm/send/abc", "keys": {"p256dh": pub, "auth": w.b64u(os.urandom(16))}},
                "teams": ["50", "x", "40"]}
        with closing(sqlite3.connect(os.environ["DB_PATH"])) as c, c:
            self.assertEqual(w.subscribe(c, good, "ku", "2026-12-14T10:00:00Z"), ["40", "50"])
            for bad in ("http://fcm.googleapis.com/a", "https://127.0.0.1/a", "https://localhost/a", "https://evil.example/a", "https://fcm.googleapis.com.evil.io/a", "https://fcm.googleapis.com:8443/a"):
                with self.assertRaises(ValueError):
                    w.subscribe(c, {**good, "subscription": {**good["subscription"], "endpoint": bad}}, "en", "now")
        calls = []
        w.send, original = (lambda sub, msg, subject, ttl=3600: calls.append(msg) or 201), w.send
        try:
            item = ("9|goal|1-0", ("50", "1"), lambda lang: w.message(lang, "goal", "City", "Pool", 1, 0, "/m", None))
            self.assertEqual(w.dispatch(os.environ["DB_PATH"], [item, ("9|goal|x", ("77",), item[2])], "https://yalla90.app", "2026-12-14T10:00:00Z"), 1)
            self.assertEqual(w.dispatch(os.environ["DB_PATH"], [item], "https://yalla90.app", "2026-12-14T10:01:00Z"), 0)
        finally:
            w.send = original
        self.assertEqual(calls[0]["title"], "گۆڵ!")
        self.assertEqual(calls[0]["body"], "City 1–0 Pool")


if __name__ == "__main__":
    unittest.main()
