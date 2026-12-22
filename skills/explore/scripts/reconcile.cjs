'use strict';
// Read the old packet in its original order. No agent, navigation, callback
// actions or writable execution attempt are created by this entry.
const fs = require('node:fs');
const {isDeepStrictEqual:equal} = require('node:util');
const {documentIdentity} = require('../../ui-test/scripts/observer/chrome_page.cjs');
const {inspectFields} = require('../../ui-test/scripts/observer/write_chain.cjs');
const {originalEffects} = require('./attempt_binding.cjs');
const text = value => typeof value==='string' && !!value.trim();

async function reconcile({consent,outputRoot,runId,page,authorize,poc}) {
  const {instruction:i,task_id} = consent;
  if (i.source!=='user' || ![task_id,i.ref,i.text,i.run_id,i.dispatch_ref,i.object,i.account,i.recipients].every(text)
      || typeof authorize!=='function' || !page || i.run_id===runId) throw Error('E_RECONCILE_INPUT');
  const {attempt,journal,effects,ordered,observed} = originalEffects(outputRoot,task_id,i.run_id,i.dispatch_ref,i.object);
  // Old standalone receipts did not distinguish a missing POC from a non-POC attempt.
  if (attempt.mode==='standalone' && !Object.hasOwn(attempt.scope??{},'poc') ||
      !equal(attempt.scope?.poc??null,poc?.scope??null)) throw Error('E_RECONCILE_SCOPE');
  const claimed = effects.filter(e=>e.claim);
  const latest = claimed.at(-1);
  const source = {task_id,run_id:i.run_id,dispatch_ref:i.dispatch_ref};
  if (!latest || claimed.some(({claim})=>claim.object!==i.object || claim.scope.recipients!==i.recipients ||
      claim.scope.account!==i.account)) throw Error('E_RECONCILE_SCOPE');
  const result = {original:source,run_id:runId,instruction_ref:i.ref,at:new Date().toISOString(),
    status:'unknown',cases:[],not_executed:[]};
  const decision = {...attempt,journal};
  const {assertCurrent} = require('./first_consent.cjs');
  const current = d => {
    if (!d?.allowed) return false;
    try {
      assertCurrent(decision,d.step_id,'resume');
      return true;
    } catch { return false; }
  };
  for (const item of attempt.intent.filter(c=>effects.some(e=>e.case_id===c.id))) {
    const row = {case_id:item.id,verified:false,effects:[]};
    result.cases.push(row);
    const allowed = await authorize({...source,case_id:item.id,operation:'read',object:i.object,
      account:i.account,recipients:i.recipients,run_id:runId,original_run_id:i.run_id})===true;
    for (const {step,claim,decision:d} of effects) {
      const active = current(d);
      row.effects.push({step_id:step.step_id,effect:d.scope.effect,dispatch_ref:claim?.dispatch_ref,
        reserved_at:claim?.at,active,remaining:claim || !active ? 0 : 1});
    }
    if (!allowed || row.effects.some(e=>!e.active)) {
      row.reason='当前许可已失效或只读核对未获准';
      continue;
    }
    const guard = latest.step.write_guard ?? latest.step.recovery_guard;
    const fields = {account:item.session_guard??guard?.account,object:guard?.object,
      audience:guard?.audience,state:{...guard?.state,text:guard?.state?.after}};
    for (const name of ['content','attachments']) if (guard?.[name]) fields[name]=guard[name];
    for (const [n,{step}] of claimed.entries()) {
      const g = step.write_guard ?? step.recovery_guard;
      fields['record_'+n]={selector:g?.records?.selector,text:i.object};
    }
    const selectors=Object.fromEntries(Object.entries(fields).map(([key,f])=>[key,f?.selector]));
    if (fields.object?.text!==i.object || fields.account?.text!==i.account || fields.audience?.text!==i.recipients ||
        Object.values(fields).some(f=>!text(f?.selector) || !text(f.text)) ||
        new Set(Object.values(selectors)).size!==Object.keys(fields).length) {
      row.reason='原执行包缺少独立对象、状态、接收范围或写入记录定位';
      continue;
    }
    try {
      if (poc) await poc.inspect();
      const before = await documentIdentity(page);
      if (before.url!==latest.claim.scope.entry || !Number.isFinite(before.timeOrigin)) throw Error();
      const actual = await page.evaluate(inspectFields,selectors);
      if (!equal(before,await documentIdentity(page))) throw Error();
      if (poc) await poc.clean(actual);
      const changed = Object.keys(fields).filter(k=>actual[k]!==fields[k].text);
      Object.assign(row,{verification_actor:'playwright',actual,changed,document:before});
      row.verified = !changed.length;
      if (!row.verified) row.reason='原对象、接收范围或最终写入事实未核实';
    } catch {
      row.reason='无法读取同一业务页的可见事实';
    }
  }
  if (result.cases.length && result.cases.every(row=>row.verified)) result.status='reconciled';
  const reason = result.status==='unknown' ? '原写入结果未知，停止依赖步骤，禁止重复提交' : '本次仅对账，未启动后续操作';
  result.unconfirmed_steps = [];
  for (const {step_id} of ordered.slice(ordered.indexOf(latest.step)+1)) {
    const dispatch=observed.get(step_id);
    if (!dispatch) result.not_executed.push({step_id,reason});
    else if (dispatch!=='observed') result.unconfirmed_steps.push({step_id,dispatch});
  }
  fs.appendFileSync(journal,JSON.stringify({task_id,run_id:runId,reconciliation:result})+'\n',{flush:true});
  return result;
}

module.exports={reconcile};
