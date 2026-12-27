'use strict';
const {feedbackHandle}=require('./feedback_handle.cjs');
const {test} = require('node:test');
const assert = require('node:assert/strict');
const {EventEmitter} = require('node:events');
const {mkdtempSync} = require('node:fs');
const {join} = require('node:path');
const {tmpdir} = require('node:os');
const {readChecks, claimWrite, finishWrite} = require('../scripts/interactive.cjs');
const {observeTraffic, feedbackFindings} = require('../scripts/interactive_monitor.cjs');

test('re-read the selected page, refusing a wrong tab, multiple controls and empty evidence',async()=>{
  const page={}, other={};
  const control={page:()=>page,count:async()=>1,isVisible:async()=>true,inputValue:async()=>'First\nSecond'};
  const spec={id:'body',label:'Body',locator:control,kind:'value',expected:'First\nSecond'};
  assert.equal((await readChecks(page,[spec]))[0].passed,true);
  assert.equal((await readChecks(page,[{...spec,expected:'First Second'}]))[0].passed,false);
  await assert.rejects(readChecks(other,[spec]),/BINDING/);
  await assert.rejects(readChecks(page,[{...spec,locator:{...control,count:async()=>2}}]),/AMBIGUOUS/);
  await assert.rejects(readChecks(page,[]),/MISSING/);
  const redacted=await readChecks(page,[{...spec,private:true}]);
  assert.equal(JSON.stringify(redacted).includes('First'),false);
});

test('one allowance for an approved intent across steps, including an interrupted dispatch',()=>{
  const path=mkdtempSync(join(tmpdir(),'interactive-intent-'));
  const spec={output:path,scope:{writes:['review','send']},run_id:'isolated'};
  const item={id:'confirm',write:'review'};
  claimWrite(spec,item,'One');
  assert.throws(()=>claimWrite(spec,{...item,id:'retry'},'One'));
  assert.throws(()=>claimWrite(spec,{id:'other',write:'request'},'One'));
  assert.throws(()=>claimWrite(spec,{id:'submit',write:'send'},'Two'));
  assert.throws(()=>claimWrite(spec,{id:'submit',write:'send'},'One'));
  finishWrite(spec,item,'One','accepted');
  assert.throws(()=>claimWrite(spec,{id:'submit',write:'send'},'Two'));
  claimWrite(spec,{id:'submit',write:'send'},'One');
});

test('ordered write IDs bind each object to one original subject across rename and cleanup',()=>{
  const writes=['create-A','create-B','edit-A','edit-B','delete-A','delete-B'];
  const write_targets=Object.fromEntries(writes.map(id=>[id,{object:'generated.'+id.at(-1),effect:id.split('-')[0]}]));
  const spec={output:mkdtempSync(join(tmpdir(),'serial-')),scope:{writes,write_targets},run_id:'batch'};
  for (const write of writes) {
    const action={write,id:'click-'+write},subject='Original '+write.at(-1);
    if (write!=='create-A')
      assert.throws(()=>claimWrite(spec,action,subject.endsWith('A')?'Original B':'Original A'));
    claimWrite(spec,action,subject);
    finishWrite(spec,action,subject,'accepted');
  }
});

for (const stage of ['midscene','explore-chrome']) for (const autosave of [false,true])
test(stage+' binds identity before '+(autosave?'automatic saving':'rename')+' and deletion',async()=>{
  const {effectGuard}=require('../scripts/effect_guard.cjs');
  const page={url:()=>'https://example.invalid/app'};
  const writes=['create-A','create-B','edit-A','edit-B','delete-A','delete-B'];
  const write_targets=Object.fromEntries(writes.map(id=>[id,{object:'generated.'+id.at(-1),effect:id.split('-')[0],
    ...(!autosave && id.startsWith('edit')?{rename:{from:'Old',to:'New'}}:{})}]));
  const decisions=[];
  const handoff={scope:{writes,write_targets,environment:'test'},stage,
    ...(stage==='midscene'?{model_decision:{decisions}}:{})};
  let subject,display,identity;
  const field=(expected,ref)=>({expected,ref,source:'fixture',kind:'value',locator:{
    page:()=>page,isVisible:async()=>true,count:async()=>1,inputValue:async()=>expected}});
  const host={subject:()=>subject,effectFields:async({scope})=>({
    object:field(display,scope.object),identity:field(identity),account:field('Tester',scope.account),state:field('ready')})};
  const guard=effectGuard({handoff,host,page,readChecks,plan:{serial_batch:true},validate:async()=>{}});
  for (const write of writes) {
    const {object,effect}=write_targets[write],id=write.at(-1),action={id:write,write};
    const permission={effect,object,environment:'test',account:'operator',entry:page.url(),count:1};
    const step={step_id:write,permission,actions:[action],effect_guard:{state:'ready'}};
    decisions.push({step_id:write,scope:permission,allowed:true});
    const row={object_ref:'Old '+id};
    subject=row.object_ref;
    display=subject;
    identity='First '+id;
    if (autosave && effect==='edit') {
      step.autosave=true;
      action.kind='fill';
      permission.entry='https://example.invalid/other';
      await assert.rejects(guard.verify(row,step,action,'before'),/SUBJECT/);
      permission.entry=page.url();
    }
    if (effect!=='create' && !autosave) {
      await assert.rejects(guard.verify(row,step,action,'before'),/SUBJECT/);
      display='New '+id;
    }
    if (effect==='delete' || step.autosave) {
      identity='Other';
      await assert.rejects(guard.verify(row,step,action,'before'),/IDENTITY/);
      identity='First '+id;
    }
    assert.equal((await guard.verify(row,step,action,'before')).verified,true);
    guard.claim(write);
    if (effect==='create') await guard.verify(row,step,action,'after');
  }
});

test('a repeated alert is separate from its pre-existing baseline and a normal dialog',()=>{
  const view={channels:[{kind:'error'},{kind:'modal'}],baseline:[{node:1,channel:0,visible:true,text:'old'}],
    events:[{node:2,channel:1,visible:true,text:'Confirm',change:'shown'},
            {node:3,channel:0,visible:true,text:'Unsuccessful',change:'added'},
            {node:3,channel:0,visible:false,text:'',change:'hidden'}]};
  assert.deepEqual(feedbackFindings(view,false).map(x=>x.status),['pending']);
  assert.deepEqual(feedbackFindings(view,true).map(x=>x.status),['failed']);
  assert.deepEqual(feedbackFindings({...view,events:[]},false),[]);
});

test('native requests only, no unrelated status or earlier request can prove a submission',async()=>{
  const page=new EventEmitter(), frame={page:()=>page};
  const observe=observeTraffic(page,({method,body})=>method==='POST'&&body==='item=grant'?'submit':null);
  const req=(body)=>({frame:()=>frame,method:()=>'POST',postData:()=>body,url:()=>'https://example.invalid/action'});
  const first=req('item=grant'), second=req('item=grant'), refresh=req('page=1');
  page.emit('request',first);
  observe.start('submit');
  page.emit('request',second);page.emit('request',refresh);
  page.emit('response',{request:()=>first,status:()=>200});
  page.emit('response',{request:()=>refresh,status:()=>200});
  page.emit('requestfinished',refresh);
  assert.equal(observe.writes('submit')[0].transport,'pending');
  page.emit('response',{request:()=>second,status:()=>202});
  page.emit('requestfinished',second);
  const row=observe.writes('submit');
  assert.equal(row.length,1);
  assert.equal(row[0].http_status,202);
  assert.equal(row[0].transport,'finished');
  const facts=observe.stop();
  assert.ok(!/example.invalid|item=grant/.test(JSON.stringify(facts)));
  assert.equal(page.listenerCount('request'),0);
});


