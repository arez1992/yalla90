(() => {
  const ns='http://www.w3.org/2000/svg';
  const palette=['#54edb4','#72acf7','#e4bb63','#77dcda','#dc86ad','#8bafff','#75df9d','#c599ff','#ef907d','#e0ae84','#90dfa5','#a5cee7'];
  const labels={
    en:['Virtual Headquarters','Running','Queued','Completed','Failed','Approvals','Shared memory','Rotate','Zoom in','Zoom out','Reset view','Full screen','List / Office','Connection unavailable','Open department'],
    ku:['بارەگای مەجازی','لە کاردایە','لە ڕیزدایە','تەواوبوو','سەرنەکەوت','پەسەندکردن','بیرگەی هاوبەش','سوڕاندن','گەورەکردن','بچووککردن','ڕێکخستنەوە','پڕشاشە','لیست / نووسینگە','پەیوەندی بەردەست نییە','بەش بکەرەوە'],
    ar:['المقر الافتراضي','قيد التنفيذ','في الانتظار','مكتمل','فشل','الموافقات','الذاكرة المشتركة','تدوير','تكبير','تصغير','إعادة ضبط','شاشة كاملة','القائمة / المكتب','الاتصال غير متاح','فتح القسم']
  };
  const phases={
    en:{working:'Working',reviewing:'Reviewing',waiting:'Waiting',approval:'Awaiting approval',completed:'Completed',error:'Error',idle:'Idle',disabled:'Disabled',offline:'Offline'},
    ku:{working:'لە کاردایە',reviewing:'پێداچوونەوە',waiting:'چاوەڕوانی',approval:'چاوەڕوانی پەسەندکردن',completed:'تەواوبوو',error:'هەڵە',idle:'بێکار',disabled:'ناچالاک',offline:'ئۆفلاین'},
    ar:{working:'يعمل',reviewing:'يراجع',waiting:'ينتظر',approval:'بانتظار الموافقة',completed:'مكتمل',error:'خطأ',idle:'خامل',disabled:'معطّل',offline:'غير متصل'}
  };
  const dom=(tag,text,cls)=>{const e=document.createElement(tag);if(text!==undefined)e.textContent=text;if(cls)e.className=cls;return e};
  function vector(tag,attrs={},text){
    const e=document.createElementNS(ns,tag);Object.entries(attrs).forEach(([key,val])=>e.setAttribute(key,val));
    if(text!==undefined)e.textContent=text;
    return e;
  }
  const locations=[[-1.5,-1.65],[-.5,-1.65],[.5,-1.65],[1.5,-1.65],
                   [-1.5,-.52],[1.5,-.52],[-1.5,.52],[1.5,.52],
                   [-1.5,1.65],[-.5,1.65],[.5,1.65],[1.5,1.65]];
  const dotColors={working:'#43ef9f',reviewing:'#7ee6e4',waiting:'#f1c971',approval:'#d6a5ff',completed:'#ace4c9',error:'#ff787b',idle:'#91a5b1',disabled:'#57646b',offline:'#ef9a78'};
  const camera={rotation:0,zoom:1,x:0,y:0,list:false};
  const seenMoves=new Set();
  let chosen=null;
  let previous=null;

  function mount(host,opts){
    const l=labels[opts.lang]||labels.en;
    const stateNames=phases[opts.lang]||phases.en;
    const motion=matchMedia('(prefers-reduced-motion: reduce)');
    const offline=dom('p',l[13],'hq-offline');offline.hidden=true;
    const strip=dom('div',undefined,'hq-strip'), details=dom('aside',undefined,'hq-details');
    const stage=dom('div',undefined,'hq-stage');
    const list=dom('div',undefined,'hq-list');
    const toolbar=dom('details',undefined,'hq-camera');
    toolbar.append(dom('summary',{en:'Camera',ku:'کامێرا',ar:'الكاميرا'}[opts.lang]));
    const controls=dom('div',undefined,'hq-controls');
    toolbar.append(controls);stage.append(toolbar);
    const compact=matchMedia('(max-width:600px)');
    const scene=vector('svg',{viewBox:compact.matches?'-365 -220 730 440':'-440 -230 880 460',role:'group','aria-label':l[0]});
    const world=vector('g');
    const updateViewport=()=>scene.setAttribute('viewBox',compact.matches?'-365 -220 730 440':'-440 -230 880 460');
    compact.addEventListener?.('change',updateViewport);
    let labelLayer=vector('g');
    scene.append(world);stage.append(scene,list);
    const pointers=new Map();
    let last=previous,healthy=false,drag=null,suppressClick=false,etag='',timer,fetching=false;
    const supportsSVG=typeof scene.createSVGPoint==='function'&&!!window.YallaOfficeScene;
    const button=(name,click)=>{
      const b=dom('button',name);b.type='button';b.addEventListener('click',click);return b;
    };
    const transform=()=>world.setAttribute('transform',`translate(${camera.x} ${camera.y}) scale(${camera.zoom})`);
    const changeZoom=(amount)=>{camera.zoom=Math.max(.65,Math.min(2.2,camera.zoom*amount));transform()};
    const pan=(x,y)=>{camera.x=Math.max(-480,Math.min(480,camera.x+x));camera.y=Math.max(-320,Math.min(320,camera.y+y));transform()};
    controls.append(button(l[7],()=>{camera.rotation=(camera.rotation+1)%4;draw()}),button(l[8],()=>changeZoom(1.2)),
      button(l[9],()=>changeZoom(1/1.2)),button('←',()=>pan(-45,0)),button('→',()=>pan(45,0)),
      button('↑',()=>pan(0,-35)),button('↓',()=>pan(0,35)),button(l[10],()=>{Object.assign(camera,{rotation:0,zoom:1,x:0,y:0});draw()}),
      button(l[11],async()=>{if(document.fullscreenElement===host){await document.exitFullscreen?.();return}
        if(host.classList.contains('hq-expanded')){host.classList.remove('hq-expanded');return}
        try{if(!host.requestFullscreen)throw Error('unsupported');await host.requestFullscreen()}catch{host.classList.add('hq-expanded')}}),
      button(l[12],()=>{camera.list=!camera.list;draw()}));
    host.append(offline,strip,stage,details);
    function project(x,y,z=0){
      for(let i=0;i<camera.rotation;i++)[x,y]=[-y,x];
      return [(x-y)*99,(x+y)*49-z];
    }
    function choose(office){
      if(suppressClick)return;
      chosen=office.role;
      world.querySelectorAll('[data-office],[data-office-label]').forEach(node=>{
        const selected=(node.dataset.office||node.dataset.officeLabel)===chosen;
        if(node.dataset.office)node.setAttribute('aria-pressed',String(selected));
        else node.classList.toggle('hq-selected',selected);
      });
      detailOffice(office);
    }
    function detailOffice(office){
      details.replaceChildren();
      if(!office)return;
      const t=opts.t||((value)=>value);
      const facts=dom('dl',undefined,'cc-facts');
      for(const [label,value] of [['Provider',office.provider],['Model',office.model],
                                  ['Cost',opts.money(office.cost)]]){
        facts.append(dom('dt',t(label)),dom('dd',value||t('Not configured')));
      }
      const phase=healthy?office.phase:'offline';
      details.append(dom('h3',office.role+' · '+t(office.department)),dom('p',stateNames[phase]),
        facts,
        dom('p',`${l[1]} ${office.counts.running||0} · ${l[2]} ${office.counts.queued||0} · ${l[3]} ${office.counts.completed||0} · ${l[4]} ${office.counts.failed||0}`));
      if(office.recommendation)details.append(dom('h4',t('Recommendations')),dom('p',office.recommendation));
      details.append(dom('h4',t('Tasks')));
      const ul=dom('ul');
      office.tasks.forEach(task=>ul.append(dom('li',task.title+' · '+t(task.state))));
      details.append(office.tasks.length?ul:dom('p',t('No active tasks'),'cc-empty'),button(l[14],()=>opts.open(office.role)));
    }
    function office(group,o,index,x,y){
      const [px,py]=project(x,y);
      const focus=vector('g',{role:'button',tabindex:0,'aria-label':o.role+' '+(opts.t?.(o.department)||o.department),'data-office':o.role,
        class:'hq-office','aria-pressed':String(chosen===o.role),'data-phase':healthy?o.phase:'offline',style:'--team:'+palette[index]});
      const selected=healthy?o.phase:'offline';
      window.YallaOfficeScene.scene(project,vector,focus,camera.rotation)
        .room(x,y,index,palette[index],selected,o.role);
      const label=vector('g',{'data-office-label':o.role,class:chosen===o.role?'hq-label hq-selected':'hq-label',transform:`translate(${px} ${py+31})`});
      label.append(vector('rect',{x:-39,y:-10,width:78,height:21,rx:7}),
        vector('circle',{cx:-26,cy:1,r:3.4,class:'hq-activity-dot','data-phase':healthy?o.phase:'offline',fill:dotColors[healthy?o.phase:'offline']}),
        vector('text',{x:-15,y:5},o.role));
      label.addEventListener('click',()=>choose(o));
      labelLayer.append(label);
      focus.addEventListener('click',()=>choose(o));
      focus.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();choose(o)}});
      group.append(focus);
    }
    function draw(){
      scene.toggleAttribute('hidden',!supportsSVG||camera.list);
      list.hidden=supportsSVG&&!camera.list;
      world.replaceChildren();list.replaceChildren();labelLayer=vector('g');
      if(!last)return;
      offline.hidden=healthy;
      strip.replaceChildren(...[['running',1],['queued',2],['completed',3],['failed',4]].map(([k,i])=>
        dom('span',`${l[i]} ${healthy?(last.counts[k]||0):'—'}`)),dom('span',`${l[5]} ${healthy?last.approvals:'—'}`),dom('span',`${l[6]} ${healthy?last.memory:'—'}`));
      for(const o of last.offices) list.append(button(o.role+' · '+(opts.t?.(o.department)||o.department)+' · '+stateNames[healthy?o.phase:'offline'],()=>choose(o)));
      if(!supportsSVG||camera.list){detailOffice(last.offices.find(o=>o.role===chosen));return}
      window.YallaOfficeScene.scene(project,vector,world,camera.rotation).atrium();
      const points={};
      const rooms=last.offices.map((o,index)=>{
        const [x,y]=locations[index];const xy=project(x,y);
        points[o.role]=xy;
        return [o,index,x,y,xy[1]];
      });
      const brain=vector('g');
      window.YallaOfficeScene.scene(project,vector,brain,camera.rotation)
        .brain({en:'Corporate Brain',ku:'مێشکی کۆمپانیا',ar:'عقل الشركة'}[opts.lang]);
      const entities=[...rooms,[null,0,0,0,0]].sort((a,b)=>a[4]-b[4]);
      for(const [o,index,x,y] of entities){if(o)office(world,o,index,x,y);else world.append(brain)}
      world.append(labelLayer);
      if(healthy&&!motion.matches){
        for(const m of last.transfers||[]){
          const fresh=Date.now()-Date.parse(m.stamp)<22000;
          if(!fresh||seenMoves.has(m.id)||!points[m.src]||!points[m.dst])continue;
          seenMoves.add(m.id);
          if(seenMoves.size>200)seenMoves.delete(seenMoves.values().next().value);
          const route=`M${points[m.src].join(' ')}L0 0L${points[m.dst].join(' ')}`;
          const q=vector('circle',{r:5,class:'hq-transfer','data-transfer':m.id,opacity:0});
          q.append(vector('animateMotion',{dur:'2s',path:route,fill:'freeze'}),
                   vector('animate',{attributeName:'opacity',values:'0;1;1;0',dur:'2s',fill:'freeze'}));
          world.append(q);
          setTimeout(()=>q.remove(),2200);
        }
      }
      transform();
      detailOffice(last.offices.find(o=>o.role===chosen));
    }
    stage.addEventListener('pointerdown',e=>{
      if(scene.hidden||e.target.closest('[role=button],[data-office-label],details,summary,button')||e.button!==0)return;
      pointers.set(e.pointerId,[e.clientX,e.clientY]);
      drag={x:e.clientX,y:e.clientY};suppressClick=false;stage.setPointerCapture(e.pointerId);
    });
    stage.addEventListener('pointermove',e=>{
      if(!drag||!pointers.has(e.pointerId))return;
      const old=pointers.get(e.pointerId);
      pointers.set(e.pointerId,[e.clientX,e.clientY]);
      if(pointers.size===2){
        const other=[...pointers.entries()].find(([id])=>id!==e.pointerId)[1];
        const distance=Math.hypot(old[0]-other[0],old[1]-other[1]);
        if(distance>3)changeZoom(Math.hypot(e.clientX-other[0],e.clientY-other[1])/distance);
        suppressClick=true;
        return;
      }
      const factor=(compact.matches?730:880)/Math.max(1,scene.getBoundingClientRect().width);
      pan((e.clientX-drag.x)*factor,(e.clientY-drag.y)*factor);
      drag={x:e.clientX,y:e.clientY};suppressClick=true;
    });
    const end=(e)=>{pointers.delete(e.pointerId);drag=null;setTimeout(()=>{suppressClick=false},0)};
    stage.addEventListener('pointerup',end);stage.addEventListener('pointercancel',end);
    stage.addEventListener('wheel',e=>{if(scene.hidden||!e.ctrlKey)return;e.preventDefault();changeZoom(e.deltaY<0?1.12:.89)},{passive:false});
    async function refresh(){
      if(!host.isConnected||fetching||document.hidden)return;
      fetching=true;
      try{
        const reply=await opts.load(etag);
        if(!host.isConnected)return;
        const before=healthy;
        healthy=true;
        if(reply.data){last=previous=reply.data;etag=reply.etag}
        if(reply.data||!before)draw();
      }catch{
        healthy=false;offline.hidden=false;draw();
      }finally{fetching=false}
    }
    draw();queueMicrotask(refresh);
    timer=setInterval(()=>{if(!host.isConnected){clearInterval(timer);compact.removeEventListener?.('change',updateViewport)}else refresh()},12000);
  }
  window.YallaOffice={mount};
})();
