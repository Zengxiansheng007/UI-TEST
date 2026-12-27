'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {join} = require('node:path');
const {tmpdir} = require('node:os');
const {createHash} = require('node:crypto');
const stage = require('../scripts/exploration_stage.cjs');

// An offline CommonJS contract fixture only. No browser, model or real SDK call.
// Shape follows PlaywrightPageAgent and the two tasks of a direct SDK command.
function setup(t) {
  const output = fs.mkdtempSync(join(tmpdir(),'interactive-fixture-'));
  t.after(()=>fs.rmSync(output,{recursive:true,force:true}));
  const root = join(output,'node_modules','@midscene','web');
  for (const pkg of ['web','core','shared']) {
    const dir=join(root,'..',pkg);
    fs.mkdirSync(dir,{recursive:true});
    fs.writeFileSync(join(dir,'package.json'),JSON.stringify({name:'@midscene/'+pkg,version:'1.17.7'}));
  }
  fs.writeFileSync(join(root,'../core/index.js'),'');
  fs.writeFileSync(join(root,'../shared/logger.js'),
    'exports.setLogDirectoryResolver=()=>{};exports.runWithConsoleLogHandler=(_,fn)=>fn();');
  fs.writeFileSync(join(root,'playwright.js'),'exports.PlaywrightAgent = '+class Fixture {
    constructor(page,opts) {
      this.interface = {underlyingPage:page,interfaceType:'playwright',onBeforeInvokeAction:opts.beforeInvokeAction};
      this.opts=opts;
      this.modelConfigManager={getUploadTestServerUrl:()=>undefined};
      this.dump = {sdkVersion:'1.17.7',executions:[]};
      this.calls = [];
      this.invoked = 0;
    }
    async aiTap(...args){return this.record('Tap',args);}
    async aiHover(...args){return this.record('Hover',args);}
    async aiKeyboardPress(...args){return this.record('KeyboardPress',args);}
    async aiInput(...args){return this.record('Input',args);}
    async record(subType,args) {
      this.calls.push({subType,args});
      const when=Date.now();
      const tasks=[
        {type:'Planning',subType:'Locate',status:'finished',timing:{callAiStart:when,callAiEnd:when},
          taskId:'locate-fixture',output:{element:{center:[77,19],text:'excluded-content'}},
          usage:{model_name:'fixture-model',response_model_name:'fixture-actual',input:'excluded-content'},
          uiContext:{shotSize:{width:1280,height:720},screenshot:'excluded-content'}},
        {type:'Action Space',subType,status:'finished',timing:{callActionStart:when,callActionEnd:when},
          taskId:'operation-fixture',param:{value:'excluded-content'}}];
      const focused=subType==='KeyboardPress' && args.length===1;
      const target=tasks[1];
      if (focused) tasks.shift();
      this.dump.executions.push({id:'fixture-exec-'+this.calls.length,tasks,name:'excluded-content'});
      if (this.interface.onBeforeInvokeAction) {
        target.uiContext={shrunkShotToLogicalRatio:2};
        target.status='running';
        target.timing={};
        try {
          await this.interface.onBeforeInvokeAction(subType,focused ? {keyName:args[0]} : {...args[1],locate:tasks[0].output.element});
          this.invoked++;
          target.status='finished';
          target.timing={callActionStart:Date.now(),callActionEnd:Date.now()};
        } catch (error) {target.status='failed';throw error;}
      } else this.invoked++;
      await this.after?.(tasks);
    }
    async destroy(){this.destroyed=true;}
  });
  const page={isClosed:()=>false};
  const agent=stage.createInteractiveAgent({page,midsceneRoot:output});
  const events=[];
  const config={page,agent,output,midsceneRoot:output,runId:'sample',beforeDispatch:async a=>events.push(a.id)};
  return {config,agent,events,output};
}

