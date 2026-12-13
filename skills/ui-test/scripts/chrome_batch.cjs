'use strict';
const {createHash}=require('node:crypto');
const {join}=require('node:path');
const {readFile,writeFile}=require('node:fs/promises');
const {openCase,inspect}=require('./chrome_window.cjs');

const sha=data=>createHash('sha256').update(data).digest('hex');
const now=()=>new Date().toISOString();
async function check({output,plan_sha256,packet,packet_sha256,run_id,approval_ref}) {
  const raw=await readFile(join(output,'chrome-plan.json'));
  const approval=JSON.parse(await readFile(join(output,'.chrome-plan-approval.json')));
  const plan=JSON.parse(raw);
  if (!plan.cases?.length || sha(raw)!==plan_sha256 || sha(await readFile(packet))!==packet_sha256 ||
      approval.plan_sha256!==plan_sha256 || plan.run_id!==run_id || approval.run_id!==run_id ||
      !approval_ref || approval.approval_ref!==approval_ref || plan.approval_ref!==approval_ref)
    throw Error('E_CHROME_BATCH_AUTHORITY');
  return plan;
}

// One durable allowance per approved batch, including interruptions and unconfirmed writes.
async function runChromeBatch(options) {
  const {handoff,browser,call,tools,official_guides=[]}=options;
  const {run_id,output,plan_sha256}=handoff;
  const plan=await check(handoff);
  const {runChromeCase}=require(join(handoff.child_skill,'scripts/chrome_step.cjs'));
  await writeFile(join(output,'.batch-start.json'),JSON.stringify({run_id,plan_sha256}),{flag:'wx'});
  const receipt={run_id,plan_sha256,started_at:now(),official_guides,cases:[],transfers:[]};
  const complete=new Set(), expired=new Set(), protectedScenes=[];
  // A called Packet occupies its original manifest slot exactly once. Its
  // attempt belongs inside the caller's interval, never in a second window.
  let called;
  for (const [index,item] of plan.cases.entries()) {
    const parent=plan.cases[index-1];
    const isCalled=!!parent?.linked_call && parent.linked_call.packet_id===item.packet_id;
    if (!isCalled) await check(handoff);
    const current={target_url:plan.target_url,...item};
    const {packet_id,case_id,branch_id,attempt_ref,session_guard:guard}=current;
    const proof={packet_id,case_id,branch_id,attempt_ref,started_at:now()};
    const result={case_id,branch_id,attempt_ref,steps:[]};
    receipt.cases.push(result);
    receipt.transfers.push(proof);
    const missing=current.depends_on.filter(id=>!complete.has(id));
    let scene;
    const verifySession=async()=>{
      await scene.bound.assertBefore({selector:guard.selector,before_text:guard.text});
    };
    try {
      if (isCalled) {
        if (!called) {
          result.reason='未执行，调用者未抵达交接点';
        } else {
          Object.assign(result,called.result);
          const {trace,outer}=called;
          if (result.steps.length) {
            const events=trace.timeline.filter(t=>t.packet_id===packet_id);
            proof.started_at=proof.actions_started_at=events[0].started_at;
            proof.ended_at=proof.actions_ended_at=events.at(-1).ended_at;
            proof.current=outer.current;
            proof.login_verified=true;
            proof.login_retained=!!trace.returned && !trace.returned.changed.includes('session');
            if (trace.returned?.changed.includes('session')) proof.session_invalid=true;
            if (!result.reason && trace.returned?.authorized && !trace.returned.changed.length &&
                outer.login_retained) complete.add(packet_id);
          }
        }
        called=undefined;
        continue;
      }
      if (missing.length) {result.reason='未执行，依赖未满足 '+missing.join('、');continue;}
      if (expired.has(guard.text)) {result.reason='未执行，共享登录失效';continue;}
      if (current.stopped_before===current.steps[0].step_id) {
        result.reason='未执行，已到达批准停点 '+current.stopped_before;continue;
      }
      try {
        scene=await openCase(options,current.target_url,protectedScenes.at(-1),proof);
      } catch (error) {
        proof.limit=/^E_CHROME_[A-Z_]+$/.test(error.message)?error.message:
          /Target.createTarget/.test(error.message)?'E_CHROME_WINDOW_CREATION':'E_CHROME_WINDOW_UNAVAILABLE';
        result.reason='未执行，无法确认独立顶层窗口、原现场或同页目标绑定';
        continue;
      }
      try {
        await verifySession();
        proof.login_verified=true;
      } catch (err) {
        proof.login_verified=false;
        if (err.actual!==undefined) {proof.session_invalid=true;expired.add(guard.text);}
        result.reason='未执行，无法确认登录身份';
        protectedScenes.push(scene);
        continue;
      }
      const checkedCall=async(name,args)=>{
        if (args.pageId!==scene.bound.binding.pageId) throw Error('E_CHROME_PAGE_CHANGED');
        if (!['take_screenshot','take_snapshot'].includes(name)) {
          await check(handoff);
          // A matching native prompt suspends renderer reads. The step checked
          // its frame, message, approved choice and trigger immediately before
          // this call. Keep the batch, page ID and browser-side target checks.
          if (name==='handle_dialog') {
            await inspect(browser,scene,{nativePrompt:true});
          } else {
            await inspect(browser,scene);
            await verifySession();
          }
        }
        return call(name,args);
      };
      proof.actions_started_at=now();
      const row=await runChromeCase({plan:current,bound:scene.bound,call:checkedCall,tools,
        output,plan_sha256,caseIndex:index+1,chooseTarget:options.chooseTarget,host:options.host,locateViewport:options.locateViewport});
      proof.actions_ended_at=now();
      if (row.linked) {
        const {linked,...original}=row;
        proof.linked_call=linked.trace;
        called={...linked,outer:proof};
        Object.assign(result,original);
      } else Object.assign(result,row);
      try {await verifySession();proof.login_retained=true;}
      catch (err) {
        proof.login_retained=false;
        if (err.actual!==undefined) {proof.session_invalid=true;expired.add(guard.text);}
      }
      // The child can stop on a failed postcondition even when the receipt
      // was accepted. Only its verified, display-only exceptions may continue.
      const usable=!row.reason && row.steps.length===current.steps.length && row.steps.every((s,i)=>
        s.status==='passed' || s.status==='failed' && current.steps[i].display_only===true && s.guard_after);
      if (usable && proof.login_retained) complete.add(packet_id);
      else protectedScenes.push(scene);
      if (proof.original) proof.retained_after=await inspect(browser,protectedScenes.find(s=>
        s.bound.binding.targetId===proof.original.targetId));
    } finally {
      proof.ended_at??=now();
      await writeFile(join(output,'transfer-'+(index+1)+'.json'),JSON.stringify({proof,result}),{flag:'wx'});
    }
  }
  receipt.ended_at=now();
  await writeFile(join(output,'chrome-receipt.json'),JSON.stringify(receipt),{flag:'wx'});
  return receipt;
}

module.exports={runChromeBatch};
