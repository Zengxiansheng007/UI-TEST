const {png,dimensions,reviewPage}=require('../skills/explore-chrome/tests/page_sample.cjs');
const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path');
const {spawnSync}=require('node:child_process');
const {createHash}=require('node:crypto');
const {runP1Exploration}=require('../skills/explore/scripts/exploration_stage.cjs');
const {prepare}=require('../skills/explore-chrome/scripts/p1_exploration.cjs');
const {reviewP1}=require('../skills/review/scripts/p1_review.cjs');
const read=file=>JSON.parse(fs.readFileSync(file));
const sha=file=>createHash('sha256').update(fs.readFileSync(file)).digest('hex');
const save=(file,value)=>fs.writeFileSync(file,JSON.stringify(value));
const target_url='http://127.0.0.1:8080/tasks';
const identity={run_id:'old',case_id:'P0',branch_id:'main',attempt_ref:'2'};
const visible={selector:'#status',text:'Approved'};
const check={step_id:'seen',action:'Read status',condition:'ready',expected_result:'Approved',business_object:'#status'};
const readStep={...check,operation:'read',phase:'control',target:'#status',observe:{visible}};
const chromeStep={...check,chrome:{action:'read',verify:{visible}}};

function fixture(t,source,dest) {
  const root=fs.mkdtempSync(path.join(require('node:os').tmpdir(),'p1-facts-'));
  t.after(()=>fs.rmSync(root,{recursive:true,force:true}));
  const dir=path.join(root,'运行','original');
  fs.mkdirSync(dir,{recursive:true});
  const observations=path.join(dir,'observations.json');
  const image=path.join(dir,'result.png');
  fs.writeFileSync(image,png);
  const ref={path:image,point:'after',step_id:'seen',stage:source,...identity,sha256:sha(image)};
  const actual={...check,operation:'read',action_actor:'none',verification_actor:'playwright',status:'failed',
    page_result:{status:'passed',selector:'#status',actual:'Approved'},images:[ref],
    findings:[{occurrence_id:'flash',status:'failed',impact:'wrong flash'},
      {occurrence_id:'unknown',status:'pending',impact:'unexpected notification'}]};
  const row={...identity,node_id:'n1',steps:[actual]};
  const archive={stage:source,execution_method:source,run_id:'old',cases:[row]};
  if(source==='midscene'){
    fs.mkdirSync(path.join(root,'版本'));
    const bind=(source,data)=>{
      const bytes=JSON.stringify(data),sha256=createHash('sha256').update(bytes).digest('hex');
      const entry='版本/'+sha256.slice(0,32)+'.json';
      fs.writeFileSync(path.join(root,entry),bytes);
      return {source,sha256,entry};
    };
    row.binding={...bind('selected-plan.json',{page_steps:[readStep]}),node_id:'n1',
      dependencies:[bind('confirmed-scope.json',{url:target_url})]};
  }else{
    const plan=path.join(dir,'chrome-plan.json');
    save(plan,{...identity,target_url,steps:[{...check,intent:check.action,...chromeStep.chrome}]});
    archive.plan_sha256=sha(plan);
    row.browser_binding={url:target_url,pageId:1,targetId:'t',timeOrigin:9};
    Object.assign(actual,{action_actor:'chrome-devtools-mcp',action_tool:'take_snapshot',
      action_receipt_ref:'read-1',actual_result:'Approved',
      locator:{selector:'#status',pageId:1,uid:'2_1',snapshot_excerpt:'uid=2_1 status'}});
  }
  const p0={...identity,id:'P0',steps:[check],observations};
  const draft={id:'P1',version:'v1',target_url,status:'complete',
    steps:[{...(dest==='midscene'?readStep:chromeStep),step_id:'value'}]};
  const calls=[];
  const page={context:()=>({}),frames:()=>[],screenshot:async()=>png,
    mainFrame:()=>({evaluate:async()=>dimensions}),locator:selector=>({
    click:async()=>calls.push(selector),count:async()=>1,isVisible:async()=>true,innerText:async()=>'Approved'})};
  async function run(run_id,options={}){
    if (!fs.existsSync(observations) || !require('node:util').isDeepStrictEqual(read(observations),archive))
      save(observations,archive);
    p0.observations_sha256=sha(observations);
    const common={draft,p0,approval_ref:'local fixture',...options};
    if(dest==='midscene')return runP1Exploration({reviewPage,...common,outputRoot:root,runId:run_id,page});
    const file=path.join(root,'request.json');
    save(file,{...common,run_id,branch_id:'main',attempt_ref:'1',target_url});
    return prepare(root,file,sha(file));
  }
  return {root,draft,p0,actual,calls,page,run,ref};
}
for(const source of ['midscene','explore-chrome']) for(const dest of ['midscene','explore-chrome']){
  test(source+' -> '+dest+': terminal readback survives a separate failure without proving a clean process',async t=>{
    const {root,draft,p0,actual,calls,run,ref}=fixture(t,source,dest);
    const full=await run('full');
    const [entry]=read(full.p1_handoff).entries;
    assert.equal(entry.classification,'reference');
    assert.equal(entry.p0_ref.attempt_ref,'2');
    assert.deepEqual(entry.p0_ref.scope.images,[ref]);
    assert.deepEqual(entry.p0_ref.scope.findings.map(f=>f.effective),['failed','pending']);
    const request=path.join(root,'main.json');
    save(request,{p1_handoff:full.p1_handoff});
    const child=spawnSync(process.env.UI_TEST_PYTHON||'python',['-B',path.resolve(__dirname,
      '../skills/ui-test/scripts/ui_test_suite.py'),'p1-review',request],{encoding:'utf8'});
    assert.equal(child.status,0,child.stderr);
    assert.deepEqual(JSON.parse(child.stdout).entries,(await reviewP1(full)).entries);
    draft.steps.push({...draft.steps[0],step_id:'process',evidence_required:'error-free-process'});
    const comparison=await run('offline',{compare_only:true});
    assert.deepEqual(comparison.entries.map(e=>e.classification),['reference','insufficient-evidence']);
    const ignored=await run('look',{review_only:true,approved_step_ids:['process']});
    const deferred=await run('defer',{approved_step_ids:[]});
    for(const handoff of [ignored,deferred]) {
      assert.deepEqual((await reviewP1(handoff)).unresolved.map(e=>e.step_id),['process']);
      assert.deepEqual((await reviewP1(handoff)).entries,comparison.entries);
    }
    assert.equal(sha(p0.observations),entry.p0_ref.observations_sha256);
    assert.equal(sha(ref.path),ref.sha256);
    assert.deepEqual(calls,[]);
    assert.deepEqual(fs.readdirSync(path.join(root,'运行')),['original']);
    assert.equal(fs.existsSync(path.join(root,'report')),false);
    actual.page_result.actual='Rejected';
    assert.equal((await run('conflict',{compare_only:true})).entries[0].classification,'insufficient-evidence');
  });

  for(const state of ['write_outcome_unknown','write_succeeded_verified']){
    test(source+' -> '+dest+': '+state+' survives a renamed step, selector and request',async t=>{
      const {root,draft,actual,calls,run,page}=fixture(t,source,dest);
      Object.assign(actual,{operation:'click',status:state==='write_outcome_unknown'?'unknown':'passed',
        write_state:state,interface_result:{method:'POST',pathname:'/send',object:{key:'id',value:'7'}}});
      const next={step_id:'another',action:'Submit from details',expected_result:'Approved',condition:'updated',
        business_object:'#another'};
      const step=dest==='midscene'?{...next,operation:'click',phase:'preparation',target:'#another',
        risk_level:'r2-ui-write-test',expect:visible}:{...next,chrome:{action:'click',max_actions:1,
          target:{strategy:'snapshot',selector:'#another',name:'Submit',role:'button'},
          risk_level:'r2-ui-write-test',verify:{visible}}};
      draft.steps=[step];
      const result=await run('new',{approved_step_ids:['another']});
      assert.equal(result.next_action,'review');
      assert.equal(read(result.p1_handoff).stop?.prior_step_id,'seen');
      const proposal={id:'retry',question:'Submit from details?',target_url,step:{...step,step_id:'third'}};
      const later=await run('later',{review_only:true});
      assert.equal((await reviewP1({...later,points:[proposal]})).questions.length,1);
      const reply=await reviewP1({...later,decisions:{retry:'approve'},approval_ref:'isolated example',page});
      assert.equal(reply.stop?.prior_step_id,'seen');
      assert.equal(reply.exploration_handoff,undefined);
      assert.deepEqual(calls,[]);
      assert.deepEqual(fs.readdirSync(path.join(root,'运行')),['original']);
    });
  }
}

test('an acknowledged Midscene gap and its pending questions survive re-entry without a second stage',async t=>{
  const {root,draft,calls,run}=fixture(t,'midscene','midscene');
  const step={step_id:'new',action:'Open row',condition:'new',expected_result:'Approved',
    operation:'click',phase:'preparation',target:'#show',expect:visible};
  draft.steps.push(step,{...step,step_id:'another',requires:['new'],target:'#next'},
    {...step,step_id:'later',target:'#later'});
  const approved={approved_step_ids:['new','another']};
  const result=await run('partial',approved);
  assert.deepEqual(calls,['#show','#next']);
  const [row]=read(result.observations).cases;
  assert.deepEqual(row.steps.map(s=>s.images[0].onsite.decision),['verified','verified']);
  const initial=await reviewP1(result);
  assert.deepEqual(initial.entries.map(e=>e.execution),['not-executed','arrival','gap','not-executed']);
  assert.deepEqual(initial.unresolved.map(e=>e.step_id),['later']);
  assert.equal((await run('partial',approved)).p1_handoff,result.p1_handoff);
  assert.deepEqual((await reviewP1(result)).entries,initial.entries);
  assert.deepEqual(calls,['#show','#next']);
  const records=fs.readdirSync(path.join(root,'运行'),{recursive:true});
  assert.equal(records.filter(name=>path.basename(name)==='observations.json').length,2);
  const reports=fs.readdirSync(path.join(root,'report'),{recursive:true});
  assert.equal(reports.filter(name=>name.endsWith('.html')).length,1);
  assert.ok(fs.existsSync(result.report_html));
  await assert.rejects(run('partial',{approved_step_ids:['later']}),/reserved|changed/);
});

