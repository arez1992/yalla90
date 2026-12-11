"""Reproduce isolated, labeled previews with fictional test inputs."""
from io import BytesIO
from pathlib import Path

from PIL import Image

from corporate import creative

OUTPUT = Path(__file__).parent
MATCH = {"home":"Northside Athletic","away":"Westport City","kickoff":"2026-12-14T19:00:00+00:00"}
PLAYERS = {
    "home":[f"Northside player {index}" for index in range(1,12)],
    "away":[f"Westport player {index}" for index in range(1,12)],
}
INPUTS = (
    ("01-breaking-news-static","Breaking News",{"lines":["Club issues update","New training base","Fictional bulletin"]},"static"),
    ("01-breaking-news-vertical","Breaking News",{"lines":["Club issues update","New training base","Fictional bulletin"]},"vertical"),
    ("02-match-preview","Match Preview",MATCH,"vertical"),
    ("03-starting-xi","Starting XI",{**MATCH,"lineups":PLAYERS},"vertical"),
    ("04-full-time","Full Time",{**MATCH,"score":[2,1]},"vertical"),
    ("05-transfer-news","Transfer News",{"lines":["Sample transfer","Midfielder joins","Northside Athletic"]},"vertical"),
    ("06-league-table","League Table",{"competition":9001,"season":2026,"rows":[[
        {"rank":i,"team":name,"points":35-3*i} for i,name in enumerate(
            ("Northside Athletic","Westport City","Harbor FC","Eastgate Rovers","Union Town","Kings Park","Lake Athletic","Metro Club"),1)
    ]]},"vertical"),
    ("07-top-scorers","Top Scorers",{"competition":9001,"season":2026,"rows":[
        {"name":f"Sample player {index}","team":"Northside" if index%2 else "Westport","goals":15-index}
        for index in range(1,9)
    ]},"vertical"),
)

for name, template, facts, layout in INPUTS:
    frame = creative.render(template,facts,layout,sample=True)
    frame.save(OUTPUT/(name+".jpg"),"JPEG",quality=89)
    with Image.open(OUTPUT/(name+".jpg")) as check:
        assert check.size==creative.FORMATS[layout] and check.format=="JPEG"
        check.verify()
    if name in ("01-breaking-news-vertical","04-full-time"):
        png=BytesIO()
        frame.save(png,"PNG")
        (OUTPUT/(name+".mp4")).write_bytes(creative.motion(png.getvalue()))
    print(name,frame.size)