test('a reservation is tied to the approved request, runner, suite and original files',()=>{
  const {reservation}=require('../scripts/interactive.cjs');
  const fs=require('node:fs'),path=require('node:path');
  const hash=file=>require('node:crypto').createHash('sha256').update(fs.readFileSync(file)).digest('hex');
  const save=(p,obj)=>fs.writeFileSync(p,JSON.stringify(obj));
  const suite=path.resolve(__dirname,'..'),project=mkdtempSync(join(tmpdir(),'ordered-'));
  const run_id='only-once',stage='explore-chrome',output=join(project,'运行','x'+
    require('node:crypto').createHash('sha256').update(JSON.stringify([run_id])).digest('hex').slice(0,16));
  const request=join(project,'request.json'),runner=join(project,'host.cjs');
  fs.mkdirSync(output,{recursive:true});
  const plan=join(output,'chrome-plan.json');
  save(plan,{run_id,executor:'chrome',cases:[]});save(runner,{});
  fs.copyFileSync(plan,join(project,'plan.json'));
  save(join(project,'packets.json'),[]);
  const files={'host.cjs':hash(runner),'plan.json':hash(plan),'packets.json':hash(join(project,'packets.json'))};
  const scope={approval_ref:'approved'};
  save(request,{suite,project,scope,plan:{file:'packets.json',kind:'packets'},
    explore:{files,runner:'host.cjs',steps:'plan.json',mode:'interactive',run_id,executor:'chrome'}});
  const child_skill=path.resolve(suite,'..',stage);
  const handoff={request,stage,entry:join(suite,'scripts','interactive.cjs'),suite,child_skill,project,output,
    observer:join(suite,'scripts','observer'),run_id,files,plan,runner,scope,required_steps:{},
    request_sha256:hash(request),plan_sha256:hash(plan)};
  const trace=join(project,'临时','workflow');
  fs.mkdirSync(join(trace,run_id),{recursive:true});
  const identity={request_sha256:hash(request),plan_sha256:hash(plan)};
  save(join(trace,run_id,'explore-claim.json'),identity);
  save(join(trace,'interactive-'+require('node:crypto').createHash('sha256').update(scope.approval_ref).digest('hex')+'.json'),identity);
  const pathToFile=join(output,'interactive-reservation.json');
  save(pathToFile,handoff);
  const host={handoff,approvedSha256:hash(request),runner};
  assert.equal(reservation(host).run_id,run_id);
  assert.throws(()=>reservation({...host,runner:request}),/RUNNER/);
  assert.throws(()=>reservation({...host,approvedSha256:'another'}),/APPROVAL/);
  save(pathToFile,{...handoff,scope:{approval_ref:'changed'}});
  assert.throws(()=>reservation(host),/RESERVATION/);
  save(pathToFile,handoff);save(runner,{later:true});
  assert.throws(()=>reservation(host),/FILE/);
});

test('an unproved operation cannot advance on a refresh, HTTP 2xx or an ambiguous second request',()=>{
  const {settleWrite}=require('../scripts/interactive.cjs');
  const checks=[{passed:true}],row={write:'create',transport:'finished',http_status:200};
  const proof={outcome:'accepted',actual:'The same request is visible in the review list'};
  assert.equal(settleWrite([],checks,proof),'unknown');
  assert.equal(settleWrite([row],checks,{}),'unknown');
  assert.equal(settleWrite([row],checks,proof),'accepted');
  assert.equal(settleWrite([{...row,accepted:false}],checks,proof),'unknown');
  assert.equal(settleWrite([row,row],checks,proof),'unknown');
  assert.equal(settleWrite([row],[{passed:false}],proof),'unknown');
  assert.equal(settleWrite([{...row,http_status:500}],checks,proof),'unknown');
  assert.equal(settleWrite([row],checks,{...proof,outcome:'rejected'}),'rejected');
});

for (const actor of ['chrome-devtools-mcp','midscene']) {
  test(actor+' uses the actual write invocation, preserving earlier traffic as unknown',()=>{
    const {settleWrite}=require('../scripts/interactive.cjs');
    const at=n=>new Date(n).toISOString();
    const host={output:mkdtempSync(join(tmpdir(),'receipt-')),run_id:'isolated'};
    const chrome=actor==='chrome-devtools-mcp', start=chrome?400:353;
    const receipt={ref:'write.json'};
    const action={actor,tool:chrome?'click':'aiTap',receipt,started_at:at(350),ended_at:at(450)};
    if (chrome) {
      action.pageId=13;
      const call={...receipt,run_id:host.run_id,pageId:13,tool:'click',outcome:'dispatched',
        started_at:at(start),ended_at:at(401)};
      require('node:fs').writeFileSync(join(host.output,receipt.ref),JSON.stringify(call));
    } else {
      Object.assign(receipt,{verified:true,returned:true,locate:{start_ms:351,end_ms:352},
        execution:{operation:'Tap',start_ms:start,end_ms:355}});
    }
    const checks=[{id:'seen',passed:true}];
    for (const outcome of ['accepted','rejected']) {
      const proof={outcome,actual:'Record read',transition:'seen'};
      for (const offset of [349,350,start-1,start,start+1]) {
        const request=Object.freeze({started_at:at(offset),transport:'finished',http_status:200});
        assert.equal(settleWrite([request],checks,proof,{},action,host),offset<start?'unknown':outcome,
          outcome+' at '+offset);
      }
      assert.equal(settleWrite([],checks,proof,{},action,host),outcome);
    }
  });
}

test('mixed messages cannot assert a failure, even under a strict no-error requirement',()=>{
  const channels=[{kind:'modal'},{kind:'message'},{kind:'error'}];
  const events=['错误操作确认？','未发现错误','信息','（受控内容）'].map((text,i)=>({
    node:i+1,channel:[0,1,1,2][i],visible:true,text,change:'added',at_ms:20+i}));
  const view={channels,events,actions:[{at_ms:10}]};
  const found=feedbackFindings(view,true,2);
  assert.deepEqual(found.map(f=>[f.frame_index,f.event_index,f.status]),
    [[2,1,'pending'],[2,2,'pending'],[2,3,'failed']]);
});

test('a verified transition survives only unrelated display differences',()=>{
  const {settleWrite}=require('../scripts/interactive.cjs');
  const checks=[{id:'approved',passed:true},{id:'subtitle',passed:false}];
  const proof={outcome:'accepted',actual:'Approved'};
  const rows=[{transport:'finished',http_status:200,accepted:true}];
  assert.equal(settleWrite(rows,checks,{...proof,transition:'approved'}),'accepted');
  assert.equal(settleWrite(rows,checks,proof,{required_for_next:['approved']}),'accepted');
  assert.equal(settleWrite(rows,checks,proof,{required_for_next:['subtitle']}),'unknown');
  assert.equal(settleWrite(rows,checks,{...proof,transition:'subtitle'}),'unknown');
  assert.equal(settleWrite(rows,checks,proof),'unknown');
  assert.equal(settleWrite([],checks,proof,{required_for_next:['approved']}),'unknown');
});

test('the negative branch needs a proven refusal and no prohibited effect',()=>{
  const {expectedRejection}=require('../scripts/interactive.cjs');
  const step={expected_rejection:{rejected:'reason',unchanged:'untouched'}};
  const write={outcome:'rejected',traffic:[{transport:'finished',http_status:409,accepted:false}]};
  const reads=['reason','untouched'].map(id=>({id,phase:'after',passed:true}));
  assert.equal(expectedRejection(step,reads,write),true);
  assert.equal(expectedRejection({},reads,write),false);
  assert.equal(expectedRejection(step,reads.slice(0,1),write),false);
  assert.equal(expectedRejection(step,reads,{...write,traffic:[{...write.traffic[0],accepted:true}]}),false);
  assert.equal(expectedRejection(step,reads,{...write,outcome:'unknown'}),false);
});

test('one passive session keeps prior responses out of the next request set and guards dispatch',async()=>{
  for (const status of [202,409]) {
    const page=new EventEmitter(),frame={page:()=>page};
    const traffic=observeTraffic(page,()=> 'approval');
    const req={frame:()=>frame,method:()=> 'POST',postData:()=>null,url:()=>''};
    traffic.open('approve');
    traffic.start('approval');
    page.emit('request',req);
    const sealed=traffic.end();
    assert.equal(sealed[0].transport,'pending');
    if (status===202) traffic.open('read');
    assert.equal(traffic.safe(),false);
    page.emit('response',{request:()=>req,status:()=>status,json:async()=>({accepted:status===202})});
    page.emit('requestfinished',req);
    if (status===409) traffic.open('read');
    await traffic.flush();
    assert.equal(traffic.safe(),status===202);
    const [late]=traffic.late();
    assert.equal(late.source_step_id,'approve');
    assert.equal(late.request_index,1);
    assert.equal(late.http_status,status);
    assert.equal(late.accepted,status===202);
    assert.equal(typeof late.response_at,'string');
    assert.equal(sealed[0].http_status,null);
    assert.deepEqual(traffic.end(),[]);
    traffic.stop();
    assert.equal(page.listenerCount('response'),0);
  }
});