test('a Midscene reservation also stops a renamed Chrome write before the publisher has a receipt',async t=>{
  const {root,draft,p0,run}=fixture(t,'midscene','midscene');
  const response={pathname:'/submit',method:'POST',object:{key:'id',value:'one'}};
  draft.steps=[{step_id:'submit',action:'Create',condition:'new',expected_result:'Approved',
    operation:'click',phase:'preparation',target:'#create',risk_level:'r2-ui-write-test',expect:visible}];
  const result=await run('once',{approved_step_ids:['submit']});
  assert.ok(result.p1_handoff);
  const again={...draft,steps:[{step_id:'changed',condition:'already opened',action:'Finalize',
    expected_result:'Approved',business_object:'#new',
    chrome:{action:'click',risk_level:'r2-ui-write-test',verify:{response,visible}}}]};
  const file=path.join(root,'retry.json');
  save(file,{p0,draft:again,run_id:'twice',branch_id:'later',attempt_ref:'2',approval_ref:'fixture',
    target_url,approved_step_ids:['changed']});
  const stopped=prepare(root,file,sha(file));
  assert.equal(stopped.next_action,'review');
  assert.equal(read(stopped.p1_handoff).stop.prior_run_id,'once');
  const records=fs.readdirSync(path.join(root,'运行'),{recursive:true});
  assert.equal(records.filter(name=>path.basename(name)==='observations.json').length,2);
  const reports=fs.readdirSync(path.join(root,'report'),{recursive:true});
  assert.equal(reports.filter(name=>name.endsWith('.html')).length,1);
});

test('an accepted Midscene submission needs its object and a unique matching receipt, not a status flag',async t=>{
  const {root,draft,p0,actual,run}=fixture(t,'midscene','midscene');
  const response={method:'POST',pathname:'/approve',object:{key:'id',value:'A-1'}};
  const observe={visible,response,write:{level:'accepted'}};
  const selected={...check,operation:'aiTap',phase:'test',target:'Approve',observe};
  const original=await run('before',{compare_only:true});
  const source=read(p0.observations).cases[0].binding.entry;
  const plan=path.join(root,source);
  // Use a fresh, independently bound plan for this synthetic attempt.
  const bytes=JSON.stringify({page_steps:[selected]});
  const digest=createHash('sha256').update(bytes).digest('hex');
  const entry='版本/'+digest.slice(0,32)+'.json';
  fs.writeFileSync(path.join(root,entry),bytes);
  assert.ok(fs.existsSync(plan));
  assert.equal(original.entries[0].classification,'reference');
  const archive=read(p0.observations);
  Object.assign(archive.cases[0].binding,{entry,sha256:digest});
  Object.assign(actual,{operation:'aiTap',action_actor:'midscene',status:'passed',
    interface_result:{status:'passed',matches:1,object:response.object,response_object:'A-1'},
    write_result:{acceptance:'accepted',object_id:'A-1'}});
  archive.cases[0].steps=[actual];
  const observations=path.join(root,'运行','other','observations.json');
  fs.mkdirSync(path.dirname(observations));
  const prove=async object_id=>{
    save(observations,archive);
    draft.steps=[{...selected,step_id:'check',object_id}];
    const {entries}=await runP1Exploration({reviewPage,p0:{...p0,observations,observations_sha256:sha(observations)},
      draft,runId:'compare',outputRoot:root,compare_only:true});
    return entries[0];
  };
  assert.equal((await prove()).classification,'insufficient-evidence');
  assert.equal((await prove('A-1')).p0_ref?.scope.object_id,'A-1');
  actual.interface_result.matches=2;
  assert.equal((await prove('A-1')).classification,'insufficient-evidence');
});

test('a closed page preserves the first receipt and cannot dispatch the dependent gap',async t=>{
  const {page,draft,calls,run}=fixture(t,'midscene','midscene');
  page.isClosed=()=>true;
  const step={step_id:'open',action:'Open row',condition:'new',expected_result:'Approved',
    operation:'click',phase:'preparation',target:'#show',expect:visible};
  draft.steps=[step,{...step,step_id:'next',target:'#next',requires:['open']}];
  const request={approved_step_ids:['open','next']};
  const result=await run('closed',request);
  const [row]=read(result.observations).cases;
  assert.equal(row.stopped_before,'next');
  assert.equal(row.steps[0].images[0].onsite.decision,'pause');
  assert.equal(read(result.p1_handoff).entries[1].current_ref,null);
  assert.equal((await run('closed',request)).p1_handoff,result.p1_handoff);
  assert.deepEqual(calls,['#show']);
});

/** Isolated page double. The real P1 stage binds its runner inside the project. */
function scopedFixture(t,source='midscene'){
  const sample=fixture(t,source,'midscene');
  const {root,draft,actual}=sample;
  const permission={project:'Example',environment:'test',entry:target_url,account:'reader',role:'reader',
    module:'tasks',object:'#status',effect:'read',delivery:'local',recovery:'stop'};
  const scope=step=>({...step,permission:{...permission,object:step.business_object}});
  draft.steps=draft.steps.map(scope);
  const instruction={source:'user',ref:'original-request',text:'Check this task status',decisions:{seen:permission}};
  const consent={task_id:'task-status',instruction};
  const calls=path.join(root,'calls.txt');
  const runner=path.join(root,'example.cjs');
  const stage=require.resolve('../skills/explore/scripts/exploration_stage.cjs');
  const sampleFile=require.resolve('../skills/explore-chrome/tests/page_sample.cjs');
  fs.writeFileSync(runner,`
    const {png,dimensions,reviewPage}=require(${JSON.stringify(sampleFile)});
    const fs=require('node:fs');
    const page={url:()=>${JSON.stringify(target_url)},context:()=>({}),frames:()=>[],screenshot:async()=>png,
      mainFrame:()=>({evaluate:async()=>dimensions}),locator:selector=>({
        click:async()=>fs.appendFileSync('calls.txt','click '+selector+'\\n'),count:async()=>1,
        isVisible:async()=>true,innerText:async()=>{fs.appendFileSync('calls.txt','read '+selector+'\\n');return 'Approved';}})};
    const request=JSON.parse(fs.readFileSync('input.json'));
    const stage=require(${JSON.stringify(stage)});
    const run=request.seed?stage.runExplorationStage:stage.runP1Exploration;
    run({...request,page,reviewPage})
      .then(x=>fs.writeFileSync('result.json',JSON.stringify(x))).catch(e=>{console.error(e);process.exitCode=1});
  `);
  async function run(options={}){
    if(!options.seed && !fs.existsSync(sample.p0.observations)) await sample.run('compare',{compare_only:true});
    save(path.join(root,'input.json'),{outputRoot:root,runId:'p1-status',p0:sample.p0,draft,consent,...options});
    const child=spawnSync(process.execPath,[runner],{cwd:root,encoding:'utf8',timeout:180000});
    assert.equal(child.status,0,child.error?.message || child.stderr);
    return read(path.join(root,'result.json'));
  }
  function effects(){
    const count=(dir,pattern)=>fs.existsSync(path.join(root,dir))?
      fs.readdirSync(path.join(root,dir),{recursive:true}).filter(name=>pattern.test(name)).length:0;
    return {actions:fs.existsSync(calls)?fs.readFileSync(calls,'utf8').trim().split('\n'):[],
      attempts:count('运行',/observations\.json$/)-1,reports:count('report',/\.html$/)};
  }
  return {...sample,actual,run,scope,instruction,effects};
}
const none={actions:[],attempts:0,reports:0};
test('P1 authorized missing read automatically runs only its arrival and read, retaining original findings',async t=>{
  const {draft,actual,run,scope,instruction,effects,p0}=scopedFixture(t);
  delete actual.page_result;
  const arrival=scope({step_id:'open',action:'Show status',condition:'ready',expected_result:'Approved',
    business_object:'#more',operation:'click',phase:'preparation',risk_level:'r0-read-only',target:'#more',expect:visible});
  instruction.decisions.open=arrival.permission;
  draft.steps[0].requires=['open'];
  draft.steps.unshift(arrival);
  const result=await run();
  assert.ok(result.observations,JSON.stringify(result));
  assert.deepEqual(read(result.observations).cases[0].steps.map(s=>s.step_id),['open','value']);
  const h=read(result.p1_handoff);
  assert.equal(h.approval.question_count,0);
  const entry=h.entries[1];
  assert.equal(entry.selection,'original-gap');
  assert.equal(entry.prior_ref.step_id,'seen');
  assert.equal(entry.prior_ref.observations_sha256,sha(p0.observations));
  assert.equal(entry.prior_ref.scope.source_status,'failed');
  assert.equal(entry.prior_ref.scope.monitoring_gap,'monitoring-not-recorded');
  assert.deepEqual(entry.prior_ref.scope.findings.map(f=>f.effective),['failed','pending']);
  assert.deepEqual(h.entries[0].required_by,['value']);
  assert.equal(h.entries[0].execution,'arrival');
  assert.ok(result.consent.attempt.dispatch_ref);
  const before=effects();
  assert.deepEqual([before.attempts,before.reports],[1,1]);
  assert.equal((await run()).p1_handoff,result.p1_handoff);
  assert.deepEqual((await reviewP1(result)).entries,(await reviewP1(result)).entries);
  assert.deepEqual(effects(),before);
});


test('P1 scoped cross-route history and process-only gaps need no page or duplicate report',async t=>{
  const {run,draft,effects}=scopedFixture(t,'explore-chrome');
  draft.steps.push({...draft.steps[0],step_id:'process',evidence_required:'error-free-process'});
  for(const [runId,review_only] of [['look',true],['gap',false]]){
    const result=await run({runId,review_only});
    const h=read(result.p1_handoff);
    assert.equal(h.entries[0].p0_ref.stage,'explore-chrome');
    assert.equal(h.entries[0].p0_ref.step_id,'seen');
    assert.equal(h.entries[1].classification,'insufficient-evidence');
    assert.deepEqual((await reviewP1(result)).unresolved.map(x=>x.step_id),['process']);
    assert.deepEqual(effects(),none);
  }
});

