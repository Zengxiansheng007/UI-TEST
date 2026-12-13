'use strict';
const assert = require('node:assert/strict');
const test = require('node:test');
const {runChromeStep} = require('../scripts/chrome_step.cjs');

async function run(mode='choose') {
  const events=[];
  const target={strategy:'snapshot',selector:'#task',role:'button',name_prefix:'Review '};
  const step={step_id:'inspect',intent:'Review task',expected_result:'ok',action:'click',target,
    verify:{visible:{selector:'#out',text:'ok',before_text:'new'}}};
  const binding={pageId:17,targetId:'one',url:'http://127.0.0.1/',timeOrigin:9};
  let selected=false;
  const bound={binding,
    async assertCurrent(){if (selected && mode==='swap') throw Error('E_CHROME_PAGE_CHANGED');},
    async assertTarget(actual){return actual.name==='Review T2' && !(selected && mode==='gone');},
    async assertBefore({selector}){if(selected && mode==='different')throw Error('E_CHROME_PRECONDITION');
      return {verification_actor:'playwright',selector,actual:'new'};},
    async begin(){return {cancel:async()=>{},finish:async()=>{
      events.push('readback');return {status:'passed',verification_actor:'playwright',binding};}};},
    async watchFeedback(){events.push('baseline');return {mark:async()=>{},close:async()=>({
      coverage:{},events:[{text:'flash'}]})};},
    beginSignals(){events.push('listen');return ()=>({signals:[]});}
  };
  const chooseTarget=async context=>{
    events.push('choose');
    assert.equal(context.snapshot.ref,'snapshot1');
    assert.equal(context.pageId,17);
    selected=true;
    context.step.action='fill';
    return {uid:mode==='foreign'?'3':'2',basis:'Current review task T2'};
  };
  const call=async (tool,args)=>{
    if(tool==='take_snapshot'){
      events.push('snapshot');
      return {ref:'snapshot'+events.length,text:'uid=2 button "Review T2"\nuid=3 button "Send"'+
        (mode==='duplicate'?'\nuid=9 button "Review T2"':'')};
    }
    events.push(tool);
    assert.deepEqual(args,{pageId:17,uid:'2'});
    return {ref:'click-1'};
  };
  const row=await runChromeStep({step,bound,call,chooseTarget:mode==='missing'?undefined:chooseTarget,
    tools:['click','take_snapshot']});
  return {row,events};
}

test('interactive selection uses the monitored dispatch and same-page readback',async()=>{
  const {row,events}=await run();
  assert.equal(row.status,'passed',row.reason);
  assert.equal(row.locator.choice.basis,'Current review task T2');
  assert.equal(row.locator.choice.name,'Review T2');
  assert.equal(row.action_receipt_ref,'click-1');
  assert.equal(row.readback.verification_actor,'playwright');
  assert.equal(row.feedback.events[0].text,'flash');
  assert.deepEqual(row.technical.signals,[]);
  assert.deepEqual(events,['snapshot','choose','snapshot','baseline','listen','click','readback']);
});
for(const mode of ['foreign','swap','gone','different','duplicate','missing'])
  test('no interactive dispatch on '+mode,async()=>{
    const {row,events}=await run(mode);
    assert.equal(row.status,'blocked');
    assert.ok(!events.includes('click'));
  });

