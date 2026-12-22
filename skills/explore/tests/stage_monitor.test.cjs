'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'),os=require('node:os'),path=require('node:path');
const {EventEmitter}=require('node:events');
const {runExplorationStage}=require('../scripts/exploration_stage.cjs');

// An offline adapter for the Playwright page boundary. No SDK or browser actions.
function fixture(t) {
  const outputRoot=fs.mkdtempSync(path.join(os.tmpdir(),'monitor-stage-'));
  t.after(()=>fs.rmSync(outputRoot,{recursive:true,force:true}));
  const page=new EventEmitter();
  const {dimensions,png,reviewPage}=require('../../explore-chrome/tests/page_sample.cjs');
  const identity={url:'https://sample.invalid/',timeOrigin:7};
  const calls=[];
  const btn={count:async()=>1,isVisible:async()=>true,innerText:async()=> 'done',
    click:async()=>calls.push('script'),ariaSnapshot:async()=>'- button "Show details"',
    getByRole:()=>btn,nth:()=>btn,and:()=>btn,or:()=>btn};
  Object.assign(page,{context:()=>({}),mainFrame:()=>page,frames:()=>[page],locator:()=>btn,
    getByRole:()=>btn,url:()=>identity.url,screenshot:async()=>png,
    evaluate:async fn=>String(fn).includes('document.scrollingElement')?dimensions:{...identity},
    evaluateHandle:async()=>{
      let release;
      const end=new Promise(resolve=>{release=resolve;});
      const api={started_ms:1,baseline:[],mark:()=>2,read:()=>end,
        stop:()=>{release({closed:true,events:page.events||[]});page.events=[];return {ended_ms:350,limits:[]};}};
      return {evaluate:async(fn,arg)=>fn(api,arg),dispose:async()=>{}};
    }});
  class Agent {
    constructor(active,options){assert.equal(active,page);assert.equal(options.screenshotShrinkFactor,1);}
    async aiTap(name){calls.push(name);await page.effect?.(name);}
    async aiQuery(){return 'read only';}
  }
  const step={step_id:'query',phase:'test',operation:'aiTap',target:'Query',action:'Query',
    observe:{visible:{selector:'#result',text:'done',timeoutMs:120}},expected_result:'done'};
  async function stage(cases,options={}) {
    const delivery=await runExplorationStage({page,PlaywrightAgent:Agent,outputRoot,runId:'check',cases,reviewPage,...options});
    return {...delivery,...JSON.parse(fs.readFileSync(delivery.observations))};
  }
  return {page,calls,step,stage,identity};
}

test('original prohibition, 300 ms alert and interactive safe next action survive one stage',async t=>{
  const {page,calls,step,stage}=fixture(t);
  page.effect=name=>{
    if(name!=='Query')return;
    const e={node:1,source:null,channel:0};
    page.events=[{...e,text:'error',visible:true,at_ms:5,change:'added'},
      {...e,text:'',visible:false,at_ms:305,change:'removed'}];
  };
  step.feedback={channels:[{kind:'toast',selector:'.toast',severity:'error'}]};
  const next={...step,step_id:'detail',target:'Use chosen button',interactive:{selector:'#panel',role:'button',name_prefix:'Show'}};
  const original_case={case_id:'a',steps:[{step_id:'query',expected_result:'全程无报错'},{step_id:'detail',expected_result:'done'}]};
  const result=await stage([{id:'a',usesStagePage:true,original_case,steps:[step,next]}],{
    chooseTarget:({candidates})=>({uid:candidates[0].uid,basis:'The current details button'})});
  const [c]=result.cases,[first,second]=c.steps;
  assert.deepEqual(calls,['Query','Show details']);
  assert.equal(first.action_actor,'midscene-substitute');
  assert.equal(first.verification_actor,'playwright');
  assert.equal(first.monitoring.feedback.status,'detected');
  assert.equal(first.findings[0].status,'failed');
  assert.equal(first.findings[0].duration_ms,300);
  assert.equal(second.monitoring.required,true);
  assert.equal(second.monitoring.technical.status,'clear');
  assert.equal(second.readback.document.before.timeOrigin,7);
  assert.equal(c.attempt_progress,'complete');
  assert.equal(c.final_passed,false);
  assert.match(fs.readFileSync(result.report_html,'utf8'),/midscene-substitute/);
  assert.equal(page.eventNames().length,0);
});