for (const write_state of ['write_outcome_unknown','write_succeeded_verified']){
  test('P1 scoped automatic arrival never replays '+write_state,async t=>{
    const {actual,draft,run,scope,effects,instruction}=scopedFixture(t);
    Object.assign(actual,{operation:'click',write_state});
    const arrival=scope({step_id:'open',action:'Read status',condition:'ready',expected_result:'Approved',
      operation:'click',phase:'preparation',risk_level:'r0-read-only',target:'#status',business_object:'#status',expect:visible});
    instruction.decisions.open=arrival.permission;
    draft.steps[0].requires=['open'];
    draft.steps.unshift(arrival);
    const h=read((await run()).p1_handoff);
    assert.equal(h.stop.prior_step_id,'seen');
    assert.equal(h.stop.write_state,write_state);
    assert.deepEqual(effects(),none);
  });
}

for(const decision of ['deny','defer',null]){
  test('P1 scoped two new goals share one question and persist '+decision+' across review',async t=>{
    const {run,draft,effects,instruction}=scopedFixture(t);
    for(const id of ['first','second']){
      const step={...draft.steps[0],step_id:id,condition:'only '+id};
      draft.steps.push(step);
      instruction.decisions[id]=step.permission;
    }
    const asked=await run();
    assert.equal(asked.next_action,'ask-user');
    assert.deepEqual(asked.question.items.map(i=>i.step_id),['first','second']);
    assert.deepEqual((await run()).question,null);
    assert.deepEqual(effects(),none);
    const p1_answer={source:'user',ref:'turn-2',text:'Only the first',question_ref:asked.question.ref,
      decisions:{first:'approve',...(decision && {second:decision})}};
    const result=await run({p1_answer});
    assert.ok(result.observations,JSON.stringify(result));
    assert.deepEqual(read(result.observations).cases[0].steps.map(s=>s.step_id),['first']);
    const h=read(result.p1_handoff);
    assert.equal(h.approval.question_count,1);
    assert.deepEqual(h.approval.answers,{first:'approve',second:decision??'unanswered'});
    const before=effects();
    assert.deepEqual([before.attempts,before.reports],[1,1]);
    assert.equal((await run()).p1_handoff,result.p1_handoff);
    assert.equal((await run({p1_answer})).p1_handoff,result.p1_handoff);
    assert.deepEqual((await reviewP1(result)).approval,h.approval);
    assert.deepEqual((await reviewP1(result)).unresolved.map(s=>s.step_id),['second']);
    assert.deepEqual(effects(),before);
  });
}
test('P1 scoped a selected goal cannot supply missing authority or use a changed object as original',async t=>{
  const {run,draft,effects}=scopedFixture(t);
  const step=draft.steps[0];
  step.business_object=step.permission.object='#other';
  const asked=await run();
  assert.equal(asked.question.items[0].step_id,'value');
  assert.ok(asked.question.items[0].missing.includes('object'));
  const result=await run({p1_answer:{source:'user',ref:'turn-3',text:'Check this goal',question_ref:asked.question.ref,
    decisions:{value:'approve'}}});
  assert.equal(read(result.p1_handoff).entries[0].selection,'missing-permission');
  assert.deepEqual(effects(),none);
});


test('P1 scoped a second phase keeps the same task budget without treating the new read as a runner repair',async t=>{
  const {root,run,draft,instruction,actual}=scopedFixture(t);
  instruction.model_calls=2;
  const seed={...draft.steps[0],step_id:'seen'};
  const consent={task_id:'task-status',instruction};
  const original=await run({seed:true,runId:'old',consent,cases:[{id:'P0',usesStagePage:true,steps:[seed]}]});
  assert.ok(original.consent.attempt.dispatch_ref);
  delete actual.page_result;
  const updated=await run();
  assert.ok(updated.observations,JSON.stringify(updated));
  assert.equal(updated.consent.journal,original.consent.journal);
  assert.equal(updated.consent.model_calls,2);
  assert.notEqual(updated.consent.attempt.dispatch_ref,original.consent.attempt.dispatch_ref);
});

test('P1 scoped reuses the verified T26 answer under the original ID and honors a pending host stop',async t=>{
  const {root,actual,draft,run,instruction,effects}=scopedFixture(t);
  const {checkConsent}=require('../skills/explore/scripts/first_consent.cjs');
  const consent={task_id:'task-status',instruction};
  const original={...draft.steps[0],step_id:'seen'};
  const request={outputRoot:root,runId:'old',cases:[{id:'P0',steps:[original]}],consent};
  const allowed=instruction.decisions;
  instruction.decisions={};
  const asked=checkConsent(request);
  consent.answer={source:'user',ref:'scope-reply',text:'Allow this status read',question_ref:asked.question.ref,decisions:allowed};
  assert.equal(checkConsent(request).allowed,true);
  delete actual.page_result;
  consent.events=[{kind:'host',ref:'host-paused',reason:'Waiting for test page',pending:true}];
  const result=await run({consent});
  assert.equal(result.next_action,'review');
  assert.equal(result.consent.decisions[0].status,'interrupted');
  assert.equal(result.consent.decisions[0].sources.object,'scope-reply');
  const h=read(result.p1_handoff);
  assert.equal(h.entries[0].permission_sources.object,'scope-reply');
  assert.equal(h.approval.question_count,0);
  assert.equal(result.consent.counts.business,1);
  assert.deepEqual(effects(),none);
});

test('P1 scoped a user-selected task-only permission never becomes a durable project decision',async t=>{
  const {root,draft,run,instruction}=scopedFixture(t);
  fs.writeFileSync(path.join(root,'ui-test.project.yaml'),'name: test\n');
  Object.assign(instruction,{mode:'explore',requested:instruction.decisions});
  const step=draft.steps[0];
  step.business_object=step.permission.object='#other';
  const asked=await run();
  const result=await run({p1_answer:{source:'user',ref:'new-read',text:'Only this task',
    question_ref:asked.question.ref,decisions:{value:'approve'},permissions:{value:step.permission},
    choices:{value:{object:'task'}}}});
  assert.ok(result.observations);
  const {projectConsent}=require('../skills/explore/scripts/project_consent.cjs');
  const approved=projectConsent(root,'task-status').find(step.permission);
  assert.equal(approved.sources.object,'new-read');
  assert.equal(approved.duration,'task');
  assert.equal(projectConsent(root,'unrelated').find(step.permission),undefined);
});

for (const duration of ['project','task'])
test('P1 scoped '+duration+' permission covers only the effect, never both additional goals',async t=>{
  const {root,actual,draft,run,instruction,effects}=scopedFixture(t);
  fs.writeFileSync(path.join(root,'ui-test.project.yaml'),'name: test\n');
  const {checkConsent}=require('../skills/explore/scripts/first_consent.cjs');
  const original={...draft.steps[0],step_id:'seen'};
  Object.assign(instruction,{mode:'explore',duration,requested:instruction.decisions});
  const consent={task_id:'task-status',instruction};
  const initial=checkConsent({outputRoot:root,runId:'old',cases:[{id:'P0',steps:[original]}],consent});
  assert.ok(initial.decisions[0].project_ref);
  instruction.decisions={};
  instruction.ref='later-stage';
  delete actual.page_result;
  for (const id of ['other','last']) draft.steps.push({...original,step_id:id,condition:'only '+id});
  consent.events=[{kind:'host',ref:'paused',reason:'Waiting for host',pending:true}];
  const asked=await run({consent});
  assert.deepEqual(asked.question.items.map(i=>[i.step_id,i.missing]),[['other',[]],['last',[]]]);
  const result=await run({consent,p1_answer:{source:'user',ref:'choice',text:'Only other',question_ref:asked.question.ref,
    decisions:{other:'approve',last:'deny'}}});
  assert.deepEqual(result.consent.decisions.map(d=>[d.step_id,d.status,d.sources.object]),
    [['value','interrupted','original-request'],['other','interrupted','original-request']]);
  assert.equal(result.consent.counts.business,1);
  assert.deepEqual(effects(),none);
});

test('P1 carries the concrete item selected from an approved finite set into the read-only stage',async t=>{
  const {root,draft,instruction,actual,run}=scopedFixture(t);
  fs.writeFileSync(path.join(root,'ui-test.project.yaml'),'name: test');
  delete actual.page_result;
  const step=draft.steps[0];
  step.permission.object='set:["#status","#other"]';
  instruction.mode='explore';
  instruction.decisions.seen=step.permission;
  instruction.requested={seen:{...step.permission,business_object:'#status'}};
  const result=await run();
  assert.equal(result.consent.decisions[0].status,'approved');
  assert.equal(result.consent.decisions[0].business_object,'#status');
  assert.equal(result.consent.counts.business,0);
  assert.ok(result.observations);
});

// A real project ledger and isolated local runner. No browser or model.
function changedRead(t,delta={account:'second'},base={},duration='project'){
  const sample=scopedFixture(t);
  const {root,draft,actual,instruction}=sample;
  delete actual.page_result;
  fs.writeFileSync(path.join(root,'ui-test.project.yaml'),'name: test\n');
  const original={...draft.steps[0],step_id:'seen',permission:{...draft.steps[0].permission,...base}};
  const {checkConsent}=require('../skills/explore/scripts/first_consent.cjs');
  Object.assign(instruction,{mode:'explore',decisions:{seen:original.permission},requested:{seen:original.permission},duration});
  const consent={task_id:'task-status',instruction};
  const seed=checkConsent({outputRoot:root,runId:'old',cases:[{id:'P0',steps:[original]}],consent});
  const id=seed.decisions[0].project_ref;
  assert.ok(id);
  const changed=draft.steps[0].permission={...original.permission,...delta};
  Object.assign(instruction,{ref:'later-stage',decisions:{},requested:{seen:changed},duration:'project'});
  const answer=(asked,permissions=delta,options={})=>({p1_answer:{source:'user',ref:'delta-reply',text:'Check only these changes',
    question_ref:asked.question.ref,decisions:{value:'approve'},permissions:{value:permissions},...options}});
  function grantOther(permission) {
    const other=checkConsent({outputRoot:root,runId:'another',cases:[{id:'C',steps:[{...original,permission}]}],
      consent:{task_id:'seed',instruction:{source:'user',mode:'explore',ref:'other',text:'Second pair only',
        requested:{seen:permission},decisions:{seen:permission}}}});
    assert.ok(other.allowed);
  }
  return {...sample,answer,original,changed,id,grantOther};
}

