'use strict';
const {test} = require('node:test');
const assert = require('node:assert/strict');
const {mkdtemp, writeFile, readFile} = require('node:fs/promises');
const {tmpdir} = require('node:os');
const {join,resolve} = require('node:path');
const {createHash} = require('node:crypto');
const {runChromeBatch} = require('../scripts/chrome_batch.cjs');
const sha = b => createHash('sha256').update(b).digest('hex');

async function fixture(root=tmpdir()) {
  const output = await mkdtemp(join(root,'chrome-batch-'));
  const session_guard = {selector:'#user',text:'test'};
  const approval_ref = require('node:crypto').randomUUID(), run_id = 'controlled', target_url = 'http://127.0.0.1/fixture';
  const step = {step_id:'query',action:'click',intent:'提交',target:{strategy:'snapshot',role:'button',name:'送审',selector:'button'},
    verify:{visible:{selector:'#state',text:'已送审'}}};
  const cases = ['A','B','C'].map(id => ({case_id:id,packet_id:id,branch_id:'main',attempt_ref:'try1',case_version:'v1',
    session_guard,steps:[step],target_url,approval_ref,depends_on:id==='B'?['A']:[]}));
  const plan = JSON.stringify({cases,run_id,approval_ref});
  const packet = join(output,'packet.json');
  const packets = JSON.stringify(cases.map(c=>({...c,packet:{packet_id:c.packet_id}})));
  const handoff = {output,packet,child_skill:resolve(__dirname,'../../explore-chrome'),
    packet_sha256:sha(packets),plan_sha256:sha(plan),approval_ref,run_id};
  await writeFile(packet,packets);
  await writeFile(join(output,'chrome-plan.json'),plan);
  await writeFile(join(output,'.chrome-plan-approval.json'),JSON.stringify(handoff));
  return handoff;
}

test('same-window tab cannot continue a stopped case or dispatch any action',async () => {
  const handoff=await fixture();
  const url='http://127.0.0.1/fixture';
  const identity={url,timeOrigin:10};
  const calls=[], pages=[];
  const page=(targetId,address)=>({
    context:()=>context,targetId,url:()=>address,isClosed:()=>false,
    evaluate:async()=>identity,
    getByRole:()=>({}),
    locator:selector=>{
      const loc={count:async()=>selector==='#user'?1:2,isVisible:async()=>true,
        innerText:async()=>'test',and:()=>loc,nth:()=>loc};
      return loc;
    }
  });
  const context={
    pages:()=>pages,browser:()=>browser,
    newCDPSession:async p=>({detach:async()=>{},send:async()=>({targetInfo:{
      targetId:p.targetId,browserContextId:'ctx',type:'page',url:p.url()}})}),
    waitForEvent:async(_,options)=>{
      assert.ok(await options.predicate(pages.at(-1)));
      return pages.at(-1);
    }
  };
  const browser={contexts:()=>[context],newBrowserCDPSession:async()=>({detach:async()=>{},
    send:async(method,params)=>{
      if(method==='Browser.getWindowForTarget') return {windowId:41};
      if(method==='Target.createTarget'){
        assert.equal(params.url,'about:blank');assert.equal(params.newWindow,true);
        pages.push(page('tab','about:blank'));
        return {targetId:'tab'};
      }
      assert.equal(method,'Target.closeTarget');
      assert.equal(params.targetId,'tab');
      pages.pop();
    }})};
  const call=async(name,args)=>{
    calls.push(name);
    if(name==='new_page')pages.push(page('first',url));
    return {ref:'m'+calls.length,text:name==='evaluate_script'?JSON.stringify(identity):'1: 合成页 ('+url+') [selected]'};
  };
  const options={handoff,browser,call,tools:['click','take_snapshot']};
  const result=await runChromeBatch(options);
  const [a,b,c]=result.cases;
  assert.equal(a.steps[0].candidates.length,2);
  assert.equal(b.steps.length,0);assert.match(b.reason,/依赖.*A/);
  assert.equal(c.steps.length,0);assert.match(c.reason,/独立.*窗口/);
  assert.deepEqual(pages.map(p=>p.targetId),['first']);
  assert.equal(calls.includes('navigate_page')||calls.includes('click'),false);
  const count=calls.length;
  await assert.rejects(runChromeBatch(options),{code:'EEXIST'});
  assert.equal(calls.length,count);
});

