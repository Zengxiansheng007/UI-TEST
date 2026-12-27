'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const {EventEmitter}=require('node:events');
const {observeTraffic}=require('../scripts/interactive_monitor.cjs');
const {durableReadback}=require('../scripts/durable_readback.cjs');

for (const order of [['save','candidate'],['candidate','save']]) {
  test('a plain response cannot clear an overlapping candidate: '+order.join('/'), async()=>{
    const page=new EventEmitter();
    const tap=observeTraffic(page,({body})=>body==='save'?'save':{candidate:'save'});
    tap.open('write');
    tap.start('save');
    for(const name of order) {
      const request={method:()=> 'POST',frame:()=>({page:()=>page}),postData:()=>name,url:()=> 'local'};
      page.emit('request',request);
      page.emit('response',{request:()=>request,status:()=>200,json:async()=>({accepted:true})});
      page.emit('requestfinished',request);
    }
    await tap.flush();
    const [row]=tap.writes('save');
    assert.equal(row.receipt_state,'ambiguous');
    assert.notEqual(row.accepted,true);
    tap.stop();
  });
}

for(const actor of ['midscene','codex']) for(const late of ['rejected','conflict','missing','timeout']){
  test(actor+' drains a deletion response during asynchronous proof and progress: '+late,async()=>{
    const stage=actor==='midscene'?'midscene':'explore-chrome';
    const page=new EventEmitter();
    const blocked=['rejected','conflict'].includes(late);
    const tap=observeTraffic(page,()=>({write:'remove',decideReceipt:raw=>raw}),
      (...args)=>gate.permitsPending(...args));
    const start=Date.now()-1000;
    const at=ms=>new Date(start+ms).toISOString();
    const action={id:'confirm',write:'remove',disposition:'dispatched',dispatched:true,
      evidence:{started_at:at(0),ended_at:at(500),receipt:{ref:'click'}}};
    const peers=[{title:'New',ids:[],rows:[]}];
    const readonly_steps=['verify'];
    const deletion={operation_ref:'click',object_id:'4',title:'New',peers,
      submit_ms:start,notice_ms:start+90,network:'unattributed',message:'删除成功'};
    const expected={source:'Local',type:'Post',published:'10',query_steps:readonly_steps,deletion};
    const query={...peers[0],step_id:'verify',complete:true,lookup:{actor,operation_ref:'search',
      completed_at:at(1600),result:'success',filters:{title:'New',published:['',''],source:'',effective:['','']},
      total:0,page_size:10,pages:[{number:1,ids:[]}]}};
    tap.open('commit');
    tap.start('remove');
    const request={frame:()=>({page:()=>page}),method:()=> 'POST',url:()=> 'local',postData:()=>null};
    page.emit('request',request);
    const [original]=tap.end();
    const source={stage,run_id:'r',sequence:1,step_id:'commit',object_ref:'New',binding:{pageId:3},
      actions:[action],checks:[{passed:true,phase:'after',actor,at:at(210),actual:'删除成功'}],
      native_readback:{verification_actor:actor,action_receipt_ref:'click'},
      effect_checks:[{verified:true,phase:'before',action:'confirm',fields:{object:{actual:'New'},identity:{actual:'4'}}}],
      write:{id:'remove',traffic:[original]},signals:{ended_at:new Date().toISOString(),traffic:[original]}};
    const host={
      subject:()=> 'New',
      async readbackProof(){
        await new Promise(resolve=>setImmediate(resolve));
        if(late!=='timeout') page.emit('response',{request:()=>request,status:()=>200,
          text:()=>new Promise(resolve=>setImmediate(()=>resolve(late)))});
        return {outcome:'accepted',basis:'durable_readback',actual:'absent',object_id:'4',
          evidence:{run_id:'r',id:'remove',operation_ref:'click',object_id:'4',readonly_steps,queries:[query]}};
      },
      async progress(){
        await Promise.resolve();
        request.failure=()=>({errorText:'net::ERR_TIMED_OUT'});
        page.emit(late==='timeout'?'requestfailed':'requestfinished',request);
      }
    };
    const gate=durableReadback({serial_batch:true,order:['commit','verify']},
      {write_targets:{remove:{effect:'delete',object:'obj'}}},host,()=>({file:'proof'}));
    if(actor==='codex'){
      source.native_readback.native_trace={native_version:2,tool:'take_snapshot',pageId:3,
        execution_ref:'after',action_receipt_ref:'click',snapshot_sha256:'a'.repeat(64),
        before_ref:'prior',host:{source:'chrome-devtools-mcp',version:'fixture'}};
    }
    gate.begin(source,{actions:[action],readonly_steps},{actual:'submitted',expected,object_id:'4',readonly_steps},
      action,[original]);
    gate.anchor(source);
    gate.seal(source,{file:'raw'});
    tap.open('verify');
    assert.equal(tap.safe(true),true);
    const snapshot=tap.end();
    const row={stage,step_id:'verify',started_at:at(1400),native_readback:{verification_actor:actor},
      checks:[{phase:'after',passed:true,actor,actual:'New',expected:'New',at:at(1700)}],
      object_ref:'New',binding:source.binding,actions:[{disposition:'dispatched',dispatched:true,
        evidence:{receipt:{ref:'search'},started_at:at(1500),ended_at:at(1550)}}]};
    await gate.observe(row);
    await host.progress();
    const events=await tap.checkpoint(late!=='conflict');
    assert.equal(events.length,1);
    assert.equal(events[0].source_step_id,'commit');
    assert.equal(events[0].request_index,1);
    if(late==='timeout') assert.equal(events[0].transport_timeout,true);
    else assert.equal(events[0].receipt_state,late);
    assert.equal(tap.blocks(events[0]),blocked);
    if(!blocked) gate.seal(row,{file:'verify'});
    assert.equal(gate.permitsPending('commit',1,'verify'),blocked);
    assert.equal(tap.safe(),false);
    assert.equal(page.listenerCount('response'),0);
    assert.equal(original.transport,'pending');
    assert.deepEqual(snapshot,[]);
  });
}

