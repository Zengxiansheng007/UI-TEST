'use strict';
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs'), path = require('node:path');
const {createHash} = require('node:crypto');
const {prepare,finish} = require('../scripts/p1_exploration.cjs');
const save = (file,row) => fs.writeFileSync(file,JSON.stringify(row));
const read = file => JSON.parse(fs.readFileSync(file));
const digest = file => createHash('sha256').update(fs.readFileSync(file)).digest('hex');

function scenario(t, state='write_outcome_unknown') {
  const root = fs.mkdtempSync(path.join(require('node:os').tmpdir(),'p1-anomaly-'));
  t.after(()=>fs.rmSync(root,{recursive:true,force:true}));
  const file = path.join(root,'input.json'), observations = path.join(root,'observations.json');
  const old = path.join(root,'chrome-plan.json');
  const target_url='http://127.0.0.1:8080/tasks';
  const identity={run_id:'P0',branch_id:'main',attempt_ref:'1',case_id:'tasks'};
  const task={step_id:'send',intent:'Send #1',business_object:'#send',action:'click',
    target:{selector:'#send'},risk_level:'r2-ui-write-test',verify:{response:{origin:'http://127.0.0.1:8080',
      pathname:'/send',method:'POST',object:{key:'id',value:'1'}}}};
  save(old,{...identity,target_url,steps:[task]});
  save(observations,{stage:'explore-chrome',execution_method:'explore-chrome',run_id:'P0',plan_sha256:digest(old),
    cases:[{...identity,browser_binding:{pageId:1,targetId:'t',timeOrigin:2,url:target_url},
      steps:[{step_id:'send',operation:'click',action:task.intent,write_state:state,
        status:'failed',action_receipt_ref:'mcp-2',dispatch_count:1}]}]});
  const p0={...identity,id:'tasks',observations,observations_sha256:digest(observations),steps:[{
    step_id:'send',condition:'ready',action:task.intent,expected_result:'sent'}]};
  const check={step_id:'detail',condition:'result',action:'Check result',expected_result:'sent',
    business_object:'#detail',chrome:{action:'read',risk_level:'r0-read-only',verify:{visible:{selector:'#detail',text:'sent'}}}};
  const arrival={...check,step_id:'open',action:'Open detail',business_object:'#open',
    chrome:{...structuredClone(check.chrome),action:'click',target:{selector:'#open'}}};
  const draft={id:'case',version:'1',status:'complete',steps:[arrival,{...check,requires:['open']}]};
  const input={p0,draft,run_id:'P1',branch_id:'main',attempt_ref:'1',target_url,
    approval_ref:'local',approved_step_ids:['detail','open']};
  const run=()=>{save(file,input);return prepare(root,file,digest(file));};
  return {run,root,input,arrival,task};
}

for (const state of ['write_succeeded_verified','write_outcome_unknown']) {
  test('changing action wording, selector and run cannot replay '+state,t=>{
    const {run,input,arrival,task}=scenario(t,state);
    arrival.chrome.verify.response=task.verify.response;
    assert.equal(input.draft.steps[1].chrome.verify.response,undefined);
    for (const run_id of ['P1','retry']) {
      input.run_id=run_id;
      const result=run();
      assert.equal(result.next_action,'review');
      assert.equal(result.chrome_plan,undefined);
      const stop=read(result.p1_handoff).stop;
      assert.equal(stop.step_id,'open');
      assert.equal(stop.prior_step_id,'send');
      assert.equal(stop.write_state,state);
    }
  });
}

test('P1 keeps original order, arrival purpose and same-attempt anomaly evidence on re-entry',t=>{
  const {run,root,input}=scenario(t);
  const start=run();
  assert.deepEqual(start.actions,[{step_id:'open',execution:'arrival'},{step_id:'detail',execution:'gap'}]);
  const dir=path.join(root,'运行','p1');
  fs.mkdirSync(dir,{recursive:true});
  const delivery=path.join(root,'delivery.json');
  const paths={observations:path.join(dir,'observations.json')};
  for(const [k,name] of Object.entries({step_evidence:'steps.json',stage_record:'stage.json',report_html:'report.html'})){
    paths[k]=path.join(dir,name);
    save(paths[k],{});
  }
  save(delivery,paths);
  const row={run_id:'P1',branch_id:'main',case_id:'case',attempt_ref:'1',steps:[
    {step_id:'open',status:'passed',action_actor:'chrome-devtools-mcp'},
    {step_id:'detail',status:'failed',action_actor:'chrome-devtools-mcp',
      feedback:{coverage:{gap:'interrupted'}},findings:[{status:'failed'},{status:'pending'}]}]};
  save(paths.observations,{stage:'explore-chrome',run_id:'P1',plan_sha256:start.plan_sha256,cases:[row]});
  const result=finish(root,'P1',delivery);
  const [open,detail]=read(result.p1_handoff).entries;
  assert.equal(open.execution,'arrival');
  assert.deepEqual(open.required_by,['detail']);
  assert.equal(detail.current_ref.scope.monitoring_gap,'interrupted');
  assert.deepEqual(detail.current_ref.scope.findings.map(f=>f.status),['failed','pending']);
  assert.equal(detail.current_ref.plan_sha256,start.plan_sha256);
  assert.equal(detail.current_ref.stage,'explore-chrome');
  assert.equal(read(result.p1_handoff).report_html,paths.report_html);
  assert.deepEqual(finish(root,'P1',delivery),result);
  assert.equal(run().p1_handoff,result.p1_handoff);
  input.draft.version='2';
  assert.throws(run,/changed|different/);
});