test('the selected stage exposes single actions bound to the approved page and records only this invocation', async t=>{
  assert.equal(typeof stage.createInteractiveActor,'function');
  const {config,agent,events,output}=setup(t);
  const actor=stage.createInteractiveActor(config);
  assert.equal(actor.executor,'midscene');
  await actor.ready();
  const action={step_id:'open',id:'show',kind:'click',intent:'excluded-content'};
  const result=await actor.act(action);
  assert.deepEqual(agent.calls,[{subType:'Tap',args:['excluded-content']}]);
  assert.deepEqual(events,['show']);
  assert.equal(result.tool,'aiTap');
  assert.equal(result.actor,'midscene');
  const receipt=result.receipt;
  assert.deepEqual(receipt.locate.center,[77,19]);
  assert.equal(receipt.execution.operation,'Tap');
  assert.equal(receipt.sdk_version,'1.17.7');
  assert.deepEqual(receipt.locate.viewport_px,[1280,720]);
  assert.equal(receipt.locate.response_model_ref,createHash('sha256').update('fixture-actual').digest('hex'));
  const bytes=fs.readFileSync(join(output,receipt.ref));
  assert.equal(createHash('sha256').update(bytes).digest('hex'),receipt.sha256);
  assert.doesNotMatch(JSON.stringify(result)+bytes.toString(),/excluded-content/);
  assert.equal(JSON.parse(bytes).action_id,'show');
  await actor.close();
  assert.equal(agent.destroyed,true);
});

test('hover, referenced fill and key press each make one matching SDK invocation in order',async t=>{
  const {config,agent,events}=setup(t);
  const inputs=[];
  const actor=stage.createInteractiveActor({...config,resolveInput:async ref=>{
    inputs.push(ref);
    return 'excluded-content\nline two';
  }});
  const receipts=[];
  for (const action of [
    {id:'menu',kind:'hover',intent:'category'},
    {id:'edit',kind:'fill',intent:'notes',value_ref:'sample'},
    {id:'move',kind:'press_key',intent:'notes',key:'Tab'}])
    receipts.push(await actor.act(action));
  assert.deepEqual(events,['menu','edit','move']);
  assert.deepEqual(inputs,['sample']);
  assert.deepEqual(agent.calls,[
    {subType:'Hover',args:['category']},
    {subType:'Input',args:['notes',{value:'excluded-content\nline two'}]},
    {subType:'KeyboardPress',args:['notes',{keyName:'Tab'}]}]);
  assert.deepEqual(receipts.map(r=>r.receipt.sequence),[1,2,3]);
  assert.equal(new Set(receipts.map(r=>r.receipt.execution_ref)).size,3);
  assert.doesNotMatch(JSON.stringify(receipts),/excluded-content|line two/);
  await actor.close();
});

test('wrong page, frozen view, substituted method, secrets and revoked scope stop before the SDK',async t=>{
  const {config,agent,events}=setup(t);
  const actor=stage.createInteractiveActor(config);
  const click={id:'open',kind:'click',intent:'open'};
  await assert.rejects(stage.createInteractiveActor({...config,page:{isClosed:()=>false}}).act(click));
  agent.frozenUIContext={};
  await assert.rejects(actor.act(click));
  delete agent.frozenUIContext;
  agent.aiTap=async ()=>{throw Error('excluded-content');};
  await assert.rejects(actor.act(click),/ACTOR/);
  delete agent.aiTap;
  for (const action of [{...click,secret:true},{...click,kind:'fill',secret:true,value_ref:'hidden'},
      {...click,kind:'fill',value_ref:'a',value:'b'},{...click,kind:'query'}])
    await assert.rejects(actor.act(action));
  assert.deepEqual(events,[]);
  config.beforeDispatch=()=>false;
  await assert.rejects(stage.createInteractiveActor(config).act(click),/AUTHORITY/);
  assert.deepEqual(agent.calls,[]);
  await actor.close();
});