test('P1 delta asks only for the changed account and dispatches once with the original field sources',async t=>{
  const {id,run,answer,effects,draft}=changedRead(t);
  const asked=await run();
  const [item]=asked.question.items;
  assert.deepEqual(item.missing,['account']);
  assert.deepEqual(item.scope,{account:'second'});
  assert.deepEqual(item.permissions,[{step_id:'value',scope:item.scope,missing:['account'],base_ref:id,
    purpose:draft.steps[0].action,duration:'project'}]);
  assert.deepEqual(effects(),none);
  const result=await run(answer(asked));
  assert.equal(result.consent.counts.business,1);
  assert.ok(result.consent.attempt.dispatch_ref);
  const [grant]=result.consent.decisions;
  assert.equal(grant.sources.account,'delta-reply');
  assert.equal(grant.sources.object,'original-request');
  assert.equal(read(result.p1_handoff).entries[0].execution,'gap');
  const before=effects();
  assert.equal(before.attempts,1);
  assert.equal((await run()).p1_handoff,result.p1_handoff);
  assert.deepEqual(effects(),before);
});


test('P1 delta retains its displayed base when a closer grant appears before the answer',async t=>{
  const {id,run,answer,grantOther,changed,instruction,effects}=changedRead(t,
    {account:'third',recipients:'south'},{recipients:'north'});
  const consent={task_id:'task-status',instruction,events:[{kind:'host',ref:'hold',reason:'Offline review',pending:true}]};
  const asked=await run({consent});
  assert.equal(asked.question.items[0].permissions[0].base_ref,id);
  grantOther({...changed,account:'second'});
  const result=await run({consent,...answer(asked)});
  const [decision]=result.consent.decisions;
  assert.equal(decision.sources.object,'original-request');
  assert.equal(decision.sources.recipients,'delta-reply');
  assert.equal(decision.status,'interrupted');
  assert.equal(result.consent.counts.business,1);
  assert.equal((await run({consent})).p1_handoff,result.p1_handoff);
  assert.deepEqual(effects(),none);
});

test('P1 delta with no displayed comparison still needs the full answer after a later grant',async t=>{
  const {run,answer,grantOther,changed,effects}=changedRead(t,{project:'elsewhere',account:'third'});
  const asked=await run();
  assert.deepEqual(asked.question.items[0].scope,changed);
  grantOther({...changed,account:'second'});
  const result=await run(answer(asked,{account:'third'}));
  assert.deepEqual(read(result.p1_handoff).approval.step_ids,[]);
  assert.deepEqual(effects(),none);
});

test('P1 delta groups fields and keeps task choices isolated from future tasks',async t=>{
  const {run,answer,root,changed,original}=changedRead(t,{account:'second',recipients:'groupB'},{recipients:'groupA'});
  const asked=await run();
  assert.deepEqual(asked.question.items.map(i=>i.missing),[['account','recipients']]);
  const result=await run(answer(asked,undefined,{choices:{value:{recipients:'task'}}}));
  assert.ok(result.consent.attempt.dispatch_ref);
  assert.equal(result.consent.counts.business,1);
  const {projectConsent}=require('../skills/explore/scripts/project_consent.cjs');
  assert.equal(projectConsent(root,'task-status').find(changed).duration,'task');
  const next=projectConsent(root,'another');
  assert.equal(next.find(changed),undefined);
  assert.equal(next.find({...changed,recipients:'groupA'}).sources.account,'delta-reply');
  assert.ok(next.find(original.permission));
});

test('P1 delta never combines two approved pairs or carries an expired task grant',async t=>{
  const {run,grantOther,changed,id}=changedRead(t,{account:'second'},{recipients:'groupA'});
  grantOther({...changed,recipients:'groupC'});
  const asked=await run();
  assert.deepEqual(asked.question.items[0].missing,['account']);
  assert.equal(asked.question.items[0].permissions[0].base_ref,id);
  const other=changedRead(t,{}, {},'task');
  const cross=await other.run({consent:{task_id:'different',instruction:other.instruction}});
  assert.deepEqual(cross.question.items[0].scope,other.changed);
});

for(const option of ['deny','defer','unanswered','partial','foreign','timeout','withdrawn','different-project']){
  test('P1 delta stops without dispatch on '+option,async t=>{
    const fixture=changedRead(t,option==='different-project'?{project:'elsewhere',account:'second'}:
      {account:'second',recipients:'groupB'},{recipients:'groupA'});
    const {run,answer,root,effects,id,changed}=fixture;
    const asked=await run();
    assert.equal((await run()).question,null);
    const input=answer(asked);
    if(option==='different-project'){
      assert.deepEqual(asked.question.items[0].scope,changed);
      input.p1_answer.permissions.value={account:'second',recipients:'groupB'};
    }else if(option==='withdrawn'){
      const {checkConsent}=require('../skills/explore/scripts/first_consent.cjs');
      checkConsent({outputRoot:root,consent:{task_id:'other',instruction:{source:'user',mode:'change',
        ref:'withdraw',action:'revoke',id,text:'Withdraw the old grant'}}});
      await assert.rejects(run(input),/P1 question changed/);
      assert.deepEqual(effects(),none);
      return;
    }else if(option==='foreign' || option==='timeout'){
      if(option==='foreign') input.p1_answer.source='webpage';
      else input.p1_answer.status='timeout';
      await assert.rejects(run(input),/Invalid P1 decision/);
      assert.deepEqual(effects(),none);
      return;
    }else if(option==='partial') input.p1_answer.permissions.value={account:'second'};
    else input.p1_answer.decisions=option==='unanswered'?{}:{value:option};
    const result=await run(input);
    assert.deepEqual(read(result.p1_handoff).approval.step_ids,[]);
    assert.deepEqual(effects(),none);
  });
}


test('P1 delta keeps only expressly approved additions when another field is refused',async t=>{
  const fixture=changedRead(t,{account:'second',recipients:'groupB',delivery:'share'},{recipients:'groupA'});
  const {run,answer,effects,root,original,changed}=fixture;
  const asked=await run();
  const result=await run(answer(asked,undefined,{choices:{value:{account:'project',recipients:'task',delivery:'deny'}}}));
  assert.deepEqual(read(result.p1_handoff).approval.step_ids,[]);
  assert.deepEqual(effects(),none);
  const {projectConsent}=require('../skills/explore/scripts/project_consent.cjs');
  const current=projectConsent(root,'task-status'),future=projectConsent(root,'future');
  assert.equal(current.find(changed),undefined);
  assert.ok(current.find({...changed,delivery:'local'}));
  assert.equal(future.find({...changed,delivery:'local'}),undefined);
  assert.equal(future.find({...original.permission,account:'second'}).sources.account,'delta-reply');
  assert.ok(future.find(original.permission));
});

test('P1 added field asks only for first recipients and preserves the original decision on dispatch',async t=>{
  const {run,answer,id,original,root,changed,effects}=changedRead(t,{recipients:'B'});
  assert.equal(Object.hasOwn(original.permission,'recipients'),false);
  const asked=await run();
  const [item]=asked.question.items;
  assert.deepEqual(item.missing,['recipients']);
  assert.deepEqual(item.scope,{recipients:'B'});
  assert.equal(item.permissions[0].base_ref,id);
  assert.deepEqual(effects(),none);
  const result=await run(answer(asked));
  assert.ok(result.consent.attempt.dispatch_ref);
  assert.equal(result.consent.counts.business,1);
  assert.equal(result.consent.decisions[0].sources.recipients,'delta-reply');
  assert.equal(result.consent.decisions[0].sources.account,'original-request');
  const {projectConsent}=require('../skills/explore/scripts/project_consent.cjs');
  const after=projectConsent(root,'next');
  assert.equal(after.find(original.permission).id,id);
  assert.ok(after.find(changed));
  assert.equal((await run()).p1_handoff,result.p1_handoff);
  assert.equal(effects().attempts,1);
});

test('P1 added field preserves a first temporary recipient even when another change is denied',async t=>{
  const {run,answer,root,original,changed,effects}=changedRead(t,{account:'second',recipients:'B',delivery:'share'});
  const asked=await run();
  assert.deepEqual(asked.question.items[0].scope,{account:'second',recipients:'B',delivery:'share'});
  const result=await run(answer(asked,undefined,{choices:{value:{account:'project',recipients:'task',delivery:'deny'}}}));
  assert.deepEqual(read(result.p1_handoff).approval.step_ids,[]);
  assert.deepEqual(effects(),none);
  const {projectConsent}=require('../skills/explore/scripts/project_consent.cjs');
  const current=projectConsent(root,'task-status'),future=projectConsent(root,'other');
  assert.equal(current.find(changed),undefined);
  assert.equal(current.find({...changed,delivery:'local'})?.duration,'task');
  assert.equal(future.find({...changed,delivery:'local'}),undefined);
  assert.ok(future.find({...original.permission,account:'second'}));
});

test('P1 added field cannot be silently approved, dropped or restored after revocation',async t=>{
  const {run,answer,root,id,effects}=changedRead(t,{recipients:'B'});
  const asked=await run();
  const result=await run(answer(asked,{}));
  assert.deepEqual(read(result.p1_handoff).approval.step_ids,[]);
  assert.deepEqual(effects(),none);
  const again=await run({runId:'again'});
  const {checkConsent}=require('../skills/explore/scripts/first_consent.cjs');
  checkConsent({outputRoot:root,consent:{task_id:'other',instruction:{source:'user',mode:'change',
    ref:'withdraw',action:'revoke',id,text:'Withdraw the prior grant'}}});
  await assert.rejects(run({runId:'again',...answer(again)}),/P1 question changed/);
  assert.deepEqual(effects(),none);
  const reverse=changedRead(t,{}, {recipients:'B'});
  delete reverse.changed.recipients;
  const question=(await reverse.run()).question;
  assert.deepEqual(question.items[0].scope,reverse.changed);
  assert.equal(question.items[0].permissions[0].base_ref,undefined);
});

