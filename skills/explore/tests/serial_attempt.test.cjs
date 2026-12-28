'use strict';

const {test}=require('node:test');
const assert=require('node:assert/strict');
const {createHash}=require('node:crypto');
const fs=require('node:fs');
const os=require('node:os');
const path=require('node:path');
const {reserve,start,recordStep,originalEffects,claimEffect,verifyResumeCreate}=require('../scripts/attempt_binding.cjs');
const hash=data=>createHash('sha256').update(data).digest('hex');

// Reproduce the approved batch shape with synthetic reads only.
const batch=[
  'AUTH A-C01 A-C02 A-P01 A-P02 A01 A02 A03 A04 A05 A06 A07 A08 A09 A10 A11 A12 A13 A14 A15',
  'B-C01 B-C02 B-P01 B-P02 B01 B02 B03 B04 B05 B06 B07 B08 B09 B10 B11 B12 B13 B14 B15 B16',
  'D-C01 D-C02 D-P01 D01 D02 D03 D04 D05 D06 D07',
  'E-C01 E-C02 E-P01 E01 E02 E03 E04 E05 E06 E07',
  'F-C01 F-C02 F01 F02 F03',
  'G-C01 G-C02 G-P01 G01 G02 G03',
  'C-C01 C-C02 C-P01 C01 C02 C03 C04 C01b C02b C03b C04b C05'
];

function fixture(t,groups=batch) {
  const root=fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(),'serial-attempt-')));
  t.after(()=>fs.rmSync(root,{recursive:true,force:true}));
  const task_id='isolated', directory=path.join(root,'临时','workflow','midscene-consent');
  const journal=path.join(directory,hash(task_id)+'.jsonl');
  fs.mkdirSync(directory,{recursive:true});
  fs.writeFileSync(journal,JSON.stringify({task_id})+'\n');
  const cases=groups.map((steps,i)=>({case_id:'case'+i,branch_id:'main',attempt_ref:'one',
    steps:steps.split(' ').map(step_id=>({step_id,checks:['actual']}))}));
  const order=groups.join(' ').split(' ');
  const plan={cases,order:[...order],serial_batch:true};
  function bind(runId='run',repair_review,changed={}) {
    const files={};
    const prefix=repair_review?'rev2/':'';
    const runner=changed.runner??prefix+'runner.cjs';
    const planFile=changed.plan??prefix+'plan.json';
    const steps=changed.steps??prefix+'steps.json';
    const code=repair_review?'// technical correction':'// isolated';
    if (repair_review) {
      fs.mkdirSync(path.join(root,'rev2'),{recursive:true});
      fs.writeFileSync(path.join(root,'review.cjs'),code);
    }
    for (const [name,data] of Object.entries({[runner]:code,[planFile]:'{}',[steps]:JSON.stringify(plan),
      ...(changed.extra && {'rev2/extra.cjs':'// unexpected'})})) {
      fs.writeFileSync(path.join(root,name),data);
      files[name]=hash(data);
    }
    const decisions=order.map(step_id=>({step_id,allowed:true,scope:{effect:'read'}}));
    const scope=plan.serial_batch===true ? {writes:[],write_targets:{}} : {writes:[]};
    const attempt=reserve({outputRoot:root,runId,cases,consent:{task_id,instruction:{ref:'approved'}},
      execution:{explore:{mode:'interactive',run_id:runId,runner,steps,files,repair_review},
        plan:{file:planFile},scope,packets:cases,request_sha256:hash(runId)}},
    {allowed:true,blocked_cases:[],task_id,journal,decisions});
    start(attempt,root,path.join(root,runner),'midscene');
    const folder=path.join(root,'运行','m'+hash(JSON.stringify([runId])).slice(0,16));
    fs.mkdirSync(folder,{recursive:true});
    function record(step_id,sequence) {
      const {case_id,branch_id,attempt_ref}=cases.find(c=>c.steps.some(s=>s.step_id===step_id));
      const row={step_id,sequence,case_id,branch_id,attempt_ref,stage:'midscene',run_id:runId,actions:[],
        request_sha256:hash(runId),plan_sha256:files[steps],
        checks:[{id:'actual',actor:'playwright',phase:'after',actual:true}]};
      const file='interactive-'+String(sequence).padStart(2,'0')+'.json';
      fs.writeFileSync(path.join(folder,file),JSON.stringify(row),{flag:'wx'});
      recordStep(attempt,row,{file,sha256:hash(JSON.stringify(row))});
    }
    return {attempt,record,recheck:()=>originalEffects(root,task_id,runId,attempt.dispatch_ref)};
  }
  return {root,journal,plan,bind,order};
}

test('seven serial cases preserve the first and 83rd records when read back without dispatch',t=>{
  const {bind,order,journal}=fixture(t);
  const {attempt,record,recheck}=bind();
  record('AUTH',1);
  assert.deepEqual([...recheck().observed],[['AUTH','observed']]);
  for (const [i,id] of order.entries()) if (i) record(id,i+1);
  const before=fs.readFileSync(journal);
  const {ordered,observed,effects}=recheck();
  assert.deepEqual(fs.readFileSync(journal),before);
  assert.equal(attempt.serial_batch,true);
  assert.equal(ordered.length,83);
  assert.equal(ordered[82].step_id,'C05');
  assert.deepEqual(ordered.map(s=>s.step_id),order);
  assert.deepEqual([...observed.keys()],order);
  assert.deepEqual(effects,[]);
});

test('a legacy linked pair keeps its return point without a serial marker',t=>{
  const {plan,bind}=fixture(t,['A09 A10','B01']);
  delete plan.serial_batch;
  plan.order=['A09','B01','A10'];
  plan.linked_call={caller:'case0',callee:'case1',source_step:'A09',resume_step:'A10'};
  const {attempt,recheck}=bind();
  assert.equal(Object.hasOwn(attempt,'serial_batch'),false);
  assert.deepEqual(recheck().ordered.map(s=>s.step_id),plan.order);
});

test('an unlinked pair needs explicit serial mode and serial cases cannot also be linked',t=>{
  const {plan,bind}=fixture(t,['A09 A10','B01']);
  delete plan.serial_batch;
  assert.throws(()=>bind(),/E_RECONCILE_ORDER/);
  plan.serial_batch=true;
  plan.order=['A09','B01','A10'];
  plan.linked_call={caller:'case0',callee:'case1',source_step:'A09',resume_step:'A10'};
  assert.throws(()=>bind('mixed'),/E_RECONCILE_ORDER/);
});

test('reject a permuted plan before a dispatch is reserved',t=>{
  const {plan,journal,bind}=fixture(t);
  const before=fs.readFileSync(journal);
  [plan.order[19],plan.order[20]]=[plan.order[20],plan.order[19]];
  assert.throws(()=>bind(),/E_RECONCILE_ORDER/);
  assert.deepEqual(fs.readFileSync(journal),before);
});

test('a repair cannot exchange serial and single-case plans',t=>{
  const {plan,bind}=fixture(t,['A01']);
  bind();
  delete plan.serial_batch;
  assert.throws(()=>bind('repair'),/E_ATTEMPT_INPUT/);
});

test('a legacy single case stays unmarked and non-boolean batch flags are invalid',t=>{
  const {plan,bind}=fixture(t,['A01']);
  plan.serial_batch='true';
  assert.throws(()=>bind(),/E_RECONCILE_ORDER/);
  delete plan.serial_batch;
  const {attempt,record,recheck}=bind();
  assert.equal(Object.hasOwn(attempt,'serial_batch'),false);
  record('A01',1);
  assert.deepEqual([...recheck().observed],[['A01','observed']]);
});

