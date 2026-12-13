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

for (const method of ['explore-chrome','midscene']) {
  test(method+' separates a verified status from failure, pending feedback and missing monitoring',async t=>{
    const {dir,draft,p0,archive,actual,run}=sample(t);
    const file=path.join(dir,'chrome-plan.json'),plan=read(file);
    const [source]=plan.steps,[target]=draft.steps;
    const visible={selector:'#status',text:'Approved'};
    const intent='Check audit', expected_result='Approved';
    p0.steps=[{step_id:source.step_id,action:intent,expected_result,condition:target.condition,business_object:'#review'}];
    Object.assign(source,{intent,expected_result,action:'click',condition:target.condition,
      business_object:'#review',verify:{visible}});
    delete source.value;
    save(file,plan);
    archive.plan_sha256=sha(file);
    Object.assign(target,{action:intent,expected_result,operation:'aiTap',business_object:'#review',observe:{visible}});
    for (const key of ['value','expect','field_identity']) delete target[key];
    Object.assign(actual,{action:intent,expected_result,operation:'click',action_tool:'click',status:'failed',
      page_result:{selector:'#status',status:'passed',actual:'Approved'},
      feedback:{coverage:{gap:'listener stopped'}},findings:[
        {occurrence_id:'fail',status:'failed',impact:'wrong flash'},
        {occurrence_id:'later',status:'pending',impact:'unexpected toast',image_missing_reason:'toast disappeared'}]});
    actual.locator.selector='#review';
    const handoff=await run(method,'only');
    const reviewed=await reviewP1(handoff);
    assert.equal(reviewed.next_action,'deliver');
    const [entry]=reviewed.entries;
    assert.equal(entry.classification,'reference');
    assert.equal(entry.p0_ref.scope.source_status,'failed');
    assert.equal(entry.p0_ref.scope.business_object,'#review');
    assert.equal(entry.p0_ref.scope.expected_result,'Approved');
    assert.deepEqual(entry.p0_ref.scope.findings.map(f=>f.status),['failed','pending']);
    assert.equal(entry.p0_ref.scope.monitoring_gap,'listener stopped');
    assert.equal(entry.p0_ref.scope.findings[1].image_missing_reason,'toast disappeared');
    assert.deepEqual((await reviewP1(handoff)).entries,reviewed.entries);
    assert.equal(fs.existsSync(path.join(dir,'运行')),false);
    draft.steps.push({...target,step_id:'process',evidence_required:'error-free-process'});
    const mixed=await reviewP1(await run(method,'mixed-review',false,true));
    assert.deepEqual(mixed.entries.map(e=>e.classification),['reference','insufficient-evidence']);
    assert.equal(mixed.unresolved[0].reason,'process-monitoring-gap');
    assert.equal(mixed.entries[1].p0_ref,null);
    actual.page_result.actual='Rejected';
    assert.equal((await run(method,'conflict',true)).entries[0].classification,'insufficient-evidence');
  });
}

for(const method of ['explore-chrome','midscene']) {
  test(method+' legacy values do not prove no-error monitoring or survive conflicting histories',async t=>{
    const {dir,draft,actual,run,p0}=sample(t);
    const [value]=draft.steps;
    const feedback={expectation:'no-error',channels:[{kind:'toast',selector:'.err',severity:'error'}]};
    draft.steps.push({...value,step_id:'check',feedback});
    const result=await run(method,'legacy',true);
    assert.equal(result.entries[0].classification,'reference');
    assert.equal(result.entries[1].reason,'process-monitoring-gap');
    assert.equal(result.entries[0].p0_ref.scope.monitoring_gap,'monitoring-not-recorded');
    const handoff=await run(method,'frozen',false,true);
    await reviewP1(handoff);
    save(path.join(dir,'anomaly-decisions.json'),[{run_id:'unrelated'}]);
    assert.equal((await run(method,'broken',true)).entries[0].reason,'review-history-unverified');
    await assert.rejects(reviewP1(handoff),/Evidence/);
    assert.equal(sha(p0.observations),p0.observations_sha256);
    assert.equal(actual.status,'blocked');
  });
}


