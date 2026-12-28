'use strict';
// The approved adapter identifies a missing target, never its answer or an executable action.
const {isDeepStrictEqual:equal}=require('node:util');
const text=x=>typeof x==='string' && !!x.trim();
const now=()=>new Date().toISOString();
const fail=()=>{throw Error('E_INTERACTIVE_LIMITED_READ');};

// This same, closed function runs first as a geometry probe, then on the selected
// executor. No page-supplied script, selector, input, API request or click.
function region({id,prior}) {
  const nodes=Array.from(document.querySelectorAll('[id]')).filter(n=>n.id===id);
  if (nodes.length!==1) return null;
  const node=nodes[0],timeOrigin=performance.timeOrigin;
  const measure=()=>{
    const {top,left,width,height,right,bottom}=node.getBoundingClientRect();
    const visible=top>=0 && left>=0 && bottom<=innerHeight && right<=innerWidth;
    if (!node.isConnected || !width || !height || getComputedStyle(node).visibility!=='visible') return null;
    return {timeOrigin,visible,top,left,width,height};
  };
  const before=measure();
  if (!prior) return before;
  if (!before || before.visible || Object.keys(before).some(key=>before[key]!==prior[key])) return null;
  Element.prototype.scrollIntoView.call(node,{block:'center',inline:'center',behavior:'instant'});
  return measure();
}

function allowed(rule,id,chrome) {
  if (!rule || ![rule.account,rule.recipient].every(text) || !Number.isSafeInteger(rule.limit) ||
      rule.limit<=0 || rule.review_only || rule.reopened) return false;
  const decision=rule.decisions?.[id];
  if (rule.decisions!==undefined && decision!=='approve') return false;
  if (rule.phase==='p0') return true;
  if (rule.phase==='p1-before') return text(rule.plan_ref);
  return rule.phase==='p1-after' && text(rule.project_ref) &&
    (!chrome && !rule.new_target || decision==='approve' && text(rule.selection_ref));
}

// The approved request binds the detached P1 decision. Reopen it before
// starting an actor and recheck live permission even when no scrolling is needed.
function phaseAuthority(host,h,plan) {
  const {scope,run_id,plan_sha256,files,project,stage}=h,rule=scope.limited_read;
  if (rule===undefined || rule?.phase==='p0') return;
  const name=rule?.authority_file,chrome=stage==='explore-chrome';
  if (!text(name) || !Object.hasOwn(files,name)) fail();
  const path=require('node:path').resolve(project,name),fs=require('node:fs');
  const expected={run_id,executor:plan.executor,plan_sha256,order:plan.order,approval_ref:scope.approval_ref,
    target_ref:scope.target_ref,disclosure:scope.disclosure,limited_read:rule};
  const current=step_id=>{
    if (!allowed(rule,step_id,chrome) || fs.realpathSync(path)!==path) fail();
    const bytes=fs.readFileSync(path);
    if (require('node:crypto').createHash('sha256').update(bytes).digest('hex')!==files[name] ||
        !equal(JSON.parse(bytes),expected) ||
        host.permitLimitedRead?.(structuredClone({...expected,...rule,stage,step_id,check:'phase'}))!==true) fail();
  };
  for (const step_id of plan.order) current(step_id);
  return current;
}

