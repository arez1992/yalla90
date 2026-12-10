"""Apply match-only client hooks while preserving the homepage template."""

HOOKS = (
    ("async function loadPremium(){\n",
     "async function loadPremium(){\n  if($('list').hidden)return;\n"),
    ("if(matchPage){$('list').innerHTML=selected?",
     "if(matchPage){if($('list').hidden)return;$('list').innerHTML=selected?"),
    ("pagePath(k,route?.[2])+(location.hash",
     "pagePath(k,route?.[2])+location.search+(location.hash"),
    ("    if(changed){renderList();if(!matchPage){renderAcc();renderLgs()}}",
     """    if(changed){
      renderList();
      const v=LIVE[route[2]], score=document.querySelector('[data-mc-score]'), status=document.querySelector('[data-mc-status]');
      if(v&&score&&Number.isInteger(v.hg)&&Number.isInteger(v.ag)){
        const value=document.createElement('strong');
        value.textContent=v.hg+'–'+v.ag;
        score.replaceChildren(value);
      }
      if(v&&status&&v.st){
        const label=FIN_ST.has(v.st)?L.ft:v.st==='HT'?L.htL:LIVE_ST.has(v.st)?L.liveL:v.st;
        status.textContent=label+(v.st!=='HT'&&Number.isInteger(v.el)&&LIVE_ST.has(v.st)?' '+nu(v.el)+'′':'');
      }
    }"""),
)


def isolate(template):
    for original, replacement in HOOKS:
        if template.count(original) != 1:
            raise ValueError("Match template client hook is unavailable")
        template = template.replace(original, replacement, 1)
    return template
