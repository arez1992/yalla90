# Locked YALLA90 master proofs

The eight proofs use the owner-supplied blank PNGs, normalized with a centered aspect-preserving fit. The original YALLA90 wordmark was extracted from the owner-supplied logo by removing the connected exterior matte. Illustrative photos, crests, scores, and headlines were not imported.

The archive contains one approved 4:5 layout (Breaking News), plus seven approved 9:16 layouts. The renderer refuses unsupported format requests rather than cropping/rearranging approved artwork. Daily Model Performance remains unavailable until its final master is approved.

Proofs use the public YALLA90 snapshot where it supplies a fresh fixture or a verified settlement. The other six proofs use clearly labeled QA layout fixtures to exercise filled rows and long names. These fixtures are test data and are separate from the live publishing workflow. To reproduce the proof set, download the public data.json and run `PYTHONPATH=. python tests/creative-evidence/generate.py /path/to/data.json` from the repository root while the fixture is still upcoming. MP4 animation fades in the data layer over the unchanged master without zoom or bars.

## Internal acceptance

Use the Management View creative plan form and process the existing dependency queue. QA automatically renders and fingerprints variants with verified inputs. The CEO's internal approval proposal records their fingerprints. The private download checks that the current art still matches the QA proof. An approved internal review cannot schedule or publish content. Source changes are handled through a new approved plan and QA review.

Only owner-vetted licensed media may be staged in `/app/private/creative-assets` or the private directory set by `CORPORATE_CREATIVE_ASSETS`. The manifest maps provider IDs under `players` and `clubs` to entries containing `file` (relative to that directory), `sha256`, `approved: true`, and `rights_reference`. Confirm identity, usage rights, and correct placement before staging. The renderer reads verified files locally and does not download provider artwork. An empty media slot means no authorized asset was available.

Breaking News and Transfer News require an owner-reviewed public editorial source. Starting XI requires a fresh official formation and position grid for both teams. League Table and Top Scorers require scoped, current provider cache data. Audio is absent from these proofs; the existing validator requires AAC when audio is present.
