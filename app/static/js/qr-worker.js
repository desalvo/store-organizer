/* Offline fallback for browsers without BarcodeDetector. No pixels leave the device. */
importScripts('../vendor/jsqr/jsQR.js');
onmessage = event => {
  const {data,width,height}=event.data;
  const found=[];
  for(let n=0;n<6;n++) {
    let qr=jsQR(data,width,height,{inversionAttempts:'dontInvert'});
    let ox=0,oy=0;
    // Several finders on a line can be mistaken for one large symbol.
    if(!qr && n<3){
      const w=Math.ceil(width*.6),h=Math.ceil(height*.6);
      for(const [x,y,a,b] of [[0,0,w,height],[width-w,0,w,height],[0,0,width,h],[0,height-h,width,h]]){
        const crop=new Uint8ClampedArray(4*a*b);
        for(let i=0;i<b;i++){
          const start=4*((i+y)*width+x);
          crop.set(data.subarray(start,start+4*a),4*a*i);
        }
        qr=jsQR(crop,a,b,{inversionAttempts:'dontInvert'});
        if(qr){ox=x;oy=y;break;}
      }
    }
    if(!qr) break;
    const c=qr.location;
    const points=[c.topLeftCorner,c.topRightCorner,c.bottomLeftCorner,c.bottomRightCorner];
    const xs=points.map(p=>p.x+ox), ys=points.map(p=>p.y+oy);
    const left=Math.max(0,Math.floor(Math.min(...xs))), top=Math.max(0,Math.floor(Math.min(...ys)));
    const right=Math.min(width,Math.ceil(Math.max(...xs))), bottom=Math.min(height,Math.ceil(Math.max(...ys)));
    found.push({code:qr.data,x:(left+right)/(2*width),y:(top+bottom)/(2*height)});
    for(let i=top;i<bottom;i++) data.fill(255,4*(width*i+left),4*(width*i+right));
  }
  postMessage(found);
};
