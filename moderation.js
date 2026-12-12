(() => {
  const root=document.querySelector('#v-corp');
  if(!root)return;
  const labels={
    en:['Match moderation','Refresh','Restore','Hide','Restrict','Permanent restriction','Review malicious report','Reverse appeal','Uphold appeal','Place evidence hold','Release evidence hold','Evidence reference','Reporter account ID'],
    ku:['چاودێری یاری','نوێکردنەوە','گەڕاندنەوە','شاردنەوە','سنووردارکردن','سنووردارکردنی هەمیشەیی','پشکنینی ڕاپۆرتی خراپکارانە','هەڵوەشاندنەوەی سکاڵا','پەسەندکردنی بڕیار','هەڵگرتنی بەڵگە','ئازادکردنی بەڵگە','ناسێنەری بەڵگە','ناسێنەری ڕاپۆرتکەر'],
    ar:['مراجعة نقاش المباريات','تحديث','استعادة','إخفاء','تقييد','تقييد دائم','مراجعة بلاغ كيدي','إلغاء التقييد','تأييد التقييد','حفظ الأدلة','إنهاء حفظ الأدلة','مرجع الدليل','معرّف المبلّغ'],
  };
  const elem=(tag,text)=>{const out=document.createElement(tag);if(text!==undefined)out.textContent=text;return out;};
  async function request(path,method='GET',body){
    const response=await fetch('/api/community/moderation'+path,{method,cache:'no-store',
      headers:{Authorization:'Bearer '+localStorage.getItem('kp_admin'),'Content-Type':'application/json'},
      body:body===undefined?undefined:JSON.stringify(body)});
    let data={};try{data=await response.json();}catch(e){}
    if(!response.ok)throw Error(typeof data.detail==='string'?data.detail:
      (response.status>=500?'Server is restarting or unavailable ('+response.status+'). Try again in a minute.':'Request could not be completed ('+response.status+').'));
    return data;
  }
  function install(){
    if(root.hidden||!root.firstElementChild||root.querySelector('#match-moderation'))return;
    const l=labels[root.querySelector('.cc-shell')?.lang==='ckb'?'ku':root.querySelector('.cc-shell')?.lang]||labels.en;
    const locale=root.querySelector('.cc-shell')?.lang;
    const tr=(en,ku,ar)=>locale==='ckb'?ku:locale==='ar'?ar:en;
    const box=elem('details');box.id='match-moderation';box.className='card';
    const body=elem('div'),status=elem('p');status.setAttribute('role','status');
    function button(name,work){
      const control=elem('button',name);control.type='button';control.className='btn ghost';
      control.onclick=async()=>{control.disabled=true;status.textContent='';
        try{await work();}catch(error){status.textContent=error.message;}finally{control.disabled=false;}};
      return control;
    }
    async function load(){
      const [messages,cases]=await Promise.all([request(''),request('/cases')]);
      body.replaceChildren();
      const metrics=elem('dl');
      for(const [key,value] of Object.entries(cases.counts))metrics.append(elem('dt',key.replaceAll('_',' ')),elem('dd',value));
      body.append(metrics,elem('p',cases.policy_version||'—'),
        elem('p',tr('Last maintenance pass','دوایین پشکنین','آخر فحص للصيانة')+' · '+(cases.cleanup_last_run||'—')),
        elem('p',tr('Last room cleanup','دوایین پاککردنەوە','آخر تنظيف للغرف')+' · '+(cases.room_cleanup_last_run||'—')),
        button(cases.emergency_stop?'Resume discussion':'Stop discussion',async()=>{
          await request('/emergency-stop','PUT',!cases.emergency_stop);await load();
        }));
      if(!messages.length)body.append(elem('p','✓ '+tr('No messages are waiting.','هیچ نامەیەک چاوەڕێ ناکات.','لا توجد رسائل بانتظار المراجعة.')));
      for(const row of messages){
        const article=elem('article'), evidence=elem('input');evidence.placeholder=l[11];
        article.style.cssText='border:1px solid var(--line,#ddd);border-radius:12px;padding:10px;margin:8px 0'+(row.hidden?';border-color:#c99a1e;background:#c99a1e12':'');
        const head=elem('p',(row.hidden?'🕐 '+tr('Waiting for approval','چاوەڕێی پەسەندکردن','بانتظار الموافقة')+' · ':'')+(row.reports?'⚑ '+row.reports+' · ':'')+tr('Match','یاری','مباراة')+' '+row.fixture+' · '+row.language+' · #'+row.id);
        head.style.cssText='font-size:12px;color:#888;margin:0';
        const text=elem('p',row.body);text.style.cssText='font-size:16px;font-weight:700;margin:6px 0';
        article.append(head,text,evidence);
        const ok=button('✓ '+tr('Approve & show','پەسەندکردن و پیشاندان','موافقة وإظهار'),async()=>{await request('/'+row.id,'PUT',true);await load();});
        ok.style.cssText='background:#1f9d55;color:#fff;border-color:#1f9d55';
        article.append(ok,
          button(l[3],async()=>{await request('/'+row.id,'PUT',false);await load();}),
          button(tr('Remove message','لابردنی پەیام','إزالة الرسالة'),async()=>{
            if(!evidence.value)throw Error(l[11]);
            if(!window.confirm(tr('Remove this message? It cannot be restored.',
              'پەیامەکە بسڕدرێتەوە؟ ناگەڕێتەوە.','إزالة هذه الرسالة؟ لا يمكن استعادتها.')))return;
            await request('/'+row.id+'/remove','POST',{active:true,reason_ref:evidence.value});await load();
          }),
          ...[false,true].map(permanent=>button(l[permanent?5:4],async()=>{
            await request('/'+row.id+'/restriction','POST',{evidence:evidence.value,policy_confirmed:true,permanent});await load();
          })));
        for(const report of cases.reports.filter(report=>report.message===row.id))
          article.append(button(l[6]+' #'+report.user_id,async()=>{
            const result=await request('/'+row.id+'/malicious-report','PUT',{reporter:report.user_id,evidence_ref:evidence.value});
            status.textContent=result.status;
          }));
        body.append(article);
      }
      for(const row of cases.restrictions){
        const article=elem('article'), evidence=elem('input');evidence.placeholder=l[11];
        article.append(elem('p','#'+row.id+' · '+row.enforcement_until),evidence);
        const path='/restrictions/'+row.id;
        if(row.appeal)article.append(elem('p',row.appeal));
        if(row.pending_appeal)for(const reverse of [true,false])article.append(button(l[reverse?7:8],async()=>{
          await request(path+'/appeal','PUT',reverse);await load();
        }));
        for(const active of [true,false])article.append(button(l[active?9:10],async()=>{
          await request(path+'/evidence-hold','PUT',{active,reason_ref:evidence.value});await load();
        }));
        body.append(article);
      }
    }
    const dictionary=elem('div');
    async function loadDictionary(){
      const data=await request('/dictionary');
      dictionary.replaceChildren();
      const editor=elem('textarea');editor.rows=12;editor.cols=36;
      editor.value=JSON.stringify(data.policy,null,2);
      editor.setAttribute('aria-label',tr('Dictionary JSON','فەرهەنگی JSON','قاموس JSON'));
      dictionary.append(elem('p',data.base_version+' · #'+data.active),editor,
        button(tr('Propose dictionary change','پێشنیاری گۆڕینی فەرهەنگ','اقتراح تعديل القاموس'),async()=>{
          await request('/dictionary','POST',JSON.parse(editor.value));await loadDictionary();
        }));
      for(const proposal of data.pending){
        const details=elem('details'),ref=elem('input');ref.placeholder=l[11];
        const review=elem('pre',JSON.stringify(proposal.policy,null,2));
        review.style.whiteSpace='pre-wrap';review.style.overflowWrap='anywhere';
        details.append(elem('summary','#'+proposal.id+' · #'+proposal.author+' · '+proposal.created),review,ref);
        for(const approved of [true,false])details.append(button(approved?
          tr('Approve after qualified review','پەسەندکردن دوای پشکنین','اعتماد بعد مراجعة مؤهلة'):
          tr('Reject draft','ڕەتکردنەوەی ڕەشنووس','رفض المسودة'),async()=>{
            await request('/dictionary/'+proposal.id,'PUT',{active:approved,reason_ref:ref.value});await loadDictionary();
          }));
        dictionary.append(details);
      }
      for(const item of data.history)dictionary.append(elem('p','#'+item.id+' · '+item.decision+' · #'+item.reviewer+' · '+item.reviewed_at+' · '+item.evidence_ref));
    }
    box.addEventListener('toggle',()=>{ if(box.open) load().catch(e=>{status.textContent=e.message;}); });
    box.append(elem('summary',l[0]),button(l[1],load),
      button(tr('Moderation dictionary','فەرهەنگی چاودێری','قاموس الإشراف'),loadDictionary),status,body,dictionary);
    root.append(box);
  }
  document.addEventListener('corporate:section',install);
  new MutationObserver(install).observe(root,{childList:true});
})();

