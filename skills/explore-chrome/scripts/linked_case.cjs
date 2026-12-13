'use strict';
const {isDeepStrictEqual:equal}=require('node:util');
const {checkPlan}=require('./write_chain.cjs');

function identify(item) {
  const {packet_id,case_id,branch_id,attempt_ref}=item;
  return {packet_id,case_id,branch_id,attempt_ref};
}

// Use the reserved steps themselves for monitoring and execution. No synthetic
// step at a boundary, no re-binding by title, and no extra attempt on return.
const {unresolved,checkpoint,restore,closeAttempt}=require('./linked_recovery.cjs');

async function runLinked({plan,caseIndex,context,bound,result,options,run}) {
  if (options.signal?.aborted) throw Error('E_CHROME_INTERRUPTED');
  const caller=plan.cases[caseIndex-1], child=plan.cases[caseIndex];
  const link=caller.linked_call;
  const cut=caller.steps.findIndex(s=>s.step_id===link.resume_step);
  const prefix=caller.steps.slice(0,cut), tail=caller.steps.slice(cut);
  if (cut<1 || !child || child.linked_call || child.packet_id!==link.packet_id ||
      child.target_url!==caller.target_url || !equal(caller.session_guard,child.session_guard) ||
      !equal(caller.depends_on,child.depends_on) || caller.approval_ref!==plan.approval_ref ||
      child.approval_ref!==plan.approval_ref || !child.steps.length) throw Error('E_CHROME_LINK');
  const all=[...prefix,...child.steps,...tail];
  const writes=all.filter(s=>s.verify.write || s.write_guard);
  if (writes.some(s=>!s.write_guard || !equal(s.write_guard.object,link.object)) ||
      !prefix.some(s=>s.write_guard) || !child.steps.some(s=>s.write_guard))
    throw Error('E_CHROME_LINK');
  checkPlan(writes);
  let skipped=0;
  if (options.resume) {
    const saved=await restore(options,plan,all,context,bound);
    result=saved.result;
    skipped=saved.count;
    if (!saved.can_continue) {
      await closeAttempt(options);
      return result;
    }
  }
  const trace=result.linked?.trace??{caller:identify(caller),callee:identify(child),approval_ref:plan.approval_ref,
    source_step:prefix.at(-1).step_id,resume_step:link.resume_step,timeline:[]};
  const other=result.linked?.result??{steps:[]};
  result.linked={result:other,trace};
  async function segment(item,steps,index,record){
    const prefix=Math.min(skipped,steps.length);
    steps=steps.slice(prefix);
    skipped-=prefix;
    const offset=record.steps.length;
    context.previous=undefined;
    context.linkedOwner={run_id:plan.run_id,...identify(item)};
    for(const step of steps){
      if (options.signal?.aborted) {
        result.paused=true;
        return false;
      }
      if (step.write_guard && unresolved(result)) {
        record.reason='前序自然请求回执未确认，停止依赖写入，禁止重提';
        break;
      }
      const started_at=new Date().toISOString();
      if(step.step_id===item.stopped_before){
        record.reason='到达原计划停点 '+step.step_id;
        break;
      }
      await run(item,[step],index,record);
      const row=record.steps.at(-1);
      trace.timeline.push({...identify(item),step_id:step.step_id,sequence:trace.timeline.length+1,
        started_at,ended_at:new Date().toISOString(),action_receipt_ref:row.action_receipt_ref??null,
        claim:row.claim??null,status:row.status});
      // A late denial can invalidate an earlier optimistic UI result even
      // when the current page still shows it. Preserve both observations.
      if (row.technical?.late_responses?.some(e=>e.accepted!==true))
        record.reason ||= '迟到回执拒绝或无法确认前序业务成果，停止依赖操作，仅只读复核';
      await checkpoint(options,result);
      if (options.signal?.aborted) {
        result.paused=true;
        return false;
      }
      if(record.reason || row.status!=='passed' && !(step.display_only && row.guard_after))break;
    }
    return !record.reason && record.steps.length-offset===steps.length;
  }
  async function boundary(returning) {
    if (trace[returning?'returned':'call']) return true;
    const fields={session:caller.session_guard,object:link.object,state:link.state,permission:link.permission};
    for (const [i,selector] of context.history.entries()) fields['prior_'+i]={selector,text:link.object.text};
    let actual=null;
    try {
      actual=await bound.writeSnapshot(Object.fromEntries(Object.entries(fields).map(([k,v])=>[k,v.selector])));
    } catch { /* An absent or ambiguous original is a stop. */ }
    const changed=Object.keys(fields).filter(k=>actual?.[k]!==(
      returning && fields[k].after!==undefined ? fields[k].after : fields[k].text));
    const authorized=await context.authorized();
    const source=trace.timeline.at(-1);
    trace[returning?'returned':'call']={at:new Date().toISOString(),binding:bound.binding,
      verification_actor:'playwright',actual,authorized,changed,source_sequence:source.sequence,
      claims:trace.timeline.filter(s=>s.claim).map(s=>s.claim)};
    return authorized && !changed.length;
  }

  if (!await segment(caller,prefix,caseIndex,result) || !await boundary(false)) {
    if (result.paused) return result;
    await closeAttempt(options);
    result.reason ||= '调用前无法核实原对象、状态、身份或权限';
    other.reason='未执行，'+result.reason;
    return result;
  }
  other.binding=bound.binding;
  if (!await segment(child,child.steps,caseIndex+1,other)) {
    if (result.paused) return result;
    await closeAttempt(options);
    if (!other.steps.length) delete other.binding;
    result.reason='关联用例未完成，停止接续';
    return result;
  }
  if (!await boundary(true)) {
    await closeAttempt(options);
    result.reason='返回时无法核实原对象、状态、身份或权限';
    return result;
  }
  await segment(caller,tail,caseIndex,result);
  if (!result.paused) await closeAttempt(options);
  return result;
}

module.exports={runLinked};
