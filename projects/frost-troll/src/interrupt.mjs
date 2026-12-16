// Creator-specific checks without Lab.play's reset between attack and the next clip.
import fs from 'node:fs';
import path from 'node:path';
import {once} from 'node:events';
import http from 'node:http';
import {createHash} from 'node:crypto';
import {tab,sleep} from '../../../core/browser.mjs';

const v=process.argv[2];
if(!/^[\w-]+$/.test(v||''))throw Error('Expected version');
const project=path.resolve(import.meta.dirname,'..');
const dest=path.join(project,'qa',v,'creator');
const build=path.join(project,'build',v,'build/Creator');
const root=path.join(build,'build/web-desktop');
const meta=JSON.parse(fs.readFileSync(path.join(dest,'run.json')));
for(const name of ['frost-troll.json','frost-troll.atlas','frost-troll.png']){
  const read=file=>createHash('sha256').update(fs.readFileSync(file)).digest('hex');
  if(read(path.join(build,'assets/resources',name))!==meta.inputs[name]||
     read(path.join(project,'export',v,name))!==meta.inputs[name])throw Error('Stale build');
}
const mime={'.html':'text/html','.wasm':'application/wasm','.js':'application/javascript',
  '.json':'application/json','.png':'image/png','.css':'text/css'};
const server=http.createServer((req,res)=>{
  const pathname=new URL(req.url,'http://127.0.0.1').pathname;
  const full=path.resolve(root,'.'+(pathname==='/'?'/index.html':decodeURIComponent(pathname)));
  if(!full.startsWith(root+path.sep)||!fs.statSync(full,{throwIfNoEntry:false})?.isFile()){
    res.writeHead(404).end();return;
  }
  res.setHeader('Content-Type',mime[path.extname(full)]||'application/octet-stream');
  fs.createReadStream(full).pipe(res);
});
async function probe(){
  const {actor,step,config,history}=lab;
  const active=()=>config.slots.filter(s=>actor.findSlot(s).getAttachment()!=null);
  const records=[];
  actor.paused=true;
  for(const mix of [0,.1]){
    for(const clip of ['idle','walk','hit','death']){
      actor.setMix('attack',clip,mix);
      for(const cut of [12,23,24,28,35]){
        lab.play('attack');
        history.length=0;
        await step(0);
        await step(cut/30);
        const before=active();
        actor.setAnimation(0,clip,config.loops.includes(clip));
        await step(1/30);
        const after=active();
        await step(.16);
        const settled=active();
        const events=history.filter(row=>row[0]==='event').map(row=>row.slice(1));
        records.push({mix,clip,cut,before,after,settled,events,current:actor.getCurrent(0).animation.name});
      }
    }
  }
  return records;
}
server.listen(0,'127.0.0.1');
await once(server,'listening');
try{
  await tab(async({send,run})=>{
    await send('Page.navigate',{url:'http://127.0.0.1:'+server.address().port+'/?capture=1'});
    for(let i=0;i<200&&!await run('!!window.lab');i++)await sleep(150);
    if(!await run('!!window.lab && !lab.actor.isAnimationCached()'))throw Error('Player unavailable');
    const tests=await run('('+probe.toString()+')()');
    const fails=tests.filter(r=>r.current!==r.clip||r.settled.length||
      r.events.length!==Number(r.cut>=24)||r.events.some(e=>e[1]!=='attack_hit'||e[3]!==1));
    const report={total:tests.length,transient:tests.filter(r=>r.after.length).length,failures:fails.length,tests};
    const file=path.join(dest,'interruptions.json');
    fs.writeFileSync(file,JSON.stringify(report,null,2),{flag:'wx'});
    console.log(report.total,'cuts, residual at first update',report.transient,'failed',fails.length);
    if(fails.length)process.exitCode=1;
  });
}finally{
  server.close();
}