test('changing both the intent and its order cannot authorize a different first step',t=>{
  const {bind}=fixture(t,['A01','B01']);
  const {attempt,record,recheck}=bind();
  attempt.intent.reverse();
  attempt.order.reverse();
  assert.throws(()=>record('B01',1),/E_ATTEMPT_STEP/);
  const file=path.join(path.dirname(attempt.snapshot),hash(attempt.run_id)+'.json');
  fs.writeFileSync(file,JSON.stringify(attempt));
  assert.throws(recheck,/E_RECONCILE_ATTEMPT/);
});

test('a changed receipt cannot redefine the order or batch mode at recheck',t=>{
  const {bind}=fixture(t);
  const {attempt,recheck}=bind();
  const file=path.join(path.dirname(attempt.snapshot),hash(attempt.run_id)+'.json');
  const changed=structuredClone(attempt);
  changed.order.reverse();
  fs.writeFileSync(file,JSON.stringify(changed));
  assert.throws(recheck,/E_RECONCILE_ORDER/);
  delete attempt.serial_batch;
  fs.writeFileSync(file,JSON.stringify(attempt));
  assert.throws(recheck,/E_RECONCILE_ORDER/);
});

test('a serial record cannot skip its predecessor',t=>{
  const {bind}=fixture(t);
  const {record}=bind();
  assert.throws(()=>record('A-C01',2),/E_ATTEMPT_STEP/);
});

test('an interrupted batch cannot present a reordered journal',t=>{
  const {bind,journal}=fixture(t);
  const {record,recheck}=bind();
  record('AUTH',1);
  record('A-C01',2);
  const rows=fs.readFileSync(journal,'utf8').trimEnd().split('\n');
  const second=rows.pop();
  rows.splice(-1,0,second);
  fs.writeFileSync(journal,rows.join('\n')+'\n');
  assert.throws(recheck,/E_RECONCILE_STEP/);
});

function technicalReview(previous) {
  return {previous_ref:previous.dispatch_ref,executor:'midscene',ref:'review',reason:'technical repair',
    input_directory:'rev2',copies:{'rev2/runner.cjs':'review.cjs'}};
}

// Synthetic historical dispatch only. Never change a real attempt or its journal.
function historyFixture(t,change) {
  const f=fixture(t);
  const {attempt,recheck}=f.bind();
  const file=path.join(path.dirname(attempt.snapshot),hash(attempt.run_id)+'.json');
  delete attempt.serial_batch;
  change?.(attempt,f.root);
  fs.writeFileSync(file,JSON.stringify(attempt));
  const history=fs.readFileSync(f.journal,'utf8').trim().split('\n').map(JSON.parse);
  history.at(-1).receipt_sha256=hash(JSON.stringify(attempt));
  fs.writeFileSync(f.journal,history.map(row=>JSON.stringify(row)).join('\n')+'\n');
  return {...f,attempt,recheck,file,review:technicalReview(attempt)};
}

test('a verified legacy plan may supply repair identity only, never retroactive observations',t=>{
  const {attempt,bind,review,file,recheck}=historyFixture(t);
  const before=fs.readFileSync(file);
  assert.throws(recheck,/E_RECONCILE_ORDER/);
  const next=bind('repair',review);
  assert.equal(next.attempt.previous_ref,attempt.dispatch_ref);
  assert.equal(next.attempt.serial_batch,true);
  assert.deepEqual(next.attempt.changed_files,['rev2/runner.cjs']);
  next.record('AUTH',1);
  assert.deepEqual([...next.recheck().observed],[['AUTH','observed']]);
  assert.deepEqual(fs.readFileSync(file),before);
  assert.throws(recheck,/E_RECONCILE_ORDER/);
});

test('a verified current batch keeps its serial binding across a complete directory move',t=>{
  const {bind}=fixture(t);
  const {attempt}=bind();
  const next=bind('repair',technicalReview(attempt));
  assert.equal(next.attempt.runner,'rev2/runner.cjs');
  assert.equal(next.attempt.plan_file,'rev2/plan.json');
  assert.equal(next.attempt.steps_file,'rev2/steps.json');
});

test('a directory move cannot bypass dispatch identity, independent review or exact relative names',t=>{
  const {bind}=fixture(t,['A01']);
  const {attempt}=bind();
  const review=technicalReview(attempt);
  for (const bad of [{previous_ref:'other'},{executor:'chrome'},{ref:''},{reason:' '},{copies:{}},
    {copies:{'runner.cjs':'review.cjs'}},{copies:{'rev2/runner.cjs':'rev2/runner.cjs'}},
    {input_directory:'../rev2'},{input_directory:'a/b'},{input_directory:'a\\b'},{input_directory:''}]) {
    assert.throws(()=>bind('repair',{...review,...bad}),/E_ATTEMPT_(IDENTITY|UNREVIEWED)/);
  }
  for (const changed of [{runner:'rev2/other.cjs'},{plan:'rev2/other.json'},{steps:'rev2/other.json'},
    {plan:'plan.json'},{extra:true}]) {
    assert.throws(()=>bind('repair',review,changed),/E_ATTEMPT_IDENTITY/);
  }
});

test('legacy evidence cannot be inferred from write targets when original bytes, order or snapshot drift',t=>{
  const {root,bind,review,attempt}=historyFixture(t);
  const old=path.join(root,'steps.json');
  const bytes=fs.readFileSync(old);
  fs.appendFileSync(old,' ');
  assert.throws(()=>bind('repair',review),/E_ATTEMPT_INPUT/);
  fs.writeFileSync(old,bytes);
  fs.writeFileSync(path.join(attempt.snapshot,'steps.json'),'[]');
  assert.throws(()=>bind('repair',review),/E_ATTEMPT_INPUT/);
});

test('a digest-matched legacy source must itself declare a serial unlinked plan in the same order',t=>{
  for (const change of [p=>delete p.serial_batch,p=>p.linked_call=null,p=>p.order.reverse()]) {
    const {bind,review}=historyFixture(t,(attempt,dir)=>{
      const file=path.join(dir,'steps.json');
      const plan=JSON.parse(fs.readFileSync(file));
      change(plan);
      fs.writeFileSync(file,JSON.stringify(plan));
      attempt.files['steps.json']=hash(fs.readFileSync(file));
    });
    assert.throws(()=>bind('repair',review),/E_ATTEMPT_INPUT/);
  }
});

test('a redirected input directory is rejected even inside the project',t=>{
  const {bind,root}=fixture(t,['A01']);
  const {attempt}=bind();
  const real=path.join(root,'redirect');
  fs.mkdirSync(real);
  fs.symlinkSync(real,path.join(root,'rev2'),process.platform==='win32'?'junction':'dir');
  assert.throws(()=>bind('repair',technicalReview(attempt)),/E_ATTEMPT_PATH/);
});

