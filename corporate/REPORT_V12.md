# YALLA90 Corporate V1.2

The implementation is isolated on `ai-corporate-system-v1.2`, based on the deployed Corporate V1.1 revision `11223fe2c255fb79222c5ba98d9969d592ca2d8e`.

## Implementation

- Virtual Headquarters projects locally authored 3D geometry into SVG. Camera rotation reprojects the room geometry, and zoom and pan move the live scene. Rooms have cutaway partitions, desks, screens, characters, accent lighting, and a shared atrium and Corporate Brain. This is a stylized real-time diorama. Its lighting and materials are simpler than the photorealistic approval renders.
- The existing 12 roles, clicks, keyboard selection, department details, list fallback, and reduced-motion modes remain available. Executive animation uses persisted working or reviewing states. Transfers continue to use persisted workflow movement receipts. The camera toolbar collapses into a disclosure.
- Management, Social Media Center, provider settings, budget and approvals use labeled data, compact disclosures, and empty-state messages. Provider identifiers and operator-entered values remain intact. Arabic and Sorani RTL copy applies to interface labels and common structured states. Operator-entered text and upstream diagnostic messages retain their original language.
- Dollar inputs convert exact decimal strings to the existing integer micro-USD API format. Expense inputs retain the separate cent precision. Existing API payloads, server-side validation, accounting and approval verification remain authoritative.
- The only Python change expands the allowlist for serving the new Corporate UI assets. No public routes, database migrations, prediction code, payment logic or provider operation code changed. The procedural artwork is original project code with no third-party model, texture or font assets.

## Verification

- All 46 Python regression tests and all three targeted JavaScript tests passed.
- The V1.2 acceptance checks passed in desktop Chromium and iPhone 13-profile WebKit. They covered the 12 offices, keyboard office selection, CRO detail, camera rotation, list fallback, the four authenticated areas, Arabic/Sorani RTL, budget formatting, and zero Corporate POST requests.
- The V1.0 Management browser regression passed in desktop Chromium, Android-profile Chromium, and iPhone-profile WebKit. The V1.1 office and persisted QA handoff regression passed in desktop Chromium and iPhone-profile WebKit.
- 40/40 homepage screenshots were pixel-identical against V1.1 across ten languages and four viewport widths, with identical fixture data. All 40 reference rerenders also matched. The four-fixture production prediction digest was identical.
- In isolated browser captures, initial Headquarters opening took 582 ms on desktop and 989 ms in the iPhone profile. The measured rotation interaction took 128 ms and 161 ms. This includes browser automation, loopback HTTP, and any concurrent test load. It is not a physical iPhone benchmark.
- Corporate JS and CSS total 97,107 bytes on disk. Browser resource timing reported approximately 35 KB of encoded Corporate assets across eight resources. One sample of the isolated application process measured about 64 MiB RSS and 2.2% lifetime CPU utilization. This is a whole-process sample, not the browser memory or incremental CPU cost of the scene.

Desktop and iPhone screenshots are paired in [browser evidence](evidence/v12). Budget and approval views are shown separately so the Sorani labels are legible. The evidence contains synthetic account and fixture data.

## Reproduction

Use an isolated fixture snapshot, SQLite path, synthetic admin account, and disabled jobs and external egress. Run:

```sh
python -m unittest discover -s tests -q
node --test tests/corporate_v12_money.test.cjs
python tests/browser_corporate_v12.py <origin> <screens>
python tests/browser_corporate_v12.py <origin> <screens> --webkit
```

Run `tests/browser_corporate.py` for the Management regression, `tests/browser_corporate_v11.py` for social task movement and desktop/mobile compatibility, and `tests/browser_home_parity.py` against an isolated V1.1 reference with identical fixture data.

## Release control

No production actions or runtime flag changes were made. No provider requests were sent by the browser checks. The change requires no new infrastructure or paid dependency. A return to V1.1 can use the existing application revision on the current volume, since V1.2 introduces no schema change. Production release requires explicit authorization. Actual device performance, production volume headroom and production backup recovery are outside the isolated evidence.
