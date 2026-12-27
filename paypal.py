"""PayPal Checkout (Orders v2) for Premium: the buyer approves on paypal.com, the server captures and checks the money.

* Premium is added only after a capture that PayPal reports COMPLETED, in USD, for exactly the plan's price and with
  our own order id in custom_id. A webhook (signature checked by PayPal's verify API) covers buyers who close the tab.
* Keys come from the admin page (or PAYPAL_CLIENT_ID / PAYPAL_CLIENT_SECRET / PAYPAL_WEBHOOK_ID); nothing is logged.
* No PayPal JavaScript on the site: the buyer is sent to PayPal and back, so CSP and page speed stay as they are.
"""
import base64
import json
import threading
import time
import urllib.error
import urllib.request
from decimal import Decimal, InvalidOperation

BASES = {"live": "https://api-m.paypal.com", "sandbox": "https://api-m.sandbox.paypal.com"}
_token = {"key": None, "value": None, "until": 0.0}
_lock = threading.Lock()


class PayPalError(Exception):
    pass


def base(mode):
    return BASES.get(mode, BASES["live"])


def _req(method, url, body=None, headers=None, timeout=30):
    data = None if body is None else (body if isinstance(body, bytes) else json.dumps(body).encode())
    r = urllib.request.Request(url, data=data, method=method, headers=headers or {})
    try:
        with urllib.request.urlopen(r, timeout=timeout) as resp:
            raw = resp.read()
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        try:
            detail = json.loads(e.read() or b"{}")
        except ValueError:
            detail = {}
        raise PayPalError(f"{e.code} {detail.get('name') or detail.get('error') or ''}".strip()) from None


def token(client_id, secret, mode):
    key = (client_id, mode)
    with _lock:
        if _token["key"] == key and _token["value"] and time.time() < _token["until"]:
            return _token["value"]
    basic = base64.b64encode(f"{client_id}:{secret}".encode()).decode()
    d = _req("POST", base(mode) + "/v1/oauth2/token", b"grant_type=client_credentials",
             {"Authorization": "Basic " + basic, "Content-Type": "application/x-www-form-urlencoded"})
    with _lock:
        _token.update(key=key, value=d["access_token"], until=time.time() + int(d.get("expires_in", 300)) - 120)
    return d["access_token"]


def _auth(cfg):
    return {"Authorization": "Bearer " + token(cfg["client_id"], cfg["secret"], cfg["mode"]), "Content-Type": "application/json"}


def money(v):
    return f"{Decimal(str(v)).quantize(Decimal('0.01'))}"


def create_order(cfg, order_id, amount, description, return_url, cancel_url):
    """Returns (paypal_order_id, approve_url)."""
    body = {
        "intent": "CAPTURE",
        "purchase_units": [{"reference_id": order_id, "custom_id": order_id, "description": description[:127],
                            "amount": {"currency_code": "USD", "value": money(amount)}}],
        "payment_source": {"paypal": {"experience_context": {
            "brand_name": "YALLA90", "user_action": "PAY_NOW", "shipping_preference": "NO_SHIPPING",
            "return_url": return_url, "cancel_url": cancel_url}}},
    }
    h = dict(_auth(cfg), **{"PayPal-Request-Id": "create-" + order_id})
    d = _req("POST", base(cfg["mode"]) + "/v2/checkout/orders", body, h)
    link = next((l["href"] for l in d.get("links", []) if l.get("rel") in ("payer-action", "approve")), None)
    if not d.get("id") or not link:
        raise PayPalError("no approve link")
    return d["id"], link


def capture(cfg, pp_order):
    """Capture an approved order. An order that was already captured is read back instead (idempotent)."""
    h = dict(_auth(cfg), **{"PayPal-Request-Id": "capture-" + pp_order})
    try:
        return _req("POST", base(cfg["mode"]) + f"/v2/checkout/orders/{pp_order}/capture", {}, h)
    except PayPalError as e:
        if str(e).startswith("422"):          # ORDER_ALREADY_CAPTURED and friends: read the final state
            return _req("GET", base(cfg["mode"]) + f"/v2/checkout/orders/{pp_order}", None, _auth(cfg))
        raise


def paid(order, expected_order_id, expected_amount):
    """(ok, reason): the PayPal order is completed, ours, in USD and for exactly the expected amount."""
    try:
        unit = (order.get("purchase_units") or [{}])[0]
        caps = ((unit.get("payments") or {}).get("captures") or [])
        cap = next((c for c in caps if c.get("status") == "COMPLETED"), None)
        if order.get("status") != "COMPLETED" or not cap:
            return False, "not_completed"
        if (unit.get("custom_id") or cap.get("custom_id")) != expected_order_id:
            return False, "order_mismatch"
        amt = cap.get("amount") or {}
        if amt.get("currency_code") != "USD" or Decimal(amt.get("value", "0")) != Decimal(money(expected_amount)):
            return False, "amount_mismatch"
        return True, cap.get("id")
    except (InvalidOperation, TypeError, AttributeError):
        return False, "bad_response"


def verify_webhook(cfg, headers, event):
    """PayPal's own check of a webhook's signature. False when no webhook id is set."""
    if not cfg.get("webhook_id"):
        return False
    need = ("paypal-auth-algo", "paypal-cert-url", "paypal-transmission-id", "paypal-transmission-sig", "paypal-transmission-time")
    if any(not headers.get(k) for k in need):
        return False
    body = {"auth_algo": headers["paypal-auth-algo"], "cert_url": headers["paypal-cert-url"],
            "transmission_id": headers["paypal-transmission-id"], "transmission_sig": headers["paypal-transmission-sig"],
            "transmission_time": headers["paypal-transmission-time"], "webhook_id": cfg["webhook_id"], "webhook_event": event}
    try:
        d = _req("POST", base(cfg["mode"]) + "/v1/notifications/verify-webhook-signature", body, _auth(cfg))
    except PayPalError:
        return False
    return d.get("verification_status") == "SUCCESS"