test('approved batch dialog keeps target checks while the document is suspended',async()=>{
  const {EventEmitter}=require('node:events');
  for (const targetChanges of [false,true]) {
    const handoff=await fixture(), file=join(handoff.output,'chrome-plan.json');
    const plan=JSON.parse(await readFile(file)), entry=plan.cases[0];
    const message='查询 T-02';
    const step={step_id:'inspect',intent:message,action:'click',expected_result:'T-02 done',max_actions:1,
      target:{strategy:'snapshot',selector:'#go',name:message,role:'button'},
      native_dialog:{choice:'accept',object:'T-02',type:'confirm',message},
      verify:{visible:{selector:'#result',before_text:'T-02 ready',text:'T-02 done',require_change:true}}};
    plan.cases=[{...entry,steps:[step]}];
    handoff.plan_sha256=sha(JSON.stringify(plan));
    await writeFile(file,JSON.stringify(plan));
    await writeFile(join(handoff.output,'.chrome-plan-approval.json'),JSON.stringify(handoff));
    const url=entry.target_url,identity={url,timeOrigin:5};
    let modal=false,done=false;
    const page=new EventEmitter(),cdp=new EventEmitter(),targetInfo={targetId:'original',type:'page',url};
    const context={pages:()=>[page],newCDPSession:async()=>cdp};
    const browser={contexts:()=>[context],newBrowserCDPSession:async()=>({
      detach:async()=>{},send:async method=>method==='Target.getTargetInfo'
        ?{targetInfo:{...targetInfo,...(targetChanges?{targetId:'other'}:{})}}:{windowId:8}
    })};
    cdp.detach=async()=>{};
    cdp.send=async method=>method==='Target.getTargetInfo'?{targetInfo}:{frameTree:{frame:{id:'f'}}};
    function locator(selector){
      const current={and:()=>current,count:async()=>1,isVisible:async()=>true,
        innerText:async()=>selector==='#user'?'test':done?'T-02 done':'T-02 ready'};
      return current;
    }
    Object.assign(page,{url:()=>url,context:()=>context,isClosed:()=>false,locator,getByRole:()=>({}),
      evaluate:async()=>{assert.equal(modal,false);return identity;}});
    const calls=[];
    const call=async(name,args)=>{
      calls.push(name);
      const ref='m'+calls.length;
      if(name==='take_snapshot')return {ref,text:'uid=3 button "查询 T-02"'};
      if(name==='click'){
        modal=true;
        cdp.emit('Page.javascriptDialogOpening',{message,type:'confirm',url,frameId:'f'});
        return {ref,structuredContent:{dialog:{type:'confirm',message}}};
      }
      if(name==='handle_dialog'){
        assert.deepEqual(args,{pageId:1,action:'accept'});
        done=true;modal=false;
        cdp.emit('Page.javascriptDialogClosed',{result:true,frameId:'f'});
      }
      return {ref,text:name==='evaluate_script'?JSON.stringify(identity):'1: '+url+' [selected]'};
    };
    const result=await runChromeBatch({handoff,browser,call,tools:['click','take_snapshot','handle_dialog']});
    assert.equal(calls.filter(name=>name==='handle_dialog').length,targetChanges?0:1);
    assert.equal(result.cases[0].steps[0].status,targetChanges?'unknown':'passed');
  }
});

test('resume never starts a fresh plan or creates a new window as a substitute',async()=>{
  const handoff=await fixture(),calls=[];
  await assert.rejects(runChromeBatch({handoff,resume:true,call:async tool=>calls.push(tool)}),/E_CHROME_RESUME/);
  assert.deepEqual(calls,[]);
});

// Run the actual case executor and file handoff against two controlled MCP pages.
async function nativeBatch(t,{read=false,tamper,diagnostic=false}={}) {
  const handoff=await fixture(), {output}=handoff;
  t.after(()=>require('node:fs/promises').rm(output,{recursive:true,force:true}));
  const plan=JSON.parse(await readFile(join(output,'chrome-plan.json')));
  plan.cases.length=2;
  for (const [i,item] of plan.cases.entries()) {
    const action=!i && read?'read':'click';
    item.steps=[{step_id:'s'+i,action,intent:'Check site',expected_result:'Site B',object_id:'T-2',
      risk_level:'r0-read-only',verify:{native:true},
      target:{strategy:'semantic',area:'Filter',role:'button',name:'Search'},
      result_checks:[{id:'site',area:'Filter',target:'Site',expected:'B'}]}];
    if (diagnostic && !i) item.steps[0].result_checks.unshift(
      {id:'note',kind:'diagnostic',area:'Filter',target:'Absent',expected:'optional'});
  }
  handoff.plan_sha256=sha(JSON.stringify(plan));
  await writeFile(join(output,'chrome-plan.json'),JSON.stringify(plan));
  await writeFile(join(output,'.chrome-plan-approval.json'),JSON.stringify(handoff));
  const pages=[],clicks=[],url=plan.cases[0].target_url;
  const context={pages:()=>pages,newCDPSession:async p=>({detach:async()=>{},
    send:async()=>({targetInfo:{targetId:p.targetId,type:'page',url}})})};
  const browser={contexts:()=>[context],newBrowserCDPSession:async()=>({
    detach:async()=>{},send:async()=>({windowId:8})})};
  let refId=0;
  const call=async(name,args)=>{
    const ref='m'+(++refId);
    if(name==='new_page'){
      const id=pages.length+1;
      if(id===2 && tamper) await tamper(output);
      pages.push({targetId:'tab'+id,url:()=>url,context:()=>context,isClosed:()=>false,
        evaluate:async()=>({url,timeOrigin:id}),
        locator:()=>({count:async()=>1,isVisible:async()=>true,innerText:async()=>'test'})});
    }
    if(name==='evaluate_script') return {ref,text:JSON.stringify({url,timeOrigin:args.pageId,clear:true})};
    if(name==='take_snapshot'){
      const value=clicks.includes(args.pageId)||read?'B':'A';
      return {ref,text:'uid=1_0 region "Filter"\n  uid=1_1 button "Search"\n  uid=1_2 textbox "Site" value="'+value+'"'};
    }
    if(name==='click') clicks.push(args.pageId);
    return {ref,text:pages.length+': '+url+' [selected]'};
  };
  const options={handoff,project:output,browser,call,tools:['click','take_snapshot','evaluate_script'],
    host:{source:'chrome-devtools-mcp',version:'controlled'}};
  return {options,clicks};
}

