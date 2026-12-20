'use strict';
// A pending write owns a single, pre-planned read-only suffix. The ledger
// stays unknown. Only this live execution can earn permission to advance.
const {isDeepStrictEqual:equal}=require('node:util');
const text=v=>typeof v==='string' && v.trim().length>0;
function check(ok) {if (!ok) throw Error('E_INTERACTIVE_READBACK');}

function trafficPermits(events,write,effect) {
  const related=events.filter(t=>t.write || t.receipt_state!==undefined);
  if (!related.length) return effect==='create' || effect==='edit';
  const [t]=related;
  return related.length===1 && t.write===write && t.accepted===true &&
    (t.receipt_state===undefined || t.receipt_state==='accepted') &&
    t.transport==='finished' && Number.isInteger(t.http_status) && t.http_status>=200 && t.http_status<300;
}

const fields=['source','type','published'];
function validExpected(expected,ids,effect) {
  check(expected && fields.every(k=>text(expected[k])) &&
    Array.isArray(expected.query_steps) && expected.query_steps.length &&
    expected.query_steps.every((key,i,all)=>ids.includes(key) && (!i || ids.indexOf(all[i-1])<=ids.indexOf(key))) &&
    (effect==='delete' || text(expected.body_sha256) && /^[a-f0-9]{64}$/.test(expected.body_sha256)) &&
    (effect!=='edit' || ids.includes(expected.form_step)));
}

// These are independent observations, not a second executor-supplied verdict.
function verifyEvidence(facts,request,source,action,effect,id) {
  const {title,expected,steps}=request;
  const prior=source.object_ref;
  const renamed=title!==prior;
  check(facts?.run_id===source.run_id && facts.id===action.write && text(action.evidence.receipt.ref) &&
    facts.operation_ref===action.evidence.receipt.ref && facts.object_id===id &&
    equal(facts.readonly_steps,steps) && Array.isArray(facts.queries) &&
    equal(facts.queries.map(q=>q.step_id),expected.query_steps));
  const seen=new Set();
  for (const query of facts.queries) {
    check(query.complete===true && [title,prior].includes(query.title) &&
      Array.isArray(query.ids) && Array.isArray(query.rows));
    seen.add(query.title);
    if (effect==='delete' || query.title!==title) {
      check(!query.ids.length && !query.rows.length);
    } else {
      const [hit]=query.rows;
      check(equal(query.ids,[id]) && query.rows.length===1 && hit?.title===title &&
        fields.every(k=>hit[k]===expected[k]));
    }
  }
  check(seen.has(title) && (!renamed || seen.has(prior)));
  const original={run_id:facts.run_id,id:facts.id,operation_ref:facts.operation_ref,object_id:id,
    readonly_steps:steps.slice(),queries:facts.queries.map(({step_id,title,ids,rows})=>({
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

function durableReadback(plan,scope,host,saveEvidence) {
  const confirmed=new Map(),identities=new Map();
  let active;
  function begin(row,step,proof,action,traffic) {
    const ids=step.readonly_steps, target=scope.write_targets?.[action.write];
    check(plan.serial_batch===true && !plan.linked_call && !step.expected_rejection && !step.autosave &&
      target && typeof host.readbackProof==='function' && text(proof.actual) &&
      Array.isArray(ids) && ids.length && equal(ids,proof.readonly_steps) &&
      equal(ids,plan.order.slice(row.sequence,row.sequence+ids.length)) &&
      action.disposition==='dispatched' && action.dispatched && action.evidence &&
      step.actions.at(-1).write===action.write && !active &&
      trafficPermits(traffic,action.write,target.effect) && row.checks.every(c=>c.passed));
    const before=row.effect_checks.find(c=>c.verified && c.phase==='before' && c.action===action.id);
    const title=before?.fields.object.actual;
    check(text(title) && (proof.object_id==null || text(proof.object_id)) &&
      (target.effect==='delete' || row.checks.some(c=>c.phase==='after' && c.actual===title)));
    validExpected(proof.expected,ids,target.effect);
    const identity=proof.object_id??null;
    const {source,type,published,query_steps,form_step,body_sha256}=proof.expected;
    const request={steps:ids,object_id:identity,title,expected:{source,type,published,query_steps:query_steps.slice(),
      ...(target.effect!=='delete' && {body_sha256}),...(target.effect==='edit' && {form_step})}};
    active={row,action,target,title,ids,checks:[],refs:[],identity,request};
    return request;
  }
  function before(step) {
    if (!active) return;
    check(step.step_id===active.ids[active.refs.length-1] && !step.credential_entry &&
      (!Object.hasOwn(step.permission??{},'object') || step.permission.object===active.target.object) &&
      host.subject()===active.row.object_ref &&
      !step.autosave && !step.actions.some(a=>a.write) && (step.permission?.effect??'read')==='read');
  }
  function anchor(row) {
    if (row!==active?.row) return;
    check(trafficPermits(row.signals.traffic,row.write.id,active.target.effect));
  }
  async function observe(row) {
    if (!active || active.row===row) return;
    const {row:source,action,target,title,ids,checks,identity,refs}=active;
    check(!row.write && row.object_ref===source.object_ref && host.subject()===source.object_ref &&
      equal(row.binding,source.binding) && row.step_id===ids[refs.length-1] &&
      row.actions.every(a=>!a.write && ['dispatched','skipped'].includes(a.disposition)));
    const after=row.checks.filter(c=>c.phase==='after');
    check(after.length && after.every(c=>c.passed && c.actor==='playwright'));
    checks.push(...after);
    if (refs.length!==ids.length) return;
    check(checks.some(c=>c.actual===title && c.expected===title));
    const proof=await host.readbackProof(action.write,structuredClone(checks),
      structuredClone(source.write.traffic),structuredClone(action));
    const id=proof?.object_id;
    check(proof?.outcome==='accepted' && proof.basis==='durable_readback' && text(proof.actual) &&
      text(id) && (identity===null || id===identity) && host.subject()===source.object_ref &&
      [...identities].every(([key,value])=>(target.object===key)===(id===value)));
    const facts=verifyEvidence(structuredClone(proof.evidence),active.request,source,action,target.effect,id);
    const evidence_ref=saveEvidence({...facts,source_step_id:source.step_id,action_id:action.id,
      binding:source.binding,plan_sha256:source.plan_sha256,request_sha256:source.request_sha256,
      prior_records:refs.slice(),observed_at:new Date().toISOString()},source.sequence);
    row.reconciliation={evidence_ref,id:action.write,subject:source.object_ref,object_id:id,basis:proof.basis,
      actual:proof.actual,steps:ids,prior_records:refs.slice()};
  }
  function seal(row,receipt) {
    if (!active || row.stop) return;
    active.refs.push(receipt);
    if (!row.reconciliation) return;
    identities.set(active.target.object,row.reconciliation.object_id);
    confirmed.set(active.action.write,{refs:[...active.refs,row.reconciliation.evidence_ref],subject:active.row.object_ref});
    active=undefined;
  }
  function reconciled(prior,hash) {
    const item=confirmed.get(prior.id);
    return prior.outcome==='unknown' && item?.subject===prior.subject &&
      item.refs.every(r=>hash(r.file)===r.sha256);
  }
  return {begin,before,anchor,observe,seal,reconciled};
}
module.exports={durableReadback};
