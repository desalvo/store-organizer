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
      const [width,depth,height]=result.dimensions;
      const [x0,y0,x1,y1]=data.wall;
      const base=kind=>({id:window.roomModel.uuid(),kind,source:'Stereo',confidence:'estimate',
        name:tr(window.roomModel.kinds[kind][0]),yaw:0});
      const back={...base('wall'),width,height,depth:.03,x:width/2,y:0,z:0};
      if($('keep-wall').checked)back.texture=window.surfaceRGB(left,x0,y0,x1-x0,y1-y0);
      const objects=[back];
      for(const {rect:[u,v,w,h],kind,z,ratio} of result.surfaces){
        const W=width*w/(x1-x0)*ratio,H=height*h/(y1-y0)*ratio;
        const D=kind==='object'?Math.max(.03,Math.min(z,.55)):.05;
        const item={...base(kind),x:width*(.5+((u+w/2-x0)/(x1-x0)-.5)*ratio),
          y:Math.max(0,height*(.5+(.5-(v+h-y0)/(y1-y0))*ratio)),z:Math.max(0,z-D/2),
          width:Math.max(.001,W),height:Math.max(.001,H),depth:D};
        objects.push(item);
      }
      await window.storeRoom({source:'Stereo',width,height,depth,objects});
    }catch(err){message(err.message);}finally{form.inert=false;}
  };
});
