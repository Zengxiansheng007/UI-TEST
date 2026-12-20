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
    const source={step_id:'write',sequence:1,object_ref:'Old',binding:{pageId:1},run_id:'run',checks:[check],
      effect_checks:[{phase:'before',verified:true,action:'click',fields:{object:{actual:'New'}}}],
      write:{id:operation,traffic}};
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