test('a fresh native post-action assertion releases the next case without Playwright readback',async t=>{
  const {options,clicks}=await nativeBatch(t);
  const receipt=await runChromeBatch(options);
  assert.deepEqual(receipt.cases.map(c=>c.steps[0]?.status),['passed','passed'],JSON.stringify(receipt.cases));
  assert.deepEqual(clicks,[1,2]);
});

test('a native read uses its post-selection snapshot as the observation',async t=>{
  const {options,clicks}=await nativeBatch(t,{read:true});
  const receipt=await runChromeBatch(options);
  assert.deepEqual(receipt.cases.map(c=>c.steps[0]?.status),['passed','passed']);
  assert.equal(receipt.cases[0].steps[0].dispatch_count,1);
  assert.deepEqual(clicks,[2]);
});

test('missing diagnostic does not erase the bound native predecessor',async t=>{
  const {options,clicks}=await nativeBatch(t,{diagnostic:true});
  const receipt=await runChromeBatch(options);
  assert.deepEqual(receipt.cases.map(c=>c.steps[0]?.status),['passed','passed']);
  assert.deepEqual(clicks,[1,2]);
  assert.equal(receipt.cases[0].steps[0].readback.results[0].status,'unreadable');
});

for (const scenario of ['missing observation','changed original','stale snapshot','other object','wrong page',
  'other attempt','no fact','forged actor','unknown']) {
  test('invalid native handoff still delivers a blocked case without retry: '+scenario,async t=>{
    const {options,clicks}=await nativeBatch(t,{tamper:async output=>{
      const file=join(output,'transfer-1.json');
      const transfer=JSON.parse(await readFile(file));
      const row=transfer.result.steps[0], read=row.readback;
      const seal=join(output,'.chrome-observation-1-s0.sha256');
      if(scenario==='missing observation') return require('node:fs/promises').unlink(seal);
      if(scenario==='changed original') return writeFile(join(output,read.results[0].evidence.file),'[]');
      if(scenario==='stale snapshot') read.native_trace.execution_ref=row.selection_ref;
      if(scenario==='other object') read.object_id='T-3';
      if(scenario==='wrong page') read.binding.pageId=2;
      if(scenario==='other attempt') transfer.proof.attempt_ref='again';
      if(scenario==='no fact') read.results=[];
      if(scenario==='forged actor') read.verification_actor='playwright';
      if(scenario==='unknown') row.status='unknown';
      await writeFile(file,JSON.stringify(transfer));
    }});
    const receipt=await runChromeBatch(options);
    assert.deepEqual(clicks,[1]);
    assert.match(receipt.cases[1].reason,/依赖/);
    assert.deepEqual(receipt.cases[1].steps,[]);
    const load=async name=>JSON.parse(await readFile(join(options.handoff.output,name)));
    const retained=await load('chrome-receipt.json');
    assert.deepEqual(await load('transfer-2.json'),{result:retained.cases[1],proof:retained.transfers[1]});
    assert.equal(retained.transfers[1].actions_started_at,undefined);
    // With no active parent digest, the independent entry still has to
    // authenticate its predecessor against the executor's original files.
    const {runChromeCase}=require('../../explore-chrome/scripts/chrome_step.cjs');
    const direct={...options,...options.handoff,caseIndex:2,bound:{binding:retained.transfers[1].current}};
    await assert.rejects(runChromeCase(direct),/E_CHROME_CASE_DEPENDENCY/);
    await assert.rejects(runChromeBatch(options),{code:'EEXIST'});
    assert.deepEqual(clicks,[1]);
  });
}

