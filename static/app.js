async function moveTask(id,status){
  const body=new URLSearchParams({status});
  const res=await fetch(`/tasks/${id}/status`,{method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded'},body});
  const data=await res.json();
  if(data.ok){ window.location.reload(); } else { alert(data.error||'Unable to update task'); }
}

setInterval(async()=>{
  const el=document.querySelector('[data-live-stats]');
  if(!el) return;
  try{ const r=await fetch('/api/stats'); if(!r.ok)return; const d=await r.json(); el.textContent=Object.values(d).reduce((a,b)=>a+b,0); }catch(e){}
},5000);
