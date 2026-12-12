(() => {
 const body=document.getElementById('records'), status=document.getElementById('sync-status');
 const query=new URLSearchParams(location.search).get('q')||'';
 let previous=null, stopped=false, failures=0, timer=null, busy=false;
 async function tick(){
  if(stopped||busy)return;
  busy=true;clearTimeout(timer);
  const controller=new AbortController(), deadline=setTimeout(()=>controller.abort(),5000);
  try {
   const r=await fetch('/api/records?'+new URLSearchParams({q:query}),{cache:'no-store',credentials:'same-origin',signal:controller.signal});
   if(r.redirected||r.status===401||r.status===403){stopped=true;body.replaceChildren();status.textContent='Session expired. Sign in again.';return;}
   if(!r.ok)throw Error('unavailable');
   const {records}=await r.json(), current=JSON.stringify(records);
   if(current!==previous){
    const fragment=document.createDocumentFragment();
    for(const row of records){
     const tr=document.createElement('tr');
     for(const key of ['roll','name','department','semester','attendance','marks']){
      const td=document.createElement('td'), value=row[key];
      td.textContent=value==null?'—':String(value)+(['attendance','marks'].includes(key)?'%':'');tr.append(td);
     }fragment.append(tr);
    }
    if(!records.length){const tr=document.createElement('tr'),td=document.createElement('td');td.colSpan=6;td.textContent='No matching records.';tr.append(td);fragment.append(tr);}
    body.replaceChildren(fragment);previous=current;
   }
   status.textContent=(failures?'Reconnected · ':'Live · ')+'Last checked '+new Date().toLocaleTimeString();failures=0;
  }catch{failures++;status.textContent='Connection interrupted · Retrying automatically · Showing last received records';}
  finally{clearTimeout(deadline);busy=false;}
  if(!stopped)timer=setTimeout(tick,Math.min(15000,3000*Math.max(1,failures)));
 }
 window.addEventListener('online',tick);document.addEventListener('visibilitychange',()=>{if(!document.hidden)tick();});
 tick();
})();
