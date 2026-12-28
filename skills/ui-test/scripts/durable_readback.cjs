'use strict';
// A pending write owns a single, pre-planned read-only suffix. The ledger
// stays unknown. Only this live execution can earn permission to advance.
const {isDeepStrictEqual:equal}=require('node:util');
const text=v=>typeof v==='string' && v.trim().length>0;
function check(ok) {if (!ok) throw Error('E_INTERACTIVE_READBACK');}

function trafficPermits(events,write,effect,native) {
  const related=events.filter(t=>t.write || t.receipt_state!==undefined);
  if (!related.length) return ['create','edit','delete'].includes(effect);
  if (related.length!==1) return false;
  const [t]=related;
  const ok=t.transport==='finished' && Number.isInteger(t.http_status) && t.http_status>=200 && t.http_status<300;
  if (effect==='delete' && !Object.hasOwn(t,'accepted')) {
    // A candidate without a write identity cannot contradict the native notice.
    // It stays unattributed and still requires an independent, complete lookup.
    if (t.write===null && t.receipt_state==='unattributed')
      return ok || ['midscene','codex'].includes(native?.verification_actor) &&
        ['pending','failed','cancelled','finished'].includes(t.transport) &&
        (t.http_status===null || Number.isInteger(t.http_status));
    const stalled=['midscene','codex'].includes(native?.verification_actor) &&
      (t.transport==='pending' || t.transport==='failed' && t.transport_timeout===true) &&
      (t.http_status===null || Number.isInteger(t.http_status) && t.http_status>=200 && t.http_status<300);
    return (ok || stalled) && t.write===write && t.receipt_state==='missing';
  }
  return ok && t.write===write && t.accepted===true &&
    (t.receipt_state===undefined || t.receipt_state==='accepted');
}

const fields=['source','type','published'];
const deleteRefusal=/删除.{0,12}(?:失败|拒绝|回滚|撤销|[未不]成功|无权|未授权)|(?:拒绝|无法|未能|不允许|无权限?|没有权限|未授权|撤销|回滚)(?:本次|此次|该|执行|进行)?删除/u;
// A site-specific notice is a separate observation. Never infer it from
// transport, and never interpret an unclaimed response as acceptance.
function deletionDocument(row,index,frame) {
  const origin=frame.document?.timeOrigin;
  if (frame.frame!==null || !equal(frame.binding,row.binding) || frame.step_id!==row.step_id ||
      !Number.isFinite(origin) || origin<0) return false;
  if (Object.hasOwn(row.native_readback,'feedback_document'))
    return equal(row.native_readback.feedback_document,{frame_index:index,timeOrigin:origin});
  // Legacy records can independently identify the main document before
  // submission and after the native read. A missing current link cannot.
  const images=(row.images??[]).filter(i=>['pre_submit','final'].includes(i.point));
  return row.signals.feedback.filter(view=>view.frame===null).length===1 &&
    new Set(images.map(i=>i.point)).size===2 && images.every(i=>i.document_time_origin===origin);
}

function deletionEvents(row,message,feedback,live=false) {
  // Without matching telemetry the native assertion stands on its own.
  // An observed conflict needs a distinct current event, never a repeated old node.
  let observed=false;
  const matches=[];
  for (const [index,frame] of feedback.entries()) {
    const bound=deletionDocument(row,index,frame);
    const old=new Set();
    for (const item of frame.baseline??[]) {
      if (item.visible && item.text===message) old.add(item.node);
    }
    if (old.size) observed=true;
    const action=frame.actions?.at(-1)?.at_ms;
    for (const event of frame.events) {
      if (event.text!==message || !event.visible) continue;
      observed=true;
      if (Number.isFinite(event.at_ms) && event.at_ms<=action) old.add(event.node);
      if (Number.isSafeInteger(event.node) && !old.has(event.node) &&
          bound && ['success','notification','toast','message'].includes(frame.channels[event.channel].kind) &&
          (live ? (!event.source || event.source===row.actions.at(-1)?.id) :
            ['action','unbound'].includes(event.receipt_origin)) && event.in_dialog===false &&
          Number.isFinite(action) &&
          Number.isFinite(event.at_ms) && event.at_ms>action) matches.push(event);
    }
  }
  return {observed,matches};
}