test('a declared actor and success text never turn a callback into page coverage',async t=>{
  const {stage}=fixture(t);
  const result=await stage([{id:'import',run(record){record({action:'Query',action_actor:'midscene',
    verification_actor:'playwright',status:'passed',monitoring:{source:'standard'},actual_result:'ok'});}}]);
  const c=result.cases[0], s=c.steps[0];
  assert.equal(c.status,'blocked');
  assert.equal(s.action_actor,'external');
  assert.equal(s.monitoring.source,'conflict');
  assert.equal(s.monitoring.feedback.status,'missing');
  assert.equal(s.monitoring.technical.status,'missing');
  assert.doesNotMatch(fs.readFileSync(result.report_html,'utf8'),/标准步骤回执/);
});

test('a read-only model cannot claim an action and a gap cannot prove a required absence',async t=>{
  const {page,step,stage}=fixture(t);
  page.evaluateHandle=undefined;
  page.on=undefined;
  const plain={...step,operation:'aiQuery',phase:'control',observe:undefined,expect:{selector:'#form',visible:true}};
  const result=await stage([{id:'probe',usesStagePage:true,steps:[plain]},
    {id:'required',usesStagePage:true,steps:[{...plain,expected_result:'无报错'}]}]);
  const [a,b]=result.cases;
  assert.equal(a.steps[0].observation_actor,'midscene-substitute');
  assert.equal(a.steps[0].action_actor,'none');
  assert.equal(a.steps[0].monitoring.kind,'read');
  assert.equal(a.steps[0].monitoring.feedback.status,'missing');
  assert.equal(a.steps[0].monitoring.technical.status,'missing');
  assert.equal(a.final_passed,true);
  assert.equal(b.final_passed,false);
  assert.equal(b.steps[0].monitoring.verdict,'insufficient');
  assert.deepEqual(result.summary,{completed:2,passed:1,total:2});
});

test('same URL document replacement invalidates readback and dependent steps',async t=>{
  const {page,calls,step,stage,identity}=fixture(t);
  page.effect=()=>{identity.timeOrigin++;};
  const result=await stage([{id:'replace',usesStagePage:true,steps:[step,{...step,step_id:'next'}]}]);
  const c=result.cases[0],s=c.steps[0];
  assert.deepEqual(calls,['Query']);
  assert.equal(s.readback.document.after.timeOrigin,8);
  assert.match(s.reason,/page changed/);
  assert.equal(s.monitoring.feedback.status,'partial');
  assert.equal(s.monitoring.technical.status,'partial');
  assert.equal(c.stopped_before,'next');
  assert.equal(c.final_passed,false);
});

function write(id,level) {
  return {visible:{selector:'#result',text:id+(level==='rejected'?' rejected':' accepted'),require_change:true,
    before_text:'idle',timeoutMs:250},response:{origin:'https://sample.invalid',pathname:'/save',method:'POST',
      object:{key:'id',source:'json',value:id},business:{key:'accepted',value:level==='accepted'},timeoutMs:120},
    write:{level,allow_receipt_only:true,...(level==='rejected'?{required:['unchanged']}:{})}};
}
function natural(page,id) {
  const req={frame:()=>page,method:()=>'POST',url:()=>'https://sample.invalid/save',
    redirectedFrom:()=>null,postData:()=>JSON.stringify({id})};
  page.emit('request',req);
  return ()=>{
    page.emit('response',{request:()=>req,status:()=>200,ok:()=>true,json:async()=>({id,accepted:false,unchanged:true})});
    page.emit('requestfinished',req);
  };
}

test('correct refusal and late response preserve the original receipt and stop revoked dependencies',async t=>{
  const {page,calls,step,stage}=fixture(t);
  let state='idle',late;
  page.locator=()=>({count:async()=>1,isVisible:async()=>true,innerText:async()=>state});
  page.effect=name=>{
    if(name==='Invalid'){state='A rejected';natural(page,'A')();}
    if(name==='Reset')state='idle';
    if(name==='Save'){state='B accepted';late=natural(page,'B');}
    if(name==='Details'){state='details';late();}
  };
  const steps=[
    {...step,step_id:'invalid',target:'Invalid',observe:write('A','rejected')},
    {...step,step_id:'reset',target:'Reset',observe:{visible:{selector:'#result',text:'idle'}}},
    {...step,step_id:'save',target:'Save',observe:write('B','accepted')},
    {...step,step_id:'read',target:'Details',observe:{visible:{selector:'#result',text:'details'}}},
    {...step,step_id:'next',target:'Never'}];
  const result=await stage([{id:'save',usesStagePage:true,steps}]);
  const [invalid,,save,read,next]=result.cases[0].steps;
  assert.equal(invalid.write_result.acceptance,'rejected');
  assert.equal(invalid.write_result.required.unchanged,'passed');
  assert.equal(invalid.status,'passed');
  assert.ok(invalid.findings.every(f=>f.status==='note'));
  assert.equal(save.interface_result.events[0].transport,'pending');
  assert.equal(save.write_result.acceptance,'accepted');
  assert.equal(save.findings.find(f=>f.source==='迟到自然响应').observed_step_id,'read');
  assert.equal(read.technical.late_responses[0].source_step_id,'save');
  assert.equal(next.status,'blocked');
  assert.deepEqual(calls,['Invalid','Reset','Save','Details']);
  assert.equal(page.eventNames().length,0);
});

