const {png,dimensions,reviewPage}=require('../skills/explore-chrome/tests/page_sample.cjs');
const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'), os=require('node:os'), path=require('node:path');
const {runExplorationStage,runP1Exploration}=require('../skills/explore/scripts/exploration_stage.cjs');
const {reviewP1}=require('../skills/review/scripts/p1_review.cjs');
const step=(id,target='#label')=>({step_id:id,condition:'form open',action:'Click old label',expected_result:'date appears',phase:'preparation',operation:'click',target,expect:{selector:target,text:'Effective date'}});
async function fixture(t){
 const root=fs.mkdtempSync(path.join(os.tmpdir(),'review-p1-'));t.after(()=>fs.rmSync(root,{recursive:true,force:true}));
 const calls=[];const page={context:()=>({}),frames:()=>[],screenshot:async()=>png,
    mainFrame:()=>({evaluate:async()=>dimensions}),locator:s=>({count:async()=>1,isVisible:async()=>true,click:async()=>calls.push(s),innerText:async()=>s==='#past'?'invalid':'Effective date'})};
 const steps=[step('p0')]; const original=await runExplorationStage({reviewPage,outputRoot:root,runId:'original',page,cases:[{id:'P0',steps,usesStagePage:true}]});
 const p0={id:'P0',run_id:'original',branch_id:'P0',attempt_ref:'1',steps,observations:original.observations};
 const draft={id:'P1',version:'1',status:'complete',steps:[step('same')]};
 const {p1_handoff}=await runP1Exploration({reviewPage,outputRoot:root,runId:'review',p0,draft});return {p1_handoff,calls,page,p0,draft,root};
}
test('reference-only delivery revises the precise sentence from the original step without asking or running',async t=>{
 const {p1_handoff,calls,p0}=await fixture(t);
 const result=await reviewP1({p1_handoff,edits:[{step_id:'same',field:'action',before:'Click old label',old_text:'old label',evidence_path:['readback','actual']}]});
 assert.equal(result.draft.steps[0].action,'Click Effective date');assert.equal(result.revisions[0].before,'Click old label');assert.equal(result.revisions[0].after,'Click Effective date');
 assert.equal(result.revisions[0].ref.observations,p0.observations);assert.equal(result.revisions[0].ref.step_id,'p0');assert.deepEqual(result.questions,[]);assert.equal(calls.length,1);
});

test('approve and defer individual points; review reentry cannot repeat an action or change its target',async t=>{
 const {p1_handoff,calls,page}=await fixture(t);
 const points=[{id:'past',question:'Check past date warning?',step:step('past-date','#past')},{id:'future',question:'Check future date?',step:step('future-date','#future')}];
 const first=await reviewP1({p1_handoff,points});assert.equal(first.questions.length,2);assert.equal(calls.length,1);
 const selected=await reviewP1({reviewPage,p1_handoff,decisions:{past:'approve',future:'defer'},page});
 assert.deepEqual(calls,['#label','#past']);assert.equal(selected.points[1].status,'deferred');assert.equal(selected.points[0].status,'failed');
 const ref=selected.points[0].ref;assert.equal(ref.step_id,'past-date');assert.equal(JSON.parse(fs.readFileSync(ref.observations)).cases[0].steps.length,1);
 assert.equal(selected.conflicts[0].expected,'date appears');assert.equal(selected.conflicts[0].actual,'invalid');assert.equal(selected.next_action,'ask-user');
 const repeat=await reviewP1({reviewPage,p1_handoff,decisions:{past:'approve'},page});assert.equal(repeat.points[0].status,'failed');assert.deepEqual(calls,['#label','#past']);
 await assert.rejects(reviewP1({p1_handoff,points:points.map(p=>({...p,step:{...p.step,target:'#other'}})),page}),/frozen/);
});