function sampledAt(row) {
  const native=row.native_readback;
  if (!native || !Object.hasOwn(native,'native_trace')) return null;
  const trace=native.native_trace;
  if (native.verification_actor==='codex') {
    check(row.stage==='explore-chrome' && trace?.native_version===2 && trace.tool==='take_snapshot' &&
      Number.isSafeInteger(trace.pageId) && trace.pageId===row.binding?.pageId &&
      trace.host?.source==='chrome-devtools-mcp' && text(trace.host.version) &&
      /^[a-f0-9]{64}$/.test(trace.snapshot_sha256) && !('receipt_frame' in trace) &&
      text(trace.before_ref) && text(trace.execution_ref) && text(trace.action_receipt_ref) &&
      trace.action_receipt_ref===native.action_receipt_ref &&
      new Set([trace.before_ref,trace.execution_ref,trace.action_receipt_ref]).size===3);
    return null;
  }
  check(native.verification_actor==='midscene' && Array.isArray(trace) &&
    trace.every(t=>t && typeof t==='object' && !Array.isArray(t)));
  if (!trace.some(t=>t.receipt_frame)) return null;
  const [query,assertion]=trace;
  const frame=query.receipt_frame;
  check(row.native_readback.verification_actor==='midscene' && trace.length===2 && frame &&
    query.tool==='aiQuery' && assertion.tool==='aiAssert' && equal(frame,assertion.receipt_frame));
  const at=Date.parse(frame.observed_at);
  check(Number.isSafeInteger(at) && new Date(at).toISOString()===frame.observed_at &&
    at>=Date.parse(row.actions.at(-1).evidence.ended_at));
  return at;
}

function currentDeletionNotice(row,d) {
  const feedback=row.signals.feedback??[];
  const {observed,matches}=deletionEvents(row,d.message,feedback);
  // For an immediate SDK frame a clock match cannot disambiguate two
  // distinct notices. Missing auxiliary telemetry is still not a refusal.
  const at=sampledAt(row);
  if (at!==null && observed) {
    if (matches.length!==1 || matches[0].wall_ms!==d.notice_ms) return false;
    const [notice]=matches;
    const events=feedback.find(view=>view.events.includes(notice)).events;
    return events.slice(events.indexOf(notice)+1).every(e=>e.node!==notice.node ||
      Number.isSafeInteger(e.wall_ms) && e.wall_ms>at);
  }
  return !observed || matches.filter(e=>e.wall_ms===d.notice_ms).length===1;
}

// Provide the monitor's own instant, never the host poll completion time.
// No page contents other than the already asserted literal leave the monitor.
function notice(row,feedback) {
  const native=row.native_readback,action=row.actions.at(-1);
  if (!native?.feedback_document || !action?.write || !action.dispatched ||
      !text(action.evidence?.receipt?.ref) || native.action_receipt_ref!==action.evidence.receipt.ref) return null;
  const checks=row.checks.filter(c=>c.kind==='native' && c.actor===native.verification_actor &&
    c.phase==='after' && c.passed && /^删除成功[!！。]?$/u.test(c.actual));
  if (checks.length!==1) return null;
  const [{actual:message,at}]=checks;
  const {matches}=deletionEvents(row,message,feedback,true);
  if (matches.length!==1) return null;
  const [{wall_ms}]=matches;
  const sample=sampledAt(row);
  if (sample!==null && wall_ms>sample) return null;
  return Number.isSafeInteger(wall_ms) && Date.parse(action.evidence.started_at)<wall_ms &&
    wall_ms<=Date.parse(at) ? {message,at:wall_ms} : null;
}