test('no repeat after a returned call lacking fresh model evidence, or an interrupted write',async t=>{
  for (const mode of ['cache','error','gap','stale']) {
    const {config,agent,output}=setup(t);
    config.verifyHit=async()=>true;
    const actor=stage.createInteractiveActor(config);
    agent.after=tasks=>{
      if (mode==='cache') tasks[0].hitBy={from:'Cache'};
      if (mode==='error') {tasks[1].status='failed';throw Error('excluded-content');}
      if (mode==='gap') agent.dump.executions.pop();
      if (mode==='stale') tasks[0].timing.callAiStart=1;
    };
    const action={id:'submit',kind:'click',intent:'send',write:true};
    await assert.rejects(actor.act(action),error=>{
      assert.equal(error.message,'E_MIDSCENE_UNCONFIRMED');
      assert.equal(error.receipt.verified,false);
      assert.doesNotMatch(fs.readFileSync(join(output,error.receipt.ref),'utf8'),/excluded-content/);
      return true;
    });
    await assert.rejects(actor.act(action));
    await assert.rejects(stage.createInteractiveActor(config).act(action),/DUPLICATE/);
    assert.equal(agent.calls.length,1);
    await actor.close();
  }
});

test('write requires an independent hit check after semantic location and before the actual click',async t=>{
  for (const approved of [true,false,undefined]) {
    const {config,agent}=setup(t);
    const hit=[];
    const actor=stage.createInteractiveActor({...config,verifyHit:async (action,point)=>{
      assert.equal(agent.invoked,0);
      hit.push([action.id,point]);
      return approved;
    }});
    const action={id:'approve',kind:'click',intent:'decision on chosen row',write:true};
    if (approved) {
      const result=await actor.act(action);
      assert.equal(result.receipt.hit.approved,true);
    } else {
      await assert.rejects(actor.act(action),err=>{
        assert.equal(err.receipt.hit.approved,false);
        assert.equal(err.receipt.execution.start_ms,null);
        return true;
      });
    }
    assert.equal(agent.invoked,approved?1:0);
    assert.deepEqual(hit,[['approve',{x:39,y:10}]]);
    await actor.close();
  }
});

test('a missing hit verifier or enabled out-of-scope telemetry blocks before model dispatch',async t=>{
  const {config,agent,events}=setup(t);
  const actor=stage.createInteractiveActor(config);
  const action={id:'save',kind:'click',intent:'save'};
  await assert.rejects(actor.act({...action,write:true}));
  agent.modelConfigManager={getUploadTestServerUrl:()=> 'unapproved'};
  await assert.rejects(actor.act(action));
  assert.deepEqual(events,[]);
  assert.deepEqual(agent.calls,[]);
  await actor.close();
});

test('a concurrent wrapper cannot claim a second operation during an input resolution',async t=>{
  const {config,agent}=setup(t);
  const actor=stage.createInteractiveActor({...config,resolveInput:async()=>{
    await assert.rejects(stage.createInteractiveActor(config).act({id:'other',kind:'click',intent:'other'}),/BUSY/);
    return 'content';
  }});
  await actor.act({id:'one',kind:'fill',intent:'field',value_ref:'data'});
  assert.equal(agent.calls.length,1);
  await actor.close();
});

const field={case_id:'case-one',step_id:'edit-note',intent:'note field'};
const fill={...field,id:'line-one',kind:'fill',value_ref:'first'};
const enter={...field,id:'linebreak',kind:'press_key',focused:true,key:'Enter'};
const append={...field,id:'line-two',kind:'type_text',value_ref:'second'};
const sampleInput=ref=>ref==='first'?'first line':'next line';

