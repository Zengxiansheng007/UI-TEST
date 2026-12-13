'use strict';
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
    observer:join(child_skill,'scripts'),run_id,files,plan,runner,scope,required_steps:{},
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