function deleteProof(proof,row,action,title,traffic) {
  const d=proof.expected.deletion;
  const start=Date.parse(action.evidence.started_at);
  const end=Date.parse(action.evidence.ended_at);
  check(d && text(proof.object_id) && d.object_id===proof.object_id && d.title===title &&
    text(d.operation_ref) && d.operation_ref===action.evidence.receipt.ref &&
    row.actions.filter(a=>a.write).length===1 && row.actions.at(-1).id===action.id &&
    Number.isSafeInteger(d.submit_ms) && Number.isSafeInteger(d.notice_ms) &&
    start<=d.submit_ms && d.submit_ms<=end && d.submit_ms<d.notice_ms && d.notice_ms<=d.submit_ms+12000 &&
    /^删除成功[!！。]?$/u.test(d.message) && text(d.message) &&
    d.network===(traffic[0]?.accepted===true?'accepted':'unattributed'));
  if (row.native_readback) {
    const sample=sampledAt(row);
    if (sample!==null) check(d.notice_ms<=sample && sample<=d.submit_ms+12000);
    check(row.native_readback.action_receipt_ref===d.operation_ref &&
      !row.checks.some(c=>c.phase==='before' && c.actual===d.message) &&
      row.checks.some(c=>c.phase==='after' && c.actor===row.native_readback.verification_actor &&
        c.passed && c.actual===d.message && Date.parse(c.at)>=(sample??d.notice_ms)));
  }
  const titles=[...new Set([row.object_ref,title])];
  const seen=new Set([d.object_id]);
  check(Array.isArray(d.peers) && equal(d.peers.map(p=>p.title),titles));
  for (const peer of d.peers) {
    check(Array.isArray(peer.ids) && Array.isArray(peer.rows) && peer.ids.length===peer.rows.length);
    for (const [i,id] of peer.ids.entries()) {
      const other=peer.rows[i];
      check(text(id) && !seen.has(id) && other?.title===peer.title &&
        fields.every(k=>text(other[k])) && text(other.region));
      seen.add(id);
    }
  }
  return structuredClone(d);
}

function validExpected(expected,ids,effect) {
  check(expected && fields.every(k=>text(expected[k])) &&
    Array.isArray(expected.query_steps) && expected.query_steps.length &&
    expected.query_steps.every((key,i,all)=>ids.includes(key) && (!i || ids.indexOf(all[i-1])<=ids.indexOf(key))) &&
    (effect==='delete' || text(expected.body_sha256) && /^[a-f0-9]{64}$/.test(expected.body_sha256)) &&
    (effect!=='edit' || ids.includes(expected.form_step)));
}

// These are independent observations, not a second executor-supplied verdict.
function verifyLookup(query,row,source,action) {
  const info=query.lookup;
  const native=row?.native_readback;
  const actor=source.stage==='midscene'?'midscene':'codex';
  const receipt=row?.actions.find(a=>a.dispatched && a.evidence?.receipt?.ref===info?.operation_ref);
  check(info && native?.verification_actor===actor && info.actor===actor &&
    row.stage===source.stage && text(info.operation_ref) && info.operation_ref!==action.evidence.receipt.ref &&
    // 本次删除观察窗结束后才可发起独立重查，不能复用先前的空列表。
    receipt && Date.parse(receipt.evidence.started_at)>=Date.parse(source.signals.ended_at) &&
    Date.parse(receipt.evidence.started_at)>=Date.parse(row.started_at) &&
    Date.parse(info.completed_at)>=Date.parse(receipt.evidence.started_at) &&
    row.checks.some(c=>c.phase==='after' && Date.parse(c.at)>=Date.parse(info.completed_at)) &&
    info.result==='success' && equal(info.filters,{title:query.title,published:['',''],source:'',effective:['','']}) &&
    info.total===query.ids.length && Number.isSafeInteger(info.page_size) && info.page_size>0 &&
    Array.isArray(info.pages) && info.pages.length===Math.max(1,Math.ceil(info.total/info.page_size)) &&
    info.pages.every((page,i)=>page.number===i+1 &&
      equal(page.ids,query.ids.slice(i*info.page_size,(i+1)*info.page_size))));
}

