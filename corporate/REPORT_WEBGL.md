# Corporate V1.2 WebGL redesign

This private candidate is based on the rejected, undeployed V1.2 revision `8a1e956738c06c03a7c9bc2e39ee6d32aaa77aa5`. The redesign changes the Corporate frontend only. It leaves production, backend code, APIs, accounting, approvals, roles, database records and public routes untouched.

## Implementation

- Headquarters uses Three.js/WebGL 2. Furnished rooms, desks, chairs, articulated executive figures, partitions, plants and the central Corporate Brain are original procedural 3D geometry. Materials use locally generated wood, stone, screen and contact-shadow textures. Desktop adds a directional shadow map. Mobile uses the contact shadows and limits pixel ratio.
- The camera supports orbit, pan, zoom, reset and fullscreen. Screen-space role buttons are keyboard accessible. Unsupported WebGL shows a list with all 12 departments. Reduced motion suppresses character animation and task transfers.
- The existing authenticated Headquarters snapshot drives office status, arm/head animation and transfers. Read-only conditional polling remains the source of state. WebGL work stops when the office is off-screen or closed. Static geometry is grouped by material and moving parts are instanced.
- Management uses a navigation rail on desktop and horizontally scrollable subnavigation on mobile. Social has separate dispatch status, calendar and provider settings. Settings & API surfaces Corporate provider cards ahead of the pre-existing settings. Budget and approval controls keep their exact payloads and confirmation steps. Corporate layouts preserve Sorani and Arabic RTL. Stored content and upstream diagnostic messages retain their original language.

## Verification

- All 46 Python regression tests and three USD/RTL unit tests passed.
- Chromium and iPhone-profile WebKit passed the new Corporate page, 12 roles, camera rotation, role selection, view navigation, read-only browser actions and Sorani/Arabic assertions. Separate workflow runs passed persisted QA transfer and reduced motion on both browser profiles.
- A Chromium run with WebGL disabled passed the list fallback and CRO detail. No production providers were used.
- The final seven desktop/iPhone screenshot pairs and an additional office close-up are in [implementation evidence](evidence/webgl).
- The captured scene reported 76 render calls and 124,376 triangles on both profiles. The initial owner-view action to the rendered scene took 3.34 s on desktop Chromium and 3.74 s on iPhone-profile WebKit. The tested rotation interaction took 3.91 s in desktop software rendering while browser tests ran concurrently, and 85 ms in the isolated iPhone profile. These measurements include browser automation overhead and are not physical-device render times or a frame-rate guarantee.
- Browser resource timing reported approximately 175 KB of compressed Corporate assets. The Three.js scene asset is lazy-loaded by Headquarters.

## Reproduction

Use a disposable SQLite database, synthetic owner identity and disabled scheduler/provider execution. Run:

```sh
python -m unittest discover -s tests -q
node --test tests/corporate_v12_money.test.cjs
python tests/browser_corporate_v12.py <origin> <screens>
python tests/browser_corporate_v12.py <origin> <screens> --webkit
python tests/browser_corporate_v11.py <origin> <screens>
python tests/browser_corporate_v11.py <origin> <screens> --webkit
```

The bundled scene is built from `corporate/webgl/scene.mjs` with Three.js 0.180.0 and esbuild 0.27.0. The bundle is committed and served through the existing asset route. Rebuild with these exact versions installed in an isolated prefix:

```sh
NODE_PATH="$WEBGL_BUILD/node_modules" "$WEBGL_BUILD/node_modules/.bin/esbuild" \
  corporate/webgl/scene.mjs --bundle --format=iife --target=es2022 --minify \
  --legal-comments=inline --outfile=corporate/office_scene.js
sed -i 's/[[:blank:]]*$//' corporate/office_scene.js
```

Three.js is distributed under its included MIT license. No external 3D assets or paid rendering service were used.

## Release limits

The office is a stylized real-time diorama. It does not reproduce the reference's photoreal figures or architectural lighting exactly. Headless desktop and iPhone-profile WebKit checks validate the renderer and interface. Physical iPhone Safari responsiveness and GPU cost still need owner review through the authenticated preview. The preview uses an isolated synthetic account, signed-in Cloud access and disabled execution flags. There was no production deployment, paid provider request or recurring cost change.