test('a contradictory natural response received during capture prevents continuation',()=>{
  const {settleWrite}=require('../scripts/interactive.cjs');
  const checks=[{id:'verified',passed:true}];
  const proof={outcome:'accepted',actual:'Record read',transition:'verified'};
  const started={transport:'pending',http_status:null};
  assert.equal(settleWrite([started],checks,proof),'accepted');
  assert.equal(settleWrite([started],checks,{...proof,transition:null}),'unknown');
  const response={transport:'finished',http_status:200,accepted:true};
  assert.equal(settleWrite([response],checks,{...proof,outcome:'rejected'}),'unknown');
  assert.equal(settleWrite([{...response,accepted:false}],checks,proof),'unknown');
});

test('actual feedback adapter keeps missing ends and native confirmations separate from failures',async()=>{
  const {beginWindow}=require('../scripts/interactive_monitor.cjs');
  for (const mode of ['normal','missing-end','confirm','missing-mark']) {
    const page=new EventEmitter();
    let tick=2;
    const monitor={started_ms:1,baseline:[],read:async()=>({closed:true,events:[]}),
      mark:()=>mode==='missing-mark'?null:tick++,stop:()=>({ended_ms:mode==='missing-end'?null:20,limits:[]})};
    const frame={isDetached:()=>false,evaluate:async()=>1,evaluateHandle:async()=>feedbackHandle(monitor)};
    Object.assign(page,{frames:()=>[frame],mainFrame:()=>frame,isClosed:()=>false});
    const traffic=observeTraffic(page);
    const step={step_id:'one',actions:[{kind:'click'}]};
    const h={observer:join(__dirname,'../../explore-chrome/scripts'),required_steps:{one:'strict'}};
    const window=await beginWindow(h,page,{},step,{},traffic);
    await window.mark('observe');
    await window.mark('click');
    if (mode==='normal') assert.deepEqual(window.mainDocument(),{frame_index:0,timeOrigin:1});
    if (mode==='confirm') page.emit('dialog',{type:()=>mode});
    const row=await window.finish(window.blocked());
    assert.equal(row.monitoring.feedback.status,mode==='normal'?'clear':'partial',mode);
    if (mode!=='normal') assert.equal(row.monitoring.verdict,'insufficient');
    if (mode==='confirm') {
      assert.equal(row.findings[0].status,'pending');
      assert.equal(row.signals.native.type,mode);
      assert.equal(window.blocked(),true);
      page.emit('close');
    }
    traffic.stop();
  }
});

test('same-page redirects and response/terminal timestamps survive three windows without replay',()=>{
  const page=new EventEmitter(),other=new EventEmitter(),traffic=observeTraffic(page);
  function request(owner=page) {
    return {frame:()=>({page:()=>owner}),method:()=> 'GET',failure:()=>({errorText:'ABORTED'})};
  }
  const first=request(),next=request(),none=request(),foreign=request(other);
  next.redirectedFrom=()=>first;
  const respond=(req,status)=>page.emit('response',{request:()=>req,status:()=>status});
  traffic.open('A');
  for (const req of [first,foreign,next,none]) page.emit('request',req);
  respond(first,302);
  const sealed=traffic.end();
  assert.equal(sealed.length,3);
  assert.equal(typeof sealed[0].response_at,'string');
  traffic.open('B');
  page.emit('requestfinished',first);
  respond(foreign,200);
  respond(next,200);
  page.emit('requestfailed',none);
  const late=traffic.late();
  assert.deepEqual(late.map(x=>[x.request_index,x.http_status,x.transport,!!x.response_at,!!x.ended_at]),[
    [1,302,'finished',false,true],[2,200,'pending',true,false],[3,null,'cancelled',false,true]]);
  assert.deepEqual(traffic.end(),[]);
  traffic.open('C');
  next.failure=()=>({errorText:'Connection closed'});
  page.emit('requestfailed',next);
  const [terminal]=traffic.late();
  assert.deepEqual([terminal.source_step_id,terminal.request_index,terminal.http_status,terminal.transport],
    ['A',2,200,'failed']);
  assert.equal(typeof terminal.ended_at,'string');
  assert.equal(terminal.response_at,undefined);
  assert.equal(late[1].transport,'pending');
  assert.equal(sealed[1].http_status,null);
  traffic.end();
  traffic.stop();
});

test('a typed success is only a note after same-object verification and never proves an action',async()=>{
  const {beginWindow,reviewSuccess}=require('../scripts/interactive_monitor.cjs');
  const page=new EventEmitter(),traffic=observeTraffic(page);
  let tick=1;
  const frame={isDetached:()=>false,evaluate:async()=>1,evaluateHandle:async(_,rules)=>{
    const channel=rules.findIndex(rule=>rule.kind==='success');
    assert.ok(channel>=0);
    assert.equal(rules[channel].selector,'.next-message-success,.el-message--success,.ant-message-success');
    const monitor={started_ms:0,baseline:[],read:async()=>({closed:true,
      events:[{node:1,text:'Notice',visible:true,at_ms:5,channel}]}),
      mark:()=>tick++,stop:()=>({ended_ms:20,limits:[]})};
    return feedbackHandle(monitor);
  }};
  Object.assign(page,{frames:()=>[frame],mainFrame:()=>frame,isClosed:()=>false});
  const step={step_id:'one',actions:[{kind:'click'}]};
  const h={observer:join(__dirname,'../../explore-chrome/scripts'),required_steps:{}};
  const window=await beginWindow(h,page,{},step,{},traffic);
  await window.mark('observe');
  await window.mark('click');
  const raw=await window.finish(false);
  traffic.stop();
  assert.equal(raw.findings[0]?.status,'pending');
  const at=n=>new Date(n).toISOString();
  const evidence={started_at:at(4),ended_at:at(6)};
  const check={actor:'playwright',phase:'after',passed:true,at:at(8)};
  for (const actor of ['chrome-devtools-mcp','midscene']) {
    for (const time of [2,5,6,8]) {
      const row={...structuredClone(raw),actions:[{dispatched:true,evidence:{...evidence,actor}}],
        checks:[check,{...check,at:at(time)}]};
      reviewSuccess(row);
      assert.equal(row.monitoring.feedback.status,time<6?'detected':'clear',actor);
      assert.equal(row.findings[0].status,time<6?'pending':'note',actor);
    }
  }
  for (const fault of ['unknown','object','read','stop','before','mixed','late-baseline','no-write',null]) {
    const row={...structuredClone(raw),object_ref:'Item',actions:[{dispatched:true,evidence,write:'approve'}],
      checks:[{...check},{...check,phase:'before',at:at(fault==='late-baseline'?5:3)}],
      write:{outcome:'accepted',subject:'Item'}};
    if (fault==='no-write') {
      delete row.actions[0].write;
      row.write=null;
      row.checks[1].at=at(7);
    }
    if (fault==='unknown') row.write.outcome='unknown';
    if (fault==='object') row.write.subject='other';
    if (fault==='read') row.checks[0].passed=false;
    if (fault==='stop') row.stop='stopped';
    if (fault==='before') row.signals.feedback[0].events[0].at_ms=1;
    if (fault==='mixed') row.findings.push({source:'技术异常',status:'pending'});
    reviewSuccess(row);
    assert.equal(row.findings[0].status,fault && fault!=='mixed'?'pending':'note',fault);
    assert.equal(row.monitoring.feedback.status,fault && fault!=='mixed'?'detected':'clear',fault);
    assert.equal(row.monitoring.feedback.events,1);
  }
});


