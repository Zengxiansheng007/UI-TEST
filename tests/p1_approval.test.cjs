'use strict';
const {png,dimensions,reviewPage}=require('../skills/explore-chrome/tests/page_sample.cjs');
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {createHash} = require('node:crypto');
const chrome = require('../skills/explore-chrome/scripts/p1_exploration.cjs');
const {runP1Exploration} = require('../skills/explore/scripts/exploration_stage.cjs');
const {reviewP1} = require('../skills/review/scripts/p1_review.cjs');
const sha = file => createHash('sha256').update(fs.readFileSync(file)).digest('hex');
const read = file => JSON.parse(fs.readFileSync(file,'utf8'));
const save = (file,obj) => fs.writeFileSync(file, JSON.stringify(obj));

function sample(t, route) {
  const root = fs.mkdtempSync(path.join(require('node:os').tmpdir(),'approval-'));
  t.after(()=>fs.rmSync(root,{recursive:true,force:true}));
  const calls = [];
  const page = {context:()=>({}),frames:()=>[],screenshot:async()=>png,
    mainFrame:()=>({evaluate:async()=>dimensions}),locator:target=>({
    click: async()=>calls.push(target),count:async()=>1,isVisible:async()=>true,innerText:async()=>'ready'})};
  const target_url = 'http://127.0.0.1:8080/';
  const step = (id,requires=[]) => {
    const base = {step_id:id,condition:'open',action:'Open '+id,expected_result:'ready',business_object:'#'+id,requires};
    return route==='chrome' ? {...base,chrome:{action:'click',risk_level:'r0-read-only',verify:{visible:{selector:'#'+id,text:'ready'}}}}
      : {...base,operation:'click',phase:'preparation',target:'#'+id,expect:{selector:'#'+id,text:'ready'}};
  };
  const draft = {id:'P1',status:'complete',version:'1',steps:[step('first'),step('later'),step('last',['first'])]};
  const p0 = {id:'P0',steps:[step('first')],observations:null};
  async function run(run_id, approved_step_ids) {
    const approval_ref = 'local-approved';
    if (route==='midscene') return runP1Exploration({reviewPage,outputRoot:root,runId:run_id,page,draft,p0,approval_ref,approved_step_ids});
    const file = path.join(root,run_id+'.json');
    save(file,{draft,p0,run_id,branch_id:'main',attempt_ref:'1',approval_ref,target_url,approved_step_ids});
    return chrome.prepare(root,file,sha(file));
  }
  return {run,root,calls,draft,p0};
}

for (const route of ['chrome','midscene']) {
  test(route+' requires a specific scope and never dispatches a deferred prerequisite', async t=>{
    const {run,root,calls} = sample(t,route);
    const pending = await run('pending');
    assert.equal(pending.next_action,'review');
    assert.equal(pending.chrome_plan,undefined);
    assert.equal(pending.observations,undefined);
    const empty = await run('empty',[]);
    assert.equal(empty.next_action,'review');
    for (const scope of [['not-found'],['later','later'],['last']]) {
      await assert.rejects(run('invalid',scope),/approval|approved/i);
    }
    assert.deepEqual(calls,[]);
    assert.equal(fs.existsSync(path.join(root,'运行')),false);
    const ready = await run('ready',['last','first']);
    const steps = route==='chrome' ? read(ready.chrome_plan).steps : read(ready.observations).cases[0].steps;
    assert.deepEqual(steps.map(s=>s.step_id),['first','last']);
    if (route==='midscene') {
      assert.deepEqual(calls,['#first','#last']);
      const review = await reviewP1(ready);
      assert.deepEqual(review.unresolved.map(e=>e.step_id),['later']);
      assert.equal((await reviewP1(ready)).next_action,'ask-user');
      assert.deepEqual(calls,['#first','#last']);
    }
  });
}
for (const route of ['chrome','midscene']) {
  for (const state of ['write_succeeded_verified','write_outcome_unknown']) {
    test(route+' preserves a stop instead of replaying '+state, async t=>{
      const {run,root,p0,draft,calls} = sample(t,route);
      const identity={run_id:'prior',case_id:p0.id,branch_id:'main',attempt_ref:'1'};
      const observations=path.join(root,'observations.json');
      const source=path.join(root,'chrome-plan.json');
      const target_url='http://127.0.0.1:8080/';
      const old=draft.steps[0];
      save(source,{...identity,target_url,steps:[{...old,action:'click',intent:old.action,risk_level:'r2-ui-write-test'}]});
      save(observations,{stage:'explore-chrome',execution_method:'explore-chrome',run_id:identity.run_id,
        plan_sha256:sha(source),cases:[{...identity,browser_binding:{url:target_url,pageId:1,targetId:'tab',timeOrigin:5},
          steps:[{step_id:'first',action:old.action,operation:'click',action_actor:'chrome-devtools-mcp',write_state:state,
            status:state==='write_outcome_unknown'?'unknown':'passed'}]}]});
      Object.assign(p0,{...identity,observations,observations_sha256:sha(observations)});
      const stopped = await run('stopped',['first','last']);
      assert.equal(stopped.next_action,'review');
      const result=read(stopped.p1_handoff);
      assert.equal(result.stop.step_id,'first');
      assert.equal(result.stop.reason,'prior-write-or-unsafe-arrival');
      assert.equal(result.entries[2].execution,'not-executed');
      assert.deepEqual(calls,[]);
      assert.equal(fs.existsSync(path.join(root,'运行')),false);
    });
  }
}

test('a Chrome query is one original approved step and keeps the original action budget',async t=>{
  const {run,draft}=sample(t,'chrome');
  const step=draft.steps[0];
  const result={strategy:'row',scope:'list',source:'created',role:'button',name:'send',
    fields:[{column:'ID'},{column:'status',expected:'ready'}]};
  step.chrome={action:'click',risk_level:'r2-ui-write-test',max_actions:1,allowed_actions:['fill','check','click','wait'],
    target:{strategy:'query',field:'ID',scope:'search',name:'search',result},verify:{query:{text:'results {value}',timeoutMs:3000}}};
  const start=await run('query',['first']);
  const [planned]=read(start.chrome_plan).steps;
  assert.deepEqual(planned.allowed_actions,['fill','check','click','wait']);
  assert.equal(planned.max_actions,1);
  assert.equal(planned.step_id,'first');
  step.chrome.max_actions=2;
  await assert.rejects(run('changed',['first']),/compound/i);
});

test('a newly proposed native selection retains its exact approved budget on dispatch and cannot reopen twice',async t=>{
  const {run}=sample(t,'chrome');
  const result=await run('proposals',[]);
  const proposal={id:'pick',question:'Choose Second?',target_url:'http://127.0.0.1:8080/',
    step:{step_id:'selection',condition:'list open',business_object:'List',action:'Choose Second',expected_result:'2',
      chrome:{action:'select',risk_level:'r0-read-only',max_actions:1,target:{heading:'List'},value:'Second',verify:{control:{value:'2'}}}}};
  const first=await reviewP1({...result,points:[proposal]});
  assert.equal(first.questions.length,1);
  const decision={...result,decisions:{pick:'approve'},approval_ref:'local fixture'};
  const claim=await reviewP1(decision);
  const [step]=read(claim.exploration_handoff.chrome_plan).steps;
  assert.equal(step.risk_level,'r0-read-only');
  assert.equal(step.max_actions,1);
  assert.equal((await reviewP1(decision)).exploration_handoff,undefined);
});
