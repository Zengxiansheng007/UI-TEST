'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const {sample}=require('./chain_sample.cjs');

test('the caller resumes once after the listed approval on the same object',async()=>{
  const {result,clicks}=await sample('link');
  assert.deepEqual(clicks,['送审','审核','发送']);
  assert.deepEqual(result.steps.map(s=>s.step_id),['w0','w2']);
  assert.deepEqual(result.linked.result.steps.map(s=>s.step_id),['w1']);
  assert.deepEqual(result.linked.trace.timeline.map(s=>s.step_id),['w0','w1','w2']);
  assert.equal(result.linked.trace.returned.actual.state,'已审核');
  assert.equal(result.steps.at(-1).guard_before.actual.prior_1,'T-02');
});
test('a listed callee cannot be run out of turn',async()=>{
  await assert.rejects(sample('link-direct'),/E_CHROME_LINK/);
});
test('changes of principal or permission block the dependent side of the call',async()=>{
  for(const [mode,steps] of [['link-user',['送审']],['link-revoke',['送审','审核']]]){
    const {result,clicks}=await sample(mode);
    assert.deepEqual(clicks,steps);
    assert.ok(result.reason);
  }
});
