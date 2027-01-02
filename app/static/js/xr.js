/* One anchored tabletop model, in the local reference space of this session. */
window.startModelViewer=async (button,visible)=>{
  if(!navigator.xr||!window.XRWebGLLayer)return;
  let mode;
  for(const kind of ['immersive-ar','immersive-vr']){
    if(await navigator.xr.isSessionSupported(kind).catch(()=>false)){mode=kind;break;}
  }
  if(!mode)return;
  button.hidden=false;
  button.onclick=async()=>{
    const rooms=visible();
    if(!rooms.length)return;
    let session,gl;
    button.disabled=true;
    try{
      session=await navigator.xr.requestSession(mode,{requiredFeatures:['local']});
      session.addEventListener('end',()=>{
        gl?.getExtension('WEBGL_lose_context')?.loseContext();button.disabled=false;
      },{once:true});
      gl=document.createElement('canvas').getContext('webgl',{alpha:true,xrCompatible:true});
      await gl.makeXRCompatible();
      const layer=new XRWebGLLayer(session,gl), ref=await session.requestReferenceSpace('local');
      session.updateRenderState({baseLayer:layer});
      const p=gl.createProgram();
      function shader(kind,source){
        const s=gl.createShader(kind);gl.shaderSource(s,source);gl.compileShader(s);
        if(!gl.getShaderParameter(s,gl.COMPILE_STATUS))throw Error(tr('Riprova.'));
        gl.attachShader(p,s);
      }
      shader(gl.VERTEX_SHADER,'attribute vec3 pos,color; varying vec3 tint; uniform mat4 projection,view,origin; void main(){tint=color;gl_Position=projection*view*origin*vec4(pos,1.);}');
      shader(gl.FRAGMENT_SHADER,'precision mediump float; varying vec3 tint; void main(){gl_FragColor=vec4(tint,1.);}');
      gl.linkProgram(p);
      if(!gl.getProgramParameter(p,gl.LINK_STATUS))throw Error(tr('Riprova.'));
      gl.useProgram(p);
      const lines=[];
      const min=k=>Math.min(...rooms.map(r=>r[k]));
      const x0=min('x'),y0=min('elevation'),z0=min('z');
      const w=Math.max(...rooms.map(r=>r.x+r.width))-x0;
      const d=Math.max(...rooms.map(r=>r.z+r.depth))-z0;
      const h=Math.max(...rooms.map(r=>r.elevation+r.height))-y0;
      const scale=.8/Math.max(w,h,d);
      function box(x,y,z,a,b,c,color,yaw=0){
        const cs=Math.cos(yaw),sn=Math.sin(yaw);
        const point=i=>lines.push((x+a/2+((i&1)-.5)*a*cs-(((i>>2)&1)-.5)*c*sn-x0-w/2)*scale,(y+((i>>1)&1)*b-y0-h/2)*scale-.16,
            (z+c/2+((i&1)-.5)*a*sn+(((i>>2)&1)-.5)*c*cs-z0-d/2)*scale-1.1,...color);
        for(let i=0;i<8;i++)for(const bit of [1,2,4])if(!(i&bit)){point(i);point(i|bit);}
      }
      for(const r of rooms){
        box(r.x,r.elevation,r.z,r.width,r.height,r.depth,[.15,.95,.77]);
        for(const s of r.shelves)box(r.x+s.x,r.elevation+(s.y||0),r.z+s.z,s.width,s.height,s.depth,[1,.68,.22],s.yaw||0);
        for(const o of r.objects||[])box(r.x+o.x-o.width/2,r.elevation+o.y,r.z+o.z-o.depth/2,
          o.width,o.height,o.depth,o.kind==='window'?[.4,.85,1]:[1,.76,.53],o.yaw);
        const marker=.014/scale;
        for(const a of r.anchors)box(r.x+a.x-marker/2,r.elevation+a.y-marker/2,r.z+a.z-marker/2,
          marker,marker,marker,window.spatial.hit(a.uid)?[1,.12,.1]:[.95,1,1]);
      }
      gl.bindBuffer(gl.ARRAY_BUFFER,gl.createBuffer());
      gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(lines),gl.STATIC_DRAW);
      for(const [name,offset] of [['pos',0],['color',12]]){
        const i=gl.getAttribLocation(p,name);
        gl.enableVertexAttribArray(i);gl.vertexAttribPointer(i,3,gl.FLOAT,false,24,offset);
      }
      const matrix=(key,value)=>gl.uniformMatrix4fv(gl.getUniformLocation(p,key),false,value);
      let anchored=false;
      function frame(time,xr){
        session.requestAnimationFrame(frame);
        const pose=xr.getViewerPose(ref);if(!pose)return;
        if(!anchored){matrix('origin',pose.transform.matrix);anchored=true;}
        gl.bindFramebuffer(gl.FRAMEBUFFER,layer.framebuffer);
        gl.clearColor(0,0,0,mode==='immersive-ar'?0:1);
        gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
        for(const eye of pose.views){
          const v=layer.getViewport(eye);gl.viewport(v.x,v.y,v.width,v.height);
          matrix('projection',eye.projectionMatrix);matrix('view',eye.transform.inverse.matrix);
          gl.drawArrays(gl.LINES,0,lines.length/6);
        }
      }
      session.requestAnimationFrame(frame);
    }catch{
      if(session)await session.end().catch(()=>{});
      button.disabled=false;window.spatial.status(tr('Riprova.'));
    }
  };
};