test('native write ignores preflight traffic until the checked MCP call',async t=>{
  const {EventEmitter}=require('node:events');
  // Effect reservations live above the run directory.
  const root=await mkdtemp(join(tmpdir(),'native-preflight-'));
  t.after(()=>require('node:fs/promises').rm(root,{recursive:true,force:true}));
  const handoff=await fixture(root),{output}=handoff;
  const file=join(output,'chrome-plan.json'),plan=JSON.parse(await readFile(file));
  const [entry]=plan.cases,url=entry.target_url;
  const step={step_id:'submit',action:'click',intent:'Save',expected_result:'T2 已受理',
    risk_level:'r2-ui-write-test',target:{strategy:'semantic',area:'Filter',role:'button',name:'Save',row:['T2']},
    result_checks:[{id:'receipt',area:'Filter',target:'Receipt',expected:'T2 已受理'}],
    verify:{native:true,write:{level:'accepted',allow_receipt_only:false},response:{origin:new URL(url).origin,
      pathname:'/save',method:'POST',timeoutMs:300,object:{source:'json',key:'task',value:'T2'},
      business:{key:'accepted',value:true}}}};
  plan.cases=[{...entry,steps:[step]}];
  handoff.plan_sha256=sha(JSON.stringify(plan));
  await writeFile(file,JSON.stringify(plan));
  await writeFile(join(output,'.chrome-plan-approval.json'),JSON.stringify(handoff));
  const page=new EventEmitter(),identity={url,timeOrigin:5};
  const context={pages:()=>[page],newCDPSession:async()=>({detach:async()=>{},
    send:async()=>({targetInfo:{targetId:'original',type:'page',url}})})};
  const browser={contexts:()=>[context],newBrowserCDPSession:async()=>({
    detach:async()=>{},send:async()=>({windowId:8})})};
  let clicks=0,sequence=0,preflight=0,hit=false;
  function emit(accepted) {
    const req={url:()=>new URL('/save',url).href,method:()=>'POST',frame:()=>page,
      redirectedFrom:()=>null,postData:()=>JSON.stringify({task:'T2'})};
    page.emit('request',req);
    page.emit('response',{request:()=>req,status:()=>200,ok:()=>true,json:async()=>({task:'T2',accepted})});
    page.emit('requestfinished',req);
  }
  Object.assign(page,{url:()=>url,context:()=>context,isClosed:()=>false,mainFrame:()=>page,
    evaluate:async()=>identity,locator:()=>({count:async()=>1,isVisible:async()=>true,innerText:async()=>{
      if (hit && !clicks) {preflight++;emit(false);}
      return 'test';
    }})});
  const call=async(name,args)=>{
    const ref='m'+(++sequence);
    if(name==='evaluate_script'){
      if (args.args) hit=true;
      return {ref,text:JSON.stringify({...identity,clear:true})};
    }
    if(name==='take_snapshot') return {ref,text:'uid=1_1 region "Filter"\n  uid=1_2 row "T2"\n'+
      '    uid=1_3 cell "T2"\n    uid=1_4 button "Save"\n  uid=1_6 status "Receipt" value="'+
      (clicks?'T2 已受理':'ready')+'"'};
    if(name==='click') {clicks++;emit(true);}
    return {ref,text:'1: '+url+' [selected]'};
  };
  const batch=await runChromeBatch({handoff,project:output,browser,call,tools:['click','take_snapshot','evaluate_script'],
    host:{source:'chrome-devtools-mcp',version:'controlled'}});
  const [row]=batch.cases[0].steps;
  assert.deepEqual([preflight,clicks],[1,1],row.reason);
  assert.deepEqual(row.readback.interface_result.events.map(e=>e.accepted),[true]);
  assert.equal(row.readback.interface_result.status,'passed');
});

test('Chrome batch rejects a later read_hint before opening any case',async()=>{
  const handoff=await fixture(),file=join(handoff.output,'chrome-plan.json');
  const plan=JSON.parse(await readFile(file));
  plan.cases.at(-1).steps[0].result_checks=[{id:'item',read_hint:'Only the first result'}];
  const raw=JSON.stringify(plan);
  handoff.plan_sha256=sha(raw);
  await writeFile(file,raw);
  await writeFile(join(handoff.output,'.chrome-plan-approval.json'),JSON.stringify(handoff));
  let calls=0;
  await assert.rejects(runChromeBatch({handoff,call:async()=>{calls++;}}),/read_hint/);
  assert.equal(calls,0);
});
