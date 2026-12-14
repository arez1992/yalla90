(() => {
  function ui(kit){
    const {$,btn,form,box,detail,grid,pre,post,money,select,t,empty,disclosure}=kit;
    const platformNames={facebook:'Facebook',instagram:'Instagram',buffer:'Buffer / TikTok'};
    const labelModes=[['disabled','Disabled'],['draft','Draft only'],['manual','Manual approval'],['automatic','Approved policy automation']];
    const socialTitle={en:'Social Media Center',ku:'ناوەندی تۆڕە کۆمەڵایەتییەکان',ar:'مركز التواصل الاجتماعي'};
    const languages=[['en','English'],['ku','کوردی'],['ar','العربية'],['es','Español'],['pt','Português'],['fr','Français'],
                     ['tr','Türkçe'],['fa','فارسی'],['id','Indonesia'],['hi','हिन्दी']];
    function cards(data){
      if(!data)return box('Social provider settings',$('p','Social connections are unavailable.'));
      return grid(...data.accounts.map(a=>{
        const checks=a.checks||{};
        const choose=[];
        if(a.platform==='buffer'&&checks.organizations?.length){
          choose.push(form('Select organization / TikTok channel',[
            ['organization','Discovered organization','select',a.organization||'',
              [['','Select'],...checks.organizations.map(x=>[x.id,x.name||x.id])]],
            ['account','Discovered TikTok channel','select',a.account||'',
              [['','Discover channels on next check'],...(checks.channels||[]).map(x=>[x.id,x.name||x.id])]],
            ['confirm','Confirm account selection and reset publish mode','checkbox',false]
          ],p=>post('social-select-account',{...p,platform:a.platform})));
        }
        return box(platformNames[a.platform],
          $('p',(a.configured?'•••••• '+t('configured'):t('No credential configured'))+' · '+t(a.mode),'cc-muted'),
          disclosure('Configuration',pre({account:a.account,organization:a.organization,name:a.name,checked:a.checked,
            identity:checks.identity||'unverified',permissions:checks.permissions||'unverified',
            expires:checks.expires||'unavailable',publishing:checks.publishing||'unverified',
            scheduling:checks.scheduling||'unverified',analytics:checks.analytics||'unverified',error:checks.error}),
          form('Save encrypted credential',[
            ['key',a.platform==='facebook'?'Page access token':a.platform==='instagram'?'Facebook Login access token':'Buffer API key','password',''],
            ['account',a.platform==='buffer'?'TikTok channel ID':'Account / Page ID','text',a.account||''],
            ...(a.platform==='buffer'?[['organization','Organization ID (optional)','text',a.organization||'']]:[]),
            ['confirm','Confirm credential replacement','checkbox',false]
          ],p=>post('social-credentials',{...p,platform:a.platform})),
          ...choose,
          btn('Test connection · read only',()=>post('social-connection',{platform:a.platform})),
          btn('Remove credential',()=>{if(confirm(t('Remove credential and disable publishing?')))
            return post('social-credentials',{platform:a.platform,remove:true,confirm:true})}),
          form('Save / request publication policy',[
            ['mode','Operating mode','select',a.mode,labelModes],
            ['confirm','Confirm verified-result category and account','checkbox',false]
          ],p=>post('social-policy',{...p,platform:a.platform,categories:a.platform==='buffer'?['verified_result']:['verified_result','match_analysis']})))
        );
      }));
    }
    function policyApply(a){
      if(a.action!=='social-policy'||a.status!=='approved')return null;
      return btn('Activate exact approved social policy',()=>post('social-policy',
        {...a.params,approval:a.id,confirm:true}));
    }
    function pane(data,approvals,lang){
      if(!data)return [box(socialTitle[lang],$('p','Social workflow data is unavailable.'))];
      const known=approvals.filter(a=>a.action.startsWith('social-'));
      const table=$('div');
      const filter=select([['','All posts'],...Object.keys(data.counts).sort().map(x=>[x,x])]);
      filter.setAttribute('aria-label',t('Social publication state'));
      const update=()=>table.replaceChildren(...empty(data.posts.filter(p=>!filter.value||p.state===filter.value).map(p=>{
        const buttons=[];
        if(['draft','validated'].includes(p.state)){
          buttons.push(btn(p.state==='draft'?'Confirm QA review':'Confirm compliance review',()=>{
            if(confirm(t('Confirm review of the evidence and content?')))return post('social-review',{id:p.id,confirm:true});
          }));
        }
        if(p.state==='reviewed'){
          const approval=known.find(a=>a.action==='social-publish'&&a.status==='approved'&&a.params.post===p.id);
          buttons.push(btn(approval?'Schedule approved post':'Request approval / schedule under active policy',
            ()=>post('social-schedule',{id:p.id,...(approval?{approval:approval.id}:{})})));
        }
        if(['scheduled','retry','container'].includes(p.state)&&data.live_runtime)
          buttons.push(btn('Run authorized provider dispatch',()=>post('social-dispatch',{id:p.id})));
        if(['draft','validated','reviewed','scheduled','retry'].includes(p.state))
          buttons.push(btn('Cancel local post',()=>{if(confirm(t('Cancel this local post?')))return post('social-cancel',{id:p.id})}));
        if(['submitted','ambiguous'].includes(p.state))buttons.push(form('Reconcile with provider',[
          ['provider_id','Verified publication ID','text',p.provider_id||''],['confirm','Confirm publication identity','checkbox',false]
        ],x=>post('social-reconcile',{id:p.id,...x})));
        if(p.state==='published'){
          const inbox=$('div');
          buttons.push(btn('Refresh verified metrics',()=>post('social-analytics',{platform:p.platform,post:p.id})));
          if(p.platform!=='buffer'){
            buttons.push(btn('Read authorized comments',async()=>{
              // No comment text is persisted or sent to a model.
              const found=await kit.request('social-comments',{id:p.id});
              inbox.replaceChildren(pre(found.comments));
            }),inbox,form('Save private CCO reply draft',[
              ['body','Private reply body','textarea','']
            ],x=>post('memory',{kind:'proposal',role:'CCO',title:'Private reply draft · '+p.id.slice(0,12),body:x.body})));
          }
        }
        return detail(p.due+' · '+platformNames[p.platform]+' · '+t(p.state),{
          campaign:p.campaign,caption:p.caption,fixture_event:p.event,media:p.media,provider_id:p.provider_id,
          attempts:p.attempts,retry_at:p.retry_at,last_updated:p.updated,error:p.error
        },...buttons);
      }),'No posts in this view'));
      filter.addEventListener('change',update);update();
      const calendar=[...data.posts].sort((a,b)=>a.due.localeCompare(b.due));
      const campaigns=Object.create(null);
      for(const p of data.posts){
        const x=campaigns[p.campaign]??=(Object.create(null));
        x[p.state]=(x[p.state]||0)+1;
      }
      const platforms=grid(...data.accounts.map(account=>box(platformNames[account.platform],
        $('p',t(account.mode),'cc-status'))));
      platforms.classList.add('cc-platform-grid');
      const banner=box(socialTitle[lang]||socialTitle.en,
        $('p',data.live_runtime?'Runtime enabled. Active account policy and approvals still required.':
          'Live dispatch disabled. Reviews and drafts remain private.','cc-social-status'),platforms);
      banner.classList.add('cc-social-overview');
      const history=box('Calendar and publication history',...empty(calendar.map(p=>{
        const row=$('div',undefined,'cc-social-timeline');
        const when=$('time',p.due);
        when.dateTime=p.due;
        row.append(when,$('strong',platformNames[p.platform]),$('span',t(p.state),'cc-role-code'));
        return row;
      }),'No scheduled posts'));
      const accountSettings=box('Accounts and observed metrics',disclosure('Configuration',cards(data)),
        ...data.accounts.map(a=>btn(t('Check platform metrics')+' · '+platformNames[a.platform],()=>post('social-analytics',{platform:a.platform}))),
        ...(data.metrics.length?data.metrics.map(m=>detail(platformNames[m.platform]+' · '+t(m.status),
          {observed:m.measured,post:m.post,metrics:m.metrics})):[$('p','No verified social metrics collected.','cc-empty')]));
      const socialSummary=grid(history,accountSettings);
      socialSummary.classList.add('cc-social-grid');
      return [banner,socialSummary,
        box('Verified-result content draft',form('Create evidence-bound draft',[
          ['fixture','Published settled match ID','text',''],['platform','Platform','select','facebook',Object.entries(platformNames)],
          ['language','Content language','select',lang,languages],
          ['campaign','Campaign','text','Match results'],['due','Due timestamp with offset','text',''],
          ['hashtags','Approved tags, comma-separated','text','#yalla90'],['media','Existing public JPEG / MP4 asset path','text',''],
          ['buffer_asset','Authorized pre-uploaded Buffer video asset ID','text',''],
          ['media_authorized','Confirm authorization for selected asset','checkbox',false]
        ],p=>post('social-draft',{fixture:p.fixture,platform:p.platform,language:p.language,campaign:p.campaign,due:p.due,
          hashtags:p.hashtags.split(',').map(x=>x.trim()).filter(Boolean),
          ...(p.media?{media:{path:p.media,buffer_asset:p.buffer_asset,authorized:p.media_authorized}}:{})}))),
        box('Posts, failures and recovery',filter,table),
        box('Campaign performance',pre({workflow_counts:campaigns,
          result_metrics:'Only recorded provider metrics above. Conversions and unmatched campaign attribution unavailable.'})),
        box('Social approvals',...empty(known.map(a=>detail(t(a.action)+' · '+t(a.status),a,
          ...(a.status==='pending'?['approve','reject','revise'].map(verdict=>btn(verdict,()=>post('approve',{id:a.id,fingerprint:a.fingerprint,verdict}))):
            policyApply(a)?[policyApply(a)]:[]))),'No approvals pending')),
        box('Audited workflow movements',...empty(data.moves.map(x=>detail(t(x.stage),x))))];
    }
    return {cards,pane,policyApply};
  }
  window.YallaSocial={ui};
})();