for (const order of ['toast first','error first']) {
  test('native sample keeps the unique new toast and independent error: '+order,async()=>{
    const {beginWindow}=require('../scripts/interactive_monitor.cjs');
    for (const mode of ['ordinary','forbidden','duplicate','foreign','before','dialog','bound','refusal']) {
      const page=new EventEmitter();
      let tick=1,send,captures=0;
      const monitor={baseline:[],started_ms:0,read:()=>new Promise(resolve=>{send=resolve;}),
        mark:()=>tick++,stop:()=>{send({closed:true,events:[]});return {ended_ms:++tick,limits:[]};}};
      const frame={isDetached:()=>false,evaluate:async()=>1,evaluateHandle:async()=>feedbackHandle(monitor)};
      Object.assign(page,{frames:()=>[frame],mainFrame:()=>frame,isClosed:()=>false});
      const traffic=observeTraffic(page);
      const h={observer:join(__dirname,'../../explore-chrome/scripts'),
        required_steps:mode==='forbidden'?{one:'no errors'}:{}};
      const step={step_id:'one',actions:[{id:'approve',kind:'click',write:'delete'}]};
      const window=await beginWindow(h,page,{},step,{describeFeedback:text=>text},traffic);
      await window.mark('observe');
      await window.mark('click','approve');
      const invoked=Date.now()-50;
      const toast={node:1,text:'删除成功',channel:2,in_dialog:mode==='dialog',
        source:mode==='foreign'?'another':null};
      const error={node:2,text:mode==='refusal'?'删除已回滚':'侧栏刷新失败',channel:0,in_dialog:false,
        source:['bound','refusal'].includes(mode)?'approve':null};
      const batch=order==='toast first'?[toast,error]:[error,toast];
      if (mode==='duplicate') batch.push({...toast,node:3,channel:1});
      const events=batch.map(item=>({...item,visible:true,at_ms:tick++,
        wall_ms:item===toast && mode==='before'?invoked-1:invoked+tick}));
      send({events});
      await new Promise(resolve=>setImmediate(resolve));
      let row;
      try {
        const ready=window.sampleReceipt('approve',invoked,null,text=>text==='删除成功',async()=>{captures++;},65);
        if (['duplicate','foreign','before','dialog'].includes(mode)) {
          await assert.rejects(ready,/E_INTERACTIVE_RECEIPT_WINDOW/,mode);
          assert.equal(captures,0,mode);
        } else {
          assert.deepEqual(await ready,{frame_index:0,event_index:batch.indexOf(toast)},mode);
          assert.equal(captures,1,mode);
        }
      } finally {row=await window.finish(false);traffic.stop();}
      const index=batch.indexOf(error),observed=row.signals.feedback[0].events[index];
      assert.equal(observed.text,error.text);
      assert.equal(observed.wall_ms,events[index].wall_ms);
      assert.equal(observed.receipt_origin,error.source?'action':'unbound');
      assert.equal(row.findings.find(f=>f.event_index===index).status,mode==='forbidden'?'failed':'pending');
    }
  });
}

for (const event of ['close','dialog']) for (const mode of ['before','notice','missing','gap','conflict','passed','complete'])
for (const late of ['error','success','local-check']) {
  test('window freezes the native prefix: '+event+'/'+mode+'/'+late,async()=>{
    const {beginWindow}=require('../scripts/interactive_monitor.cjs');
    const {pairedRead,readNative}=require('../scripts/interactive_native.cjs');
    const page=Object.assign(new EventEmitter(),{frames:()=>[],isClosed:()=>false});
    const traffic=observeTraffic(page),calls=[];
    const step={step_id:'S',actions:[{id:'tap',write:'save'}],checks:['notice','title'],
      result_checks:[{id:'notice',expected:'Saved',wait:'receipt',source:'midscene-receipt'},
        {id:'title',expected:'A',wait:'direct'}]};
    const h={observer:join(__dirname,'../../explore-chrome/scripts'),required_steps:{}};
    const window=await beginWindow(h,page,{},step,{},traffic);
    let guard=0;
    const pair=pairedRead(step,()=>{},async()=>{
      ++guard;
      if ((mode==='before' && guard===2) || (mode==='complete' && guard===4)) await interrupt();
    });
    const before={phase:'before',id:'ready',passed:true};
    const row={step_id:'S',object_ref:'A',checks:[before],actions:[{...step.actions[0],
      dispatched:true,evidence:{receipt:{ref:'write-A'}}}]};
    let release,read;
    const interrupt=()=>new Promise(resolve=>{
      release=resolve;
      page.emit(event,{type:()=>'alert'});
    });
    const pending=mode==='notice'?'notice':mode==='complete'?null:'title';
    const actor={async captureReceipt(){calls.push('capture');},async verify(spec){
      const [c]=spec.result_checks;
      calls.push(c.id);
      if(c.id===pending && late!=='local-check'){
        await interrupt();
        if(late==='error')throw Error('E_MIDSCENE_AUTHORITY');
      }
      const base={result_id:c.id,expected:c.expected};
      const gap=c.id==='notice' && mode==='gap', conflict=c.id==='notice' && mode==='conflict';
      return {object_id:'A',verification_actor:'midscene',
        results:[gap?{...base,status:'unreadable',reason:'no value'}:{...base,
          actual:conflict?'Rejected':c.expected,status:conflict?'mismatch':'passed',evidence:{file:c.id+'.json'}}],
        native_trace:gap?[]:['aiQuery','aiAssert'].map(tool=>({result_id:c.id,tool}))};
    }};
    const input={step,row,pair,actor,subject:()=>'A',checkPermission(){},signal:window.signal,
      async checkPartial(items){if(late==='local-check' && items.some(c=>c.id===pending && c.actual!==null))await interrupt();}};
    if(mode!=='missing') await pair.capture(input);
    await assert.rejects(window.guard(()=>read=readNative(input)),/E_INTERACTIVE_PAGE_BLOCKED/);
    await window.finish(true,null,row.actions,false);
    traffic.stop();
    const file=join(mkdtempSync(join(tmpdir(),'interrupted-')),'step.json');
    const fs=require('node:fs');
    fs.writeFileSync(file,JSON.stringify(row));
    const sealed=JSON.parse(fs.readFileSync(file,'utf8'));
    release();
    await read.catch(()=>{});
    assert.deepEqual(sealed.checks.map(c=>c.id),['ready','notice','title']);
    const proof=sealed.native_readback;
    const [notice,title]=proof.results;
    const expected={
      before:['not-run','not-run',null,['capture']],
      notice:['unreadable','not-run',null,['capture','notice']],
      missing:['not-run','unreadable',null,['title']],
      gap:['unreadable','unreadable',null],
      conflict:['mismatch','unreadable','Rejected'],
      passed:['passed','unreadable','Saved'],
      complete:['passed','passed','Saved']
    }[mode];
    assert.deepEqual([notice.status,title.status,sealed.checks[1].actual],expected.slice(0,3));
    assert.deepEqual(calls,expected[3]??['capture','notice','title']);
    assert.equal(sealed.checks[2].actual,mode==='complete'?'A':null);
    if(mode==='missing') assert.match(notice.reason,/即时帧/);
    if(mode==='gap') assert.equal(notice.reason,'no value');
    if(expected[2]) assert.equal(notice.evidence.file,'notice.json');
    else assert.equal(notice.evidence,undefined);
    if(mode!=='complete') assert.equal(title.evidence,undefined);
    assert.equal(proof.action_receipt_ref,'write-A');
    assert.deepEqual(proof.native_trace.map(t=>t.result_id),mode==='complete'?['notice','notice','title','title']:
      expected[2]?['notice','notice']:[]);
    assert.deepEqual(JSON.parse(JSON.stringify(row)),sealed);
  });
}