test('unconfirmed SDK timeout during a write preserves coverage and never retries',async t=>{
  const {page,calls,step,stage}=fixture(t);
  page.locator=()=>({count:async()=>1,isVisible:async()=>true,innerText:async()=>'idle'});
  page.effect=()=>{throw Error('timeout DO_NOT_REPORT');};
  const result=await stage([{id:'save',usesStagePage:true,steps:[
    {...step,observe:write('A','accepted')},{...step,step_id:'again'}]}]);
  const c=result.cases[0],s=c.steps[0];
  assert.equal(s.write_state,'write_outcome_unknown');
  assert.equal(s.status,'unknown');
  assert.equal(s.interval.termination,'timeout');
  assert.equal(s.feedback.coverage.termination,'timeout');
  assert.equal(s.dispatch_outcome,'unconfirmed');
  assert.equal(c.stopped_before,'again');
  assert.equal(calls.length,1);
  assert.equal(page.eventNames().length,0);
  assert.doesNotMatch(JSON.stringify(s),/DO_NOT_REPORT/);
});


test('fatal host interruption cannot authorize a later independent case',async t=>{
  const {stage,calls,step}=fixture(t);
  const cases=[{id:'broken',run(){throw Error('host unavailable');}},
    {id:'independent',usesStagePage:true,dependsOn:[],steps:[step]}];
  await assert.rejects(stage(cases),error=>{
    assert.equal(error.cause.message,'host unavailable');
    const rows=JSON.parse(fs.readFileSync(error.delivery.observations)).cases;
    assert.match(rows[1].reason,/Batch stopped/);
    return true;
  });
  assert.deepEqual(calls,[]);
});

test('standalone Midscene delivers without the Chrome route installed',async t=>{
  const {page,step}=fixture(t);
  const root=fs.mkdtempSync(path.join(os.tmpdir(),'only-m-'));
  t.after(()=>fs.rmSync(root,{recursive:true,force:true}));
  const skills=path.resolve(__dirname,'../..');
  for (const name of ['ui-test','explore','execution-report','evidence','run-catalog','checkpoint-schema','checkpoint-runtime','playwright-run','artifact-governance','review','assets','plan','verify','script-build']) {
    const source=path.join(skills,name), dest=path.join(root,name);
    fs.mkdirSync(dest);
    fs.copyFileSync(path.join(source,'SKILL.md'),path.join(dest,'SKILL.md'));
    for (const folder of ['scripts','references','assets']) {
      const prefix=path.join(source,folder);
      if (!fs.existsSync(prefix)) continue;
      for (const item of fs.readdirSync(prefix,{recursive:true})) {
        const to=path.join(dest,folder,item);
        const from=path.join(prefix,item);
        if (fs.statSync(from).isDirectory()) continue;
        fs.mkdirSync(path.dirname(to),{recursive:true});
        fs.copyFileSync(from,to);
      }
    }
  }
  const stage=require(path.join(root,'explore/scripts/exploration_stage.cjs'));
  const {reviewPage}=require('../../explore-chrome/tests/page_sample.cjs');
  const prior=process.env.UI_TEST_SUITE;
  process.env.UI_TEST_SUITE=path.join(root,'ui-test');
  try {
    const result=await stage.runExplorationStage({outputRoot:path.join(root,'project'),runId:'solo',page,reviewPage,
      cases:[{id:'solo',usesStagePage:true,steps:[{...step,operation:'read'}]}]});
    assert.equal(fs.existsSync(result.report_html),true);
    assert.equal(JSON.parse(fs.readFileSync(result.observations)).cases[0].steps[0].status,'passed');
  } finally {
    if(prior===undefined) delete process.env.UI_TEST_SUITE;
    else process.env.UI_TEST_SUITE=prior;
  }
});

