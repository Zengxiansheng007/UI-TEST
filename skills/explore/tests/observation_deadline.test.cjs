const {test} = require('node:test');
const assert = require('node:assert/strict');
const {setTimeout:delay} = require('node:timers/promises');
const {observeStep} = require('../scripts/step_observation.cjs');

for (const late of ['action','read']) {
  test('C18 does not accept a UI result after a late '+late, async () => {
    let reads=0;
    const field = {count:()=>1,isVisible:()=>true,async innerText(){
      reads++;
      if (late==='read') await delay(40);
      return 'accepted';
    }};
    const page = {locator:()=>field};
    const result = await observeStep(page,{visible:{selector:'output',text:'accepted',timeoutMs:20}},
      async () => { if (late==='action') await delay(40); });
    assert.equal(result.page_result.cause,'timeout');
    assert.equal(result.page_result.actual,undefined);
    assert.equal(reads,late==='action'?0:1);
    assert.notEqual(result.status,'passed');
  });
}

test('C18 skips expired control reads including metadata fallback', async () => {
  let reads=0;
  const page = {locator(){reads++; return {count:()=>0};}};
  const result = await observeStep(page,{control:{selector:'input',value:'A',timeoutMs:20}},()=>delay(40));
  assert.equal(reads,0);
  assert.equal(result.control_result.cause,'timeout');
  assert.notEqual(result.status,'passed');
});