test('focus-only Enter follows the same successful fill and typeOnly appends once',async t=>{
  const {config,agent}=setup(t);
  const hits=[];
  const actor=stage.createInteractiveActor({...config,resolveInput:sampleInput,verifyHit:async (a,point)=>{
    hits.push([a.id,point]);
    return true;
  }});
  const one=await actor.act(fill);
  const newline=await actor.act(enter);
  const two=await actor.act(append);
  assert.deepEqual(agent.calls,[
    {subType:'Input',args:['note field',{value:'first line'}]},
    {subType:'KeyboardPress',args:['Enter']},
    {subType:'Input',args:['note field',{value:'next line',mode:'typeOnly'}]}]);
  assert.deepEqual(hits,[['linebreak',{focused:true}],['line-two',{x:39,y:10}]]);
  assert.equal(newline.receipt.case_id,field.case_id);
  assert.deepEqual(newline.receipt.locate,{status:'inherited',source_action_id:'line-one',
    source_execution_ref:one.receipt.execution_ref,source_receipt_ref:one.receipt.ref,
    source_sha256:one.receipt.sha256,task_ref:one.receipt.locate.task_ref});
  assert.deepEqual(newline.receipt.hit,{focused:true,approved:true});
  assert.equal(newline.receipt.execution.operation,'KeyboardPress');
  assert.equal(two.receipt.locate.status,'finished');
  assert.equal(two.receipt.execution.operation,'Input');
  assert.doesNotMatch(JSON.stringify([one,newline,two]),/first line|next line/);
  await actor.close();
});

test('Enter cannot inherit a different case, step, failed fill, stale action or another Enter',async t=>{
  for (const kind of ['case','step','gap','failed','missing','duplicate']) {
    const {config,agent}=setup(t);
    const actor=stage.createInteractiveActor({...config,resolveInput:sampleInput,verifyHit:()=>true});
    if (kind==='failed') {
      agent.after=()=>{throw Error('unfinished');};
      await assert.rejects(actor.act(fill));
      delete agent.after;
    } else if (kind!=='missing') await actor.act(fill);
    if (kind==='gap') await actor.act({...field,id:'after',kind:'hover'});
    if (kind==='duplicate') await actor.act(enter);
    const count=agent.calls.length;
    await assert.rejects(actor.act({...enter,id:'second-press',
      ...(kind==='case'?{case_id:'different'}:kind==='step'?{step_id:'different'}:{})}));
    assert.equal(agent.calls.length,count);
    await actor.close();
  }
});

test('type_text accepts only approved references and the focused key is restricted to Enter',async t=>{
  const {config,agent}=setup(t);
  const actor=stage.createInteractiveActor({...config,resolveInput:sampleInput,verifyHit:()=>true});
  for (const action of [{...enter,key:'Tab'},{...enter,write:true},{...append,secret:true},
      {...append,write:true},{...append,key:'Enter'},{...append,value:'literal'},{...append,value_ref:undefined}])
    await assert.rejects(actor.act(action));
  assert.equal(agent.calls.length,0);
  await actor.close();
});

test('lost focus blocks Enter at the SDK hook and prevents a follow-up append',async t=>{
  const {config,agent}=setup(t);
  const actor=stage.createInteractiveActor({...config,resolveInput:sampleInput,verifyHit:()=>false});
  await actor.act(fill);
  await assert.rejects(actor.act(enter),e=>e.receipt.hit.focused && !e.receipt.hit.approved);
  assert.equal(agent.invoked,1);
  await assert.rejects(actor.act(append));
  assert.equal(agent.invoked,1);
  await actor.close();
});

