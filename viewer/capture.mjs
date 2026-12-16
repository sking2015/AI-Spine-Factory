// Headless capture of the generated Creator project or its local editor preview.
import fs from 'node:fs';
import path from 'node:path';
import http from 'node:http';
import {once} from 'node:events';
import {execFileSync} from 'node:child_process';
import {isDeepStrictEqual} from 'node:util';
import {tab,sleep} from '../core/browser.mjs';

const mode = process.argv[2] ?? 'sample';
if (!['play','sample','video'].includes(mode)) throw Error('Use play, sample or video [clip]');
const build = path.resolve(import.meta.dirname,'../build');
const dir = path.join(build,'Creator/build/web-desktop');
const config = JSON.parse(fs.readFileSync(path.join(build,'playback.json')));
const {width,height,fps,clips,loops} = config;
const selected = process.argv[3] ? [process.argv[3]] : clips;
if (!selected.every(n=>clips.includes(n))) throw Error('Unknown clip');
const out = path.join(build,'capture');
fs.mkdirSync(out,{recursive:true});
const types={'.html':'text/html','.js':'application/javascript','.css':'text/css','.json':'application/json','.wasm':'application/wasm','.png':'image/png'};
const server=http.createServer((req,res)=>{
 const url=new URL(req.url,'http://localhost');
 const file=path.resolve(dir,'.'+(url.pathname==='/'?'/index.html':decodeURIComponent(url.pathname)));
 if(!file.startsWith(dir+path.sep)||!fs.existsSync(file)||!fs.statSync(file).isFile()){
   res.writeHead(404);res.end();return;
 }
 res.setHeader('Content-Type',types[path.extname(file)]||'application/octet-stream');
 if(file===path.join(dir,'style.css')){
    res.end(fs.readFileSync(file,'utf8')+`\n.header,.footer{display:none} #GameDiv{width:${width}px!important;height:${height}px!important;border:0;border-radius:0;box-shadow:none}body{overflow:hidden}`);return;
 }
 fs.createReadStream(file).pipe(res);
});

async function targetURL() {
  let url;
  if (process.env.CREATOR_PREVIEW) {
    url = new URL(process.env.CREATOR_PREVIEW);
    if (!['127.0.0.1','localhost','[::1]'].includes(url.hostname) || !['http:','https:'].includes(url.protocol))
      throw Error('Use a loopback Creator preview URL');
  } else {
    if (!fs.existsSync(path.join(dir,'index.html'))) throw Error('Build the viewer with --build first');
    server.listen(0,'127.0.0.1');
    await once(server,'listening');
    url = new URL('http://127.0.0.1:'+server.address().port);
  }
  url.searchParams.set('capture','1');
  return url.href;
}

// Evaluated inside the player, after drawing. No slot or bone names are embedded.
function probe() {
  const {actor:s,config}=window.lab;
  const track=s.getCurrent(0);
  const errors=config.ik.map(([end,target])=>{
    const l=s.findBone(end),p=s.findBone(target);
    return Math.hypot(l.worldX+l.a*l.data.length-p.worldX,l.worldY+l.c*l.data.length-p.worldY);
  });
  const meshes={};
  for (const name of config.meshes) {
    const slot=s.findSlot(name),m=slot.getAttachment();
    if (!m?.worldVerticesLength) continue;
    const v=new Array(m.worldVerticesLength).fill(0);
    m.computeWorldVertices(slot,0,v.length,v,0,2);
    if (!v.every(Number.isFinite)) throw Error('Invalid mesh '+name);
    meshes[name]=v.length/2;
  }
  const active=config.slots.filter(n=>!!s.findSlot(n).getAttachment());
  return {name:track.animation.name,time:track.trackTime,loop:track.loop,active,meshes,
          ik:Math.max(0,...errors)};
}

function checkEvents(name,history) {
  const expected=config.events[name];
  const actual=history.filter(e=>e[0]==='event');
  if (expected.length!==actual.length || expected.some(([event,t,value],i)=>{
    const [,clip,id,time,int]=actual[i];
    return name!==clip || id!==event || Math.abs(t-time)>1e-5 || value!==int;
  })) throw Error('Unexpected events in '+name+': '+JSON.stringify(actual));
}