// A local interrupted batch. All receipts and page reads below are synthetic.
function resumeFixture(t, changeRow=()=>{}, secondStop=false, native=false, options={}) {
  const {root,journal}=fixture(t,['isolated']);
  const task_id='isolated',actor='interactive-midscene';
  const create={object:'generated.A',effect:'create'}, second={object:'generated.B',effect:'create'};
  const edit={object:'generated.A',effect:'edit'};
  const source={target_ref:'test',environment:'local',account_ref:'operator',credential_entry:'login',
    writes:['first','second','edit'],write_targets:{first:create,second,edit}};
  const original=['login','open','form','submit','list','lookup','other','change'].map((step_id,i)=>{
    const write=({3:'first',6:'second',7:'edit'})[i];
    const permission={...(source.write_targets[write]??{effect:'read'}),account:'operator',environment:'local',entry:'test',
      model:'gpt-6.3-astra',provider:'fixture',proxy:'direct',destination:'fixture',recovery:'retry',
      service_tier:'priority',reasoning_effort:'high'};
    return {step_id,permission,intent:step_id,checks:['actual'],
      source_ref:'case/'+(i<2?'common_preconditions':'steps')+'/'+(i+1),
      actions:write?[{id:step_id+'-click',kind:'click',intent:step_id,require_hit:true,write}]:[]};
  });
  const {edited,missed,phase,pending}=options;
  if (phase) Object.assign(source,{disclosure:'local',limited_read:{phase,recipient:'existing',account:'operator',
    limit:options.limit??1,authority_file:'approval.json',...(phase==='p1-before'?{plan_ref:'approved-plan'}:
      {project_ref:'approved-project',selection_ref:'selection',decisions:Object.fromEntries(original.map(s=>[s.step_id,'approve']))})}});
  if (edited) {
    edit.rename={from:'Full',to:'New'};
    original[7].step_id='D04';
    const tail=pending?['D05','D06','D07','D07-return','D08']:['D05','D06'];
    if (pending) {
      original[3].readonly_steps=['list','lookup'];
      original[7].readonly_steps=tail;
    }
    for (const step_id of tail) original.push({...original[5],step_id,
      ...(step_id==='D05' && {display_order:{visible_order:true,edit:true}})});
    for (const id of ['A','B']) {
      const write='remove'+id,step_id='clean'+id,target={object:'generated.'+id,effect:'delete'};
      source.writes.push(write);
      source.write_targets[write]=target;
      original.push({...original[7],step_id,permission:{...original[7].permission,...target},
        actions:[{id:step_id+'-click',kind:'click',write}]});
    }
  }
  if(secondStop) {
    original[6].source_ref='case/special_preconditions/3';
    original.splice(6,1,{...original[5],step_id:'prepare',source_ref:'case/special_preconditions/2'},original[6],
      {...original[5],step_id:'stopped',source_ref:'case/steps/7',actions:[{id:'unissued',kind:'click'}]});
  }
  const save=(file,value)=>{
    fs.writeFileSync(file,typeof value==='string'?value:JSON.stringify(value));
    return hash(fs.readFileSync(file));
  };
  const submit=(runId,steps,scope,repair_review,mutate=()=>{})=>{
    const prefix=repair_review?.input_directory==='rev4'?'rev4/rev3/rev2/':repair_review?.input_directory==='rev3'?'rev3/rev2/':repair_review?'rev2/':'';
    const cases=[{case_id:'case',case_version:'one',branch_id:'main',attempt_ref:runId,steps}];
    if (native) cases[0].original_case={version:'1.3',case_id:'case',branch_id:'main',source:'approved',
      steps:steps.map(s=>({step_id:s.step_id,action:s.intent,expected_result:'Expected '+s.step_id}))};
    const plan={run_id:runId,approval_ref:runId,serial_batch:true,cases,order:steps.map(s=>s.step_id)};
    const packets=[{steps:steps.map(({step_id,intent})=>({step_id,intent}))}];
    const request=prefix+'request.json', runner=prefix+'runner.cjs', file=prefix+'packets.json';
    const files={};
    const decisions=steps.map(s=>({step_id:s.step_id,allowed:true,scope:s.permission}));
    const input={outputRoot:root,runId,cases,consent:{task_id,instruction:{ref:'approved'}},
      execution:{explore:{mode:'interactive',run_id:runId,runner,steps:prefix+'steps.json',files,repair_review},
        plan:{file},scope:{...scope,approval_ref:runId},packets}};
    mutate(input,decisions,plan);
    for(const [name,data] of Object.entries({[runner]:'// local',[file]:packets,[prefix+'steps.json']:plan}))
      files[name]=save(path.join(root,name),data);
    if(phase) {
      const {limited_read,approval_ref,target_ref,disclosure}=input.execution.scope;
      const name=limited_read.authority_file;
      const proof={run_id:input.stale?'old':runId,executor:'midscene',plan_sha256:files[prefix+'steps.json'],
        order:plan.order,approval_ref,target_ref,disclosure,limited_read};
      files[name]=save(path.join(root,name),proof);
      if(repair_review && !input.unreviewed) {
        repair_review.copies[name]='independent.json';
        save(path.join(root,'independent.json'),proof);
      }
    }
    input.execution.request_sha256=save(path.join(root,request),{runId});
    return reserve(input,{allowed:true,blocked_cases:[],task_id,journal,decisions});
  };
  const a=submit('old',original,source);
  start(a,root,path.join(root,a.runner),actor);
  const {run_id,dispatch_ref,request_sha256}=a, plan_sha256=a.files[a.steps_file], stage='midscene';
  const directory=path.join(root,'运行','m'+hash(JSON.stringify([run_id])).slice(0,16));
  fs.mkdirSync(directory,{recursive:true});
  const put=(name,obj)=>save(path.join(directory,name),obj);
  put('midscene-plan.json',fs.readFileSync(path.join(root,a.steps_file),'utf8'));
  const task_binding={task_id,candidate:hash('local-candidate')};
  fs.mkdirSync(path.join(root,'临时','workflow',run_id),{recursive:true});
  save(path.join(root,'临时','workflow',run_id,'task-binding.json'),task_binding);
  put('interactive-reservation.json',{attempt:a,stage,project:root,run_id,dispatch_ref,request_sha256,plan_sha256,task_binding,
    request:path.join(root,'request.json'),plan:path.join(directory,'midscene-plan.json'),scope:a.scope});
  const start_sha256=put('interactive-start.json',{stage,run_id,request_sha256,plan_sha256});
  const resume={run_id,dispatch_ref,step_id:'submit',write:'first',object:'generated.A',
    subject:'Full title',account:'Test user',identity:'2026-01-02 10:00:00'};
  const records=[];
  const stopped=edited?(missed?8:9):5;
  const prefix=[{step_id:'other',write:'second',...second,subject:'Second title',identity:'B-2',account:resume.account},
    {step_id:'D04',write:'edit',...edit,subject:resume.subject,identity:resume.identity,account:resume.account}];
  if(pending) prefix[1].pending=true;
  const record={title:resume.subject,source:'local',published:'today',type:'sample',region:'here'};
  for (const [i,s] of original.slice(0,stopped+1).entries()) {
    const row={step_id:s.step_id,case_id:'case',branch_id:'main',attempt_ref:run_id,
      sequence:i+1,stage,run_id,plan_sha256,request_sha256,actions:[],write:null,
      checks:[{id:'actual',actor:'playwright',phase:'after',actual:resume.subject,passed:true}],
      stop:i===stopped?'E_INTERACTIVE_NOT_UNIQUE':null};
    if(missed && i===8) row.checks=[];
    if(pending) {
      row.object_ref=resume.subject;
      row.binding={page_ref:'local'};
      if(i===5) {
        const prior_records=records.slice(3),id='first',object_id='stable-A';
        const file='interactive-readback-04.json',sha256=put(file,{prior_records,id,object_id,run_id,
          source_step_id:'submit',operation_ref:'midscene-receipt.json',action_id:'submit-click',plan_sha256,
          request_sha256,binding:row.binding,readonly_steps:original[3].readonly_steps,
          queries:[{step_id:'lookup',complete:true,title:resume.subject,ids:[object_id],rows:[record]}]});
        row.reconciliation={id,subject:resume.subject,basis:'durable_readback',prior_records,object_id,
          steps:original[3].readonly_steps,evidence_ref:{file,sha256}};
      }
    }
    if(i===3 || edited && (i===6 || i===7)) {
      const {subject,identity,object}=i===3?resume:prefix[i-6];
      const display=i===7?'New title':subject;
      row.checks[0].actual=display;
      claimEffect(a,s.step_id,subject);
      const action=s.actions[0], id=action.write, action_id=action.id;
      const receipt={run_id,case_id:row.case_id,step_id:s.step_id,action_id,actor:'midscene',verified:true,returned:true};
      const ref=i===3?'midscene-receipt.json':'receipt-'+id+'.json',sha256=put(ref,receipt);
      row.actions=[{...action,dispatched:true,disposition:'dispatched',evidence:{actor:'midscene',receipt:{...receipt,ref,sha256}}}];
      row.write={id,action_id,subject,outcome:'accepted',traffic:[{write:id,transport:'finished',accepted:true}]};
      row.effect_checks=(i===3?['before','after']:i===6?['before','before','after']:['before','before']).map((phase,j)=>{
        const field=(actual,ref)=>({phase,actor:'playwright',passed:true,count:1,actual,expected:actual,ref});
        return {phase,action:action_id,write:id,step_id:s.step_id,verified:true,
          remaining:source.writes.slice(source.writes.indexOf(id)+Number(j>0)),
          fields:{object:field(display,object),...(phase==='before'?
            {account:field(resume.account,'operator'),state:field(true)}:{identity:field(identity)})}};
      });
      const number=source.writes.indexOf(id)+1;
      put('interactive-write-0'+number+'.json',{run_id,id,action_id,subject});
      if (pending && s.readonly_steps) {
        row.write.outcome='unknown';
        row.write.pending_readback={steps:s.readonly_steps,title:display,object_id:'stable-A',
          expected:{...record,query_steps:i===3?['lookup']:['D06','D08']}};
      }
      put('interactive-result-0'+number+'.json',{run_id,id,action_id,subject,outcome:row.write.outcome});
    }
    if (native && row.write) {
      row.checks[0].actor='midscene';
      const assertion={tool:'aiAssert',execution_ref:'read',passed:true};
      const value=row.checks[0].actual,action_receipt_ref=row.actions[0].evidence.receipt.ref;
      const fact={case_id:'case',run_id,step_id:s.step_id,attempt_id:run_id,branch_id:'main',verification_actor:'midscene',
        id:'actual',value,assertion,action_receipt_ref};
      const file=i===3?'facts.json':'facts-'+i+'.json',sha256=put(file,[fact]);
      row.native_readback={verification_actor:'midscene',action_receipt_ref,results:[
        {verification_actor:'midscene',result_id:'actual',actual:value,expected:value,
         status:'passed',assertion,evidence:{pointer:'/0/value',file:path.relative(root,path.join(directory,file)),sha256}}]};
    }
    changeRow(row);
    const file='interactive-'+String(i+1).padStart(2,'0')+'.json',sha256=put(file,row);
    records.push({file,sha256});
    recordStep(a,row,{file,sha256});
  }
  put('interactive-end.json',{run_id,stage,plan_sha256,request_sha256,start_sha256,records,stop:'E_INTERACTIVE_NOT_UNIQUE'});
  fs.mkdirSync(path.join(root,'rev2'));
  function next(mutate) {
    const scope={...source,resume_create:{...resume},writes:['second','edit'],write_targets:{second,edit}};
    if(phase) scope.limited_read=structuredClone(source.limited_read);
    if(edited) Object.assign(scope,{writes:source.writes.slice(3),resume_prefix:structuredClone(prefix),
      write_targets:{removeA:source.write_targets.removeA,removeB:source.write_targets.removeB}});
    return submit('new',structuredClone([...original.slice(0,2),...original.slice(edited?9:5)]),scope,technicalReview(a),mutate);
  }
  return {root,journal,next,original,resume,directory,save,submit,
    begin:attempt=>start(attempt,root,path.join(root,attempt.runner),actor)};
}

