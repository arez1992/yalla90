"""Site settings. Edit leagues, big clubs and prices here."""
import os

# ---- leagues (API-Football ids). country = API-Football country name, cc = ISO code for translated country names
# kind "league" = domestic league (own model), "cup" = international or domestic cup competition (pooled model)
LEAGUES = [
    # id,  country,                name,                         cc,       kind
    (2,    "World",                "UEFA Champions League",       "EU",     "cup"),
    (3,    "World",                "UEFA Europa League",          "EU",     "cup"),
    (848,  "World",                "UEFA Conference League",      "EU",     "cup"),
    (13,   "World",                "CONMEBOL Libertadores",       "005",    "cup"),   # 005 = South America (UN M.49)
    # domestic cups: lower-division clubs join, so they use the pooled cup model (unknown teams are flagged as less reliable)
    (45,   "England",              "FA Cup",                      "GB-ENG", "cup"),
    (48,   "England",              "League Cup",                  "GB-ENG", "cup"),
    (143,  "Spain",                "Copa del Rey",                "ES",     "cup"),
    (137,  "Italy",                "Coppa Italia",                "IT",     "cup"),
    (81,   "Germany",              "DFB Pokal",                   "DE",     "cup"),
    (66,   "France",               "Coupe de France",             "FR",     "cup"),
    (39,   "England",              "Premier League",              "GB-ENG", "league"),
    (40,   "England",              "Championship",                "GB-ENG", "league"),
    (141,  "Spain",                "Segunda División",            "ES",     "league"),
    (136,  "Italy",                "Serie B",                     "IT",     "league"),
    (79,   "Germany",              "2. Bundesliga",               "DE",     "league"),
    (62,   "France",               "Ligue 2",                     "FR",     "league"),
    (140,  "Spain",                "La Liga",                     "ES",     "league"),
    (135,  "Italy",                "Serie A",                     "IT",     "league"),
    (78,   "Germany",              "Bundesliga",                  "DE",     "league"),
    (61,   "France",               "Ligue 1",                     "FR",     "league"),
    (88,   "Netherlands",          "Eredivisie",                  "NL",     "league"),
    (94,   "Portugal",             "Primeira Liga",               "PT",     "league"),
    (144,  "Belgium",              "Jupiler Pro League",          "BE",     "league"),
    (203,  "Turkey",               "Süper Lig",                   "TR",     "league"),
    (179,  "Scotland",             "Premiership",                 "GB-SCT", "league"),
    (197,  "Greece",               "Super League 1",              "GR",     "league"),
    (218,  "Austria",              "Bundesliga",                  "AT",     "league"),
    (207,  "Switzerland",          "Super League",                "CH",     "league"),
    (119,  "Denmark",              "Superliga",                   "DK",     "league"),
    (113,  "Sweden",               "Allsvenskan",                 "SE",     "league"),
    (103,  "Norway",               "Eliteserien",                 "NO",     "league"),
    (106,  "Poland",               "Ekstraklasa",                 "PL",     "league"),
    (307,  "Saudi-Arabia",         "Pro League",                  "SA",     "league"),
    (None, "Iraq",                 "Iraqi League",                "IQ",     "league"),  # id looked up by country
    (71,   "Brazil",               "Serie A",                     "BR",     "league"),
    (128,  "Argentina",            "Liga Profesional Argentina",  "AR",     "league"),
    (239,  "Colombia",             "Primera A",                   "CO",     "league"),
    (253,  "USA",                  "Major League Soccer",         "US",     "league"),
    (262,  "Mexico",               "Liga MX",                     "MX",     "league"),
    (98,   "Japan",                "J1 League",                   "JP",     "league"),
    (292,  "South-Korea",          "K League 1",                  "KR",     "league"),
    (188,  "Australia",            "A-League",                    "AU",     "league"),
]

# ---- free picks: 3 a day, never involving big clubs or strong teams
FREE_PER_DAY = 3
FREE_EXCLUDE_TOP = 6            # teams in the top N of their league table are "strong"
BIG_CLUBS = [                   # lower-case keywords matched inside team names
    "real madrid", "barcelona", "atletico madrid", "atlético", "bayern", "dortmund", "leverkusen", "leipzig",
    "paris saint", "psg", "marseille", "lyon", "monaco", "manchester city", "manchester united", "man city", "man united",
    "liverpool", "arsenal", "chelsea", "tottenham", "newcastle", "aston villa", "juventus", "inter", "ac milan", "napoli",
    "roma", "lazio", "atalanta", "ajax", "psv", "feyenoord", "benfica", "porto", "sporting", "braga", "galatasaray",
    "fenerbahce", "fenerbahçe", "besiktas", "beşiktaş", "trabzonspor", "celtic", "rangers", "olympiacos", "panathinaikos",
    "club brugge", "anderlecht", "al hilal", "al-hilal", "al nassr", "al-nassr", "al ittihad", "al-ittihad", "al ahli",
    "al-ahli", "al ahly", "zamalek", "flamengo", "palmeiras", "corinthians", "sao paulo", "são paulo", "boca juniors",
    "river plate", "inter miami", "la galaxy", "america", "américa", "monterrey", "tigres", "salzburg", "basel",
    "young boys", "copenhagen", "fc københavn", "al sadd", "al-sadd", "al ain", "al-ain", "wydad", "raja",
    "al shorta", "al-shorta", "al zawraa", "al-zawraa", "al quwa al jawiya", "al-quwa al-jawiya",
]

# ---- model
INJURY_EFFECT = 0.015           # each confirmed absent player lowers his team's expected goals by 1.5% (max 5 players)
XG_WEIGHT = 0.5                 # how much team ratings use real xG instead of goals (0 = goals only)
XG_CALLS_PER_BUILD = 40         # API calls per build for match statistics (20 matches per call); old matches are filled in gradually

# ---- premium plans (USD, paid in USDT through NOWPayments). Change prices freely.
PLANS = {
    "week":  {"days": 7,   "price": 4.99},
    "month": {"days": 30,  "price": 14.99},
    "year":  {"days": 365, "price": 99.00},
}
PAY_CURRENCY = os.environ.get("PAY_CURRENCY", "usdttrc20")   # USDT on TRON; "usdterc20", "usdtbsc" also possible

# ---- API usage
API_FOOTBALL_BASE = os.environ.get("API_FOOTBALL_BASE", "https://v3.football.api-sports.io")
API_RESERVE = 200               # stop calling when fewer daily requests than this remain
DAYS_AHEAD = 7                  # how many days of fixtures to predict
LIVE_EVERY_MIN = 5              # live scores: one request for all of today's matches, only while matches are being played