function limitedRead({host,h,validate,agent}) {
  const {scope,run_id,stage}=h,rule=scope.limited_read;
  if (rule===undefined) return;
  const {page,pageId}=host,chrome=stage==='explore-chrome';
  let spent=0;
  const seen=new Set();
  return async function prepare({row,step,source,subject,window,checkPermission}) {
    if (!source || step.credential_entry || step.autosave || step.display_order ||
        step.result_checks.some(c=>c.wait==='receipt')) return;
    const {case_id,branch_id,step_id,object_ref,attempt_ref}=row;
    for (const check of step.result_checks) {
      if ((check.kind??'business')!=='business' || check.wait!=='direct' || check.require_change) continue;
      const result_id=check.id;
      const original=source.result_checks?.find(c=>c.id===result_id);
      if (!original || original.wait!=='direct' || (original.kind??'business')!=='business' ||
          original.target!==check.target || original.area!==check.area) continue;
      const request={run_id,stage,case_id,branch_id,attempt_ref,step_id,result_id,object_ref,
        area:check.area,target:check.target,account:rule?.account,recipient:rule?.recipient,
        approval_ref:scope.approval_ref,target_ref:scope.target_ref,disclosure:scope.disclosure,
        phase:rule?.phase,plan_ref:rule?.plan_ref,selection_ref:rule?.selection_ref,project_ref:rule?.project_ref};
      const inspect=async()=>structuredClone(await host.inspectLimitedRead?.(structuredClone(request)));
      const facts=await inspect();
      window.signal.throwIfAborted();
      if (facts===null) continue;
      const record={result_id,object_ref,approval_ref:scope.approval_ref,at:now(),outcome:'denied',
        reason:'scope',actor:chrome?'chrome-devtools-mcp':'midscene'};
      (row.limited_reads??=[]).push(record);
      if (!text(facts?.observation_ref) || !text(facts?.element_id) || !text(check.target) ||
          !text(check.area) || scope.environment!=='test' || !allowed(rule,step_id,chrome)) fail();
      record.observation_ref=facts.observation_ref;
      record.reason='unprotected';
      if (facts.first_preserved!==true || facts.transient_preserved!==true) fail();
      record.reason='unsafe';
      if (facts.missing!==true || facts.natural_insufficient!==true || facts.safe_arrival!==true ||
          facts.read_only!==true || facts.autosave!==false || facts.changes_read_state!==false ||
          facts.expands_disclosure!==false || host.prepareNativeView!==undefined) fail();
      const id=facts.element_id;
      const permit=()=>{
        window.signal.throwIfAborted();
        checkPermission();
        if (window.blocked() || !text(subject()) || subject()!==object_ref ||
            host.permitLimitedRead?.({...request,element_id:id,observation_ref:facts.observation_ref})!==true) fail();
      };
      record.reason='permission';
      permit();
      await validate();
      permit();
      const before=await page.evaluate(region,{id});
      permit();
      if (!before || !Number.isFinite(before.timeOrigin) || typeof before.visible!=='boolean') fail();
      if (before.visible) {
        row.limited_reads.pop();
        if (!row.limited_reads.length) delete row.limited_reads;
        continue;
      }
      const key=JSON.stringify([case_id,branch_id,step_id,result_id]);
      record.reason='limit';
      if (spent>=rule.limit || seen.has(key)) fail();
      record.reason='permission';
      if (!equal(facts,await inspect())) fail();
      permit();
      await validate();
      permit();
      const program='() => ('+region.toString()+')('+JSON.stringify({id,prior:before})+')';
      const sdk=agent()?.interface;
      if (chrome ? typeof host.call!=='function' : sdk?.underlyingPage!==page || typeof sdk.evaluateJavaScript!=='function') fail();
      seen.add(key);
      spent++;
      Object.assign(record,{before,at:now(),outcome:'attempted',reason:'outside',ordinal:spent});
      let result;
      if (chrome) {
        const receipt=await host.call('evaluate_script',{function:program,pageId});
        if (!text(receipt?.ref) || receipt.error || receipt.pageId!==undefined && receipt.pageId!==pageId) fail();
        record.tool_ref=receipt.ref;
        result=JSON.parse(receipt.text.match(/\{.*\}/s)?.[0]??'null');
      } else {
        result=await sdk.evaluateJavaScript('('+program+')()');
      }
      permit();
      await validate();
      permit();
      const after=await page.evaluate(region,{id});
      permit();
      if (!after || after.timeOrigin!==before.timeOrigin || !after.visible || !equal(after,result)) fail();
      Object.assign(record,{after,outcome:'restored',ended_at:now()});
      return permit;
    }
  };
}
module.exports={limitedRead,phaseAuthority};
