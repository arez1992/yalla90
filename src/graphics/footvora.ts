// FOOTVORA: the second TikTok account's own brand. Not just other colours: another layout on top of the same pages
// (centred header with a red ribbon, white sharp-edged cards, red footer band, square crests, other motion).
import { readFileSync } from "node:fs";
import { BUNDLED_LOGO } from "./assets";
import { footvoraWith, FOOTVORA_THEME } from "./footvora-skin";
export { FOOTVORA_THEME };

const YALLA_LOGO = `data:image/png;base64,${BUNDLED_LOGO.toString("base64")}`;
export const FV_LOGO_URI = `data:image/png;base64,${readFileSync(new URL("./logo-footvora.png", import.meta.url)).toString("base64")}`;
const LOGO = `data:image/png;base64,${readFileSync(new URL("./logo-footvora.png", import.meta.url)).toString("base64")}`;

/** Yalla 90 page -> FOOTVORA page (logo, name, layout skin). Apply after applyTheme(html, FOOTVORA_THEME). */
export const footvora = (html: string): string => footvoraWith(html, YALLA_LOGO, LOGO);
