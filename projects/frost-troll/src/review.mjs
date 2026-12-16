// Visual review and hard interruption tests using the Workbench's actual renderer.
import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';
import {tab} from '../../../core/browser.mjs';
import {audit} from './metrics.mjs';

const project=path.resolve(import.meta.dirname,'..');
const wb=path.resolve(project,'../../workbench');
const {buildSync}=createRequire(path.join(wb,'package.json'))('esbuild');
const version=process.argv[2];
if(!/^[\w-]+$/.test(version||''))throw Error('Expected version');
const folder=path.join(project,'export',version);
const target=path.join(project,'qa',version,'review');
const files=Object.fromEntries(fs.readdirSync(folder).map(name=>[name,fs.readFileSync(path.join(folder,name),'base64')]));
const code=buildSync({
  entryPoints:[path.join(wb,'src/runtime.ts')],bundle:true,write:false,
  format:'iife',globalName:'wb',platform:'browser',minify:true
}).outputFiles[0].text;
const shots=JSON.parse(fs.readFileSync(path.join(project,'config/preview.json'))).shots;
async function inspect(files,shots){
  const files38=Object.fromEntries(Object.entries(files).map(([k,v])=>[k,Uint8Array.from(atob(v),c=>c.charCodeAt(0))]));
  const model=await wb.load38(files38);
  const canvas=document.createElement('canvas');
  const holder=document.createElement('div');
  holder.style='width:840px;height:690px';
  document.body.appendChild(holder);
  holder.appendChild(canvas);
  const view=new wb.Stage(canvas);
  view.set(model);
  const {actor}=model;
  function render(name,frame){
    view.pose(name,frame/30);
    view.draw({zoom:1,x:0,y:0},1,115,290);
    return view.app.renderer.extract.canvas();
  }
  const outputs={}, interruptions=[];
  const metrics=audit(view,actor,model);
  holder.style='width:1152px;height:1104px';
  view.pose('',0);
  view.draw({zoom:1,x:0,y:0},2,50,250);
  const setup=view.app.renderer.extract.canvas();
  outputs.setup=setup.toDataURL().split(',')[1];
  const thumb=document.createElement('canvas');
  thumb.width=192;thumb.height=184;
  const brush=thumb.getContext('2d');
  brush.imageSmoothingQuality='high';brush.drawImage(setup,0,0,192,184);
  brush.globalCompositeOperation='source-in';
  brush.fillStyle='#f3ffff';brush.fillRect(0,0,192,184);
  brush.globalCompositeOperation='destination-over';
  brush.fillStyle='#262439';brush.fillRect(0,0,192,184);
  outputs.silhouette=thumb.toDataURL().split(',')[1];
  holder.style='width:840px;height:690px';
  for(const [name,frames] of Object.entries(shots)){
    const sheet=document.createElement('canvas');
    const cols=frames.length===4?2:3;
    sheet.width=cols*448;
    sheet.height=Math.ceil(frames.length/cols)*411;
    const ctx=sheet.getContext('2d');
    ctx.imageSmoothingQuality='high';
    ctx.fillStyle='#1b1a2d';
    ctx.fillRect(0,0,sheet.width,sheet.height);
    frames.forEach((f,i)=>{
      const x=i%cols*448,y=Math.floor(i/cols)*411;
      ctx.fillStyle='#29283c';ctx.fillRect(x+1,y+1,446,409);
      ctx.drawImage(render(name,f),24,0,780,690,x+1,y+5,446,394.54);
      ctx.fillStyle='#737691';ctx.fillRect(x+12,y+368,424,1);
      ctx.font='bold 14px monospace';ctx.fillStyle='#d3ebfa';
      ctx.fillText(name.toUpperCase()+'  /  '+String(f).padStart(2,'0'),x+16,y+391);
    });
    outputs[name]=sheet.toDataURL().split(',')[1];
  }
  for(const frame of [12,23,24,28,35]){
    for(const clip of ['idle','walk','hit','death']){
      const {skeleton,state}=actor;
      state.clearTracks();skeleton.setToSetupPose();
      state.setAnimation(0,'attack',false);
      actor.update(frame/30);
      const active=()=>skeleton.slots.filter(s=>!s.data.attachmentName && s.getAttachment()).map(s=>s.data.name);
      const before=active();
      state.setAnimation(0,clip,clip==='idle'||clip==='walk');
      actor.update(1/30);
      const after=active();
      interruptions.push({frame,clip,before,after});
    }
  }
  view.destroy();
  return {outputs,interruptions,metrics};
}
await tab(async({run,messages})=>{
  await run(code+';true');
  await run('window.audit='+audit.toString());
  const {outputs,interruptions,metrics}=await run('('+inspect.toString()+')('+JSON.stringify(files)+','+JSON.stringify(shots)+')');
  fs.mkdirSync(target,{recursive:true});
  for(const [k,v] of Object.entries(outputs))fs.writeFileSync(path.join(target,k+'.png'),Buffer.from(v,'base64'));
  fs.writeFileSync(path.join(target,'interruptions.json'),JSON.stringify(interruptions,null,2));
  fs.writeFileSync(path.join(target,'metrics.json'),JSON.stringify(metrics,null,2));
  console.log({...metrics,feet:undefined});
  console.log(Object.keys(outputs),interruptions.length,'interruptions, residuals',interruptions.filter(i=>i.after.length).length);
  console.log(messages.slice(-3));
});