test('native continuation projects the immutable original and verifies the saved task value',t=>{
  const {next,root,resume,directory}=resumeFixture(t,()=>{},false,true);
  assert.throws(()=>next(({cases})=>{cases[0].original_case.steps[2].expected_result='other';}),/E_RESUME_CREATE/);
  const attempt=next();
  assert.deepEqual(verifyResumeCreate(root,attempt),resume);
  fs.writeFileSync(path.join(directory,'facts.json'),'[]');
  assert.throws(()=>verifyResumeCreate(root,attempt),/E_RESUME_CREATE/);
});

test('a repaired batch resumes only its read preparation and stopped suffix, with no second create grant',t=>{
  const {root,next,resume,begin}=resumeFixture(t);
  const attempt=next();
  assert.deepEqual(attempt.order,['login','open','lookup','other','change']);
  assert.deepEqual(verifyResumeCreate(root,attempt),resume);
  begin(attempt);
  claimEffect(attempt,'other','Second title');
  assert.deepEqual(verifyResumeCreate(root,attempt),resume);
  assert.throws(()=>claimEffect(attempt,'submit',resume.subject),/E_ATTEMPT_SCOPE/);
});

test('resume cannot change identity, permission, prefix or the remaining write sequence',t=>{
  const {next,original}=resumeFixture(t);
  const bad=[
    ({execution:e})=>delete e.explore.repair_review.input_directory,
    ({consent:c})=>c.instruction.ref='different',
    ({consent:c})=>c.task_id='other',
    ({execution:e})=>e.scope.writes.unshift('first'),
    ({execution:e})=>e.scope.write_targets.first={object:'generated.A',effect:'create'},
    ({execution:e})=>e.scope.environment='other',
    ({execution:e})=>e.scope.write_targets.second={object:'generated.A',effect:'create'},
    (_,d)=>d[1].scope={...d[1].scope,effect:'edit'},
    (_,d)=>d[1].allowed=false,
    (_,d)=>d.push({step_id:'submit',allowed:true,scope:{effect:'create'}}),
    ({cases})=>cases[0].steps[2].intent='different',
    ({cases})=>cases[0].steps[3].actions[0].kind='delete',
    ({cases})=>cases[0].steps[2].source_ref='other',
    ({cases},d,plan)=>{cases[0].steps.splice(2,0,original[2]);plan.order.splice(2,0,'form');},
    ({cases},d,plan)=>{cases[0].steps.splice(2,1);plan.order.splice(2,1);},
    ({cases},d,plan)=>{cases[0].steps.reverse();plan.order.reverse();}
  ];
  for (const field of ['run_id','dispatch_ref','step_id','write','object','subject','account','identity','extra'])
    bad.push(({execution:e})=>e.scope.resume_create[field]='other');
  for(const mutate of bad) assert.throws(()=>next(mutate),/E_RESUME_CREATE|E_ATTEMPT_/);
  assert.equal(next().scope.resume_create.write,'first');
});

test('a claim or dispatched SDK return without an accepted, independently read result cannot be resumed',t=>{
  for(const change of [
    row=>row.write.outcome='unknown',
    row=>row.write.traffic[0].accepted=false,
    row=>row.write.traffic.push({...row.write.traffic[0]}),
    row=>row.actions[0].evidence.receipt.returned=false,
    row=>row.effect_checks[0].fields.account.actor='midscene',
    row=>row.effect_checks[0].fields.state.actual=false,
    row=>row.effect_checks[1].fields.identity.actual='different',
    row=>row.effect_checks[1].fields.object.count=2,
    row=>row.checks[0].passed=false
  ]) {
    const {next}=resumeFixture(t,row=>{if(row.write) change(row);});
    assert.throws(()=>next(),/E_RESUME_CREATE/);
  }
});

