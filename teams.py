"""Display names, 3-letter codes and club colours (keyword match, works for both data sources)."""
import hashlib, re

# keyword (lowercase, matched inside full name) : (short name, code, primary, secondary)
TEAMS = [
 ("arsenal","Arsenal","ARS","#EF0107","#FFFFFF"),("aston villa","Aston Villa","AVL","#670E36","#95BFE5"),
 ("bournemouth","Bournemouth","BOU","#DA291C","#000000"),("brentford","Brentford","BRE","#E30613","#FFFFFF"),
 ("brighton","Brighton","BHA","#0057B8","#FFFFFF"),("chelsea","Chelsea","CHE","#034694","#FFFFFF"),
 ("coventry","Coventry","COV","#6CABDD","#FFFFFF"),("crystal palace","Crystal Palace","CRY","#1B458F","#C4122E"),
 ("everton","Everton","EVE","#003399","#FFFFFF"),("fulham","Fulham","FUL","#FFFFFF","#000000"),
 ("hull","Hull City","HUL","#F5A12D","#000000"),("ipswich","Ipswich","IPS","#0044A9","#FFFFFF"),
 ("leeds","Leeds","LEE","#FFFFFF","#1D428A"),("liverpool","Liverpool","LIV","#C8102E","#F6EB61"),
 ("man city","Man City","MCI","#6CABDD","#FFFFFF"),("manchester city","Man City","MCI","#6CABDD","#FFFFFF"),
 ("man united","Man United","MUN","#DA291C","#FBE122"),("manchester united","Man United","MUN","#DA291C","#FBE122"),
 ("newcastle","Newcastle","NEW","#241F20","#FFFFFF"),("nottingham","Nottm Forest","NFO","#DD0000","#FFFFFF"),
 ("sunderland","Sunderland","SUN","#EB172B","#FFFFFF"),("tottenham","Tottenham","TOT","#FFFFFF","#132257"),
 ("west ham","West Ham","WHU","#7A263A","#1BB1E7"),("wolverhampton","Wolves","WOL","#FDB913","#231F20"),
 ("leicester","Leicester","LEI","#003090","#FDBE11"),("southampton","Southampton","SOU","#D71920","#FFFFFF"),
 ("burnley","Burnley","BUR","#6C1D45","#99D6EA"),
 ("athletic","Athletic Club","ATH","#EE2523","#FFFFFF"),("osasuna","Osasuna","OSA","#D91A21","#0A346F"),
 ("atlético","Atlético Madrid","ATM","#CB3524","#FFFFFF"),("atletico","Atlético Madrid","ATM","#CB3524","#FFFFFF"),
 ("alavés","Alavés","ALA","#0761AF","#FFFFFF"),("alaves","Alavés","ALA","#0761AF","#FFFFFF"),
 ("elche","Elche","ELC","#05642C","#FFFFFF"),("espanyol","Espanyol","ESP","#007FC8","#FFFFFF"),
 ("barcelona","Barcelona","BAR","#A50044","#004D98"),("getafe","Getafe","GET","#005999","#FFFFFF"),
 ("levante","Levante","LEV","#B4053F","#004D98"),("málaga","Málaga","MAL","#4FA3DC","#FFFFFF"),("malaga","Málaga","MAL","#4FA3DC","#FFFFFF"),
 ("celta","Celta Vigo","CEL","#8AC3EE","#FFFFFF"),("deportivo","Deportivo","DEP","#0067B1","#FFFFFF"),
 ("rayo","Rayo Vallecano","RAY","#FFFFFF","#E53027"),("betis","Real Betis","BET","#0BB363","#FFFFFF"),
 ("real madrid","Real Madrid","RMA","#FFFFFF","#FEBE10"),("santander","Racing Santander","RAC","#00764A","#FFFFFF"),
 ("sociedad","Real Sociedad","RSO","#0067B1","#FFFFFF"),("sevilla","Sevilla","SEV","#FFFFFF","#D4021D"),
 ("valencia","Valencia","VAL","#FFFFFF","#EE3524"),("villarreal","Villarreal","VIL","#FFE667","#005187"),
 ("mallorca","Mallorca","MLL","#E20613","#000000"),("girona","Girona","GIR","#CD2534","#FFFFFF"),
 ("oviedo","Oviedo","OVI","#0047AB","#FFFFFF"),
 ("köln","Köln","KOE","#ED1C24","#FFFFFF"),("koln","Köln","KOE","#ED1C24","#FFFFFF"),("union berlin","Union Berlin","FCU","#EB1923","#FFFFFF"),
 ("mainz","Mainz","M05","#C3141E","#FFFFFF"),("leverkusen","Leverkusen","B04","#E32221","#000000"),
 ("dortmund","Dortmund","BVB","#FDE100","#000000"),("gladbach","Gladbach","BMG","#FFFFFF","#000000"),("mönchengladbach","Gladbach","BMG","#FFFFFF","#000000"),
 ("frankfurt","Frankfurt","SGE","#E1000F","#000000"),("augsburg","Augsburg","FCA","#BA3733","#46714D"),
 ("bayern","Bayern","FCB","#DC052D","#FFFFFF"),("schalke","Schalke","S04","#004D9D","#FFFFFF"),
 ("hamburg","Hamburg","HSV","#0A3F86","#FFFFFF"),("leipzig","Leipzig","RBL","#FFFFFF","#DD0741"),
 ("freiburg","Freiburg","SCF","#000000","#E2001A"),("paderborn","Paderborn","SCP","#005CA9","#000000"),
 ("elversberg","Elversberg","SVE","#000000","#FFFFFF"),("bremen","Werder Bremen","SVW","#1D9053","#FFFFFF"),
 ("hoffenheim","Hoffenheim","TSG","#1961B5","#FFFFFF"),("stuttgart","Stuttgart","VFB","#FFFFFF","#E32219"),
 ("wolfsburg","Wolfsburg","WOB","#65B32E","#FFFFFF"),("heidenheim","Heidenheim","FCH","#E2001A","#003B79"),
 ("st. pauli","St. Pauli","STP","#624839","#FFFFFF"),
 ("auxerre","Auxerre","AJA","#FFFFFF","#0067B1"),("monaco","Monaco","ASM","#E7231C","#FFFFFF"),
 ("angers","Angers","SCO","#000000","#FFFFFF"),("troyes","Troyes","EST","#005BAB","#FFFFFF"),
 ("lorient","Lorient","FCL","#F58113","#000000"),("havre","Le Havre","HAC","#5C9DD6","#13234B"),
 ("le mans","Le Mans","LMF","#E30613","#FFD400"),("lille","Lille","LOSC","#E01E13","#1E2C5B"),
 ("nice","Nice","NIC","#E30613","#000000"),("lyon","Lyon","OL","#FFFFFF","#1A3A8F"),
 ("marseille","Marseille","OM","#FFFFFF","#2FAEE0"),("saint-germain","PSG","PSG","#004170","#DA291C"),
 ("paris fc","Paris FC","PFC","#11264A","#FFFFFF"),("strasbourg","Strasbourg","RCS","#009FE3","#FFFFFF"),
 ("lens","Lens","RCL","#FFE500","#E30613"),("brest","Brest","SB29","#E30613","#FFFFFF"),
 ("rennes","Rennes","SRFC","#E30613","#000000"),("rennais","Rennes","SRFC","#E30613","#000000"),
 ("toulouse","Toulouse","TFC","#5B2E86","#FFFFFF"),("nantes","Nantes","FCN","#FCE300","#00824B"),
 ("milan","Milan","MIL","#FB090B","#000000"),("monza","Monza","MON","#E2001A","#FFFFFF"),
 ("fiorentina","Fiorentina","FIO","#592C82","#FFFFFF"),("roma","Roma","ROM","#8E1F2F","#F0BC42"),
 ("atalanta","Atalanta","ATA","#1E71B8","#000000"),("bologna","Bologna","BOL","#1A2F48","#A21C26"),
 ("cagliari","Cagliari","CAG","#A6192E","#002350"),("como","Como","COM","#1C3F94","#FFFFFF"),
 ("inter","Inter","INT","#010E80","#000000"),("frosinone","Frosinone","FRO","#FFDD00","#0047AB"),
 ("genoa","Genoa","GEN","#A1182D","#002855"),("juventus","Juventus","JUV","#FFFFFF","#000000"),
 ("parma","Parma","PAR","#FFDD00","#1B4F9B"),("lazio","Lazio","LAZ","#87D8F7","#FFFFFF"),
 ("napoli","Napoli","NAP","#12A0D7","#FFFFFF"),("torino","Torino","TOR","#8B1D24","#FFFFFF"),
 ("lecce","Lecce","LEC","#FFE500","#E30613"),("sassuolo","Sassuolo","SAS","#00A752","#000000"),
 ("udinese","Udinese","UDI","#FFFFFF","#000000"),("venezia","Venezia","VEN","#F47920","#00563F"),
 ("verona","Verona","VER","#FFD100","#002F6C"),("cremonese","Cremonese","CRE","#E30613","#7D7D7D"),
 ("pisa","Pisa","PIS","#00205B","#000000"),("empoli","Empoli","EMP","#005BAC","#FFFFFF"),
]
# longer keywords first so "man city" wins over shorter generic matches like "milan" inside "internazionale milano"
TEAMS.sort(key=lambda t: -len(t[0]))
TEAMS = [t for t in TEAMS if t[0] != "milan"] + [("ac milan","Milan","MIL","#FB090B","#000000"), ("milan","Milan","MIL","#FB090B","#000000")]
TEAMS.sort(key=lambda t: -len(t[0]))

_STRIP = re.compile(r"\b(FC|AFC|CF|SC|SV|AC|AS|SS|SSC|US|UD|RC|RCD|CA|OGC|AJ|ES|SCO|TSG|BC|CFC|FSV|1\.|Calcio|\d{2,4})\b\.?", re.I)


def team_info(name):
    low = name.lower()
    if "internazionale" in low:
        return ["Inter", "INT", "#010E80", "#000000"]
    for k, short, code, c1, c2 in TEAMS:
        if k in low:
            return [short, code, c1, c2]
    short = re.sub(r"\s+", " ", _STRIP.sub("", name)).strip() or name
    h = int(hashlib.md5(name.encode()).hexdigest()[:6], 16)
    return [short, re.sub(r"[^A-Za-z]", "", short)[:3].upper() or "?", f"hsl({h % 360},55%,40%)", "#FFFFFF"]
