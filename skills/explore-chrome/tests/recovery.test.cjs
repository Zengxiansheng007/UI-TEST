'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const {writeFile,mkdir}=require('node:fs/promises');
const {join}=require('node:path');
const {createHash}=require('node:crypto');
const {runChromeCase}=require('../scripts/chrome_step.cjs');
const {sample}=require('./chain_sample.cjs');

test('a different button, attempt and identity cannot renew the same approved review',async()=>{
  await sample('link',null,async({plan,options,values,clicks,root})=>{
    await runChromeCase(options);
    const output=join(root,'reopened');
    await mkdir(output);
    const step=plan.cases[1].steps[0];
    step.target.name='批准';
    const raw=JSON.stringify({...plan.cases[1],attempt_ref:'2',run_id:'another',session_guard:{selector:'#signed',text:'代理人'}});
    const plan_sha256=createHash('sha256').update(raw).digest('hex');
    await writeFile(join(output,'chrome-plan.json'),raw);
    await writeFile(join(output,'.chrome-plan-approval.json'),JSON.stringify({
      run_id:'another',approval_ref:plan.approval_ref,plan_sha256}));
    Object.assign(values,{'#signed':'代理人','#state':'待审核','#records1':'无'});
    const call=async tool=>{
      if (tool==='take_snapshot') return {ref:'snap',text:'uid=4 button "批准"'};
      clicks.push('批准');
      return {ref:'duplicate'};
    };
    const again=await runChromeCase({...options,output,plan_sha256,caseIndex:undefined,call});
    assert.deepEqual(clicks,['送审','审核','发送']);
    assert.equal(again.steps[0].dispatch_count,0);
    assert.match(again.reason,/禁止重提/);
  });
});

for (const [mode,after,field,value,count] of [
    ['interrupted before review',1,null,null,3],['display only',2,'#preview','差异',3],
    ['lost permission',2,'#allowed','失效',2],['rollback',2,'#state','待审核',2],
    ['switched identity',1,'#signed','别人',1],['different task',2,'#id','T-04',2],
    ['changed recipients',2,'#who','乙',2],['lost record',2,'#records1','无',2],
    ['acknowledgement lost',2,null,null,2],['never took effect',2,'#state','待审核',2]
]) test('read-only reconciliation: '+mode,async()=>{
  await sample('link',null,async({options,values,clicks})=>{
    const controller=new AbortController();
    const run=async extra=>runChromeCase({...options,call:async(tool,args)=>{
      const answer=await options.call(tool,args);
      if(tool==='click' && clicks.length===after) {
        controller.abort();
        if(mode==='never took effect')Object.assign(values,{'#records1':'无','#state':'待审核'});
        if(['acknowledgement lost','never took effect'].includes(mode))throw Error('disconnected');
      }
      return answer;
    },...extra});
    const first=await run({signal:controller.signal});
    assert.equal(clicks.length,after);
    assert.equal(first.paused,true);
    if(field)values[field]=value;
    const resumed=await run({resume:true});
    assert.deepEqual(clicks,['送审','审核','发送'].slice(0,count));
    assert.deepEqual(resumed.linked.trace.timeline.slice(0,after),first.linked.trace.timeline);
    assert.equal(resumed.linked.trace.reconciliations[0].verification_actor,'playwright');
    assert.equal(resumed.linked.trace.reconciliations[0].can_continue,count===3);
    if(count<3)assert.ok(resumed.reason);
    else assert.equal(resumed.steps.at(-1).step_id,'w2');
    await assert.rejects(run({resume:true}),/E_CHROME_RESUME/);
    assert.equal(clicks.length,count);
  });
});

test('a prior button reservation alone does not prove a safe remaining suffix',async()=>{
  await sample('link',null,async({options,root,clicks})=>{
    const controller=new AbortController();
    const first=await runChromeCase({...options,signal:controller.signal,call:async(...args)=>{
      const receipt=await options.call(...args);
      if (args[0]==='click')controller.abort();
      return receipt;
    }});
    const claim=first.steps[0].claim;
    await writeFile(join(root,'.chrome-'+claim+'.json'),JSON.stringify({run_id:'other'}));
    const resumed=await runChromeCase({...options,resume:true});
    assert.deepEqual(clicks,['送审']);
    assert.equal(resumed.linked.trace.reconciliations[0].can_continue,false);
  });
});

test('a disconnected signal cannot dispatch even the first write',async()=>{
  await sample('link',null,async({options,clicks})=>{
    await assert.rejects(runChromeCase({...options,signal:AbortSignal.abort()}),/E_CHROME_INTERRUPTED/);
    assert.deepEqual(clicks,[]);
  });
});

test('an optimistic UI with an unresolved natural request cannot authorize a dependent write',async()=>{
  const active=await sample('link-pending');
  assert.deepEqual(active.clicks,['送审']);
  await sample('link-pending',null,async({options,clicks})=>{
    const controller=new AbortController();
    await runChromeCase({...options,signal:controller.signal,call:async(...args)=>{
      const receipt=await options.call(...args);
      if (args[0]==='click')controller.abort();
      return receipt;
    }});
    const resumed=await runChromeCase({...options,resume:true});
    assert.deepEqual(clicks,['送审']);
    assert.match(resumed.reason,/回执/);
  });
});
