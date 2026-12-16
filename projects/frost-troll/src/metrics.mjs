// Called inside Chrome. Pixels are taken from the packed sheet after load38.
export function audit(view,actor,model){
  const sk=actor.skeleton;
  const img=Array.from(model.textures.values())[0].resource.source;
  const layer=document.createElement('canvas');
  layer.width=img.width;layer.height=img.height;
  const ctx=layer.getContext('2d');
  ctx.drawImage(img,0,0);
  const contours=new Map();
  function contour(key,r){
    if(contours.has(key))return contours.get(key);
    const w=r.width,h=r.height;
    const rgba=ctx.getImageData(r.x,r.y,w,h).data;
    const hull=[];
    // Row endpoints suffice for any extrema of a rigid affine transform.
    for(let y=0;y<h;y++){
      let first=w,last=-1;
      for(let x=0;x<w;x++){
        if(rgba[(y*w+x)*4+3]<128)continue;
        first=Math.min(first,x);last=x;
      }
      if(last>=0)hull.push([first/w,y/h],[(last+1)/w,y/h],[first/w,(y+1)/h],[(last+1)/w,(y+1)/h]);
    }
    if(!hull.length)throw Error('Empty contour '+key);
    contours.set(key,hull);
    return hull;
  }
  const clips={};
  let setup;
  const contact=[];
  const feet={n:[],f:[]};
  const round=n=>Math.round(n*1e5)/1e5;
  for(const [name,seconds] of [['',0],...sk.data.animations.map(a=>[a.name,a.duration])]){
    const frames=Math.round(seconds*60);
    let ik=0,flips=0,area=Infinity,worst={y:1e9},start=null,loopDelta=0;
    for(let i=0;i<=frames;i++){
      const frame=i/2;
      view.pose(name,i/60);
      const matrices=sk.bones.flatMap(b=>{
        const {a,b:by,c,d,tx,ty}=b.matrix;
        return [a,by,c,d,tx,ty];
      });
      if(!matrices.every(Number.isFinite))throw Error('Nonfinite bones');
      if(!start)start=matrices;
      if(i===frames)loopDelta=Math.max(...matrices.map((n,k)=>Math.abs(n-start[k])));
      let left=1e6,right=-1e6,bottom=1e6,top=-1e6;
      for(const slot of sk.slots){
        const m=slot.getAttachment();
        if(!m)continue;
        const pts=new Array(m.worldVerticesLength||8).fill(0);
        if(m.worldVerticesLength){
          m.computeWorldVertices(slot,0,pts.length,pts,0,2);
          for(let j=0;j<m.triangles.length;j+=3){
            const a=2*m.triangles[j],b=2*m.triangles[j+1],c=2*m.triangles[j+2];
            const twice=(pts[b]-pts[a])*(pts[c+1]-pts[a+1])-(pts[c]-pts[a])*(pts[b+1]-pts[a+1]);
            if(twice>=0)flips++;
            area=Math.min(area,-twice/2);
          }
        }else{
          m.updateOffset();
          m.computeWorldVertices(slot.bone,pts,0,2);
          const id=slot.data.name;
          if(slot.data.attachmentName && (!name || /^(foot|calf|fist|head|beard|jaw|forearm|girdle)/.test(id))){
            const edge=contour(m.name,m.region);
            const [x0,y0,x1,y1,x2,y2]=pts;
            let lowest=1e6;
            for(const [u,v] of edge){
              const y=-(y1+(y2-y1)*u+(y0-y1)*v);
              lowest=Math.min(lowest,y);
              if(!name){
                const x=x1+(x2-x1)*u+(x0-x1)*v;
                left=Math.min(left,x);right=Math.max(right,x);
                bottom=Math.min(bottom,y);top=Math.max(top,y);
              }
            }
            if(lowest<worst.y)worst={slot:id,frame,y:round(lowest)};
            if(name==='attack' && id==='fist_n' && frame>=22 && frame<=33){
              contact.push({frame,edgeY:round(lowest),wristX:round(slot.bone.worldX),
                ice:!!sk.findSlot('ice').getAttachment()});
            }
          }
        }
        if(!pts.every(Number.isFinite))throw Error('Nonfinite vertices '+name+' '+frame);
      }
      if(!name)setup={left:round(left),right:round(right),bottom:round(bottom),top:round(top),height:round(top-bottom)};
      for(const side of ['n','f']){
        const leg=sk.findBone('shin_'+side),toe=sk.findBone('foot_'+side);
        const end=leg.matrix;
        ik=Math.max(ik,Math.hypot(leg.worldX+end.a*leg.data.length-toe.worldX,
                                 leg.worldY+end.b*leg.data.length-toe.worldY));
        if(name==='walk'){
          const t=(frame+(side==='f'?24:0))%48;
          const mat=toe.matrix;
          if(t<=27){
            // x positions of both heel and toe after translating the character.
            const base=side==='n'?-29:32;
            const error=[-27,72].map(px=>Math.hypot(
              toe.worldX+mat.a*px-mat.c*28+t*140/30-(base+63+px),
              -(toe.worldY+mat.b*px-mat.d*28)-(side==='n'?0:6)));
            feet[side].push({frame,localPhase:t,x:round(toe.worldX),y:round(-toe.worldY),
              residual:round(Math.max(...error))});
          }
        }
      }
    }
    clips[name||'setup']={samples:frames+1,maxIK:ik,flips,minArea:round(area),lowestRigidEdge:worst,
      firstLastMatrixDelta:round(loopDelta)};
  }
  return {setup,clips,contact,supportError:Math.max(...Object.values(feet).flat().map(f=>f.residual)),feet};
}
