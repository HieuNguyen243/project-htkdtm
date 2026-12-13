/* Applied-filter tracking, independent of UI labels and Streamlit rerenders. */
(function(root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.SupersetFilterSync = factory();
})(typeof globalThis === 'object' ? globalThis : this, function() {
  function sorted(value) {
    if (Array.isArray(value)) return value.map(sorted);
    if (value && typeof value==='object') return Object.fromEntries(Object.keys(value).sort().map(k=>[k,sorted(value[k])]));
    return value;
  }
  function effective(mask) {
    const result={};
    for(const [id,item] of Object.entries(mask||{})) {
      if(id==='nativeFiltersChanged'||id==='crossFiltersChanged') continue;
      const extra=item?.extraFormData||{};
      const entries=Object.entries(extra).filter(([,v])=>v!==null&&v!==undefined&&v!==''&&JSON.stringify(v)!=='[]'&&JSON.stringify(v)!=='{}');
      if(entries.length) result[id]=Object.fromEntries(entries);
    }
    return sorted(result);
  }
  const signature=mask=>JSON.stringify(effective(mask));
  function createTracker(emit, {delay=850,schedule=setTimeout,unschedule=clearTimeout}={}) {
    let last='{}',active=false,timer=null,pending=null;
    return {
      reset(defaults) {if(timer!==null)unschedule(timer);timer=null;last=signature(defaults);active=false;pending=null;},
      observe(mask) {
        const current=signature(mask);
        if(current===last) {
          if(timer!==null)unschedule(timer);
          pending=null;timer=null;return;
        }
        if(!active && current==='{}' && mask?.nativeFiltersChanged!==true) return;
        if(timer!==null)unschedule(timer);
        pending={mask:JSON.parse(JSON.stringify(mask)),signature:current};
        timer=schedule(()=>{const event=pending;pending=null;timer=null;if(!event)return;last=event.signature;active=true;emit(event);},delay);
      },
      cancel(){if(timer!==null)unschedule(timer);timer=null;pending=null;},
      get active(){return active;}
    };
  }
  return {effective,signature,createTracker};
});