for(const method of ['explore-chrome','midscene']) {
  test(method+' reuses only an explicitly monitored error-free step, bound to the same document and channels',async t=>{
    const {dir,draft,actual,run,archive}=sample(t);
    const file=path.join(dir,'chrome-plan.json'),plan=read(file);
    const [target]=draft.steps;
    const channels=[{kind:'toast',selector:'.err',severity:'error'}];
    plan.steps[0].feedback=target.feedback={expectation:'no-error',channels};
    save(file,plan);
    archive.plan_sha256=sha(file);
    actual.status='passed';
    actual.findings=[];
    const binding=archive.cases[0].browser_binding;
    actual.feedback={step_id:'original',expectation:'no-error',channels,binding,frame:null,baseline:[],events:[],
      document:{url:binding.url,timeOrigin:binding.timeOrigin},actions:[{tool:'fill',at_ms:23}],
      coverage:{started_ms:12,ended_ms:32,termination:'complete'}};
    assert.equal((await run(method,'exact',true)).entries[0].classification,'reference');
    actual.feedback.document.timeOrigin=29;
    assert.equal((await run(method,'other-document',true)).entries[0].reason,'process-not-proven');
    actual.feedback.document.timeOrigin=binding.timeOrigin;
    target.feedback={expectation:'no-error',channels:[{...channels[0],selector:'.extra'}]};
    assert.equal((await run(method,'other-channel',true)).entries[0].reason,'process-not-proven');
    target.feedback=plan.steps[0].feedback;
    actual.feedback.events=[{visible:true,text:'Unexpected error',at_ms:27,channel:0}];
    assert.equal((await run(method,'unexpected',true)).entries[0].reason,'process-not-proven');
  });
}

for (const method of ['explore-chrome','midscene']) {
  test(method+' binds legacy approval evidence to the task in the original guard and response',async t=>{
    const {dir,draft,p0,actual,run,archive}=sample(t);
    const file=path.join(dir,'chrome-plan.json'),plan=read(file);
    const visible={selector:'#status',text:'A-17 Approved'};
    const prior={step_id:'original',action:'Approve A-17',condition:plan.target_url,
      expected_result:visible.text,business_object:'#approve',object_id:'A-17'};
    p0.steps=[prior];
    const target={strategy:'snapshot',selector:'#approve',role:'button',name:'Approve'};
    plan.steps=[{step_id:'original',intent:prior.action,action:'click',expected_result:visible.text,target,
      write_guard:{object:{text:'A-17'}},verify:{visible,response:{object:{value:'A-17'}}}}];
    save(file,plan);
    archive.plan_sha256=sha(file);
    Object.assign(actual,{action:prior.action,operation:'click',action_tool:'click',status:'passed',
      expected_result:visible.text,actual_result:visible.text,page_result:{status:'passed',actual:visible.text,selector:visible.selector},
      locator:{pageId:1,uid:'1_2',snapshot_excerpt:'uid=1_2 button "Approve"',snapshot_receipt_ref:'snap',selector:'#approve'},
      interface_result:{status:'passed',matches:1,object:{value:'A-17'},response_object:'A-17'},
      write_result:{object_id:'A-17',acceptance:'accepted'}});
    const approved={...prior,step_id:'approved',operation:'aiTap',target:'Approve',phase:'test',observe:{visible}};
    draft.steps=[approved,{...approved,step_id:'other',object_id:'A-18'},{...approved,step_id:'missing',object_id:undefined}];
    const {entries}=await run(method,'matches',true);
    assert.equal(entries[0].p0_ref.scope.object_id,'A-17');
    assert.deepEqual(entries.slice(1).map(e=>e.reason),['business-object-mismatch','business-object-mismatch']);
    actual.interface_result.response_object='A-18';
    assert.equal((await run(method,'wrong-receipt',true)).entries[0].reason,'business-object-mismatch');
    actual.interface_result.response_object='A-17';
    actual.locator.snapshot_excerpt='uid=1_2 button "Another object"';
    assert.equal((await run(method,'different-name',true)).entries[0].classification,'insufficient-evidence');
  });
}

for (const method of ['explore-chrome','midscene']) {
  test(method+' checks and carries a known case version from the selected batch member',async t=>{
    const {dir,run,p0,archive}=sample(t);
    const file=path.join(dir,'chrome-plan.json');
    const selected={...read(file),case_version:'v1'};
    save(file,{run_id:'p0',cases:[{...selected,case_id:'other',case_version:'v7'},selected]});
    archive.plan_sha256=sha(file);
    p0.version='v1';
    const valid=await run(method,'same-version');
    const [entry]=(await reviewP1(valid)).entries;
    assert.equal(entry.p0_ref?.case_version,'v1');
    assert.equal(entry.p0_ref.plan_sha256,archive.plan_sha256);
    p0.version='v2';
    assert.equal((await run(method,'other-version',true)).entries[0].reason,'case-version-mismatch');
    delete p0.version;
    archive.cases[0].case_version='v3';
    assert.equal((await run(method,'conflict',true)).entries[0].reason,'case-version-mismatch');
  });
}
