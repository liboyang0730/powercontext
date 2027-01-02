window.addEventListener("DOMContentLoaded", async () => {
 const call = (cmd,args) => window.__TAURI_INTERNALS__.invoke(cmd,args);
 const log = action => call('lab_probe',{action});
 const generation = __GEN__;
 const query = 'rendezvous';
 try {
   await log('begin '+navigator.userAgent);
   const first = call('search_memory',{generation,query}).then(v=>({unexpected:v}),e=>e);
   for(let i=0;!(await log('waiting'));i++){
     if(i>200) throw new Error('request not received');
     await new Promise(r=>setTimeout(r,18));
   }
   await log('first HTTP pending');
   await call('cancel_memory_reads',{generation});
   const status=await first;
   await log('cancelled '+JSON.stringify(status));
   if(status.code!=='stale_context') throw new Error('expected stale_context');
   await log('resume');
   const retried=await call('search_memory',{generation,query});
   if(!Array.isArray(retried.hits)||retried.hits.length) throw new Error('unexpected hits');
   await log('done '+JSON.stringify(retried));
 } catch(e) {await log('failed '+(e.message||JSON.stringify(e)));}
});