const {validPeers,samePeers}=require('./original_peers.cjs');
function verifyEvidence(facts,request,source,action,effect,id,reads) {
  const {title,expected,steps}=request;
  const prior=source.object_ref;
  const renamed=title!==prior;
  check(facts?.run_id===source.run_id && facts.id===action.write && text(action.evidence.receipt.ref) &&
    facts.operation_ref===action.evidence.receipt.ref && facts.object_id===id &&
    equal(facts.readonly_steps,steps) && Array.isArray(facts.queries) &&
    equal(facts.queries.map(q=>q.step_id),expected.query_steps));
  const seen=new Set(),lookups=new Set();
  for (const query of facts.queries) {
    check(query.complete===true && [title,prior].includes(query.title) &&
      Array.isArray(query.ids) && Array.isArray(query.rows));
    seen.add(query.title);
    if (effect==='delete') {
      if (source.native_readback) {
        verifyLookup(query,reads.get(query.step_id),source,action);
        check(!lookups.has(query.lookup.operation_ref));
        lookups.add(query.lookup.operation_ref);
      }
      const priorRows=expected.deletion.peers.find(p=>p.title===query.title);
      check(samePeers(priorRows,query));
    } else if (query.title!==title) {
      if (expected.original_peers) check(effect==='edit' && samePeers(expected.original_peers,query));
      else check(!query.ids.length && !query.rows.length);
    } else {
      const [hit]=query.rows;
      check(equal(query.ids,[id]) && query.rows.length===1 && hit?.title===title &&
        fields.every(k=>hit[k]===expected[k]));
    }
  }
  check(seen.has(title) && (!renamed || seen.has(prior)));
  const original={run_id:facts.run_id,id:facts.id,operation_ref:facts.operation_ref,object_id:id,
    readonly_steps:steps.slice(),queries:facts.queries.map(({step_id,title,ids,rows,lookup})=>({
      ...(effect==='delete' && source.native_readback && {lookup}),
      step_id,title,complete:true,ids:ids.slice(),rows:rows.map(({title,source,type,published,region})=>({
        title,source,type,published,...(text(region) && {region})}))}))};
  if (effect==='edit') {
    const form=facts.form;
    check(form?.step_id===expected.form_step && form.title===title && form.source===expected.source &&
      form.type===expected.type && form.body_sha256===expected.body_sha256);
    original.form={step_id:form.step_id,title,source:form.source,type:form.type,body_sha256:form.body_sha256};
  }
  return original;
}

