const {png,dimensions,reviewPage}=require('../skills/explore-chrome/tests/page_sample.cjs');
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {runExplorationStage,runP1Exploration} = require('../skills/explore/scripts/exploration_stage.cjs');

const step = (id,condition) => ({step_id:id,condition,action:'Select effective date',expected_result:'selected',
  operation:'click',phase:'preparation',target:'#date',expect:{selector:'#date',text:'selected'}});
function fixture(t) {
  const root = fs.mkdtempSync(path.join(os.tmpdir(),'p1-scope-'));
  t.after(()=>fs.rmSync(root,{recursive:true,force:true}));
  const calls = [];
  const locator = {click:async()=>calls.push('click'),count:async()=>1,isVisible:async()=>true,innerText:async()=>'selected'};
  const page = {context:()=>({}),locator:()=>locator,frames:()=>[],screenshot:async()=>png,
    mainFrame:()=>({evaluate:async()=>dimensions})};
  return {root,calls,page};
}
async function baseline(root,page) {
  const steps=[step('dated','immediate')];
  const delivery=await runExplorationStage({reviewPage,outputRoot:root,runId:'original',page,cases:[{id:'P0',steps,usesStagePage:true}]});
  return {id:'P0',run_id:'original',branch_id:'P0',attempt_ref:'1',steps,observations:delivery.observations};
}
const draft = (...steps)=>({id:'P1',version:'1.0',status:'complete',steps});
test('complete P0 coverage hands off without a page, new attempt or P0 mutation',async t=>{
  const {root,page,calls}=fixture(t), p0=await baseline(root,page);
  const original=fs.readFileSync(p0.observations);
  const delivery=await runP1Exploration({reviewPage,outputRoot:root,runId:'review-only',p0,draft:draft(step('same','immediate'))});
  const h=JSON.parse(fs.readFileSync(delivery.p1_handoff));
  assert.equal(delivery.next_action,'review'); assert.equal(delivery.observations,undefined);
  assert.deepEqual([h.entries[0].classification,h.entries[0].execution,h.entries[0].current_ref],['reference','not-executed',null]);
  assert.equal(h.entries[0].p0_ref.step_id,'dated'); assert.equal(calls.length,1);
  assert.deepEqual(fs.readFileSync(p0.observations),original);
});

test('same control with new condition and unevidenced P0 point runs only dependencies and gaps',async t=>{
  const {root,page,calls}=fixture(t),p0=await baseline(root,page);
  const untouched=fs.readFileSync(p0.observations);
  p0.steps.push(step('unobserved','future'),{...step('renamed','relabeled'),step_id:'stale'});
  const cases=draft(step('untouched','immediate'),step('arrival','immediate'),
    {...step('schedule','scheduled'),requires:['arrival']},step('missing','future'));
  const delivery=await runP1Exploration({reviewPage,outputRoot:root,approval_ref:'approved fixture',approved_step_ids:['arrival', 'schedule', 'missing'],runId:'differential',p0,draft:cases,page});
  const h=JSON.parse(fs.readFileSync(delivery.p1_handoff));
  assert.deepEqual(h.entries.map(e=>[e.classification,e.execution]),[
    ['reference','not-executed'],['reference','arrival'],['new-branch','gap'],['insufficient-evidence','gap']]);
  assert.deepEqual(JSON.parse(fs.readFileSync(delivery.observations)).cases[0].steps.map(s=>s.step_id),
    ['arrival','schedule','missing']);
  assert.equal(calls.length,4); assert.deepEqual(fs.readFileSync(p0.observations),untouched);
  for(const e of h.entries.slice(1)) {
    assert.equal(e.current_ref.observations,delivery.observations); assert.equal(e.current_ref.step_id,e.step_id); assert.equal(e.status,'passed');
  }
  // Reusing an original step ID with a changed business condition cannot relabel the archived evidence.
  p0.steps[0].condition='later';
  const other=await runP1Exploration({reviewPage,outputRoot:root,approval_ref:'approved fixture',approved_step_ids:['changed'],runId:'changed-draft',p0,draft:draft(step('changed','later')),page});
  assert.equal(JSON.parse(fs.readFileSync(other.p1_handoff)).entries[0].classification,'insufficient-evidence');
});

test('incomplete drafts and forward dependencies stop before reserving a run or review',async t=>{
  const {root}=fixture(t), p0={id:'P0',steps:[],observations:null};
  const d=draft(step('dated','any'));
  await assert.rejects(runP1Exploration({reviewPage,outputRoot:root,runId:'unsafe',p0,draft:{...d,status:'draft'}}),/completed/);
  d.steps[0].requires=['outside'];
  await assert.rejects(runP1Exploration({reviewPage,outputRoot:root,runId:'unsafe',p0,draft:d}),/earlier steps/);
  assert.deepEqual(fs.readdirSync(root),[]);
});

test('cosmetic whitespace in P1 narrative does not repeat proven business actions',async t=>{
 const {root,page,calls}=fixture(t),p0=await baseline(root,page);
 const s={...step('same','  immediate  '),action:'Select   effective date',expected_result:'selected\n'};
 const d=await runP1Exploration({reviewPage,outputRoot:root,runId:'format',p0,draft:draft(s),page});
 assert.equal(d.observations,undefined);assert.equal(calls.length,1);
 const changed=await runP1Exploration({reviewPage,outputRoot:root,approval_ref:'approved fixture',approved_step_ids:['same', 'number', 'literal'],runId:'different',p0,draft:draft({...s,condition:'not immediate'}, {...s,step_id:'number',condition:'immediate 2'}, {...s,step_id:'literal',expect:{selector:'#date',text:' selected'}}),page});
 const h=JSON.parse(fs.readFileSync(changed.p1_handoff));assert.deepEqual(h.entries.map(e=>e.classification),['new-branch','new-branch','insufficient-evidence']);
});
