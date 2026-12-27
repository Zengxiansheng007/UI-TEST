'use strict';
// The executor provides the observations. A check without a reading remains a gap.
const {isDeepStrictEqual:equal}=require('node:util');
const requireProof=ok=>{ if (!ok) throw Error('E_INTERACTIVE_NATIVE'); };

function nativeSpec({step,row,attempt_ref,subject,chrome}) {
  const last=row.actions.filter(a=>a.dispatched).at(-1);
  const action_receipt_ref=last?.evidence?.receipt?.ref??null;
  requireProof(!last || action_receipt_ref);
  return structuredClone({step_id:row.step_id,case_id:row.case_id,branch_id:row.branch_id,
    attempt_id:attempt_ref,case_plan_sha256:step.case_plan_sha256,case_binding:step.case_binding,
    operation:step.operation,result_checks:step.result_checks,action_receipt_ref,
    ...(!chrome && {change_target:step.intent}),
    action_target:last?.evidence?.basis??step.intent,object_id:subject()??step.object_id??step.case_binding?.object_id});
}

// A fallback id can name an object but cannot hide a change of live owner.
function bindSubject(step,subject) {
  let bound;
  return spec=>{
    const current=subject();
    requireProof(equal(spec.object_id,current??step.object_id??step.case_binding?.object_id));
    if (!bound || bound.ref!==spec.action_receipt_ref)
      bound={ref:spec.action_receipt_ref,current};
    requireProof(bound.current===current);
  };
}

// Only the first non-skipped Midscene action may start a change observation.
async function startNative(input) {
  const {step,actor,row,chrome,checkPermission}=input;
  if (chrome || row.actions.some(a=>a.dispatched) ||
      !step.result_checks?.some(c=>(c.kind??'business')==='business' && c.require_change===true)) return;
  checkPermission();
  const baseline=await actor.baseline(nativeSpec(input));
  requireProof(baseline);
  return baseline;
}

// Keep the two projections of one approved write separate. The actor releases
// its frozen context when the first verify returns, before the live read.
function pairedRead(step,select,guard) {
  const [first,last]=step.result_checks;
  requireProof(step.result_checks.length===2 && first.source==='midscene-receipt' && first.wait==='receipt' &&
    last.wait==='direct' && last.source===undefined && first.id!==last.id &&
    step.result_checks.every(c=>(c.kind??'business')==='business' && !c.require_change));
  let captured=false,consumed=false,owner;
  function project(spec,check) {
    requireProof(equal(spec.result_checks,step.result_checks));
    const result_checks=[check];
    select(result_checks);
    return structuredClone({...spec,result_checks});
  }
  return {
    async capture(input) {
      requireProof(!owner && !consumed);
      owner=nativeSpec({...input,step});
      await guard();
      await input.actor.captureReceipt(project(owner,first));
      captured=true;
    },
    async sample(run,actor,permission) {
      try { return await run(); }
      catch (error) {
        if (captured) await actor.discardReceipt();
        captured=false;
        if (!(error instanceof require('./interactive_monitor.cjs').ReceiptGap)) throw error;
        permission();
        await guard();
      }
    },
    async missed(actor) {
      if (captured) await actor.discardReceipt();
      captured=false;
      await guard();
    },
    async verify(spec,actor,permission,seal=()=>{},started=()=>{}) {
      requireProof(!consumed && spec.action_receipt_ref && (!owner || equal(owner,spec)));
      consumed=true;
      const combined={verification_actor:'midscene',object_id:spec.object_id,results:[],native_trace:[]};
      for (const check of [first,last]) {
        permission();
        await guard();
        if (check===first && !captured) {
          combined.results.push({result_id:first.id,expected:first.expected,source:first.source,wait:first.wait,
            status:'not-run',verification_actor:'midscene',reason:'未取得本次即时帧，保留本次缺口'});
          continue;
        }
        let part,stop;
        started(check);
        try {part=await actor.verify(project(spec,check));}
        catch(error) {
          if (!error?.nativeProof) throw error;
          part=error.nativeProof;
          stop=error;
        }
        requireProof(part.verification_actor==='midscene' && equal(part.object_id,spec.object_id) &&
          part.results.length===1 && part.results[0].result_id===check.id &&
          part.native_trace.every(t=>t.result_id===check.id && (check===first || !('receipt_frame' in t))));
        combined.results.push(...part.results);
        combined.native_trace.push(...part.native_trace);
        // Copy each trusted prefix before the next permission or document check.
        // A later actor error may have no proof, or carry an unrelated one.
        const snapshot=structuredClone(combined);
        if (check===first) snapshot.results.push({result_id:last.id,expected:last.expected,wait:last.wait,
          status:'not-run',verification_actor:'midscene',reason:'后续原生核验中断，未取得可核实的结果'});
        await seal(snapshot);
        if (stop) throw stop;
      }
      permission();
      await guard();
      permission();
      return combined;
    }
  };
}

