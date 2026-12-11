(() => {
 const el=id=>document.getElementById(id);
 async function tick(){
  try{
   const response=await fetch('/api/control',{cache:'no-store',credentials:'same-origin'});
   if(response.redirected||response.status===401||response.status===403){el('control-status').textContent='Session expired. Sign in again.';return;}
   if(!response.ok)throw Error('unavailable');
   const d=await response.json();
   el('uptime').textContent=Math.floor(d.uptime/60)+'m '+d.uptime%60+'s';
   el('clients').textContent=d.recent_accounts;el('backups').textContent=d.backups;
   if(el('latest-backup'))el('latest-backup').textContent='Latest snapshot: '+(d.latest_backup||'None');
   el('control-status').textContent='Server online · Updated '+new Date().toLocaleTimeString();
  }catch{el('control-status').textContent='Server connection interrupted';}
  setTimeout(tick,3000);
 }tick();
})();
