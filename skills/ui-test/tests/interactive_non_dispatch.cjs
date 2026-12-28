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
const page=new EventEmitter();
let url='https://example.invalid/', stepKey;
const identity={get url(){return url;},timeOrigin:1};
const frame={page:()=>page,evaluate:()=>({width:120,height:120,origin:1})};
const session={send:()=>({targetInfo:{type:'page',targetId:'A',url}}),detach(){}};
Object.assign(page,{frames:()=>[],mainFrame:()=>frame,isClosed:()=>false,url:()=>url,
  context:()=>({newCDPSession:()=>session}),evaluate:()=>identity,screenshot:()=>png});
const locator={page:()=>page,count:()=>1,isVisible:()=>true,innerText:()=>'Ready'};
let snapshots=0, calls=0, clicks=0;
const pending=[];
const flash=process.argv[3]==='flash';
const display=['missing-caption','hidden-caption','duplicate-caption'].includes(process.argv[3]);
const fault=process.argv[3];
const serial=fault?.startsWith('serial-');
let currentSubject='Object 025',matches=0;
const confirm=fault?.startsWith('serial-read-');
const finalMode=fault?.startsWith('serial-read-final-') && fault.slice('serial-read-final-'.length);
const follow=fault?.startsWith('serial-window-') && fault.slice('serial-window-'.length);
let preparations=0;
let retakes=0;
const damage=serial || fault?.startsWith('capture-');
const delayed=fault==='delayed' || flash || display || damage;
if (damage) {
  let receiptTaken=false,expanded=false,origin=1;
  let captures=0, changed=false;
  frame.evaluate=()=>{
    if (finalMode && clicks===2) {
      const shifted=changed;
      changed=false;
      return {width:shifted?135:120,height:shifted?110:120,origin,dpr:1,
        viewport:135,viewportHeight:90,clientWidth:shifted?135:120};
    }
    const width=expanded?170:120;expanded=false;return {width,height:120,origin};
  };
  page.screenshot=({fullPage})=>{
    if (!fullPage) return png;
    if (finalMode && clicks===2) {
      captures++;
      if (captures===2 && finalMode==='document') origin++;
      changed=captures===2 || captures===3 && finalMode==='twice';
      return png;
    }
    if (fault==='capture-disk' && clicks===1) throw Object.assign(Error('disk'),{code:'ENOSPC'});
    if (fault==='capture-before' && clicks===1) throw Error('pre-submit');
    if (clicks===2 && !receiptTaken) {
      receiptTaken=true;
      if (fault==='capture-document') origin=2;
      if (fault==='capture-timeout')
        throw Object.assign(Error('fixture-only'),{name:'TimeoutError'});
      if (!follow && fault!=='serial-body-timeout' && fault!=='capture-refusal' && fault!=='serial-read-matched') expanded=true;
    }
    return png;
  };
}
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
  if (tool==='take_snapshot' && snapshots===6 && follow==='snapshot') request();
  if (tool==='click') clicks++;
  if (editStop && tool==='click' && stepKey==='D07') url='https://example.invalid/edit?id=025';
  const outcome=tool==='click' && clicks===2 && !delayed?'not-dispatched':'dispatched';
  if (delayed && !(editStop && handoff.scope.chrome_continuation) && tool==='click' && (clicks===2 || (flash && clicks===4))) {
    const notify=send;
    if (serial) setImmediate(()=>{
      // Native page traffic is independent of the screenshot outcome.
      request();
      const req=pending.at(-1);
      if (fault==='serial-body-timeout') {
        page.emit('response',{request:()=>req,status:()=>409,text:()=>new Promise(()=>{})});
        return;
      }
      page.emit('response',{request:()=>req,status:()=>200,json:async()=>({accepted:true}),text:async()=>'{"accepted":true}'});
      page.emit('requestfinished',req);
      if (follow==='first' || follow==='double' || ['serial-extra','serial-plain-first','serial-plain-last'].includes(fault)) request();
    });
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
  const detail='uid=1_0 row "Item"\n  uid=1_1 cell "Revised 025"\n  uid=1_3 cell "10"\n  uid=1_2 link "Edit" url="https://example.invalid/edit?id=025"';
  return {ref,outcome,text:editStop && stepKey==='D07'?detail:'uid=1_2 button "Active request"'};
}
function reviewPage({image}) {
  // Success arrives after the refusal, while the stop image is being checked.
  if (!delayed && image.point==='blocked') {
    const req=pending[0];
    page.emit('response',{request:()=>req,status:()=>200,json:async()=>({accepted:true})});
    page.emit('requestfinished',req);
  }
  if (finalMode==='refused' && image.repair_of) return null;
  if (fault==='capture-refusal' && image.point==='receipt') return null;
  const review={...image,readable:true,context:'Synthetic page'};
  if (flash && image.point==='notice') return new Promise(resolve=>setTimeout(()=>resolve(review),700));
  return review;
}
const orderMode=confirm && process.argv[4];
const localClock=orderMode==='clock';
const readonly_steps=localClock?['F03','G03']:['F03'];
const editStop=handoff.scope.task_id==='edit-stop';
// Legacy Playwright-only checks do not invoke the native actor's verify()
// callback. Exercise the same arrival handshake in this synthetic adapter.
let finishNavigation;
if (editStop && handoff.scope.chrome_continuation) {
  const actor=require('../../explore-chrome/scripts/interactive.cjs');
  const create=actor.createInteractiveActor;
  actor.createInteractiveActor=opts=>create({...opts,editNavigation:async(...args)=>{
    finishNavigation=await opts.editNavigation(...args);
    // This fixture runs the returned checker in afterAction, below.
  }});
}
const edited='Revised 025';
const remaining=['D05','D06','D07','D07-return','D08'];
let published='10';
if (orderMode) {
  const oldEvaluate=frame.evaluate;
  frame.evaluate=(fn,...args)=>fn?.name==='businessSurface'?['Synthetic page']:oldEvaluate(fn,...args);
}
runInteractive({handoff,runner:handoff.runner,approvedSha256:handoff.request_sha256,
  ...(orderMode && {currentPoc:()=>({poc:handoff.scope.poc,surface:'business'}),credentialFree:()=>true}),
  page,pageId:13,tools:['click','take_snapshot','evaluate_script'],
  // Make the MCP invocation measurably later than the outer action in the edit-stop fixture.
  call:(tool,args)=>editStop && stepKey==='C03' && tool==='click'
    ? new Promise(resolve=>setTimeout(resolve,5)).then(()=>call(tool,args)) : call(tool,args),
  chooseTarget:()=>({uid:'1_2',basis:'Unique synthetic target'}),
  ...(orderMode==='continuation' && {continuationFields:({step_id})=>{
    if (!editStop || !['D06','D07','C02'].includes(step_id)) return null;
    const field=expected=>({source:'Synthetic row',kind:'text',expected,
      locator:{...locator,innerText:()=>expected,getAttribute:()=>'/edit?id=025'}});
    return {area:{...locator,locator:()=>({and:()=>({count:()=>1})})},
      account:field('Tester'),object:field(edited),identity:field('10'),
      object_id:{...field('025'),kind:step_id==='D07'?'page-url':'attribute',attribute:'href'}};
  }}),
  subject:()=>currentSubject,
  afterAction:action=>{
    if (finishNavigation) {
      finishNavigation({url});
      finishNavigation=undefined;
    }
    if (!localClock || !action.write) return;
    const first_return_ms=Date.now();
    published=new Date(first_return_ms).toISOString().slice(0,19).replace('T',' ');
    return {first_return_ms};
  },
  repairPage:({metadata})=>{
    if (finalMode && metadata.point==='final' && ['retake','twice','refused'].includes(finalMode)) {
      retakes++;
      return {repair:'One stable list remeasurement'};
    }
  },
  permitLimitedRead:()=>orderMode==='continuation',
  dispatchState:({role})=>({allowed:orderMode==='continuation' && role==='write',ref:'fixture',outcome:'not-dispatched'}),
  prepareStep:key=>{
    stepKey=key;
    if (editStop && !handoff.scope.chrome_continuation && key==='D06') throw Error('E_TEST_STOP');
    if (!editStop && orderMode==='continuation' && key==='G03') throw Error('E_TEST_STOP');
    if (key==='F03' && fault==='serial-read-swap') currentSubject='Other';},
  prepareAction:action=>{
    if (fault==='serial-skip-probe' && action.id==='try-switch') return 'Disabled after two independent reads';
    if (follow && action.id==='navigate') {
      preparations++;
      if (follow==='prepare') request();
    }
    if (action.step_id==='F03' && fault==='serial-read-move') currentSubject='Other';},
  guard:action=>{
    if (follow==='guard' && action.id==='navigate') request();
    return true;
  },validatePage:()=>true,reviewPage,
  matchTraffic:()=>follow==='conflict'?{write:'create-A',decideReceipt:()=>'conflict'}:
    follow?(follow==='double' || ++matches===1?'create-A':{candidate:'create-A'}):['serial-plain-first','serial-plain-last'].includes(fault)?
    ((++matches===1)===(fault==='serial-plain-first')?'create-A':{candidate:'create-A'}):confirm && fault!=='serial-read-matched'?
    (fault==='serial-read-candidate'?{candidate:'create-A'}:null):!serial?'insert':fault==='serial-no-match'?null:
    {write:'create-A',decideReceipt:()=>fault==='serial-conflict'?'conflict':'accepted'},
  effectFields:({scope})=>{
    const field=(expected,ref)=>({kind:'text',source:'synthetic',ref,expected,
      locator:{...locator,innerText:()=>expected}});
    return {object:field(editStop && scope.effect!=='create'?edited:'Object 025',scope.object),state:field('Ready'),account:field('Tester',scope.account),
      identity:field(localClock || orderMode==='continuation'?published:'Ref 025')};
  },
  read:(step,phase)=>{
    const state={id:phase==='before'?'verify':'seen',kind:'text',label:'State',expected:'Ready',locator};
    if (confirm && phase==='after') {
      const value=editStop && (['D04','C02','C03','absent'].includes(step) || remaining.includes(step))?edited:fault==='serial-read-wrong' && step==='F03'?'Other':'Object 025';
      if (step==='F03' && orderMode && orderMode!=='continuation') {
        const stamp='2025-01-01 00:00:00', before=['X','Y'];
        const peers=orderMode==='reverse'?['Y','X']:orderMode==='duplicate'?['X','X']:before;
        const rows=names=>names.map(v=>[v,stamp]);
        const display_order={before:rows(before),after:rows([value,...peers]),page:1,size:3,
          filters:{category:''},server:1735689600000};
        if (localClock) {
          const rows=names=>names.map(v=>[v,published,'Post','Local','R']);
          Object.assign(display_order,{before:rows(before),after:rows([value,...peers]),server:null,notice:true});
        }
        return [{...state,expected:value,locator:{...locator,innerText:()=>value},display_order}];
      }
      return [{...state,expected:value,locator:{...locator,innerText:()=>value}}];
    }
    if (!display || !['create','F03'].includes(step) || phase!=='after') return [state];
    const count={'missing-caption':0,'hidden-caption':1,'duplicate-caption':2}[process.argv[3]];
    return [{id:'caption',kind:'text',label:'Caption',expected:'Created',
      locator:{...locator,count:()=>count,isVisible:()=>false}},state];
  },
  readbackProof:(id,checks,traffic,action)=>editStop && id==='delete-A'?{
    evidence:{run_id:handoff.run_id,id,operation_ref:action.evidence.receipt.ref,object_id:'025',readonly_steps:['absent'],
      queries:[currentSubject,edited].map(title=>({step_id:'absent',title,complete:true,ids:[],rows:[]}))},
    outcome:'accepted',basis:'durable_readback',actual:'Removal confirmed',object_id:'025'}:id==='edit-A'?{
    evidence:{run_id:handoff.run_id,id,operation_ref:action.evidence.receipt.ref,object_id:'025',readonly_steps:remaining,
      queries:[{step_id:'D06',title:edited,ids:['025'],complete:true,
        rows:[{title:edited,type:'Post',source:'Local',region:'R',published}]},
        {step_id:'D08',title:currentSubject,complete:true,ids:[],rows:[]}],
      form:{step_id:'D07',title:edited,type:'Post',source:'Local',body_sha256:'2'.repeat(64)}},
    outcome:'accepted',basis:'durable_readback',actual:'Revised and reopened',object_id:'025'}:({
    evidence:{run_id:handoff.run_id,id,operation_ref:action.evidence.receipt.ref,object_id:'025',
      readonly_steps,queries:readonly_steps.map(()=>({step_id:readonly_steps.at(-1),title:'Object 025',
        complete:true,ids:['025'],rows:[{title:'Object 025',type:'Post',source:'Local',published,...((localClock||orderMode==='continuation')&&{region:'R'})}]}))},
    outcome:'accepted',basis:'durable_readback',actual:'Unique result after query',
    object_id:fault==='serial-read-mismatch'?'026':'025'}),
  writeProof:(id,checks,traffic,action)=>{
    if (editStop && id==='delete-A') {
      const receipt=JSON.parse(fs.readFileSync(join(output,action.evidence.receipt.ref),'utf8'));
      const submit_ms=Date.parse(receipt.started_at);
      return {outcome:'pending',actual:'Deleted',object_id:'025',readonly_steps:['absent'],
        expected:{query_steps:['absent','absent'],type:'Post',source:'Local',published,
          deletion:{object_id:'025',title:edited,operation_ref:action.evidence.receipt.ref,submit_ms,
            notice_ms:Math.max(Date.now(),submit_ms+1),message:'删除成功',network:'unattributed',
            peers:[currentSubject,edited].map(title=>({title,ids:[],rows:[]}))}}};
    }
    if (id==='edit-A') return {outcome:'pending',actual:'Returned to list',object_id:'025',
      expected:{query_steps:['D06','D08'],type:'Post',source:'Local',published,form_step:'D07',body_sha256:'2'.repeat(64)},
      readonly_steps:remaining};
    if (confirm) return {outcome:'pending',actual:'First return',object_id:fault==='serial-read-mismatch'?'025':null,
      expected:{query_steps:readonly_steps.map(()=>readonly_steps.at(-1)),type:'Post',source:'Local',published,body_sha256:'1'.repeat(64)},readonly_steps};
    if (fault==='capture-unknown') return {outcome:'unknown',actual:'Not verified'};
    if (delayed) return {outcome:'accepted',actual:'Verified next state',transition:'seen'};
    throw Error('No business proof expected');}
}).then(end=>console.log(JSON.stringify({stop:end.stop,clicks,snapshots,...(finalMode && {retakes}),...(follow && {preparations})})));