async function readNative(input) {
  const {actor,step,row,chrome,checkPermission,baseline}=input;
  const spec=nativeSpec(input);
  const {action_receipt_ref}=spec;
  if (input.pair) requireProof(spec.object_id===row.object_ref);
  const expected=chrome?'codex':'midscene';
  checkPermission();
  if (step.display_order) {
    // Capture the first list before another query. Only the native result can prove its heading.
    const heading=step.display_order.heading;
    requireProof(!step.actions.length && step.operation==='read' && typeof input.cleanOrder==='function' &&
      (step.checks.length===1 || step.case_binding) && step.checks.includes(heading) &&
      new Set(step.checks).size===step.checks.length && equal(step.checks,step.result_checks.map(c=>c.id)) &&
      step.result_checks.every(c=>(c.kind??'business')===(c.id===heading?'business':'technical')));
    const facts=structuredClone(await input.readOrder?.(row.step_id)??null);
    input.checkPermission();
    if (facts!==null) await input.cleanOrder(facts);
    input.checkPermission();
    row.display_order=facts;
  }
  if (input.pair) {
    const before=row.checks.slice(),{signal}=input;
    let current,completed;
    function interrupted() {
      // Preserve the difference between an unstarted check and a read that
      // was in flight when the window stopped. Never await a late response.
      const pending=row.native_readback?.results.find(r=>r.result_id===current);
      if (pending?.status==='not-run') {
        pending.status='unreadable';
        pending.reason='已请求原生核验，窗口中断前未取得可核实的结果';
      }
    }
    signal?.addEventListener('abort',interrupted,{once:true});
    try {
      await input.pair.verify(spec,actor,()=>{
        signal?.throwIfAborted();
        checkPermission();
      },async snapshot=>{
        signal?.throwIfAborted();
        const checks=projectChecks(step,snapshot,expected,true);
        await input.checkPartial?.(checks,before);
        signal?.throwIfAborted();
        // Publish both views together before the next asynchronous check.
        row.checks=[...before,...checks];
        row.native_readback={...snapshot,action_receipt_ref};
        current=undefined;
        completed=checks;
      },check=>{
        signal?.throwIfAborted();
        current=check.id;
      });
      signal?.throwIfAborted();
      return completed;
    } finally {
      signal?.removeEventListener('abort',interrupted);
    }
  }
  let observation,interruption;
  try { observation=await actor.verify(spec,baseline); }
  catch(error) {
    if (chrome || !error?.nativeProof) throw error;
    checkPermission();
    observation=error.nativeProof;
    interruption=error;
  }
  const checks=projectChecks(step,observation,expected,false);
  const {results,object_id,native_trace}=observation;
  if (interruption) {
    // Seal only the SDK's own completed observations. Do not continue to write settlement.
    await input.checkPartial?.(checks);
    checkPermission();
    row.checks.push(...checks);
  }
  row.native_readback={verification_actor:expected,action_receipt_ref,object_id,results,native_trace};
  if (interruption) throw interruption;
  return checks;
}

function projectChecks(step,observation,expected,paired) {
  const at=new Date().toISOString();
  requireProof(observation?.verification_actor===expected && Array.isArray(observation.results));
  const readings=new Map(observation.results.map(r=>[r.result_id,r]));
  requireProof(readings.size===observation.results.length && [...readings.keys()].every(k=>step.checks.includes(k)));
  return step.result_checks.map(c=>{
    const r=readings.get(c.id);
    if (r) requireProof(equal(r.expected,c.expected) && (r.verification_actor??expected)===expected);
    const observed=paired && r?.assertion?.ended_at || at;
    return {actor:expected,phase:'after',at:observed,id:c.id,label:c.target||c.label||c.id,kind:'native',
      expected:c.expected,actual:r?.actual??null,passed:r?.status==='passed',private:false};
  });
}

// The native assertion can use contains. Write settlement needs the whole
// planned success notice. Only presentation characters may surround it.
function noticeText(value) {
  if (typeof value!=='string') return '';
  return value.replace(/^[ \t\r\n　]+|[ \t\r\n　]+$/gu,'').replace(/[。.!！]$/u,'');
}

function compatibleNotice(item,expected) {
  if (!item) return false;
  if (item.actual===null) return !item.passed;
  const actual=noticeText(item.actual),planned=noticeText(expected);
  // Retain the existing bilingual Saved fixture only as a title-only fallback.
  if (!item.passed && planned==='Saved' && actual==='保存成功') return true;
  return actual===planned &&
    /^(?:(?:保存|提交|创建|新增|新建|发布|修改|编辑|更新|操作|删除)(?:已)?成功|成功|saved|created|updated|submitted|published|deleted|removed)$/i.test(actual);
}

module.exports={compatibleNotice,readNative,startNative,nativeSpec,bindSubject,pairedRead};
