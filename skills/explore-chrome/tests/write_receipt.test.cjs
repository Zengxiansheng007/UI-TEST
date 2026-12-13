const assert = require('node:assert/strict');
const test = require('node:test');
const {submit,accepted,refused} = require('./write_sample.cjs');
test('one approved click and an attributable business receipt prove only acceptance',async()=>{
  const {row}=await submit();
  assert.equal(row.status,'passed');
  assert.equal(row.dispatch_count,1);
  assert.equal(row.readback.page_result.status,'not-required');
  assert.equal(row.readback.interface_result.response_object,'T-02');
  assert.equal(row.readback.write_result.acceptance,'accepted');
  assert.equal(row.readback.write_result.sent,'unknown');
  assert.equal(row.readback.write_result.delivered,'unknown');
});
test('wrong, empty, stale, duplicate and lost evidence never authorize retry',async()=>{
  for (const config of [{body:{...accepted,id:'T-01'}},{body:{}},{body:{accepted:true}},
      {body:null},{repeats:2},{http:500},{tool:'timeout',body:null},
      {feedback:'T-02 已受理',before:'T-02 已受理',body:null}]) {
    const {row} = await submit(config);
    assert.equal(row.status,'unknown');
    assert.equal(row.dispatch_count,1);
    assert.match(row.image_missing_reason,/原图/);
  }
});

test('negative expectation matches explicit refusal, success expectation fails',async()=>{
  for (const level of ['accepted','rejected']) {
    const {row}=await submit({level,body:refused,http:409});
    assert.equal(row.status,level==='rejected'?'passed':'failed');
    assert.equal(row.readback.write_result.acceptance,'rejected');
  }
});

test('feedback and opposing signals are retained independently',async()=>{
  const {row}=await submit({feedback:'操作成功',body:{},level:'feedback'});
  assert.equal(row.status,'unknown');
  assert.equal(row.readback.write_result.feedback,'操作成功');
  assert.equal(row.readback.write_result.feedback_status,'recorded');
  const conflict=await submit({feedback:'T-02 已拒绝'});
  assert.equal(conflict.row.status,'unknown');
  assert.equal(conflict.row.readback.write_result.acceptance,'conflict');
  assert.equal(conflict.row.readback.page_result.actual,'T-02 已拒绝');
  assert.equal(conflict.row.readback.interface_result.actual,true);
});

test('receipt alone cannot prove final outcomes or override opt-out',async()=>{
  for (const level of ['sent','delivered']) {
    const {row}=await submit({level,feedback:'操作成功'});
    assert.equal(row.status,'unknown');
    assert.equal(row.readback.write_result.acceptance,'accepted');
  }
  assert.equal((await submit({allow:false,feedback:'操作成功'})).row.status,'unknown');
});

test('preflight and confirmed non-dispatch stop before business effects',async()=>{
  for (const config of [{calls:0,ready:false},{tool:'blocked'},{allow:false,calls:0}]) {
    const {row}=await submit(config);
    assert.equal(row.status,'blocked');
    assert.equal(row.dispatch_count,0);
    assert.match(row.image_missing_reason,/原图/);
  }
});

test('a longer unrelated object ID cannot prove a final result for this object',async()=>{
  for (const [id,status] of [['T-020','unknown'],['T-02','passed']]) {
    const expected=id+' 已送达';
    const {row}=await submit({level:'delivered',expected,feedback:expected});
    assert.equal(row.status,status);
    assert.equal(row.readback.write_result.sent,'unknown');
  }
});