for(const verdict of ['timeout','missing','rejected','conflict']){
  test('between deletion and its first lookup, defer only inconclusive transport: '+verdict,async()=>{
    const page=new EventEmitter();
    const tap=observeTraffic(page,()=>({write:'remove',decideReceipt:raw=>raw}),
      (source,index,step)=>source==='commit' && index===1 && step==='verify');
    tap.open('commit');
    tap.start('remove');
    const req={frame:()=>({page:()=>page}),method:()=> 'POST',url:()=> 'local',postData:()=>null,
      failure:()=>({errorText:'net::ERR_TIMED_OUT'})};
    page.emit('request',req);
    const sealed=await tap.snapshot();
    if(verdict==='timeout') page.emit('requestfailed',req);
    else {
      page.emit('response',{request:()=>req,status:()=>200,text:async()=>verdict});
      page.emit('requestfinished',req);
    }
    const tail=await tap.checkpoint(false);
    const blocked=['rejected','conflict'].includes(verdict);
    assert.equal(Boolean(tail?.some(tap.blocks)),blocked);
    assert.equal(sealed.requests[0].transport,'pending');
    assert.equal(tap.safe(true),false);
    tap.open('verify');
    assert.equal(tap.safe(true),!blocked);
    assert.equal(tap.safe(),false);
    tap.stop();
  });
}

for(const phase of ['write','before-lookup','lookup','tail']) for(const bodyFirst of [true,false]){
  test('deletion after response headers: '+phase+' / '+(bodyFirst?'body first':'failure first'),async()=>{
    for(const body of ['unreadable','missing','rejected','conflict','invalid','malformed','network-error','http-error']){
      const page=new EventEmitter();
      const tap=observeTraffic(page,()=>({write:'remove',decideReceipt:value=>{
        if(value==='malformed') throw Error('classification error');
        return value;
      }}),(source,index,step)=>source==='commit' && index===1 && step==='verify');
      tap.open('commit');
      tap.start('remove');
      const req={frame:()=>({page:()=>page}),method:()=> 'POST',url:()=> 'local',postData:()=>null,
        failure:()=>({errorText:body==='network-error'?'net::ERR_FAILED':'net::ERR_TIMED_OUT'})};
      page.emit('request',req);
      const original=phase==='write'?null:(await tap.snapshot()).requests[0];
      if(phase==='lookup' || phase==='tail') tap.open('verify');
      if(phase==='tail') await tap.snapshot();
      let settle;
      page.emit('response',{request:()=>req,status:()=>body==='http-error'?409:200,
        text:()=>new Promise((resolve,reject)=>{
          settle=()=>['unreadable','network-error','http-error'].includes(body)?reject(Error('read failed')):resolve(body);
        })});
      if(bodyFirst){settle();await tap.flush();}
      page.emit('requestfailed',req);
      if(!bodyFirst) setImmediate(settle);
      const allow=['unreadable','missing'].includes(body);
      let event;
      if(phase==='write') {
        [event]=(await tap.snapshot()).requests;
      } else {
        const terminal=phase==='tail';
        const tail=await tap.checkpoint(terminal);
        if(phase==='before-lookup'){
          assert.equal(tap.safe(true),false);
          tap.open('verify');
        }
        [event]=tap.late();
        assert.equal(Boolean(tail?.some(tap.blocks)),!allow,body);
        assert.equal(tap.safe(true),allow,body);
        assert.equal(tap.safe(false),false);
        assert.equal(original.transport,'pending');
      }
      assert.equal(event.transport,'failed');
      assert.equal(event.transport_timeout===true,body!=='network-error',body);
      assert.equal(event.receipt_state,allow || body==='http-error'?'missing':
        ['malformed','network-error'].includes(body)?'invalid':body,body);
      assert.notEqual(event.accepted,true);
      tap.stop();
    }
  });
}

