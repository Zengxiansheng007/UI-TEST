'use strict';
// Exercise the production reservation, write ledger, window and terminal index.
// Only the page and SDK adapter are local substitutes.
const test=require('node:test');
const assert=require('node:assert/strict');
const {EventEmitter}=require('node:events');
const fs=require('node:fs');
const {tmpdir}=require('node:os');
const {join,resolve,relative}=require('node:path');
const {createHash}=require('node:crypto');
const {runInteractive}=require('../scripts/interactive.cjs');
const {png}=require('../../explore-chrome/tests/page_sample.cjs');
const digest=data=>createHash('sha256').update(data).digest('hex');
const emit=(file,data)=>fs.writeFileSync(file,JSON.stringify(data));
const load=file=>JSON.parse(fs.readFileSync(file));

function fixture(stage,limited) {
  const project=fs.mkdtempSync(join(tmpdir(),'native-stop-')),suite=resolve(__dirname,'..');
  const run_id='local',scope={writes:['save'],approval_ref:'local',case_version:'v1',environment:'sample'};
  const chrome=stage.startsWith('chrome');
  if(chrome) scope.poc={project_group:'test',product:'test',system:'sample',environment:'test',source:'confirmed-test-data'};
  const output=join(project,'运行',(chrome?'x':'m')+digest(JSON.stringify([run_id])).slice(0,16));
  const trace=join(project,'临时','workflow');
  fs.mkdirSync(output,{recursive:true});
  fs.mkdirSync(join(trace,run_id),{recursive:true});
  const step={step_id:'S',intent:'Create',operation:'aiTap',expected_result:'Saved',
    actions:[{id:'tap',intent:'Save',kind:'click',write:'save'}],before_checks:['ready'],checks:['notice','title'],
    result_checks:[{id:'notice',area:'Page',target:'Message',expected:'Saved',wait:'receipt',source:'midscene-receipt'},
      {id:'title',area:'List',target:'Title',expected:'A',wait:'direct'}]};
  if (['single','ordinary','capture','action','local-single','local-ordinary'].includes(stage)) {
    step.checks.pop();
    step.result_checks.pop();
  }
  if(['ordinary','local-ordinary','local-group'].includes(stage)) {
    delete step.result_checks[0].source;
    step.result_checks[0].wait='direct';
  }
  if(stage==='repeat' || stage.startsWith('late-')) {
    Object.assign(scope,{environment:'test',target_ref:'sample',disclosure:'local',model_calls:1});
    step.permission={effect:stage.endsWith('-edit')?'edit':'create'};
    if(stage.endsWith('-edit')) {
      step.intent='Edit';
      step.checks.pop();
      step.result_checks.pop();
    } else step.required_for_next=['title'];
  }
  if(chrome) {
    step.operation='click';
    step.checks=['title'];
    step.result_checks.shift();
    if(stage==='chrome-hint') step.result_checks[0].read_hint='Only the first result';
    if(stage==='chrome-read') {
      scope.writes=[];
      step.operation='read';
      step.actions=[];
      delete step.before_checks;
    }
  }
  if(limited) {
    scope.writes=[];
    Object.assign(scope,{environment:'test',target_ref:'local',disclosure:'test-only',
      limited_read:{account:'operator',recipient:'existing',limit:limited==='exhausted'?0:1,phase:'p0'}});
    const rule=scope.limited_read;
    if(['before','approved','old-plan','revoked-plan'].includes(limited)) rule.phase='p1-before';
    if(['approved','old-plan','revoked-plan'].includes(limited))rule.plan_ref='plan-approved';
    if(['selected','old-selection'].includes(limited))Object.assign(rule,{phase:'p1-after',project_ref:'project',selection_ref:'selection',
      decisions:{S:'approve'}});
    if(['after','denied','review'].includes(limited)){
      rule.phase='p1-after';
      rule.project_ref='project';
      if(limited==='denied')rule.decisions={S:'deny'};
      if(limited==='review')rule.review_only=true;
    }
    step.operation='read';
    step.actions=[];
    delete step.before_checks;
    step.checks=['title'];
    step.result_checks=step.result_checks.slice(-1);
  }
  if(limited?.startsWith('query-')) {
    const names=limited==='query-double'?['title','source']:['combined'];
    Object.assign(step,{operation:'query',actions:names.map(id=>({id,kind:'click',intent:'Search '+id}))});
    if(limited!=='query-missing')step.query_ids=names;
    if(limited.startsWith('query-tail')) {
      step.actions[0].id='find.query';
      step.query_ids=['find.query'];
      step.actions.push({id:'find.next',kind:'click',optional:true,intent:'Next page'});
    }
  }
  const resumed=stage==='late-accepted' && process.env.UI_TEST_SAMPLE_RESUME==='yes';
  if(resumed) {
    Object.assign(scope,{model_calls:5,writes:['save','revise'],write_targets:{
      save:{object:'second',effect:'create'},revise:{object:'first',effect:'edit'}},
      poc:JSON.parse(process.env.UI_TEST_SAMPLE_POC),
      resume_create:{run_id:'previous',dispatch_ref:'f2284ac2-bd38-4622-876c-51861414af87',step_id:'Old',
        write:'prior',object:'first',subject:'Prior',account:'Operator',identity:'P-1'},
      resume_cancelled:{run_id:'interrupted',dispatch_ref:'2329c23d-044b-417d-b04c-ae92784dc898',step_id:'S',
        write:'save',subject:'A',check:'read-check/sample/B.json',sha256:digest('sample')}});
    step.permission={...scope.write_targets.save,environment:'test',entry:'https://local.invalid/',
      account:'operator',count:1};
    step.effect_guard={state:true};
  }
  const plan=join(output,'plan.json');
  const original_case={version:'1.3',source:'sample.md',case_id:'C',steps:[{...step,action:step.intent}]};
  if(limited?.startsWith('query-tail'))
    Object.assign(original_case.steps[0],{arrival_ids:['find.next'],post_query_ids:['find.next']});
  const cases=[{case_version:'v1',packet_id:'p-C',start_module:'Sample',case_id:'C',attempt_ref:'try',branch_id:'main',steps:[step],original_case}];
  const executor=chrome?'chrome':'midscene',runner=join(project,'runner.cjs'),request=join(project,'request.json');
  if(resumed) {
    if(process.env.UI_TEST_SAMPLE_EXTRA?.endsWith('/pending')) {
      step.readonly_steps=['Lookup'];
      const lookup={step_id:'Lookup',intent:'Lookup',operation:'read',expected_result:'Saved',
        permission:{...step.permission,effect:'read'},
        actions:[],checks:['title'],result_checks:[step.result_checks[1]]};
      cases[0].steps.push(lookup);
      original_case.steps.push({...lookup,action:lookup.intent});
    }
    const edit={...step,step_id:'E',intent:'Edit prior',permission:{...step.permission,...scope.write_targets.revise},
      actions:[{id:'edit',intent:'Edit',kind:'click',write:'revise'}]};
    delete edit.readonly_steps;
    cases[0].steps.push(edit);
    original_case.steps.push({...edit,action:edit.intent});
  }
  emit(plan,{run_id,executor,cases,approval_ref:scope.approval_ref,order:cases[0].steps.map(s=>s.step_id),
    ...(resumed && {serial_batch:true})});
  fs.copyFileSync(plan,join(project,'steps.json'));
  fs.writeFileSync(runner,'');
  emit(join(project,'packet.json'),(stage==='repeat' || stage.startsWith('late-')) && process.env.UI_TEST_SYNTHETIC_PACKET?
    [JSON.parse(stage==='late-edit'?process.env.UI_TEST_SYNTHETIC_EDIT_PACKET:process.env.UI_TEST_SYNTHETIC_PACKET)]:{});
  const files=Object.fromEntries(['steps.json','runner.cjs','packet.json'].map(k=>[k,digest(fs.readFileSync(join(project,k)))]));
  if(scope.limited_read?.phase.startsWith('p1-')) {
    const rule=scope.limited_read;
    rule.authority_file='approval.json';
    const proof={approval_ref:scope.approval_ref,run_id,executor,plan_sha256:files['steps.json'],
      target_ref:scope.target_ref,disclosure:scope.disclosure,order:['S'],limited_read:{...rule}};
    if(limited==='old-plan') proof.limited_read.plan_ref='unrelated';
    if(limited==='old-selection') proof.limited_read.selection_ref='unrelated';
    emit(join(project,rule.authority_file),proof);
    files[rule.authority_file]=digest(fs.readFileSync(join(project,rule.authority_file)));
  }
  emit(request,{suite,project,scope,...(resumed && {midscene_consent:{task_id:'test'}}),plan:{kind:'packets',file:'packet.json'},
    explore:{executor,mode:'interactive',run_id,runner:'runner.cjs',steps:'steps.json',files}});
  const claim={request_sha256:digest(fs.readFileSync(request)),plan_sha256:files['steps.json']};
  const handoff={...claim,suite,project,scope,request,plan,files,output,runner,stage:chrome?'explore-chrome':executor,run_id,
    child_skill:resolve(suite,chrome?'../explore-chrome':'../explore'),entry:join(suite,'scripts','interactive.cjs'),
    observer:join(suite,'scripts','observer'),required_steps:{}};
  if(resumed) {
    handoff.task_binding={task_id:'test',candidate:process.env.UI_TEST_SAMPLE_CANDIDATE};
    emit(join(trace,run_id,'task-binding.json'),handoff.task_binding);
    const snapshot=join(project,'snapshot');
    fs.mkdirSync(snapshot);
    emit(join(snapshot,'steps.json'),cases);
    fs.copyFileSync(runner,join(snapshot,'runner'));
    const decisions=cases[0].steps.map(s=>({step_id:s.step_id,scope:s.permission,allowed:true}));
    const attempt={task_id:'test',run_id,decisions,scope,files,snapshot,serial_batch:true,mode:'interactive',executor,
      request_sha256:claim.request_sha256,dispatch_ref:scope.approval_ref,previous_ref:scope.resume_cancelled.dispatch_ref};
    Object.assign(handoff,{attempt,dispatch_ref:attempt.dispatch_ref,model_decision:{task_id:'test',run_id,decisions,attempt}});
  }
  emit(join(output,'interactive-reservation.json'),handoff);
  emit(join(trace,run_id,'explore-claim.json'),claim);
  emit(join(trace,'interactive-'+digest(scope.approval_ref)+'.json'),claim);
  return handoff;
}

