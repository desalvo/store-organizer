/* Used by the server UI and both connected native clients. Never install on notification. */
(()=>{
  const box=document.getElementById('plugin-news');
  if(!box)return;
  let last=0;
  async function check(){
    if(document.hidden||Date.now()-last<60000)return;
    last=Date.now();
    try{
      const response=await fetch(box.dataset.check,{method:'POST',cache:'no-store',
        headers:{'X-CSRFToken':document.querySelector('meta[name=csrf-token]').content}});
      if(!response.ok)return;
      const {updates}=await response.json();
      box.replaceChildren();
      for(const ready of [true,false]){
        const rows=updates.filter(o=>o.ready===ready);
        if(!rows.length)continue;
        const line=document.createElement('div'),heading=document.createElement('strong');
        heading.textContent=ready?box.dataset.ready:box.dataset.bundled;
        line.append(heading);
        for(const row of rows){
          const link=document.createElement('a');
          link.href=box.dataset.page+(ready?'#extension-'+row.id:'#github-plugins');
          link.textContent=row.name+' '+row.current+' → '+row.version;
          line.append(link);
        }
        box.append(line);
      }
      box.hidden=!updates.length;
    }catch{ /* A temporary offline period does not block the rest of the UI. */ }
  }
  check();document.addEventListener('visibilitychange',check);setInterval(check,3600000);
})();
