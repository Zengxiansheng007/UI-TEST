'use strict';
const {test} = require('node:test');
const assert = require('node:assert/strict');
const {mkdtemp, writeFile, readFile} = require('node:fs/promises');
const {tmpdir} = require('node:os');
const {join,resolve} = require('node:path');
const {createHash} = require('node:crypto');
const {runChromeBatch} = require('../scripts/chrome_batch.cjs');
const sha = b => createHash('sha256').update(b).digest('hex');

async function fixture() {
  const output = await mkdtemp(join(tmpdir(),'chrome-batch-'));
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
    observation_skill:resolve(__dirname,'../../explore'),packet_sha256:sha(packets),plan_sha256:sha(plan),approval_ref,run_id};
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
