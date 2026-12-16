// A local, ephemeral, headless tab for SVG rasterization & WebGL capture.
import {spawn} from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import {once} from 'node:events';
export const sleep=ms=>new Promise(r=>setTimeout(r,ms));
function chrome() {
 if (process.env.CHROME) return process.env.CHROME;
 const guesses = ['/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'];
 for (const root of [process.env.ProgramFiles,process.env['ProgramFiles(x86)'],process.env.LOCALAPPDATA].filter(Boolean))
   guesses.push(path.join(root,'Google/Chrome/Application/chrome.exe'),path.join(root,'Microsoft/Edge/Application/msedge.exe'));
 for (const root of process.env.PATH.split(path.delimiter))
   for (const name of ['google-chrome','chromium','chromium-browser','chrome.exe']) guesses.push(path.join(root,name));
 const found = guesses.find(file=>fs.existsSync(file));
 if (!found) throw Error('Set CHROME to the browser executable');
 return found;
}
export async function tab(job) {
 const exe=chrome(), base=path.resolve(os.tmpdir()), profile=fs.mkdtempSync(path.join(base,'tab-'));
 const browser=spawn(exe,
  ['--headless=new','--no-first-run','--no-default-browser-check','--disable-background-networking',
   '--disable-sync','--disable-extensions','--disable-breakpad','--enable-unsafe-swiftshader',
   '--use-angle=swiftshader','--disable-renderer-backgrounding','--disable-background-timer-throttling',
   '--remote-debugging-port=0','--user-data-dir='+profile,'about:blank'],{windowsHide:true,stdio:['ignore','ignore','pipe']});
 let log='',ws,send;
 browser.on('error',err=>{log+=err.message});
 browser.stderr.on('data',s=>log+=s);
 try{
  for(let i=0;i<150&&!log.includes('DevTools listening');i++){if(browser.exitCode!==null)break;await sleep(100)}
  const port=log.match(/DevTools listening on ws:\/\/127.0.0.1:(\d+)/)?.[1];
  if(!port)throw Error('No browser: '+log);
  const pages=await fetch('http://127.0.0.1:'+port+'/json/list').then(r=>r.json());
  ws=new WebSocket(pages.find(p=>p.type==='page').webSocketDebuggerUrl);
  await once(ws,'open');
  let n=0, pending=new Map(),messages=[];
  ws.onmessage=({data})=>{
   let {id,result,error,method,params}=JSON.parse(data);
   if(id&&pending.has(id)){let [ok,fail]=pending.get(id);pending.delete(id);if(error)fail(Error(JSON.stringify(error)));else ok(result)}
   if(method==='Runtime.consoleAPICalled')messages.push(params.type+' '+params.args.map(a=>a.value??a.description).join(' '));
   if(method==='Runtime.exceptionThrown')messages.push('exception '+JSON.stringify(params.exceptionDetails));
  };
  send=(method,params={})=>new Promise((ok,fail)=>{pending.set(++n,[ok,fail]);ws.send(JSON.stringify({id:n,method,params}));});
  const run=async expression=>{let r=await send('Runtime.evaluate',{expression,awaitPromise:true,returnByValue:true});
   if(r.exceptionDetails)throw Error(JSON.stringify(r.exceptionDetails));return r.result.value};
  await send('Runtime.enable');await send('Page.enable');await job({send,run,messages});
 } finally {
  if(ws?.readyState===1)ws.send(JSON.stringify({id:999999,method:'Browser.close'}));
  if(browser.exitCode===null)await Promise.race([once(browser,'exit'),sleep(2200)]);
  if(browser.exitCode===null)browser.kill();
  ws?.close();
  if(path.dirname(profile)===base && /^tab-[\w-]{6}$/.test(path.basename(profile))) {
    try{fs.rmSync(profile,{recursive:true,force:true,maxRetries:3})}catch{}
  }
 }
}
if(process.argv[2]==='raster') await tab(async({run})=>{
 for (let name of JSON.parse(fs.readFileSync(0,'utf8'))){
  const svg=fs.readFileSync(name+'.svg').toString('base64');
  const png=await run('(async()=>{let i=new Image();i.src="data:image/svg+xml;base64,'+svg+'";await i.decode();let c=document.createElement("canvas");c.width=i.width;c.height=i.height;c.getContext("2d").drawImage(i,0,0);return c.toDataURL().split(",")[1]})()');
  fs.writeFileSync(name+'.png',Buffer.from(png,'base64'));
 }
});