test('P1 added field keeps the original task limit and cannot cross the project boundary',async t=>{
  const temporary=changedRead(t,{recipients:'B'},{},'task');
  assert.equal((await temporary.run()).question.items[0].permissions[0].duration,'task-status');
  const other=await temporary.run({runId:'cross',consent:{task_id:'next',instruction:temporary.instruction}});
  assert.deepEqual(other.question.items[0].scope,temporary.changed);
  const foreign=changedRead(t,{project:'other',recipients:'B'});
  assert.deepEqual((await foreign.run()).question.items[0].scope,foreign.changed);
});

test('added fields bind the new model scope and service settings without losing the prior task limit',t=>{
  const {root,original}=changedRead(t,{}, {},'task');
  const {checkConsent}=require('../skills/explore/scripts/first_consent.cjs');
  const {projectConsent}=require('../skills/explore/scripts/project_consent.cjs');
  const route={provider:'fixture',model:'offline',fallback:'none',proxy:'direct',destination:'offline',
    cost:'zero',viewport:'sample',data:'fixture'};
  const settings={reasoning_effort:'high',service_tier:'priority'};
  const query=(runId,change,answer)=> {
    const permission={...original.permission,...change};
    return checkConsent({outputRoot:root,runId,cases:[{id:'Check',steps:[{...original,operation:'aiQuery',permission}]}],
      consent:{task_id:'task-status',instruction:{mode:'explore',source:'user',ref:runId,text:'Offline read',requested:{seen:permission}},answer}});
  };
  const approve=(question,fields)=>({source:'user',ref:'grant-'+question.ref,text:'Only these fields',
    question_ref:question.ref,decisions:{seen:fields}});
  const q=query('model',route).question;
  assert.deepEqual(q.items[0].scope,route);
  assert.equal(q.items[0].duration,'task-status');
  const partial=query('model',route,approve(q,{provider:'fixture'}));
  assert.equal(partial.allowed,false);
  assert.equal(projectConsent(root,'task-status').rows.length,1);
  assert.ok(query('model',route,approve(q,route)).allowed);
  const full={...route,...settings};
  const tier=query('tier',full).question;
  assert.deepEqual(tier.items[0].scope,settings);
  assert.equal(query('tier',full,approve(tier,{service_tier:'priority'})).allowed,false);
  assert.equal(projectConsent(root,'task-status').rows.length,2);
  assert.ok(query('tier',full,approve(tier,settings)).allowed);
  assert.equal(projectConsent(root,'next').rows.length,0);
  const additions={account:'B',recipients:'team'};
  const combined=query('extra',{...full,...additions}).question;
  assert.deepEqual(combined.items[0].scope,additions);
});

test('N30 first recipient shares one question with account and fallback but keeps independent choices',t=>{
  const {root,original}=changedRead(t);
  const {checkConsent}=require('../skills/explore/scripts/first_consent.cjs');
  const {projectConsent}=require('../skills/explore/scripts/project_consent.cjs');
  const route={...original.permission,provider:'fixture',model:'offline',fallback:'none',proxy:'direct',
    destination:'offline',cost:'zero',viewport:'sample',data:'fixture'};
  const delta={recipients:'B',account:'second',fallback:'other'};
  const query=(task_id,permission,decisions,answer)=>checkConsent({outputRoot:root,runId:task_id,
    cases:[{id:'Verify',steps:[{...original,operation:'aiQuery',permission}]}],
    consent:{task_id,instruction:{mode:'explore',source:'user',ref:task_id,text:'Offline',
      requested:{seen:permission},decisions:{seen:decisions}},answer}});
  const initial=query('base',route,route);
  const combined={...route,...delta};
  const q=query('change',combined).question;
  assert.deepEqual(q.items.map(item=>item.scope),[delta]);
  assert.equal(q.items[0].base_ref,initial.decisions[0].project_ref);
  const reply=query('change',combined,undefined,{source:'user',text:'Only these choices',ref:'split',question_ref:q.ref,
    decisions:{seen:delta},choices:{seen:{account:'project',recipients:'task',fallback:'deny'}}});
  assert.equal(reply.counts.business,1);
  assert.equal(reply.allowed,false);
  const account={...route,account:'second'};
  assert.equal(projectConsent(root,'change').find({...account,recipients:'B'}).duration,'task');
  const next=projectConsent(root,'future');
  assert.ok(next.find(account));
  assert.ok(next.find(route));
  assert.equal(next.find({...account,recipients:'B'}),undefined);
  assert.equal(next.find(combined),undefined);
  const extra={account:'third',recipients:'C',reasoning_effort:'high',service_tier:'priority'};
  const ask=query('new',{...route,...extra}).question;
  assert.deepEqual(ask.items.map(item=>item.scope),[extra]);
});

function actionChange(t,base={},duration='project'){
  const outputRoot=fs.mkdtempSync(path.join(require('node:os').tmpdir(),'effect-delta-'));
  t.after(()=>fs.rmSync(outputRoot,{recursive:true,force:true}));
  fs.writeFileSync(path.join(outputRoot,'ui-test.project.yaml'),'project: P\n');
  const {checkConsent}=require('../skills/explore/scripts/first_consent.cjs');
  const edit={project:'P',environment:'test',entry:'https://sample.invalid/',account:'writer',
    role:'editor',module:'notices',effect:'edit',count:1,object:'R3',recipients:'team',
    provider:'fixture',model:'offline',proxy:'direct',destination:'offline',recovery:'retry',delivery:'local',
    cost:'zero',fallback:'none',viewport:'summary',data:'fixture',...base};
  const remove={...edit,effect:'delete'};
  const manage=(change,task_id='next')=>checkConsent({outputRoot,consent:{task_id,instruction:{source:'user',
    mode:'change',ref:'change-'+change.action,text:'Adjust fixture grant',...change}}});
  const batch=(task_id,requested,decisions,answer,term='project',events=[],runId=task_id)=>checkConsent({outputRoot,runId,
    cases:[{id:'A',original_case:{version:'1.3'},steps:Object.entries(requested).map(([step_id,permission])=>
      ({step_id,operation:'aiTap',action:permission.effect+' R3',permission,business_object:permission.object}))}],
    consent:{task_id,instruction:{mode:'explore',source:'user',ref:'turn-'+task_id,text:'Check R3',
      duration:term,requested,decisions},answer,events}});
  const query=(task_id,permission,decisions,answer)=>batch(task_id,{change:permission},{change:decisions},answer);
  const reply=(q,fields,choices)=>({source:'user',ref:'reply',text:'Only this change',question_ref:q.ref,
    decisions:{change:fields},choices:{change:choices}});
  const id=batch('seed',{change:edit},{change:edit},undefined,duration).decisions[0].project_ref;
  assert.ok(id);
  return {id,edit,remove,query,batch,manage,reply,outputRoot};
}

test('G005 independent entry asks once for the new effect and its own write budget only',t=>{
  const {id,edit,remove,query,manage,reply}=actionChange(t);
  manage({id,action:'limit',model_calls:10});
  const asked=query('next',remove);
  assert.equal(asked.allowed,false);
  const delta={effect:'delete',count:1};
  assert.deepEqual(asked.question.items,[{step_id:'change',scope:delta,missing:['effect','count'],
    purpose:'delete R3',duration:'project',base_ref:id}]);
  assert.equal(asked.question.reason,'项目许可变更');
  assert.equal(query('next',remove).question,null);
  const answer=query('next',remove,undefined,reply(asked.question,delta));
  assert.equal(answer.allowed,true);
  assert.equal(answer.counts.business,1);
  const [decision]=answer.decisions;
  assert.equal(decision.sources.effect,'reply');
  assert.equal(decision.sources.count,'reply');
  assert.equal(decision.sources.role,'turn-seed');
  assert.notEqual(decision.project_ref,id);
  const {assertCurrent}=require('../skills/explore/scripts/first_consent.cjs');
  assert.equal(assertCurrent(answer,'change').model_calls,10);
  assert.equal(query('later',remove).counts.business,0);
  assert.equal(query('later-edit',edit).decisions[0].project_ref,id);
});


test('G005 limit changes keep the displayed base through answer and reentry',t=>{
  const {id,query,manage,reply,edit,remove}=actionChange(t);
  const {assertCurrent}=require('../skills/explore/scripts/first_consent.cjs');
  const send={...edit,effect:'send'};
  assert.ok(query('other',send,send).allowed);
  const q=query('next',remove).question;
  assert.equal(q.items[0].base_ref,id);
  manage({id,action:'limit',duration:'task',model_calls:0});
  const answer=query('next',remove,undefined,reply(q,q.items[0].scope));
  for (const result of [answer,query('next',remove)]) {
    assert.ok(result.allowed);
    assert.equal(result.counts.business,1);
    assert.equal(result.decisions[0].sources.account,'turn-seed');
    assert.equal(assertCurrent(result,'change').model_calls,0);
  }
});

test('G005 both recipients in a batch use the displayed cap even after the first grant',t=>{
  const {id,batch,manage,reply,remove}=actionChange(t);
  const {assertCurrent}=require('../skills/explore/scripts/first_consent.cjs');
  manage({id,action:'limit',model_calls:10});
  manage({id,action:'limit',ref:'hold',duration:'task',model_calls:0});
  const plan={a:remove,b:{...remove,recipients:'south'}};
  const q=batch('next',plan).question;
  assert.deepEqual(q.items.map(i=>i.base_ref),[id,id]);
  const answer={...reply(q),decisions:{a:q.items[0].scope,b:q.items[1].scope}};
  const result=batch('next',plan,undefined,answer);
  for(const check of [result,batch('next',plan),batch('future',plan)]) {
    assert.ok(check.allowed);
    const future=check.task_id==='future';
    assert.equal(check.counts.business,future?0:1);
    for (const step of ['a','b']) assert.equal(assertCurrent(check,step).model_calls,future?10:0);
  }
});

