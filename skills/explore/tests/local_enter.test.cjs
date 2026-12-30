'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
const {connection}=require('../scripts/model_destination.cjs');

test('focused Enter has a fresh local capture only, with no model client or stale viewport',async()=>{
  const step={step_id:'body',kind:'press_key',key:'Enter',focused:true,id:'line',intent:'same textarea'};
  const scope={project:'test',environment:'test',viewport:'poc-business-viewport+adjacent-rows+display-names',data:'demo'};
  const decision={decisions:[{allowed:true,step_id:'body',scope}]};
  let stamp=11,captures=0,verified=0,blocked=false,change=false;
  const page={mainFrame:()=>({evaluate:async()=>stamp})};
  const poc={scope:{source:'confirmed-test-data',environment:'test',product:'test'},inspect:async()=>{
    if(blocked)throw Error('authentication surface');
    verified++;
  },clean:async target=>assert.equal(target,step.intent)};
  const sdk={interface:{underlyingPage:page,async screenshotBase64(){
    captures++;if(change)stamp++;return 'data:image/jpeg;base64,YQ==';
  }}};
  const model=connection({decision,page,poc,modelService:{}});
  model.bind(sdk);
  const shot=()=>sdk.interface.screenshotBase64();
  await assert.rejects(shot,/VIEWPORT/);
  assert.equal(await model.localEnter(step,async()=>{
    await assert.rejects(model.options.createOpenAIClient({}, {baseURL:'https://locate.invalid/v1'}),/CLIENT/);
    return shot();
  }),'data:image/jpeg;base64,YQ==');
  assert.ok(verified>=3);
  assert.equal(captures,1);
  await assert.rejects(shot,/VIEWPORT/);
  for(const change of [{write:'submit'},{kind:'click'},{key:'Tab'},{focused:false},{step_id:'absent'}]){
    await assert.rejects(model.localEnter({...step,...change},shot),/E_MIDSCENE_MODEL_/);
  }
  blocked=true;
  await assert.rejects(model.localEnter(step,shot),/SURFACE/);
  assert.equal(captures,1);
  blocked=false;change=true;
  await assert.rejects(model.localEnter(step,shot),/SURFACE/);
  await assert.rejects(shot,/VIEWPORT/);
});