test('paired dispatch tolerates a missed prompt but stops on conflicting ownership or timing',async()=>{
  const {beginWindow}=require('../scripts/interactive_monitor.cjs');
  const {pairedRead,readNative}=require('../scripts/interactive_native.cjs');
  for(const mode of ['duplicate','after','action','foreign','early','future','lost','timeout','normal']){
    const page=new EventEmitter(),calls=[];
    let now=1,send;
    const monitor={baseline:[],started_ms:0,read:()=>new Promise(resolve=>{send=resolve;}),
      mark:()=>now++,stop:()=>{send({closed:true,events:[]});return {ended_ms:++now,limits:[]};}};
    const frame={isDetached:()=>false,evaluate:async()=>1,evaluateHandle:async()=>feedbackHandle(monitor)};
    Object.assign(page,{frames:()=>[frame],mainFrame:()=>frame,isClosed:()=>false});
    const traffic=observeTraffic(page);
    const h={observer:join(__dirname,'../../explore-chrome/scripts'),required_steps:{}};
    const step={step_id:'one',actions:[{id:'tap',kind:'click',write:'save'}],checks:['notice','title'],
      result_checks:[{id:'notice',expected:'Saved',wait:'receipt',source:'midscene-receipt'},
        {id:'title',expected:'A',wait:'direct'}]};
    const window=await beginWindow(h,page,{},step,{},traffic);
    await window.mark('observe');
    await window.mark('click','tap');
    const invoked=Date.now()-50;
    const event=(node,visible=true)=>({node,text:'Saved',visible,channel:1,at_ms:now++,
      source:mode==='foreign'?'other':null,wall_ms:invoked+(mode==='early'?-1:mode==='future'?5000:1)});
    const flush=()=>new Promise(resolve=>setImmediate(resolve));
    if(mode!=='timeout')send({events:mode==='duplicate'?[event(1),event(2)]:[event(1)]});
    await flush();
    if(mode==='action')await window.mark('other');
    const actor={async captureReceipt(){
      calls.push('capture');
      if(mode==='after'||mode==='lost')send({events:[mode==='lost'?event(1,false):event(2)]});
      await flush();
    },async discardReceipt(){calls.push('discard');},async verify(spec){
      const [c]=spec.result_checks;
      calls.push(c.id);
      return {verification_actor:'midscene',object_id:'A',native_trace:[],
        results:[{result_id:c.id,expected:c.expected,status:'not-run'}]};
    }};
    const pair=pairedRead(step,()=>{},window.checkReceiptDocument);
    const row={step_id:'one',object_ref:'A',checks:[],actions:[{...step.actions[0],dispatched:true,evidence:{receipt:{ref:'write-A'}}}]};
    const input={actor,step,row,subject:()=>'A',checkPermission:()=>{},pair};
    try {
      const run=async()=>{
        await pair.sample(()=>window.sampleReceipt('tap',invoked,null,t=>t==='Saved',()=>pair.capture(input),40),actor,input.checkPermission);
        await readNative(input);
      };
      if(['timeout','lost','normal'].includes(mode))await run();
      else await assert.rejects(run,/E_INTERACTIVE_RECEIPT_WINDOW/,mode);
      assert.deepEqual(calls,({normal:['capture','notice','title'],timeout:['title'],lost:['capture','discard','title'],
        after:['capture','discard']})[mode]??[],mode);
    } finally {await window.finish(false);traffic.stop();}
  }
});

test('native sample belongs to the live signal, not a later matching message',async()=>{
  const {beginWindow}=require('../scripts/interactive_monitor.cjs');
  for (const mode of ['current','lost','expired','replaced','reloaded','old-node','late','no-view','stale-clock',
      'before-reload','before-drop','blank-reload','no-arm','wrong-arm','old-unrelated','old-gone','old-visible']) {
    const page=new EventEmitter();
    let tick=1,send,drop,origin=1,captures=0;
    const baseline=mode.startsWith('old-')?[{node:1,text:'Saved',visible:true,channel:1}]:[];
    const frame={isDetached:()=>false,evaluate:async()=>origin,evaluateHandle:async()=>{
      let drain;
      return feedbackHandle({baseline,started_ms:0,read:()=>new Promise((resolve,reject)=>{send=drain=resolve;drop=reject;}),
        mark:()=>['no-view','blank-reload'].includes(mode)?null:tick++,
        stop:()=>{drain({closed:true,events:[]});return {ended_ms:++tick,limits:[]};}});
    }};
    Object.assign(page,{frames:()=>[frame],mainFrame:()=>frame,isClosed:()=>false});
    const traffic=observeTraffic(page);
    const h={observer:join(__dirname,'../../explore-chrome/scripts'),required_steps:{}};
    const step={step_id:'one',actions:[{kind:'click',write:'approve'}]};
    const window=await beginWindow(h,page,{},step,{},traffic);
    const invoked=Date.now()-(mode==='stale-clock'?13000:50);
    const event=(node=1,visible=true)=>({node,text:'Saved',visible,channel:1,at_ms:tick++,wall_ms:invoked+2});
    const settle=()=>new Promise(resolve=>setImmediate(resolve));
    await window.mark('observe');
    await window.mark('click',mode==='no-arm'?null:mode==='wrong-arm'?'different':'approve');
    if (['before-reload','blank-reload'].includes(mode)) {
      origin++;
      page.emit('framenavigated',frame);
      await settle();
    } else if (mode==='before-drop') {
      drop(Error('monitor lost'));
      await settle();
    } else if (mode==='old-unrelated') {
      send({events:[{...event(2),text:'Processing'}]});
      await settle();
    } else if (mode==='old-visible' || mode==='old-gone') {
      send({events:mode==='old-gone'?[event(1,false),event(2)]:[event(2)]});
      await settle();
    } else if (!['late','no-view'].includes(mode)) {
      send({events:mode==='expired'?[event(),event(1,false)]:[event()]});
      await settle();
    }
    const capture=async()=>{
      captures++;
      if (mode==='lost' || mode==='replaced')
        send({events:mode==='lost'?[event(1,false)]:[event(1,false),event(2)]});
      if (mode==='reloaded') origin++;
      await settle();
    };
    try {
      const ready=window.sampleReceipt('approve',invoked,null,text=>text==='Saved',capture,65);
      if (['current','no-view','old-gone'].includes(mode)) {
        const signal=await ready;
        assert.deepEqual(signal,mode==='no-view'?null:{frame_index:0,event_index:mode==='old-gone'?1:0},mode);
        assert.equal(captures,1);
        // A message can disappear during review, after the original sample is complete.
        send({events:[event(1,false)]});
      } else {
        await assert.rejects(ready,/RECEIPT/,mode);
        if (mode==='late') send({events:[event()]});
        await settle();
        assert.equal(captures,['lost','replaced','reloaded'].includes(mode)?1:0,mode);
      }
    } finally {await window.finish(false);traffic.stop();}
  }
});

test('receipt-window reacts to fresh visible feedback, never to old, expired or stopped signals',async()=>{
  const {beginWindow}=require('../scripts/interactive_monitor.cjs');
  for (const mode of ['immediate','delayed','expired','silent','late','blocked','closed','no-mark','lost']) {
    const page=new EventEmitter();
    let tick=1,send;
    const baseline=[{node:1,text:'old',visible:true,channel:1}];
    const observer={baseline,started_ms:0,read:()=>new Promise(resolve=>{send=resolve;}),
      mark:()=>mode==='no-mark'?null:tick++,stop:()=>{send({closed:true,events:[]});return {ended_ms:++tick,limits:[]};}};
    const frame={isDetached:()=>false,evaluate:async()=>1,evaluateHandle:async()=>feedbackHandle(observer)};
    Object.assign(page,{frames:()=>[frame],mainFrame:()=>frame,isClosed:()=>false});
    const traffic=observeTraffic(page);
    const h={observer:join(__dirname,'../../explore-chrome/scripts'),required_steps:{}};
    const step={step_id:'one',actions:[{kind:'click',write:'approve'}]};
    const window=await beginWindow(h,page,{},step,{},traffic);
    await window.mark('observe');
    const event=(node,extra={})=>({node,text:'private',visible:true,channel:1,at_ms:tick++,wall_ms:120,...extra});
    const old=event(2);
    await window.mark('click');
    send({events:[old,event(3,{wall_ms:99}),event(4,{channel:5}),event(5,{source:'another'})]});
    await new Promise(resolve=>setImmediate(resolve));
    if (mode==='immediate' || mode==='lost') send({events:[event(6)]});
    if (mode==='expired') send({events:[event(6),event(6,{visible:false})]});
    const pending=window.waitReceipt('approve',100,70);
    if (mode==='delayed') setTimeout(()=>send({events:[event(6)]}),20);
    if (mode==='blocked') page.emit('dialog',{type:()=>'confirm'});
    if (mode==='closed') page.emit('close');
    const signal=await pending;
    if (mode==='late') send({events:[event(6)]});
    if (mode==='lost') {
      send({events:[event(6,{visible:false})]});
      await new Promise(resolve=>setImmediate(resolve));
    }
    if (['immediate','delayed','lost'].includes(mode)) {
      assert.deepEqual(signal,{frame_index:0,event_index:4},mode);
      assert.equal(!!await window.visibleReceipt(signal,'start'),mode!=='lost');
    } else assert.equal(signal,null,mode);
    const row=await window.finish(window.blocked());
    if (mode==='blocked') page.emit('close');
    else if (mode!=='closed') assert.ok(Number.isFinite(row.signals.feedback[0].coverage.ended_ms),mode);
    assert.ok(!JSON.stringify(row).includes('private'));
    traffic.stop();
  }
});


