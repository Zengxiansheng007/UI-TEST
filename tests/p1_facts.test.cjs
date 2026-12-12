const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const fs = require('node:fs');
const {createHash} = require('node:crypto');
const chrome = require('../skills/explore-chrome/scripts/p1_exploration.cjs');
const midscene = require('../skills/explore/scripts/exploration_stage.cjs');
const {reviewP1} = require('../skills/review/scripts/p1_review.cjs');
const sha = file => createHash('sha256').update(fs.readFileSync(file)).digest('hex');
const save = (file, content) => fs.writeFileSync(file, JSON.stringify(content));
const read = file => JSON.parse(fs.readFileSync(file));

function sample(t) {
  const dir = fs.mkdtempSync(path.join(require('node:os').tmpdir(), 'p1-value-'));
  t.after(() => fs.rmSync(dir, {recursive:true, force:true}));
  const target_url = 'http://127.0.0.1:8080/options';
  const identity = {case_id:'Zero',run_id:'p0',branch_id:'main',attempt_ref:'1'};
  const original = path.join(dir,'chrome-plan.json');
  const observations = path.join(dir,'observations.json');
  const action = 'Choose B';
  const value = 'B';
  const expected_result = 'Selected B, value 2';
  const control = {selector:'select',value:'2'};
  const step = {step_id:'original',expected_result,action,condition:target_url,business_object:'select',value};
  save(original, {...identity,target_url,steps:[{step_id:'original',intent:action,action:'fill',value,
    expected_result,verify:{control}}]});
  const actual = {step_id:'original',action,expected_result,status:'blocked',operation:'fill',
    action_actor:'chrome-devtools-mcp',verification_actor:'playwright',action_tool:'fill',
    locator:{pageId:1,uid:'1_2',snapshot_excerpt:'uid=1_2 combobox',business_reason:'only field in form',snapshot_receipt_ref:'snap'},
    actual_result:'B, 2',action_receipt_ref:'call',
    control:{selector:'select',role:'combobox',id:'region',state:{selected:['B']},label:null,gap:'missing label'},
    control_result:{status:'passed',actual:control},images:[]};
  const archive = {stage:'explore-chrome',execution_method:'explore-chrome',plan_sha256:sha(original),run_id:'p0',
    cases:[{...identity,browser_binding:{url:target_url,targetId:'tab',pageId:1,timeOrigin:20},steps:[actual]}]};
  const p0 = {...identity,id:'Zero',steps:[step],observations};
  const draft = {id:'One',status:'complete',version:'1',steps:[{...step,step_id:'value',business_object:'#region',
    field_identity:{role:'combobox',id:'region'},operation:'aiInput',phase:'test',target:'Region',
    expect:{selector:'#region',value:'2'},observe:{control:{selector:'#region',value:'2'}}}]};
  async function run(method,runId,compare_only=false,review_only=false) {
    save(observations,archive);
    p0.observations_sha256 = sha(observations);
    if (method === 'explore-chrome') {
      const file = path.join(dir,'request.json');
      const steps = draft.steps.map(({operation,target,phase,expect,observe,...s}) =>
        ({...s,chrome:{action:operation==='aiTap'?'click':'fill',value:s.value,verify:observe}}));
      save(file,{draft:{...draft,steps},p0,run_id:runId,branch_id:'main',attempt_ref:'1',target_url,
        approval_ref:'offline-fixture',compare_only,review_only});
      return chrome.prepare(dir,file,sha(file));
    }
    return midscene.runP1Exploration({outputRoot:dir,runId,draft,p0,compare_only,review_only});
  }
  return {dir,draft,p0,archive,actual,run};
}

