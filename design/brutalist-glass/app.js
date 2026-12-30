(function(){
  const grid=document.getElementById('att');
  const states=Array.from({length:18},(_,i)=>i%7===0?'A':i%5===0?'L':'P');
  const next={P:'L',L:'A',A:'P'};
  const paint=()=>{grid.innerHTML='';let p=0;states.forEach((s,i)=>{if(s!=='A')p++;const b=document.createElement('button');b.className='cell';b.dataset.s=s;b.textContent=`S${String(i+1).padStart(2,'0')} · ${s}`;b.setAttribute('aria-label',`Student ${i+1}: ${s}`);b.onclick=()=>{states[i]=next[states[i]];paint();};grid.appendChild(b);});
    document.getElementById('present-ct').textContent=`${p} / ${states.length}`;document.getElementById('pct').textContent=`${((p/states.length)*100).toFixed(1)}% PRESENT`;};
  paint();
})();
