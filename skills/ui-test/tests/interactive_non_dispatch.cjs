'use strict';
const {feedbackHandle}=require('./feedback_handle.cjs');
// Synthetic page, MCP calls and passive events. No browser or network.
const {EventEmitter}=require('node:events');
const fs=require('node:fs');
const {join}=require('node:path');
const {runInteractive}=require('../scripts/interactive.cjs');
const {png}=require('../../explore-chrome/tests/page_sample.cjs');

const output=process.argv[2];
const handoff=JSON.parse(fs.readFileSync(join(output,'interactive-reservation.json'),'utf8'));
const page=new EventEmitter(), url='https://example.invalid/', identity={url,timeOrigin:1};
const frame={page:()=>page,evaluate:()=>({width:120,height:120,origin:1})};
const session={send:()=>({targetInfo:{type:'page',targetId:'A',url}}),detach(){}};
Object.assign(page,{frames:()=>[],mainFrame:()=>frame,isClosed:()=>false,url:()=>url,
  context:()=>({newCDPSession:()=>session}),evaluate:()=>identity,screenshot:()=>png});
const locator={page:()=>page,count:()=>1,isVisible:()=>true,innerText:()=>'Ready'};
let snapshots=0, calls=0, clicks=0;
const pending=[];
const flash=process.argv[3]==='flash';
const delayed=process.argv[3]==='delayed' || flash;
let send;
if (delayed) {
  page.frames=()=>[frame];
  frame.isDetached=()=>false;
  frame.locator=()=>locator;
  frame.evaluateHandle=async()=>{
    const clock=()=>performance.now();
    const monitor={started_ms:clock(),baseline:[],read:()=>new Promise(resolve=>{send=resolve;}),
      mark:clock,stop(){send({closed:true,events:[]});return {ended_ms:clock(),limits:[]};}};
    return feedbackHandle(monitor);
  };
}
function request() {
  const req={frame:()=>frame,method:()=>'POST',postData:()=>'sample',url:()=>url};
  page.emit('request',req);
  pending.push(req);
}
function call(tool,{pageId}) {
  if (tool==='evaluate_script') return {ref:'identity',text:JSON.stringify(identity)};
  // The first action opens details. The second refresh is inside the write guard.
  if (tool==='take_snapshot' && ++snapshots===4 && !delayed) {
    request();
    request();
  }
  if (tool==='click') clicks++;
  const outcome=tool==='click' && clicks===2 && !delayed?'not-dispatched':'dispatched';
  if (delayed && tool==='click' && (clicks===2 || (flash && clicks===4))) {
    const notify=send;
    if (flash) {
      const event=(visible,node=7)=>({at_ms:performance.now(),wall_ms:Date.now(),node,
        channel:node===7?2:1,text:'Notice',visible,in_dialog:false,change:visible?'added':'removed'});
      setTimeout(()=>notify({events:[event(true)]}),30);
      const later=clicks===2;
      setTimeout(()=>send({events:later?[event(false),event(true,8)]:[event(false)]}),250);
      if (later) setTimeout(()=>send({events:[event(false,8)]}),600);
    } else setTimeout(()=>notify({events:[{at_ms:performance.now(),wall_ms:Date.now(),node:7,
      channel:1,text:'Synthetic notice',visible:true,in_dialog:false,change:'added'}]}),400);
  }
  const ref='mcp-'+(++calls)+'.json', at=new Date().toISOString();
  const receipt={tool,pageId,ref,run_id:handoff.run_id,outcome,started_at:at,ended_at:at};
  fs.writeFileSync(join(output,ref),JSON.stringify(receipt));
  return {ref,outcome,text:'uid=1_2 button "Active request"'};
}
function reviewPage({image}) {
  // Success arrives after the refusal, while the stop image is being checked.
  if (!delayed && image.point==='blocked') {
    const req=pending[0];
    page.emit('response',{request:()=>req,status:()=>200,json:async()=>({accepted:true})});
    page.emit('requestfinished',req);
  }
  const review={...image,readable:true,context:'Synthetic page'};
  if (flash && image.point==='notice') return new Promise(resolve=>setTimeout(()=>resolve(review),700));
  return review;
}
runInteractive({handoff,runner:handoff.runner,approvedSha256:handoff.request_sha256,
  page,pageId:13,tools:['click','take_snapshot','evaluate_script'],call,
  chooseTarget:()=>({uid:'1_2',basis:'Unique synthetic target'}),
  subject:()=>'Object 025',matchTraffic:()=>'insert',guard:()=>true,validatePage:()=>true,reviewPage,
  read:(_,phase)=>[{id:phase==='before'?'verify':'seen',kind:'text',label:'State',expected:'Ready',locator}],
  writeProof:()=>{
    if (delayed) return {outcome:'accepted',actual:'Verified next state',transition:'seen'};
    throw Error('No business proof expected');}
}).then(end=>console.log(JSON.stringify({stop:end.stop,clicks,snapshots})));