test('every new handoff and start rejects a changed original, even after reservation',t=>{
  const {root,journal,directory,next,begin}=resumeFixture(t);
  const attempt=next();
  for(const file of [path.join(root,'steps.json'),path.join(root,'runner.cjs'),
    ...['midscene-receipt.json','interactive-04.json','interactive-write-01.json','interactive-result-01.json',
      'interactive-end.json','interactive-start.json','midscene-plan.json','interactive-reservation.json']
      .map(name=>path.join(directory,name))]) {
    const bytes=fs.readFileSync(file);
    fs.writeFileSync(file,'{}');
    assert.throws(()=>verifyResumeCreate(root,attempt));
    assert.throws(()=>next());
    assert.throws(()=>begin(attempt));
    fs.writeFileSync(file,bytes);
  }
  const lines=fs.readFileSync(journal,'utf8').trim().split('\n').map(JSON.parse);
  fs.appendFileSync(journal,JSON.stringify(lines.find(r=>r.effect_reservation))+'\n');
  assert.throws(()=>begin(attempt),/E_RESUME_CREATE/);
});

function cancelledFixture(t,mutate=()=>{},secondStop=false) {
  const {root,journal,next,original,resume,save,submit,begin}=resumeFixture(t,undefined,secondStop);
  const a=next();
  begin(a);
  const {task_id,run_id,dispatch_ref,request_sha256}=a, plan_sha256=a.files[a.steps_file],stage='midscene';
  const dir=path.join(root,'运行','m'+hash(JSON.stringify([run_id])).slice(0,16));
  fs.mkdirSync(dir);
  const put=(name,value)=>save(path.join(dir,name),value),stamp=n=>new Date(1700000000000+n*1000).toISOString();
  put('midscene-plan.json',fs.readFileSync(path.join(root,a.steps_file),'utf8'));
  put('interactive-reservation.json',{attempt:a,stage,project:root,run_id,dispatch_ref,request_sha256,plan_sha256,
    request:path.join(root,'rev2/request.json'),plan:path.join(dir,'midscene-plan.json'),scope:a.scope});
  const start_sha256=put('interactive-start.json',{stage,run_id,request_sha256,plan_sha256});
  const subject='Second title',step_id='other',write='second',records=[];
  const stop='E_MIDSCENE_UNCONFIRMED';
  for(const [i,s] of a.intent[0].steps.slice(0,secondStop?5:4).entries()){
    const row={step_id:s.step_id,sequence:i+1,case_id:'case',branch_id:'main',attempt_ref:run_id,
      run_id,stage,request_sha256,plan_sha256,actions:[],write:null,stop:null,
      checks:[{id:'actual',actor:'playwright',phase:'after',actual:true,passed:true}]};
    if(s.step_id===step_id){
      claimEffect(a,step_id,subject);
      const action=s.actions[0],action_id=action.id,request_id='test-request';
      const input=journal+'.inputs';
      fs.mkdirSync(input);
      const data=(ext,value)=>save(path.join(input,request_id+ext),value);
      const model_input={source:'current-business-viewport',image_sha256:data('.jpg','synthetic'),
        text_sha256:data('.txt','Find: other'),object_sha256:hash('generated.B'),
        system_sha256:'6c2d4d40ad26aea2da945f9d88fff01fd6eaf6f472a669ce44ee08afcd726add',
        image_ref:path.basename(input)+'/'+request_id+'.jpg',text_ref:path.basename(input)+'/'+request_id+'.txt'};
      const route={model:'gpt-6.3-astra',provider:'fixture',proxy:'direct',destination:'fixture'};
      const events=[{model_event:'action'},
        {model_event:'attempt',attempt:1,kind:'initial',request_id,route,model_input,endpoint:'/responses',role:'locate',
          body_sha256:hash('wire'),reasoning_effort:'high',service_tier:'priority'},
        {model_event:'result',request_id,status:'unknown',priority_status:'invalid_response',usage:'unknown',
          service_tier_type:'missing',service_tier:'unverified',response_model:'unverified',priority_verified:false},
        {model_event:'stop',reason:'PRIORITY_UNVERIFIED',last_status:'unknown'}];
      const receipt={step_id,case_id:row.case_id,run_id,action_id,actor:'midscene',tool:'aiTap',sdk_version:'1.17.7',
        returned:false,verified:false,model_stop:'PRIORITY_UNVERIFIED',started_at:stamp(0),ended_at:stamp(6),
        execution_ref:hash('run'),locate:{status:'failed',task_ref:hash('locate'),start_ms:Date.parse(stamp(1)),end_ms:Date.parse(stamp(5))},
        execution:{status:'cancelled',task_ref:hash('tap'),operation:'Tap',start_ms:null,end_ms:null}};
      row.stop=stop;
      row.signals={termination:'cancelled',traffic:[],late_responses:[],native:null};
      row.write={id:write,action_id,subject,outcome:'unknown',traffic:[]};
      const field=(actual,ref)=>({actor:'playwright',phase:'before',actual,expected:actual,passed:true,count:1,ref});
      row.effect_checks=[{phase:'before',action:action_id,step_id,write,verified:true,remaining:a.scope.writes,
        fields:{object:field(subject,'generated.B'),account:field(resume.account,'operator'),state:field(true)}}];
      row.checks=[{id:'title',...field(subject)},{id:'actor',...field(resume.account)},{id:'ready',...field(true)}];
      mutate({row,receipt,events});
      for(const [k,event] of events.entries()) fs.appendFileSync(journal,JSON.stringify({
        task_id,run_id,action_id,step_id,at:stamp(k+1),...event})+'\n');
      const ref='midscene-cancelled.json',sha256=put(ref,receipt);
      row.actions=[{...action,dispatched:false,disposition:'unknown',evidence:{actor:'midscene',receipt:{...receipt,sha256,ref}}}];
      put('interactive-write-01.json',{run_id,id:write,action_id,subject});
      put('interactive-result-01.json',{run_id,id:write,action_id,subject,outcome:'unknown'});
    }
    const file='interactive-0'+(i+1)+'.json',sha256=put(file,row);
    records.push({file,sha256});
    recordStep(a,row,{file,sha256});
  }
  put('interactive-end.json',{run_id,stage,plan_sha256,request_sha256,start_sha256,records,stop,ended_at:stamp(7)});
  const base='read-check/check-03/',folder=path.join(root,base);
  fs.mkdirSync(folder,{recursive:true});
  save(path.join(folder,'host.json'),{run_id:run_id+'-readback-check-03',at:stamp(8),pageId:2,server:{name:'chrome_devtools'}});
  for(const key of ['B','A']) {
    const first=key==='A',title=first?resume.subject:subject,count=Number(first);
    const sha256=save(path.join(folder,key+'.png'),'fixture-'+key);
    save(path.join(folder,key+'.json'),{key,title,sha256,pageId:2,at:stamp(9+count),
      data:{rows:first?[{title,published:resume.identity}]:[],page:1,loading:false,empty:!first,hasNext:false,
        state:first?'ready':'empty',filters:{title,published:['',''],source:'',effective:['','']}},
      e:{method:'POST',sequence:1+count,status:200,success:true,complete:true,page:1,total:count,rows:count,
        checked:count,ids:first?['34']:[],hasNext:false}});
  }
  const check=base+'B.json',sha256=hash(fs.readFileSync(path.join(root,check)));
  const ref={run_id,dispatch_ref,step_id,write,subject,check,sha256};
  fs.mkdirSync(path.join(root,'rev3/rev2'),{recursive:true});
  const bind=(alter,modify)=>submit('third',structuredClone([...original.slice(0,2),...original.slice(5)]),
    {...a.scope,resume_cancelled:{...ref,...alter}},{...technicalReview(a),input_directory:'rev3'},modify);
  return {root,journal,bind,dir,folder,begin,subject,step_id,a,save,submit,original};
}

