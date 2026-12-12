const {test} = require('node:test');
const assert = require('node:assert/strict');
const {submit} = require('./write_sample.cjs');

for (const repeats of [0,1]) {
  test('C18 ignores pre-dispatch request with '+repeats+' synchronous click response', async () => {
    const {row} = await submit({prior:true,repeats});
    assert.equal(row.dispatch_count,1);
    assert.equal(row.readback.interface_result.matches,repeats);
    assert.equal(row.status,repeats?'passed':'unknown');
    assert.equal(row.readback.write_result.acceptance,repeats?'accepted':'unknown');
  });
}