(() => {
  const root=document.querySelector('#v-corp');
  if(!root)return;
  const languages=['en','ku','ar','es','pt','fr','tr','fa','id','hi'];
  const node=(type,text)=>{const element=document.createElement(type);if(text!==undefined)element.textContent=text;return element;};
  async function request(path,method='GET',body){
    const result=await fetch('/api/community/editorial'+path,{
      method,cache:'no-store',
      headers:{Authorization:'Bearer '+localStorage.getItem('kp_admin'),'Content-Type':'application/json'},
      body:body===undefined?undefined:JSON.stringify(body),
    });
    const data=await result.json();
    if(!result.ok)throw Error(typeof data.detail==='string'?data.detail:'Request could not be completed.');
    return data;
  }
  function mount(){
    if(root.hidden||!root.querySelector('.cc-shell')||root.querySelector('#community-editorial'))return;
    const shell=node('details');shell.id='community-editorial';shell.className='card';
    const corporateLang=root.querySelector('.cc-shell').lang;
    const phrase=(en,ku,ar)=>corporateLang==='ckb'?ku:corporateLang==='ar'?ar:en;
    const language=node('select'),fixture=node('select'),phase=node('select'),access=node('select');
    const title=node('input'),body=node('textarea'),source=node('input'),group=node('input');
    const queue=node('p'),status=node('p'),entries=node('div');
    status.setAttribute('role','status');
    const options=(select,values)=>select.replaceChildren(...values.map(([value,label])=>{
      const option=node('option',label);option.value=value;return option;
    }));
    const field=(label,input)=>{const wrapper=node('label',label);wrapper.className='f';wrapper.append(input);return wrapper;};
    options(language,languages.map(key=>[key,key]));
    if(corporateLang==='ckb'||corporateLang==='ar')language.value=corporateLang==='ckb'?'ku':'ar';
    options(phase,[['pre',phrase('Pre-match','پێش یاری','قبل المباراة')],['post',phrase('Post-match','دوای یاری','بعد المباراة')]]);
    options(access,[['free',phrase('Free','بەخۆڕایی','مجاني')],['premium','Premium']]);
    const button=(label,work)=>{
      const control=node('button',label);control.className='btn ghost';control.type='button';
      control.onclick=async()=>{control.disabled=true;status.textContent='';
        try{await work();}catch(error){status.textContent=error.message;}finally{control.disabled=false;}};
      return control;
    };
    async function load(){
      const lang=language.value;
      const [fixtures,articles,daily]=await Promise.all([
        request('/fixtures?language='+lang),request('/analysis/'+lang),request('/analysis-editorial-queue/'+lang),
      ]);
      if(lang!==language.value)return;
      options(fixture,fixtures.filter(row=>/^[0-9]{1,20}$/.test(String(row.id))).map(row=>[row.id,row.label]));
      queue.textContent=phrase('Free releases','بڵاوکراوەی بەخۆڕایی','منشورات مجانية')+' '+daily.approved+'/'+daily.target+
        ' · Premium '+daily.premium_reviewed+'/'+daily.premium_target_max;
      entries.replaceChildren(...articles.map(row=>{
        const article=node('article'),path='/analysis/'+lang+'/'+encodeURIComponent(row.slug),preview=node('p');
        article.append(node('h3',row.title),preview,
          button(phrase('Read draft','خوێندنەوەی ڕەشنووس','قراءة المسودة'),async()=>{preview.textContent=(await request(path)).body;}),
          button(row.reviewed?phrase('Withdraw review','لابردنی پەسەندکردن','سحب المراجعة'):phrase('Review and approve','پشکنین و پەسەندکردن','مراجعة واعتماد'),async()=>{
            await request(path+'/review','PUT',!row.reviewed);await load();
          }));
        if(row.reviewed)article.append(button(phrase('Approve release','پەسەندکردنی بڵاوکردنەوە','اعتماد النشر'),async()=>{
          const premium=row.access==='premium';
          await request(path+(premium?'/approve-premium':'/approve-release'),'PUT',premium?undefined:{article_key:group.value});
          status.textContent=phrase('Approval recorded','پەسەندکردن تۆمار کرا','سُجل الاعتماد');await load();
        }));
        return article;
      }));
    }
    shell.append(node('summary',phrase('Football editorial','دەستەی نووسەرانی تۆپی پێ','تحرير كرة القدم')),
      field(phrase('Language','زمان','اللغة'),language),field(phrase('Fixture','یاری','المباراة'),fixture),
      field(phrase('Phase','قۆناغ','المرحلة'),phase),field(phrase('Access','دەستگەیشتن','الوصول'),access),
      field(phrase('Title','ناونیشان','العنوان'),title),field(phrase('Draft','ڕەشنووس','المسودة'),body),
      field(phrase('Evidence URL','بەستەری بەڵگە','رابط الدليل'),source),
      field(phrase('Translation group','گرووپی وەرگێڕان','مجموعة الترجمة'),group),queue,status,
      button(phrase('Load editorial queue','بارکردنی ڕیزی نووسین','تحميل قائمة التحرير'),load),
      button(phrase('Save draft','پاشەکەوتکردنی ڕەشنووس','حفظ المسودة'),async()=>{
        if(!fixture.value)throw Error(phrase('No eligible numeric fixture','هیچ یارییەکی گونجاو نییە','لا توجد مباراة مؤهلة'));
        await request('/analysis/'+language.value,'POST',{fixture:fixture.value,title:title.value,body:body.value,
          sources:[source.value],phase:phase.value,access:access.value});await load();
      }),entries);
    language.addEventListener('change',()=>load().catch(error=>{status.textContent=error.message;}));
    root.append(shell);
  }
  document.addEventListener('corporate:section',mount);
  new MutationObserver(mount).observe(root,{childList:true});
})();

