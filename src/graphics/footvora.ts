// FOOTVORA: the second TikTok account's own brand. Not just other colours: another layout on top of the same pages
// (centred header with a red ribbon, white sharp-edged cards, red footer band, square crests, other motion).
import { readFileSync } from "node:fs";
import { BUNDLED_LOGO } from "./assets";

const YALLA_LOGO = `data:image/png;base64,${BUNDLED_LOGO.toString("base64")}`;
const LOGO = `data:image/png;base64,${readFileSync(new URL("./logo-footvora.png", import.meta.url)).toString("base64")}`;
const RED = "#F0222B", INK = "#0B0B0E";

export const FOOTVORA_THEME = {
  accent: RED, accent2: "#7A0A10", bg: INK, text: "#FFFFFF", muted: "#D4D4DA",
  heading: "Saira Condensed", body: "Inter", background: "diagonal", tagline: "Football News", radius: 0,
};

const SKIN = `<style data-footvora>
body[data-video] .bg{inset:0!important;animation:none!important;background:
  linear-gradient(118deg,transparent 0 64%,rgba(240,34,43,.85) 64% 71%,transparent 71% 74%,rgba(240,34,43,.35) 74% 76.5%,transparent 76.5%),
  linear-gradient(118deg,rgba(240,34,43,.25) 0 6%,transparent 6%),
  radial-gradient(ellipse 90% 60% at 50% 110%,rgba(240,34,43,.35),transparent 70%),${INK}!important}
body[data-video] .glow,body[data-video] .orb,body[data-video] .bigword,body[data-video] .grade,body[data-video] .rays{display:none!important}
body[data-video] .bgph{filter:grayscale(1) contrast(1.25) brightness(.8)!important}
body[data-video] .bgsh{background:linear-gradient(180deg,rgba(11,11,14,.55),rgba(11,11,14,.8) 45%,${INK} 85%)!important}
body[data-video] .wipe{background:#fff!important}
body[data-video] .top{justify-content:center!important;gap:26px}
body[data-video] .top img{width:110px!important;height:110px!important}
body[data-video] .league{text-align:left;flex:none;max-width:none!important;width:auto!important}
body[data-video] .ftb{bottom:120px!important}
body[data-video] .league .a{display:inline-block;background:${RED};color:#fff;padding:4px 18px;transform:skewX(-12deg);letter-spacing:3px}
body[data-video] .league .b{margin-top:6px;color:#fff;white-space:nowrap;overflow:visible!important;max-width:none!important}
body[data-video] .title{text-align:center;font-style:normal;text-transform:uppercase;letter-spacing:2px}
body[data-video]:has(.who) .title{text-align:left}
body[data-video] .title span{display:inline-block;background:${RED};color:#fff;padding:0 24px;margin-top:10px;transform:skewX(-10deg)}
body[data-video] .row,body[data-video] .rr{background:#fff!important;color:${INK}!important;border-radius:0!important;border-left:12px solid ${RED};box-shadow:0 10px 24px rgba(0,0,0,.45)}
body[data-video] .row .t,body[data-video] .rr .t,body[data-video] .rr .sc{color:${INK}!important}
body[data-video] .pill{background:${RED}!important;color:#fff!important;border-radius:0!important;transform:skewX(-10deg)}
body[data-video] .lg{display:inline-block;align-self:flex-start;background:#fff;color:${INK}!important;padding:0 16px;transform:skewX(-12deg)}
body[data-video] .crest{border-radius:14px!important;background:#fff!important;border:3px solid ${RED}!important;color:${INK}}
body[data-video] .bar{background:#fff!important;color:${INK}!important;border:none!important;border-radius:0!important;border-bottom:10px solid ${RED}!important}
body[data-video] .bar .team,body[data-video] .bar .score{color:${INK}!important}
body[data-video] .ft span,body[data-video] .ftb span{background:#fff!important;color:${RED}!important;border-radius:0!important;transform:skewX(-10deg)}
body[data-video] .counter{background:${RED};color:#fff!important;padding:2px 16px}
body[data-video] .foot{background:${RED};border:none!important;padding:14px 30px!important;clip-path:polygon(0 0,100% 0,96% 100%,0 100%)}
body[data-video] .foot .l span{color:${INK}!important}body[data-video] .foot .r{color:#fff!important}
body[data-video] .credit{color:rgba(255,255,255,.6)!important}
@keyframes slideR{0%{transform:translateY(-36px) scale(.92);opacity:0}100%{transform:none;opacity:1}}
@keyframes fadeUp{0%{transform:scale(.85);opacity:0}100%{transform:none;opacity:1}}
@keyframes sceneIn{0%{opacity:0;transform:scale(1.12)}100%{opacity:1;transform:none}}
@keyframes sceneOut{0%{opacity:1;transform:none}100%{opacity:0;transform:scale(.9)}}
@keyframes slam{0%{transform:translateY(-120px);opacity:0}100%{transform:none;opacity:1}}
</style>`;

/** Yalla 90 page -> FOOTVORA page (logo, name, layout skin). Apply after applyTheme(html, FOOTVORA_THEME). */
export function footvora(html: string): string {
  // The skin goes last in <body> so its keyframes win over the page's own.
  return html.split(YALLA_LOGO).join(LOGO)
    .replace(/YALLA<span>90<\/span>/g, "FOOT<span>VORA</span>").replace(/YALLA 90/g, "FOOTVORA").replace(/Football Never Stops/g, "Football News")
    .replace(/<\/body>/, SKIN + "</body>");
}