test('receipt selection distinguishes modal membership and background status from write feedback',async()=>{
  const {beginWindow}=require('../scripts/interactive_monitor.cjs');
  for (const mode of ['dialog','nested','busy','generic','bound','error','unbound-toast','sample','sample-notification','sample-busy','simultaneous','component','rejected','unsafe','login']) {
    const page=new EventEmitter(),nodes=[];
    let refresh;
    const query=selector=>nodes.filter(n=>n.matches(selector));
    global.document={querySelectorAll:query,addEventListener(){},removeEventListener(){}};
    global.MutationObserver=class {constructor(fn){refresh=fn;} observe(){} disconnect(){}};
    const frame={isDetached:()=>false,evaluate:async()=>1,evaluateHandle:async(fn,params)=>feedbackHandle(fn(params))};
    Object.assign(page,{frames:()=>[frame],mainFrame:()=>frame,isClosed:()=>false});
    const traffic=observeTraffic(page);
    const h={observer:join(__dirname,'../../explore-chrome/scripts'),required_steps:{}};
    const step={step_id:'one',actions:[{id:'approve',kind:'click',write:'save'}]};
    const raw='Business refusal '+'.'.repeat(250);
    const cancelled=['rejected','unsafe','login'].includes(mode);
    const poc=cancelled?{stopped:()=>mode==='unsafe',clean:async()=>{}}:undefined;
    if (mode==='login') step.credential_entry=true;
    const window=await beginWindow(h,page,{},step,{},traffic,poc);
    const dialog={matches:s=>s.includes('[role="dialog"]')};
    function add(selector,text,source=null,parent=null) {
      const element={innerText:text,checkVisibility:()=>true,getClientRects:()=>[{}],
        getAttribute:k=>k==='data-action-id'?source:null,
        matches:s=>s.split(',').includes(selector) || mode==='dialog' && text==='Confirm?' && dialog.matches(s),
        closest:s=>element.matches(s)?element:parent?.matches(s)?parent:null};
      nodes.push(element);
      refresh();
    }
    try {
      await window.mark('observe');
      await window.mark('click');
      const invoked=Date.now();
      if (mode==='dialog') add('.message','Confirm?','approve');
      if (mode==='nested') {
        add('.message','Confirm?','approve',dialog);
        add('.next-message-error','Problem',null,dialog);
      }
      if (mode==='busy') add('[role="status"]','Working');
      if (mode==='generic' || mode==='unbound-toast' || mode==='sample') add('.toast','Transient');
      if (mode==='sample-notification') add('.notification','Transient');
      if (mode==='sample-busy') add('[role="status"]','Working');
      if (['simultaneous','component'].includes(mode)) add('.toast','Transient');
      if (mode==='bound' || mode==='simultaneous') add('.message','Reply','approve');
      if (mode==='component') add('.next-message-success','Received');
      if (mode==='error') add('.next-message-error','Problem');
      if (cancelled) add('.next-message-error',raw);
      const candidates=[];
      const pending=window.waitReceipt('approve',invoked,mode==='unbound-toast'?120:1500,ref=>candidates.push(ref),
        mode.startsWith('sample') ? text=>text==='Transient' : undefined);
      await new Promise(resolve=>setImmediate(resolve));
      if (['dialog','nested','busy','generic'].includes(mode)) add('.next-message-success','Received');
      if (mode==='sample-busy') add('.notification','Transient');
      const ref=await pending;
      if (mode==='sample-notification') {
        nodes.pop();
        refresh();
        await new Promise(resolve=>setImmediate(resolve));
      }
      const row=await window.finish(cancelled);
      const events=row.signals.feedback[0].events;
      if (mode==='sample-notification') {
        assert.equal(events.length,2);
        assert.equal(events[1].change,'removed');
        assert.ok(Number.isSafeInteger(events[1].wall_ms) && events[1].wall_ms>=events[0].wall_ms);
      }
      if (cancelled) {
        assert.equal(row.signals.termination,'cancelled');
        if (mode==='rejected') assert.equal(events[0].text,raw);
        else assert.ok(!JSON.stringify(events).includes('Business refusal'));
      }
      assert.deepEqual(candidates,['generic','unbound-toast','simultaneous','component'].includes(mode)
        ?[{frame_index:0,event_index:0}]:[],mode);
      if (mode==='unbound-toast') assert.equal(ref,null);
      else assert.deepEqual(ref,{frame_index:0,event_index:mode==='sample-notification'?0:events.length-1},mode);
      assert.equal(events[0].in_dialog,['dialog','nested'].includes(mode),mode);
      if (mode==='nested') assert.equal(events[1].in_dialog,true);
      // Removal timestamps delimit a visible notice, never a second finding.
      assert.equal(row.findings.length,events.filter(e=>e.visible).length);
      if (mode==='nested') assert.match(row.findings[1].impact,/error/);
      assert.ok(!JSON.stringify(events).includes('Confirm?'));
    } finally {
      traffic.stop();
      delete global.document;
      delete global.MutationObserver;
    }
  }
});


test('an independently verified write receipt precedes later navigation',()=>{
  const {reviewSuccess}=require('../scripts/interactive_monitor.cjs');
  const at=n=>new Date(n).toISOString();
  for (const mode of ['valid','pre','missing','read','mixed','wrong','timing','modal','partial','old','foreign']) {
    const view={actions:[{at_ms:1},{at_ms:3},{at_ms:8}],channels:[{kind:'success'}],
      events:[{at_ms:mode==='pre'?2:4,visible:true,node:1,channel:0,text:'Received',wall_ms:4,
        in_dialog:mode==='modal',receipt_origin:mode==='foreign'?'other':'unbound'}],
      receipt_start_ms:5,receipt_end_ms:mode==='timing'?9:6};
    if (mode==='old') delete view.events[0].receipt_origin;
    const row={monitoring:{feedback:{status:'detected'}},object_ref:'item',
      actions:[{id:'save',write:'submit',dispatched:true,evidence:{started_at:at(3),ended_at:at(4)}},
        {dispatched:true,evidence:{started_at:at(8),ended_at:at(9)}}],
      write:{outcome:'accepted',subject:'item',action_id:'save',id:'submit',
        traffic:[{write:'submit',transport:'finished',http_status:200,accepted:mode!=='missing'}]},
      checks:[{phase:'before',at:at(2),actor:'playwright',passed:true},
        {phase:'after',at:at(10),actor:'playwright',passed:mode!=='read'}],
      images:[{point:'receipt',object_ref:'item',full_page:true,onsite:{decision:'verified'},
        captured_at:at(5),completed_at:at(6),feedback_ref:{frame_index:0,event_index:mode==='wrong'?1:0}}],
      signals:{feedback:[view]},findings:[{source:'网页提示',status:'pending',frame_index:0,event_index:0}]};
    if (mode==='partial') row.monitoring.verdict='note';
    if (mode==='mixed') row.findings.push({source:'技术异常',status:'pending'});
    reviewSuccess(row,3);
    assert.equal(row.findings[0].status,['valid','mixed','partial'].includes(mode)?'note':'pending',mode);
  }
});

test('a consent-bound automatic save cannot claim a write without fresh independent proof',()=>{
  const output=mkdtempSync(join(tmpdir(),'auto-save-'));
  const h={stage:'midscene',output,scope:{writes:['edit']},run_id:'isolated',model_decision:{decisions:[]}};
  assert.throws(()=>claimWrite(h,{kind:'fill',id:'input',write:'edit'},'Draft'),/E_INTERACTIVE_/);
  assert.deepEqual(require('node:fs').readdirSync(output),[]);
});