async function capture({run,send,messages}) {
  const report={};
  let frames=0;
  const video=mode==='video';
  const live=mode==='play';
  const frameDir=path.join(out,'frames');
  if (video) fs.mkdirSync(frameDir,{recursive:true});
  async function shot(file,format='png') {
    const options={format,fromSurface:true};
    if (format==='jpeg') options.quality=97;
    const {data}=await send('Page.captureScreenshot',options);
    fs.writeFileSync(file,Buffer.from(data,'base64'));
  }
  async function sample(name) {
    const p=await run('('+probe.toString()+')()');
    if (p.name!==name || !!p.loop!==loops.includes(name)) throw Error('Wrong track or loop: '+name);
    if (!Number.isFinite(p.ik) || (config.ikTolerance!=null && p.ik>config.ikTolerance))
      throw Error('IK error in '+name+': '+p.ik);
    return p;
  }
  try {
    await send('Emulation.setDeviceMetricsOverride',{width,height,deviceScaleFactor:1,mobile:false});
    await send('Page.navigate',{url:await targetURL()});
    let ready=false;
    for (let i=0;i<200;i++) {
      await sleep(150);
      if (await run('!!window.lab')) {ready=true;break;}
      if (messages.some(x=>x.startsWith('exception'))) break;
    }
    if (!ready) throw Error('Lab not ready, check build/capture/console.log');
    if (process.env.CREATOR_PREVIEW) {
      await run(`(async()=>{
        const st=document.createElement('style');
        st.innerHTML='.toolbar{display:none!important} #content{position:fixed!important;inset:0!important;width:${width}px!important;height:${height}px!important;margin:0!important}';
        document.head.appendChild(st);window.dispatchEvent(new Event('resize'));
        const cc=await System.import('cc');cc.screen.windowSize=new cc.Size(${width},${height});
      })()`);
    }
    await sleep(400);
    if (!isDeepStrictEqual(await run('lab.config'),config) || await run('lab.actor.isAnimationCached()'))
      throw Error('Expected the current real-time preview. Rebuild after changing assets or profile.');
    const centers=await run('lab.centers');
    if (!live) await run('lab.actor.paused=true');
    for (const name of selected) {
      await run('lab.history.length=0');
      const samples=[];
      if (live) {
        const [x,y]=centers[clips.indexOf(name)];
        for (const type of ['mousePressed','mouseReleased'])
          await send('Input.dispatchMouseEvent',{type,x,y,button:'left',clickCount:1});
        const duration=await run('lab.actor.getCurrent(0).animation.duration');
        const deadline=Date.now()+duration*2000+4000;
        while (!await run("lab.history.some(e=>e[0]==='complete')")) {
          if (Date.now()>deadline) throw Error('No complete callback in '+name);
          await sleep(30);
        }
        samples.push(await sample(name));
      } else {
        const duration=await run('lab.play('+JSON.stringify(name)+')');
        const count=Math.ceil(duration*fps-1e-4);
        const shots=config.shots[name]??[Math.floor(count/2)];
        for (let i=0;i<=count+1;i++) {
          await run('lab.step('+(i===0?0:1/fps)+')');
          samples.push(await sample(name));
          if (video && i<count) {
            await shot(path.join(frameDir,String(frames++).padStart(5,'0')+'.jpg'),'jpeg');
          } else if (!video && shots.includes(i)) {
            const stem=name.replace(/[^a-zA-Z0-9_-]/g,'_');
            await shot(path.join(out,clips.indexOf(name)+'-'+stem+'-'+i+'.png'));
          }
          if (i>=count && await run("lab.history.some(e=>e[0]==='complete')")) break;
        }
      }
      const history=await run('lab.history');
      const completions=history.filter(e=>e[0]==='complete');
      if (completions.length!==1 || completions[0][1]!==name || !!completions[0][2]!==loops.includes(name))
        throw Error('Unexpected completion: '+JSON.stringify(history));
      checkEvents(name,history);
      report[name]={samples,history};
      console.log(name,samples.length,'samples,',history.length-1,'events');
    }
    fs.writeFileSync(path.join(out,mode+'.json'),JSON.stringify(report,null,2));
    if (video) {
      execFileSync(process.env.FFMPEG||'ffmpeg',['-nostdin','-y','-v','error','-framerate',String(fps),
        '-start_number','0','-i',path.join(frameDir,'%05d.jpg'),'-frames:v',String(frames),
        '-vf','scale=in_range=full:out_range=limited,format=yuv420p','-an','-c:v','libx264',
        '-preset','medium','-crf','15','-movflags','+faststart',path.join(out,'preview.mp4')],{windowsHide:true});
    }
  } finally {
    fs.writeFileSync(path.join(out,'console.log'),messages.join('\n'));
  }
}
try {
  await tab(capture);
} finally {
  if (server.listening) server.close();
}