for(const seal of ['snapshot','checkpoint']){
  test(seal+' rechecks responses queued between an empty flush and its continuation',async()=>{
    const page=new EventEmitter();
    const tap=observeTraffic(page,()=>({write:'remove',decideReceipt:value=>value}));
    tap.open('commit');
    tap.start('remove');
    const req={frame:()=>({page:()=>page}),method:()=> 'POST',url:()=> 'local',postData:()=>null};
    page.emit('request',req);
    await tap.snapshot();
    queueMicrotask(()=>page.emit('response',{request:()=>req,status:()=>200,text:async()=>'rejected'}));
    const events=seal==='snapshot'?(await tap.snapshot()).late_responses:await tap.checkpoint(false);
    assert.equal(events[0].receipt_state,'rejected');
    tap.stop();
  });
}

test('window snapshot waits for classifications enqueued while an earlier body settles',async()=>{
  const page=new EventEmitter();
  const tap=observeTraffic(page,()=>({write:'remove',decideReceipt:raw=>raw}));
  tap.open('commit');
  tap.start('remove');
  const first={frame:()=>({page:()=>page}),method:()=> 'POST',url:()=> 'local',postData:()=>null};
  const second={...first};
  for(const req of [first,second]) page.emit('request',req);
  tap.end();
  tap.open('verify');
  let finish;
  page.emit('response',{request:()=>first,status:()=>200,text:()=>new Promise(done=>{finish=done;})});
  const pending=tap.flush();
  page.emit('response',{request:()=>second,status:()=>200,text:()=>new Promise(done=>setImmediate(()=>done('conflict')))});
  finish('missing');
  await pending;
  assert.equal(tap.late()[1].receipt_state,'conflict');
  tap.stop();
});

test('only the approved title permits the read-only suffix after a missed native notice',()=>{
  for (const mode of ['gap','wrong-title','wrong-notice','matched-rollback','old','precondition']) {
    const gate=durableReadback({serial_batch:true,order:['A','F']},
      {write_targets:{save:{effect:'create',object:'generated.A'}}},
      {subject:()=> 'Title',readbackProof:()=>{}});
    const action={id:'submit',write:'save',disposition:'dispatched',dispatched:true,evidence:{receipt:{ref:'call'}}};
    const source={sequence:1,object_ref:'Title',native_readback:{verification_actor:'midscene'},
      checks:[{phase:'before',passed:mode!=='precondition'},
        {id:'notice',phase:'after',actual:mode==='wrong-notice'?'Refused':mode==='matched-rollback'?'Saved, rolled back':null,
          passed:mode==='matched-rollback'},
        {id:'title',phase:'after',actual:mode==='wrong-title'?'Other':'Title',passed:true}],
      effect_checks:[{verified:true,phase:'before',action:'submit',fields:{object:{actual:'Title'}}}]};
    const step={actions:[action],readonly_steps:['F'],required_for_next:['title'],
      result_checks:[{id:'notice',source:'midscene-receipt',wait:'receipt'},{id:'title',wait:'direct'}]};
    if(mode==='old') delete step.result_checks;
    const begin=()=>gate.begin(source,step,{actual:'Title',readonly_steps:['F'],
      expected:{query_steps:['F'],type:'Post',source:'Local',published:'10',body_sha256:'1'.repeat(64)}},action,[]);
    if(mode!=='gap'){assert.throws(begin,/READBACK/);continue;}
    begin();
    gate.seal(source,{file:'source',sha256:'1'.repeat(64)});
    gate.before({step_id:'F',actions:[]});
    assert.throws(()=>gate.before({step_id:'F',actions:[{write:'again'}]}),/READBACK/);
  }
});

test('wrong declared or live subject cannot start the suffix',()=>{
  let subject='Title';
  const gate=durableReadback({serial_batch:true,order:['A','F']},
    {write_targets:{save:{effect:'create',object:'generated.A'}}},
    {subject:()=>subject,readbackProof:()=>{}});
  const action={id:'submit',write:'save',disposition:'dispatched',dispatched:true,evidence:{receipt:{ref:'call'}}};
  gate.begin({sequence:1,object_ref:'Title',checks:[{passed:true,phase:'after',actual:'Title'}],
      effect_checks:[{verified:true,phase:'before',action:'submit',fields:{object:{actual:'Title'}}}]},
    {actions:[action],readonly_steps:['F']},{actual:'Title',readonly_steps:['F'],
      expected:{query_steps:['F'],type:'Post',source:'Local',published:'10',body_sha256:'1'.repeat(64)}},action,[]);
  gate.seal({}, {file:'source',sha256:'1'.repeat(64)});
  const step={step_id:'F',actions:[],permission:{effect:'read',object:'generated.B'}};
  assert.throws(()=>gate.before(step),/READBACK/);
  step.permission.object='generated.A';
  gate.before(step);
  subject='Other';
  assert.throws(()=>gate.before(step),/READBACK/);
});