test('a cancelled locator can fulfill only its own unchanged claim once, with prior evidence intact',t=>{
  const {root,bind,begin,step_id,subject,a}=cancelledFixture(t);
  const file=path.join(path.dirname(a.snapshot),'write-'+hash(JSON.stringify(['generated.B','create']))+'.json');
  const before=fs.readFileSync(file);
  const current=bind();
  begin(current);
  assert.throws(()=>claimEffect(current,step_id,subject+'different'));
  claimEffect(current,step_id,subject);
  assert.deepEqual(fs.readFileSync(file),before);
  assert.throws(()=>claimEffect(current,step_id,subject));
  assert.deepEqual(bind(),current);
  assert.throws(()=>begin(current),/E_ATTEMPT_WRITE_RESERVED/);
  assert.deepEqual(verifyResumeCreate(root,current),a.scope.resume_create);
  claimEffect(current,'change',a.scope.resume_create.subject);
  assert.deepEqual(bind(),current);
  assert.throws(()=>begin(current),/E_ATTEMPT_WRITE_RESERVED/);
  assert.deepEqual(verifyResumeCreate(root,current),a.scope.resume_create);
});

test('a cancelled locator cannot be inferred from a missing result, failed lookup alone or ambiguous execution',t=>{
  for(const change of [
    ({receipt})=>receipt.execution.status='failed',
    ({receipt})=>receipt.execution.start_ms=17,
    ({receipt})=>receipt.locate.center=[1,2],
    ({row})=>row.write.traffic.push({accepted:false}),
    ({row})=>row.signals.traffic.push({method:'POST'}),
    ({row})=>row.signals.late_responses.push({status:200}),
    ({row})=>row.effect_checks[0].fields.account.actual='different',
    ({events})=>events.splice(2,1),
    ({events})=>events[2].status=200,
    ({events})=>events.push(events[1]),
    ({events})=>events[1].route.model='other'
  ]) assert.throws(()=>cancelledFixture(t,change).bind(),/E_RESUME/);
});

test('a changed cancelled title, lookup evidence, or action sequence fails closed on registration and start',t=>{
  const {bind,folder,begin,root,step_id}=cancelledFixture(t);
  for(const changed of [{subject:'other'},{step_id:'change'},{check:'elsewhere'},{sha256:hash('other')}])
    assert.throws(()=>bind(changed),/E_RESUME/);
  assert.throws(()=>bind({},input=>input.cases[0].steps[3].intent='another'),/E_RESUME/);
  const current=bind();
  for(const name of ['A.json','A.png','B.json','B.png','host.json']){
    const file=path.join(folder,name),prior=fs.readFileSync(file);
    fs.appendFileSync(file,' ');
    assert.throws(()=>begin(current));
    fs.writeFileSync(file,prior);
  }
  assert.throws(()=>claimEffect(current,step_id,'Second title'));
  const stripped=structuredClone(current);
  delete stripped.scope.resume_create;
  assert.throws(()=>verifyResumeCreate(root,stripped),/E_RESUME/);
  assert.deepEqual(verifyResumeCreate(root,current),current.scope.resume_create);
});

function secondFixture(t,change=()=>{}) {
  t.mock.timers.enable({apis:['Date'],now:1800000000000});
  const {root,journal,bind,begin,subject,step_id,save,submit,original}=cancelledFixture(t,undefined,true);
  const a=bind();
  begin(a);
  const {run_id,task_id,dispatch_ref,request_sha256}=a, plan_sha256=a.files[a.steps_file], stage='midscene';
  const dir=path.join(root,'运行','m'+hash(JSON.stringify([run_id])).slice(0,16));
  fs.mkdirSync(dir);
  const put=(name,value)=>save(path.join(dir,name),value), stamp=n=>new Date(1800000000000+n*1000).toISOString();
  put('midscene-plan.json',fs.readFileSync(path.join(root,a.steps_file),'utf8'));
  put('interactive-reservation.json',{attempt:a,stage,project:root,run_id,dispatch_ref,request_sha256,plan_sha256,
    request:path.join(root,'rev3/rev2/request.json'),plan:path.join(dir,'midscene-plan.json'),scope:a.scope});
  const binding={pageId:1,page_ref:'test',targetId:'one'};
  const start_sha256=put('interactive-start.json',{stage,run_id,request_sha256,plan_sha256,binding,started_at:stamp(0)});
  const ref={run_id,dispatch_ref,step_id,subject,write:'second',object:'generated.B',
    account:a.scope.resume_create.account,identity:'2026-01-02 11:00:00'};
  const records=[],stop='E_MIDSCENE_AUTHORITY';
  for (const [i,s] of a.intent[0].steps.slice(0,-1).entries()) {
    const row={step_id:s.step_id,sequence:i+1,case_id:'case',branch_id:'main',attempt_ref:run_id,binding,
      run_id,stage,request_sha256,plan_sha256,actions:[],write:null,stop:null,started_at:stamp(i),ended_at:stamp(i+1),
      signals:{termination:'complete',traffic:[],late_responses:[]},
      checks:[{id:'actual',actor:'playwright',phase:'after',actual:subject,passed:true,at:stamp(14)}]};
    if(s.step_id===step_id) {
      t.mock.timers.tick(6000);
      claimEffect(a,step_id,subject);
      const action=s.actions[0],action_id=action.id,id=action.write,request_id='successful-request';
      const receipt={run_id,case_id:row.case_id,step_id,action_id,actor:'midscene',verified:true,returned:true,
        tool:'aiTap',started_at:stamp(7),ended_at:stamp(12),hit:{approved:true,x:1,y:1},
        locate:{status:'finished',center:[1,1],start_ms:Date.parse(stamp(8)),end_ms:Date.parse(stamp(10))},
        execution:{status:'finished',operation:'Tap',start_ms:Date.parse(stamp(11)),end_ms:Date.parse(stamp(12))}};
      const {provider,model,proxy,destination}=a.decisions[i].scope;
      const events=[{model_event:'action',at:stamp(7)},
        {model_event:'attempt',at:stamp(8),attempt:1,kind:'initial',request_id,role:'locate',
          route:{provider,model,proxy,destination},reasoning_effort:'high',service_tier:'priority'},
        {model_event:'result',at:stamp(9),request_id,status:200,response_model:model,priority_verified:true,
          priority_status:'verified',service_tier:'fast'}];
      const request={write:id,accepted:true,transport:'finished',http_status:200,method:'POST',
        started_at:stamp(12),response_at:stamp(13),ended_at:stamp(13)};
      row.ended_at=stamp(16);
      row.write={id,subject,action_id,outcome:'accepted',traffic:[request]};
      row.signals.traffic=[structuredClone(request),{write:null,method:'GET'}];
      row.effect_checks=[5,10,14].map((n,j)=>{
        const phase=j<2?'before':'after';
        const field=(actual,ref)=>({actual,expected:actual,ref,actor:'playwright',phase,passed:true,count:1,at:stamp(n)});
        return {phase,action:action_id,step_id,write:id,verified:true,at:stamp(n),remaining:a.scope.writes.slice(j?1:0),
          fields:{object:field(subject,ref.object),...(j<2?{account:field(ref.account,'operator'),state:field(true)}:
            {identity:field(ref.identity)})}};
      });
      change({row,receipt,events});
      for (const event of events) fs.appendFileSync(journal,JSON.stringify({task_id,run_id,step_id,action_id,...event})+'\n');
      const file='midscene-success.json',sha256=put(file,receipt);
      row.actions=[{...action,dispatched:true,disposition:'dispatched',evidence:{actor:'midscene',receipt:{...receipt,ref:file,sha256}}}];
      put('interactive-write-01.json',{run_id,id,subject,action_id,at:stamp(6)});
      put('interactive-result-01.json',{run_id,id,subject,action_id,outcome:'accepted',at:stamp(15)});
    } else if (s.step_id==='stopped') {
      Object.assign(row,{started_at:stamp(16),ended_at:stamp(17),stop,checks:[],
        actions:[{...s.actions[0],dispatched:false,disposition:'not-dispatched',evidence:null}]});
      row.signals.termination='cancelled';
      change({row});
    }
    const file='interactive-0'+(i+1)+'.json',sha256=put(file,row);
    records.push({file,sha256});
    recordStep(a,row,{file,sha256});
  }
  t.mock.timers.tick(15000);
  put('interactive-end.json',{run_id,stage,binding,plan_sha256,request_sha256,start_sha256,records,stop,
    started_at:stamp(0),ended_at:stamp(18)});
  fs.mkdirSync(path.join(root,'rev4/rev3/rev2'),{recursive:true});
  const {resume_cancelled,...scope}=a.scope;
  const next=(modify)=>submit('fourth',structuredClone([...original.slice(0,2),original[5],...original.slice(-2)]),
    {...structuredClone(scope),resume_second:{...ref},writes:['edit'],write_targets:{edit:scope.write_targets.edit}},
    {...technicalReview(a),input_directory:'rev4'},modify);
  return {root,journal,dir,begin,next,a,ref,original};
}

