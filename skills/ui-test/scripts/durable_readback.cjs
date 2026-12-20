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

function durableReadback(plan,scope,host) {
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
    active={row,action,target,title,ids,checks:[],refs:[],identity:proof.object_id??null};
    return {steps:ids,object_id:active.identity,title};
  }
  function before(step) {
    if (!active) return;
    check(step.step_id===active.ids[active.refs.length-1] && !step.credential_entry &&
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
    row.reconciliation={id:action.write,subject:source.object_ref,object_id:id,basis:proof.basis,
      actual:proof.actual,steps:ids,prior_records:refs.slice()};
  }
  function seal(row,receipt) {
    if (!active || row.stop) return;
    active.refs.push(receipt);
    if (!row.reconciliation) return;
    identities.set(active.target.object,row.reconciliation.object_id);
    confirmed.set(active.action.write,{refs:active.refs,subject:active.row.object_ref});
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
