# Match and league visual comparison

The images use the same captured public fixture data and existing brand assets
on both revisions. No customer or private prediction data was used. Match
1557506 is a settled Tottenham–Arsenal fixture. League 39 is the Premier
League. Match scores and outcomes shown come from the existing site snapshot.

| Surface | Before | After |
|---|---|---|
| Match desktop | [Before](match-desktop-before.jpg) | [After](match-desktop-after.jpg) |
| Match iPhone | [Before](match-iphone-390-before.jpg) | [After](match-iphone-390-after.jpg) |
| League desktop | [Before](league-desktop-before.jpg) | [After](league-desktop-after.jpg) |
| League iPhone | [Before](league-iphone-390-before.jpg) | [After](league-iphone-390-after.jpg) |

Production source for the comparison was dc11a3578c8e2967b3502eadd8a18342291f6d67.
Run the existing Python integration suite and the dedicated browser scripts
against isolated baseline and candidate instances using identical fixture data.
The data snapshots and databases are excluded from this branch.

The dedicated-page suite checked 80 localized page renders across desktop and
320, 375, and 390 CSS-pixel iPhone profiles. All passed status, score, canonical
link, overflow, and control placement checks. The navigation suite checked
pixel equality and exercised the existing free and locked routes and controls.

On an isolated loopback benchmark with six warmups and 20 measured full
response reads per URL, match median moved from 12.78 to 13.60 ms and league
median from 3.89 to 4.00 ms. Match bytes moved from 323,430 to 330,151 and league
bytes from 11,781 to 17,520 uncompressed. Browser activity shared the local
executor during this sample. These values are not production latency targets.
