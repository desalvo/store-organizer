document.addEventListener('DOMContentLoaded',()=>{
  const {$,api}=window.spatial, form=$('survey'), wall=$('wall'), g=wall.getContext('2d');
  const message=text=>{$('quality').textContent=text;};
  let left=null, points=[], version=0;
  async function load(file){
    if(!file || file.size>24*1024*1024)throw Error(tr('Riprova.'));
    const img=await createImageBitmap(file);
    try{
      const k=Math.min(1,416/Math.max(img.width,img.height)), c=document.createElement('canvas');
      c.width=Math.round(img.width*k);c.height=Math.round(img.height*k);
      if(Math.min(c.width,c.height)<96)throw Error(tr('Riprova.'));
      c.getContext('2d').drawImage(img,0,0,c.width,c.height);
      return c;
    }finally{img.close();}
  }
  function pack(c){
    const rgba=c.getContext('2d').getImageData(0,0,c.width,c.height).data;
    let gray='';
    for(let i=0;i<rgba.length;i+=4)gray+=String.fromCharCode((rgba[i]*77+rgba[i+1]*150+rgba[i+2]*29)>>8);
    return btoa(gray);
  }
  $('left-img').onchange=async e=>{
    const token=++version;
    wall.hidden=true;points=[];left=null;message('');
    try{
      const result=await load(e.target.files[0]);
      if(token!==version)return;
      left=result;wall.width=left.width;wall.height=left.height;
      g.drawImage(left,0,0);wall.hidden=false;
    }catch{message(tr('Riprova.'));}
  };
  form.addEventListener('input',()=>message(''));
  wall.onclick=e=>{
    message('');
    if(!left)return;
    const rect=wall.getBoundingClientRect();
    const x=Math.min(wall.width-1,Math.floor((e.clientX-rect.left)*wall.width/rect.width));
    const y=Math.min(wall.height-1,Math.floor((e.clientY-rect.top)*wall.height/rect.height));
    if(points.length===4)points=[];
    points.push(x,y);g.drawImage(left,0,0);
    g.strokeStyle='#ffcb48';g.lineWidth=2;
    g.strokeRect(x-3,y-3,6,6);
    if(points.length===4)g.strokeRect(points[0],points[1],x-points[0],y-points[1]);
  };
  form.onsubmit=async e=>{
    e.preventDefault();
    if(!left||points.length!==4){message(tr('Tocca due angoli opposti della parete nella prima foto.'));return;}
    const [a,b,x,y]=points;
    form.inert=true;message('…');
    try{
      const right=await load($('right-img').files[0]);
      if(left.width!==right.width||left.height!==right.height)throw Error(tr('Foto non compatibili. Controlla allineamento e punti di riferimento.'));
      const data={confirm:true,width:left.width,height:left.height,left:pack(left),right:pack(right),
        wall:[Math.min(a,x),Math.min(b,y),Math.max(a,x),Math.max(b,y)]};
      for(const field of ['baseline','fov','offset'])data[field]=form.elements[field].valueAsNumber;
      const known=form.elements.known_width;
      if(known.value)data.known_width=known.valueAsNumber;
      const result=await api('worker/stereo',data);
      message(tr('Punti coerenti')+' '+result.inliers+' / '+result.matches+
        ' · '+tr('Dispersione')+' '+result.spread_px+' px · '+result.dimensions.join(' × ')+' m');
      window.storeRoom(result.dimensions);
    }catch(err){message(err.message);}finally{form.inert=false;}
  };
});