function durableReadback(plan,scope,host,saveEvidence,continuation) {
  const confirmed=new Map(),identities=new Map();
  const {track,selected,linked}=require('./visible_identity.cjs');
  const records=new Map(),reads=new Map();
  if (continuation) {
    const {object,object_id}=continuation.prior;
    identities.set(object,object_id);
    records.set(object,continuation.seed);
  }
  function seedPrior(previous) {
    for (const {object,id,record,scope:context,sequence} of previous) {
      check(text(object) && text(id) && !records.has(object) && !identities.has(object)
        && text(record.title) && sequence===0 && context.stage==='midscene');
      records.set(object,{id,record,scope:context,sequence});
      identities.set(object,id);
    }
  }
  function checkSelection(row,guard){
    const target=scope.write_targets?.[guard.write],fields=guard.fields;
    check(target?.effect==='delete' && selected(records.get(target.object),row,
      reads.get(fields.identity.selection?.step_id),fields,identities.get(target.object)));
  }
  let active,resuming,settled;
  // Never issue an earlier action again. The sealed old operation and first return
  // are a single prerequisite, distinct from every record of the new attempt.
  function resumePending({source,target,refs,object_id,record},start,hash) {
    const action=source.actions.at(-1), request=source.write.pending_readback;
    const ids=request.steps.slice(1), expected=request.expected;
    const index=plan.order.indexOf(ids[0]);
    check(!active && !resuming && !source.stop && source.stage===start.stage && source.run_id!==start.run_id &&
      source.write.outcome==='unknown' && action.dispatched && action.disposition==='dispatched' &&
      action.id===source.write.action_id && action.write===source.write.id && target.effect==='edit' &&
      text(object_id) && request.object_id===object_id && record.title===source.object_ref &&
      [1,2].includes(refs.length) && request.steps[0]!==ids[0] &&
      ids.includes(expected.form_step) && expected.query_steps.every(id=>ids.includes(id)) &&
      index>=0 && equal(ids,plan.order.slice(index,index+ids.length)) &&
      typeof host.readbackProof==='function');
    validExpected(expected,request.steps,'edit');
    const {run_id,request_sha256,plan_sha256,binding,stage}=start;
    const context={run_id,request_sha256,plan_sha256,binding,stage,object_ref:source.object_ref};
    const prior={run_id:source.run_id,plan_sha256:source.plan_sha256,request_sha256:source.request_sha256,records:refs};
    identities.set(target.object,object_id);
    records.set(target.object,{id:object_id,record,scope:context,sequence:0});
    resuming={index,hash};
    active={row:{...source,...context,sequence:0},action,target,title:request.title,ids,
      checks:[],reads:new Map(),refs:[prior],identity:object_id,request,prior};
  }
  function pendingSettled() {
    return !!settled && settled.every(r=>resuming.hash(r.file)===r.sha256);
  }
  function prefix(step) {
    if (!active?.prior) return false;
    const pos=plan.order.indexOf(step.step_id);
    check(pos>=0);
    return pos<resuming.index;
  }
  function begin(row,step,proof,action,traffic) {
    const ids=step.readonly_steps, target=scope.write_targets?.[action.write];
    // A missed transient cannot stand in for a title or prevent the planned
    // read-only lookup of the same object. A contradiction is not a gap.
    const [first,last]=step.result_checks??[];
    const paired=row.native_readback?.verification_actor==='midscene' && target?.effect!=='delete' &&
      step.result_checks?.length===2 && first.source==='midscene-receipt' && last.wait==='direct';
    if (first?.source==='midscene-receipt' && target?.effect!=='delete')
      check(require('./interactive_native.cjs').compatibleNotice(
        row.checks.find(c=>c.phase==='after' && c.id===first.id),first.expected,target?.effect));
    const missed=c=>paired && c.phase==='after' && c.id===first.id && c.actual===null;
    check(plan.serial_batch===true && !plan.linked_call && !step.expected_rejection && !step.autosave &&
      target && typeof host.readbackProof==='function' && text(proof.actual) &&
      Array.isArray(ids) && ids.length && equal(ids,proof.readonly_steps) &&
      equal(ids,plan.order.slice(row.sequence,row.sequence+ids.length)) &&
      action.disposition==='dispatched' && action.dispatched && action.evidence &&
      step.actions.at(-1).write===action.write && !active &&
      trafficPermits(traffic,action.write,target.effect,row.native_readback) && row.checks.every(c=>c.passed || missed(c)));
    const before=row.effect_checks.find(c=>c.verified && c.phase==='before' && c.action===action.id);
    const title=before?.fields.object.actual;
    check(text(title) && (proof.object_id==null || text(proof.object_id)) &&
      (target.effect==='delete' || row.checks.some(c=>c.phase==='after' && c.actual===title && (!paired || c.id===last.id))));
    validExpected(proof.expected,ids,target.effect);
    const identity=proof.object_id??null;
    const {source,type,published,query_steps,form_step,body_sha256}=proof.expected;
    const request={steps:ids,object_id:identity,title,expected:{source,type,published,query_steps:query_steps.slice(),
      ...(target.effect==='delete'?{deletion:deleteProof(proof,row,action,title,traffic)}:{body_sha256}),...(target.effect==='edit' && {form_step})}};
    const peers=proof.expected.original_peers;
    if (peers!==undefined) {
      const prior=records.get(target.object);
      check(target.effect==='edit' && row.native_readback && title!==row.object_ref &&
        linked(prior,row,reads.get(peers?.step_id),peers,identity) &&
        validPeers(peers,identity,row.object_ref,prior.record));
      request.expected.original_peers=structuredClone(peers);
    }
    if (target.effect==='delete' && row.native_readback) {
      if (before.fields.identity?.selection!==undefined) checkSelection(row,before);
      else check(identity===before.fields.identity?.actual);
      check(!identities.has(target.object) || identities.get(target.object)===identity);
    }
    active={row,action,target,title,ids,checks:[],reads:new Map(),refs:[],identity,request};
    return request;
  }
  // An unresolved write still blocks every new write. Only the next declared
  // lookup may observe the effect of this exact pending deletion.
  function permitsPending(source,index,step) {
    if (!active || active.target.effect!=='delete' || !active.row.native_readback ||
        active.row.step_id!==source || active.ids[active.refs.length-1]!==step) return false;
    const [event]=active.row.write.traffic;
    return event?.index===index && event.write===active.action.write && event.transport==='pending' &&
      event.receipt_state==='missing' && !Object.hasOwn(event,'accepted');
  }
  function before(step) {
    if (!active) return;
    if (prefix(step)) return check(!step.actions.some(a=>a.write));
    check(step.step_id===active.ids[active.refs.length-1] && !step.credential_entry &&
      (!Object.hasOwn(step.permission??{},'object') || step.permission.object===active.target.object) &&
      host.subject()===active.row.object_ref &&
      !step.autosave && !step.actions.some(a=>a.write) && (step.permission?.effect??'read')==='read');
  }
  function anchor(row) {
    if (row!==active?.row) return;
    const events=row.signals.traffic;
    check(trafficPermits(events,row.write.id,active.target.effect,row.native_readback));
    if (active.target.effect==='delete') {
      const d=active.request.expected.deletion;
      if (row.native_readback) {
        const native=row.native_readback;
        check((!Object.hasOwn(native,'object_id') || native.object_id===row.object_ref) &&
          currentDeletionNotice(row,d));
      }
      for (const frame of row.signals.feedback??[]) {
        for (const event of frame.events) {
          if (event.receipt_origin!=='action') continue;
          const message=event.text?.trim()??'';
          check(!deleteRefusal.test(message));
          if (/^删除成功[!！。]?$/u.test(message)) check(message===d.message);
        }
      }
      const event=events.find(t=>t.write || t.receipt_state!==undefined);
      check(d.network===(event?.accepted===true?'accepted':'unattributed') &&
        (!event || Date.parse(event.started_at)>=d.submit_ms &&
          Date.parse(event.started_at)<=Date.parse(row.signals.ended_at)) &&
        d.notice_ms<=Date.parse(row.signals.ended_at) && d.notice_ms<=Date.now());
    }
  }
  async function observe(row) {
    if (!active || active.row===row || prefix(row)) return;
    const {row:source,action,target,title,ids,checks,identity,refs}=active;
    check(!row.write && row.object_ref===source.object_ref && host.subject()===source.object_ref &&
      equal(row.binding,source.binding) && row.step_id===ids[refs.length-1] &&
      row.actions.every(a=>!a.write && ['dispatched','skipped'].includes(a.disposition)));
    const after=row.checks.filter(c=>c.phase==='after');
    const native=source.native_readback;
    const actor=native?(source.stage==='midscene'?'midscene':'codex'):'playwright';
    if (native) check(native.verification_actor===actor && row.native_readback?.verification_actor===actor &&
      row.stage===source.stage);
    check(after.length && after.every(c=>c.passed && c.actor===actor));
    active.reads.set(row.step_id,row);
    checks.push(...after);
    if (refs.length!==ids.length) return;
    check(checks.some(c=>c.actual===title && c.expected===title));
    const proof=await host.readbackProof(action.write,structuredClone(checks),
      structuredClone(source.write.traffic),structuredClone(action));
    const id=proof?.object_id;
    check(proof?.outcome==='accepted' && proof.basis==='durable_readback' && text(proof.actual) &&
      text(id) && (identity===null || id===identity) && host.subject()===source.object_ref &&
      [...identities].every(([key,value])=>(target.object===key)===(id===value)));
    const facts=verifyEvidence(structuredClone(proof.evidence),active.request,source,action,target.effect,id,active.reads);
    if (active.prior || source.native_readback && target.effect!=='delete')
      active.record=track(records.get(target.object),active.prior?row:source,target,id,title,facts);
    if (active.prior || continuation && target.effect==='edit') check(active.record);
    const evidence_ref=saveEvidence({...facts,source_step_id:source.step_id,action_id:action.id,
      binding:source.binding,plan_sha256:source.plan_sha256,request_sha256:source.request_sha256,
      prior_records:refs.slice(),observed_at:new Date().toISOString()},source.sequence);
    row.reconciliation={evidence_ref,id:action.write,subject:source.object_ref,object_id:id,basis:proof.basis,
      actual:proof.actual,steps:ids,prior_records:refs.slice()};
  }
  function seal(row,receipt) {
    if (!active && !row.stop && !row.write && row.native_readback && row.actions?.some(a=>a.dispatched))
      reads.set(row.step_id,row);
    if (!active || row.stop || prefix(row)) return;
    active.refs.push(receipt);
    if (!row.reconciliation) return;
    identities.set(active.target.object,row.reconciliation.object_id);
    records.set(active.target.object,active.record);
    if (continuation && active.target.effect==='edit') continuation.edited();
    reads.clear();
    if (active.prior) settled=[...active.refs.slice(1),row.reconciliation.evidence_ref];
    else confirmed.set(active.action.write,{refs:[...active.refs,row.reconciliation.evidence_ref],subject:active.row.object_ref});
    active=undefined;
  }
  function reconciled(prior,hash) {
    const item=confirmed.get(prior.id);
    return prior.outcome==='unknown' && item?.subject===prior.subject &&
      item.refs.every(r=>hash(r.file)===r.sha256);
  }
  return {begin,before,anchor,observe,seal,reconciled,permitsPending,checkSelection,notice,seedPrior,resumePending,pendingSettled};
}
module.exports={durableReadback};