test('a different P1 run cannot retry a claimed submission even if the original receipt is missing',t=>{
  const {run,input,task}=scenario(t);
  const step=input.draft.steps[1];
  step.chrome={...step.chrome,action:'click',risk_level:'r2-ui-write-test',
    verify:{...step.chrome.verify,write:{level:'accepted'}}};
  // A new label and selector cannot establish a distinct command.
  assert.equal(read(run().p1_handoff).stop.prior_step_id,'send');
  input.run_id='notify';
  step.chrome.verify.response={...task.verify.response,pathname:'/notify'};
  assert.equal(run().next_action,'explore');
  input.run_id='new-id';
  const second=run();
  assert.equal(second.next_action,'review');
  assert.equal(read(second.p1_handoff).stop.prior_run_id,'notify');
});

test('an approved proposal cannot reopen the P0 write through the review entry',async t=>{
  const {run,input,task}=scenario(t);
  const {reviewP1}=require('../../review/scripts/p1_review.cjs');
  input.review_only=true;
  const delivery=run();
  const point={id:'again',question:'Send again?',target_url:input.target_url,
    step:{step_id:'again',condition:'result',action:task.intent,expected_result:'sent',business_object:'#send',
      chrome:{action:'click',target:{strategy:'snapshot',selector:'#send',name:'Send',role:'button'},
        risk_level:'r2-ui-write-test',max_actions:1,verify:{visible:{selector:'#state',text:'sent'}}}}};
  await reviewP1({...delivery,points:[point]});
  const reply=await reviewP1({...delivery,decisions:{again:'approve'},approval_ref:'fixture'});
  assert.equal(reply.exploration_handoff,undefined);
  assert.equal(reply.stop.prior_step_id,'send');
  assert.equal(reply.next_action,'ask-user');
});

test('the plan linked from the report names the P1 handoff and exact P0 attempt without local file paths', t=>{
  const {run,input}=scenario(t);
  const plan=read(run().chrome_plan);
  assert.deepEqual(plan.p1.handoff,'P1评审/P1/p1-handoff.json');
  assert.deepEqual(plan.p1.source,{case_id:'tasks',run_id:'P0',branch_id:'main',attempt_ref:'1',
    observations_sha256:input.p0.observations_sha256});
  assert.deepEqual(plan.p1.actions,[{step_id:'open',execution:'arrival'},{step_id:'detail',execution:'gap'}]);
});

test('visible success with a failed or pending anomaly cannot close the P1 review',async t=>{
  const {run,root}=scenario(t);
  const {reviewP1}=require('../../review/scripts/p1_review.cjs');
  const start=run(),dir=path.join(root,'运行','p1');
  fs.mkdirSync(dir,{recursive:true});
  const delivery=path.join(root,'delivery.json');
  const paths={observations:path.join(dir,'observations.json')};
  for (const k of ['stage_record','step_evidence','report_html']) {
    paths[k]=path.join(dir,k==='report_html'?'report.html':k+'.json');
    save(paths[k],{});
  }
  save(delivery,paths);
  const row={run_id:'P1',branch_id:'main',case_id:'case',attempt_ref:'1',steps:[
    {step_id:'open',status:'passed',action_actor:'chrome-devtools-mcp',findings:[{status:'pending'}]},
    {step_id:'detail',status:'passed',action_actor:'chrome-devtools-mcp',findings:[{status:'failed'}]}]};
  save(paths.observations,{stage:'explore-chrome',run_id:'P1',plan_sha256:start.plan_sha256,cases:[row]});
  const review=await reviewP1(finish(root,'P1',delivery));
  assert.equal(review.next_action,'ask-user');
  assert.deepEqual(review.unresolved.map(s=>s.status),['pending','failed']);
});

test('a read carrying a write or an extra authorized action cannot masquerade as observation',t=>{
  const {run,input}=scenario(t);
  const read=input.draft.steps[1].chrome;
  read.verify.write={level:'accepted'};
  assert.throws(run,/read|observation/i);
  delete read.verify.write;
  read.native_dialog={choice:'accept'};
  assert.throws(run,/read|observation/i);
});

test('a pure read cannot carry a response assertion for a submission',t=>{
  const {run,root,input,arrival,task}=scenario(t);
  input.draft.steps[1].chrome.verify.response=task.verify.response;
  assert.equal(arrival.chrome.verify.response,undefined);
  assert.throws(run,/read-only observation/);
  assert.equal(fs.existsSync(path.join(root,'P1评审')),false);
});

for (const batch of [true,false]) {
  test('same-project Chrome plan reserves a write before any receipt, batch='+batch,t=>{
    const {run,root,input,task}=scenario(t);
    const dir=path.join(root,'运行','x1234567890123456');
    fs.mkdirSync(dir,{recursive:true});
    const write=structuredClone(task);
    write.verify.response.pathname='/notify';
    write.intent='Notify task';
    const item={target_url:input.target_url,steps:[write]};
    save(path.join(dir,'chrome-plan.json'),{run_id:'other',...(batch?{cases:[item]}:item)});
    const step=input.draft.steps[1];
    step.chrome={...step.chrome,action:'click',risk_level:'r2-ui-write-test',
      verify:{...step.chrome.verify,response:write.verify.response,write:{level:'accepted'}}};
    const blocked=run();
    assert.equal(blocked.next_action,'review');
    assert.equal(read(blocked.p1_handoff).stop.prior_run_id,'other');
    input.run_id='different';
    step.chrome.verify.response.object.value='2';
    // The object changed, even though the action wording did not.
    step.action=write.intent;
    assert.equal(run().next_action,'explore');
    input.run_id='readonly';
    step.chrome={action:'read',risk_level:'r0-read-only',verify:{visible:{selector:'#detail',text:'sent'}}};
    delete step.requires;
    input.draft.steps=[step];input.approved_step_ids=['detail'];
    assert.equal(run().next_action,'explore');
  });
}
