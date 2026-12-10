"""Verify draft and publication using a fresh isolated app with a seeded admin."""
import os
from playwright.sync_api import expect, sync_playwright

base = os.environ.get("TEST_BASE", "http://127.0.0.1:8765")
with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=os.environ.get("CHROMIUM", "/usr/bin/chromium"),
                                args=["--no-sandbox"])
    page = browser.new_page(viewport={"width": 390, "height": 844})
    errors = []
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.route("**/*", lambda r: r.continue_() if r.request.url.startswith(base + "/") else r.abort())
    page.goto(base + "/admin")
    page.locator("#lem").fill("admin@example.test")
    page.locator("#lpw").fill("synthetic-password")
    page.locator("#loginF button[type=submit]").click()
    page.get_by_role("tab", name="Legal Settings").click()
    expect(page.locator('[name="operator_name"]')).to_be_enabled()
    expect(page.locator('[name="operator_name"]')).to_have_value("")
    expect(page.locator("#legalPublish")).to_be_hidden()
    page.locator('[name="operator_type"]').select_option("company")
    for name, value in {
        "operator_name": "Example Operator", "controller_name": "Example Controller",
        "address": "Example address", "country": "Example country", "support_email": "help@example.test",
        "registration": "TEST-123", "effective_date": "2026-01-01",
    }.items():
        page.locator(f'[name="{name}"]').fill(value)
    page.get_by_role("button", name="Save draft").click()
    expect(page.locator("#legalMessage")).to_have_text("Draft saved.")
    assert "Example Operator" not in page.request.get(base + "/legal/terms").text()
    page.locator("#legalRenewal").select_option("yes")
    page.get_by_role("button", name="Publish approved policies").click()
    expect(page.locator("#legalHistory")).to_have_text("No published policies.")
    page.locator("#legalApprove").check()
    page.get_by_role("button", name="Publish approved policies").click()
    expect(page.locator("#legalMessage")).to_have_text("Published policy version 1.1.")
    expect(page.locator("#legalHistory a")).to_have_text("1.1")
    page.reload()
    page.get_by_role("tab", name="Legal Settings").click()
    expect(page.locator('[name="operator_name"]')).to_have_value("Example Operator")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.goto(base + "/lang/ku/legal/terms")
    expect(page.locator("html")).to_have_attribute("dir", "rtl")
    expect(page.locator("article")).to_contain_text("Example Operator")
    page.goto(base + "/lang/ku")
    page.locator("#accBtn").click()
    expect(page.locator("#renewLegal")).to_be_visible()
    expect(page.locator("#policyAccept")).not_to_be_checked()
    page.locator("#renewLegal").click()
    expect(page.locator("#policyError")).not_to_be_empty()
    page.locator("#policyAccept").check()
    with page.expect_response(lambda response: response.url.endswith("/api/legal/renew") and response.status == 200):
        page.locator("#renewLegal").click()
    expect(page.locator("#renewLegal")).to_have_count(0)
    assert not errors, errors
    print("Mobile dashboard: authentication, blank defaults, draft save, explicit approval, history and RTL publication passed.")
    browser.close()