const stages=['notice','title','cleanup-error','single','ordinary','action','capture','before-capture','discard','close-hang',
  'local-single','local-ordinary','local-group'];
for(const event of ['close','dialog','uninterrupted'])for(const stage of event==='uninterrupted'?
    ['normal-error','repeat','late-create','late-edit','late-hidden','late-accepted',
      'late-unrelated','late-failure','late-blocked','late-same-ms']:stages) {
  test('a stopped write retains its index: '+event+'/'+stage,{timeout:8000},async t=>{
    const handoff=fixture(stage),{output,runner,child_skill}=handoff;
    const resumed=!!handoff.scope.resume_cancelled;
    const [extra,when,repeat]=resumed && process.env.UI_TEST_SAMPLE_EXTRA ?
      process.env.UI_TEST_SAMPLE_EXTRA.split('/') : [];
    if(resumed) {
      // Synthetic prior ledger and consent. Exercise the actual scope, hit,
      // post-create field checks, natural traffic and current write ledger.
      const bindings=require(join(child_skill,'scripts','attempt_binding.cjs'));
      for(const name of ['start','claimEffect','recordStep']) t.mock.method(bindings,name,()=>{});
      t.mock.method(bindings,'verifyResumeCreate',()=>handoff.scope.resume_create);
      t.mock.method(require(join(child_skill,'scripts','first_consent.cjs')),'assertCurrent',()=>{});
    }
    emit(join(handoff.project,'scenario.json'),stage);
    const page=new EventEmitter();
    const append=moment=>{
      if(when!==moment) return;
      const req={frame:()=>frame,method:()=>'POST',url:()=>page.url(),postData:()=>extra};
      page.emit('request',req);
      if(moment==='verify') {
        page.emit('response',{request:()=>req,status:()=>200,json:async()=>({success:true})});
        page.emit('requestfinished',req);
      }
    };
    const stop=()=>page.emit(event,{type:()=>'alert'});
    const hold=async()=>{
      busy=true;
      stop();
      await new Promise(resolve=>{release=resolve;});
      busy=false;
    };
    const local=stage.startsWith('local-');
    if(local) {
      // Delay only the local boundary, after the SDK has returned a value.
      const native=require('../scripts/interactive_native.cjs');
      const read=native.readNative;
      t.mock.method(native,'readNative',input=>read({...input,async checkPartial(items){
        calls.push('inspect');
        await hold();
        await input.checkPartial(items);
      }}));
    }
    const frame={page:()=>page,isDetached:()=>false,
      evaluate:fn=>{
        if(fn.name==='businessSurface') return ['A'];
        if(String(fn)!=='()=>performance.timeOrigin') return {width:120,height:120,origin:1};
        if(stage==='before-capture' && calls.length===1) stop();
        return stage==='discard' && captured ? 2 : 1;
      }};
    Object.assign(page,{frames:()=>[],mainFrame:()=>frame,url:()=>'https://local.invalid/',isClosed:()=>false,screenshot:()=>png});
    let send,drain=[];
    const late=stage.startsWith('late-');
    const notice=(node,visible)=>({node,visible,text:visible?'Saved':'',channel:2,source:null,
      at_ms:performance.now(),wall_ms:Date.now(),in_dialog:false,change:visible?'added':'hidden'});
    if(stage==='repeat' || late) {
      const {feedbackHandle}=require('./feedback_handle.cjs');
      const clock=()=>performance.now();
      frame.evaluateHandle=async()=>feedbackHandle({started_ms:clock(),baseline:[],mark:clock,
        read:()=>new Promise(resolve=>{send=resolve;}),
        stop(){append('close');send({closed:true,events:drain});return {ended_ms:clock(),limits:[]};}});
      frame.locator=()=>locator;
      page.frames=()=>[frame];
    }
    const actor=require(join(child_skill,'scripts','interactive.cjs'));
    let release,busy=false,closed=0,tries=0,captured;
    const calls=[];
    t.mock.method(actor,'createInteractiveAgent',()=>null);
    t.mock.method(actor,'createInteractiveActor',({beforeDispatch,verifyHit})=>({
      ready(){},async close(){
        tries++;
        if(busy) throw Error('E_MIDSCENE_BUSY');
        if(stage==='close-hang') await new Promise(resolve=>{release=resolve;});
        closed++;
        if(['cleanup-error','before-capture','normal-error'].includes(stage)) throw Error('E_MIDSCENE_CLOSE');
      },
      async act(action){
        await beforeDispatch(action);
        calls.push(action.write);
        if(stage==='action') await hold();
        const start=Date.now();
        if(resumed) await verifyHit(action,{x:1,y:2});
        const ms=Date.now(),at=new Date(ms).toISOString();
        if(resumed) {
          const req={frame:()=>frame,method:()=>'POST',url:()=>page.url(),postData:()=>''};
          page.emit('request',req);
          page.emit('response',{request:()=>req,status:()=>200,json:async()=>({success:true})});
          page.emit('requestfinished',req);
          append('early');
        }
        await new Promise(resolve=>setTimeout(resolve,8));
        if(stage==='repeat' || late) {
          send({events:late?[notice(1,true)]:[notice(1,true),notice(1,false),notice(3,true)]});
          await new Promise(resolve=>setImmediate(resolve));
        }
        const proof={run_id:handoff.run_id,case_id:'C',step_id:'S',sequence:1,action_id:action.id,
          actor:'midscene',tool:'aiTap',started_at:new Date(start).toISOString(),ended_at:at,sdk_version:'1.17.7',
          verified:true,returned:true,execution_ref:digest('tap'),hit:{approved:true,x:1,y:2},
          locate:{start_ms:start,end_ms:start,status:'finished',task_ref:digest('locate')},
          execution:{start_ms:ms,end_ms:ms,status:'finished',task_ref:digest('exec'),operation:'Tap'}};
        const ref='write-A.json';
        emit(join(output,ref),proof);
        return {actor:'midscene',tool:'aiTap',started_at:proof.started_at,ended_at:at,basis:'synthetic',
          receipt:{...proof,ref,sha256:digest(JSON.stringify(proof))}};
      },
      async captureReceipt(){
        calls.push('capture');
        if(stage==='capture') await hold();
        captured=new Date().toISOString();
      },
      async discardReceipt(){
        calls.push('discard');
        if(stage==='discard') await hold();
      },
      async verify(spec){
        const [check]=spec.result_checks;
        calls.push(check.id);
        if(local) return {object_id:'A',verification_actor:'midscene',native_trace:[],
          results:spec.result_checks.map(({id,expected})=>({result_id:id,expected,actual:expected,status:'passed'}))};
        if(['cleanup-error','close-hang'].includes(stage)) stop();
        else if(check.id===stage || ['single','ordinary'].includes(stage)) await hold();
        if (!late && (check.id!== 'notice' || stage!=='title')) throw Error('late result');
        const mismatch=stage==='late-failure' && check.id==='title';
        const actual=mismatch?'Foreign':check.expected;
        const at=new Date().toISOString();
        const native_trace=['aiQuery','aiAssert'].map(tool=>({result_id:check.id,tool,
          started_at:at,ended_at:at,request_id:check.id+tool,task_ref:digest(check.id+tool),execution_ref:digest('exec'+check.id+tool),
          ...(check.id==='notice' && {receipt_frame:{observed_at:captured,image_sha256:digest(png)}}),
          ...(tool==='aiAssert' && {passed:!mismatch})}));
        const [query,assertion]=native_trace;
        const file=check.id+'.json';
        emit(join(output,file),[{step_id:'S',case_id:'C',branch_id:'main',attempt_id:'try',run_id:'local',id:check.id,
          area:check.area,label:check.target,ready:true,controls:1,object_id:'A',verification_actor:'midscene',
          action_receipt_ref:spec.action_receipt_ref,strategy:'explore',value:actual,query,assertion}]);
        return {object_id:'A',verification_actor:'midscene',native_trace,results:[{
          result_id:check.id,expected:check.expected,actual,status:mismatch?'mismatch':'passed',ownership:'label',
          source:check.source,wait:check.wait,assertion,verification_actor:'midscene',
          evidence:{file:relative(handoff.project,join(output,file)),pointer:'/0/value',sha256:digest(fs.readFileSync(join(output,file)))}}]};
      }
    }));
    const locator={page:()=>page,count:()=>1,isVisible:()=>true,innerText:()=>'A'};
    const running=runInteractive({handoff,runner,approvedSha256:handoff.request_sha256,page,subject:()=>'A',
      describeFeedback:process.env.UI_TEST_SAMPLE_FILTER==='absent'?undefined:
        process.env.UI_TEST_SAMPLE_FILTER==='alias'?()=>'Saved':
        process.env.UI_TEST_SAMPLE_FILTER==='replace'?()=>'Filtered':text=>text,afterAction:()=>{calls.push('after');},
      currentPoc:()=>({poc:handoff.scope.poc,surface:'business'}),credentialFree:()=>true,verifyHit:()=>true,
      effectFields:({scope,phase})=>{
        if(phase==='after') append('verify');
        return Object.fromEntries(Object.entries({object:'A',state:true,account:'Operator',identity:'A-2'})
        .map(([id,expected])=>[id,{source:'sample',expected,ref:scope[id],kind:id==='state'?'enabled':'text',
          locator:{...locator,innerText:()=>expected,isEnabled:()=>true}}]));
      },
      validatePage:()=>true,guard:()=>true,matchTraffic:({body})=>!resumed?null:body==='candidate'?{candidate:'save'}:'save',
      readbackProof:()=>assert.fail('stopped before lookup'),
      writeProof:async()=>{
        if (!late) assert.fail('late settlement');
        append('await');
        await new Promise(resolve=>setTimeout(resolve,8));
        const events=[notice(1,false)];
        if(stage==='late-same-ms') events[0].wall_ms=Date.parse(captured);
        else if(stage==='late-unrelated') events.push({...notice(3,true),text:'Sidebar failed',channel:0,source:'sidebar'});
        else if(stage!=='late-hidden' && repeat!=='single') events.push(notice(3,true));
        // A provisional acceptance must also see the last close() drain.
        if(stage==='late-accepted') drain=events;
        else send({events});
        if(repeat==='pending') return {outcome:'pending',actual:'Title A',readonly_steps:['Lookup'],
          expected:{source:'source',type:'notice',published:'today',query_steps:['Lookup'],body_sha256:digest('A')}};
        if(stage==='late-blocked') throw Error('E_INTERACTIVE_PAGE_BLOCKED');
        if(['late-accepted','late-unrelated'].includes(stage))
          return {outcome:'accepted',transition:'title',actual:'Title A'};
        return {outcome:'unknown'};
      },
      read:()=>[{id:'ready',label:'Ready',kind:'text',expected:'A',locator}],
      reviewPage:({image})=>({...image,readable:true,context:'sample'})});
    if(stage==='normal-error') {
      await assert.rejects(running,/E_MIDSCENE_CLOSE/);
      assert.equal(tries,1);
      assert.deepEqual(calls,['save','capture','after','notice']);
      return;
    }
    const end=await running;
    if(late) {
      const row=load(join(output,end.records[0].file));
      if(resumed) {
        const phases=when==='early'?['before','before']:['before','before','after'];
        assert.deepEqual(row.effect_checks?.map(p=>p.phase),phases,JSON.stringify(row));
        assert.equal(row.write.traffic[0].accepted,extra!=='candidate');
        assert.equal(row.signals.traffic.length,extra?2:1);
        assert.equal(row.write.traffic.length,extra==='match'?2:1);
      }
      const hidden=['late-hidden','late-same-ms'].includes(stage) || repeat==='single';
      const conflict=!['late-hidden','late-unrelated'].includes(stage) && repeat!=='single';
      const outcome=stage==='late-unrelated'?'accepted':'unknown';
      assert.deepEqual(calls,['save','capture','after','notice',...(stage==='late-edit'?[]:['title'])]);
      assert.equal(row.write.outcome,outcome);
      assert.equal(load(join(output,'interactive-result-01.json')).outcome,outcome);
      assert.deepEqual(row.signals.feedback[0].events.map(e=>e.visible),hidden?[true,false]:[true,false,true]);
      const stops={'late-accepted':'E_INTERACTIVE_RECEIPT_WINDOW','late-blocked':'E_INTERACTIVE_PAGE_BLOCKED',
        'late-unrelated':null};
      assert.equal(end.stop,extra?'E_INTERACTIVE_EXTRA_WRITE_REQUEST':
        Object.hasOwn(stops,stage)?stops[stage]:'E_INTERACTIVE_WRITE_UNKNOWN');
      assert.equal(row.native_readback.results[0].status,conflict?'unreadable':'passed');
      if(conflict) assert.equal(row.native_readback.receipt_conflict.actual,'Saved');
      if(stage!=='late-edit') assert.equal(row.native_readback.results[1].status,
        stage==='late-failure'?'mismatch':'passed');
      if(stage==='late-unrelated') assert.ok(row.findings.some(f=>f.event_index===2 && f.status==='pending'));
      return;
    }
    if(stage==='repeat') {
      assert.equal(end.stop,'E_INTERACTIVE_RECEIPT_WINDOW',JSON.stringify(calls));
      assert.deepEqual(calls,['save']);
      const row=load(join(output,end.records[0].file));
      assert.equal(row.write.outcome,'unknown');
      assert.equal(row.native_readback,undefined);
      assert.deepEqual(row.signals.feedback[0].events.map(item=>item.visible),[true,false,true]);
      assert.equal(load(join(output,'interactive-result-01.json')).outcome,'unknown');
      return;
    }
    assert.equal(end.stop,'E_INTERACTIVE_PAGE_BLOCKED',JSON.stringify(calls));
    const index=join(output,'interactive-end.json');
    assert.deepEqual(load(index),end);
    const error=['cleanup-error','before-capture'].includes(stage)?'E_MIDSCENE_CLOSE':
      stage==='close-hang'?'E_MIDSCENE_CLOSE_TIMEOUT':'E_MIDSCENE_BUSY';
    assert.equal(end.actor_cleanup,error);
    assert.equal(end.records.length,1);
    const file=join(output,end.records[0].file);
    assert.equal(digest(fs.readFileSync(file)),end.records[0].sha256);
    assert.equal(load(join(output,'interactive-result-01.json')).outcome,'unknown');
    assert.equal(load(file).write.outcome,'unknown');
    const results=load(file).native_readback?.results;
    if(['notice','title','cleanup-error','close-hang'].includes(stage))
      assert.deepEqual(results.map(r=>r.status),stage==='title'?['passed','unreadable']:['unreadable','not-run']);
    if(['single','ordinary'].includes(stage)) assert.deepEqual(results.map(r=>r.status),['unreadable']);
    if(local) {
      const row=load(file),ids=stage==='local-group'?['notice','title']:['notice'];
      assert.deepEqual(row.checks.filter(c=>c.phase==='after').map(c=>c.id),ids);
      assert.deepEqual(results.map(r=>r.status),ids.map(()=>'unreadable'));
      assert.ok(results.every(r=>!('actual' in r) && !('evidence' in r)));
      assert.deepEqual(row.native_readback.native_trace,[]);
    }
    if(stage==='title')assert.equal(join(handoff.project,results[0].evidence.file),join(output,'notice.json'));
    await new Promise(resolve=>setImmediate(resolve));
    assert.equal(tries,1);
    release?.();
    await new Promise(resolve=>setTimeout(resolve,25));
    assert.equal(closed,1);
    assert.equal(tries,error==='E_MIDSCENE_BUSY'?2:1);
    const expected={
      action:['save'],'before-capture':['save'],capture:['save','capture'],
      discard:['save','capture','discard'],ordinary:['save','after','notice'],
      'local-single':['save','capture','after','notice','inspect'],
      'local-ordinary':['save','after','notice','inspect'],
      'local-group':['save','after','notice','inspect'],
      title:['save','capture','after','notice','title']
    };
    assert.equal(load(join(output,'interactive-result-01.json')).outcome,'unknown');
    assert.deepEqual(calls,expected[stage]??['save','capture','after','notice']);
    assert.deepEqual(load(index),end);
    assert.equal(digest(fs.readFileSync(file)),end.records[0].sha256);
  });
}