for (const method of ['explore-chrome','midscene']) {
  test(method+' references only the proven value and preserves the blocked original through review',async t=>{
    const {dir,run,p0} = sample(t);
    const result = await run(method,'pure');
    assert.equal(result.next_action,'review');
    const review = await reviewP1(result);
    const [entry] = review.entries;
    assert.equal(entry.classification,'reference');
    assert.equal(entry.p0_ref.stage,'explore-chrome');
    assert.equal(entry.p0_ref.case_version,'sha256:'+sha(path.join(dir,'chrome-plan.json')));
    assert.equal(entry.p0_ref.fact.value,'2');
    assert.equal(entry.p0_ref.fact.source_status,'blocked');
    assert.equal(review.next_action,'deliver');
    assert.equal(read(p0.observations).cases[0].steps[0].status,'blocked');
    assert.equal(sha(p0.observations),p0.observations_sha256);
    assert.equal(fs.existsSync(path.join(dir,'运行')),false);
    const other = await run(method,'tampered');
    const h = read(other.p1_handoff);
    h.entries[0].p0_ref.fact.value = '9';
    save(other.p1_handoff,h);
    await assert.rejects(reviewP1(other),/evidence/i);
  });

  test(method+' classifies all items offline and refuses unsupported attributes or objects',async t=>{
    const {dir,draft,actual,run} = sample(t);
    const [s] = draft.steps;
    const add = (step_id,more)=>draft.steps.push({...s,step_id,...more});
    add('label',{observe:{control:{...s.observe.control,label:'Region'}}});
    add('other',{field_identity:{role:'combobox',id:'other'}});
    add('unbound',{field_identity:undefined});
    add('changed',{value:'C'});
    add('color',{evidence_required:'color'});
    add('other-condition',{condition:'second form'});
    const result = await run(method,'mixed',true);
    assert.deepEqual(result.entries.map(e=>e.classification),['reference',...Array(5).fill('insufficient-evidence'),'new-branch']);
    assert.equal(fs.existsSync(path.join(dir,'运行')),false);
    assert.equal(fs.existsSync(path.join(dir,'P1评审')),false);
    const review = await reviewP1(await run(method,'review',false,true));
    assert.deepEqual(review.entries,result.entries);
    assert.equal(review.next_action,'ask-user');
    assert.deepEqual(review.unresolved.map(e=>e.step_id),['label','other','unbound','changed','color','other-condition']);
    assert.equal(fs.existsSync(path.join(dir,'运行')),false);
    actual.control_result.actual.value = '3';
    assert.equal((await run(method,'wrong',true)).entries[0].classification,'insufficient-evidence');
    actual.control_result.actual.value = '2';
    actual.write_state = 'write_outcome_unknown';
    assert.equal((await run(method,'unknown',true)).entries[0].classification,'insufficient-evidence');
  });
}

for (const method of ['explore-chrome','midscene']) {
  for (const kind of ['control','click']) {
    test(method+' scopes '+kind+' facts to the recorded frame and document',async t=>{
      const {dir,draft,archive,actual,run}=sample(t);
      const file=path.join(dir,'chrome-plan.json');
      const plan=read(file);
      const [source]=plan.steps;
      const [target]=draft.steps;
      const frame={selector:'#panel',title:'Form',url:'http://127.0.0.1:8080/panel'};
      if (kind==='click') {
        const visible={selector:'#receipt',text:'done'};
        Object.assign(source,{action:'click',condition:target.condition,business_object:'select',verify:{visible}});
        Object.assign(actual,{operation:'click',action_tool:'click',status:'passed',page_result:{...visible,status:'passed',actual:'done'}});
        actual.locator.selector='select';
        Object.assign(target,{operation:'aiTap',business_object:'select',observe:{visible}});
        for (const key of ['value','expect','field_identity']) delete target[key];
        delete source.value;
      }
      source.verify.frame=frame;
      actual.frame=actual.locator.frame={...frame,timeOrigin:42};
      save(file,plan);
      archive.plan_sha256=sha(file);
      const classify=async id=>(await run(method,id,true)).entries[0].classification;
      assert.equal(await classify('main'),'insufficient-evidence');
      target.observe.frame={...frame,selector:'#other'};
      assert.equal(await classify('other'),'insufficient-evidence');
      target.observe.frame={...frame};
      assert.equal(await classify('same'),'reference');
      target.observe.frame={...frame,timeOrigin:43};
      assert.equal(await classify('later'),'insufficient-evidence');
      target.observe.frame=frame;
      actual.locator.frame={...actual.frame,timeOrigin:45};
      assert.equal(await classify('mixed'),'insufficient-evidence');
    });
  }
}
