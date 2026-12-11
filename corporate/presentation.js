/* Lossless conversion at the Corporate form boundary. */
(() => {
  function decimal(units,places=6) {
    if(units===null||units===undefined||units==='')return '';
    const whole=BigInt(units);
    const sign=whole<0n?'-':'';
    const digits=(whole<0n?-whole:whole).toString().padStart(places+1,'0');
    const remainder=digits.slice(-places).replace(/0+$/,'').padEnd(2,'0');
    return sign+digits.slice(0,-places)+'.'+remainder;
  }
  function units(value,places=6) {
    const normalized=value.trim().replace(/[٠-٩۰-۹]/g,char=>String(char.charCodeAt(0)%16)).replace('٫','.');
    if(!new RegExp(`^(?:[0-9]+(?:\\.[0-9]{0,${places}})?|\\.[0-9]{1,${places}})$`).test(normalized))return null;
    const [whole,fraction='']=normalized.split('.');
    // Prevent unreasonably long inputs from reaching the integer parser.
    if(whole.length>16)return null;
    const exact=BigInt((whole||'0')+fraction.padEnd(places,'0'));
    return exact>BigInt(Number.MAX_SAFE_INTEGER)?null:Number(exact);
  }
  const microFields=new Set(['estimated_max_micro_usd','cost_micro_usd','estimated_cost_micro_usd','reserved','estimate','actual','monthly','daily',
    'request','ai_month_used_micro_usd','max_cost_micro_usd','monthly_limit_micro_usd','daily_limit_micro_usd']);
  const controlled=new Set(['state','status','mode','action','priority','phase','validation','availability',
    'publishing','scheduling','identity','analytics','kind','tier','stage','category','department','responsibilities']);
  function human(value,dom,t,money,key='') {
    if(value===null||value===undefined||value==='')return dom('span',t('Not available'),'cc-muted');
    if(Array.isArray(value)){
      if(!value.length)return dom('p',t('No records yet'),'cc-empty');
      const list=dom('ul',undefined,'cc-record-list');
      value.forEach(item=>{const li=dom('li');li.append(human(item,dom,t,money,key));list.append(li)});
      return list;
    }
    if(typeof value==='object'){
      const entries=Object.entries(value);
      if(!entries.length)return dom('p',t('No records yet'),'cc-empty');
      const list=dom('dl',undefined,'cc-facts');
      for(const [name,item] of entries) {
        const label=name.replace(/_micro_usd$/,'').replaceAll('_',' ');
        const title=t(label);
        const dd=dom('dd');
        dd.append(human(item,dom,t,money,name));
        list.append(dom('dt',title===label?label.charAt(0).toUpperCase()+label.slice(1):title),dd);
      }
      return list;
    }
    let shown=String(value);
    if(typeof value==='boolean')shown=t(shown);
    else if(Number.isSafeInteger(value)&&(microFields.has(key)||key.endsWith('_micro_usd')))shown=money(value);
    else if(typeof value==='string'&&controlled.has(key))shown=t(shown);
    const text=dom('bdi',shown);
    text.dir='auto';
    return text;
  }
  window.YallaPresentation={decimal,units,human};
})();