// The SDK can finish before the host has cleared the readings for publication.
for(const route of ['single','ordinary','group']) for(const outcome of ['accepted','denied','interrupted','partial']) {
  test('native check publication: '+route+'/'+outcome,async()=>{
    const {readNative}=require('../scripts/interactive_native.cjs');
    const controller=new AbortController(),{signal}=controller;
    const checks=route==='group'?['notice','title']:['notice'];
    const step={checks,result_checks:checks.map(id=>({id,expected:id,
      ...(route==='single'?{wait:'receipt',source:'midscene-receipt'}:{wait:'direct'})}))};
    const row={checks:[{phase:'before'}],actions:[{dispatched:true,evidence:{receipt:{ref:'write.json'}}}]};
    const proof={verification_actor:'midscene',object_id:'A',native_trace:[{result_id:'notice'}],
      results:checks.map(result_id=>({result_id,status:'passed',expected:result_id,actual:result_id}))};
    let calls=0,inspections=0,snapshot;
    const actor={async verify(){
      calls++;
      if(outcome==='partial') throw Object.assign(Error('stopped'),{nativeProof:proof});
      return proof;
    }};
    const run=readNative({actor,step,row,signal,subject:()=>'A',checkPermission(){},
      async checkPartial(items){
        inspections++;
        assert.deepEqual(items.map(item=>item.actual),checks);
        if(outcome==='denied') throw Error('denied');
        if(outcome==='accepted') return;
        controller.abort(Error('blocked'));
        snapshot=structuredClone(row);
        await new Promise(resolve=>setImmediate(resolve));
      }});
    if(outcome==='accepted') {
      assert.deepEqual((await run).map(item=>item.actual),checks);
      assert.deepEqual(row.native_readback.results,proof.results);
      assert.deepEqual(row.checks.slice(1).map(item=>item.actual),checks);
    } else if(outcome==='denied') {
      await assert.rejects(run,/denied/);
      assert.equal(row.native_readback,undefined);
      assert.equal(row.checks.length,1);
    } else {
      await assert.rejects(run,/blocked/);
      assert.deepEqual(row,snapshot);
      assert.deepEqual(row.checks.slice(1).map(item=>item.id),checks);
      assert.ok(row.checks.slice(1).every(item=>item.actual===null && !item.passed));
      assert.deepEqual(row.native_readback.native_trace,[]);
      assert.deepEqual(row.native_readback.results.map(item=>item.status),checks.map(()=>'unreadable'));
      assert.ok(row.native_readback.results.every(item=>!('actual' in item) && !('evidence' in item)));
    }
    assert.equal(calls,1);
    assert.equal(inspections,1);
    assert.equal(require('node:events').getEventListeners(signal,'abort').length,0);
    const settled=structuredClone(row);
    controller.abort();
    assert.deepEqual(row,settled);
  });
}