for (const fault of ['ok','wrong-body','stale-id','still-present','wrong-operation','partial','different-page']) {
  test('independent original before enabling the next effect: '+fault,async()=>{
    const remove=fault==='still-present';
    const fields={source:'Local',type:'Post',published:'10'}, operation='write-1';
    const expected={...fields,query_steps:['read','read'],form_step:'read',body_sha256:'a'.repeat(64)};
    const current={step_id:'read',title:'New',complete:true,ids:['025'],rows:[{title:'New',...fields}]};
    const prior={step_id:'read',title:'Old',complete:true,ids:[],rows:[]};
    const facts={run_id:'run',id:operation,operation_ref:'tool',object_id:'025',readonly_steps:['read'],
      queries:[current,prior],form:{step_id:'read',title:'New',body_sha256:expected.body_sha256,source:'Local',type:'Post'},
      unused:'must not be stored'};
    if (fault==='wrong-body') facts.form.body_sha256='b'.repeat(64);
    if (fault==='stale-id') current.ids=['026'];
    if (fault==='wrong-operation') facts.operation_ref='other';
    if (fault==='partial') current.complete=false;
    let saved;
    const gate=durableReadback({serial_batch:true,order:['write','read']},
      {write_targets:{[operation]:{object:'obj',effect:remove?'delete':'edit'}}},
      {subject:()=> 'Old',readbackProof:()=>({outcome:'accepted',actual:'State',basis:'durable_readback',
        object_id:'025',evidence:facts})},
      data=>{saved=data;return {file:'fact',sha256:'b'.repeat(64)};});
    const action={id:'click',write:operation,disposition:'dispatched',dispatched:true,evidence:{receipt:{ref:'tool'}}};
    const traffic=[{write:operation,transport:'finished',http_status:200,accepted:true}];
    const check={phase:'after',passed:true,actual:'New',expected:'New',actor:'playwright'};
    const source={step_id:'write',sequence:1,object_ref:'Old',binding:{pageId:1},run_id:'run',checks:[check],actions:[action],
      effect_checks:[{phase:'before',verified:true,action:'click',fields:{object:{actual:'New'}}}],
      write:{id:operation,traffic}};
    if(remove) {
      action.evidence.started_at='2026-01-01T00:00:00.000Z';
      action.evidence.ended_at='2026-01-01T00:00:00.500Z';
      expected.deletion={title:'New',object_id:'025',operation_ref:'tool',message:'删除成功',network:'accepted',
        submit_ms:Date.parse(action.evidence.started_at),notice_ms:Date.parse(action.evidence.ended_at),
        peers:['Old','New'].map(title=>({title,ids:[],rows:[]}))};
    }
    gate.begin(source,{actions:[action],readonly_steps:['read']},{expected,readonly_steps:['read'],actual:'New',
      object_id:'025'},action,traffic);
    gate.seal(source,{file:'source',sha256:'a'.repeat(64)});
    const read={step_id:'read',object_ref:'Old',binding:{pageId:fault==='different-page'?2:1},actions:[],checks:[check]};
    if (fault!=='ok') {
      await assert.rejects(gate.observe(read),/READBACK/);
      assert.equal(saved,undefined);
      return;
    }
    await gate.observe(read);
    assert.equal(saved.operation_ref,'tool');
    assert.equal('unused' in saved,false);
    gate.seal(read,{file:'terminal',sha256:'c'.repeat(64)});
    const old={id:operation,subject:'Old',outcome:'unknown'};
    assert.equal(gate.reconciled(old,f=>({source:'a',fact:'b',terminal:'c'})[f].repeat(64)),true);
    assert.equal(gate.reconciled(old,f=>({source:'a',fact:'9',terminal:'c'})[f].repeat(64)),false);
  });
}
const contrary=['删除已回滚','删除失败','删除不成功','无权限删除','本次删除已撤销','未授权删除','拒绝本次删除','删除操作被拒绝'];
for (const variant of ['accepted','unattributed','none','stale','no-notice','duplicate','conflict','wrong-id',
    'changed-peer','missing-old','extra-action','unrelated','other-message','no-feedback','window-end','late',...contrary]) {
  test('delete needs its own page proof and fresh complete lookup: '+variant,async()=>{
    const check={phase:'after',passed:true,actor:'playwright',actual:'Changed',expected:'Changed'};
    const action={id:'confirm',write:'remove',disposition:'dispatched',dispatched:true,
      evidence:{started_at:'2026-01-01T00:00:00.000Z',ended_at:'2026-01-01T00:00:00.200Z',receipt:{ref:'click'}}};
    const related={write:null,receipt_state:'unattributed',transport:'finished',http_status:200,started_at:'2026-01-01T00:00:00.100Z'};
    const traffic=variant==='none'?[]:variant==='accepted'?[{...related,write:'remove',receipt_state:'accepted',accepted:true}]:
      variant==='duplicate'?[related,related]:variant==='conflict'?[{...related,write:'remove',receipt_state:'conflict'}]:[related];
    const peer={title:'Changed',source:'Local',published:'10',type:'Post',region:'Site'};
    const peers=[{title:'Old',ids:[],rows:[]},{title:'Changed',ids:['5'],rows:[peer]}];
    const queries=structuredClone(peers).map(q=>({...q,step_id:'verify',complete:true}));
    if(variant==='changed-peer') queries[1].rows[0].source='Other';
    if(variant==='missing-old') queries.shift();
    const deletion={operation_ref:'click',object_id:variant==='wrong-id'?'8':'4',title:'Changed',peers,
      submit_ms:Date.parse(action.evidence.started_at),notice_ms:Date.parse(action.evidence.started_at)+(variant==='stale'?-1:50),
      network:variant==='accepted'?'accepted':'unattributed',message:variant==='no-notice'?'':'删除成功'};
    const expected={source:'Local',type:'Post',published:'10',query_steps:['verify','verify'],deletion};
    const source={run_id:'r',sequence:1,step_id:'commit',object_ref:'Old',binding:{pageId:3},checks:[check],
      actions:variant==='extra-action'?[action,action]:[action],effect_checks:[{verified:true,phase:'before',action:'confirm',fields:{object:{actual:'Changed'}}}],
      write:{id:'remove',traffic:traffic.filter(x=>x.write)},signals:{traffic}};
    let saved;
    const gate=durableReadback({serial_batch:true,order:['commit','verify']},{write_targets:{remove:{effect:'delete',object:'obj'}}},
      {subject:()=> 'Old',readbackProof:()=>({outcome:'accepted',basis:'durable_readback',actual:'absent',object_id:'4',
        evidence:{run_id:'r',id:'remove',operation_ref:'click',object_id:'4',readonly_steps:['verify'],queries}})},d=>{saved=d;return {file:'proof'};});
    source.signals.started_at=action.evidence.started_at;
    source.signals.ended_at='2026-01-01T00:00:00.300Z';
    if (variant==='window-end' || variant==='late')
      deletion.notice_ms=Date.parse(source.signals.ended_at)+(variant==='late'?1:0);
    if (variant!=='no-feedback') {
      const events=[{receipt_origin:'action',text:'删除成功'}];
      if (variant==='unrelated') events.push({receipt_origin:'other',text:'删除失败'});
      if (variant==='other-message') events.push({receipt_origin:'action',text:'无权限查看统计'});
      if (contrary.includes(variant)) events.push({receipt_origin:'action',text:variant});
      source.signals.feedback=[{events}];
    }
    async function attempt(){
      const req=gate.begin(source,{actions:[action],readonly_steps:['verify']},{actual:'submitted',expected,object_id:'4',
        readonly_steps:['verify']},action,source.write.traffic);
      gate.anchor(source);
      gate.seal(source,{file:'raw'});
      await gate.observe({step_id:'verify',checks:[check],object_ref:'Old',binding:source.binding,actions:[]});
      return req;
    }
    if(['accepted','none','unattributed','unrelated','other-message','no-feedback','window-end'].includes(variant)){
      const req=await attempt();
      assert.deepEqual(req.expected.deletion,deletion);
      assert.deepEqual(saved.queries,queries);
    }else{
      await assert.rejects(attempt(),/READBACK/);
      assert.equal(saved,undefined);
    }
  });
}


