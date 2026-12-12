(() => {
  const root=document.getElementById('v-corp'), setting=document.getElementById('corporate-provider-settings');
  if(!root||!setting)return;
  const words={
    en:['Corporate Center','Executive Office','Departments','Operations','Finance','AI Models & Usage','Approvals','Reports','Memory','Command Center','Emergency stop','Refresh','Available','Save','Role','Provider settings'],
    ku:['ناوەندی کۆمپانیا','نووسینگەی بەڕێوەبەر','بەشەکان','کارگێڕی','دارایی','مۆدێل و بەکارهێنان','پەسەندکردن','ڕاپۆرتەکان','بیرگە','ناوەندی فرمان','ڕاگرتنی فریاکەوتن','نوێکردنەوە','بەردەست','پاشەکەوت','ڕۆڵ','ڕێکخستنی دابینکەران'],
    ar:['مركز الشركة','المكتب التنفيذي','الأقسام','العمليات','المالية','النماذج والاستخدام','الموافقات','التقارير','الذاكرة','مركز الأوامر','إيقاف طارئ','تحديث','متاح','حفظ','الدور','إعدادات المزودين']
  };
  let lang='ku', pane=1, role='', query='', state=null, active='', pending=0, notice='', view='hq', socialData=null, extras=null, photoDiscovery=null, photoCandidate=null;
  const t=(value)=>window.YallaLocale?.translate(value,lang)??value;
  const plain=(tag,text,cls)=>{const element=document.createElement(tag);
    if(text!==undefined)element.textContent=text;
    if(cls)element.className=cls;
    return element;
  };
  const $=(tag,text,cls)=>plain(tag,t(text),cls);
  const paths={
    office:'M3 21h18M5 21V9l7-5 7 5v12M9 21v-5h6v5M9 11h.01M15 11h.01',
    management:'M4 4h6v7H4zM14 4h6v4h-6zM14 12h6v8h-6zM4 15h6v5H4z',
    social:'M4 5h16v11H9l-5 4zM8 10h8',
    settings:'M4 7h16M4 17h16M8 4v6M16 14v6',
    wallet:'M3 6h16a2 2 0 0 1 2 2v11H5a2 2 0 0 1-2-2zM21 10h-6v5h6',
    people:'M17 21v-2a4 4 0 0 0-4-4H7a4 4 0 0 0-4 4v2M20 21v-2a4 4 0 0 0-2-3.5M14 7a4 4 0 1 1-8 0 4 4 0 0 1 8 0z',
    approval:'M5 4h14v16H5zM8 12l3 3 5-6',
    report:'M5 4h11l3 3v13H5zM8 15h8M8 11h8',
    operations:'M3 12h4l3-7 4 14 3-7h4',
    brain:'M7 18a4 4 0 0 1-4-4c0-1 .5-2 1-3 0-3 2-5 5-5 1-3 5-3 6 0 3 0 5 2 5 5 1 1 1 2 1 3a4 4 0 0 1-4 4M12 5v14M7 9l2 3M17 9l-2 3',
    command:'M4 5h16v14H4zM7 9l3 3-3 3M12 15h4',
    refresh:'M20 11a8 8 0 1 0-2 6M20 5v6h-6',
    stop:'M9 3h6l6 6v6l-6 6H9l-6-6V9zM12 8v5M12 16h.01'
  };
  function mark(name){
    const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');
    svg.setAttribute('viewBox','0 0 24 24');svg.setAttribute('aria-hidden','true');svg.classList.add('cc-icon');
    const path=document.createElementNS(svg.namespaceURI,'path');
    path.setAttribute('d',paths[name]||paths.report);svg.append(path);return svg;
  }
  const withIcon=(node,name)=>{node.prepend(mark(name));return node};
  const styled=(node,name)=>{node.classList.add(name);return node};

  const label=(i)=>words[lang][i];
  const api=async(op,data,opt='')=>{
    const auth=localStorage.getItem('kp_admin');
    const headers={Authorization:'Bearer '+auth};
    if(data){headers['Content-Type']='application/json';headers['X-Corporate-CSRF']=state.csrf}
    const r=await fetch('/api/admin/corporate'+(op?'/'+op:'')+opt,
      {method:data?'POST':'GET',headers,cache:'no-store',...(data?{body:JSON.stringify(data)}:{})});
    const response=await r.json();
    if(!r.ok)throw new Error(typeof response.detail==='string'?response.detail:'Corporate request failed');
    return response;
  };
  const btn=(title,handler,cls='btn')=>{const b=$('button',title,cls);
    b.type='button';b.addEventListener('click',async()=>{b.disabled=true;try{await handler()}catch(e){notice=e.message;render()}finally{b.disabled=false}});return b;};
  const box=(title,...children)=>{const out=$('section',undefined,'card');out.append($('h2',title),...children);return out;};
  const pre=(v)=>window.YallaPresentation.human(v,plain,t,money);
  const empty=(records,message='No records yet')=>records.length?records:[$('p',message,'cc-empty')];
  const disclosure=(title,...nodes)=>{const panel=$('details',undefined,'cc-disclosure');
    panel.append($('summary',title),...nodes);return panel;};
  const detail=(title,v,...controls)=>{const out=$('details');out.append($('summary',title),pre(v));if(controls.length){const toolbar=$('div',undefined,'cc-actions');toolbar.append(...controls);out.append(toolbar)}return out;};
  const grid=(...nodes)=>{const g=$('div',undefined,'cc-grid');g.append(...nodes);return g;};
  // Corporate Responsibilities & Revenue Strategy V2.0: duties, collaborators, success measure and daily slot.
  function charterCard(dept){
    const c=dept.charter; if(!c)return $('div');
    const card=styled(box(c.name),'cc-charter');
    const head=plain('p',c.title+' · '+c.focus,'cc-charter-title');head.dir='auto';
    card.append(head);
    if(c.note){const n=plain('p',c.note,'cc-charter-note');n.dir='auto';card.append(n);}
    const duties=plain('ol',undefined,'cc-charter-duties');duties.dir='rtl';
    c.duties.forEach(d=>duties.append(plain('li',d)));
    const collab=plain('div',undefined,'cc-charter-chips');
    c.collaborators.forEach(code=>{const chip=plain('button',code,'cc-chip');chip.type='button';
      chip.addEventListener('click',async()=>{role=code;await refresh()});collab.append(chip);});
    const kpi=plain('p',c.kpi,'cc-charter-kpi');kpi.dir='rtl';
    const slots=plain('p','🕒 '+(c.daily_slots||[]).join(' · ')+' (Asia/Baghdad)','cc-muted');
    card.append(plain('h3','ئەرکەکان'),duties,plain('h3','هاوکاری'),collab,plain('h3','پێوەری سەرکەوتن'),kpi,
      plain('h3','کاتی کارکردنی ڕۆژانە'),slots);
    return card;
  }
  if(!document.getElementById('cc-charter-style')){const st=document.createElement('style');st.id='cc-charter-style';
    st.textContent=`.cc-charter h3{margin:14px 0 6px;font-size:14px;color:var(--acc,#22c37b)}
.cc-charter-title{font-weight:800;font-size:16px;margin:0}
.cc-charter-note{background:rgba(242,193,78,.12);border-radius:10px;padding:8px 10px;margin:8px 0}
.cc-charter-duties{margin:0;padding-inline-start:22px;line-height:1.75;text-align:start}
.cc-charter-kpi{font-weight:700;margin:0}
.cc-charter-chips{display:flex;flex-wrap:wrap;gap:6px}
.cc-chip{min-height:32px;padding:0 12px;border-radius:999px;border:1px solid rgba(255,255,255,.18);background:rgba(34,195,123,.12);color:inherit;font-weight:800;cursor:pointer}
.cc-chip:hover{border-color:#22c37b}
.cc-goal{font-weight:700;line-height:1.7}`;document.head.append(st);}
  const money=(n)=>n===null||n===undefined?'—':(n<0?'−$':'$')+window.YallaPresentation.decimal(Math.abs(n));
  const select=(pairs)=>{const s=$('select');pairs.forEach(([id,name])=>{const o=$('option',name);o.value=id;s.add(o)});return s;};
  const form=(title,fields,submit)=>{
    const f=$('form'),stack=$('div',undefined,'cc-fields'), fieldsByName={};
    for(const [name,description,type,value,choices] of fields){
      const l=$('label',description,'f');
      const input=type==='select'?select(choices):$(type==='textarea'?'textarea':'input');
      const places=type==='usd'?6:type==='usd-cents'?2:0;
      if(type!=='select'&&type!=='textarea')input.type=places?'text':type;
      if(places){input.inputMode='decimal';input.dir='ltr';input.autocomplete='off';input.maxLength=24}
      if(type==='checkbox')l.classList.add('cc-check');
      if(type==='checkbox')input.checked=!!value;else input.value=places?window.YallaPresentation.decimal(value,places):value??'';
      input.name=name;
      if(type==='password'){input.autocomplete='new-password';input.spellcheck=false}
      if(type==='number')input.min='0';
      l.append(input);stack.append(l);fieldsByName[name]=[input,type];
    }
    const send=$('button',title,'btn');send.type='submit';
    f.append(stack,send);
    f.addEventListener('submit',async e=>{
      e.preventDefault();send.disabled=true;
      const out={};
      try{
        for(const [key,[input,type]] of Object.entries(fieldsByName)){
          if(type==='usd'||type==='usd-cents'){
            const places=type==='usd'?6:2;
            const amount=window.YallaPresentation.units(input.value,places);
            if(amount===null){
              input.setCustomValidity(t(places===6?'Enter a non-negative USD amount with at most six decimal places.':
                'Enter a non-negative USD amount with at most two decimal places.'));
              input.addEventListener('input',()=>input.setCustomValidity(''),{once:true});
              input.reportValidity();return;
            }
            out[key]=amount;
          }else out[key]=type==='checkbox'?input.checked:type==='number'&&input.value!==''?Number(input.value):input.value;
          if(type==='password')input.value='';
        }
        await submit(out);
      }catch(err){notice=err.message;render()}finally{send.disabled=false}
    });
    return f;
  };
  const post=async(op,payload)=>{const r=await api(op,payload);
    if(op==='photo-search'||op==='photo-instagram')photoDiscovery=r;
    if(op==='photo-candidate')photoCandidate=r;
    notice=r.approval?
    t('Approval created')+' · '+r.approval+(r.estimated_max_micro_usd===undefined?'':' · '+money(r.estimated_max_micro_usd)):
    (r.state||r.status||'Saved');await refresh();return r;};
  function loadExtras() {
    if(extras)return extras;
    const css=$('link');css.rel='stylesheet';css.href='/admin/corporate-assets/office.css';document.head.append(css);
    extras=Promise.all(['headquarters.js','social_ui.js','presentation.js','locale.js'].map(name=>new Promise((resolve,reject)=>{
      const script=$('script');script.src='/admin/corporate-assets/'+name;script.onload=resolve;script.onerror=reject;
      document.head.append(script);
    })));
    return extras;
  }
  const socialKit=()=>window.YallaSocial?.ui({$,btn,form,box,detail,grid,pre,post,money,select,t,empty,disclosure,request:api});
  async function getOffice(etag) {
    const auth=localStorage.getItem('kp_admin');
    const r=await fetch('/api/admin/corporate/office',{headers:{Authorization:'Bearer '+auth,
        ...(etag?{'If-None-Match':etag}:{})},cache:'no-store'});
    if(r.status===304)return {etag};
    if(!r.ok)throw Error('Office unavailable');
    return {data:await r.json(),etag:r.headers.get('ETag')||''};
  }
  async function refresh(){
    const key=++pending;
    try{
      const p=new URLSearchParams();
      if(role&&pane===2)p.set('role',role);
      if(query&&pane===8)p.set('q',query);
      const next=await api('',null,p.size?'?'+p:'');
      if(key!==pending)return;
      state=next;
      await loadExtras();
      if(active==='se'||pane===10){
        try{const social=await api('social');if(key===pending)socialData=social}catch{socialData=null}
      }
    }catch(e){if(key===pending){state=null;notice=e.message}}
    if(key===pending)render();
  }
  const caps=(record)=>[['monthly','Monthly limit (USD)','usd',record.monthly],
    ['daily','Daily limit (USD)','usd',record.daily]];
  const roleOptions=()=>state.roles.map(x=>[x.id,x.id+' · '+t(x.department)]);
  const models=()=>[['','—'],...state.models.map(x=>[x.id,x.name])];
  function providerUI(){
    const view=grid(...state.providers.map(r=>box(r.name==='openai'?'OpenAI':'Google Gemini',
      $('p',(r.configured?'•••••• '+t('configured'):t('Not configured'))+' · '+t(r.status),'cc-muted'),
      disclosure('Configuration',pre({last_success:r.verified_at,error:r.error,monthly:money(r.monthly),daily:money(r.daily)}),form('Save key',[['key','API key','password',''],['confirm','Confirm replacement','checkbox',false]],
        p=>post('credentials',{...p,provider:r.name})),
      form(label(13),[['enabled','Provider enabled','checkbox',r.enabled],...caps(r)],
        p=>post('provider',{...p,id:r.name})),
      $('p',r.name==='openai'?'Registry tiers: economy, standard, executive.':'Registry tiers: Flash-Lite, Flash, approved alternative.','cc-muted'),
      btn('Test connection (model list)',()=>post('test-provider',{provider:r.name})),
      btn('Remove key',()=>{if(confirm(t('Remove the saved key?')))return post('credentials',{provider:r.name,remove:true,confirm:true})}))
    )));
    view.classList.add('cc-provider-grid');return view;
  }
  function taskForm(command=false,selected='CEO'){
    return form(command?'Create scoped command':'Create task',[
      ['role',label(14),'select',selected,roleOptions()],['title','Title','text',''],
      ['objective',lang==='ku'?'ئامانج یان فرمان':'Objective or directive','textarea',''],
      ['priority','Priority','select','normal',[['low','Low'],['normal','Normal'],['high','High'],['critical','Critical']]],
      ['mode','Execution mode','select','deterministic',[['deterministic','Local report'],['assisted','AI recommendation · requires approval']]],
      ['deadline','Deadline with offset (optional)','text',''],['dependencies','Dependency task IDs, comma separated','text',''],
      ['sources','Source references, comma separated','text','']
    ],p=>post(command?'command':'task',{...p,
      title:p.title||(command?'Executive directive':''),
      deadline:p.deadline||null,dependencies:p.dependencies.split(',').map(x=>x.trim()).filter(Boolean),
      sources:p.sources.split(',').map(x=>x.trim()).filter(Boolean)}));
  }
  const translateTaskState=(state)=>t(state);
  async function downloadCreative(id,layout,side="home",candidate=false){
    const response=await fetch('/api/admin/corporate/creative-preview/'+encodeURIComponent(id)+'?layout='+layout+'&side='+side+(candidate?'&candidate=true':''),{
      headers:{Authorization:'Bearer '+localStorage.getItem('kp_admin')},cache:'no-store'
    });
    if(!response.ok)throw new Error((await response.json()).detail||'Creative preview unavailable');
    const url=URL.createObjectURL(await response.blob());
    const link=plain('a');
    link.href=url;link.download=candidate?'yalla90-NOT-APPROVED-'+response.headers.get('X-Creative-Render-SHA256')+'.png':
      'yalla90-internal-'+layout+(layout==='motion'?'.mp4':'.png');
    if(candidate){notice='NOT APPROVED · '+response.headers.get('X-Creative-Reference')+' · '+response.headers.get('X-Creative-Reference-SHA256');render()}
    link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
  }
  function taskUI(tasks){
    return tasks.map(t=>{
      const controls=[];
      if(!['running','completed','cancelled'].includes(t.state)){
        const allowed=state.approvals.find(a=>a.task===t.id&&a.action==='generate'&&a.status==='approved');
        controls.push(btn(allowed?'Run approved request':t.mode==='assisted'?'Estimate and request approval':'Run locally',
          ()=>post('execute',{id:t.id,...(allowed?{approval:allowed.id}:{})})));
        if(t.mode==='deterministic')controls.push(btn('Queue',()=>post('queue',{id:t.id})));
        controls.push(btn('Cancel',()=>post('cancel',{id:t.id})));
      }
      const preview=t.result?.creative;
      if(t.role==='QA'&&preview?.source_status==='verified'&&preview.template!=='Daily Model Performance'){
        if(!Object.keys(preview.validated_previews||{}).length){
          if(preview.template==='Breaking News')controls.push(btn('Download unapproved static proof',()=>downloadCreative(preview.plan_id,'static','home',true)));
          controls.push(btn('Download unapproved vertical proof',()=>downloadCreative(preview.plan_id,'vertical','home',true)));
          if(preview.template==='Starting XI')controls.push(btn('Download unapproved away proof',()=>downloadCreative(preview.plan_id,'vertical','away',true)));
        }
        if(preview.validated_previews?.['static:home']){
          controls.push(btn('Download internal graphic',()=>downloadCreative(preview.plan_id,'static')));
        }
        for(const side of ['home','away']){
          if(!preview.validated_previews?.['vertical:'+side])continue;
          const suffix=preview.template==='Starting XI'?' · '+side:'';
          controls.push(btn('Download internal graphic'+suffix,()=>downloadCreative(preview.plan_id,'vertical',side)),
            btn('Download internal vertical video'+suffix,()=>downloadCreative(preview.plan_id,'motion',side)));
        }
      }
      return detail(t.role+' · '+t.title+' · '+translateTaskState(t.state),{...t,estimated:money(t.estimate),spent:money(t.actual)},...controls);
    });
  }
  function modelUI(){
    return form('Save model',[
      ['provider','Provider','select','openai',[['openai','OpenAI'],['gemini','Gemini']]],['model_id','Exact provider ID','text',''],
      ['name','Display name','text',''],['tier','Tier','select','standard',['economy','standard','executive'].map(x=>[x,x])],
      ['availability','Account availability','select','unverified',['unverified','available','unavailable','retired'].map(x=>[x,x])],
      ['enabled','Model enabled','checkbox',false],['pricing_source','Official pricing source','text',''],
      ['verified_at','Pricing verification timestamp with offset','text',''],
      ...['input','cached','output','thinking'].map(x=>[x+'_rate',x+' price · milli USD per million tokens','number','']),
      ...[['context_limit',4096],['input_limit',3000],['output_limit',500],['thinking_limit',0]].map(([x,v])=>[x,x.replace('_',' '),'number',v])
    ],p=>post('model',{...p,name:p.name||p.model_id,verified_at:p.verified_at||null,
      ...Object.fromEntries(['input','cached','output','thinking'].filter(x=>p[x+'_rate']==='').map(x=>[x+'_rate',null]))}));
  }
  function memUI(item={}){
    return form(item.id?'Save next version':'Save memory',[
      ['kind','Category','select',item.kind||'objective',['objective','responsibility','policy','strategy','decision','directive','kpi','expense','proposal','risk','incident','report'].map(x=>[x,x])],
      ['role',label(14),'select',item.role||'',[['','Shared'],...roleOptions()]],
      ['title','Title','text',item.title],['body','Body','textarea',item.body]
    ],p=>post('memory',{...p,role:p.role||null,...(item.id?{id:item.id,version:item.version}:{})}));
  }
  function renderPane(){
    const queue=state.tasks, metrics=state.metrics, settings=state.settings;
    if(pane===10)return socialKit()?.pane(socialData,state.approvals,lang)||[];
    if(pane===1)return [
      styled(grid(...[['Monthly AI spend',money(state.budget.month_used),'wallet'],
        ['Remaining',money(state.budget.month_remaining),'wallet'],
        ['Pending approvals',state.approvals.filter(a=>a.status==='pending').length,'approval'],
        ['Completed tasks',state.counts.completed||0,'operations']]
        .map(([key,value,icon])=>{
          const card=box(key,$('p',value,'cc-stat'));
          card.querySelector('h2').prepend(mark(icon));return card;
        })),'cc-kpi-grid'),
      styled(grid(
        styled(box('Departments',...state.roles.map(dept=>{
          const row=btn('',async()=>{pane=2;role=dept.id;await refresh()},'cc-directory-row');
          row.append($('bdi',dept.id,'cc-role-code'),plain('span',dept.charter?dept.charter.title:t(dept.department)),$('span','›','cc-chevron'));
          return row;
        })),'cc-department-card'),
        styled(grid(
          box('Task queue',...empty(taskUI(queue.filter(task=>task.state==='queued').slice(0,4)),'No queued tasks')),
          box('Pending approvals',...empty(state.approvals.filter(approval=>approval.status==='pending').slice(0,4)
            .map(approval=>detail(t(approval.action),approval)),'No approvals pending')),
          box('Latest executive report',...empty(taskUI(queue.filter(task=>task.role==='CEO'&&task.result).slice(0,1)),'No reports yet'))
        ),'cc-status-stack')
      ),'cc-overview-grid'),
      grid(box('Executive status',pre({active:settings.enabled,emergency_stop:settings.stop,
        configured_providers:state.providers.map(x=>[x.name,x.status]),enabled_roles:state.roles.filter(x=>x.enabled).length,
        tasks:state.counts,budget_warning:state.budget.warning})),box('Verified KPIs',pre(metrics))),
      (()=>{const g=plain('p',state.company_goal||'','cc-goal');g.dir='rtl';return box('ئامانجی سەرەکی کۆمپانیا · '+(state.charter_version||''),g)})(),
      box('Objectives, risks and directives',...state.memory.filter(m=>['objective','decision','strategy','risk','directive'].includes(m.kind)).slice(0,12)
        .map(m=>detail(m.title,m.body)))];
    if(pane===2){
      const directory=grid(...state.roles.map(x=>box(x.id+' · '+t(x.department),plain('p',x.charter?x.charter.title+' — '+x.charter.kpi:x.responsibilities,'cc-muted'),
        $('p',x.enabled?'Enabled':'Disabled'),btn('View department',async()=>{role=x.id;await refresh()}))));
      const selected=state.roles.find(x=>x.id===role);
      if(!selected)return [directory];
      return [directory,charterCard(selected),box(selected.department,pre({id:selected.id,enabled:selected.enabled,department:t(selected.department),model:selected.model,fallback:selected.fallback,monthly:selected.monthly,daily:selected.daily})),
        box('Role assignment',
        form('Save role assignment',[['enabled','Enabled','checkbox',selected.enabled],
        ['model','Default model','select',selected.model||'',models()],['fallback','Approved escalation','select',selected.fallback||'',models()],...caps(selected)],
        p=>post('role',{...p,id:role,model:p.model||null,fallback:p.fallback||null}))),
        box('Department objectives, risks and policy',...state.memory.map(m=>detail(m.title,m.body))),
        box('Department tasks and verified reports',taskForm(false,role),...taskUI(queue)),
        box('Department usage',...state.usage.map(u=>detail(u.provider+' · '+t(u.status),u)))];
    }
    if(pane===3)return [box('Schedules and operational settings',pre(state.schedule),
      form(label(13),[['enabled','Corporate system enabled','checkbox',settings.enabled],['schedule','Scheduler enabled','checkbox',settings.schedule],['zone','Time zone','text',settings.zone]],p=>post('settings',p))),
      box('Creative production planning',form('Create departmental plan',[
        ['template','Creative template','select','Full Time',[
          'Breaking News','Match Preview','Starting XI','Full Time','Transfer News','League Table',
          'Top Scorers','Daily Model Performance'
        ].map(x=>[x,x])],
        ['fixture','Public fixture ID (match-based briefs only)','text',''],
        ['player_id','Verified player ID (Full Time photo)','text',''],
        ['competition','Competition ID (table or scorers)','text',''],['season','Season (table or scorers)','number','']
      ],p=>post('creative-plan',p)),
      disclosure('Editorial source review',form('Request editorial source approval',[
        ['template','Creative template','select','Breaking News',[['Breaking News','Breaking News'],['Transfer News','Transfer News']]],
        ['source_url','Direct public editorial URL','url',''],['headline','Headline','text',''],
        ['detail','Verified factual detail','text',''],['player_id','Verified player ID','text',''],
        ['photo_club_id','Verified current club ID','text','']
      ],p=>post('creative-editorial',p))),
      disclosure('Private photo search',form('Discover official Instagram photos',[
        ['plan','Creative plan ID','text',''],['player_id','Verified player ID','text','']
      ],p=>post('photo-instagram',p)),form('Search for player photographs',[
        ['plan','Creative plan ID','text',''],['player_id','Verified player ID','text',''],
        ['verify_provider','Verify provider before routine search','select','',[
          ['','Routine discovery'],['gemini','Gemini billing-disabled verification'],['openai','OpenAI verification · requires exact approval']
        ]],
        ['approval','Photo search approval ID (leave blank to request)','text','']
      ],p=>post('photo-search',p)),
      ...(photoDiscovery?.candidates||[]).map(item=>{
        const link=plain('a',item.source);
        link.href=item.source;link.target='_blank';link.rel='noopener noreferrer';
        const line=$('p');line.append(link,plain('span',' · '+(item.source_kind||item.account)+' · '+t('Capture date and rights unverified')));
        if(item.media_url&&item.media_expires&&Date.parse(item.media_expires)>Date.now()){
          const imageLink=$('a','Provider image URL');imageLink.href=item.media_url;
          imageLink.target='_blank';imageLink.rel='noopener noreferrer';line.append(' · ',imageLink);
        }
        if(item.caption)line.append(plain('span',' · '+item.caption));
        return line;
      }),form('Show staged photo candidate',[
        ['plan','Creative plan ID','text',''],['player_id','Verified player ID','text','']
      ],p=>post('photo-candidate',p)),
      ...(photoCandidate?[(()=>{
        const panel=$('figure'), img=plain('img');
        img.src='data:image/png;base64,'+photoCandidate.image_data;
        img.alt=t('Staged player photo for private review');img.width=220;img.loading='lazy';
        const source=plain('a',photoCandidate.source);
        source.href=photoCandidate.source;source.target='_blank';source.rel='noopener noreferrer';
        panel.append(img,source,pre({capture_date:photoCandidate.capture_date,
          internal_review_rights:photoCandidate.internal_review_rights,publication_rights:photoCandidate.publication_rights,
          rights_reference:photoCandidate.rights_reference}));
        return panel;
      })()]:[]),form('Recheck staged photographs',[
        ['plan','Creative plan ID','text','']
      ],p=>post('creative-photo-recheck',p)))),
      box('Task queue',taskForm(),...taskUI(queue)),box('Audit and incidents',...state.audit.map(a=>detail(a.created+' · '+a.action,a)))];
    if(pane===4)return [grid(box('Verified payments',pre(metrics.payments)),box('Subscriptions',pre(metrics.customers)),
      box('Costs and limits',pre({ai_month:money(state.budget.month_used),ai_today:money(state.budget.daily_used),railway:metrics.railway_billing}))),
      box('Manual expenses',form('Record expense',[
        ['title','Expense','text',''],['date','Date','date',''],['cents','Amount in USD','usd-cents',''],
        ['kind','Classification','select','actual',[['actual','Recorded actual'],['estimated','Estimate']]],
        ['reference','Source reference','text','']
      ],p=>post('expense',p)),...state.expenses.map(e=>detail(e.title+' · '+e.kind,e))),
      box('Finance reports',...taskUI(queue.filter(t=>t.role==='CFO'&&t.result)))];
    if(pane===5)return [grid(
      box('Remaining',$('p',money(state.budget.month_remaining),'cc-stat')),
      box('Monthly AI spend',$('p',money(state.budget.month_used),'cc-stat'))),
      box('Budget controls',form(label(13),[...caps(settings),['request','Maximum request (USD)','usd',settings.request],
       ['concurrency','Concurrent requests','number',settings.concurrency],['requests_day','Requests per UTC day','number',settings.requests_day],
       ['confirmed','Budget confirmed','checkbox',settings.confirmed],['confirm_budget','Confirm this budget','checkbox',false]],p=>post('settings',p))),
      providerUI(),box('Model registry',modelUI(),
        ...(state.models.some(m=>m.id==='gemini:gemini-2.5-flash-lite'&&m.availability!=='retired') &&
            state.models.some(m=>m.id==='gemini:gemini-3.5-flash-lite'&&m.account_verified_at)?
          [btn('Request Gemini model migration',()=>post('gemini-flash-lite-migration',{}))]:[]),
        ...state.models.map(m=>detail(m.id,m,btn('Verify exact model access',()=>post('test-provider',{provider:m.provider,model:m.id}))))),
      box('Routing and usage',pre(state.routing_totals),...state.usage.map(u=>detail(u.provider+' · '+t(u.status),u,
        ...(u.status==='uncertain'?[form('Reconcile verified billing',[
          ['cost','Verified cost (USD)','usd',''],['reference','Evidence reference','text',''],
          ['confirm','Confirm the billing evidence','checkbox',false]
        ],p=>post('reconcile-usage',{...p,id:u.id}))]:[]))))];
    if(pane===6)return [box('Human-only action proposal',form('Request a decision',[
      ['id','Source task','select','',[['','Select task'],...queue.map(t=>[t.id,t.title])]],
      ['category','Category','select','spending',['spending','pricing','refund','outreach','publishing','legal','deployment','credentials','commercial','maintenance'].map(x=>[x,x])],
      ...['action','justification','benefit','risk','evidence'].map(x=>[x,x,'text','']),
      ['cost','Estimated cost (USD)','usd',0]
    ],p=>post('proposal',p))),box('Exact owner approvals',...empty(state.approvals.map(a=>{
      const buttons=a.status==='pending'?['approve','reject','revise'].map(verdict=>btn(verdict,()=>post('approve',{id:a.id,fingerprint:a.fingerprint,verdict}))) :
        a.status==='approved'&&!['generate','proposal','social-policy','social-publish'].includes(a.action)?[btn('Apply approved settings',()=>post('apply-approval',{id:a.id}))]:[];
      return detail(t(a.action)+' · '+t(a.status),a,...buttons);
    }),'No approvals pending'))];
    if(pane===7){
      const filter=select([['','All departments'],...roleOptions()]), out=$('div');
      const update=()=>out.replaceChildren(...empty(taskUI(queue.filter(t=>t.result&&(!filter.value||filter.value===t.role))),'No reports yet'));
      filter.addEventListener('change',update);update();
      return [box('Reports',filter,out)];
    }
    if(pane===8)return [box('Shared memory',form('Search',[['query','Search','text',query]],async p=>{query=p.query;await refresh()}),
      memUI(),...state.memory.map(m=>detail(m.kind+' · '+m.title+' · v'+m.version,m,memUI(m))))];
    return [box('Owner to CEO', $('p','Choose a workflow and enter an English, Kurdish or Arabic directive. Text stays private.','cc-muted'),
      taskForm(true)),box('Executive requests',...taskUI(queue))];
  }
  function render(){
    const host=active==='se'?setting:root;
    const shell=$('div',undefined,'cc-shell');
    shell.lang=lang==='ku'?'ckb':lang;shell.dir=lang==='en'?'ltr':'rtl';
    shell.dataset.corporateView=active==='se'?'settings':view;
    const header=$('header',undefined,'cc-hero');
    const languages=select([['en','English'],['ku','کوردی'],['ar','العربية']]);
    languages.value=lang;languages.dataset.corporateLanguage='';languages.setAttribute('aria-label',t('Corporate language'));
    languages.addEventListener('change',()=>{lang=languages.value;render()});
    const identity=$('div',undefined,'cc-identity');
    const logo=plain('bdi','YALLA','cc-wordmark');
    logo.append(plain('span','90'));identity.append(logo,$('h1',active==='se'?'Settings & API':label(0)));
    header.append(identity,languages);
    shell.append(header);
    if(notice)shell.append($('p',notice,'cc-muted'));
    if(!state){host.replaceChildren(shell);return}
    if(active==='se'){
      const providers=styled(grid(providerUI(),socialKit()?.cards(socialData)||$('div')),'cc-settings-stack');
      shell.append(providers);
    }
    else{
      const actions=$('div',undefined,'cc-actions');
      actions.append(withIcon(btn(label(11),refresh),'refresh'),
        withIcon(btn(settingsStopLabel(),()=>post('settings',{stop:!state.settings.stop}),'btn red'),'stop'));
      const choices=$('div',undefined,'hq-view-switch');
      const names={en:['Virtual Headquarters','Management View','Social Media Center'],
        ku:['بارەگای مەجازی','بینینی بەڕێوەبردن','ناوەندی تۆڕە کۆمەڵایەتییەکان'],
        ar:['المقر الافتراضي','عرض الإدارة','مركز التواصل الاجتماعي']}[lang];
      for(const [i,name] of ['hq','management','social'].entries()){
        const b=btn(names[i],async()=>{view=name;pane=name==='social'?10:1;role='';await refresh()});
        withIcon(b,['office','management','social'][i]);
        b.dataset.view=name;b.setAttribute('aria-pressed',String(view===name));choices.append(b);
      }
      const nav=$('div',undefined,'cc-primary-nav');nav.append(choices,actions);shell.append(nav);
      if(view==='hq'){
        const office=$('section',undefined,'hq');
        shell.append(office);
        window.YallaOffice?.mount(office,{lang,t,money,load:getOffice,open:async dept=>{view='management';pane=2;role=dept;await refresh()}});
      }else if(view==='social')shell.append(...renderPane());
      else{
        const menu=$('nav',undefined,'cc-toolbar');
        const icons=['management','people','operations','wallet','settings','approval','report','brain','command'];
        for(let i=1;i<=9;i++){
          const b=withIcon(btn(label(i),async()=>{pane=i;await refresh()}),icons[i-1]);
          b.setAttribute('aria-pressed',String(pane===i));menu.append(b);
        }
        const layout=$('div',undefined,'cc-workspace');
        const content=$('div',undefined,'cc-page');
        content.append(...renderPane());layout.append(menu,content);shell.append(layout);
      }
    }
    host.replaceChildren(shell);
  }
  function settingsStopLabel(){return state.settings.stop?'Release emergency stop':label(10)}
  document.addEventListener('corporate:section',event=>{
    active=event.detail;notice='';
    if(active!=='corp')root.replaceChildren();
    if(active==='corp'||active==='se')refresh();
  });
})();