// Hold the real host boundary, not readNative. Rejecting a delayed check must
// neither expose an unapproved value nor rewrite the sealed stop.
for(const stage of ['chrome-read','chrome-write']) for(const boundary of ['clean','validate'])
for(const event of ['close','dialog','normal']) {
  test('Chrome publication: '+stage+'/'+boundary+'/'+event,async t=>{
    const handoff=fixture(stage),{output,runner,child_skill}=handoff;
    const write=stage==='chrome-write',pageId=13,url='https://local.invalid/';
    const page=new EventEmitter(),frame={page:()=>page,evaluate:()=>({width:120,height:120,origin:1})};
    const session={send:()=>({targetInfo:{type:'page',targetId:'A',url}}),detach(){}};
    Object.assign(page,{frames:()=>[],mainFrame:()=>frame,url:()=>url,isClosed:()=>false,screenshot:()=>png,
      context:()=>({newCDPSession:()=>session}),evaluate:()=>({url,timeOrigin:1})});
    const calls=[];
    let inspected=false,release;
    async function checkpoint(point) {
      if(point!==boundary || !inspected || release) return true;
      calls.push(point);
      if(event==='normal') { release=()=>{}; return true; }
      page.emit(event,{type:()=>'alert'});
      await new Promise(resolve=>{release=resolve;});
      if(event==='dialog') throw Error('late rejection');
      return true;
    }
    const actor=require(join(child_skill,'scripts','interactive.cjs'));
    t.mock.method(actor,'createInteractiveActor',({beforeDispatch})=>({
      ready(){},async close(){},
      async act(action){
        await beforeDispatch(action);
        calls.push(action.write);
        const at=new Date().toISOString();
        const receipt=(tool,ref)=>{
          const data={ref,tool,pageId,run_id:handoff.run_id,outcome:'dispatched',started_at:at,ended_at:at};
          emit(join(output,ref),data);
          return data;
        };
        const selection=receipt('take_snapshot','selection.json');
        const snapshot=receipt('take_snapshot','snapshot.json');
        const proof=receipt('click','write.json');
        return {actor:'chrome-devtools-mcp',tool:'click',pageId,uid:'1_2',basis:'synthetic',
          selection_ref:selection.ref,snapshot_ref:snapshot.ref,started_at:at,ended_at:at,receipt:proof};
      },
      async verify(){
        calls.push('verify');
        inspected=true;
        const native_trace={native_version:2,pageId,tool:'take_snapshot',snapshot_sha256:digest('snapshot'),
          action_receipt_ref:'proof.json',execution_ref:'proof.json',unverified:'not for publication'};
        return {object_id:'A',verification_actor:'codex',native_trace,
          results:[{result_id:'title',expected:'A',actual:'A',status:'passed'}]};
      }
    }));
    const locator={page:()=>page,count:()=>1,isVisible:()=>true,innerText:()=>'A'};
    const end=await runInteractive({handoff,runner,approvedSha256:handoff.request_sha256,page,pageId,
      subject:()=>'A',guard:()=>true,matchTraffic:()=>null,writeProof:()=>{calls.push('proof');return {};},
      currentPoc:()=>({poc:handoff.scope.poc,surface:'business'}),
      validatePage:()=>checkpoint('validate'),credentialFree:()=>checkpoint('clean'),
      read:()=>[{id:'ready',label:'Ready',kind:'text',expected:'A',locator}],
      reviewPage:({image})=>({...image,readable:true,context:'sample'})});
    const file=join(output,end.records[0].file),row=load(file);
    const normal=event==='normal';
    assert.deepEqual(calls,[...(write?['save']:[]),'verify',boundary,...(write && normal?['proof']:[])],JSON.stringify(end));
    assert.equal(end.stop,normal?(write?'E_INTERACTIVE_WRITE_UNKNOWN':null):'E_INTERACTIVE_PAGE_BLOCKED');
    if(write) {
      assert.equal(row.write.outcome,'unknown');
      assert.equal(load(join(output,'interactive-result-01.json')).outcome,'unknown');
    }
    const after=row.checks.filter(c=>c.phase==='after');
    assert.equal(after.length,normal || !write?1:0);
    if(normal) assert.equal(row.native_readback.results[0].status,'passed');
    else if(write) assert.equal(row.native_readback,undefined);
    else {
      assert.equal(after[0].actual,null);
      assert.equal(after[0].passed,false);
      assert.equal(row.native_readback.results[0].status,'unreadable');
      assert.ok(!('actual' in row.native_readback.results[0]));
      assert.ok(!('unverified' in row.native_readback.native_trace));
    }
    release();
    await new Promise(resolve=>setImmediate(resolve));
    assert.deepEqual(load(join(output,'interactive-end.json')),end);
    assert.equal(digest(fs.readFileSync(file)),end.records[0].sha256);
  });
}

