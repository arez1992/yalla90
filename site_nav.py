"""Top navigation row shared by every public page: Home · Analysis · Latest predictions."""
from html import escape

HOME = {"en": "Home", "ar": "الرئيسية", "ku": "سەرەکی", "es": "Inicio", "pt": "Início", "fr": "Accueil",
        "tr": "Ana sayfa", "fa": "خانه", "id": "Beranda", "hi": "होम"}
LATEST = {"en": "Latest predictions", "ar": "أحدث التوقعات", "ku": "دوایین پێشبینییەکان",
          "es": "Últimos pronósticos", "pt": "Últimos palpites", "fr": "Derniers pronostics",
          "tr": "Son tahminler", "fa": "آخرین پیش‌بینی‌ها", "id": "Prediksi terbaru", "hi": "ताज़ा पूर्वानुमान"}
LATEST_SUB = {"en": "Our predictions against the real final results", "ar": "توقعاتنا مقارنة بالنتائج النهائية الحقيقية",
              "ku": "پێشبینییەکانمان بەراورد بە ئەنجامی کۆتایی ڕاستەقینە", "es": "Nuestros pronósticos frente a los resultados reales",
              "pt": "Nossos palpites comparados aos resultados reais", "fr": "Nos pronostics face aux résultats réels",
              "tr": "Tahminlerimiz ve gerçek maç sonuçları", "fa": "پیش‌بینی‌های ما در برابر نتایج واقعی",
              "id": "Prediksi kami dibandingkan hasil akhir sebenarnya", "hi": "हमारे पूर्वानुमान बनाम असली नतीजे"}

LEADER = {"en": "Leaderboard", "ar": "الترتيب", "ku": "ڕیزبەندی", "es": "Clasificación", "pt": "Classificação",
          "fr": "Classement", "tr": "Sıralama", "fa": "رده‌بندی", "id": "Peringkat", "hi": "लीडरबोर्ड"}
PROFILE = {"en": "Profile", "ar": "الملف الشخصي", "ku": "پرۆفایل", "es": "Perfil", "pt": "Perfil", "fr": "Profil",
           "tr": "Profil", "fa": "پروفایل", "id": "Profil", "hi": "प्रोफ़ाइल"}

ICONS = {
    "leaderboard": '<path d="M8 21h8M12 17v4M7 4h10v5a5 5 0 0 1-10 0z"/><path d="M17 5h3v2a3 3 0 0 1-3 3M7 5H4v2a3 3 0 0 0 3 3"/>',
    "home": '<path d="M3 11l9-7 9 7"/><path d="M5 10v10h14V10"/><path d="M10 20v-6h4v6"/>',
    "analysis": '<path d="M4 19V5M4 19h16M8 15l4-4 3 3 5-6"/>',
    "latest": '<path d="M9 6h11M9 12h11M9 18h11"/><path d="M4 6l1 1 2-2M4 12l1 1 2-2M4 18l1 1 2-2"/>',
}

STYLE = ("<style>.top .brand img{width:103px;height:30px;object-fit:contain;background:#081310;border-radius:5px;display:block}"
         ".top .w{display:flex;align-items:center;min-height:60px}"
         ".site-bar{position:sticky;top:0;z-index:20;background:color-mix(in srgb,var(--bg,#f0f2f0) 92%,transparent);"
         "backdrop-filter:blur(12px);-webkit-backdrop-filter:blur(12px);border-bottom:1px solid var(--line)}"
         ".site-bar~.strip,.site-bar~* .strip{top:57px!important}aside{top:210px!important}[id]{scroll-margin-top:130px}"
         ".site-nav{display:flex;gap:8px;overflow-x:auto;padding-block:10px;scrollbar-width:none}"
         ".site-nav::-webkit-scrollbar{display:none}"
         ".site-nav a{flex:none;display:inline-flex;align-items:center;gap:6px;min-height:36px;padding:0 14px;"
         "border-radius:999px;background:var(--sf);border:1px solid var(--line);color:var(--ink);font-weight:700;"
         "font-size:14px;text-decoration:none}"
         ".site-nav a:hover,.site-nav a:focus-visible{border-color:var(--acc);color:var(--acc);outline:none}"
         ".site-nav a[aria-current=page]{background:var(--acc);border-color:var(--acc);color:light-dark(#fff,#0b120c)}"
         ".site-nav a svg{width:16px;height:16px;color:var(--acc);fill:none;stroke:currentColor;stroke-width:2;"
         "stroke-linecap:round;stroke-linejoin:round}"
         ".site-nav a[aria-current=page] svg{color:inherit}</style>")


def prefix(language):
    return "" if language == "en" else f"/lang/{language}"


def home_path(language):
    return prefix(language) or "/"


def latest_path(language):
    return prefix(language) + "/latest"


def leaderboard_path(language):
    return prefix(language) + "/leaderboard"


def profile_path(language):
    return prefix(language) + "/profile"


def nav(language, active="", analysis_label=None):
    items = [("home", home_path(language), HOME.get(language, HOME["en"]))]
    if analysis_label:
        items.append(("analysis", prefix(language) + "/analysis", analysis_label))
    items.append(("latest", latest_path(language), LATEST.get(language, LATEST["en"])))
    items.append(("leaderboard", leaderboard_path(language), LEADER.get(language, LEADER["en"])))
    current = ' aria-current="page"'
    links = "".join(
        f'<a href="{href}"{current if key == active else ""}>'
        f'<svg viewBox="0 0 24 24" aria-hidden="true">{ICONS[key]}</svg>{escape(label)}</a>'
        for key, href, label in items)
    return (f'{STYLE}<div class="site-bar"><nav class="w site-nav" '
            f'aria-label="{escape(HOME.get(language, "Home"), quote=True)}">{links}</nav></div>'
            '<script>document.currentScript.previousElementSibling.addEventListener("click",function(e){'
            'var a=e.target.closest("a");if(!a||a.getAttribute("href").charAt(0)==="#")return;'
            'var u=new URL(a.href,location.href);if(u.pathname.replace(/\\/$/,"")===location.pathname.replace(/\\/$/,"")){'
            'e.preventDefault();scrollTo({top:0,behavior:"smooth"});}});</script>')
