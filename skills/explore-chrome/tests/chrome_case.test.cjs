const {test} = require('node:test');
const assert = require('node:assert/strict');
const {sample} = require('./read_fixture.cjs');

test('a verified display mismatch keeps the failure and reads the authorized detail',async () => {
  const {receipt,actions} = await sample('middle');
  assert.deepEqual(actions,['#title','#format','#details']);
  assert.deepEqual(receipt.steps.map(row=>row.status),['passed','failed','passed']);
  assert.ok(receipt.steps[1].image_missing_reason);
  assert.equal(receipt.steps[2].readback.page_result.actual,'Expected details');
});

for (const scenario of ['lost','stop']) {
  test('no dispatch after '+scenario,async () => {
    const {receipt,actions} = await sample(scenario);
    assert.deepEqual(actions,['#title','#format']);
    assert.match(receipt.reason,/details/);
  });
}

test('a first object mismatch leaves a verified candidate without a business dispatch',async () => {
  const {receipt,actions} = await sample('wrong');
  assert.deepEqual(actions,[]);
  assert.equal(receipt.steps[0].guard_before.actual,'T-01');
  assert.equal(receipt.steps[0].status,'blocked');
  assert.ok(receipt.steps[0].image_missing_reason);
  assert.equal(receipt.steps[0].action_tool,undefined);
});

test('a stop before the first check leaves no attempted step or page binding',async () => {
  const {receipt,actions} = await sample('early');
  assert.deepEqual(actions,[]);
  assert.deepEqual(receipt.steps,[]);
  assert.equal(receipt.binding,undefined);
});