function observeCandidate(fault,when){
  const page=new EventEmitter();
  const matched=fault.startsWith('matched-');
  const tap=observeTraffic(page,()=>matched?{write:'remove',decideReceipt:()=> 'missing'}:{candidate:'remove'});
  tap.open('commit');
  tap.start('remove');
  const request={frame:()=>({page:()=>page}),method:()=> 'POST',url:()=> 'local',postData:()=>null,
    failure:()=>({errorText:fault==='cancelled'?'CANCELLED':fault==='matched-timeout'?'net::ERR_TIMED_OUT':'net::ERR_FAILED'})};
  page.emit('request',request);
  if(['cancelled','failed-request','matched-timeout','matched-error'].includes(fault))page.emit('requestfailed',request);
  else if(!['timeout','matched-pending'].includes(fault)){
    page.emit('response',{request:()=>request,status:()=>fault==='matched-stalled-body'?200:503,
      text:async()=>'{}'});
    if(fault!=='matched-stalled-body')page.emit('requestfinished',request);
  }
  assert.equal(tap.writes('remove').length,matched?1:0);
  const traffic=tap.end();
  tap.stop();
  const [candidate]=traffic;
  assert.equal(candidate.receipt_state,matched?'missing':'unattributed');
  // Bind the synthetic monitor events to this fixture's clock.
  candidate.started_at=when(fault==='prior-candidate'?-1:fault==='late-candidate'?301:30);
  if(candidate.response_at)candidate.response_at=when(40);
  if(candidate.ended_at)candidate.ended_at=when(50);
  return candidate;
}