test('G005 task-only grants cannot lend a temporary increase to a different effect',t=>{
  const {id,query,manage,reply,edit,remove}=actionChange(t,{},'task');
  const {assertCurrent}=require('../skills/explore/scripts/first_consent.cjs');
  manage({id,action:'limit',model_calls:1},'seed');
  manage({id,action:'limit',ref:'raise',duration:'task',model_calls:10},'seed');
  assert.equal(assertCurrent(query('seed',edit),'change').model_calls,10);
  const q=query('seed',remove).question;
  assert.equal(q.items[0].base_ref,id);
  const decision=query('seed',remove,undefined,reply(q,q.items[0].scope));
  assert.ok(decision.allowed);
  assert.equal(assertCurrent(decision,'change').model_calls,1);
  assert.equal(assertCurrent(query('seed',remove),'change').duration,'task');
  assert.equal(query('future',remove).allowed,false);
});

for (const term of ['project','task']) test('G005 '+term+' grants keep a tighter cap when only the recipient changes',t=>{
  const {id,query,manage,reply,edit}=actionChange(t,{},term);
  const {assertCurrent}=require('../skills/explore/scripts/first_consent.cjs');
  manage({id,action:'limit',model_calls:10},'seed');
  manage({id,action:'limit',ref:'hold',duration:'task',model_calls:0},'seed');
  const other={...edit,recipients:'south'};
  const q=query('seed',other).question;
  assert.deepEqual(q.items[0].scope,{recipients:'south'});
  const result=query('seed',other,undefined,reply(q,q.items[0].scope));
  assert.equal(assertCurrent(result,'change').model_calls,0);
  const next=query('later',other);
  if (term==='project') assert.equal(assertCurrent(next,'change').model_calls,10);
  else assert.equal(next.allowed,false);
});

test('G005 a first request with no comparison cannot borrow a later grant',t=>{
  const {query,reply,remove}=actionChange(t);
  const requested={...remove,object:'R4'};
  const q=query('next',requested).question;
  assert.equal(q.items[0].base_ref,undefined);
  const other={...requested,effect:'edit'};
  assert.ok(query('other',other,other).allowed);
  const result=query('next',requested,undefined,reply(q,{effect:'delete',count:1}));
  assert.equal(result.allowed,false);
  assert.ok(result.decisions[0].missing.includes('account'));
  assert.equal(result.counts.business,1);
  assert.equal(result.question,null);
});

test('G005 cannot use a different comparison after revocation, even with another active effect',t=>{
  const {id,query,manage,reply,edit,remove}=actionChange(t);
  const send={...edit,effect:'send'};
  assert.equal(query('other',send,send).allowed,true);
  const q=query('next',remove).question;
  assert.equal(q.items[0].base_ref,id);
  manage({id,action:'revoke'});
  const stale=query('next',remove,undefined,reply(q,{effect:'delete',count:1}));
  assert.equal(stale.allowed,false);
  assert.equal(stale.counts.business,1);
  assert.equal(stale.decisions[0].status,'revoked');
  assert.equal(query('new',remove).allowed,false);
});

test('G005 new effect does not escape a tighter task cap or expand a permanent one',t=>{
  const {id,query,manage,reply,remove}=actionChange(t);
  const {assertCurrent}=require('../skills/explore/scripts/first_consent.cjs');
  manage({id,action:'limit',model_calls:10});
  manage({id,action:'limit',ref:'tighten',duration:'task',model_calls:2});
  const q=query('next',remove).question;
  const decision=query('next',remove,undefined,reply(q,{effect:'delete',count:1}));
  assert.equal(assertCurrent(decision,'change').model_calls,2);
  assert.equal(assertCurrent(query('fresh',remove),'change').model_calls,10);
});

test('G005 no partial projection, no account, role, object or project substitution',t=>{
  const {query,edit,remove,reply,id}=actionChange(t);
  for(const key of ['project','environment','entry','module','account','role','object']){
    const different={...remove,[key]:'other'};
    const q=query(key,different).question;
    assert.deepEqual(q.items[0].scope,different);
    assert.equal(q.items[0].base_ref,undefined);
  }
  for(const fields of [{effect:'delete'},{count:1}]){
    const task=Object.keys(fields)[0];
    const q=query(task,remove).question;
    assert.equal(query(task,remove,undefined,reply(q,fields)).allowed,false);
    assert.equal(query(task+'-again',remove).allowed,false);
  }
  const changed={...remove,recipients:'elsewhere'};
  const q=query('recipient',changed).question;
  assert.deepEqual(q.items[0].scope,{effect:'delete',count:1,recipients:'elsewhere'});
  assert.equal(query('recipient',changed,undefined,reply(q,q.items[0].scope,{recipients:'deny'})).allowed,false);
  assert.equal(query('still-unapproved',remove).allowed,false);
  assert.equal(query('still-edit',edit).decisions[0].project_ref,id);
  const choice=query('temporary',remove).question;
  const once=query('temporary',remove,undefined,reply(choice,choice.items[0].scope,{count:'task'}));
  assert.ok(once.allowed);
  assert.equal(query('fresh',remove).allowed,false);
});

test('G005 P1 requires a new write budget even when the old permission allowed one edit',async t=>{
  const {run,answer,draft,instruction,effects,changed,root}=changedRead(t,{effect:'delete',count:1});
  const edit={...changed,effect:'edit'};
  const {checkConsent}=require('../skills/explore/scripts/first_consent.cjs');
  const seed=checkConsent({outputRoot:root,runId:'edit',cases:[{id:'A',steps:[{...draft.steps[0],
    operation:'click',permission:edit}]}],consent:{task_id:'base',instruction:{...instruction,
    requested:{value:edit},decisions:{value:edit}}}});
  const id=seed.decisions[0].project_ref;
  const step=draft.steps[0];
  Object.assign(step,{action:'Delete the record',operation:'click',phase:'preparation',risk_level:'r2-ui-write-test',expect:visible});
  instruction.requested={value:changed};
  const asked=await run();
  assert.deepEqual(asked.question.items[0].permissions,[{step_id:'value',missing:['effect','count'],
    scope:{effect:'delete',count:1},base_ref:id,purpose:step.action,duration:'project'}]);
  const stopped=await run(answer(asked,{effect:'delete'}));
  assert.deepEqual(read(stopped.p1_handoff).approval.step_ids,[]);
  assert.deepEqual(effects(),none);
});

test('G005 P1 passes both explicit sources to the independent check before a held dispatch',async t=>{
  const delta={effect:'delete',count:1};
  const {id,run,answer,draft,instruction,effects,changed}=changedRead(t,delta);
  Object.assign(draft.steps[0],{action:'Delete the record',operation:'click',phase:'preparation',
    risk_level:'r2-ui-write-test',expect:visible});
  instruction.requested={value:changed};
  const consent={task_id:'task-status',instruction,events:[{kind:'host',ref:'hold',reason:'Offline review',pending:true}]};
  const asked=await run({consent});
  assert.equal(asked.question.items[0].permissions[0].base_ref,id);
  const result=await run({consent,...answer(asked)});
  const [decision]=result.consent.decisions;
  assert.equal(decision.sources.effect,'delta-reply');
  assert.equal(decision.sources.count,'delta-reply');
  assert.equal(decision.status,'interrupted');
  assert.equal(result.consent.counts.business,1);
  assert.deepEqual(effects(),none);
});

test('G005 an explicit edit decision never supplies the count for deletion',t=>{
  const {query,edit,remove,reply}=actionChange(t);
  const q=query('ask',remove,edit).question;
  assert.deepEqual(q.items[0].missing,['effect','count']);
  assert.equal(query('ask',remove,edit,reply(q,{effect:'delete'})).allowed,false);
  const onlyAction={effect:'delete'};
  const budget=query('budget',remove,onlyAction).question;
  assert.deepEqual(budget.items[0].missing,['count']);
  assert.equal(query('budget',remove,onlyAction,reply(budget,edit)).allowed,false);
  assert.equal(query('later',remove).allowed,false);
});

for (const [cap,override] of [[10,0],[10,3],[1,10]]) test('G005 direct replacement under '+cap+' and task limit '+override,t=>{
  const {id,edit,query,manage}=actionChange(t);
  const {assertCurrent}=require('../skills/explore/scripts/first_consent.cjs');
  manage({id,action:'limit',model_calls:cap});
  manage({id,action:'limit',ref:'change-limit-once',duration:'task',model_calls:override});
  const previous=query('next',edit);
  const recipients='south', replacement={...edit,recipients};
  const {grants}=manage({id,action:'replace',replace:{recipients}});
  assert.equal(grants.length,1);
  assert.notEqual(grants[0].id,id);
  assert.equal(grants[0].model_calls,Math.min(cap,override));
  assert.equal(grants[0].sources.role,'turn-seed');
  assert.throws(()=>assertCurrent(previous,'change'),/REVOKED/);
  const current=query('next',replacement);
  assert.equal(assertCurrent(current,'change').model_calls,Math.min(cap,override));
  assert.equal(assertCurrent(query('future',replacement),'change').model_calls,cap);
  manage({id:grants[0].id,action:'revoke'});
  assert.throws(()=>assertCurrent(current,'change'),/REVOKED/);
  assert.equal(query('next',replacement).allowed,false);
});

for (const outcome of ['pending','deny','defer','timeout','field-deny','field-defer','partial']) {
  test('N30 a later matching grant cannot answer the original question: '+outcome,t=>{
    const {query,reply,remove}=actionChange(t);
    const q=query('next',remove).question;
    const delta=q.items[0].scope;
    const elsewhere=query('other',remove,remove);
    assert.ok(elsewhere.allowed);
    const response=reply(q,outcome==='partial'?{effect:'delete'}:delta);
    if(outcome.startsWith('field-')) response.choices.change={effect:outcome.slice(6)};
    else if(outcome==='timeout') Object.assign(response,{source:'system',status:'timeout'});
    else if(outcome!=='partial') response.status=outcome;
    const now=query('next',remove,undefined,outcome==='pending'?undefined:response);
    for (const check of [now,query('next',remove)]) {
      assert.equal(check.allowed,false);
      assert.equal(check.question,null);
      assert.equal(check.counts.business,1);
      assert.deepEqual(check.stopped_before,['change']);
      const {assertCurrent}=require('../skills/explore/scripts/first_consent.cjs');
      assert.throws(()=>assertCurrent(check,'change'),/REVOKED/);
      assert.equal(check.decisions[0].status,outcome.startsWith('field-')?'partial':outcome);
      assert.deepEqual(check.decisions[0].missing,now.decisions[0].missing);
    }
    const fresh=query('future',remove);
    assert.equal(fresh.counts.business,0);
    assert.equal(fresh.decisions[0].project_ref,elsewhere.decisions[0].project_ref);
  });
}