test('second acceptance retains both receipts and allows only remaining work even on delivery',t=>{
  const {root,next,begin,a}=secondFixture(t);
  const b=next();
  assert.deepEqual(b.order,['login','open','lookup','stopped','change']);
  assert.deepEqual(verifyResumeCreate(root,b),a.scope.resume_create);
  begin(b);
  assert.throws(()=>claimEffect(b,'submit','Full title'),/E_ATTEMPT_SCOPE/);
  assert.throws(()=>claimEffect(b,'other','Second title'),/E_ATTEMPT_SCOPE/);
  claimEffect(b,'change','Full title');
  assert.deepEqual(next(),b);
  assert.deepEqual(verifyResumeCreate(root,b),a.scope.resume_create);
  assert.throws(()=>claimEffect(b,'change','Full title'),/E_ATTEMPT_WRITE_RESERVED/);
  assert.throws(()=>begin(b),/E_ATTEMPT_ALREADY_STARTED/);
});

test('second acceptance rejects fabricated identity, additional scope and plan changes before dispatch',t=>{
  const {next,journal,a,ref,original}=secondFixture(t);
  const prior=fs.readFileSync(journal);
  for (const change of [
    ...[...Object.keys(ref),'extra'].map(k=>({execution:e})=>e.scope.resume_second[k]='forged'),
    ({execution:e})=>delete e.scope.resume_create,
    ({execution:e})=>e.scope.resume_cancelled=a.scope.resume_cancelled,
    ({execution:e})=>e.scope.resume_create.identity=ref.identity,
    ({execution:e})=>e.scope.writes.unshift('second'),
    ({execution:e})=>e.scope.write_targets.second=a.scope.write_targets.second,
    ({consent})=>consent.instruction.ref='changed',
    ({cases})=>cases[0].steps[2].source_ref='other',
    (_,d)=>d[1].allowed=false,
    ({cases},d,plan)=>{cases[0].steps.splice(3,0,original[6]);plan.order.splice(3,0,'prepare');},
    ({cases},d,plan)=>{cases[0].steps.splice(2,1);plan.order.splice(2,1);}
  ]) assert.throws(()=>next(change),/E_RESUME|E_ATTEMPT/);
  assert.deepEqual(fs.readFileSync(journal),prior);
  next();
});

test('second acceptance rechecks historical originals and rejects repeated claims or out-of-order fulfillment',t=>{
  const {next,journal,dir,root,begin,a}=secondFixture(t);
  const b=next();
  const lines=fs.readFileSync(journal,'utf8').trim().split('\n').map(JSON.parse);
  const used=lines.find(r=>r.fulfilled);
  for (const file of [path.join(root,'read-check/check-03/B.png'),path.join(root,'steps.json'),
    path.join(path.dirname(a.snapshot),used.fulfilled),...['midscene-success.json','interactive-result-01.json',
      'interactive-write-01.json','interactive-05.json','interactive-end.json'].map(f=>path.join(dir,f))]) {
    const saved=fs.readFileSync(file);
    fs.writeFileSync(file,'{}');
    assert.throws(()=>begin(b));
    assert.throws(()=>next());
    fs.writeFileSync(file,saved);
  }
  const prior=fs.readFileSync(journal);
  for (const changes of [[...lines,used],[...lines,lines.find(r=>r.effect_reservation)],
    [...lines.filter(r=>r!==used),used]]) {
    fs.writeFileSync(journal,changes.map(r=>JSON.stringify(r)).join('\n')+'\n');
    assert.throws(()=>begin(b));
    fs.writeFileSync(journal,prior);
  }
  begin(b);
  fs.writeFileSync(path.join(dir,'interactive-result-01.json'),'{}');
  assert.throws(()=>claimEffect(b,'change','Full title'));
});

test('second acceptance requires an undispatched read stop and ordered, unique accepted traffic',t=>{
  for (const change of [
    ({row})=>row.signals.traffic.push(row.signals.traffic[0]),
    ({row})=>row.signals.late_responses.push({write:'second'}),
    ({row})=>row.write.traffic[0].accepted=false,
    ({row})=>row.effect_checks[2].fields.identity.actual='forged',
    ({receipt})=>receipt.execution.status='cancelled',
    ({events})=>events[2].at=events[0].at,
    ({events})=>events.push(events[1])
  ]) {
    const {next}=secondFixture(t,item=>{if(item.receipt)change(item);});
    assert.throws(()=>next(),/E_RESUME/);
    t.mock.timers.reset();
  }
  assert.throws(()=>secondFixture(t,({row})=>{if(row.stop) row.actions[0].dispatched=true;}).next(),/E_RESUME/);
});

for (const phase of ['p1-before','p1-after']) {
  test('a resumed serial batch may bind only a current P1 snapshot: '+phase,t=>{
    const {next,root,resume}=resumeFixture(t,undefined,false,true,{phase});
    const move=({execution:e})=>e.scope.limited_read.authority_file='rev2/current.json';
    for (const key of ['account','recipient','phase','selection_ref','limit','decisions','plan_ref']) {
      assert.throws(()=>next(input=>{
        move(input);
        input.execution.scope.limited_read[key]=key==='decisions'?{change:'deny'}:'different';
      }),/E_RESUME_CREATE|E_ATTEMPT_/);
    }
    assert.throws(()=>next(input=>{move(input);input.stale=true;}),/E_RESUME_CREATE|E_ATTEMPT_/);
    assert.throws(()=>next(input=>{move(input);input.unreviewed=true;}),/E_ATTEMPT_UNREVIEWED/);
    const attempt=next(move);
    assert.deepEqual(verifyResumeCreate(root,attempt),resume);
    const file=path.join(root,'approval.json');
    fs.appendFileSync(file,' ');
    assert.throws(()=>verifyResumeCreate(root,attempt));
  });
}

for (const missed of [false,true]) test('D04 accepted, D05 '+(missed?'missing':'observed')+
  ': continue at D06 with only the original cleanup',t=>{
  const {next,resume,root,begin,directory}=resumeFixture(t,undefined,false,true,{edited:true,missed});
  for(const mutate of [
    ({execution:e})=>e.scope.resume_prefix.pop(),
    ({execution:e})=>e.scope.resume_prefix[0].identity='other',
    ({execution:e})=>e.scope.resume_prefix[1].rename.to='other',
    ({execution:e})=>e.scope.writes.unshift('edit'),
    ({execution:e})=>e.scope.writes.unshift('first'),
    ({execution:e})=>e.scope.resume_create.account='other',
    ({cases})=>cases[0].case_version='different'
  ]) assert.throws(()=>next(mutate),/E_RESUME_CREATE|E_ATTEMPT_/);
  const attempt=next();
  assert.deepEqual(attempt.order,['login','open','D06','cleanA','cleanB']);
  assert.deepEqual(attempt.scope.writes,['removeA','removeB']);
  begin(attempt);
  for (const id of ['submit','other','D04']) assert.throws(()=>claimEffect(attempt,id,resume.subject),/E_ATTEMPT_SCOPE/);
  claimEffect(attempt,'cleanA',resume.subject);
  assert.deepEqual(verifyResumeCreate(root,attempt),resume);
  claimEffect(attempt,'cleanB','Second title');
  assert.deepEqual(verifyResumeCreate(root,attempt),resume);
  fs.appendFileSync(path.join(directory,'receipt-edit.json'),' ');
  assert.throws(()=>verifyResumeCreate(root,attempt));
});

