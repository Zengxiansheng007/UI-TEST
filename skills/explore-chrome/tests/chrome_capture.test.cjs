'use strict';
const assert=require('node:assert/strict');
const test=require('node:test');
const fs=require('node:fs'),os=require('node:os'),path=require('node:path');
const {createHash}=require('node:crypto');
const {runChromeCase}=require('../scripts/chrome_step.cjs');
const {savePage}=require('../scripts/page_evidence.cjs');

test('read original kept in its approved attempt, tiny crop does not pass as a page',async t=>{
  const output=fs.mkdtempSync(path.join(os.tmpdir(),'read-page-'));
  t.after(()=>fs.rmSync(output,{recursive:true,force:true}));
  const page={frames:()=>[],screenshot:async()=>Buffer.from(
    'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aoloAAAAASUVORK5CYII=','base64')};
  const binding={url:'http://127.0.0.1:7411/',pageId:1};
  const bound={binding,assertCurrent:async()=>{},assertTarget:async()=>true,
    capturePage:(root,image,options)=>savePage(page,root,image,options),
    begin:async()=>({finish:async()=>({binding,verification_actor:'playwright',status:'passed',actual_result:'A7'}),
      cancel:async()=>{}})};
  const step={step_id:'read',action:'read',intent:'Check task',target:{
    strategy:'snapshot',name:'A7',selector:'#task',role:'heading'},verify:{visible:{selector:'#task',text:'A7'}}};
  const plan={run_id:'batch',case_id:'first',branch_id:'details',attempt_ref:'second',
    approval_ref:'isolated',target_url:binding.url,steps:[step]};
  const raw=JSON.stringify(plan),plan_sha256=createHash('sha256').update(raw).digest('hex');
  fs.writeFileSync(path.join(output,'chrome-plan.json'),raw);
  fs.writeFileSync(path.join(output,'.chrome-plan-approval.json'),JSON.stringify({
    plan_sha256,run_id:plan.run_id,approval_ref:plan.approval_ref}));
  const call=async name=>{
    assert.equal(name,'take_snapshot');
    return {ref:'snapshot',text:'uid=1_1 heading "A7"'};
  };
  const {steps:[row]}=await runChromeCase({output,plan_sha256,bound,call,tools:['take_snapshot']});
  assert.equal(row.status,'passed');
  assert.equal(row.readback.actual_result,'A7');
  assert.equal(row.pages?.length,1);
  const [image]=row.pages;
  assert.equal(image.point,'query');
  assert.equal(image.attempt_ref,'second');
  assert.equal(image.object_ref,'A7');
  assert.equal(image.step_id,'read');
  assert.equal(image.full_page,true);
  assert.ok(image.captured_at);
  assert.match(image.missing_reason,/过窄/);
});
