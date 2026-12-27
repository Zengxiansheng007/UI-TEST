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
  async function discard(actor) {
    if (captured) await actor.discardReceipt();
    captured=false;
  }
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
        await discard(actor);
        if (!(error instanceof require('./interactive_monitor.cjs').ReceiptGap)) throw error;
        permission();
        await guard();
      }
    },
    async missed(actor) {
      await discard(actor);
      await guard();
    },
    async verify(spec,actor,permission,seal=()=>{},started=()=>{}) {
      requireProof(!consumed && spec.action_receipt_ref && (!owner || equal(owner,spec)));
      consumed=true;
      // Publish the complete plan before waiting on the document or the actor.
      // Only trusted results replace slots. A pending slot never owns SDK tasks.
      const results=[first,last].map(({id,expected,source,wait})=>({
        result_id:id,expected,wait,...(source && {source}),verification_actor:'midscene',
        status:'not-run',reason:'中断前尚未开始本项原生核验'
      }));
      if (!captured) results[0].reason='未取得本次即时帧，保留本次缺口';
      const combined={verification_actor:'midscene',object_id:spec.object_id,results,native_trace:[]};
      await seal(structuredClone(combined));
      for (const [index,check] of [first,last].entries()) {
        permission();
        await guard();
        if (check===first && !captured) continue;
        let part,stop;
        const request=project(spec,check);
        started(index);
        try {part=await actor.verify(request);}
        catch(error) {
          if (!error?.nativeProof) throw error;
          part=error.nativeProof;
          stop=error;
        }
        requireProof(part.verification_actor==='midscene' && equal(part.object_id,spec.object_id) &&
          part.results.length===1 && part.results[0].result_id===check.id &&
          part.native_trace.every(t=>t.result_id===check.id && (check===first || !('receipt_frame' in t))));
        results[index]=part.results[0];
        combined.native_trace.push(...part.native_trace);
        await seal(structuredClone(combined));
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
  const {actor,step,row,chrome,checkPermission,baseline,signal}=input;
  signal?.throwIfAborted();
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
    signal?.throwIfAborted();
    input.checkPermission();
    if (facts!==null) await input.cleanOrder(facts);
    signal?.throwIfAborted();
    input.checkPermission();
    row.display_order=facts;
  }
  if (input.pair) {
    const before=row.checks.slice(),{signal}=input;
    let completed;
    await input.pair.verify(spec,actor,()=>{
      signal?.throwIfAborted();
      checkPermission();
    },async snapshot=>{
      signal?.throwIfAborted();
      const checks=projectChecks(step,snapshot,expected,true);
      await input.checkPartial?.(checks,before);
      signal?.throwIfAborted();
      row.checks=[...before,...checks];
      row.native_readback={...snapshot,action_receipt_ref};
      completed=checks;
    },index=>{
      signal?.throwIfAborted();
      // The invocation is observable here, but only the SDK can attest to
      // actual requests, usage or results. A local rejection also stays a gap.
      Object.assign(row.native_readback.results[index],{status:'unreadable',
        reason:'已调用原生核验，未取得可核实的结果'});
    });
    signal?.throwIfAborted();
    return completed;
  }
  // A call to the SDK is evidence of an attempted verification, never of a
  // model request or a value. Publish the gap only if the window wins.
  const pending=()=>{
    const results=step.result_checks.map(({id,expected,source,wait})=>({
      result_id:id,expected,wait,...(source && {source}),verification_actor:'midscene',
      status:'unreadable',reason:step.result_checks.length===1?'已调用原生核验，未取得可核实的结果':
        '已调用本组原生核验，单项进度未核实'
    }));
    row.native_readback={verification_actor:'midscene',action_receipt_ref,object_id:spec.object_id,results,native_trace:[]};
    row.checks.push(...projectChecks(step,row.native_readback,expected,false));
  };
  if (!chrome) signal?.addEventListener('abort',pending,{once:true});
  // Keep the gap observable while the host checks the returned values.
  // Publish verified readings synchronously before releasing the listener.
  try {
    let observation,interruption;
    try { observation=await actor.verify(spec,baseline); }
    catch(error) {
      signal?.throwIfAborted();
      if (chrome || !error?.nativeProof) throw error;
      checkPermission();
      observation=error.nativeProof;
      interruption=error;
    }
    signal?.throwIfAborted();
    const checks=projectChecks(step,observation,expected,false);
    const {results,object_id,native_trace}=observation;
    if (interruption || (!chrome && signal && input.checkPartial)) {
      // Seal only the SDK's own completed observations. Do not continue to write settlement.
      await input.checkPartial?.(checks);
      signal?.throwIfAborted();
      if (interruption) checkPermission();
      row.checks.push(...checks);
    }
    row.native_readback={verification_actor:expected,action_receipt_ref,object_id,results,native_trace};
    if (interruption) throw interruption;
    return checks;
  } finally {
    if (!chrome) signal?.removeEventListener('abort',pending);
  }
}