test('unknown edit or unverifiable earlier creation cannot start a continuation',t=>{
  for (const change of [
    row=>{if(row.step_id==='D04') row.write.outcome='unknown';},
    row=>{if(row.step_id==='D04') row.write.traffic[0].accepted=false;},
    row=>{if(row.step_id==='D04') row.effect_checks[0].fields.account.actual='different';},
    row=>{if(row.step_id==='other') row.effect_checks.at(-1).fields.identity.actual='other';}
  ]) {
    const {next,journal}=resumeFixture(t,change,false,true,{edited:true});
    const before=fs.readFileSync(journal);
    assert.throws(()=>next(),/E_RESUME_CREATE/);
    assert.deepEqual(fs.readFileSync(journal),before);
  }
});
for (const missed of [true,false]) test('pending D04 only carries the original readonly tail, D05 missing='+missed,t=>{
  const {root,next,begin,directory}=resumeFixture(t,undefined,false,true,{edited:true,missed,pending:true});
  assert.throws(()=>next(({execution:e})=>delete e.scope.resume_prefix[1].pending),/E_RESUME_CREATE/);
  const attempt=next(),verified={};
  begin(attempt);
  verifyResumeCreate(root,attempt,verified);
  assert.deepEqual(attempt.order,['login','open','D06','D07','D07-return','D08','cleanA','cleanB']);
  assert.equal(verified.pending.source.step_id,'D04');
  assert.equal(verified.pending.object_id,'stable-A');
  assert.equal(verified.pending.refs.length,missed?1:2);
  assert.equal(verified.pending.record.title,'Full title');
  fs.appendFileSync(path.join(directory,'interactive-readback-04.json'),' ');
  assert.throws(()=>verifyResumeCreate(root,attempt),/E_RESUME_CREATE/);
});

test('a pending edit needs the same identifier and an undispatched remaining query',t=>{
  for (const change of [
    r=>{if(r.step_id==='D04') r.write.pending_readback.object_id='other';},
    r=>{if(r.step_id==='D06') r.actions=[{dispatched:true,disposition:'dispatched'}];},
    r=>{if(r.step_id==='D06') r.prior_queries=[{ref:'issued'}];},
    r=>{if(r.step_id==='D06') r.actions=[{disposition:'unknown'}];}
  ]) {
    const {next}=resumeFixture(t,change,false,true,{edited:true,pending:true});
    assert.throws(()=>next(),/E_RESUME_CREATE/);
  }
});

test('pending edit can be restricted to the exact original verification without cleanup',t=>{
  const {root,next}=resumeFixture(t,undefined,false,true,{edited:true,pending:true});
  const restrict=({execution:e,cases},decisions,plan)=>{
    e.scope.writes=[];
    e.scope.write_targets={};
    for (const seq of [decisions,plan.order,cases[0].steps,cases[0].original_case.steps,e.packets[0].steps])
      seq.splice(-2);
  };
  assert.throws(()=>next((input,d,p)=>{restrict(input,d,p);d.pop();}),/E_RESUME_CREATE/);
  const attempt=next(restrict),verified={};
  verifyResumeCreate(root,attempt,verified);
  assert.deepEqual(attempt.order,['login','open','D06','D07','D07-return','D08']);
  assert.deepEqual(attempt.scope.writes,[]);
  assert.equal(verified.sources[0].object_id,'stable-A');
  assert.throws(()=>claimEffect(attempt,'cleanA','Full title'),/E_ATTEMPT_SCOPE/);
  fs.writeFileSync(path.join(root,'临时','workflow','old','task-binding.json'),'{}');
  assert.throws(()=>verifyResumeCreate(root,attempt),/E_RESUME_CREATE/);
});

for (const phase of ['p1-before','p1-after']) {
  const previous=(t,outcome='restored',limit=2)=>resumeFixture(t,row=>{
    if (row.step_id!==(outcome==='restored'?'list':'lookup')) return;
    row.limited_reads=[{outcome,actor:'midscene',approval_ref:'old',object_ref:'Full title',result_id:'actual',
      ...(outcome!=='denied' && {ordinal:1})}];
  },false,true,{phase,limit});
  const move=limit=>({execution:e})=>Object.assign(e.scope.limited_read,{authority_file:'rev2/current.json',limit});
  test(phase+' remaining reads accept a smaller bound and verify the original again',t=>{
    const {next,root,resume,directory}=previous(t);
    const current=next(move(1));
    assert.deepEqual(verifyResumeCreate(root,current),resume);
    fs.appendFileSync(path.join(directory,'interactive-05.json'),' ');
    assert.throws(()=>verifyResumeCreate(root,current),/E_RECONCILE_STEP|E_RESUME_CREATE/);
  });
  test(phase+' remaining reads cannot be reset or minted from a failed attempt',t=>{
    for (const outcome of ['restored','attempted']) {
      const {next,journal}=previous(t,outcome);
      const before=fs.readFileSync(journal);
      for(const limit of [2,3,0,true,0.5]) assert.throws(()=>next(move(limit)),/E_RESUME_CREATE/);
      assert.deepEqual(fs.readFileSync(journal),before);
      assert.equal(next(move(1)).scope.limited_read.limit,1);
    }
    assert.throws(()=>previous(t,'attempted',1).next(move(1)),/E_RESUME_CREATE/);
    assert.equal(previous(t,'denied').next(move(2)).scope.limited_read.limit,2);
    assert.equal(previous(t,'denied').next(move(1)).scope.limited_read.limit,1);
  });
}

test('a projection rechecks the cancelled locator, empty read and one original fulfillment',t=>{
  const {verifyCancelledProjection}=require('../scripts/attempt_binding.cjs');
  const {root,bind,begin,step_id,subject,dir,folder,journal}=cancelledFixture(t);
  const attempt=bind();
  begin(attempt);
  const replay=()=>verifyCancelledProjection(root,attempt);
  assert.throws(replay);
  claimEffect(attempt,step_id,subject);
  const before=fs.readFileSync(journal);
  assert.equal(replay(),true);
  assert.deepEqual(fs.readFileSync(journal),before);
  for(const file of [path.join(folder,'B.json'),path.join(folder,'A.png'),path.join(dir,'midscene-cancelled.json'),
    path.join(dir,'interactive-result-01.json'),path.join(journal+'.attempts',
      fs.readdirSync(journal+'.attempts').find(name=>name.startsWith('fulfill-')))]) {
    const saved=fs.readFileSync(file);
    fs.writeFileSync(file,'{}');
    assert.throws(replay);
    fs.writeFileSync(file,saved);
  }
  assert.throws(()=>verifyCancelledProjection(root,{...attempt,readback_sha256:hash('bad')}));
});

test('a later second-object continuation does not hide the original fulfillment',t=>{
  const {verifyCancelledProjection}=require('../scripts/attempt_binding.cjs');
  const {root,next,a}=secondFixture(t);
  next();
  assert.equal(verifyCancelledProjection(root,a),true);
});