test('interactive actor binds preparation to its receipt and rechecks the page before insight',async t=>{
  const sends=[],views=[];
  t.mock.method(require('../scripts/model_destination.cjs'),'connection',()=>({
    active:true,bind(){},run:(_,invoke)=>invoke(),
    insight:async (spec,tool,demand,request)=>{
      sends.push(tool);
      return {request_id:'fixture-'+sends.length,value:await request()};
    }
  }));
  const {config,agent}=setup(t);
  function observe(subType,demand,output){
    const id='insight-'+sends.length;
    agent.dump.executions.push({id,tasks:[{type:'Insight',subType,status:'finished',taskId:id,
      param:{dataDemand:demand},output}]});
  }
  agent.aiQuery=async demand=>{
    const data={area:'list',label:'title',ready:true,controls:1,value:'A'};
    observe('Query',demand,data);
    return data;
  };
  agent.aiAssert=async demand=>{observe('Assert',demand,true);return {pass:true};};
  let valid=true;
  let observing=false;
  const actor=stage.createInteractiveActor({...config,beforeVerify:s=>valid&&s.case_id==='C'&&
    (observing?s.step_id==='selected' && s.operation==='read' && !s.action_receipt_ref:s.step_id==='open'),
    prepareNativeView:request=>{
      views.push(request);
      if(request.tool==='aiAssert' && !observing) valid=false;
    }});
  const {receipt}=await actor.act({step_id:'open',case_id:'C',id:'show',kind:'click',intent:'view'});
  const spec={case_id:'C',step_id:'open',branch_id:'b',attempt_id:'1',action_receipt_ref:receipt.ref,
    result_checks:[{id:'title',target:'title',area:'list',expected:'A'}]};
  for(const wrong of [{case_id:'other'},{step_id:'other'},{action_receipt_ref:'other'},{action_receipt_ref:null}])
    await assert.rejects(actor.verify({...spec,...wrong}),/AUTHORITY/);
  assert.equal(views.length,0);
  await assert.rejects(actor.verify(spec),error=>error.nativeProof?.results[0].status==='unreadable');
  assert.deepEqual(views.map(v=>v.tool),['aiQuery','aiAssert']);
  assert.deepEqual(sends,['aiQuery']);
  assert.equal(agent.invoked,1);
  valid=observing=true;
  const {readNative}=require('../../ui-test/scripts/interactive_native.cjs');
  const action={id:'a',kind:'click',optional:true,intent:'If necessary'};
  const step={step_id:'selected',operation:'check',intent:'Review selection',checks:['title'],
    actions:[action],observe_if_skipped:true,result_checks:spec.result_checks};
  const row={step_id:'selected',case_id:'C',branch_id:'b',checks:[],actions:[{...action,step_id:'selected',
    evidence:null,dispatched:false,disposition:'skipped',reason:'already selected'}]};
  const checks=await readNative({actor,step,row,source:{...step,action:step.intent},
    attempt_ref:'1',subject:()=>null,chrome:false,checkPermission(){}});
  assert.equal(checks[0].passed,true);
  assert.equal(row.native_readback.action_receipt_ref,null);
  assert.equal(agent.invoked,1);
  assert.deepEqual(sends,['aiQuery','aiQuery','aiAssert']);
  await actor.close();
});

function receiptFixture() {
  const {receiptFrame}=require('../scripts/native_receipt.cjs');
  const page={url:()=> 'https://example.test/#/list',isClosed:()=>false};
  const frame=receiptFrame(page);
  const owner={document:15};
  const spec={step_id:'remove',branch_id:'all',case_id:'C',attempt_id:'01',run_id:'r',object_id:'A',
    action_receipt_ref:'real-action.json',result_checks:[{id:'status',wait:'receipt',source:'midscene-receipt'}]};
  class Recorded {
    constructor(){this.interface={underlyingPage:page};}
    async freezePageContext(){
      owner.image='data:image/jpeg;base64,Zmlyc3Q=';
      this.frozenUIContext={_isFrozen:true};
    }
    async unfreezePageContext(){this.frozenUIContext=undefined;}
  }
  return {owner,page,frame,spec,agent:new Recorded()};
}