// A read-only Chrome step has no dispatched action as evidence. Until the
// content check finishes, retain only the bound snapshot identity and gaps.
// Never copy an unchecked reading or arbitrary adapter metadata into the row.
function stageSnapshot(row,step,pageId,observation) {
  if (step.actions.length || step.operation!=='read') return;
  const trace=observation.native_trace;
  if (trace?.native_version!==2 || trace.tool!=='take_snapshot' || trace.pageId!==pageId ||
      typeof trace.execution_ref!=='string' || !trace.execution_ref.trim() ||
      trace.execution_ref!==trace.action_receipt_ref || typeof trace.snapshot_sha256!=='string' ||
      !/^[a-f0-9]{64}$/.test(trace.snapshot_sha256)) return;
  const {native_version,tool,execution_ref,action_receipt_ref,snapshot_sha256}=trace;
  const native_trace={native_version,tool,pageId,execution_ref,action_receipt_ref,snapshot_sha256};
  const results=step.result_checks.map(({id,expected,source,wait})=>({
    result_id:id,expected,wait,...(source && {source}),verification_actor:'codex',
    status:'unreadable',reason:'已取得本页快照，原生读值未完成核验'
  }));
  const gap={verification_actor:'codex',action_receipt_ref:null,object_id:row.object_ref,native_trace,results};
  row.checks=projectChecks(step,gap,'codex',false);
  row.native_readback=gap;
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

function noticeFits(value,effect) {
  if (!effect) return true; // Legacy packets without an effect keep their original checks.
  const text=noticeText(value);
  if (/^(?:(?:创建|新增|新建)(?:已)?成功|created)$/i.test(text)) return effect==='create';
  if (/^(?:(?:修改|编辑|更新)(?:已)?成功|edited|updated)$/i.test(text)) return effect==='edit';
  if (/^(?:删除(?:已)?成功|deleted|removed)$/i.test(text)) return effect==='delete';
  if (/^(?:发布(?:已)?成功|published)$/i.test(text)) return effect==='publish';
  if (/^(?:保存(?:已)?成功|saved)$/i.test(text)) return effect==='create' || effect==='edit';
  return true;
}

function compatibleNotice(item,expected,effect) {
  if (!item || !noticeFits(expected,effect)) return false;
  if (item.actual===null) return !item.passed;
  const actual=noticeText(item.actual),planned=noticeText(expected);
  // Retain the existing bilingual Saved fixture only as a title-only fallback.
  if (!item.passed && planned==='Saved' && actual==='保存成功') return true;
  return actual===planned &&
    /^(?:(?:保存|提交|创建|新增|新建|发布|修改|编辑|更新|操作|删除)(?:已)?成功|成功|saved|created|updated|submitted|published|deleted|removed)$/i.test(actual);
}

module.exports={stageSnapshot,compatibleNotice,readNative,startNative,nativeSpec,bindSubject,pairedRead};
