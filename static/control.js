(() => {
 const el=id=>document.getElementById(id);
 const form=el('interface-form'), selector=el('interface'), qr=el('network-qr');
 let selected=el('network-panel').dataset.selected, signature=null, revision=null, network=null;
 function show(url){
  selected=url;
  if(!url){el('qr-panel').hidden=true;qr.removeAttribute('src');return;}
  el('qr-panel').hidden=false;el('network-url').href=url;el('network-url').textContent=url;
  qr.alt='QR code for '+url;qr.src='/control/qr?'+new URLSearchParams({url});
 }
 function render(n){
  network=n;
  const next=JSON.stringify([n.interfaces,n.hostname_url,n.revision]);
  if(next!==signature){
   const old=selected;
   const entries=n.interfaces;
   const valid=entries.some(item=>item.url===selected)||!!selected&&selected===n.hostname_url;
   if(!valid)selected=entries[0]?.url||n.hostname_url||'';
   selector.replaceChildren();
   entries.forEach((item,i)=>{
    const option=document.createElement('option');option.value=String(i);option.textContent=(i===0?'Suggested · ':'Alternative · ')+item.label+' · '+item.url;
    option.selected=item.url===selected;selector.append(option);
   });
   form.hidden=!entries.length;el('network-empty').hidden=!!entries.length;
   show(selected);
   if(signature!==null&&old!==selected)el('network-change').textContent='Network changed. Use the updated QR to reconnect.';
   else if(signature!==null&&revision!==n.revision)el('network-change').textContent='Network interface list updated.';
   signature=next;revision=n.revision;
  }
  el('discovery-status').textContent='Local discovery: '+({advertised:'advertised on preferred adapter (client resolution not verified)',disabled:'disabled',unavailable:'unavailable — use direct IP','no-interface':'no private interface'}[n.discovery]||n.discovery);
  el('hostname-panel').hidden=!n.hostname_url;
  if(n.hostname_url){el('hostname-url').href=n.hostname_url;el('hostname-url').textContent=n.hostname_url;}
  el('network-mode').textContent='Mode: '+n.mode+(n.mode==='bound'?' · restart if the bound IP changes':'');
  el('network-checked').textContent=n.last_checked?'Last interface check: '+new Date(n.last_checked*1000).toLocaleTimeString():'No automatic interface check in this mode.';
 }
 form.addEventListener('submit',e=>{if(network){e.preventDefault();const item=network.interfaces[Number(selector.value)];if(item)show(item.url);}});
 selector.addEventListener('change',()=>{const item=network?.interfaces[Number(selector.value)];if(item)show(item.url);});
 el('hostname-qr').addEventListener('click',()=>{if(network?.hostname_url)show(network.hostname_url);});
 async function tick(){
  const controller=new AbortController(), deadline=setTimeout(()=>controller.abort(),5000);
  try{
   const response=await fetch('/api/control',{cache:'no-store',credentials:'same-origin',signal:controller.signal});
   if(response.redirected||response.status===401||response.status===403){el('control-status').textContent='Session expired. Sign in again.';return;}
   if(!response.ok)throw Error('unavailable');
   const d=await response.json();
   el('uptime').textContent=Math.floor(d.uptime/60)+'m '+d.uptime%60+'s';
   el('clients').textContent=d.recent_accounts;el('backups').textContent=d.backups;
   if(el('latest-backup'))el('latest-backup').textContent='Latest snapshot: '+(d.latest_backup||'None');
   if(d.network)render(d.network);
   el('control-status').textContent='Server online · Updated '+new Date().toLocaleTimeString();
  }catch{el('control-status').textContent='Server connection interrupted';}
  finally{clearTimeout(deadline);}
  setTimeout(tick,3000);
 }tick();
})();
