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
    const controls=dom('div',undefined,'hq-controls');
    const scene=vector('svg',{viewBox:'-440 -230 880 460',role:'group','aria-label':l[0]});
    const world=vector('g');
    scene.append(world);stage.append(scene,list);
    let last=previous,healthy=false,drag=null,suppressClick=false,etag='',timer,fetching=false,signature=null;
    const supportsSVG=typeof scene.createSVGPoint==='function';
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
    host.append(offline,strip,controls,stage,details);
    function project(x,y,z=0){
      for(let i=0;i<camera.rotation;i++)[x,y]=[-y,x];
      return [(x-y)*99,(x+y)*49-z];
    }
    const poly=(v,cls,attrs={})=>vector('polygon',{points:v.map(x=>project(...x).join(',')).join(' '),class:cls,...attrs});
    function floor(target,x,y,cls){
      target.append(poly([[x-.47,y-.43,0],[x+.47,y-.43,0],[x+.47,y+.43,0],[x-.47,y+.43,0]],cls));
    }
    function choose(office){if(suppressClick)return;chosen=office.role;detailOffice(office)}
    function detailOffice(office){
      details.replaceChildren();
      if(!office)return;
      const phase=healthy?office.phase:'offline';
      details.append(dom('h3',office.role+' · '+office.department),dom('p',stateNames[phase]),
        dom('p',`${office.provider||'—'} · ${office.model||'—'} · USD ${(office.cost/1e6).toFixed(4)}`),
        dom('p',`${l[1]} ${office.counts.running||0} · ${l[2]} ${office.counts.queued||0} · ${l[3]} ${office.counts.completed||0} · ${l[4]} ${office.counts.failed||0}`));
      if(office.recommendation)details.append(dom('p',office.recommendation));
      const ul=dom('ul');
      office.tasks.forEach(task=>ul.append(dom('li',task.title+' · '+task.state)));
      details.append(ul,button(l[14],()=>opts.open(office.role)));
    }
    function office(group,o,index,x,y){
      const [px,py]=project(x,y);
      const focus=vector('g',{role:'button',tabindex:0,'aria-label':o.role+' '+o.department,'data-office':o.role,
        class:'hq-office','data-phase':healthy?o.phase:'offline',style:'--team:'+palette[index]});
      floor(focus,x,y,'hq-office-floor');
      focus.append(poly([[x-.47,y-.43,0],[x-.47,y-.43,40],[x+.47,y-.43,40],[x+.47,y-.43,0]],'hq-wall'),
        poly([[x+.47,y-.43,0],[x+.47,y-.43,40],[x+.47,y+.43,40],[x+.47,y+.43,0]],'hq-wall secondary'));
      floor(focus,x,y,'hq-office-rim');
      const desk=vector('g',{transform:`translate(${px} ${py-14})`});
      desk.append(vector('polygon',{points:'-31,1 0,-14 31,1 0,16',class:'hq-desk'}),
        vector('path',{d:'M-31 1v9L0 25l31-15V1L0 16Z',class:'hq-desk-front'}),
        vector('rect',{x:-16,y:-28,width:29,height:18,rx:3,class:'hq-device'}),
        vector('path',{d:'M-11-20H8M-11-16H1M-4-10v5',class:'hq-device-glow'}));
      const person=vector('g',{class:'hq-character','data-executive':o.role,transform:`translate(${px+25} ${py+9})`});
      person.append(vector('ellipse',{cx:0,cy:7,rx:9,ry:4,class:'hq-shadow'}),
        vector('path',{d:'M-6 6v-10a6 6 0 0 1 12 0V6z',class:'hq-uniform'}),
        vector('circle',{cx:0,cy:-11,r:6,class:'hq-head'}));
      const label=vector('g',{class:'hq-label',transform:`translate(${px} ${py+31})`});
      label.append(vector('rect',{x:-39,y:-10,width:78,height:21,rx:7}),
        vector('circle',{cx:-26,cy:1,r:3.4,fill:dotColors[healthy?o.phase:'offline']}),
        vector('text',{x:-15,y:5},o.role));
      focus.append(desk,person,label);
      focus.addEventListener('click',()=>choose(o));
      focus.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();choose(o)}});
      group.append(focus);
    }
    function draw(){
      scene.toggleAttribute('hidden',!supportsSVG||camera.list);
      list.hidden=supportsSVG&&!camera.list;
      world.replaceChildren();list.replaceChildren();
      if(!last)return;
      offline.hidden=healthy;
      strip.replaceChildren(...[['running',1],['queued',2],['completed',3],['failed',4]].map(([k,i])=>
        dom('span',`${l[i]} ${healthy?(last.counts[k]||0):'—'}`)),dom('span',`${l[5]} ${healthy?last.approvals:'—'}`),dom('span',`${l[6]} ${healthy?last.memory:'—'}`));
      for(const o of last.offices) list.append(button(o.role+' · '+o.department+' · '+stateNames[healthy?o.phase:'offline'],()=>choose(o)));
      world.append(poly([[-2.12,-2.2,-10],[2.12,-2.2,-10],[2.12,2.2,-10],[-2.12,2.2,-10]],'hq-foundation'),
                   poly([[-2.12,-2.2,0],[2.12,-2.2,0],[2.12,2.2,0],[-2.12,2.2,0]],'hq-foundation-top'));
      const points={};
      const rooms=last.offices.map((o,index)=>{
        const [x,y]=locations[index];const xy=project(x,y);
        points[o.role]=xy;
        world.append(vector('path',{d:`M0 0 L${xy.join(' ')}`,class:'hq-path'}));
        return [o,index,x,y,xy[1]];
      });
      const brain=vector('g');
      floor(brain,0,0,'hq-brain-plinth');
      brain.append(poly([[0,-.3,50],[.31,0,35],[0,.29,18],[-.3,0,35]],'hq-brain'),
                   poly([[-.3,0,35],[0,.29,18],[0,.29,6],[-.3,0,19]],'hq-brain-side'),
                   vector('text',{x:0,y:17,class:'hq-brain-label'},l[6]));
      const entities=[...rooms,[null,0,0,0,0]].sort((a,b)=>a[4]-b[4]);
      for(const [o,index,x,y] of entities){if(o)office(world,o,index,x,y);else world.append(brain)}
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
      if(scene.hidden||e.target.closest('[role=button]')||e.button!==0)return;
      drag={x:e.clientX,y:e.clientY};suppressClick=false;stage.setPointerCapture(e.pointerId);
    });
    stage.addEventListener('pointermove',e=>{
      if(!drag)return;
      const factor=880/Math.max(1,scene.getBoundingClientRect().width);
      pan((e.clientX-drag.x)*factor,(e.clientY-drag.y)*factor);
      drag={x:e.clientX,y:e.clientY};suppressClick=true;
    });
    const end=()=>{drag=null;setTimeout(()=>{suppressClick=false},0)};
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
    timer=setInterval(()=>{if(!host.isConnected)clearInterval(timer);else refresh()},12000);
  }
  window.YallaOffice={mount};
})();
