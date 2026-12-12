
'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs/promises'), path=require('node:path');
const sha=data=>require('node:crypto').createHash('sha256').update(data).digest('hex');
const {sample}=require('../../explore-chrome/tests/chain_sample.cjs');

test('a final accepted receipt cannot release an invalid result to dependent cases',async t=>{
  const windows=require('../scripts/chrome_window.cjs');
  const child=require('../../explore-chrome/scripts/chrome_step.cjs');
  const scenes=[];
  t.mock.method(windows,'openCase',async(options,url,guard)=>{
    scenes.push(guard?.bound.binding.targetId);
    return {bound:{binding:{targetId:'first'},async assertBefore(){}}};
  });
  const {runChromeBatch}=require('../scripts/chrome_batch.cjs');
  for (const mode of ['other','valid']) {
    scenes.length=0;
    const {plan,result}=await sample(mode);
    assert.equal(result.steps[0].status,'passed');
    const steps=plan.steps.slice(0,1);
    const cases=['A','B','C'].map(id=>({packet_id:id,case_id:id,steps,
      session_guard:{selector:'#login',text:'a'},depends_on:id==='B'?['A']:[]}));
    const raw=JSON.stringify({...plan,cases});
    const output=await fs.mkdtemp(path.join(require('node:os').tmpdir(),'batch-result-'));
    t.after(()=>fs.rm(output,{recursive:true,force:true}));
    const handoff={output,packet:path.join(output,'chrome-plan.json'),plan_sha256:sha(raw),
      run_id:plan.run_id,approval_ref:plan.approval_ref,packet_sha256:sha(raw),
      child_skill:path.resolve(__dirname,'../../explore-chrome')};
    await fs.writeFile(handoff.packet,raw);
    await fs.writeFile(path.join(output,'.chrome-plan-approval.json'),JSON.stringify(handoff));
    const run=t.mock.method(child,'runChromeCase',async()=>({...result,steps:result.steps.slice(0,1)}));
    const receipt=await runChromeBatch({handoff});
    run.mock.restore();
    if (mode==='other'){
      assert.match(receipt.cases[1].reason,/依赖.*A/);
      assert.deepEqual(scenes,[undefined,'first']);
    } else {
      assert.deepEqual(scenes,[undefined,undefined,undefined]);
    }
  }
});
