'use strict';
// Controlled adapter fixtures. No browser or external service is used here.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const path = require('node:path');
const os = require('node:os');
const {createHash} = require('node:crypto');
const {runChromeCase,runChromeStep} = require('../scripts/chrome_step.cjs');

const {query,open,send,read}=require('./step_plans.cjs');

async function fixture(t) {
  const handoff = process.env.TEST_STEP_HANDOFF && JSON.parse(process.env.TEST_STEP_HANDOFF);
  const root = handoff ? null : await fs.mkdtemp(path.join(os.tmpdir(),'query-'));
  if (root) t.after(()=>fs.rm(root,{recursive:true,force:true}));
  const binding = {pageId:1,targetId:'doc1',url:'http://127.0.0.1:8442/',timeOrigin:123};
  const source = ['M-7','月报','可用'];
  const calls = [];
  const state = {value:'',condition:'全部',dialog:null,source};
  const bound = {
    binding,capturePage:require('./page_sample.cjs').capturePage,async assertCurrent(){},
    async actionCandidates(){
      return {source:state.source.slice(),rows:[source],scope:'待发布',
        candidates:[{name:'发布',owner:0,ownerName:'M-7 月报 可用',hit:true,association:'same-row'}]};
    },
    async queryView(){
      return {value:state.value,condition:state.condition,field:'名称',button:'检索'};
    },
    async dialogView(){return state.dialog;},
  };
  async function call(tool,args) {
    const ref = 'call-'+(calls.push([tool,args]));
    if (tool==='take_snapshot') return {ref,text:'uid=1 textbox "名称"\nuid=2 button "检索"\nuid=3 row "M-7 月报 可用"\n  uid=4 button "发布"'};
    if (tool==='fill') state.value = args.value;
    if (args.uid==='2') state.condition='当前 '+state.value;
    if (args.uid==='4') state.dialog='确认发布 M-7？';
    return {ref};
  }
  async function reserve(run_id,steps=[query,open],stopped_before){
    const adapter = {bound,call,reviewPage:require('./page_sample.cjs').reviewPage,tools:['take_snapshot','fill','click']};
    if (handoff) {
      const {output,plan_sha256} = handoff;
      assert.equal(path.resolve(handoff.plan),path.resolve(output,'chrome-plan.json'));
      const raw = await fs.readFile(handoff.plan);
      assert.equal(createHash('sha256').update(raw).digest('hex'),plan_sha256);
      const plan = JSON.parse(raw);
      assert.equal(plan.run_id,handoff.run_id);
      assert.equal(plan.target_url,binding.url);
      assert.deepEqual(plan.steps,steps);
      return {...adapter,output,plan_sha256};
    }
    const output = path.join(root,run_id);
    await fs.mkdir(output);
    const plan = {run_id,approval_ref:'approval-1',case_id:'monthly',branch_id:'main',attempt_ref:run_id,
      target_url:binding.url,steps,stopped_before};
    const raw = JSON.stringify(plan);
    const plan_sha256 = createHash('sha256').update(raw).digest('hex');
    await fs.writeFile(path.join(output,'chrome-plan.json'),raw);
    await fs.writeFile(path.join(output,'.chrome-plan-approval.json'),JSON.stringify({run_id,plan_sha256,approval_ref:plan.approval_ref}));
    return {...adapter,output,plan_sha256};
  }
  return {source,calls,state,reserve};
}

// No re-stamping from the publisher. The run and its images have one owner.
async function executeSample(options) {
  if (!process.env.TEST_STEP_HANDOFF) return runChromeCase(options);
  const destination=path.join(options.output,'chrome-receipt.json');
  const plan=JSON.parse(await fs.readFile(path.join(options.output,'chrome-plan.json')));
  const {run_id,case_id,branch_id,attempt_ref}=plan;
  const started_at=new Date().toISOString();
  const result=await runChromeCase(options);
  const receipt={run_id,case_id,branch_id,attempt_ref,plan_sha256:options.plan_sha256,
    started_at,ended_at:new Date().toISOString(),...result};
  await fs.writeFile(destination,JSON.stringify(receipt),{flag:'wx'});
  return result;
}

test('derive query from the original result, retain four actions, stop at the matching dialog',async t=>{
  const {reserve,calls} = await fixture(t);
  const opts = await reserve('run1');
  const result = await executeSample(opts);
  const [find,action] = result.steps;
  assert.equal(find.status,'passed',find.reason);
  assert.deepEqual(find.subactions.map(a=>[a.parent_step_id,a.operation,a.dispatched]),
    [['find','fill',true],['find','check',false],['find','click',true],['find','wait',false]]);
  assert.equal(find.subactions[0].value,'月报');
  assert.equal(action.status,'blocked');
  assert.equal(action.confirmation.identity_verified,true);
  assert.equal(action.confirmation.confirm_count,0);
  assert.deepEqual(calls.filter(([name])=>name!=='take_snapshot'),[
    ['fill',{pageId:1,uid:'1',value:'月报'}],['click',{pageId:1,uid:'2'}],['click',{pageId:1,uid:'4'}]]);
});