test('link recipient proof by current group or an independently verified recipient version',async()=>{
  const {effectGuard}=require('../scripts/effect_guard.cjs');
  const writes=['submit','approve','send'],subject='Task 007',url='https://example.invalid/';
  const page={url:()=>url},states=['draft','pending','approved'];
  const decisions=writes.map((effect,i)=>({step_id:'s'+i,allowed:true,scope:{effect,count:1,environment:'test',
    entry:url,object:'current-task',account:'operator',recipients:'recipient-ref',project:'sample'}}));
  const handoff={model_decision:{decisions},scope:{writes,environment:'test'}};
  for (const variant of ['missing','ok','visible','accepted-version','unbound','version-changed','group-changed',
    'time','account','recipients','duplicate','rollback','wrong-page','delete']) {
    const host={subject:()=>subject,effectFields:async({scope,phase})=>{
      const i=writes.indexOf(scope.effect);
      function field(id,expected,actual=expected){
        return {kind:'text',expected,ref:scope[id],source:'sample mapping',
          locator:{page:()=>i===1 && variant==='wrong-page'?{}:page,
            count:async()=>variant==='duplicate' && i===1 && id==='object'?2:1,
            isVisible:async()=>true,innerText:async()=>actual}};
      }
      return {object:field('object',subject),account:field('account','Creator',i===1 && variant==='account'?'Other':'Creator'),
        identity:field('identity','10:02',i===1 && variant==='time'?'10:12':'10:02'),
        state:field('state',states[i],variant==='rollback' && i===2?'pending':states[i]),
        ...((!i && (phase==='before' || variant==='accepted-version') || ['visible','group-changed'].includes(variant)) &&
          {recipients:field('recipients','Group',variant==='recipients' || i && variant==='group-changed'?'Different':'Group')}),
        ...((i || phase==='after' || !['accepted-version','unbound'].includes(variant)) &&
          !['missing','visible'].includes(variant) && {recipient_version:{...field('recipient_version',
            variant==='version-changed' && i===2?'revision-2':'revision-1'),ref:scope.recipients}})};
    }};
    const guard=effectGuard({handoff,host,page,readChecks,validate:async()=>{},plan:{linked_call:{}}});
    let claims=0;
    async function run(){
      for(const [i,decision] of decisions.entries()){
        const row={object_ref:subject},action={id:'a'+i,write:variant==='delete' && !i?'delete':writes[i]};
        const step={step_id:decision.step_id,actions:[action],effect_guard:{state:states[i]},permission:decision.scope};
        const proof=await guard.verify(row,step,action,'before');
        if(i && variant!=='visible') {
          assert.equal(proof.recipients_from,'s0');
          assert.equal(proof.fields.recipient_version.passed,true);
        }
        assert.deepEqual(proof.remaining,writes.slice(i));
        guard.claim(action.write);
        claims++;
        await guard.verify(row,step,action,'before');
        if(!i) await guard.verify(row,step,action,'after');
      }
    }
    const success=['ok','visible','accepted-version'].includes(variant);
    if(success) await run();
    else await assert.rejects(run(),/E_INTERACTIVE_EFFECT_/);
    assert.equal(claims,success?3:['rollback','version-changed'].includes(variant)?2:['delete','recipients'].includes(variant)?0:1,variant);
  }
});

test('refused POC field provenance never enters a partially recorded write check',async()=>{
  const {effectGuard}=require('../scripts/effect_guard.cjs');
  const page={url:()=> 'https://example.invalid/'},step_id='draft',subject='Task';
  const scope={entry:page.url(),effect:'edit',count:1,environment:'test',object:'ref',account:'writer'};
  const decision={allowed:true,scope,step_id};
  const handoff={model_decision:{decisions:[decision]},scope:{environment:'test',writes:['edit']}};
  const action={id:'input',kind:'fill',write:'edit'};
  const row={object_ref:subject};
  const host={subject:()=>subject,effectFields:async()=>({object:{locator:{page:()=>page,count:async()=>1},
    ref:'ref',kind:'text',expected:subject,source:'private-fixture'}})};
  const poc={async clean(value){if(JSON.stringify(value).includes('private-fixture'))throw Error('E_PROTECTED');}};
  const guard=effectGuard({handoff,host,page,plan:{},readChecks,poc,validate:async()=>{}});
  await assert.rejects(guard.verify(row,{step_id,permission:scope,actions:[action]},action,'before'),/E_PROTECTED/);
  assert.equal(JSON.stringify(row).includes('private-fixture'),false);
});


test('a missing display cannot mask a failed precondition or substitute for a read',async()=>{
  const page={}, locator={page:()=>page,count:()=>0};
  const caption={locator,id:'title',label:'Title',kind:'contains',expected:'Ready'};
  const step={required_for_next:['state'],checks:['title','state']};
  const read=(overrides={},plan=step,phase='after')=>readChecks(page,[{...caption,...overrides}],phase,plan);
  assert.equal((await read())[0].passed,false);
  assert.equal((await read({kind:'visible',expected:true}))[0].passed,false);
  await assert.rejects(read({},step,'before'),/AMBIGUOUS/);
  for (const fields of [{private:true},{kind:'enabled',expected:true},{kind:'value'},
      {kind:'visible',expected:false},{locator:{...locator,count:()=>2}}])
    await assert.rejects(read(fields),/AMBIGUOUS/);
  for (const options of [{credential_entry:true},{expected_rejection:{rejected:'title'}},
      {required_for_next:['title']},{required_for_next:[]}])
    await assert.rejects(read({},{...step,...options}),/AMBIGUOUS/);
  await assert.rejects(read({locator:{...locator,page:()=>({})}}),/BINDING/);
  await assert.rejects(read({locator:{...locator,count(){throw Error('lost')}}}),/lost/);
  await assert.rejects(read({locator:{...locator,count:()=>1,isVisible:()=>undefined}}),/AMBIGUOUS/);
});

// A site may require stricter semantics than HTTP success.
test('a conflicting or unclassified receipt cannot settle through a positive adapter claim',async()=>{
  const {settleWrite}=require('../scripts/interactive.cjs');
  const decideReceipt=s=>s==='clean'?'accepted':s==='collision'?'conflict':s;
  for(const state of ['clean','collision','missing','rejected','invalid','unexpected field']){
    const page=new EventEmitter(),frame={page:()=>page};
    const traffic=observeTraffic(page,()=>({write:'save',decideReceipt}));
    traffic.open('step');traffic.start('save');
    const req={frame:()=>frame,method:()=>'POST',url:()=>'https://example.invalid/save',postData:()=>''};
    page.emit('request',req);
    page.emit('response',{request:()=>req,status:()=>200,text:async()=>state,json:async()=>({success:true})});
    page.emit('requestfinished',req);
    await traffic.flush();
    const rows=traffic.end();
    traffic.stop();
    assert.equal(rows[0].receipt_state,state==='clean'?'accepted':state==='collision'?'conflict':state==='unexpected field'?'invalid':state);
    assert.equal(settleWrite(rows,[{passed:true}],{outcome:'accepted',actual:'read back'}),
      state==='clean'?'accepted':'unknown');
    assert.equal(JSON.stringify(rows).includes('unexpected field'),false);
  }
});

test('an overlapping unattributed mutation vetoes an otherwise clear response in either order',async()=>{
  for (const order of [['one','other'],['other','one']]){
    const page=new EventEmitter(),frame={page:()=>page};
    const traffic=observeTraffic(page,({body})=>body==='one'?{write:'save',decideReceipt:()=> 'accepted'}:{candidate:'save'});
    traffic.open('step');traffic.start('save');
    for(const key of order){
      const req={frame:()=>frame,method:()=>'POST',url:()=>'https://example.invalid/save',postData:()=>key};
      page.emit('request',req);
      page.emit('response',{request:()=>req,status:()=>200,text:async()=>'{}'});
      page.emit('requestfinished',req);
      await traffic.flush();
    }
    const rows=traffic.writes('save');
    traffic.end();traffic.stop();
    assert.equal(rows.length,1);
    assert.equal(rows[0].receipt_state,'ambiguous');
    assert.notEqual(rows[0].accepted,true);
  }
});

for (const outcome of ['disconnected','accepted','unknown']) test('spent effect survives new run, account and action names: '+outcome,()=>{
  const project=mkdtempSync(join(tmpdir(),'project-'));
  const handoff=(run,account,write,stage)=>{
    const output=join(project,'运行',run);
    require('node:fs').mkdirSync(output,{recursive:true});
    return {project,output,run_id:run,stage,scope:{environment:'test',account,writes:[write],
      write_targets:{[write]:{object:'temp.'+run,effect:'create'}}}};
  };
  const first=handoff('r1','Alice','insert-a','explore-chrome');
  const action={id:'commit',write:'insert-a'};
  const before=a=>({verified:true,phase:'before',action:a.id,write:a.write,remaining:[a.write]});
  claimWrite(first,action,'Case A',before(action));
  if(outcome!=='disconnected')finishWrite(first,action,'Case A',outcome);
  for(const stage of ['midscene','explore-chrome']){
    const next=handoff('r2-'+stage,'Bob','create-b',stage);
    const alias={id:'redo',write:'create-b'};
    assert.throws(()=>claimWrite(next,alias,'Case A',before(alias)),/E_INTERACTIVE_EFFECT_SPENT/);
    assert.equal(require('node:fs').readdirSync(next.output).length,0);
  }
  claimWrite(handoff('fresh','Bob','insert-a','explore-chrome'),action,'Case B',before(action));
});

