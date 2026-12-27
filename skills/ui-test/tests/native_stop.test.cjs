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

function fixture() {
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

for(const event of ['close','dialog'])for(const stage of ['notice','title','cleanup-error']) {
  test('a stopped write is indexed while the native actor is busy: '+event+'/'+stage,async t=>{
    const handoff=fixture(),{output,runner,child_skill}=handoff;
    const page=new EventEmitter();
    const frame={page:()=>page,isDetached:()=>false,
      evaluate:fn=>String(fn)==='()=>performance.timeOrigin'?1:{width:120,height:120,origin:1}};
    Object.assign(page,{frames:()=>[],mainFrame:()=>frame,url:()=>'https://local.invalid/',isClosed:()=>false,screenshot:()=>png});
    const actor=require(join(child_skill,'scripts','interactive.cjs'));
    let release,busy=false,closed=0,captured;
    const calls=[];
    t.mock.method(actor,'createInteractiveAgent',()=>null);
    t.mock.method(actor,'createInteractiveActor',({beforeDispatch})=>({
      ready(){},async close(){
        if(busy) throw Error('E_MIDSCENE_BUSY');
        closed++;
        if(stage==='cleanup-error') throw Error('E_MIDSCENE_CLOSE');
      },
      async act(action){
        await beforeDispatch(action);
        calls.push(action.write);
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
      async captureReceipt(){calls.push('capture');captured=new Date().toISOString();},
      async verify(spec){
        const [check]=spec.result_checks;
        calls.push(check.id);
        if(check.id===stage || stage==='cleanup-error') {
          busy=stage!=='cleanup-error';
          page.emit(event,{type:()=>'alert'});
          if(busy) await new Promise(resolve=>{release=resolve;});
          busy=false;
        }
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
    const end=await runInteractive({handoff,runner,approvedSha256:handoff.request_sha256,page,subject:()=>'A',
      validatePage:()=>true,guard:()=>true,matchTraffic:()=>null,writeProof:()=>assert.fail('late settlement'),
      read:()=>[{id:'ready',label:'Ready',kind:'text',expected:'A',locator}],
      reviewPage:({image})=>({...image,readable:true,context:'sample'})});
    assert.equal(end.stop,'E_INTERACTIVE_PAGE_BLOCKED',JSON.stringify(calls));
    const index=join(output,'interactive-end.json');
    assert.deepEqual(load(index),end);
    assert.equal(end.actor_cleanup,stage==='cleanup-error'?'E_MIDSCENE_CLOSE':'E_MIDSCENE_BUSY');
    assert.equal(end.records.length,1);
    const file=join(output,end.records[0].file);
    assert.equal(digest(fs.readFileSync(file)),end.records[0].sha256);
    assert.equal(load(join(output,'interactive-result-01.json')).outcome,'unknown');
    assert.equal(load(file).write.outcome,'unknown');
    const results=load(file).native_readback.results;
    assert.deepEqual(results.map(r=>r.status),stage==='title'?['passed','unreadable']:['unreadable','not-run']);
    if(stage==='title')assert.equal(join(handoff.project,results[0].evidence.file),join(output,'notice.json'));
    release?.();
    await new Promise(resolve=>setImmediate(resolve));
    assert.equal(closed,1);
    assert.deepEqual(calls,stage==='title'?['save','capture','notice','title']:['save','capture','notice']);
    assert.deepEqual(load(index),end);
    assert.equal(digest(fs.readFileSync(file)),end.records[0].sha256);
  });
}