test('a second run or direct child cannot enlarge the same approval',async t=>{
  const {reserve,calls,state}=await fixture(t);
  const opts=await reserve('one');
  const first=await runChromeCase(opts);
  assert.equal(first.steps.at(-1).confirmation.confirm_count,0);
  Object.assign(state,{condition:'全部',value:'',dialog:null});
  const replay=await runChromeCase(await reserve('two'));
  assert.equal(replay.steps[0].status,'blocked');
  const bypass=await runChromeStep({...opts,step:open});
  assert.equal(bypass.status,'blocked');
  assert.equal(calls.filter(([op])=>op==='click').length,2);
});

test('missing identity, changed authorization and ambiguous snapshot stop before dispatch',async t=>{
  for (const variant of ['missing','budget','duplicate','hash']) {
    const {reserve,calls,state}=await fixture(t);
    const opts=await reserve(variant,[variant==='budget'?{...query,max_actions:2}:query]);
    if (variant==='missing') state.source=['','月报','可用'];
    if (variant==='duplicate') opts.call=async()=>({ref:'dup',text:'uid=1 textbox "名称"\nuid=2 textbox "名称"'});
    if (variant==='hash') {
      await fs.appendFile(path.join(opts.output,'chrome-plan.json'),' ');
      await assert.rejects(runChromeCase(opts),/APPROVAL/);
    } else assert.equal((await runChromeCase(opts)).steps[0].status,'blocked');
    assert.equal(calls.filter(([op])=>op!=='take_snapshot').length,0);
  }
});

test('incorrect input, stale results and wrong or lost dialog never cause another click',async t=>{
  for (const variant of ['input','stale','wrong','lost','changed']) {
    const {reserve,calls,state}=await fixture(t);
    const opts=await reserve(variant);
    const call=opts.call;
    opts.call=async(...args)=>{
      const answer=await call(...args);
      if (variant==='input' && args[0]==='fill') state.value='another';
      if (variant==='stale' && args[1].uid==='2') state.condition='全部';
      if (args[1].uid==='4') {
        if (variant==='wrong') state.dialog='确认发布 M-8？';
        if (variant==='lost') throw Error('missing receipt');
      }
      if (variant==='changed' && args[1].uid==='2') state.source=['M-8','月报','可用'];
      return answer;
    };
    const result=await runChromeCase(opts);
    const actual=result.steps.at(-1);
    const sent=['wrong','lost'].includes(variant);
    assert.equal(actual.status,sent?'unknown':variant==='input'?'failed':'blocked',variant);
    assert.equal(calls.filter(([,args])=>args.uid==='4').length,sent?1:0);
  }
});

test('query then send once, retain receipt and read feedback with no new write',async t=>{
  const {reserve,calls}=await fixture(t);
  const opts=await reserve('feedback',[query,send,read]);
  const call=opts.call;
  opts.call=async(...args)=>{
    const result=await call(...args);
    if(args[0]==='take_snapshot') result.text+='\nuid=5 heading "发布列表"';
    return result;
  };
  opts.bound.assertTarget=async()=>true;
  opts.bound.begin=async spec=>({
    cancel:async()=>{},
    finish:async()=>({verification_actor:'playwright',binding:opts.bound.binding,status:'passed',actual_result:'已回读',
      page_result:{selector:'#notice',status:'passed',actual:'M-7 已受理',baseline:{state:'visible',actual:'待处理'}},
      ...(spec.write && {interface_result:{...spec.response,status:'passed',matches:1,field:'accepted',
        actual:true,http_status:200,response_object:'M-7'}})})
  });
  const result=await executeSample(opts);
  assert.deepEqual(result.steps.map(r=>r.status),['passed','passed','passed'],result.reason);
  assert.equal(result.steps[1].dispatch_count,1);
  assert.equal(result.steps[2].action_tool,'take_snapshot');
  assert.equal(result.steps[2].prior_write.acceptance,'accepted');
  assert.equal(result.steps[2].prior_write.delivered,'unknown');
  assert.equal(calls.filter(([,args])=>args.uid==='4').length,1);
});

test('linked write requires the same object, stops on unknown, and cannot run outside its case',async t=>{
  for (const variant of ['wrong','lost','ad hoc','changed']) {
    const {reserve,calls,state}=await fixture(t);
    const step=structuredClone(send);
    if (variant==='wrong') step.verify.response.object.value='M-8';
    const opts=await reserve('guard',[query,step,read]);
    const call=opts.call;
    opts.call=async(...args)=>{
      const result=await call(...args);
      if (args[1].uid==='4') throw Error('receipt unavailable');
      return result;
    };
    opts.bound.begin=async()=>{
      if (variant==='changed') state.source=['M-8','月报','可用'];
      return {cancel:async()=>{},finish:async()=>{throw Error('independent result unavailable');}};
    };
    const actual=variant==='ad hoc'?await runChromeStep({...opts,step}):(await runChromeCase(opts)).steps.at(-1);
    assert.equal(actual.step_id,'send');
    assert.equal(actual.status,variant==='lost'?'unknown':'blocked');
    assert.equal(actual.dispatch_count,variant==='lost'?1:0);
    assert.equal(calls.filter(([,args])=>args.uid==='4').length,actual.dispatch_count);
  }
});

test('an approval stop before the first parent reserves no attempt', async t=>{
  const {reserve,calls} = await fixture(t);
  const receipt = await runChromeCase(await reserve('no-start',[query,open],'find'));
  assert.equal(receipt.binding,undefined);
  assert.match(receipt.reason,/find/);
  assert.deepEqual(receipt.steps,[]);
  assert.deepEqual(calls,[]);
});
