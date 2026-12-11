(() => {
 const body=document.getElementById('records'), status=document.getElementById('sync-status');
 const query=new URLSearchParams(location.search).get('q')||'';
 let previous=null, stopped=false;
 async function tick(){
  if(stopped)return;
  try {
   const r=await fetch('/api/records?'+new URLSearchParams({q:query}),{cache:'no-store',credentials:'same-origin'});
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
   status.textContent='Live · Last checked '+new Date().toLocaleTimeString();
  }catch{status.textContent='Connection interrupted · Showing last received records';}
  if(!stopped)setTimeout(tick,3000);
 }
 tick();
})();
