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

function fixture(stage) {
  const project=fs.mkdtempSync(join(tmpdir(),'native-stop-')),suite=resolve(__dirname,'..');
  const run_id='local',scope={writes:['save'],approval_ref:'local',case_version:'v1',environment:'sample'};
  const output=join(project,'运行','m'+digest(JSON.stringify([run_id])).slice(0,16));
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
  const plan=join(output,'plan.json');
  const original_case={version:'1.3',source:'sample.md',case_id:'C',steps:[{...step,action:step.intent}]};
  const cases=[{case_version:'v1',packet_id:'packet',start_module:'Sample',case_id:'C',attempt_ref:'try',branch_id:'main',steps:[step],original_case}];
  const executor='midscene',runner=join(project,'runner.cjs'),request=join(project,'request.json');
  emit(plan,{run_id,executor,cases,order:['S']});
  fs.copyFileSync(plan,join(project,'steps.json'));
  fs.writeFileSync(runner,'');
  emit(join(project,'packet.json'),{});
  const files=Object.fromEntries(['steps.json','runner.cjs','packet.json'].map(k=>[k,digest(fs.readFileSync(join(project,k)))]));
  emit(request,{suite,project,scope,plan:{kind:'packets',file:'packet.json'},
    explore:{executor,mode:'interactive',run_id,runner:'runner.cjs',steps:'steps.json',files}});
  const claim={request_sha256:digest(fs.readFileSync(request)),plan_sha256:files['steps.json']};
  const handoff={...claim,suite,project,scope,request,plan,files,output,runner,stage:executor,run_id,
    child_skill:resolve(suite,'../explore'),entry:join(suite,'scripts','interactive.cjs'),
    observer:join(suite,'scripts','observer'),required_steps:{}};
  emit(join(output,'interactive-reservation.json'),handoff);
  emit(join(trace,run_id,'explore-claim.json'),claim);
  emit(join(trace,'interactive-'+digest(scope.approval_ref)+'.json'),claim);
  return handoff;
}

const stages=['notice','title','cleanup-error','single','ordinary','action','capture','before-capture','discard','close-hang',
  'local-single','local-ordinary','local-group'];
for(const event of ['close','dialog','uninterrupted'])for(const stage of event==='uninterrupted'?['normal-error']:stages) {
  test('a stopped write retains its index: '+event+'/'+stage,{timeout:8000},async t=>{
    const handoff=fixture(stage),{output,runner,child_skill}=handoff;
    const page=new EventEmitter();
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
        if(String(fn)!=='()=>performance.timeOrigin') return {width:120,height:120,origin:1};
        if(stage==='before-capture' && calls.length===1) stop();
        return stage==='discard' && captured ? 2 : 1;
      }};
    Object.assign(page,{frames:()=>[],mainFrame:()=>frame,url:()=>'https://local.invalid/',isClosed:()=>false,screenshot:()=>png});
    const actor=require(join(child_skill,'scripts','interactive.cjs'));
    let release,busy=false,closed=0,tries=0,captured;
    const calls=[];
    t.mock.method(actor,'createInteractiveAgent',()=>null);
    t.mock.method(actor,'createInteractiveActor',({beforeDispatch})=>({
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
        const ms=Date.now(),at=new Date(ms).toISOString();
        await new Promise(resolve=>setTimeout(resolve,8));
        const proof={run_id:handoff.run_id,case_id:'C',step_id:'S',sequence:1,action_id:action.id,
          actor:'midscene',tool:'aiTap',started_at:at,ended_at:at,sdk_version:'1.17.7',
          verified:true,returned:true,execution_ref:digest('tap'),hit:{approved:true,x:1,y:2},
          locate:{start_ms:ms,end_ms:ms,status:'finished',task_ref:digest('locate')},
          execution:{start_ms:ms,end_ms:ms,status:'finished',task_ref:digest('exec'),operation:'Tap'}};
        const ref='write-A.json';
        emit(join(output,ref),proof);
        return {actor:'midscene',tool:'aiTap',started_at:at,ended_at:at,basis:'synthetic',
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
        if (check.id!== 'notice' || stage!=='title') throw Error('late result');
        const at=new Date().toISOString();
        const native_trace=['aiQuery','aiAssert'].map(tool=>({result_id:check.id,tool,
          started_at:at,ended_at:at,request_id:tool,task_ref:digest(tool),execution_ref:digest('exec'+tool),
          receipt_frame:{observed_at:captured,image_sha256:digest(png)},...(tool==='aiAssert' && {passed:true})}));
        const [query,assertion]=native_trace;
        const file='notice.json';
        emit(join(output,file),[{step_id:'S',case_id:'C',branch_id:'main',attempt_id:'try',run_id:'local',id:check.id,
          area:check.area,label:check.target,ready:true,controls:1,object_id:'A',verification_actor:'midscene',
          action_receipt_ref:spec.action_receipt_ref,strategy:'explore',value:check.expected,query,assertion}]);
        return {object_id:'A',verification_actor:'midscene',native_trace,results:[{
          result_id:check.id,expected:check.expected,actual:check.expected,status:'passed',ownership:'label',
          source:check.source,wait:check.wait,assertion,verification_actor:'midscene',
          evidence:{file:relative(handoff.project,join(output,file)),pointer:'/0/value',sha256:digest(fs.readFileSync(join(output,file)))}}]};
      }
    }));
    const locator={page:()=>page,count:()=>1,isVisible:()=>true,innerText:()=>'A'};
    const running=runInteractive({handoff,runner,approvedSha256:handoff.request_sha256,page,subject:()=>'A',
      afterAction:()=>{calls.push('after');},
      validatePage:()=>true,guard:()=>true,matchTraffic:()=>null,writeProof:()=>assert.fail('late settlement'),
      read:()=>[{id:'ready',label:'Ready',kind:'text',expected:'A',locator}],
      reviewPage:({image})=>({...image,readable:true,context:'sample'})});
    if(stage==='normal-error') {
      await assert.rejects(running,/E_MIDSCENE_CLOSE/);
      assert.equal(tries,1);
      assert.deepEqual(calls,['save','capture','after','notice']);
      return;
    }
    const end=await running;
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
