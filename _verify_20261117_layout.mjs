// 真机验收：矮屏(≤660px) runlog 伸展、输入框在底部；长日志仍自滚不挤出视口。
// 用法：node _verify_20261117_layout.mjs <token>
import { spawn } from 'node:child_process';
import { setTimeout as sleep } from 'node:timers/promises';
import fs from 'node:fs';
import path from 'node:path';
const TOKEN=process.argv[2]||'',PORT=9347;
const EDGE='C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe';
const ROOT='D:\\Meta-DGTF-道生三阶模型',USER_DIR=path.join(ROOT,'dgtf_memory','_edge_verify_layout');
const OUT=path.join(ROOT,'docs','ui_verify_20261117');fs.mkdirSync(OUT,{recursive:true});
const URL='https://127.0.0.1:8765/?t='+TOKEN;
const edge=spawn(EDGE,['--headless=new','--disable-gpu','--ignore-certificate-errors','--no-first-run',
 '--no-default-browser-check','--user-data-dir='+USER_DIR,'--remote-debugging-port='+PORT,'about:blank'],{stdio:'ignore'});
let wsUrl=null;for(let i=0;i<40;i++){await sleep(300);try{const l=await(await fetch(`http://127.0.0.1:${PORT}/json/list`)).json();const p=l.find(t=>t.type==='page');if(p&&p.webSocketDebuggerUrl){wsUrl=p.webSocketDebuggerUrl;break;}}catch(_){}}
if(!wsUrl){console.log(JSON.stringify({ok:false,error:'no_ws'}));edge.kill();process.exit(1);}
const ws=new WebSocket(wsUrl);let id=0;const pending=new Map();
ws.addEventListener('message',e=>{const m=JSON.parse(e.data);if(m.id&&pending.has(m.id)){pending.get(m.id)(m);pending.delete(m.id);}});
const send=(method,params={})=>new Promise(r=>{const k=++id;pending.set(k,r);ws.send(JSON.stringify({id:k,method,params}));});
await new Promise(r=>ws.addEventListener('open',r));
async function ev(e){const r=await send('Runtime.evaluate',{expression:e,returnByValue:true,awaitPromise:true});if(r.result&&r.result.exceptionDetails)return{__err:r.result.exceptionDetails.text};return r.result&&r.result.result?r.result.result.value:null;}
async function shot(n){const r=await send('Page.captureScreenshot',{format:'jpeg',quality:62,captureBeyondViewport:false});const d=r&&r.result&&r.result.data;if(!d)return null;const p=path.join(OUT,n);fs.writeFileSync(p,Buffer.from(d,'base64'));return p;}
const measure=`(() => {
  const o={};['main.stage','#runlog','#runlog-body','.composer'].forEach(s=>{
    const e=document.querySelector(s);if(!e){o[s]=null;return;}
    const r=e.getBoundingClientRect(),c=getComputedStyle(e);
    o[s]={y:Math.round(r.y),h:Math.round(r.height),bottom:Math.round(r.bottom),flex:c.flex,maxH:c.maxHeight,overflowY:c.overflowY,scrollH:e.scrollHeight,clientH:e.clientHeight};
  });
  o.mq660=matchMedia('(max-height:660px)').matches;o.vh=innerHeight;
  return JSON.stringify(o);
})()`;
const setup=`(lines) => {
  document.body.classList.remove('stage-empty');
  document.body.classList.add('stage-run');
  const rl=document.getElementById('runlog'); if(rl) rl.classList.remove('hidden','fading');
  const body=document.getElementById('runlog-body');
  if(body) body.innerHTML = lines>1 ? Array.from({length:lines},(_,i)=>
      '<div class="rl-line"><span class="rl-txt">第'+(i+1)+'行日志</span></div>').join('')
    : '<div class="rl-lane"><div class="rl-line"><span class="rl-txt">等待该层开始输出…</span></div></div>';
  const b=document.getElementById('rl-badge'); if(b){b.className='badge queued';b.textContent='排队';}
  return true;
}`;
const R={ok:true,checks:[],shots:[]};
const add=(n,p,d)=>R.checks.push({name:n,pass:p,detail:d});
await send('Page.enable');await send('Runtime.enable');
await send('Page.navigate',{url:URL});await sleep(3000);

// ── 矮屏 600px：用户截图同款 ──
await send('Emulation.setDeviceMetricsOverride',{width:1118,height:600,deviceScaleFactor:1,mobile:false});
await sleep(400);
await ev(`(${setup})(1)`); await sleep(400);
const short=JSON.parse(await ev(measure));
R.shots.push(await shot('07-short-after-fix.png'));
add('矮屏 media query 确实生效',short.mq660===true,'vh='+short.vh);
add('矮屏日志容器恢复 flex 伸展',short['#runlog'].flex.startsWith('1 1'),short['#runlog'].flex);
add('矮屏 runlog 撑到接近视口（>340px）',short['#runlog'].h>340,'h='+short['#runlog'].h);
add('矮屏输入框落在底部（bottom ≥ vh-40）',short['.composer'].bottom>=short.vh-40,
  'composer '+short['.composer'].y+'~'+short['.composer'].bottom+' / vh '+short.vh);
add('矮屏底部空白 < 60px',short.vh-short['.composer'].bottom<60,
  '空白='+(short.vh-short['.composer'].bottom)+'px');

// 长日志：仍自滚、输入框不被挤出
await ev(`(${setup})(120)`); await sleep(500);
const long=JSON.parse(await ev(measure));
const bodyLong=long['#runlog-body'];
add('矮屏长日志在正文区自滚（scrollH > clientH）',bodyLong.scrollH>bodyLong.clientH,
  'scroll='+bodyLong.scrollH+' client='+bodyLong.clientH);
add('矮屏长日志时输入框仍在视口内',long['.composer'].bottom<=long.vh,
  'composer.bottom='+long['.composer'].bottom+' vh='+long.vh);

// ── 正常屏 900px：行为不变 ──
await send('Emulation.setDeviceMetricsOverride',{width:1500,height:900,deviceScaleFactor:1,mobile:false});
await sleep(400);
await ev(`(${setup})(1)`); await sleep(400);
const tall=JSON.parse(await ev(measure));
add('正常屏不触发矮屏 media query',tall.mq660===false,'vh='+tall.vh);
add('正常屏输入框仍在底部',tall['.composer'].bottom>=tall.vh-40,
  'composer '+tall['.composer'].y+'~'+tall['.composer'].bottom+' / vh '+tall.vh);
R.shots.push(await shot('08-tall-after-fix.png'));

R.ok=R.checks.every(c=>c.pass);R.summary=R.checks.filter(c=>c.pass).length+'/'+R.checks.length;
console.log(JSON.stringify(R,null,2));ws.close();edge.kill();process.exit(0);
