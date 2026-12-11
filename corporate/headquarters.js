(() => {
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
  const sceneScript='/admin/corporate-assets/office_scene.js';
  let library,selectedRole=null,cached=null;
  const seenMoves=new Set();
  function loadScene(){
    if(window.YallaWebGL)return Promise.resolve(window.YallaWebGL);
    if(!library)library=new Promise((resolve,reject)=>{
      const script=dom('script');
      script.src=sceneScript;
      script.onload=()=>window.YallaWebGL?resolve(window.YallaWebGL):reject(Error('WebGL'));
      script.onerror=()=>reject(Error('WebGL'));
      document.head.append(script);
    });
    return library;
  }

  function mount(host,opts){
    const l=labels[opts.lang]||labels.en;
    const stateNames=phases[opts.lang]||phases.en;
    const t=opts.t||((value)=>value);
    const motion=matchMedia('(prefers-reduced-motion: reduce)');
    const localized=(en,ku,ar)=>({en,ku,ar}[opts.lang]||en);
    const button=(name,action,className)=>{
      const node=dom('button',name,className);
      node.type='button';node.addEventListener('click',action);return node;
    };
    const stats=dom('div',undefined,'hq-strip');
    const offline=dom('p',l[13],'hq-offline');
    offline.hidden=true;
    const stage=dom('div',undefined,'hq-stage');
    const surface=dom('div',undefined,'hq-surface');
    const overlay=dom('div',undefined,'hq-labels');
    const brain=dom('span',localized('Corporate Brain','مێشکی کۆمپانیا','عقل الشركة'),'hq-brain-caption');
    brain.dir='auto';
    const details=dom('aside',undefined,'hq-details');
    const list=dom('div',undefined,'hq-list');
    const fallback=dom('p',localized('3D is unavailable on this device. Choose a department below.',
      'دیمەنی سێ ڕەهەندی لەم ئامێرە بەردەست نییە. بەشێک لە خوارەوە هەڵبژێرە.',
      'العرض ثلاثي الأبعاد غير متاح على هذا الجهاز. اختر قسمًا أدناه.'),'cc-empty hq-fallback');
    fallback.hidden=true;
    const loading=dom('p',localized('Opening Headquarters…','بارەگا دەکرێتەوە…','جارٍ فتح المقر…'),'hq-loading');
    const toolbar=dom('details',undefined,'hq-camera');
    toolbar.append(dom('summary',localized('Camera','کامێرا','الكاميرا')));
    const controls=dom('div',undefined,'hq-controls');
    toolbar.append(controls);
    surface.append(overlay,brain);
    stage.append(surface,loading,toolbar,fallback,list);
    host.append(stats,offline,stage,details);
    let renderer=null,last=cached,healthy=false,listMode=false,failed=false,disposed=false,requesting=false,etag='';
    let labelsByRole=new Map();
    const status=office=>healthy?office.phase:'offline';

    function renderDetails(office){
      details.replaceChildren();
      if(!office)return;
      const title=dom('h3',office.role+' · '+t(office.department));
      const close=button(localized('Close','داخستن','إغلاق'),()=>{selectedRole=null;refreshSelection()},'hq-close');
      const header=dom('div',undefined,'hq-details-header');
      header.append(title,close);
      const facts=dom('dl',undefined,'cc-facts');
      for(const [name,value] of [['Provider',office.provider],['Model',office.model],['Cost',opts.money(office.cost)]])
        facts.append(dom('dt',t(name)),dom('dd',value||t('Not configured')));
      details.append(header,dom('p',stateNames[status(office)],'hq-phase'),facts);
      details.append(dom('h4',t('Tasks')));
      const tasks=dom('ul');
      office.tasks.forEach(task=>tasks.append(dom('li',task.title+' · '+t(task.state))));
      details.append(office.tasks.length?tasks:dom('p',t('No active tasks'),'cc-empty'));
      if(office.recommendation)details.append(dom('h4',t('Recommendations')),dom('p',office.recommendation));
      details.append(button(l[14],()=>opts.open(office.role)));
    }

    function refreshSelection(){
      labelsByRole.forEach((node,role)=>node.setAttribute('aria-pressed',String(role===selectedRole)));
      for(const node of list.querySelectorAll('[data-department]'))
        node.setAttribute('aria-pressed',String(node.dataset.department===selectedRole));
      renderDetails(last?.offices.find(office=>office.role===selectedRole));
    }
    function select(role){
      if(!last?.offices.some(office=>office.role===role))return;
      selectedRole=role;refreshSelection();
    }

    function updateVisibility(){
      list.hidden=!listMode&&!failed;
      surface.hidden=listMode||failed;
      loading.hidden=!!renderer||failed||listMode;
      fallback.hidden=!failed;
      renderer?.suspend(listMode);
    }
    function state(){
      offline.hidden=healthy;
      if(!last)return;
      stats.replaceChildren(...[['running',1],['queued',2],['completed',3],['failed',4]].map(([key,i])=>
        dom('span',`${l[i]} ${healthy?(last.counts[key]||0):'—'}`)),
        dom('span',`${l[5]} ${healthy?last.approvals:'—'}`),dom('span',`${l[6]} ${healthy?last.memory:'—'}`));
      for(const office of last.offices){
        let node=labelsByRole.get(office.role);
        if(!node){
          node=button(office.role,()=>select(office.role),'hq-room-label');
          node.dataset.office=office.role;
          const entry=button('',()=>select(office.role),'hq-list-entry');
          entry.dataset.department=office.role;
          labelsByRole.set(office.role,node);overlay.append(node);list.append(entry);
        }
        const name=office.role+' · '+t(office.department)+' · '+stateNames[status(office)];
        node.dataset.phase=status(office);node.setAttribute('aria-label',name);
        [...list.children].find(entry=>entry.dataset.department===office.role).textContent=name;
      }
      refreshSelection();
      renderer?.setState(last.offices.map(office=>({role:office.role,phase:status(office)})),labelsByRole);
      if(!renderer||!healthy||motion.matches)return;
      for(const move of last.transfers||[]){
        if(seenMoves.has(move.id)||Date.now()-Date.parse(move.stamp)>=22000)continue;
        if(renderer.transfer(String(move.id),move.src,move.dst)){
          seenMoves.add(move.id);
          if(seenMoves.size>200)seenMoves.delete(seenMoves.values().next().value);
          const marker=dom('span');
          marker.dataset.transfer=String(move.id);
          marker.className='hq-transfer-marker';
          marker.setAttribute('aria-hidden','true');
          surface.append(marker);
        }
      }
    }
    controls.append(button(l[7],()=>renderer?.rotate()),button(l[8],()=>renderer?.zoom(1.2)),
      button(l[9],()=>renderer?.zoom(1/1.2)),button('←',()=>renderer?.translate(-1,0)),
      button('→',()=>renderer?.translate(1,0)),button('↑',()=>renderer?.translate(0,-1)),button('↓',()=>renderer?.translate(0,1)),
      button(l[10],()=>renderer?.reset()),
      button(l[11],async()=>{
        if(document.fullscreenElement===host){await document.exitFullscreen?.();return}
        if(host.classList.contains('hq-expanded')){host.classList.remove('hq-expanded');return}
        try{if(!host.requestFullscreen)throw Error();await host.requestFullscreen()}catch{host.classList.add('hq-expanded')}
      }),
      button(l[12],()=>{if(failed)return;listMode=!listMode;updateVisibility();if(!listMode)state()}));

    function unavailable(){
      renderer?.dispose();renderer=null;failed=true;
      host.dataset.renderer='list';
      for(const control of controls.children)control.disabled=true;
      updateVisibility();
    }
    loadScene().then(webgl=>{
      if(!host.isConnected)return;
      try{
        renderer=webgl.mount(surface,{select,moveEnd:id=>{
          [...surface.querySelectorAll('[data-transfer]')].find(node=>node.dataset.transfer===id)?.remove();
        }});
        surface.querySelector('canvas').addEventListener('webglcontextlost',event=>{
          event.preventDefault();if(!disposed)unavailable();
        },{once:true});
        host.dataset.renderer='webgl';updateVisibility();state();
      }catch{unavailable()}
    }).catch(()=>{if(host.isConnected)unavailable()});

    async function refresh(){
      if(!host.isConnected||requesting||document.hidden)return;
      requesting=true;
      try{
        const reply=await opts.load(etag);
        if(!host.isConnected)return;
        const wasHealthy=healthy;
        healthy=true;
        if(reply.data){last=cached=reply.data;etag=reply.etag}
        if(reply.data||!wasHealthy)state();
      }catch{if(host.isConnected){healthy=false;state()}}
      finally{requesting=false}
    }
    const timer=setInterval(refresh,12000);
    const observer=new MutationObserver(()=>{
      if(host.isConnected)return;
      disposed=true;clearInterval(timer);observer.disconnect();renderer?.dispose();
    });
    observer.observe(document.body,{childList:true,subtree:true});
    state();queueMicrotask(refresh);
  }
  window.YallaOffice={mount};
})();