test('reorder adjacent references against one P0 chronology and correct only their evidence pointer',async t=>{
 const {page,root}=await fixture(t);
 const steps=[step('first','#a'),step('second','#b')];
 const stage=await runExplorationStage({reviewPage,outputRoot:root,runId:'ordered',page,cases:[{id:'P0',steps,usesStagePage:true}]});
 const p0={id:'P0',run_id:'ordered',branch_id:'P0',attempt_ref:'1',steps,observations:stage.observations};
 const draft={id:'P1',version:'1',status:'complete',steps:[{...steps[1],step_id:'B'},{...steps[0],step_id:'A'}]};
 const {p1_handoff}=await runP1Exploration({reviewPage,outputRoot:root,runId:'reorder',p0,draft});
 const result=await reviewP1({p1_handoff,edits:[{step_id:'A',field:'order',before_step:'B'},{step_id:'A',field:'evidence_ref',before:null}]});
 assert.deepEqual(result.draft.steps.map(s=>s.step_id),['A','B']);assert.deepEqual(result.revisions[0].before,['B','A']);assert.equal(result.revisions[0].previous_ref.step_id,'second');
 assert.equal(result.revisions[1].after.step_id,'first');assert.equal(result.draft.steps[0].evidence_ref.observations,stage.observations);
});
test('confirmed text and actual mismatch survive a proposal to change the expected result',async t=>{
 const {page,root,p0,calls}=await fixture(t);
 const draft={id:'P1',version:'1',status:'complete',steps:[step('new','#past')]};
 const {p1_handoff}=await runP1Exploration({reviewPage,outputRoot:root,approval_ref:'approved fixture',approved_step_ids:['new'],runId:'failed',p0,draft,page});
 const result=await reviewP1({p1_handoff,edits:[{step_id:'new',field:'expected_result',before:'date appears',after:'invalid'}]});
 assert.equal(result.draft.steps[0].expected_result,'date appears');assert.equal(result.conflicts[0].actual,'invalid');assert.equal(result.conflicts[0].ref.step_id,'new');assert.equal(result.conflicts[0].proposed,'invalid');assert.equal(result.next_action,'ask-user');assert.equal(calls.length,2);
});

test('abrupt parent exit releases the review lock and preserves the claimed attempt on reentry', {timeout:120000}, async t=>{
 const {p1_handoff,page,calls}=await fixture(t);
 await reviewP1({p1_handoff,points:[{id:'past',question:'Check past date?',step:step('past','#past')}]});
 const {spawn}=require('node:child_process');
 const script=`const {reviewP1}=require(process.argv[1]);const page={context:()=>({}),locator:()=>({click:async()=>{process.send('entered');await new Promise(()=>{});}})};setInterval(()=>{},1000);reviewP1({p1_handoff:process.argv[2],decisions:{past:'approve'},page}).catch(()=>process.exit(2));`;
 const child=spawn(process.execPath,['-e',script,require.resolve('../skills/review/scripts/p1_review.cjs'),p1_handoff],{stdio:['ignore','ignore','ignore','ipc'],windowsHide:true});
 t.after(()=>{if(child.exitCode===null && child.signalCode===null) child.kill();});
 const closed=new Promise(resolve=>child.once('exit',resolve));
 await Promise.race([new Promise(resolve=>child.once('message',resolve)),closed.then(()=>{throw Error('child stopped before action');})]);
 await assert.rejects(reviewP1({p1_handoff}),/already active/);
 child.kill();await closed;
 const result=await reviewP1({reviewPage,p1_handoff,decisions:{past:'approve'},page});
 assert.equal(result.points[0].status,'attempt-claimed');assert.equal(result.next_action,'ask-user');assert.equal(calls.length,1);
});

test('only approved and observed new point joins the revised draft with its own archive pointer',async t=>{
 const {p1_handoff,page,calls}=await fixture(t);
 await reviewP1({p1_handoff,points:[{id:'one',question:'Check next date?',step:step('later','#next')},{id:'two',question:'Check today?',step:step('today','#now')}]});
 const result=await reviewP1({reviewPage,p1_handoff,decisions:{one:'approve'},page});
 assert.deepEqual(result.draft.steps.map(s=>s.step_id),['same','later']);assert.deepEqual(calls,['#label','#next']);
 assert.equal(result.revisions.at(-1).ref.step_id,'later');assert.deepEqual(result.questions.map(q=>q.id),['two']);
});

test('timeout and dependent unexecuted gap stay unresolved without replaying either step',async t=>{
 const {root,page,p0,calls}=await fixture(t);
 page.locator=()=>({click:async()=>{calls.push('#blocked');throw Object.assign(Error('timed out'),{name:'TimeoutError'});}});
 const draft={id:'P1',version:'1',status:'complete',steps:[step('reference'),step('blocked','#blocked'),{...step('unreached','#later'),requires:['blocked']}]};
 const {p1_handoff}=await runP1Exploration({reviewPage,outputRoot:root,approval_ref:'approved fixture',approved_step_ids:['blocked', 'unreached'],runId:'blocked',p0,draft,page});
 const r=await reviewP1({p1_handoff});
 assert.deepEqual(r.unresolved.map(g=>g.step_id),['blocked','unreached']);assert.equal(r.unresolved[0].ref.step_id,'blocked');assert.equal(r.unresolved[1].ref,null);
 assert.equal(r.next_action,'ask-user');assert.equal(calls.length,2);assert.deepEqual(r.questions,[]);
});