test('N30 denial survives reopening a first question with no comparison and no reply',t=>{
  const {query,reply,remove}=actionChange(t);
  const other={...remove,object:'new'};
  const q=query('next',other).question;
  assert.equal(q.items[0].base_ref,undefined);
  const denied=query('next',other,undefined,{...reply(q),status:'deny'});
  assert.equal(denied.decisions[0].status,'deny');
  assert.equal(query('next',other).decisions[0].status,'deny');
  assert.ok(query('other',other,other).allowed);
  assert.equal(query('next',other).decisions[0].status,'deny');
  assert.equal(query('new',other).counts.business,0);
});

test('N30 an exact grant cannot replace a withdrawn comparison before the original answer',t=>{
  const {query,reply,remove,manage,id}=actionChange(t);
  const q=query('next',remove).question;
  assert.ok(query('other',remove,remove).allowed);
  manage({id,action:'revoke'});
  assert.equal(query('next',remove,undefined,reply(q,q.items[0].scope)).decisions[0].status,'revoked');
  assert.ok(query('future',remove).allowed);
});

test('N30 an explicit answer with a matching grant keeps the comparison limit only on this task',t=>{
  const {query,reply,remove,manage,id}=actionChange(t);
  const {assertCurrent}=require('../skills/explore/scripts/first_consent.cjs');
  manage({id,action:'limit',model_calls:10});
  manage({id,action:'limit',ref:'hold',duration:'task',model_calls:0});
  const q=query('next',remove).question;
  const other=query('other',remove,remove);
  const result=query('next',remove,undefined,reply(q,q.items[0].scope));
  assert.equal(result.decisions[0].sources.effect,'reply');
  manage({id,action:'revoke'});
  for (const check of [result,query('next',remove)]) {
    assert.equal(check.counts.business,1);
    assert.equal(check.decisions[0].project_ref,other.decisions[0].project_ref);
    assert.equal(assertCurrent(check,'change').model_calls,0);
  }
  assert.equal(assertCurrent(query('future',remove),'change').model_calls,10);
});

test('N30 a completed answer cannot revive its revoked ID through a later identical grant',t=>{
  const {query,reply,remove,manage}=actionChange(t);
  const q=query('next',remove).question;
  const answer=reply(q,q.items[0].scope);
  const done=query('next',remove,undefined,answer);
  const id=done.decisions[0].project_ref;
  manage({id,action:'revoke'});
  const other=query('other',remove,remove);
  assert.ok(other.allowed);
  assert.notEqual(other.decisions[0].project_ref,id);
  for (const check of [query('next',remove,undefined,answer),query('next',remove)]) {
    assert.equal(check.decisions[0].status,'revoked');
    assert.equal(check.allowed,false);
    assert.equal(check.counts.business,1);
  }
  assert.ok(query('new',remove).allowed);
});

for(const choice of ['deny','defer','unanswered','partial']) test('N30 P1 keeps the offered question after a matching grant: '+choice, async t=>{
  const {run,answer,grantOther,changed,effects}=changedRead(t);
  const asked=await run();
  grantOther(changed);
  assert.equal((await run()).question,null);
  const data=answer(asked);
  if(choice==='partial') data.p1_answer.choices={value:{account:'deny'}};
  else data.p1_answer.decisions=choice==='unanswered'?{}:{value:choice};
  const stopped=await run(data);
  assert.deepEqual(read(stopped.p1_handoff).approval.step_ids,[]);
  assert.equal((await run()).p1_handoff,stopped.p1_handoff);
  assert.deepEqual(effects(),none);
});

test('N30 P1 approval retains the displayed sources when another task grants the exact scope',async t=>{
  const {run,answer,grantOther,changed,effects,id}=changedRead(t);
  const asked=await run();
  assert.equal(asked.question.items[0].permissions[0].base_ref,id);
  grantOther(changed);
  const result=await run(answer(asked));
  const [decision]=result.consent.decisions;
  assert.equal(decision.sources.account,'delta-reply');
  assert.equal(decision.sources.object,'original-request');
  assert.equal(result.consent.counts.business,1);
  assert.equal(effects().attempts,1);
  assert.equal((await run()).p1_handoff,result.p1_handoff);
  assert.equal(effects().attempts,1);
});

for (const mode of ['inherited','explicit','paused','initial-hold']) {
  test('N28 reopen without a question keeps the original grant: '+mode,t=>{
    const {id,batch,query,manage,edit}=actionChange(t);
    const {assertCurrent}=require('../skills/explore/scripts/first_consent.cjs');
    const scope={change:edit};
    const run=(runId,pending)=>batch('next',scope,mode==='explicit'?scope:undefined,undefined,'project',
      pending===undefined?[]:[{kind:'host',ref:'check',reason:'Local approval',pending}],runId);
    const paused=mode==='paused'||mode==='initial-hold';
    if(mode!=='initial-hold'){
      const approved=run('first');
      assert.equal(assertCurrent(approved,'change').id,id);
      assert.equal(approved.counts.business,0);
    }
    if(paused) assert.equal(run('pause',true).decisions[0].status,'interrupted');
    manage({id,action:'revoke'});
    const fresh=query('other',edit,edit);
    const replacement=assertCurrent(fresh,'change').id;
    assert.notEqual(replacement,id);
    for(const reopened of [run('resume',paused?false:undefined),run('again')]){
      assert.equal(reopened.decisions[0].status,'revoked');
      assert.equal(reopened.allowed,false);
      assert.equal(reopened.counts.business,0);
      assert.equal(reopened.counts.host,Number(paused));
      assert.equal(reopened.question,null);
      assert.throws(()=>assertCurrent(reopened,'change'),/REVOKED/);
    }
    assert.equal(assertCurrent(query('new',edit),'change').id,replacement);
  });
}
test('N28 reopen without a question preserves a live grant and reads the latest limit',t=>{
  const {id,edit,batch,manage}=actionChange(t);
  const {assertCurrent}=require('../skills/explore/scripts/first_consent.cjs');
  const run=pending=>batch('next',{change:edit},undefined,undefined,'project',
    [{kind:'host',ref:'host',reason:'Check',pending}]);
  assert.equal(run(true).allowed,false);
  manage({id,action:'limit',model_calls:0,duration:'task'});
  const resumed=run(false);
  assert.equal(assertCurrent(resumed,'change').id,id);
  assert.equal(assertCurrent(resumed,'change').model_calls,0);
  assert.equal(resumed.counts.business,0);
});

for (const mode of ['delta','first','neither','both']) {
  test('N30 mixed question keeps both decisions across a pause: '+mode,t=>{
    const {id,remove,edit,batch,reply}=actionChange(t);
    const scope={a:remove,b:{...edit,object:'R4'}};
    const run=(answer,pending)=>batch('next',scope,undefined,answer,'project',
      pending===undefined?[]:[{kind:'host',ref:'host',reason:'Check',pending}]);
    const q=run().question;
    const [delta,first]=q.items;
    assert.equal(delta.base_ref,id);
    assert.equal(first.base_ref,undefined);
    const decisions={};
    if(mode==='delta'||mode==='both') decisions.a=delta.scope;
    if(mode==='first'||mode==='both') decisions.b=first.scope;
    const answer={...reply(q),decisions};
    const expected=['a','b'].map(key=>decisions[key]?'approved':'partial');
    const initial=run(answer);
    assert.deepEqual(initial.decisions.map(d=>d.status),expected);
    assert.equal(run(undefined,true).allowed,false);
    for(const check of [run(undefined,false),run(),run(answer)]) {
      assert.equal(check.question,null);
      assert.equal(check.counts.business,1);
      assert.deepEqual(check.interruptions.find(e=>e.kind==='business'),{kind:q.kind,ref:q.ref,reason:q.reason});
      assert.deepEqual(check.decisions.map(d=>d.status),expected);
      assert.deepEqual(check.decisions.map(d=>d.project_ref),initial.decisions.map(d=>d.project_ref));
    }
    if(mode==='delta'){
      const completed=run({...reply(q),ref:'second',decisions:{b:first.scope}});
      assert.equal(completed.allowed,true);
      assert.equal(completed.counts.business,1);
      assert.equal(run().allowed,true);
    }
    assert.throws(()=>batch('next',scope,undefined,undefined,'project',
      [{kind:'business',ref:q.ref,reason:'Another question'}]),/E_CONSENT_CONFLICT/);
  });
}

test('N30 mixed question cannot answer a field outside the original request',t=>{
  const {remove,query,reply}=actionChange(t);
  const q=query('next',remove).question;
  assert.deepEqual(q.items[0].missing,['effect','count']);
  assert.throws(()=>query('next',remove,{account:'another'},reply(q,remove)),/E_CONSENT_CONFLICT/);
  const stopped=query('next',remove);
  assert.equal(stopped.allowed,false);
  assert.equal(stopped.counts.business,1);
  assert.equal(stopped.question,null);
});

// Same instruction and business target, across concrete plan revisions.
function revisedPlan(t) {
  const sample=actionChange(t);
  const {outputRoot,edit,query}=sample;
  const {checkConsent,assertCurrent}=require('../skills/explore/scripts/first_consent.cjs');
  const other={...edit,object:'R4'};
  assert.ok(query('setup',other,other).allowed);
  function run(target,{change,reply,ref='user-1',task_id='work',pause,given}={}) {
    const id=change==='rename'?'renamed':'primary';
    const requested={[id]:target,other};
    const steps=Object.entries(requested).map(([step_id,permission])=>({
      step_id,permission,operation:'aiTap',business_object:permission.business_object??permission.object,
      action:step_id==='other'&&change==='describe'?'Reworded':permission.effect}));
    if(change==='reverse') steps.reverse();
    if(change==='subset') steps.pop();
    const events=pause===undefined?[]:[{kind:'host',ref:'hold',reason:'Host check',pending:pause}];
    return checkConsent({outputRoot,runId:change??'first',cases:[{id:'A',steps}],consent:{task_id,
      instruction:{mode:'explore',source:'user',ref,text:'Local sample',requested,decisions:{[id]:given}},
      answer:reply,events}});
  }
  return {...sample,other,run,assertCurrent};
}