test('only one post-action SDK sample can feed the two distinct native receipt tasks',async()=>{
  const {owner,page,frame,spec,agent}=receiptFixture();
  assert.equal(frame.matches(agent,spec),false);
  await frame.capture(agent,spec,owner);
  assert.equal(frame.matches(agent,structuredClone(spec)),true);
  assert.throws(()=>frame.attach(spec,'aiAssert',{document:15}),/RECEIPT/);
  const query={document:15};
  const capture=frame.attach(spec,'aiQuery',query);
  assert.equal(query.image,owner.image);
  assert.equal(capture.image_sha256,createHash('sha256').update('first').digest('hex'));
  assert.ok(Number.isFinite(Date.parse(capture.observed_at)));
  assert.throws(()=>frame.attach(spec,'aiQuery',{document:15}),/RECEIPT/);
  const assertion={document:15};
  assert.deepEqual(frame.attach(spec,'aiAssert',assertion),capture);
  assert.equal(assertion.image,query.image);
  assert.throws(()=>frame.attach(spec,'aiAssert',{document:15}),/RECEIPT/);
  await frame.release();
  assert.equal(agent.frozenUIContext,undefined);
  assert.equal(frame.matches(agent,spec),false);
  assert.throws(()=>frame.attach(spec,'aiQuery',{document:15}),/RECEIPT/);
});

test('a stale context or different page, document, attempt, object or receipt cannot supply a reading',async()=>{
  for(const change of [{case_id:'other'},{step_id:'later'},{run_id:'prior'},{attempt_id:'02'},
      {branch_id:'other'},{object_id:'B'},{action_receipt_ref:'other.json'},{result_checks:[]}]) {
    const {owner,page,frame,spec,agent}=receiptFixture();
    await frame.capture(agent,spec,owner);
    Object.assign(spec,change);
    assert.equal(frame.matches(agent,spec),false);
    assert.throws(()=>frame.attach(spec,'aiQuery',{document:15}),/RECEIPT/);
    await frame.release();
  }
  for (const mutate of [
    ({agent})=>agent.frozenUIContext={_isFrozen:true},
    ({agent})=>agent.interface.underlyingPage={},
    ({page})=>page.url=()=> 'https://example.test/#/other',
    ({page})=>page.isClosed=()=>true,
  ]) {
    const ctx=receiptFixture();
    const {owner,page,frame,spec,agent}=ctx;
    await frame.capture(agent,spec,owner);
    mutate(ctx);
    assert.equal(frame.matches(agent,spec),false);
    assert.throws(()=>frame.attach(spec,'aiQuery',{document:15}),/RECEIPT/);
    await frame.release();
  }
  const {owner,frame,spec,agent}=receiptFixture();
  agent.frozenUIContext={_isFrozen:true};
  await assert.rejects(frame.capture(agent,spec,owner),/RECEIPT/);
  delete agent.frozenUIContext;
  await frame.capture(agent,spec,owner);
  await assert.rejects(frame.capture(agent,spec,owner),/RECEIPT/);
  assert.throws(()=>frame.attach(spec,'aiQuery',{document:16}),/RECEIPT/);
  await frame.release();
});

test('a missing or substituted SDK source never becomes an approved sample',async()=>{
  const {owner,frame,spec,agent}=receiptFixture();
  await assert.rejects(frame.capture(agent,{...spec,action_receipt_ref:null},owner),/RECEIPT/);
  await assert.rejects(frame.capture(agent,{...spec,result_checks:[{wait:'direct'}]},owner),/RECEIPT/);
  await assert.rejects(frame.capture(agent,spec,{document:15}),/RECEIPT/);
  assert.equal(agent.frozenUIContext,undefined);
  agent.freezePageContext=async()=>{agent.frozenUIContext={_isFrozen:true};};
  await assert.rejects(frame.capture(agent,spec,owner),/RECEIPT/);
  assert.equal(agent.frozenUIContext,undefined);
});

