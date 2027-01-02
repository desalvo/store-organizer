/* Right-handed metric frame. Keep sensor matrices separate from editable poses. */
window.roomModel=(()=>{
  const angle=a=>Math.atan2(Math.sin(a),Math.cos(a));
  const uuid=()=>Array.from(crypto.getRandomValues(new Uint32Array(3))).join('-');
  const kinds={
    shelf:['Scaffale',1.8,.55,2,'#38726a'],storage:['Mobile',1.2,.55,1.9,'#b0794c'],
    door:['Porta',.9,.05,2.1,'#b67a46'],window:['Finestra',1.3,.05,1.25,'#68bad6'],
    opening:['Apertura',1,.05,2.1,'#f8e0a4'],wall:['Parete',2,.06,2.7,'#cfc8ba'],
    table:['Tavolo',1.6,.8,.76,'#ad7850'],chair:['Sedia',.46,.5,.9,'#347a73'],
    sofa:['Divano',2,.8,.86,'#5d8195'],bed:['Letto',1.6,2,.55,'#acb8b8'],
    surface:['Superficie',1,.6,.04,'#9babae'],object:['Oggetto',.6,.5,.5,'#c39659']
  };
  function offset(o,u,v){
    const c=Math.cos(o.yaw),s=Math.sin(o.yaw);
    return [o.x+c*u-s*v,o.z+s*u+c*v];
  }
  function half(o){
    const c=Math.abs(Math.cos(o.yaw)),s=Math.abs(Math.sin(o.yaw));
    return [(c*o.width+s*o.depth)/2,(s*o.width+c*o.depth)/2];
  }
  function capture(raw){
    if(Array.isArray(raw)){
      const [width,depth,height]=raw;
      return {width,depth,height,objects:[],source:'Mobile'};
    }
    if(!raw.detections)return raw;
    const android=raw.source==='ARCore', points=raw.points, origin=points?.[0]||[0,0,0];
    const main=raw.detections.filter(o=>o.kind==='wall').sort((a,b)=>b.width-a.width)[0]?.transform;
    const yaw=android?Math.atan2(points[1][2]-origin[2],points[1][0]-origin[0]):
      main?Math.atan2(main[2],main[0]):0;
    const c=Math.cos(yaw),s=Math.sin(yaw);
    const sign=android&&((points[2][2]-origin[2])*c-(points[2][0]-origin[0])*s)<0?-1:1;
    const objects=raw.detections.map(d=>{
      const m=d.transform, x=m[12]-origin[0],z=m[14]-origin[2];
      const category=d.category, tag=category.split(/[^A-Za-z]/)[0];
      let kind=d.kind==='object'&&Object.hasOwn(kinds,tag)?tag:d.kind;
      let width=d.width,height=d.height,depth=d.depth,rotation=Math.atan2(m[2],m[0]);
      if(android){
        height=.025;
        if(category==='VERTICAL'){
          // Use the plane's horizontal axis. Its other tangent is vertical.
          if(Math.abs(m[1])>Math.abs(m[9])){
            rotation=Math.atan2(m[10],m[8]);height=width;width=depth;
          }else height=depth;
          depth=.025;
        }
      }
      width=Math.max(width,.01);height=Math.max(height,.01);depth=Math.max(depth,.035);
      const name=kind==='object'||kind==='surface'?category:tr(kinds[kind][0]);
      return {id:android?uuid():d.id,name,kind,category,texture:d.texture,confidence:d.confidence,transform:m,
        source:raw.source,x:x*c+z*s,z:sign*(z*c-x*s),y:m[13]-origin[1]-height/2,
        width,height,depth,yaw:angle(sign*(rotation-yaw))};
    });
    let [width,depth,height]=raw.dimensions||[-Infinity,-Infinity,-Infinity];
    let x0=android?0:Infinity,z0=x0,y0=x0;
    for(const o of objects){
      const [a,b]=half(o);
      x0=Math.min(x0,o.x-a);z0=Math.min(z0,o.z-b);y0=Math.min(y0,o.y);
      width=Math.max(width,o.x+a);depth=Math.max(depth,o.z+b);height=Math.max(height,o.y+o.height);
    }
    for(const o of objects){o.x-=x0;o.z-=z0;o.y-=y0;}
    return {source:raw.source,width:Math.max(.1,width-x0),depth:Math.max(.1,depth-z0),
      height:Math.max(.1,height-y0),objects};
  }
  // One-to-one matches. A partial rescan never removes unseen objects or user edits.
  function merge(r,scan,key,turn,dx,dz){
    const a=turn*Math.PI/180,c=Math.cos(a),s=Math.sin(a);
    const w=Math.abs(scan.width*c)+Math.abs(scan.depth*s),d=Math.abs(scan.width*s)+Math.abs(scan.depth*c);
    const targets=r.objects||=[],used=new Set(),add=[];
    for(const item of scan.objects){
      const x=item.x-scan.width/2,z=item.z-scan.depth/2;
      const o={...item,scan:key,x:Math.max(0,w/2+x*c-z*s)+dx,z:Math.max(0,d/2+x*s+z*c)+dz,yaw:angle(a+item.yaw)};
      const dist=t=>Math.hypot(t.x-o.x,t.z-o.z,t.y-o.y)+.22*Math.hypot(t.width-o.width,t.depth-o.depth,t.height-o.height);
      const match=targets.find(t=>t.id===o.id&&!used.has(t))||
        targets.filter(t=>!used.has(t)&&t.scan&&t.kind===o.kind&&t.category===o.category&&dist(t)<.32)
          .sort((l,r)=>dist(l)-dist(r))[0];
      if(!match){add.push(o);continue;}
      used.add(match);
      if(!match.manual)Object.assign(match,o,{id:match.id});
    }
    targets.push(...add);
    r.width=Math.max(r.width,w+dx);r.depth=Math.max(r.depth,d+dz);r.height=Math.max(r.height,scan.height);
  }
  return {angle,uuid,kinds,offset,half,capture,merge};
})();