for (const hold of [false,true]) test('N27 revised plan keeps original grant on revocation, initial hold '+hold,t=>{
  const {run,id,edit,manage,query,assertCurrent}=revisedPlan(t);
  const first=run(edit,{pause:hold||undefined});
  assert.equal(first.decisions[0].project_ref,id);
  assert.equal(first.allowed,!hold);
  manage({id,action:'revoke'});
  const fresh=query('renewal',edit,edit).decisions[0].project_ref;
  assert.notEqual(fresh,id);
  for(const change of ['describe','reverse','subset','rename']){
    const check=run(edit,{change,pause:hold?false:undefined});
    const target=check.decisions.find(d=>d.step_id!=='other');
    assert.equal(target.status,'revoked');
    assert.throws(()=>assertCurrent(check,target.step_id),/REVOKED/);
    assert.equal(check.counts.business,0);
    assert.equal(check.allowed,false);
    if(change!=='subset') assert.ok(assertCurrent(check,'other'));
  }
  for (const options of [{ref:'next-turn'},{task_id:'separate'}]) {
    const next=run(edit,{change:'describe',...options});
    assert.equal(assertCurrent(next,'primary').id,fresh);
    assert.equal(next.counts.business,0);
  }
});

for(const status of ['deny','defer','pending','partial','timeout']) {
  test('N27 revised plan cannot use another grant after '+status,t=>{
    const {run,remove,query,assertCurrent}=revisedPlan(t);
    const q=run(remove).question;
    const yes={source:'user',ref:'answer',text:'Approve',question_ref:q.ref,
      decisions:{primary:q.items[0].scope}};
    if(status!=='pending') {
      const response={...yes,ref:'stop',status,source:status==='timeout'?'system':'user',
        decisions:status==='partial'?{primary:{effect:'delete'}}:{}};
      assert.equal(run(remove,{reply:response}).decisions[0].status,status);
    }
    assert.ok(query('other',remove,remove).allowed);
    for (const change of ['describe','subset','rename']) {
      const result=run(remove,{change,reply:yes});
      assert.equal(result.allowed,false);
      assert.equal(result.decisions[0].status,status);
      assert.equal(result.counts.business,1);
      assert.equal(result.question,null);
      assert.throws(()=>assertCurrent(result,result.decisions[0].step_id),/REVOKED/);
    }
    const next=run(remove,{change:'describe',ref:'new-turn'});
    assert.ok(next.allowed);
    assert.equal(next.counts.business,1);
  });
}

test('N27 revised plan still reads active limits and treats a new object independently',t=>{
  const {run,id,edit,manage,other,assertCurrent}=revisedPlan(t);
  assert.ok(run(edit).allowed);
  manage({id,action:'limit',model_calls:0,duration:'task'},'work');
  const revised=run(edit,{change:'describe'});
  assert.equal(assertCurrent(revised,'primary').model_calls,0);
  assert.equal(revised.counts.business,0);
  manage({id,action:'revoke'});
  assert.ok(run(other,{change:'subset'}).allowed);
});

test('N27 revised plan cannot transfer old answers and releases its stop after the original question is resolved',t=>{
  const {run,remove,assertCurrent}=revisedPlan(t);
  const q=run(remove).question;
  const reply={source:'user',ref:'yes',text:'Approve this delta',question_ref:q.ref,decisions:{primary:q.items[0].scope}};
  const changed=run(remove,{change:'describe',reply});
  assert.equal(changed.allowed,false);
  assert.equal(changed.counts.business,1);
  const approved=run(remove,{reply});
  assert.ok(approved.allowed);
  const after=run(remove,{change:'describe'});
  assert.equal(assertCurrent(after,'primary').id,approved.decisions[0].project_ref);
  assert.equal(after.counts.business,1);
});

for(const choice of ['deny','defer','unanswered']) test('N27 revised plan separates identical read scopes: '+choice,t=>{
  const {remove,batch,reply}=actionChange(t);
  const read={...remove,effect:'read'};
  delete read.count;
  const both={a:read,b:read};
  const q=batch('task',both).question;
  const answer={...reply(q),decisions:{a:q.items[0].scope}};
  if(choice!=='unanswered') {
    answer.decisions.b=q.items[1].scope;
    answer.choices={b:{effect:choice}};
  }
  const original=batch('task',both,undefined,answer);
  for(const check of [original,batch('task',both),batch('task',{b:read,a:read}),batch('task',both)]){
    const a=check.decisions.find(d=>d.step_id==='a');
    const b=check.decisions.find(d=>d.step_id==='b');
    assert.equal(a.allowed,true);
    assert.equal(b.status,'partial');
    assert.equal(b.allowed,false);
    assert.equal(check.counts.business,1);
    assert.equal(check.question,null);
  }
  assert.ok(batch('task',{a:read}).allowed);
  assert.equal(batch('task',{b:read}).allowed,false);
});

for(const kind of ['host','system','captcha']) for(const ids of ['a','ba','ab','b','c']){
  test('N27 held read keeps the original instruction scoped to a: '+kind+' '+ids,t=>{
    const {batch,remove}=actionChange(t);
    const {assertCurrent}=require('../skills/explore/scripts/first_consent.cjs');
    const read={...remove,effect:'read'};
    delete read.count;
    const run=(order,pending)=>batch('task',Object.fromEntries([...order].map(id=>[id,read])),
      {a:read},undefined,'project',pending===undefined?[]:[{kind,ref:'h',reason:'Help',pending}]);
    const first=run('ab',true);
    assert.deepEqual(first.decisions.map(d=>d.status),['interrupted','interrupted']);
    assert.deepEqual(first.decisions[0].missing,[]);
    assert.ok(!first.decisions[0].project_ref);
    assert.deepEqual(first.question.items.map(i=>i.step_id),['b']);
    for(const result of [run(ids,false),run(ids),run('ab'),run('ba'),run('c')]){
      assert.equal(result.question,null);
      assert.equal(result.counts.business,1);
      assert.equal(result.counts[kind],1);
      assert.deepEqual(result.waiting_for,[]);
      for(const d of result.decisions){
        assert.equal(d.allowed,d.step_id==='a');
        if(d.allowed) assert.ok(assertCurrent(result,'a').id);
        else assert.throws(()=>assertCurrent(result,d.step_id),/REVOKED/);
      }
    }
  });
}

test('N27 held identity cannot authorize a missing instruction, a rename or a refused sibling',t=>{
  const {batch,remove,reply}=actionChange(t);
  const read={...remove,effect:'read'};
  delete read.count;
  const both={a:read,b:read}, given={a:read};
  const hold=pending=>[{kind:'host',ref:'h',reason:'Help',pending}];
  const q=batch('task',both,given,undefined,'project',hold(true)).question;
  assert.equal(batch('task',given,undefined,undefined,'project',hold(false)).allowed,false);
  assert.ok(batch('other',given,given).allowed);
  assert.equal(batch('task',given).allowed,false);
  const incomplete={a:{...read,data:''}};
  assert.equal(batch('task',incomplete,incomplete).decisions[0].status,'materials');
  const answer={...reply(q),decisions:{b:read}};
  assert.equal(batch('task',both,given,{...answer,status:'deny'}).decisions[1].status,'deny');
  for(const id of ['b','c']){
    const changed=batch('task',{[id]:read},{[id]:read},answer);
    assert.equal(changed.decisions[0].status,'deny');
    assert.equal(changed.counts.business,1);
  }
  assert.ok(batch('task',given,given).allowed);
  assert.ok(batch('task',both,given,answer).allowed);
  const revised=batch('task',{b:read,a:read},given);
  assert.ok(revised.allowed);
  assert.equal(revised.counts.business,1);
});

test('N27 held read remains bound after resuming, revocation and a new grant elsewhere',t=>{
  const {batch,remove,manage}=actionChange(t);
  const {assertCurrent}=require('../skills/explore/scripts/first_consent.cjs');
  const read={...remove,effect:'read'};
  delete read.count;
  const a={a:read}, both={a:read,b:read};
  const hold=pending=>[{kind:'host',ref:'h',reason:'Help',pending}];
  batch('task',both,a,undefined,'project',hold(true));
  const resumed=batch('task',a,a,undefined,'project',hold(false));
  const id=assertCurrent(resumed,'a').id;
  manage({id,action:'revoke'});
  assert.throws(()=>assertCurrent(resumed,'a'),/REVOKED/);
  assert.notEqual(assertCurrent(batch('other',a,a),'a').id,id);
  for(const plan of [both,a,{b:read,a:read}]){
    const result=batch('task',plan,a);
    assert.equal(result.decisions.find(d=>d.step_id==='a').status,'revoked');
    assert.ok(result.decisions.every(d=>!d.allowed));
    assert.equal(result.counts.business,1);
  }
});

test('N27 revised plan treats members of a finite object set independently',t=>{
  const {run,edit,manage,assertCurrent}=revisedPlan(t);
  const first={...edit,object:'set:["R1","R2"]',business_object:'R1'};
  const second={...first,business_object:'R2'};
  const seed=run(first,{task_id:'seed-set',given:first});
  const id=assertCurrent(seed,'primary').id;
  assert.ok(run(first).allowed);
  manage({id,action:'revoke'});
  const renewed=run(first,{task_id:'renew-set',ref:'new',given:first});
  const replacement=assertCurrent(renewed,'primary').id;
  assert.notEqual(replacement,id);
  assert.equal(run(first,{change:'describe'}).allowed,false);
  assert.equal(assertCurrent(run(second,{change:'describe'}),'primary').id,replacement);
});
