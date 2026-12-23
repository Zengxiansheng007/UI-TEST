'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
const {reviewSuccess}=require('../scripts/interactive_monitor.cjs');
test('same step success, separate 300 ms error and script alert stay independent',()=>{
  const row={monitoring:{feedback:{status:'detected'}},actions:[{dispatched:true,evidence:{ended_at:'07'}}],
    checks:[{phase:'after',actor:'playwright',at:'08',passed:true}],
    signals:{feedback:[{actions:[{at_ms:1},{at_ms:2}],channels:[{kind:'success'},{kind:'error'}],
      events:[{visible:true,at_ms:4,channel:0,text:'已完成'},{visible:true,at_ms:4,channel:1,text:'异常'},
        {visible:false,at_ms:304,channel:1,text:''}]}]},
    findings:[{source:'网页提示',status:'pending',frame_index:0,event_index:0},
      {source:'网页提示',status:'failed',frame_index:0,event_index:1},{source:'技术异常',status:'pending'}]};
  reviewSuccess(row);
  assert.deepEqual(row.findings.map(f=>f.status),['note','failed','pending']);
  assert.equal(row.monitoring.feedback.status,'detected');
});

test('native receipt is evaluated independently of screenshot and network availability',()=>{
  for(const actor of ['midscene','codex']){
    const row={object_ref:'Q',monitoring:{feedback:{status:'detected'},verdict:'note'},
      native_readback:{verification_actor:actor,action_receipt_ref:'save'},
      actions:[{write:'submit',dispatched:true,evidence:{ended_at:'07',receipt:{ref:'save'}}}],
      write:{subject:'Q',outcome:'accepted',traffic:[]},
      checks:[{phase:'after',actor,at:'08',passed:true,kind:'native',actual:'Saved Q'}],
      signals:{feedback:[{actions:[{at_ms:1},{at_ms:2}],channels:[{kind:'success'}],
        events:[{visible:true,at_ms:4,channel:0,text:'Saved Q',receipt_origin:'action',wall_ms:4,in_dialog:false}]}]},
      findings:[{source:'网页提示',status:'pending',frame_index:0,event_index:0}]};
    for (const fault of ['other','before','old','mismatch','unrelated',null]){
      const sample=structuredClone(row),event=sample.signals.feedback[0].events[0];
      if(fault==='other')event.receipt_origin='other';
      if(fault==='before')event.wall_ms=1;
      if(fault==='old')event.at_ms=1;
      if(fault==='mismatch')sample.checks[0].passed=false;
      if(fault==='unrelated')event.text='Saved unrelated task';
      reviewSuccess(sample,3);
      assert.equal(sample.findings[0].status,fault?'pending':'note',actor+' '+fault);
    }
  }
});

test('an explicitly foreign write notice cannot establish a forbidden error for this object',()=>{
  const {feedbackFindings}=require('../scripts/interactive_monitor.cjs');
  const view={actions:[{at_ms:2}],channels:[{kind:'error'}],events:[
    {visible:true,node:2,text:'Related error',at_ms:4,channel:0,receipt_origin:'action'},
    {visible:true,node:3,text:'Foreign error',at_ms:5,channel:0,receipt_origin:'other'}]};
  assert.deepEqual(feedbackFindings(view,true).map(f=>f.status),['failed','pending']);
});

test('independent passive requests survive a missing script listener in a read-only window',async()=>{
  const {EventEmitter}=require('node:events');
  const {join}=require('node:path');
  const {observeTraffic,beginWindow}=require('../scripts/interactive_monitor.cjs');
  const page=new EventEmitter();
  const frame={page:()=>page};
  page.frames=()=>[];
  page.mainFrame=()=>frame;
  page.on=function(type,listener){
    if(type==='console') throw Error('script listener unavailable');
    return EventEmitter.prototype.on.call(this,type,listener);
  };
  const traffic=observeTraffic(page);
  const h={observer:join(__dirname,'../scripts/observer'),required_steps:{read:'全程无报错'}};
  const window=await beginWindow(h,page,{}, {step_id:'read',actions:[]},{},traffic);
  const request={frame:()=>frame,method:()=>'GET',failure:()=>({errorText:'FAILED'})};
  page.emit('request',request);
  page.emit('requestfailed',request);
  const {monitoring,findings,signals}=await window.finish(false);
  traffic.stop();
  assert.equal(monitoring.technical.status,'partial');
  assert.equal(monitoring.technical.events,1);
  assert.equal(signals.traffic[0].transport,'failed');
  assert.ok(findings.some(item=>item.source==='自然流量' && item.request_index===1));
  assert.equal(monitoring.feedback.status,'missing');
  assert.equal(monitoring.verdict,'insufficient');
});

test('a quiet surviving listener is partial, while losing both listeners is missing',async()=>{
  const {EventEmitter}=require('node:events');
  const {join}=require('node:path');
  const {observeTraffic,beginWindow}=require('../scripts/interactive_monitor.cjs');
  for(const [disabled,expected,unattributed] of [
    [[], 'clear'],[['console'],'partial'],[['console'],'partial',true],[['console','request'],'missing']
  ]){
    const page=new EventEmitter();
    page.frames=()=>[];
    page.on=function(type,listener){
      if(disabled.includes(type)) throw Error('listener unavailable');
      return EventEmitter.prototype.on.call(this,type,listener);
    };
    const traffic=observeTraffic(page);
    const h={observer:join(__dirname,'../scripts/observer'),required_steps:{}};
    const window=await beginWindow(h,page,{}, {step_id:'read',actions:[]},{},traffic);
    // 收到无框架归属的请求，不得把它计为本页请求，也不能抹去已建立的监听。
    if(unattributed) page.emit('request',{frame(){throw Error('no frame');}});
    const {monitoring,signals}=await window.finish(false);
    assert.deepEqual(signals.traffic,[]);
    traffic.stop();
    assert.equal(monitoring.technical.status,expected);
    assert.equal(monitoring.technical.events,0);
    assert.equal(monitoring.verdict,'note');
  }
});


test('the failure signal can resolve its exact request after transport closes, only within the same window',()=>{
  const {EventEmitter}=require('node:events');
  const {observeTraffic}=require('../scripts/interactive_monitor.cjs');
  const page=new EventEmitter(), request=()=>({frame:()=>({page:()=>page}),method:()=>'POST'});
  const flow=observeTraffic(page);
  flow.open('save');
  const first=request(), other=request();
  page.emit('request',first);
  page.emit('request',other);
  page.emit('requestfailed',first);
  page.emit('requestfinished',other);
  flow.end();
  assert.equal(flow.requestIndex(first),1);
  assert.equal(flow.requestIndex(other),2);
  assert.equal(flow.requestIndex(request()),undefined);
  flow.open('save');
  assert.equal(flow.requestIndex(first),undefined);
  flow.stop();
});
