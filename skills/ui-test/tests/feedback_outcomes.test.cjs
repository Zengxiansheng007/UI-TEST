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