test('Chrome interactive read_hint stops before page access or write',async t=>{
  const handoff=fixture('chrome-hint');
  t.after(()=>fs.rmSync(handoff.project,{recursive:true,force:true}));
  let calls=0;
  await assert.rejects(runInteractive({handoff,runner:handoff.runner,approvedSha256:handoff.request_sha256,
    validatePage(){calls++;}}),/read_hint/);
  assert.equal(calls,0);
  assert.equal(fs.existsSync(join(handoff.output,'interactive-start.json')),false);
});

for (const chrome of [true,false]) for (const mode of ['enough','outside','beforeVerifyRevoke','afterRevoke','changed-subject','duringCapture','fractional','autosave',
  'query-tail','query-tail-replay','query-tail-forged','query-tail-missing','query-sent','query-wrong','query-ok','query-double','query-missing','query-unknown','query-revoke','old-plan','old-selection','revoked-plan','read-state','unsafe',
  'disclosure','exhausted','revoked','changed','before','approved','after','denied','review','lost','unknown','selected','stale']) {
  test('limited read in normal workflow: '+(chrome?'Chrome':'Midscene')+'/'+mode,async t=>{
    const handoff=fixture(chrome?'chrome-read':'midscene-read',mode),{output,runner,child_skill}=handoff;
    if (!['autosave','stale','query-sent','outside'].includes(mode)) t.after(()=>fs.rmSync(handoff.project,{recursive:true,force:true}));
    const pageId=13,url='https://local.invalid/';
    const page=new EventEmitter(),frame={page:()=>page,evaluate:()=>({width:120,height:120,origin:1})};
    const session={send:()=>({targetInfo:{type:'page',targetId:'A',url}}),detach(){}};
    let visible=false,account='operator',live=true;
    const calls=[],images=[],dispatches=[];
    const query=mode.startsWith('query-');
    // A nearest-edge integral scroll leaves the bottom at 850.3125 in an 850px viewport.
    const scroll=script=>{
      if(mode!=='fractional') {visible=true;return geometry();}
      let top=1641.578125;
      const node={id:'title',isConnected:true,getBoundingClientRect:()=>({
        top,left:240,width:800,height:152.734375,right:1040,bottom:top+152.734375})};
      const result=require('node:vm').runInNewContext(script,{
        document:{querySelectorAll:()=>[node]},performance:{timeOrigin:1},innerHeight:850,innerWidth:1280,
        getComputedStyle:()=>({visibility:'visible'}),Element:{prototype:{scrollIntoView({block}){
          assert.equal(this,node);
          top-=block==='center'?1293:944;
        }}}
      });
      visible=result.visible;
      return JSON.parse(JSON.stringify(result));
    };
    const geometry=()=>mode==='fractional'?
      {timeOrigin:1,visible,top:visible?348.578125:1641.578125,left:240,width:800,height:152.734375}:
      {timeOrigin:1,visible,top:visible?10:900,left:10,width:50,height:22};
    Object.assign(page,{frames:()=>[],mainFrame:()=>frame,url:()=>url,isClosed:()=>false,screenshot:()=>{
        images.push('capture');
        if(mode==='duringCapture')live=false;
        return png;
      },
      context:()=>({newCDPSession:()=>session}),evaluate:async(fn,arg)=>{
        if(!arg) return {url,timeOrigin:1};
        if(mode==='changed')account='other';
        if(mode==='stale' && visible)return {...geometry(),timeOrigin:2};
        return geometry();
      }});
    const actor=require(join(child_skill,'scripts','interactive.cjs'));
    if(!chrome)t.mock.method(actor,'createInteractiveAgent',()=>({interface:{
      underlyingPage:page,async evaluateJavaScript(script){assert.match(script,/scrollIntoView/);calls.push('midscene');return scroll(script);}}}));
    t.mock.method(actor,'createInteractiveActor',({beforeVerify,beforeDispatch})=>({
      ready(){},async close(){},
      async act(action){
        await beforeDispatch(action);
        dispatches.push(action.id);
        return {receipt:{ref:action.id},ended_at:new Date().toISOString()};
      },
      async verify(spec){
        if(mode==='query-sent') {
          assert.equal(spec.operation,'read');
          assert.equal(spec.action_receipt_ref,null);
          assert.equal(spec.object_id,'A');
        }
        if(mode==='beforeVerifyRevoke')live=false;
        if(mode==='changed-subject')account='other';
        assert.equal(await beforeVerify(spec),true);
        if(mode==='afterRevoke')live=false;
        calls.push('native');
        const native_trace=chrome?{native_version:2,pageId,tool:'take_snapshot',snapshot_sha256:digest('snapshot'),
          action_receipt_ref:'proof.json',execution_ref:'proof.json'}:[{result_id:'title',tool:'aiQuery'}];
        const verification_actor=chrome?'codex':'midscene';
        const assertion={tool:chrome?'take_snapshot':'aiAssert',execution_ref:'proof.json',passed:true};
        const fact={step_id:'S',case_id:'C',branch_id:'main',attempt_id:'try',run_id:'local',object_id:'A',
          verification_actor,strategy:chrome?'explore-chrome':'explore',id:'title',area:'List',label:'Title',
          ready:true,controls:1,value:'A',assertion};
        const raw=JSON.stringify([fact]);
        fs.writeFileSync(join(handoff.project,'fact.json'),raw);
        return {object_id:'A',verification_actor,native_trace,
          results:[{result_id:'title',expected:'A',actual:'A',status:'passed',wait:'direct',assertion,
            verification_actor,ownership:'label',evidence:{file:'fact.json',pointer:'/0/value',sha256:digest(raw)}}]};
      }
    }));
    let checks=0;
    const run=runInteractive({handoff,runner,approvedSha256:handoff.request_sha256,page,pageId,
      subject:()=>'A',guard:()=>true,matchTraffic:()=>null,currentPoc:()=>({poc:handoff.scope.poc,surface:'business'}),
      validatePage:()=>true,credentialFree:()=>true,
      dispatchState:({action_id})=>({ref:'original-'+action_id,allowed:!(++checks>1 && mode==='query-revoke'),
        non_trigger:action_id==='find.next',
        result_action:mode==='query-tail-missing'?undefined:{id:'find.next',kind:'click',optional:true,
          intent:mode==='query-tail-forged'?'Submit search':'Next page'},
        object_ref:mode==='query-wrong'?'B':'A',
        outcome:['query-sent','query-wrong','query-tail-replay'].includes(mode)?'dispatched':mode==='query-unknown'?'unknown':'not-dispatched'}),
      inspectLimitedRead:()=>mode==='enough'||mode.startsWith('old-')||mode==='revoked-plan'||query && mode!=='query-sent'?null:{element_id:'title',observation_ref:'first',missing:true,
        natural_insufficient:true,first_preserved:true,transient_preserved:mode!=='lost',read_only:mode!=='unknown',
        changes_read_state:mode==='read-state',autosave:mode==='autosave',expands_disclosure:mode==='disclosure',
        safe_arrival:mode!=='unsafe'},
      permitLimitedRead:input=>live && mode!=='revoked' && mode!=='revoked-plan' && input.account===account,
      async call(tool,input){
        assert.equal(tool,'evaluate_script');
        assert.match(input.function,/scrollIntoView/);
        calls.push('mcp');
        return {ref:'scroll-1.json',pageId,text:JSON.stringify(scroll('('+input.function+')()'))};
      },
      reviewPage:({image})=>{images.push('review');return {...image,readable:true,context:'sample'};}});
    if(['before','denied','review','old-plan','old-selection','revoked-plan'].includes(mode) || mode==='after' && chrome) {
      await assert.rejects(run,/E_INTERACTIVE_LIMITED_READ/);
      assert.equal(fs.existsSync(join(output,'interactive-start.json')),false);
      assert.deepEqual([...calls,...images],[]);
      return;
    }
    const end=await run;
    const row=load(join(output,end.records[0].file));
    const allowed=['outside','approved','selected','fractional'].includes(mode) || mode==='after' && !chrome;
    assert.equal(end.records.length,1);
    if(query) {
      const expected=mode==='query-tail'?['find.query','find.next']:mode==='query-ok'?['combined']:mode==='query-double'?['title','source']:[];
      assert.deepEqual(dispatches,expected);
      if(mode==='query-revoke')assert.deepEqual(images,[]);
      if(mode==='query-sent') {
        assert.equal(row.actions.length,0);
        assert.equal(row.prior_queries[0].ref,'original-combined');
        assert.equal(row.limited_reads,undefined);
      }
      if(expected.length || mode==='query-sent') {
        assert.equal(end.stop,null);
        assert.deepEqual(calls,['native']);
      } else {
        assert.ok(end.stop);
        assert.deepEqual(calls,[]);
      }
      return;
    }
    assert.equal(row.actions.length,0);
    if(['beforeVerifyRevoke','afterRevoke','changed-subject','duringCapture'].includes(mode)) {
      assert.deepEqual(images,mode==='duringCapture'?['capture']:[]);
      assert.equal(end.stop,'E_INTERACTIVE_LIMITED_READ');
      assert.ok(row.images.some(item=>item.missing_reason));
    } else if(mode==='enough') {
      assert.deepEqual(calls,['native']);
      assert.equal(row.limited_reads,undefined);
    } else if(allowed) {
      assert.deepEqual(calls,[chrome?'mcp':'midscene','native'],JSON.stringify(end));
      assert.equal(end.stop,null);
      assert.equal(row.limited_reads.length,1);
      assert.equal(row.limited_reads[0].result_id,'title');
      assert.equal(row.limited_reads[0].outcome,'restored');
      assert.equal(row.native_readback.results[0].actual,'A');
    } else if(mode==='stale') {
      assert.deepEqual(calls,[chrome?'mcp':'midscene']);
      assert.equal(row.limited_reads[0].outcome,'attempted');
    } else {
      assert.deepEqual(calls,[]);
      assert.equal(row.limited_reads[0].outcome,'denied');
    }
  });
}