const candidateCases=['timeout','non-2xx','cancelled','failed-request','matched-pending','matched-stalled-body','matched-timeout'];
const candidateFaults=[...candidateCases,
    'double-candidate','false-acceptance','rejected','conflict','different-write','matched-failure','unknown-transport',
    'prior-candidate','late-candidate','refusal','negative','candidate-with-old-notice','matched-error',
    'candidate-without-query','candidate-wrong-id','second-confirmation'];
for(const [stage,actor] of [['midscene','midscene'],['explore-chrome','codex']]){
  for(const fault of ['ok','failed','filter','pages','count','old','route','time','missing','id','query-id','no-page-notice','wrong-owner','stale-notice','pre-delete-query','stale-node','baseline-only','early','other','observer-clock','wrong-time','duplicate','new-node','wrong-subject','preexisting',
    'notification','toast','message','unbound','no-monitor','old-cross-frame','wrong-page','other-document',
    'old-no-document','wrong-step','error','dialog','old-status','stale-reference','conflicting-sampled-notice',
    'legacy-status','legacy-child','legacy-unproven','legacy-changed',...candidateFaults,
    ...(stage==='explore-chrome'?['trace-owner','trace-tool','trace-ref','trace-host','trace-page','trace-frame','trace-before']:[]),
    ...(stage==='midscene'?['frame-valid','frame-before','frame-late','frame-lost','frame-gone-after','frame-no-channel','frame-drift',
      'frame-extra-error','frame-rollback']:[])]){
    test('same-route deletion verifies all query pages: '+stage+' '+fault,async()=>{
      const start=Date.parse('2026-01-01T00:00:00Z');
      const when=ms=>new Date(start+ms).toISOString();
      const action={id:'confirm',write:'remove',disposition:'dispatched',dispatched:true,
        evidence:{started_at:when(0),ended_at:when(200),receipt:{ref:'click'}}};
      const peers=[{title:'New',ids:[],rows:[]}];
      const deletion={operation_ref:'click',object_id:'4',title:'New',peers,
        submit_ms:start,notice_ms:start+90,network:'unattributed',message:'删除成功'};
      const expected={source:'Local',type:'Post',published:'10',query_steps:['verify'],deletion};
      const source={stage,run_id:'r',sequence:1,step_id:'commit',object_ref:'New',binding:{pageId:3},
        actions:[action],checks:[{passed:true,phase:'after',actor,at:when(210),
          actual:fault==='no-page-notice'?'Closed':'删除成功'}],native_readback:{verification_actor:actor,
            action_receipt_ref:fault==='wrong-owner'?'other':'click'},
        effect_checks:[{verified:true,phase:'before',action:'confirm',fields:{object:{actual:'New'},identity:{actual:'4'}}}],
        write:{id:'remove',traffic:[]},signals:{ended_at:when(300),traffic:[]}};
      const query={...peers[0],step_id:'verify',complete:true,lookup:{actor,operation_ref:'search',
        completed_at:when(410),result:'success',filters:{title:'New',published:['',''],source:'',effective:['','']},
        total:0,page_size:10,pages:[{number:1,ids:[]}]}};
      if(stage==='explore-chrome'){
        const trace=source.native_readback.native_trace={native_version:2,tool:'take_snapshot',pageId:3,
          execution_ref:'after',action_receipt_ref:'click',snapshot_sha256:'a'.repeat(64),
          before_ref:'prior',host:{source:'chrome-devtools-mcp',version:'fixture'}};
        if(fault==='trace-owner')source.native_readback.verification_actor='midscene';
        if(fault==='trace-tool')trace.tool='click';
        if(fault==='trace-ref')trace.action_receipt_ref='unrelated';
        if(fault==='trace-host')trace.host.source='other';
        if(fault==='trace-page')trace.pageId=4;
        if(fault==='trace-frame')trace.receipt_frame={};
        if(fault==='trace-before')trace.before_ref=trace.execution_ref;
      }
      if(fault==='stale-notice')source.checks.push({phase:'before',actual:'删除成功'});
      const notice={node:1,channel:0,text:'删除成功',visible:true,receipt_origin:'unbound',
        at_ms:90,wall_ms:start+90,in_dialog:false};
      const frame={actions:[{at_ms:10}],channels:[{kind:'success'}],baseline:[],events:[notice]};
      source.signals.feedback=[frame];
      source.native_readback.feedback_document={frame_index:0,timeOrigin:123};
      Object.assign(frame,{frame:null,binding:source.binding,step_id:source.step_id,document:{timeOrigin:123}});
      if(['notification','toast','message','error','dialog','old-status','unbound'].includes(fault)){
        frame.channels[0].kind=['dialog','old-status','unbound'].includes(fault)?'notification':fault;
        notice.receipt_origin=fault==='unbound'?'unbound':'action';
        notice.in_dialog=fault==='dialog';
      }
      if(fault==='old-status')frame.baseline.push({...notice});
      if(fault==='no-monitor')source.signals.feedback=[];
      if(fault==='old-cross-frame'){
        source.signals.feedback.push({...frame,frame:{title:'frame',timeOrigin:124},document:{timeOrigin:124}});
        frame.baseline=[{...notice}];
        frame.events=[];
      }
      if(fault==='wrong-page')frame.binding={pageId:9};
      if(fault==='wrong-step')frame.step_id='other';
      if(fault==='other-document')frame.document.timeOrigin+=5;
      if(fault==='old-no-document')delete frame.document;
      if(fault==='stale-reference')source.native_readback.feedback_document=null;
      if(fault.startsWith('legacy-')){
        delete source.native_readback.feedback_document;
        if(fault!=='legacy-unproven')source.images=['pre_submit','final'].map(point=>({point,document_time_origin:123}));
        if(fault==='legacy-child')frame.frame={title:'frame',timeOrigin:123};
        if(fault==='legacy-changed')source.images[1].document_time_origin=124;
        if(fault==='legacy-status'){
          frame.channels[0].kind='notification';
          notice.receipt_origin='action';
        }
      }
      source.native_readback.object_id=fault==='wrong-subject'?'Other':'New';
      if(fault==='preexisting')frame.events.unshift({...notice,at_ms:2,wall_ms:start-8});
      if(['stale-node','baseline-only','new-node'].includes(fault))frame.baseline.push({...notice});
      if(fault==='baseline-only')frame.events=[];
      if(fault==='wrong-time')notice.wall_ms--;
      if(fault==='early')notice.at_ms=5;
      if(fault==='other')notice.receipt_origin='other';
      if(['duplicate','new-node'].includes(fault))frame.events.push({...notice,node:2});
      if(fault==='conflicting-sampled-notice'){
        source.native_readback.native_trace=[{receipt_frame:{image_sha256:'1'.repeat(64)}}];
        frame.events.push({...notice,node:2,wall_ms:start+99,at_ms:99});
      }
      if (fault.startsWith('frame-')) {
        const late=fault==='frame-late';
        const sample=fault==='frame-before'?70:202;
        if (fault==='frame-before') action.evidence.ended_at=when(55);
        if (late) {
          action.evidence.started_at=when(-11800);
          deletion.submit_ms=start-11800;
          notice.wall_ms=deletion.notice_ms=start-11700;
        }
        source.native_readback.native_trace=['aiQuery','aiAssert'].map((tool,index)=>({tool,
          receipt_frame:{image_sha256:'1'.repeat(64),observed_at:when(sample+(fault==='frame-drift'?index:0))}}));
        if (fault==='frame-no-channel') source.signals.feedback=[];
        if (fault==='frame-extra-error' || fault==='frame-rollback') {
          const rollback=fault==='frame-rollback';
          frame.channels=[{kind:'toast'},{kind:'error'}];
          frame.events.push({...notice,node:2,channel:1,receipt_origin:rollback?'action':'unbound',
            text:rollback?'删除已回滚':'侧栏刷新失败'});
        }
        if (['frame-lost','frame-gone-after'].includes(fault)) frame.events.push({...notice,
          visible:false,wall_ms:start+(fault==='frame-lost'?198:205),at_ms:130});
      }
      const lookup=query.lookup;
      if(fault==='filter')lookup.filters.source='Other';
      if(fault==='failed')lookup.result='failed';
      if(fault==='count')lookup.total=1;
      if(fault==='pages')lookup.pages[0].number=2;
      if(fault==='old')lookup.operation_ref='click';
      if(fault==='query-id')lookup.operation_ref='other';
      if(fault==='route')lookup.actor='playwright';
      if(fault==='time' || fault==='pre-delete-query')lookup.completed_at=when(20);
      if(fault==='missing')delete query.lookup;
      if(fault==='id')source.effect_checks[0].fields.identity.actual='6';
      if(candidateFaults.includes(fault)){
        const candidate=observeCandidate(fault,when);
        source.signals.traffic.push(candidate);
        if(fault==='double-candidate')source.signals.traffic.push({...candidate,index:2});
        if(fault==='false-acceptance')candidate.accepted=true;
        if(fault==='negative')candidate.accepted=false;
        if(fault==='refusal')frame.events.push({...notice,node:2,receipt_origin:'action',text:'删除被拒绝'});
        if(fault==='rejected')Object.assign(candidate,{write:'remove',receipt_state:'rejected',accepted:false});
        if(fault==='conflict')Object.assign(candidate,{write:'remove',receipt_state:'conflict'});
        if(fault==='different-write')candidate.write='other';
        if(fault.startsWith('matched-'))source.write.traffic.push(candidate);
        if(fault==='unknown-transport')candidate.transport='bogus';
        if(fault==='candidate-with-old-notice')frame.baseline.push({...notice});
        if(fault==='candidate-without-query')delete query.lookup;
        if(fault==='candidate-wrong-id')source.effect_checks[0].fields.identity.actual='6';
        if(fault==='second-confirmation')source.actions.push(action);
      }
      let saved;
      const gate=durableReadback({serial_batch:true,order:['commit','verify']},{write_targets:{remove:{effect:'delete',object:'obj'}}},
        {subject:()=> 'New',readbackProof:()=>({outcome:'accepted',basis:'durable_readback',actual:'absent',object_id:'4',
          evidence:{run_id:'r',id:'remove',operation_ref:'click',object_id:'4',readonly_steps:['verify'],queries:[query]}})},
        d=>{saved=d;return {file:'proof'};});
      const attempt=async()=>{
        if(fault==='observer-clock'){
        // A separate host read finishes after the browser mutation. Only a
        // current, matching monitor event may supply its original time.
        const local={message:'删除成功',at:start+97};
        source.checks[0].kind='native';
        const live=structuredClone(frame);
        delete live.events[0].receipt_origin;
        const found=gate.notice(source,[live]);
        assert.deepEqual(found,{message:'删除成功',at:start+90});
        deletion.notice_ms=found?.message===local.message?found.at:local.at;
        for (const change of [
          (r,v)=>v.baseline.push({...notice}),
          (r,v)=>v.events.unshift({...notice,at_ms:1}),
          (r,v)=>v.events.push({...notice,node:4}),
          (r,v)=>v.events[0].source='prior',
          (r,v)=>v.events[0].in_dialog=true,
          (r,v)=>v.events[0].wall_ms=start+220,
          (r,v)=>v.events[0].wall_ms=start-1,
          (r,v)=>v.frame={title:'child'},
          (r,v)=>v.step_id='other',
          (r,v)=>v.document.timeOrigin++,
          r=>r.native_readback.action_receipt_ref='other',
          r=>r.checks[0].passed=false,
          r=>r.checks[0].actor='playwright'
        ]) {
          const r=structuredClone(source),v=structuredClone(live);
          change(r,v);
          assert.equal(gate.notice(r,[v]),null);
        }
      }
      gate.begin(source,{actions:[action],readonly_steps:['verify']},{actual:'submitted',expected,object_id:'4',
          readonly_steps:['verify']},action,source.write.traffic);
        gate.anchor(source);
        gate.seal(source,{file:'raw'});
        if(['matched-pending','matched-stalled-body'].includes(fault)){
          assert.equal(gate.permitsPending('commit',1,'verify'),true);
          assert.equal(gate.permitsPending('commit',2,'verify'),false);
          assert.equal(gate.permitsPending('commit',1,'other'),false);
        }
        await gate.observe({stage,step_id:'verify',started_at:when(fault==='pre-delete-query'?-10:320),native_readback:{verification_actor:actor,action_receipt_ref:'search'},
          checks:[{phase:'after',passed:true,actor,actual:'New',expected:'New',at:when(440)}],
          object_ref:'New',binding:source.binding,actions:[{disposition:'dispatched',dispatched:true,
            evidence:{receipt:{ref:'search'},started_at:when(fault==='pre-delete-query'?10:330),ended_at:when(400)}}]});
      };
      if(['ok','observer-clock','new-node','notification','toast','message','unbound','no-monitor','legacy-status',
          'frame-valid','frame-gone-after','frame-no-channel','frame-extra-error',...candidateCases].includes(fault)){await attempt();assert.deepEqual(saved.queries,[query]);}
      else {await assert.rejects(attempt(),/READBACK/);assert.equal(saved,undefined);}
    });
  }
}