(() => {
  const root=document.querySelector('#v-corp');
  if(!root)return;
  const node=(tag,content)=>{const element=document.createElement(tag);if(content!==undefined)element.textContent=content;return element;};
  function mount(){
    if(root.hidden||!root.querySelector('.cc-shell')||root.querySelector('#community-competition'))return;
    const pane=node('details');pane.id='community-competition';pane.className='card';
    const language=root.querySelector('.cc-shell').lang;
    const tr=(en,ku,ar)=>language==='ckb'?ku:language==='ar'?ar:en;
    const period=node('select'),start=node('input'),end=node('input'),subject=node('input'),evidence=node('input'),status=node('p');
    const fingerprint=node('input'),eligible=node('input'),fraud=node('input');
    start.placeholder=end.placeholder='YYYY-MM-DDTHH:MM:SSZ';subject.type='number';subject.min=1;
    eligible.type=fraud.type='checkbox';
    status.setAttribute('role','status');
    for(const key of ['week','month','day']){const option=node('option',key);option.value=key;period.append(option);}
    const field=(label,input)=>{const wrapper=node('label',label);wrapper.className='f';wrapper.append(input);return wrapper;};
    function action(label,path,method,getData){
      const button=node('button',label);button.type='button';button.className='btn ghost';
      button.onclick=async()=>{
        status.textContent='';button.disabled=true;
        try{
          const response=await fetch('/api/community/'+path,{method,headers:{
            Authorization:'Bearer '+localStorage.getItem('kp_admin'),'Content-Type':'application/json',
          },body:JSON.stringify(getData())});
          const data=await response.json();
          if(!response.ok)throw Error(typeof data.detail==='string'?data.detail:'Request could not be completed.');
          if(data.fingerprint)fingerprint.value=data.fingerprint;
          const winners=(data.winners||[]).map(id=>'#'+id).join(', ');
          status.textContent=[data.status,winners,data.recorded?tr('Recorded','تۆمار کرا','تم التسجيل'):''].filter(Boolean).join(' · ');
        }catch(error){status.textContent=error.message;}finally{button.disabled=false;}
      };
      return button;
    }
    const facts=()=>({period:period.value,starts:start.value,user_id:subject.valueAsNumber,evidence_ref:evidence.value});
    const windowData=()=>({period:period.value,starts:start.value,ends:end.value});
    pane.append(node('summary',tr('Competition review','پشکنینی پاڵەوانێتی','مراجعة المسابقة')),
      field(tr('Period','ماوە','الفترة'),period),field(tr('Start UTC','دەستپێک UTC','بداية UTC'),start),
      field(tr('End UTC','کۆتایی UTC','نهاية UTC'),end),field(tr('Account ID','ناسێنەری هەژمار','معرّف الحساب'),subject),
      field(tr('Evidence reference','ناسێنەری بەڵگە','مرجع الدليل'),evidence),status,
      action(tr('Record verified eligibility','تۆمارکردنی شایستەیی','تسجيل الأهلية'), 'championship-eligibility','POST',()=>({...facts(),confirmed:true})),
      action(tr('Record confirmed fraud evidence','تۆمارکردنی بەڵگەی فێڵ','تسجيل دليل الاحتيال'), 'championship-disqualification','POST',()=>({...facts(),confirmed:true})),
      action(tr('Reverse appeal','هەڵوەشاندنەوە','إلغاء الاستبعاد'), 'championship-appeal','PUT',()=>({...facts(),confirmed:true})),
      action(tr('Uphold decision','پەسەندکردنی بڕیار','تأييد القرار'), 'championship-appeal','PUT',()=>({...facts(),confirmed:false})),
      action(tr('Preview winners','پیشاندانی براوەکان','معاينة الفائزين'), 'championship-review','POST',windowData),
      field(tr('Review fingerprint','پەنجەمۆری پشکنین','بصمة المراجعة'),fingerprint),
      field(tr('Eligibility checked','شایستەیی پشکنرا','تم التحقق من الأهلية'),eligible),
      field(tr('Fraud check complete','پشکنینی فێڵ تەواوە','اكتمل فحص الاحتيال'),fraud),
      action(tr('Record independent review','تۆمارکردنی پشکنینی سەربەخۆ','تسجيل المراجعة المستقلة'),
        'championship-review','POST',()=>({...windowData(),fingerprint:fingerprint.value,
          eligibility_checked:eligible.checked,fraud_checked:fraud.checked})));
    root.append(pane);
  }
  document.addEventListener('corporate:section',mount);
  new MutationObserver(mount).observe(root,{childList:true});
})();