test('a read-only menu may relocate once before dispatch, never after changing page or dispatch',async t=>{
  for(const fault of ['late','absent','changed','unapproved','unconfirmed']) {
    const {page,step,calls,identity}=fixture(t);
    let scans=0;
    const target=page.locator();
    target.ariaSnapshot=async()=>{
      scans++;
      if (fault==='changed') identity.timeOrigin++;
      return scans===1 || fault==='absent'?'- button "closed"':'- button "Show details"';
    };
    const observe=require('../scripts/stage_monitor.cjs').monitorCase(page,path.resolve(__dirname,'../../ui-test/scripts/observer'));
    const s={...step,observe:undefined,interactive:{selector:'#menu',role:'button',name_prefix:'Show'},
      permission:{effect:'read',recovery:fault==='unapproved'?'stop':'relocate-once'}};
    const row={};
    const run=()=>observe(s,row,({candidates})=>({uid:candidates[0].uid,basis:'sole option'}),
      async name=>{calls.push(name);if(fault==='unconfirmed')throw Error('timeout');},
      undefined,undefined,undefined,undefined,async()=>{});
    if (fault==='late') await run();
    else await assert.rejects(run(),fault==='changed'?/page changed/:fault==='unconfirmed'?/timeout/:/target/);
    assert.equal(scans,['changed','unapproved'].includes(fault)?1:2);
    assert.deepEqual(calls,['late','unconfirmed'].includes(fault)?['Show details']:[]);
    if (scans===2) assert.equal(row.relocation.dispatched_before,false);
  }
});

// Exercise the dispatch ordering with local SDK-shaped records only.
test('required baseline runs before one planned action and no ambiguous baseline arms it',async t=>{
  const {runPageSteps}=require('../scripts/page_actions.cjs');
  t.mock.method(require('../scripts/stage_monitor.cjs'),'agentSource',()=> 'midscene');
  t.mock.method(require('../scripts/first_consent.cjs'),'assertCurrent',()=>({}));
  t.mock.method(require('../scripts/model_destination.cjs'),'connection',()=>({
    bind(){},verifyPoint(){},run:(_,fn)=>fn(),
    insight:async(s,m,demand,fn)=>({value:await fn(),request_id:require('node:crypto').randomUUID()})
  }));
  for (const controls of [2,1]) {
    const {page,calls,step}=fixture(t);
    const output=fs.mkdtempSync(path.join(os.tmpdir(),'native-before-'));
    t.after(()=>fs.rmSync(output,{recursive:true,force:true}));
    class OfflineAgent {
      constructor(page,options) {
        this.interface={underlyingPage:page,onBeforeInvokeAction:options.beforeInvokeAction};
        this.dump={sdkVersion:'1.17.7',executions:[]};
      }
      insight(subType,dataDemand,output){
        const id=String(calls.push(subType));
        const task={taskId:'t'+id,type:'Insight',subType,status:'finished',param:{dataDemand},output};
        this.dump.executions.push({id,tasks:[task]});
      }
      async aiQuery(demand){
        const value=calls.includes('Tap')?'new':'old';
        const data={controls,area:'Panel',label:'Name',ready:true,value};
        this.insight('Query',demand,data);
        return data;
      }
      async aiTap(){
        await this.interface.onBeforeInvokeAction('Tap',{});
        const time=Date.now();
        calls.push('Tap');
        this.dump.executions.push({id:'tap',tasks:[
          {type:'Planning',subType:'Locate',status:'finished',taskId:'loc',
           timing:{callAiStart:time,callAiEnd:time}},
          {type:'Action Space',subType:'Tap',status:'finished',taskId:'act',
           timing:{callActionStart:time,callActionEnd:time}}]});
      }
      async aiAssert(demand){this.insight('Assert',demand,true);return {pass:true};}
    }
    const item={...step,observe:undefined,permission:{effect:'read'},result_checks:[
      {id:'name',area:'Panel',target:'Name',expected:'new',require_change:true}]};
    const rows=[];
    await runPageSteps({page,output,PlaywrightAgent:OfflineAgent,
      identity:{run_id:'r',case_id:'c',branch_id:'main',attempt_id:'1'},steps:[item],
      original:{version:'1.3',steps:[item]},decision:{decisions:[{step_id:item.step_id,allowed:true,scope:{}}]},
      modelService:{verifyHit(){}},capture:async()=>{},stop(){},record:r=>rows.push(r)});
    assert.equal(rows.length,1);
    assert.deepEqual(calls,controls===1?['Query','Tap','Query','Assert']:['Query']);
    assert.equal(rows[0].status,controls===1?'passed':'blocked',rows[0].reason);
    assert.equal(rows[0].dispatch_count,controls===1?1:undefined);
  }
});