test('Chrome review claims only the approved native step and never reissues its dispatch', async t => {
 const {p1_handoff, calls, page} = await fixture(t);
 const source = JSON.parse(fs.readFileSync(p1_handoff));
 source.execution_method = 'explore-chrome';
 fs.writeFileSync(p1_handoff, JSON.stringify(source));
 const makePoint = (id, selector) => ({
   id, question: 'Read ' + selector + '?', target_url: 'http://127.0.0.1:4100/',
   step: {step_id: id, condition: 'form open', action: 'Read ' + selector,
     business_object: selector, expected_result: 'The control is labelled Reference',
     chrome: {action: 'read', verify: {control: {selector, label: 'Reference'}}}},
 });
 const points = [makePoint('approved', '#value'), makePoint('later', '#later')];
 const first = await reviewP1({p1_handoff, points});
 assert.equal(first.execution_method, 'explore-chrome');
 assert.deepEqual(first.questions.map(q => q.id), ['approved', 'later']);
 assert.deepEqual(calls, ['#label']);
 const dispatch = await reviewP1({p1_handoff, decisions: {approved: 'approve', later: 'defer'},
   approval_ref: 'controlled-single-step-test', page});
 assert.equal(dispatch.next_action, 'explore');
 assert.equal(dispatch.exploration_handoff.execution_method, 'explore-chrome');
 const {chrome_plan, plan_sha256, run_id} = dispatch.exploration_handoff;
 const raw = fs.readFileSync(chrome_plan);
 assert.equal(require('node:crypto').createHash('sha256').update(raw).digest('hex'), plan_sha256);
 const plan = JSON.parse(raw);
 assert.equal(plan.run_id, run_id);
 assert.equal(plan.target_url, points[0].target_url);
 assert.deepEqual(plan.steps, [{...points[0].step.chrome, step_id: 'approved', intent: 'Read #value',
   condition: 'form open', business_object: '#value', expected_result: 'The control is labelled Reference'}]);
 assert.equal(dispatch.points[1].status, 'deferred');
 for (const options of [{}, {decisions: {approved: 'approve'}, page}, {decisions: {later: 'approve'}, page}]) {
   const reopened = await reviewP1({p1_handoff, ...options});
   assert.equal(reopened.next_action, 'ask-user');
   assert.equal(reopened.exploration_handoff, undefined);
   assert.equal(reopened.points[0].status, 'attempt-claimed');
   assert.equal(reopened.points[1].status, 'deferred');
 }
 const unknown = await reviewP1({p1_handoff, chrome_result: {id: 'approved', unknown_reason: 'Host disconnected'}});
 assert.equal(unknown.points[0].status, 'outcome-unknown');
 assert.equal(unknown.points[0].decision, 'approve');
 assert.equal(unknown.points[1].decision, 'defer');
 assert.equal((await reviewP1({p1_handoff, decisions: {approved: 'approve'}})).exploration_handoff, undefined);
 assert.deepEqual(calls, ['#label']);
});

test('invalid Chrome verification is rejected before freezing a proposal', async t => {
 const {p1_handoff, calls} = await fixture(t);
 const source = JSON.parse(fs.readFileSync(p1_handoff));
 source.execution_method = 'explore-chrome';
 fs.writeFileSync(p1_handoff, JSON.stringify(source));
 const proposal = {id:'new', question:'Check the result?', target_url:'http://127.0.0.1:4100/',
   step:{step_id:'new', condition:'Form open', action:'Click confirm', business_object:'#confirm',
     expected_result:'Ready', chrome:{action:'click', verify:{}}}};
 await assert.rejects(reviewP1({p1_handoff, points:[proposal]}), /E_CHROME_PLAN_VERIFICATION/);
 const directory = require('node:path').dirname(p1_handoff);
 assert.deepEqual(fs.readdirSync(directory).filter(file => file.endsWith('.json')), ['p1-handoff.json']);
 assert.deepEqual(calls, ['#label']);
});
