/* Progressive CPU ray tracer for WKWebView, WebView and browsers without WebGPU.
   Oriented boxes use a world-space bounding volume hierarchy for all ray types. */
'use strict';
const add=(a,b,k=1)=>[a[0]+k*b[0],a[1]+k*b[1],a[2]+k*b[2]];
const dot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2];
const unit=v=>{const f=1/Math.sqrt(dot(v,v));return [v[0]*f,v[1]*f,v[2]*f];};
const tint=(v,f)=>[v[0]*f,v[1]*f,v[2]*f];
const rgb=s=>[1,3,5].map(i=>parseInt(s.slice(i,i+2),16));
function build(room){
  const boxes=[],w=room.width,d=room.depth,h=room.height;
  function box(x,y,z,a,b,c,yaw,color,mat='',texture){
    if(Math.min(a,b,c)<=0)return;
    const co=Math.cos(yaw),si=Math.sin(yaw),half=[a/2,b/2,c/2],p=[x,y,z];
    const ext=[(Math.abs(co*a)+Math.abs(si*c))/2,b/2,(Math.abs(si*a)+Math.abs(co*c))/2];
    boxes.push({p,co,si,half,lo:add(p,ext,-1),hi:add(p,ext),color:rgb(color),mat,texture:texture&&atob(texture)});
  }
  box(w/2,-.04,d/2,w,.08,d,0,'#c59669','floor');
  box(w/2,h+.04,d/2,w,.08,d,0,'#fff9e9','plaster');
  for(const z of [-.08,d+.08])box(w/2,h/2,z,w+.32,h,.08,0,'#e6decb','plaster');
  for(const x of [-.08,w+.08])box(x,h/2,d/2,.08,h,d+.32,0,'#d3d9d3','plaster');
  const lamp=[w*.42,h-.035,d*.39];
  box(...lamp,Math.min(w*.5,1.3),.025,Math.min(d*.45,.45),0,'#fff5cd','light');
  for(const o of [...(room.objects||[]),...room.shelves.map(s=>({...s,kind:'shelf',x:s.x+s.width/2,z:s.z+s.depth/2,y:s.y||0,yaw:s.yaw||0}))]){
    const {x,y,z,width:a,height:b,depth:c,kind,yaw,texture}=o;
    const co=Math.cos(yaw),si=Math.sin(yaw);
    function part(u,v,t,A,B,C,color,material,map){
      box(x+u*co-t*si,y+v,z+u*si+t*co,A,B,C,yaw,color,material,map);
    }
    const steel='#546d6b',wood=o.color||'#aa764c',edge=Math.min(.042,a*.09,c*.1);
    const legs=height=>{
      for(const i of [-1,1])for(const j of [-1,1])
        part(i*(a-edge)/2,height/2,j*(c-edge)/2,edge,height,edge,steel,'metal');
    };
    if(kind==='wall'){
      part(0,b/2,0,a,b,c,o.color||'#ede4d4','plaster',texture);
    }else if(['window','door','opening'].includes(kind)){
      const trim=Math.min(.05,a/8,b/8),thick=Math.max(.15,c+.075);
      for(const side of [-1,1]){
        part(side*(a-trim)/2,b/2,0,trim,b,thick,'#e5ded2','metal');
        part(0,b/2+side*(b-trim)/2,0,a,trim,thick,'#e5ded2','metal');
      }
      if(kind==='window'){
        part(0,b/2,0,a-trim,b-trim,thick-.018,o.color||'#cae8ff','glass',texture);
        part(0,b/2,0,trim,b,thick,'#ece8dc','metal');
      }else if(kind==='door'){
        part(0,b/2,0,a-trim,b-trim,thick-.02,wood,'wood',texture);
        for(const j of [-1,1])part(a*.32,b*.48,j*thick/2,.14,.035,.075,'#eac48a','metal');
      }else part(0,b/2,0,a-trim,b-trim,thick-.02,'#555f5d','opening',texture);
    }else if(kind==='stairs'){
      for(let j=0;j<12;j++){
        const H=b*(12-j)/12;
        part(0,H/2,c*((j+.5)/12-.5),a,H,c/12,wood,'wood');
      }
    }else if(kind==='pallet'){
      for(const i of [-1,0,1])part(i*a*.41,b*.4,0,a*.12,b*.8,c,wood,'wood');
      for(let i=0;i<7;i++)part(0,b*.9,c*((i+.5)/7-.5),a,b*.2,c*.11,'#deb278','wood');
    }else if(kind==='clothes'){
      for(const j of [-1,1]){
        part(j*a*.45,b/2,0,edge,b,edge,steel,'metal');
        part(j*a*.45,edge/2,0,edge,edge,c,steel,'metal');
      }
      part(0,b-edge/2,0,a,edge,edge,steel,'metal');
      for(let j=0;j<6;j++)part((j-2.5)*a*.11,b*.55,0,a*.09,b*.82,c*.82,j%2?'#ad7652':'#397371','fabric');
    }else if(kind==='plant'){
      part(0,b*.16,0,a*.66,b*.32,c*.66,'#ba7450','paint');
      part(0,b*.59,0,a*.48,b*.82,c*.5,wood,'fabric');
      part(0,b*.58,0,a,b*.35,c,wood,'fabric');
    }else if(kind==='tv'||kind==='monitor'){
      part(0,b*.58,-c*.1,a,b*.84,c*.32,steel,'metal');
      part(0,b*.58,c*.08,a*.955,b*.77,c*.05,'#1d3340','glass',texture);
      part(0,b*.1,0,a*.14,b*.2,c*.25,steel,'metal');
      part(0,b*.025,0,a*.6,b*.05,c,steel,'metal');
    }else if(kind==='box'){
      part(0,b/2,0,a,b,c,wood,'paint',texture);
      part(0,b/2,0,a*.12,b+.003,c+.003,'#e1bd89','paint');
    }else if(['counter','checkout','sink','bathtub','toilet'].includes(kind)){
      part(0,b*.47,0,a*.96,b*.94,c*.94,wood,'wood',texture);
      part(0,b*.96,0,a,b*.08,c,'#e4d8c5','paint');
      if(['sink','bathtub','toilet'].includes(kind))part(0,b,0,a*.75,.003,c*.72,'#879d9c','metal');
      if(kind==='checkout')part(a*.23,b*.96,0,a*.3,b*.25,c*.38,'#263f42','metal');
    }else if(['dresser','nightstand','fridge','oven','washer','printer','radiator'].includes(kind)){
      part(0,b/2,0,a,b,c,wood,'metal',texture);
      const n=kind==='dresser'?4:kind==='radiator'?10:2;
      for(let i=0;i<n;i++){
        const y=b*(i+.5)/n;
        part(0,y,c*.5,a*.95,b*.91/n,.015,wood,'metal');
        part(0,y,c*.5+.01,a*.38,.026,.024,steel,'metal');
      }
      if(['oven','washer','printer'].includes(kind))part(0,b*.5,c*.5+.03,a*.7,b*.42,.03,'#1c3238','glass');
    }else if(['shelf','case','display','bookcase','cart','bin'].includes(kind)){
      if(kind==='bookcase'||kind==='display')part(0,b/2,-c*.48,a,b,.035,wood,'wood');
      if(kind==='case')part(0,b/2,c*.48,a,b,.018,'#80a1a0','glass');
      if(kind==='bin')for(const i of [-1,1]){
        part(i*a*.47,b/2,0,a*.06,b,c,wood,'paint');
        part(0,b*.45,i*c*.47,a,b*.9,c*.06,wood,'paint');
      }
      const levels=o.levels||(kind==='cart'?2:kind==='bin'?1:4);
      legs(b);
      for(let j=0;j<=levels;j++)
        part(0,.015+j*(b-.03)/levels,0,a,.03,c,o.color||'#75918e','metal',texture);
    }else if(['table','desk','bench','stool','workbench','chair'].includes(kind)){
      const H=kind==='chair'?b*.5:b;
      legs(H);part(0,H-.025,0,a,.05,c,wood,'wood',texture);
      if(kind==='chair')part(0,.75*b,-.44*c,a,b*.5,.12*c,wood,'wood',texture);
    }else if(['storage','wardrobe','locker','machine'].includes(kind)){
      part(0,b/2,0,a,b,c,wood,'wood',texture);
      if(!texture)for(const j of [-1,1]){
        part(j*a/4,b/2,c/2,a*.49,b*.985,.025,wood,'wood');
        part(j*.07,b/2,c/2+.03,.02,.22,.036,'#cfb37c','metal');
      }
    }else if(['sofa','bed','armchair'].includes(kind)){
      const fabric=o.color||'#5f8593';
      part(0,b*.25,0,a,b*.5,c,fabric,'fabric',texture);
      part(0,b*.7,-c*.395,a,b*.6,c*.21,fabric,'fabric',texture);
      if(kind!=='bed')for(const j of [-1,1])part(j*.445*a,b*.51,.06*c,.11*a,.5*b,c*.88,fabric,'fabric');
      else part(0,b*.63,c*.085,a*.985,.3*b,c*.82,'#e0dbca','fabric');
    }else part(0,b/2,0,a,b,c,o.color||'#8a9e9b','paint',texture);
  }
  function split(list){
    if(list.length===1)return list[0];
    const limits=(key,fn)=>[0,1,2].map(i=>list.reduce((v,o)=>fn(v,o[key][i]),list[0][key][i]));
    const lo=limits('lo',Math.min),hi=limits('hi',Math.max),size=add(hi,lo,-1);
    const axis=size.indexOf(Math.max(...size)),mid=list.length>>1;
    list.sort((a,b)=>a.p[axis]-b.p[axis]);
    return {lo,hi,left:split(list.slice(0,mid)),right:split(list.slice(mid))};
  }
  return {tree:split(boxes),lamp};
}
function hit(tree,p,d,limit=1e5){
  const inv=d.map(n=>1/(Math.abs(n)<1e-10?1e-10:n));
  let best=limit,obj,n;
  function visit(o){
    let near=-Infinity,far=best;
    for(let i=0;i<3;i++){
      const l=(o.lo[i]-p[i])*inv[i],h=(o.hi[i]-p[i])*inv[i];
      near=Math.max(near,Math.min(l,h));far=Math.min(far,Math.max(l,h));
      if(far<Math.max(.0001,near))return;
    }
    if(o.left){visit(o.left);visit(o.right);return;}
    const {si:s,co:c,half:r}=o;
    const x=p[0]-o.p[0],z=p[2]-o.p[2];
    const q=[x*c+z*s,p[1]-o.p[1],z*c-x*s],v=[d[0]*c+d[2]*s,d[1],d[2]*c-d[0]*s];
    let axis=0,exit=0;near=-Infinity;far=Infinity;
    for(let i=0;i<3;i++){
      const a=v[i]||1e-12,l=(-r[i]-q[i])/a,h=(r[i]-q[i])/a;
      if(Math.min(l,h)>near){near=Math.min(l,h);axis=i;}
      if(Math.max(l,h)<far){far=Math.max(l,h);exit=i;}
      if(near>far)return;
    }
    if(near<.0001){near=far;axis=exit;}
    if(near<.0001||near>=best)return;
    const sign=v[axis]>0?-1:1;
    n=axis===0?[sign*c,0,sign*s]:axis===1?[0,sign,0]:[-sign*s,0,sign*c];
    obj=o;best=near;
  }
  visit(tree);
  return obj&&{o:obj,n,pos:add(p,d,best),distance:best};
}
function paint(o,p,n){
  const {mat,color,texture,co,si,half:r}=o;
  const [x,y,z]=add(p,o.p,-1),u=x*co+z*si,v=z*co-x*si;
  if(texture){
    const U=Math.abs(n[0]*co+n[2]*si)>.5?v/r[2]:u/r[0],V=n[1]?v/r[2]:-y/r[1];
    const size=texture.length===3072?32:80;
    const px=t=>Math.max(0,Math.min(size-1,Math.floor((1+t)*size/2)));
    const k=3*(size*px(V)+px(U));
    return [texture.charCodeAt(k),texture.charCodeAt(k+1),texture.charCodeAt(k+2)];
  }
  const frac=a=>a-Math.floor(a);
  if(mat==='floor'){
    const row=Math.floor(v*4),length=u*.7+row*.43;
    const seam=frac(v*4)<.013||frac(length)<.002;
    const grain=Math.sin(v*385+3*Math.sin(u*3+row)+Math.sin(u*12+v*93));
    return tint(color,seam?.57:.95+.04*grain+.075*Math.sin(row*455+Math.floor(length)*89));
  }
  if(mat==='wood')return tint(color,.96+.055*Math.sin(u*260+3*Math.sin(y*5+u*14)+Math.sin(y*18+v*145)));
  if(mat==='fabric')return tint(color,.96+.04*Math.sin(u*520)*Math.cos(y*515));
  return color;
}
self.onmessage=({data:{room,eye,yaw,pitch,w,h,frame,zoom=1}})=>{
  const {tree,lamp}=build(room),rgba=new Uint8ClampedArray(w*h*4);
  const c=Math.cos(yaw),s=Math.sin(yaw),cp=Math.cos(pitch),sp=Math.sin(pitch);
  const forward=[s*cp,sp,-c*cp],right=[c,0,s],up=[-s*sp,cp,c*sp];
  const focal=Math.max(h*.7,w*.48)*zoom;
  function ray(p,d,bounce){
    const contact=hit(tree,p,d);
    if(!contact)return [174,202,220];
    const {o,n,pos}=contact;
    if(o.mat==='light')return [255,250,220];
    const base=paint(o,pos,n),start=add(pos,n,.0005),l=add(lamp,start,-1);
    const len=Math.sqrt(dot(l,l)),to=unit(l);
    const diffuse=Math.max(0,dot(n,to)),shine=o.mat==='metal'? .32:o.mat==='floor'?.095:o.mat==='glass'?.21:0;
    const block=diffuse>0&&hit(tree,start,to,len-.001);
    const shade=block&&block.o.mat!=='light';
    let power=.47+.12*n[1]+(shade?.06:.85)*diffuse/(1+.044*len*len);
    if(o.mat==='glass')power=1.12-.14*d[1];
    if(bounce&&w>240){
      const occ=hit(tree,start,n,.42);
      if(occ)power*=.76+.24*occ.distance/.42;
    }
    const spec=shade?0:Math.pow(Math.max(0,dot(n,unit(add(to,d,-1)))),32)*shine*220;
    const lit=base.map((v,i)=>v*power*(1.025-.025*i)+spec);
    if(!shine||!bounce)return lit;
    const reflected=ray(start,add(d,n,-2*dot(n,d)),false);
    const k=shine+.2*Math.pow(1+dot(d,n),4);
    return add(tint(lit,1-k),reflected,k);
  }
  for(let y=0;y<h;y++){
    const row=add(forward,up,(h/2-y-.5)/focal);
    for(let x=0;x<w;x++){
      const col=ray(eye,unit(add(row,right,(x+.5-w/2)/focal)),true);
      const i=4*(y*w+x);rgba[i]=col[0];rgba[i+1]=col[1];rgba[i+2]=col[2];rgba[i+3]=255;
    }
  }
  self.postMessage({w,h,frame,rgba},[rgba.buffer]);
};