test('an unfinished response body cannot trap a write or decide it after timeout',{timeout:5500},async()=>{
  const {beginWindow}=require('../scripts/interactive_monitor.cjs');
  const {settleWrite}=require('../scripts/interactive.cjs');
  await Promise.all(['text','json'].map(async kind=>{
    const page=new EventEmitter(),frame={page:()=>page};
    page.frames=()=>[];
    let release,classifications=0;
    const body=new Promise(resolve=>{release=resolve;});
    const traffic=observeTraffic(page,()=>kind==='json'?'create':{
      write:'create',decideReceipt(){classifications++;return 'rejected';}});
    const h={observer:join(__dirname,'../scripts/observer'),required_steps:{}};
    const step={step_id:'create',actions:[{kind:'click',write:'create',id:'create'}]};
    const window=await beginWindow(h,page,{},step,{},traffic);
    traffic.start('create');
    const req={frame:()=>frame,method:()=>'POST',postData:()=>'',url:()=>''};
    page.emit('request',req);
    page.emit('response',{request:()=>req,status:()=>kind==='text'?409:200,[kind]:()=>body});
    if(kind==='text') await traffic.flush();
    else page.emit('requestfinished',req);
    const {signals,monitoring}=await window.finish(true);
    assert.equal(signals.traffic.length,1);
    const [row]=signals.traffic;
    assert.equal(row.transport,kind==='text'?'pending':'finished');
    assert.equal(row.http_status,kind==='text'?409:200);
    assert.equal(row.receipt_state,'missing');
    assert.equal(row.body_timeout,true);
    assert.equal(row.accepted,undefined);
    assert.equal(monitoring.technical.status,'partial');
    assert.match(monitoring.technical.reason,/正文.*超时/);
    for(const outcome of ['rejected','accepted'])
      assert.equal(settleWrite([row],[{passed:true}],{outcome,actual:'Stage'}),'unknown');
    release(kind==='text'?'late':{success:true});
    await new Promise(resolve=>setImmediate(resolve));
    assert.equal(classifications,0);
    assert.deepEqual(traffic.writes('create'),signals.traffic);
    traffic.stop();
  }));
});

test('a separate technical check cannot prove or cancel a business write',()=>{
  const {settleWrite}=require('../scripts/interactive.cjs');
  const proof={outcome:'accepted',actual:'Saved'};
  const traffic=[{transport:'finished',http_status:200}];
  const plan={result_checks:[{id:'saved'},{id:'count',kind:'technical'}]};
  const checks=[{id:'saved',passed:true},{id:'count',passed:false}];
  assert.equal(settleWrite(traffic,checks,proof,plan),'accepted');
  assert.equal(settleWrite(traffic,checks,proof,{...plan,required_for_next:['count']}),'unknown');
  const reversed=checks.map(c=>({...c,passed:!c.passed}));
  assert.equal(settleWrite(traffic,reversed,{...proof,transition:'count'},plan),'unknown');
});
for (const mode of ['single','same batch','early error','noise only','old hidden','repeated','during capture',
    'poc stopped','poc denied','filtered standalone']) {
  test('native receipt history: '+mode,async()=>{
    const {beginWindow}=require('../scripts/interactive_monitor.cjs');
    const page=new EventEmitter();
    let tick=1,send,captures=0;
    const toast={node:1,text:'Saved',channel:2,in_dialog:false,source:null,visible:true};
    const error={...toast,node:2,channel:0,text:'Sidebar refresh failed'};
    const hidden={...toast,text:'',visible:false};
    const fresh={...toast,node:3};
    const monitor={baseline:mode==='old hidden'?[toast]:[],started_ms:0,
      read:()=>new Promise(resolve=>{send=resolve;}),mark:()=>tick++,
      stop:()=>{send({closed:true,events:[]});return {ended_ms:++tick,limits:[]};}};
    const frame={isDetached:()=>false,evaluate:async()=>1,evaluateHandle:async()=>feedbackHandle(monitor)};
    Object.assign(page,{frames:()=>[frame],mainFrame:()=>frame,isClosed:()=>false});
    const traffic=observeTraffic(page);
    const h={observer:join(__dirname,'../scripts/observer'),required_steps:{}};
    const step={step_id:'one',actions:[{id:'save',kind:'click',write:'create'}]};
    const late=mode.startsWith('poc ') || mode==='filtered standalone';
    let stopped=false;
    const poc=mode.startsWith('poc ') ? {stopped:()=>stopped,clean:()=>{throw Error('denied');}}:undefined;
    const window=await beginWindow(h,page,{},step,late?{}:{describeFeedback:text=>text},traffic,poc);
    await window.mark('observe');
    await window.mark('click','save');
    const invoked=Date.now()-100;
    async function publish(...items) {
      send({events:items.map(item=>({...item,at_ms:tick++,wall_ms:invoked+tick}))});
      await new Promise(resolve=>setImmediate(resolve));
    }
    const initial={'single':[toast],'same batch':[error,toast],'early error':[error],'noise only':[error],
      'old hidden':[hidden,fresh],'repeated':[toast,hidden,fresh],'during capture':[toast]}[mode];
    await publish(...(late?[toast]:initial));
    let row;
    try {
      const ready=window.sampleReceipt('save',invoked,null,text=>text==='Saved',async()=>{
        captures++;
        if(mode==='during capture') await publish(hidden,fresh);
      },mode==='noise only'?60:650);
      if(mode==='early error') setImmediate(()=>publish(toast));
      if(['repeated','during capture','noise only'].includes(mode)) {
        await assert.rejects(ready,mode==='noise only'?require('../scripts/interactive_monitor.cjs').ReceiptGap:/E_INTERACTIVE_RECEIPT_WINDOW/);
        assert.equal(captures,mode==='during capture'?1:0);
      } else {
        assert.deepEqual(await ready,{frame_index:0,event_index:mode==='single' || late?0:1});
        if(late) {
          stopped=mode==='poc stopped';
          await publish(hidden,fresh);
        }
        assert.equal(captures,1);
      }
    } finally {row=await window.finish(false);traffic.stop();}
    const events=row.signals.feedback[0].events;
    if(late) {
      assert.ok(!JSON.stringify(row.signals).includes('Saved'));
      assert.deepEqual(events.map(e=>e.receipt_match),[true,undefined,true]);
      const spec={result_checks:[{id:'notice',expected:'Saved',source:'midscene-receipt'},{id:'title'}],
        permission:{effect:'create'},required_for_next:['title']};
      row.native_readback={results:[{result_id:'notice',expected:'Saved',actual:'Saved',status:'passed'}],
        native_trace:[{receipt_frame:{observed_at:new Date(events[0].wall_ms).toISOString()}}]};
      row.checks=[{id:'notice',phase:'after',actual:'Saved',passed:true},{id:'title',phase:'after',passed:true}];
      const {closeReceipt}=require('../scripts/interactive_native.cjs');
      for(const damage of ['change','remove','plain']) {
        const broken=structuredClone(row);
        const last=broken.signals.feedback[0].events.at(-1);
        if(damage==='change') last.receipt_match=false;
        if(damage==='remove') delete last.receipt_match;
        if(damage==='plain') {
          last.text='Saved';
          last.receipt_match=false;
          broken.signals.filtered.at(-1)[3]=false;
        }
        assert.equal(closeReceipt(broken,spec,invoked),true);
      }
      assert.equal(closeReceipt(row,spec,invoked),true);
      assert.equal(require('../scripts/interactive.cjs').settleWrite([],row.checks,
        {outcome:'accepted',transition:'title',actual:'A'},spec),'unknown');
      return;
    }
    if(initial[0]===error) {
      assert.equal(events[0].text,error.text);
      assert.equal(row.findings.find(f=>f.event_index===0).status,'pending');
    }
    if(['repeated','during capture'].includes(mode))
      assert.deepEqual(events.map(item=>item.visible),[true,false,true]);
  });
}
