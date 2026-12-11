# YALLA90 V1.3 architectural approval preview

Scope is the interactive architecture preview requested before full integration. Based on the rejected private V1.2 WebGL commit `1e8a828248421d3a1cd78c6c1550e59b6aab88fd`. The production GitHub branch was `5ae04aee94e79da243ce664ed3db9dcc7b266355` at preflight and Railway was pinned to V1.1 `11223fe2c255fb79222c5ba98d9969d592ca2d8e`.

## Building and room allocation

The WebGL scene models a 30 × 22 virtual metre building with 4.12 metre floor spacing. It has separately rendered slabs, a roof toggle, transparent side and rear partitions, cutaway front, office door gaps, one double-height atrium, a rear stair and an upper balcony. Its shared Corporate Brain uses the existing persisted memory count. Floor isolation hides the opposite offices, furniture and people.

| Floor | Left, rear to front | Right, rear to front |
| --- | --- | --- |
| 1, Operations | CTO, CPO, CMO | CDO, EDITOR, BD |
| 2, Executive governance | CFO, COO, CEO | CRO, CCO, QA |

Every office includes an executive, chair, desk, keyboard, monitor and lighting. Role-specific props include the CTO's second screen, the CFO's calculator, the Editor and CCO shelves, neutral planning boards, visitor seating, and a YALLA90 mark in the CEO office. Figures use original articulated geometry, distinct outfits and fitted head and jacket meshes. Materials and screens are authored locally. Monitor surfaces show abstract patterns. Their props do not represent operational data.

Both, Level 1 and Level 2, roof, camera, zoom and list controls are interactive. The state feed is the existing authenticated read-only endpoint. The preview code routes recorded cross-floor transfers via the rear stair and leaves people seated when there is no active task. No synthetic tasks or transfers were placed in the owner preview. The transfer implementation awaits an isolated fixture test in the integration stage. The rest of the Corporate UI and backend behavior are inherited from the existing branch and were not redesigned in this stage.

## Preview and validation

The owner-only hosted Cloud preview runs the local application with its existing isolated SQLite data and test owner account. AI, scheduler, external connectivity and social-dispatch flags remain off. Production was not changed. The existing Three.js MIT license covers the vendored runtime and the scene assets are original local code. Use the build steps in `REPORT_WEBGL.md` to regenerate the bundle.

The headless browser checks select both role sets and exercise desktop and iPhone-profile WebKit, floor buttons, role plaques, room hit-testing, detail views, roof and camera controls, the accessible list, and Sorani and Arabic direction. Opening and interacting issues no Corporate write or provider requests. Physical iPhone frame rate and visual acceptance remain for owner review. Figures and lighting are architectural-preview fidelity rather than photoreal renders.

All 46 Python regressions and three JavaScript tests passed. Chromium and iPhone-profile WebKit passed the architecture checks, including direct room ray hits for CTO and CEO. The WebGL-disabled run exposed all 12 roles through the accessible fallback. The rendered assembly reported 154 draw calls and 132,030 triangles in both-floor mode. Initial scene timings were 4.53 s for desktop Chromium and 3.15 s for iPhone-profile WebKit. Tested rotation actions took 36 ms and 191 ms respectively. These are instrumented local browser action timings with software desktop rendering, not physical iPhone frame timings. The locally served WebGL bundle is about 543 KiB uncompressed.

Full integration acceptance, including recorded cross-floor fixture capture, the broader Corporate UI evidence, public pixel and prediction parity, and release decisions, follows owner visual approval. Rollback at this stage is to select the previous code in the private preview. There is no production rollback or schema operation to perform.
