# Villarreal vs Sabah FA page-isolation evidence

Both sides use the same captured public API-Football fixture snapshot from
the production site. No production data was written. Third-party browser
assets were blocked consistently during the comparison.

| Device | Production baseline after clicking a different date | Corrected match route |
|---|---|---|
| Desktop | [Before](desktop-before.jpg) | [After](desktop-after.jpg) |
| iPhone 13 | [Before](mobile-before.jpg) | [After](mobile-after.jpg) |

On production revision 9b937120a681aa0fde0fcaf8e842644144c5af1a,
the /match/1635749 document reused the homepage selectors and daily
rendering. Selecting another day cleared the browser's selected fixture and
rendered other fixtures while the server-rendered Villarreal vs Sabah FA
heading remained mounted. The canonical URL stayed on the Villarreal match.

The candidate omits homepage-only HTML when generating a match route. The
browser receives only the selected fixture's public data and ignores live
updates for other fixtures. The approved match header and existing prediction
card components still render. The league page keeps its existing dedicated
renderer and its localized league URL during language changes.

To repeat locally, run the two revisions on separate local ports with the same
public snapshot containing fixture 1635749 and isolated databases. Run
`python tests/browser_page_isolation.py BEFORE_URL AFTER_URL EVIDENCE_DIR`
and `python tests/browser_match_navigation.py BEFORE_URL AFTER_URL`.
Run `python -m unittest discover -s tests -q` for the integration suite.