for(const late of ['none','missing','rejected','conflict','non-2xx','transport-failed','transport-timeout']){
  test('only an authorized lookup may proceed past a pending deletion: '+late,async()=>{
    const page=new EventEmitter();
    const tap=observeTraffic(page,()=>({write:'remove',decideReceipt:()=>late}),
      (source,index,step)=>source==='commit' && index===1 && step==='verify');
    tap.open('commit');
    tap.start('remove');
    const request={frame:()=>({page:()=>page}),method:()=> 'POST',url:()=> 'local',postData:()=>null};
    page.emit('request',request);
    const [sealed]=tap.end();
    assert.equal(sealed.receipt_state,'missing');
    tap.open('verify');
    assert.equal(tap.safe(),false);
    assert.equal(tap.safe(true),true);
    if(late!=='none'){
      if(late.startsWith('transport-')){
        request.failure=()=>({errorText:late==='transport-timeout'?'net::ERR_TIMED_OUT':'net::ERR_FAILED'});
        page.emit('requestfailed',request);
      }else{
        page.emit('response',{request:()=>request,status:()=>late==='non-2xx'?503:200,text:async()=>'{}'});
        page.emit('requestfinished',request);
      }
      await tap.flush();
      const [event]=tap.late();
      const allowed=late==='missing' || late==='transport-timeout';
      assert.equal(tap.blocks(event),!allowed);
      assert.equal(tap.safe(true),allowed);
      assert.equal(tap.safe(),false);
    }
    tap.end();
    tap.open('other');
    assert.equal(tap.safe(true),false);
    tap.stop();
  });
}
