"""Apply match-only client hooks while preserving the homepage template."""

HOOKS = (
    ("async function loadPremium(){\n",
     "async function loadPremium(){\n  if($('list').hidden)return;\n"),
    ("if(matchPage){$('list').innerHTML=selected?",
     "if(matchPage){if($('list').hidden)return;$('list').innerHTML=selected?"),
    ("pagePath(k,route?.[2])+(location.hash",
     "pagePath(k,route?.[2])+location.search+(location.hash"),
    ("fetch('/api/live')", "fetch('/api/live?match_id='+encodeURIComponent(route[2]))"),
    ("const j=await r.json();let changed=false;",
     """const j=await r.json();let changed=false;
    j.live=j.mc&&!j.mc.stale&&!['NS','TBD'].includes(j.mc.st)?{[route[2]]:j.mc}:{};"""),
    ("    if(changed){renderList();if(!matchPage){renderAcc();renderLgs()}}",
     """    const v=j.mc, score=document.querySelector('[data-mc-score]'), status=document.querySelector('[data-mc-status]'), updated=document.querySelector('[data-mc-fresh]');
    if(v&&score&&updated&&status){
      status.dataset.phase=v.st;
      if(v.stale){
        score.replaceChildren();
        status.textContent=L.nodata;
      }else{
        const value=document.createElement('strong');
        value.textContent=Number.isInteger(v.hg)&&Number.isInteger(v.ag)?v.hg+'–'+v.ag:'';
        score.replaceChildren(value);
        const label=FIN_ST.has(v.st)?L.ft:v.st==='HT'?L.htL:LIVE_ST.has(v.st)?L.liveL:v.st;
        status.textContent=label+(v.st!=='HT'&&Number.isInteger(v.el)&&LIVE_ST.has(v.st)?' '+nu(v.el)+'′':'');
      }
      updated.dateTime=v.observed;
      updated.textContent=v.observed.slice(11,16)+' UTC';
      updated.hidden=false;
    }
    if(changed)renderList();"""),
    ("  liveT=setTimeout(livePoll,Object.keys(LIVE).length?45000:90000);",
     """  const phase=document.querySelector('[data-mc-status]'), time=document.querySelector('[data-mc-fresh]');
  const when=time?.dateTime&&Date.parse(time.dateTime);
  if(phase&&LIVE_ST.has(phase.dataset.phase)&&when&&Date.now()-when>480000){
    phase.textContent=L.nodata;
    document.querySelector('[data-mc-score]')?.replaceChildren();
  }
  liveT=setTimeout(livePoll,Object.keys(LIVE).length?45000:90000);"""),
)


def isolate(template):
    for original, replacement in HOOKS:
        if template.count(original) != 1:
            raise ValueError("Match template client hook is unavailable")
        template = template.replace(original, replacement, 1)
    return template
