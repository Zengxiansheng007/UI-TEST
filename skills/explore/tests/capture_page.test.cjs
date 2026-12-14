'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'),os=require('node:os'),path=require('node:path');
const {runExplorationStage}=require('../scripts/exploration_stage.cjs');

test('approved model view remains separate from full pages, failed evidence never replaces a read',async t=>{
  const outputRoot=fs.mkdtempSync(path.join(os.tmpdir(),'page-'));
  t.after(()=>fs.rmSync(outputRoot,{recursive:true,force:true}));
  const captures=[];
  const page={context:()=>({}),frames:()=>[],screenshot:async options=>{
    captures.push(options.fullPage);
    return Buffer.alloc(0);
  },locator:()=>({count:async()=>1,isVisible:async()=>true,innerText:async()=> 'A7'})};
  class Adapter {
    constructor(p,options){assert.equal(options.screenshotShrinkFactor,1);assert.equal(p,page);}
    async aiQuery(){return 'A7';}
  }
  const read={step_id:'check',action:'Read ticket',target:'Ticket number',phase:'control',
    operation:'aiQuery',expect:{selector:'#ticket',text:'A7'}};
  const d=await runExplorationStage({outputRoot,runId:'full-page',page,PlaywrightAgent:Adapter,
    cases:[{id:'ticket',usesStagePage:true,steps:[read]}]});
  const [step]=JSON.parse(fs.readFileSync(d.observations)).cases[0].steps;
  assert.equal(step.readback.actual,'A7');
  assert.equal(step.images[0].full_page,true);
  assert.ok(captures.includes(true));
  assert.equal(step.images[0].object_ref,'Ticket number');
  assert.ok(step.images[0].requested_at);
  assert.ok(step.images[0].missing_reason);
  assert.ok(fs.readFileSync(d.report_html,'utf8').includes('整页待补'));
});

for (const mode of ['identity','source','measure','repair','linked','shot','normal','retake']) {
  test('capture rechecks the current read grant: '+mode,async t=>{
    const {runPageSteps}=require('../scripts/page_actions.cjs');
    const {caseCapture}=require('../scripts/stage_capture.cjs');
    const {pocBoundary}=require('../../ui-test/scripts/poc_boundary.cjs');
    const {png,dimensions,reviewPage}=require('../../explore-chrome/tests/page_sample.cjs');
    const output=fs.mkdtempSync(path.join(os.tmpdir(),'capture-grant-'));
    t.after(()=>fs.rmSync(output,{recursive:true,force:true}));
    const scope={entry:'https://sample.invalid/',effect:'read'};
    const grant={step_id:'check',allowed:true,scope};
    const step={step_id:'check',action:'Check',target:'state',operation:'read',phase:'test',
      permission:scope,expect:{selector:'#state',text:'ready'}};
    let disposed=false,shots=0,result;
    const late=[];
    function event(name){
      if (!grant.allowed) late.push(name);
      if (mode===name) Object.assign(grant,{allowed:false,revoked_by:'user'});
    }
    const page={
      url:()=>scope.entry,
      evaluateHandle:async()=>{
        let end;
        const pending=new Promise(resolve=>{end=resolve;});
        const monitor={started_ms:1,baseline:[],read:()=>pending,mark:()=>2,stop:()=>{
          end({closed:true,events:[]});return {ended_ms:3,limits:[]};
        }};
        return {evaluate:async(fn,args)=>fn(monitor,args),dispose:async()=>{disposed=true;}};
      },
      evaluate:async()=>{if(disposed)event('identity');return {url:scope.entry,timeOrigin:7};},
      frames:()=>{event('frames');return [{evaluate:async()=>{event('surface');return ['ready'];},locator:()=>({})}];},
      mainFrame:()=>({evaluate:async()=>{event('measure');return dimensions;}}),
      locator:()=>({count:()=>1,isVisible:()=>true,innerText:()=>'ready'}),
      screenshot:async()=>{
        event('shot');shots++;
        if (['repair','retake'].includes(mode)&&shots===1) throw Error('fixture');
        return png;
      }
    };
    const id={source:'confirmed-test-data',environment:'test',project_group:'sample',system:'state',product:'sample'};
    const poc=mode==='source'?pocBoundary({credentialFree:()=>true,currentPoc:async()=>{
      if(disposed) event('source');
      return {poc:id,surface:'business'};
    }},page,id):undefined;
    const row={run_id:'isolated',case_id:'one',branch_id:'sample',attempt_ref:'read',steps:[]};
    const take=caseCapture(row,output,[],undefined,{poc,
      reviewPage:value=>{event('review');return reviewPage(value);},
      repairPage:async()=>{event('repair');return {repair:'capture only'};}});
    const linked=mode==='linked'?{guard:async()=>{},after:async()=>event('linked')}:undefined;
    await runPageSteps({page,poc,linked,decision:{decisions:[grant]},steps:[step],stop:()=>{},
      capture:(target,item,moment)=>take(target,item,moment),record:item=>result=item});
    assert.equal(result.readback.actual,'ready');
    assert.deepEqual(late,[],'no capture after withdrawal');
    const images=row.steps[0].images;
    if(['normal','retake'].includes(mode)){
      assert.equal(result.status,'passed');
      assert.equal(shots,mode==='normal'?1:2);
      assert.ok(images.at(-1).path);
    }else{
      assert.equal(result.status,'blocked');
      assert.match(result.reason,/E_CONSENT_REVOKED/);
      assert.equal(shots,['repair','shot'].includes(mode)?1:0);
      assert.ok(images.every(image=>image.missing_reason&&!image.path));
    }
  });
}

for (const point of ['blocked','unknown']) test('stage fallback rechecks a revoked '+point+' capture',async t=>{
  const {caseCapture}=require('../scripts/stage_capture.cjs');
  const output=fs.mkdtempSync(path.join(os.tmpdir(),'stopped-capture-'));
  t.after(()=>fs.rmSync(output,{recursive:true,force:true}));
  const row={steps:[],case_id:'one',run_id:'isolated',attempt_ref:'r',branch_id:'b'};
  const grant={allowed:false,revoked_by:'fixture',step_id:'send'};
  const take=caseCapture(row,output,[],undefined,{decision:{decisions:[grant]}});
  const step={step_id:'send',action:'Send',status:point,dispatch_count:1,
    ...(point==='unknown'&&{write_state:'write_outcome_unknown'})};
  let calls=0;
  const image=await take({isClosed:()=>{calls++;return false;}},step,
    {point,object_ref:'sample',observation:'stopped'});
  assert.equal(calls,0);
  assert.match(image.missing_reason,/许可/);
  assert.equal(row.steps[0].write_state,step.write_state);
  assert.deepEqual(fs.readdirSync(output),[]);
});
