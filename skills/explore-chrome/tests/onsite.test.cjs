'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
const {sample}=require('./chain_sample.cjs');
const {runChromeCase}=require('../scripts/chrome_step.cjs');
const {savePage}=require('../scripts/page_evidence.cjs');

test('a failed pre-submit original pauses only this attempt before reservation or click',async()=>{
  await sample('link-visual',null,async({options,clicks})=>{
    const page={frames:()=>[],screenshot:async()=>Buffer.alloc(0)};
    options.bound.capturePage=(root,image,config)=>savePage(page,root,image,config);
    const result=await runChromeCase(options);
    assert.deepEqual(clicks,[]);
    const [step]=result.steps;
    assert.equal(step.status,'blocked');
    assert.equal(step.dispatch_count,0);
    assert.equal(step.claim,undefined);
    assert.match(result.reason,/整页/);
    assert.match(step.pages[0].missing_reason,/无有效/);
    assert.equal(step.pages[0].point,'pre_submit');
    assert.equal(step.pages[0].onsite.decision,'pause');
  });
});

const {synthetic}=require('./page_sample.cjs');

test('auxiliary failures do not consume another write or stop a verified chain',async()=>{
  await sample('link',null,async({options,clicks})=>{
    const page={frames:()=>[],evaluate:async()=>({width:640,height:900,origin:100}),
      screenshot:async()=>synthetic(2,39)};
    options.bound.capturePage=(root,image,config)=>savePage(page,root,image,config);
    const result=await runChromeCase(options);
    assert.deepEqual(clicks,['送审','审核','发送']);
    const [step]=result.steps;
    assert.equal(step.status,'passed');
    assert.equal(step.dispatch_count,1);
    assert.deepEqual(step.pages.map(i=>i.point),['pre_submit','receipt','final']);
    assert.ok(step.pages.every(i=>i.onsite.decision==='missing' && /过窄/.test(i.missing_reason)));
  });
});

test('same-page repair checks the visual target and never replays the action or the receipt',async()=>{
  await sample('link-visual',null,async({options,clicks})=>{
    const bytes=synthetic(640,900);
    const page={frames:()=>[],evaluate:async()=>({width:640,height:900,origin:100}),screenshot:async()=>bytes};
    options.bound.capturePage=(root,image,config)=>savePage(page,root,image,config);
    const events=[];
    const result=await runChromeCase({...options,
      reviewPage:async({image,original})=>{
        assert.deepEqual(original,bytes);
        events.push(image.point);
        return {capture_id:image.capture_id,sha256:image.sha256,point:image.point,step_id:image.step_id,
          object_ref:events.length===1?'wrong':image.object_ref,readable:true,context:'Visible record and state'};
      },
      repairPage:async({metadata,business})=>{
        assert.deepEqual(clicks,[]);
        assert.equal(metadata.point,'pre_submit');
        assert.equal(business.observation,'提交前');
        return {repair:'Corrected local screenshot selection'};
      }});
    assert.deepEqual(clicks,['送审','审核','发送']);
    assert.deepEqual(events.slice(0,4),['pre_submit','pre_submit','receipt','final']);
    const [step]=result.steps;
    assert.equal(step.status,'passed');
    assert.equal(step.readback.actual_result,'已受理。T-02 已受理。发送未知。送达未知');
    const [first,second]=step.pages;
    assert.match(first.missing_reason,/对象/);
    assert.equal(first.onsite.decision,'retake');
    assert.equal(second.repair_of,first.request_id);
    assert.notEqual(first.capture_id,second.capture_id);
    assert.equal(second.onsite.decision,'verified');
    assert.equal(second.missing_reason,undefined);
    assert.ok(first.completed_at<=second.captured_at);
  });
});

for (const mode of ['no-review','bare-vote','wrong-step','changed-document','disk-failure']) {
  test('a replacement must prove the original context: '+mode,async()=>{
    await sample('link-visual',null,async({options,clicks})=>{
      let origin=100;
      const page={frames:()=>[],evaluate:async()=>({width:640,height:900,origin}),
        screenshot:async()=>{if (mode==='disk-failure') throw Object.assign(Error('synthetic'),{code:'ENOSPC'});
          return synthetic(640,900);}};
      options.bound.capturePage=(root,image,config)=>savePage(page,root,image,config);
      delete options.reviewPage;
      if (mode!=='no-review') options.reviewPage=async({image})=>mode==='bare-vote'?{approved:true}:
        {...image,step_id:image.repair_of && mode==='changed-document'?image.step_id:'other',readable:true,context:'T-02'};
      options.repairPage=async()=>{
        if (mode==='changed-document') origin++;
        return {repair:'retry screenshot only'};
      };
      const result=await runChromeCase(options);
      assert.deepEqual(clicks,[]);
      assert.equal(result.steps[0].dispatch_count,0);
      assert.match(result.reason,/整页/);
      if (mode==='disk-failure') assert.match(result.steps[0].pages[0].missing_reason,/ENOSPC/);
      if (mode==='changed-document') assert.match(result.steps[0].pages[1].missing_reason,/文档已变化/);
    });
  });
}

test('an unavailable capture adapter cannot spend the first write',async()=>{
  await sample('link-visual',null,async({options,clicks})=>{
    delete options.bound.capturePage;
    const result=await runChromeCase(options);
    assert.match(result.steps[0].pages[0].missing_reason,/未提供/);
    assert.deepEqual(clicks,[]);
  });
});
