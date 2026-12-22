'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'),os=require('node:os'),path=require('node:path');
const {runExplorationStage}=require('../scripts/exploration_stage.cjs');

for(const required of [true,false]) test('only protect indispensable first read, isolate log metadata: '+required,async t=>{
  const outputRoot=fs.mkdtempSync(path.join(os.tmpdir(),'onsite-'));
  t.after(()=>fs.rmSync(outputRoot,{recursive:true,force:true}));
  const actual={name:'T-07',step_id:'other',status:'approved',point:'elsewhere',message:'business response'};
  let clicks=0;
  const page={context:()=>({}),frames:()=>[],screenshot:async()=>Buffer.alloc(0),
    locator:()=>({count:async()=>1,isVisible:async()=>true,innerText:async()=>actual.name})};
  class Adapter { async aiQuery(){return actual;} async aiTap(){clicks++;} }
  const step={step_id:'B03',operation:'aiQuery',action:'Read task',target:'T-07',phase:'control',
    ...(required && {evidence_required:'original-page'}),expect:{selector:'#task',text:actual.name}};
  const delivery=await runExplorationStage({runId:'onsite',outputRoot,page,PlaywrightAgent:Adapter,
    cases:[{id:'first',usesStagePage:true,steps:[step,
      {...step,step_id:'later',operation:'aiTap',action:'Leave detail',target:'Leave'}]}]});
  const [item]=JSON.parse(fs.readFileSync(delivery.observations)).cases;
  assert.equal(clicks,required?0:1);
  if(!required) {
    assert.equal(item.steps.length,2);
    const [read]=item.steps;
    assert.equal(read.images[0].onsite.decision,'missing');
    assert.deepEqual(read.model_observation,actual);
    assert.equal(read.readback.actual,actual.name);
    return;
  }
  assert.equal(item.stopped_before,'later');
  assert.equal(item.steps.length,1);
  const [read]=item.steps;
  assert.equal(read.status,'passed');
  assert.equal(read.step_id,'B03');
  assert.deepEqual(read.model_observation,actual);
  assert.equal(read.readback.actual,actual.name);
  assert.equal(read.images[0].onsite.decision,'pause');
  assert.match(fs.readFileSync(delivery.report_html,'utf8'),/整页待补/);
});