test('the actual actor may sample its own write once, rechecks permission, and unfreezes on every exit',async t=>{
  const {receiptFrame}=require('../scripts/native_receipt.cjs');
  const sends=[];
  t.mock.method(require('../scripts/model_destination.cjs'),'connection',({page})=>{
    const frame=receiptFrame(page);
    return {active:true,bind(){},run:(_,invoke)=>invoke(),async checkAction(){},
      captureReceipt:(agent,spec)=>frame.capture(agent,spec,agent.owner),
      ownsReceipt:frame.matches,releaseReceipt:frame.release,
      async insight(spec,method,_,call){
        const owner={document:15};
        const capture=frame.attach(spec,method,owner);
        sends.push([method,owner.image]);
        return {value:await call(),request_id:'fixture-'+sends.length,capture};
      }};
  });
  for(const scenario of ['success','changed','revoked','read-only','exit']) {
    sends.length=0;
    const {config,agent}=setup(t);
    config.page.url=()=> 'https://example.test/#/list';
    agent.owner={document:15};
    agent.constructor.prototype.freezePageContext=async function(){
      this.owner.image='data:image/jpeg;base64,Zmlyc3Q=';
      this.frozenUIContext={_isFrozen:true};
    };
    agent.constructor.prototype.unfreezePageContext=async function(){this.frozenUIContext=undefined;};
    function task(subType,demand,output){
      const id='insight-'+sends.length;
      agent.dump.executions.push({id,tasks:[{type:'Insight',subType,status:'finished',taskId:id,
        param:{dataDemand:demand},output,uiContext:agent.frozenUIContext}]});
    }
    agent.aiQuery=async demand=>{
      const data={area:'list',label:'notice',ready:true,controls:1,value:'Removed'};
      task('Query',demand,data); return data;
    };
    agent.aiAssert=async demand=>{task('Assert',demand,true);return {pass:true};};
    let valid=true;
    const actor=stage.createInteractiveActor({...config,beforeVerify:()=>valid,verifyHit:()=>true,
      prepareNativeView:()=>assert.fail('must not scroll after the receipt')});
    const {receipt}=await actor.act({id:'submit',step_id:'remove',case_id:'C',kind:'click',intent:'remove',
      ...(scenario!=='read-only' && {write:'remove-this'})});
    const spec={case_id:'C',step_id:'remove',branch_id:'b',attempt_id:'1',object_id:'A',
      action_receipt_ref:receipt.ref,result_checks:[{id:'status',target:'notice',area:'list',
        source:'midscene-receipt',wait:'receipt',expected:'Removed'}]};
    if(scenario==='read-only'){
      await assert.rejects(actor.captureReceipt(spec),/RECEIPT/);
    } else {
      await assert.rejects(actor.captureReceipt({...spec,action_receipt_ref:'other'}),/AUTHORITY/);
      await actor.captureReceipt(spec);
      assert.throws(()=>actor.ready(),/ACTOR/);
      await assert.rejects(actor.act({id:'retry',kind:'click',intent:'remove'}),/ACTOR/);
      if(scenario==='success'){
        const result=await actor.verify(spec);
        assert.equal(result.results[0].status,'passed');
        assert.deepEqual(sends.map(([method])=>method),['aiQuery','aiAssert']);
        assert.equal(sends[0][1],sends[1][1]);
        const [query,assertion]=result.native_trace;
        assert.deepEqual(query.receipt_frame,assertion.receipt_frame);
        assert.ok(query.receipt_frame.image_sha256);
        assert.notEqual(query.request_id,assertion.request_id);
        await assert.rejects(actor.captureReceipt(spec),/RECEIPT/);
        const repeated=await actor.verify(spec);
        assert.notEqual(repeated.results[0].status,'passed');
        assert.equal(sends.length,2);
      } else if(scenario==='revoked'){
        valid=false;
        await assert.rejects(actor.verify(spec),/AUTHORITY/);
      } else if(scenario==='changed'){
        await assert.rejects(actor.verify({...spec,object_id:'B'}),/ACTOR/);
      }
    }
    if(scenario!=='success') assert.deepEqual(sends,[]);
    if(scenario!=='exit') assert.equal(agent.frozenUIContext,undefined);
    await actor.close();
    assert.equal(agent.frozenUIContext,undefined);
    assert.equal(agent.invoked,1);
  }
});
