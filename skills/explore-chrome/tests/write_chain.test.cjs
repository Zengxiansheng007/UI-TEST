const test=require('node:test');
const assert=require('node:assert/strict');
const {sample}=require('./chain_sample.cjs');

test('a changed audience at the second snapshot stops review before click',async()=>{
  const {clicks,result}=await sample('audience');
  assert.deepEqual(clicks,['送审']);
  assert.equal(result.steps[0].readback.write_result.acceptance,'accepted');
  assert.match(result.reason,/受众/);
});

test('restore and direct calls cannot spend the reserved budget again',async()=>{
  for(const mode of ['reuse','standalone']){
    const {clicks}=await sample(mode);
    assert.deepEqual(clicks,[],mode);
  }
});

test('a recorded approval expiring at the snapshot stops the next action',async()=>{
  const {clicks,result}=await sample('expired');
  assert.deepEqual(clicks,['送审']);
  assert.match(result.reason,/授权/);
});

test('review and send consume their own approved actions despite a display mismatch',async()=>{
  const {clicks,result}=await sample();
  assert.deepEqual(clicks,['送审','审核','发送']);
  for(const step of result.steps){
    assert.equal(step.guard_before.remaining,1);
    assert.match(step.claim,/^[0-9a-f]{64}$/);
    assert.equal(step.guard_after.actual.records,'T-02');
    assert.equal(step.dispatch_count,1);
  }
  assert.equal(result.steps[0].guard_after.actual.display,'AB');
});

test('each stale or invalid prerequisite independently prevents the next write',async()=>{
  for(const mode of ['revoked','lost','rollback','cached','double','other','stop']){
    const {clicks,result}=await sample(mode);
    assert.deepEqual(clicks,['送审'],mode);
    assert.equal(result.steps[0].readback.write_result.acceptance,'accepted');
    assert.ok(result.reason,mode);
  }
});

test('a mandatory check may change while observers attach',async()=>{
  const {clicks,result}=await sample('late');
  assert.deepEqual(clicks,['送审']);
  assert.match(result.reason,/授权/);
});

test('read-only arrival, independent display failure and final read keep their own evidence',async()=>{
  for(const mode of ['mixed','ordinary']){
    const {clicks,result}=await sample(mode);
    assert.deepEqual(clicks,['送审','审核','发送']);
    assert.equal(result.steps.at(-1).step_id,'end');
    assert.equal(result.steps.at(-1).status,'passed');
    if(mode==='mixed')assert.equal(result.steps[2].status,'failed');
  }
  assert.deepEqual((await sample('unsafeRead')).clicks,['送审']);
  await assert.rejects(()=>sample('unguardedWrite'),/E_CHROME_WRITE_CHAIN/);
});

test('a guarded send row may not name a different authorized object',async()=>{
  await assert.rejects(sample('row-other'),/E_CHROME_WRITE_CHAIN/);
});

test('standalone write keeps its allowance consumed on lost receipt across both entries',async()=>{
  for(const mode of ['single-case','single-step']){
    const {result,again,clicks}=await require('./chain_sample.cjs').sample(mode);
    assert.equal(result.steps[0].status,'unknown');
    assert.equal(result.steps[0].dispatch_count,1);
    assert.deepEqual(clicks,[]);
    assert.equal(again.dispatch_count,0);
    assert.equal(again.status,'blocked');
  }
});

test('an ad hoc standalone write cannot bypass the original reservation',async()=>{
  const {clicks,result}=await sample('single-unbound');
  assert.deepEqual(clicks,[]);
  assert.equal(result.status,'blocked');
  assert.equal(result.dispatch_count,0);
});

for (const mode of ['single-batch-step','single-batch-case']) {
  test(mode+' never extracts a dependent write before its predecessor',async()=>{
    const {clicks,reason}=await sample(mode);
    assert.deepEqual(clicks,[]);
    assert.match(reason,/E_CHROME_/);
  });
}

test('a ready dependency only enables the ordered case entry',async()=>{
  const step=await sample('single-batch-step-ready');
  assert.deepEqual(step.clicks,[]);
  assert.match(step.reason,/E_CHROME_PLAN_APPROVAL/);
  const ordered=await sample('single-batch-case-ready');
  assert.deepEqual(ordered.clicks,['送审']);
});
