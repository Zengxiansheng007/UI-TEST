/** Package-local P1 rules. The two independent entries are exercised with the same evidence. */
const {isDeepStrictEqual: equal} = require('node:util');
const text = value => typeof value === 'string' && !!value.trim();
const unique = (items,id) => {
  const matches = items?.filter(item => item.step_id === id);
  return matches?.length === 1 ? matches[0] : undefined;
};
const layout = value => typeof value === 'string' ? value.trim().replace(/("[^"]*"|'[^']*'|\x60[^\x60]*\x60|“[^”]*”|‘[^’]*’)|[ \t\r\n]+/g,
  (match, literal) => literal ?? ' ') : value;
const sameIntent = (a,b) => ['condition','action','expected_result'].every(k => layout(a[k]) === layout(b[k]));

function fieldMatches(identity, actual) {
  return text(identity?.role) && (text(identity.id) || text(identity.test_id)) &&
    Object.entries(identity).every(([key,value]) => equal(actual?.[key],value));
}

// A verified value never confers a label, visual appearance, or a different field.
function controlFact(step, prior, selected, actual, row, chrome) {
  if (!sameIntent(step,prior) || actual.write_state === 'write_outcome_unknown' ||
      actual.first_attempt || actual.takeover || step.evidence_required) return null;
  const request = step.chrome ?? {action:'fill', value:step.value, verify:step.observe};
  const verify = request.verify ?? {};
  const wanted = verify.control ?? step.expect;
  if (!wanted || typeof wanted.value !== 'string' ||
      Object.keys(verify).some(key => !['control','frame'].includes(key)) ||
      Object.keys(wanted).some(key => !['selector','label','value'].includes(key)) ||
      (step.expect && (step.expect.value !== wanted.value || step.expect.selector !== wanted.selector))) return null;
  const plan = chrome ? selected.verify : selected.observe;
  const control = actual.control;
  const result = actual.control_result;
  const native = chrome && selected.action === 'select';
  const scope = native ? actual.locator?.selector : plan?.control?.selector;
  const identity = step.field_identity;
  const bound = fieldMatches(identity,control);
  const old = chrome && selected.condition === undefined && selected.business_object === undefined;
  const heading = native && selected.target?.heading;
  const target = selected.business_object ?? (native ? heading : scope);
  if (native && (!text(heading) || actual.action_count !== 1 || actual.locator?.heading_count !== 1 ||
      !equal(actual.locator?.controls,[{selector:scope,enabled:true,options:1}]))) return null;
  if (request.action === 'select' && !native) return null;
  if (!text(scope) || (control && control.selector !== scope) || (identity !== undefined && !bound) ||
      (prior.business_object !== undefined && prior.business_object !== target) ||
      (prior.field_identity !== undefined && !fieldMatches(prior.field_identity,control)) ||
      (prior.value !== undefined && prior.value !== selected.value) ||
      (prior.data !== undefined && !equal(prior.data,selected.data)) ||
      (step.business_object !== target && !(bound && target === scope && step.business_object === wanted.selector)) ||
      (scope !== wanted.selector && !bound && !(native && !wanted.selector && request.action === 'select')) ||
      (request.target && !equal(request.target,selected.target) &&
        !(bound && request.target.selector === wanted.selector && request.target.role === control.role &&
          text(control.accessible_name) && request.target.name === control.accessible_name)) ||
      !sameIntent(step,{...selected,action:chrome ? selected.intent : selected.action,
        condition:old ? row.browser_binding.url : selected.condition}) ||
      actual.action !== (chrome ? selected.intent : selected.action) || actual.expected_result !== selected.expected_result ||
      !equal(step.data,selected.data) || request.value !== selected.value || typeof request.value !== 'string' ||
      actual.verification_actor !== 'playwright' || result?.status !== 'passed' ||
      result.actual?.selector !== scope || result.actual.value !== wanted.value ||
      plan?.control?.value !== wanted.value ||
      (actual.readback && (actual.readback.status !== 'passed' ||
        actual.readback.key === 'value' && actual.readback.actual !== wanted.value))) return null;

  if (Object.hasOwn(wanted,'label') && (!text(wanted.label) || plan.control.label !== wanted.label ||
      result.actual.label !== wanted.label || (control && (control.label !== wanted.label || control.gap)))) return null;
  if (chrome) {
    const locator = actual.locator;
    if (actual.operation !== selected.action || !['fill','select'].includes(selected.action) ||
        actual.action_actor !== 'chrome-devtools-mcp' || actual.action_tool !== 'fill' ||
        !text(actual.action_receipt_ref) || !text(actual.actual_result) ||
        locator?.pageId !== row.browser_binding.pageId || !text(locator.uid) ||
        !locator.snapshot_excerpt?.split(/\s+/).includes('uid=' + locator.uid) ||
        (locator.selector !== undefined && locator.selector !== scope)) return null;
    if (old && !native && (!bound || !text(locator.business_reason) || !text(locator.snapshot_receipt_ref))) return null;
    if (native && (locator.heading !== selected.target?.heading || locator.option !== request.value ||
        !equal(locator.candidates,[locator.uid]) || actual.selection_result?.status !== 'passed' ||
        !equal(actual.selection_result.actual,{selected:[request.value],value:wanted.value}))) return null;
    if ((old || native || control?.role === 'combobox') &&
        !equal(control?.state?.selected,[request.value])) return null;
  } else if (selected.operation !== 'aiInput' || actual.operation !== 'aiInput' || actual.action_actor !== 'midscene' ||
      !control || control.gap || !text(control.label || control.accessible_name)) return null;

  if (actual.status !== 'passed' &&
      !(actual.status==='failed' && actual.findings?.some(f=>f.status==='failed')) &&
      !(actual.status === 'blocked' && chrome && bound &&
      control.role === 'combobox' && text(control.gap) && !control.label && !Object.hasOwn(wanted,'label') &&
      [actual.page_result,actual.interface_result].every(r => !r || r.status === 'not-required'))) return null;
  return {path:'control_result.actual',selector:scope,value:wanted.value,source_status:actual.status,
    ...(wanted.label && {label:wanted.label}),...(control?.gap && {gap:control.gap})};
}

// A selector has meaning only inside its original document. Compare both
// plans with the bound locator and the independent readback before any reuse.
function sameFrame(wanted, planned, actual) {
  const frame = actual.frame;
  if (planned === undefined && wanted === undefined)
    return frame === undefined && actual.locator?.frame === undefined;
  if (!wanted || !planned || !Number.isFinite(frame?.timeOrigin) || frame.timeOrigin <= 0 ||
      !equal(frame, actual.locator?.frame)) return false;
  return [wanted, planned].every(spec =>
    ['selector','url','title'].every(key => text(spec[key])) &&
    Object.entries(spec).every(([key,value]) => frame[key] === value));
}

// Retain the original verdict. A separate visible assertion can survive a display failure.
function verifiedResult(step, actual) {
  if (actual.status === 'passed') return true;
  const verify = step.chrome?.verify ?? step.observe;
  return actual.status === 'failed' && actual.findings?.some(f=>f.status==='failed') &&
    !!verify?.visible && actual.page_result?.status === 'passed' &&
    actual.page_result.selector === verify.visible.selector && actual.page_result.actual === verify.visible.text;
}

// Older snapshot plans may only identify the trigger by its exact accessible
// role/name, receipt, selector and bound URL. Never infer an object from a result.
function originalStep(selected,actual,row) {
  const {target,condition,business_object,action} = selected;
  const locator = actual.locator;
  if (condition !== undefined || business_object !== undefined || !['click','read'].includes(action) ||
      target?.strategy!=='snapshot' || !text(target.selector) || target.selector!==locator?.selector ||
      !text(target.role) || !text(target.name) || !text(locator.snapshot_receipt_ref) ||
      locator.snapshot_excerpt !== 'uid='+locator.uid+' '+target.role+' '+JSON.stringify(target.name) ||
      !text(row.browser_binding?.url)) return selected;
  return {...selected,condition:row.browser_binding.url,business_object:target.selector};
}

// The host, never a draft or an imported observation, selects the reader.
function runtime(context) {
  const path=require('node:path');
  const main=context.suite || process.env.UI_TEST_SUITE || path.resolve(__dirname,'../../ui-test');
  if(!path.isAbsolute(main) || main.includes(path.delimiter)) throw Error('Expected one selected UI-Test suite');
  return {main,python:context.python || process.env.UI_TEST_PYTHON || 'python',
    env:{...process.env,UI_TEST_SUITE:main,PYTHONPATH:path.join(main,'scripts')}};
}

// Use the selected suite's read-only T11 reader to replay reply scope, corrections,
// original digest and registered prefix. Cache for one comparison, never across reviews.
function readHistory(context) {
  const method=context.route==='explore-chrome'?'chrome':'midscene';
  const fs=require('node:fs'), path=require('node:path');
  const dir=path.dirname(context.observations);
  const journal=path.join(dir,'anomaly-decisions.json'), stage=path.join(dir,'stage.json');
  try {
    if (!fs.existsSync(journal) && (!fs.existsSync(stage) ||
        fs.realpathSync(stage)===stage && !JSON.parse(fs.readFileSync(stage)).anomaly_review)) return {};
    const {main,python,env}=runtime(context);
    const layout=JSON.parse(fs.readFileSync(path.join(main,'references/suite-layout.json')));
    const reader=path.resolve(main,layout.review??'../review','scripts/inspect_steps.py');
    const result=require('node:child_process').spawnSync(python,
      ['-B',reader,'--anomalies',context.observations],{windowsHide:true,encoding:'utf8',
        timeout:60000,maxBuffer:16*1024*1024,
        env});
    if (result.status!==0) return {gap:result.stderr?.includes('E_REVIEW_JOURNAL_CONFLICT')
      ? 'review-history-conflict' : 'review-history-unverified'};
    const view=JSON.parse(result.stdout);
    if (view.source_sha256!==context.observations_sha256 || view.run_id!==context.row.run_id ||
        view.schema_version!=='ui-test.'+method+'-anomaly-review.v1') return {gap:'review-history-conflict'};
    return view;
  } catch {
    return {gap:'review-history-unverified'};
  }
}

// This proves one explicitly monitored step, never a broader sequence of steps.
function monitored(step, selected, actual, row) {
  const request=step.chrome?.feedback ?? step.feedback;
  const data=actual.feedback, binding=row.browser_binding;
  if (!binding || request?.expectation!=='no-error' || !equal(selected.feedback,request) ||
      step.chrome?.feedback && step.feedback && !equal(step.feedback,request) ||
      data?.expectation!=='no-error' || !equal(data.binding,binding) || data.step_id!==actual.step_id ||
      !equal(data.document,{url:binding.url,timeOrigin:binding.timeOrigin}) ||
      !equal(data.frame,actual.frame ?? null) || !Array.isArray(request.channels) || !request.channels.length ||
      !equal(data.channels,request.channels) || actual.status!=='passed' ||
      !Array.isArray(actual.findings) || actual.findings.some(f=>f.status!=='note') ||
      !Array.isArray(data.events) || data.events.length || !Array.isArray(data.baseline) ||
      data.actions?.length!==1 || data.actions[0].tool!==actual.action_tool) return false;
  const {started_ms:start,ended_ms:end,termination,gap}=data.coverage??{};
  const at=data.actions[0].at_ms;
  return !gap && termination==='complete' && [start,at,end].every(Number.isFinite) &&
    0<=start && start<=at && at<end;
}

// An unknown transport receipt is not a contradiction. A write still needs
// independent proof of the effect before even a page-only reference is eligible.
function pageOnly(step,actual) {
  const response=actual.interface_result;
  const acceptance=actual.write_result?.acceptance;
  const pageAccepted=acceptance==='accepted' && ['unknown','insufficient'].includes(response?.status);
  return !!step.result_checks && (acceptance==='unknown' || pageAccepted) &&
    !['failed','mismatch','conflict','rejected'].includes(response?.status) &&
    !step.observe && !step.expect && (!step.chrome || equal(step.chrome.verify,{native:true}));
}

function unsafeOutcome(step,actual) {
  return actual.first_attempt || actual.takeover ||
    ['write_outcome_unknown','unknown','outcome-unknown','not-dispatched'].includes(actual.write_state) ||
    ['conflict','rejected'].includes(actual.write_result?.acceptance) ||
    (actual.write_result?.acceptance==='unknown' && !pageOnly(step,actual));
}

// For a historical write the button and URL do not identify the business record.
// Bind both the request and the independently observed result to the same ID.
function objectMatches(step, prior, plan, actual) {
  const verify=plan.verify ?? plan.observe;
  const request=step.chrome?.verify ?? step.observe;
  const id=plan.write_guard?.object?.text ?? plan.object_id ?? verify?.response?.object?.value;
  if ((prior.object_id!==undefined && prior.object_id!==id) ||
      (step.object_id!==undefined && step.object_id!==id)) return false;
  if (!plan.write_guard && !verify?.write) return !request?.write;
  const result=actual.interface_result;
  if(pageOnly(step,actual)) {
    if(actual.write_result.acceptance==='accepted' &&
       (actual.write_result.level!=='accepted' || actual.write_result.object_id!==id || actual.object_id!==id ||
        verify?.write?.level!=='accepted' || verify.response?.object?.value!==id ||
        result.actual===false || result.events?.some(e=>e.accepted===false))) return false;
    const ids=[actual.object_id,actual.write_result.object_id,result?.object?.value,result?.response_object,
      verify?.response?.object?.value].filter(v=>v!=null);
    return text(id) && step.object_id===id && (actual.object_id===id || actual.write_result.object_id===id) &&
      ids.every(v=>v===id) && (!step.chrome?.write_guard || equal(step.chrome.write_guard,plan.write_guard));
  }
  return text(id) && step.object_id===id && actual.write_result?.object_id===id &&
    actual.write_result.acceptance==='accepted' && result?.status==='passed' &&
    result.matches===1 && result.object?.value===id && result.response_object===id &&
    verify?.response?.object?.value===id &&
    (!step.chrome?.write_guard || equal(step.chrome.write_guard,plan.write_guard)) &&
    (!request?.write || equal(request.write,verify.write));
}

function evidenceScope(selected,actual,context,step) {
  const chrome=context.route==='explore-chrome';
  const view=context.review ??= readHistory(context);
  const coverage=actual.feedback?.coverage;
  const findings=(actual.findings??[]).map(f=>{
    const history=(view.history??[]).filter(h=>h.selected.includes(f.occurrence_id))
      .map(({revision,reply_id,group_id,decision,revise,basis,counterevidence})=>
        ({revision,reply_id,group_id,decision,revise,basis,...(counterevidence && {counterevidence})}));
    return {...f,history,effective:history.at(-1)?.decision ?? f.status};
  });
  const plan=chrome ? originalStep(selected,actual,context.row) : selected;
  return {
    source_status:actual.status, condition:plan.condition ?? (chrome ? context.row.browser_binding?.url : null),
    business_object:plan.business_object ?? actual.control?.selector ?? plan.target?.heading ?? null,
    object_id:plan.write_guard?.object?.text ?? plan.object_id ?? (plan.verify ?? plan.observe)?.response?.object?.value ?? null,
    action:chrome ? plan.intent : plan.action, operation:actual.operation,
    data:plan.data ?? null, value:plan.value ?? null, expected_result:plan.expected_result,
    assertion:step.chrome?.verify ?? step.observe ?? step.expect ?? null,
    process:step.chrome?.feedback ?? step.feedback ?? null, required:step.evidence_required ?? null,
    image_missing_reason:actual.image_missing_reason ?? null,
    ...(actual.images?.length && {images:actual.images}),
    ...(actual.write_state && {write_state:actual.write_state}),
    ...(actual.reason && {reason:actual.reason}),
    findings, feedback_coverage:coverage ?? null,
    technical_coverage:actual.technical?.coverage ?? null,
    monitoring_gap:coverage?.gap ?? (coverage?.termination==='complete' ? null : 'monitoring-not-recorded'),
    review_revision:view.revision ?? null, review_gap:view.gap ?? null, sync_required:!!view.sync_required
  };
}

// Compare the original command, not the wording, run or current locator alone.
function writeAction(s) {
  const a=s?.chrome ?? s;
  const verify=a?.verify ?? a?.observe;
  return !!a && a.target?.strategy!=='query' && !!(a.write_guard || verify?.write ||
    a.risk_level==='r2-ui-write-test' || ['POST','PUT','PATCH','DELETE'].includes(verify?.response?.method));
}

function overlaps(step, original, old) {
  const action=step.chrome ?? step;
  const response=action.verify?.response ?? action.observe?.response;
  const previous=original?.verify?.response ?? original?.observe?.response ?? old.interface_result;
  if (text(response?.pathname) && text(previous?.pathname)) {
    const same=['pathname','method'].every(k=>response[k]===previous[k]) &&
      (!previous.origin || !response.origin || previous.origin===response.origin);
    if (same) {
      const a=response.object,b=previous.object;
      // Only two positively identified records can distinguish two writes to one endpoint.
      return !(text(a?.key) && a.key===b?.key && a.source===b.source &&
        text(a.value) && text(b.value) && a.value!==b.value);
    }
  }
  const priorId=old.write_result?.object_id ?? original?.write_guard?.object?.text ??
    previous?.object?.value ?? original?.object_id;
  const proposedId=action.write_guard?.object?.text ?? response?.object?.value ?? step.object_id;
  if (text(priorId) && priorId===proposedId && writeAction(step) &&
      !(text(response?.pathname) && text(previous?.pathname) && response.pathname!==previous.pathname)) return true;
  if (old.step_id===step.step_id || old.action===step.action ||
      text(step.business_object) && [original?.business_object,original?.target?.selector,
        original?.target,old.locator?.selector].includes(step.business_object) ||
      text(action.target) && action.target===original?.target) return true;
  // Do not dispatch an unbound write over a known write after cosmetic changes.
  return writeAction(step) && !(text(response?.pathname) && text(previous?.pathname)) &&
    (writeAction(original) || old.write_state || old.write_result?.acceptance ||
      ['unknown','outcome-unknown'].includes(old.status));
}

// Read only P1 reservations. Chrome also checks its own publisher records
// and verified non-dispatch separately. Missing receipts never restore a claim.
function priorP1Write(root,steps,selected,url,includeChrome) {
  const next=steps.filter(s=>selected.has(s.step_id) && writeAction(s));
  if (!next.length) return;
  const fs=require('node:fs'),path=require('node:path');
  const reviews=path.join(fs.realpathSync(root),'P1评审');
  if (!fs.existsSync(reviews)) return;
  if (fs.realpathSync(reviews)!==reviews) throw Error('Invalid P1 history directory');
  for (const folder of fs.readdirSync(reviews,{withFileTypes:true})) {
    if (!folder.isDirectory()) continue;
    const dir=path.join(reviews,folder.name);
    if (fs.realpathSync(dir)!==dir) throw Error('Invalid P1 history directory');
    for (const name of fs.readdirSync(dir)) {
      if (!/^(?:review-[a-f0-9]{32}\.)?midscene-write\.json$/.test(name) &&
          !(includeChrome && /^(?:review-[a-f0-9]{32}\.)?chrome-plan\.json$/.test(name))) continue;
      const file=path.join(dir,name);
      if (fs.realpathSync(file)!==file) throw Error('Invalid P1 claim');
      const plan=JSON.parse(fs.readFileSync(file));
      if (url && plan.target_url && new URL(url).href!==new URL(plan.target_url).href) continue;
      for (const old of plan.steps.filter(writeAction)) {
        const conflict=next.find(s=>overlaps(s,old,{...old,action:old.intent??old.action,status:'unknown'}));
        if (conflict) return {reason:'prior-write-plan-reserved',step_id:conflict.step_id,
          prior_run_id:plan.run_id,prior_step_id:old.step_id};
      }
    }
  }
}

// Compare a native assertion at its recorded business instant. The snapshot,
// original plan and per-result receipt are independent checks.
function qualified(context) {
  if (!context.qualified) {
    const path=require('node:path'), {row}=context;
    const {main,python,env}=runtime(context);
    const reader=path.join(main,'scripts/p1_native.py');
    const run=require('node:child_process').spawnSync(python,['-B','-X','utf8',reader,
      context.observations,context.observations_sha256,row.run_id,row.case_id,row.branch_id,row.attempt_ref],
      {env,encoding:'utf8',windowsHide:true,timeout:60000});
    context.qualified=new Map(run.status===0 ? Object.entries(JSON.parse(run.stdout)) : []);
  }
  return context.qualified;
}

function checksOf(step) {
  const checks=step.result_checks;
  if(!Array.isArray(checks) || !checks.length || checks.some(c=>!text(c?.id) || !Object.hasOwn(c,'expected')) ||
      new Set(checks.map(c=>c.id)).size!==checks.length ||
      !checks.some(c=>(c.kind??'business')==='business')) throw Error('Invalid native P1 result checks');
  return checks.filter(c=>(c.kind??'business')==='business');
}

function sourceCase(draft,steps) {
  if (!steps.some(s=>s.result_checks)) return;
  return {version:'1.3',case_id:draft.id,source:draft.source??draft.id,steps:steps.map(step=>{
    checksOf(step);
    const {step_id,action,expected_result,result_checks,evidence_required}=step;
    return {step_id,action,expected_result,result_checks,operation:step.chrome?.action??step.operation,
      ...(evidence_required && {evidence_required}),...(!step.chrome && {target:step.target}),
      ...(!step.chrome && step.value!==undefined && {value:step.value})};
  })};
}

function technicalChecks(step,source,actual,ids) {
  return step.result_checks.filter(c=>c.kind==='technical').map(check=>{
    const rows=(actual.results??[]).filter(r=>r.result_id===check.id);
    const original=source.result_checks.filter(c=>c.id===check.id);
    if(original.length!==1 || !equal(original[0],check))
      return {id:check.id,status:'unreadable',reason:'technical-criterion-mismatch'};
    if(rows.length!==1 || !ids.includes(check.id))
      return {id:check.id,status:'unreadable',reason:'technical-original-unverified'};
    return {id:check.id,status:rows[0].status,evidence:rows[0].evidence};
  });
}

// Bind a usable original to this business object and the collector's exact
// post-action moment. Locator and submission context never prove a later result.
function originalAtStep(inspected,context,plan,actual,object) {
  if(!inspected.original_page) return false;
  const chrome=context.route==='explore-chrome';
  const subject=plan.business_object??(plan.verify??plan.observe)?.response?.object?.value??object;
  const point=actual.status==='failed'?'failure':actual.status==='blocked'?'blocked':
    (plan.verify??plan.observe)?.write?'final':['read','aiQuery'].includes(actual.operation)?'query':'ordinary';
  if(plan.timepoint && ![point,'after','after-scroll'].includes(plan.timepoint)) return false;
  const expected=chrome || actual.object_ref ? point : point+'-'+(actual.dispatch_count||0);
  const {main}=runtime(context);
  const {verifiedOriginal}=require(require('node:path').join(main,'scripts/observer/page_evidence.cjs'));
  return actual.images.some(image=>{
    const file=inspected.original_page[image.capture_id];
    if(!file || image.point!==point || image.object_ref!==subject || image.full_page!==true ||
       image.missing_reason || image.locator_only || (image.support??'direct')!=='direct') return false;
    const scroll=image.moment_ref==='after-scroll' && !!plan.reveal && image.revealed===true;
    if(plan.timepoint==='after-scroll' ? !scroll : !scroll && image.moment_ref!==expected) return false;
    return verifiedOriginal(file,image);
  });
}

function nativeFact(step,prior,plan,actual,context) {
  const {row,route}=context, chrome=route==='explore-chrome';
  const source=unique(row.original_requirements?.steps,prior.step_id);
  const intent=chrome ? plan.intent : plan.action;
  const op=chrome ? plan.action : plan.operation;
  const target=chrome ? plan.target?.name : plan.target;
  const object=plan.business_object??target;
  const condition=plan.condition??row.browser_binding?.url;
  const action=step.chrome??step;
  const operation=x=>({aiInput:'fill',aiTap:'click'})[x]??x;
  const request=step.chrome ? action.action : step.operation;
  const wanted=checksOf(step);
  const disabled=reason=>({reason,unavailable:true});
  if (unsafeOutcome(step,actual)) return disabled('ambiguous-or-unconfirmed-outcome');
  if (!source || !text(object) || !sameIntent(step,prior) ||
      !equal(step.data,plan.data) || (source.data!==undefined && !equal(source.data,plan.data)) ||
      (plan.value!==undefined && !equal(actual.business_data,{[target]:plan.value})) ||
      (prior.operation!==undefined && prior.operation!==op) ||
      (source.value!==undefined && source.value!==plan.value) ||
      (step.value!==undefined && step.value!==plan.value) ||
      (actual.object_id!==undefined && actual.object_id!==step.object_id) ||
      ['unknown','outcome-unknown'].includes(actual.status) ||
      ['unknown','outcome-unknown'].includes(actual.write_state) || step.business_object!==object || prior.business_object!==object ||
      step.condition!==condition || (step.source_step_id??step.step_id)!==prior.step_id ||
      source.action!==prior.action || source.operation!==op || source.expected_result!==prior.expected_result ||
      !equal(source.result_checks,prior.result_checks) || !equal(prior.data,plan.data) ||
      prior.value!==plan.value || (action.value??step.value)!==plan.value ||
      [source,prior].some(s=>s.target!==undefined && !equal(s.target,plan.target)) ||
      operation(request)!==operation(op) || (step.chrome ? action.target.name : step.target)!==target ||
      (chrome && step.chrome && !equal(action.target,plan.target)) ||
      (step.timepoint??null)!==(plan.timepoint??null) || (prior.timepoint??null)!==(plan.timepoint??null) ||
      step.observe || step.expect || step.chrome && !equal(step.chrome.verify,{native:true}) ||
      actual.action!==intent || actual.operation!==op || actual.expected_result!==plan.expected_result ||
      !sameIntent(step,{condition,action:intent,expected_result:plan.expected_result}))
    return disabled('native-scope-mismatch');
  if (chrome ? actual.action_actor!=='chrome-devtools-mcp' || !text(actual.action_receipt_ref) ||
       actual.dispatch_count!==1 || actual.native_trace?.pageId!==row.browser_binding.pageId ||
       actual.native_trace?.action_receipt_ref!==actual.action_receipt_ref ||
       (op==='read'?actual.action_tool!=='take_snapshot':actual.action_tool!==op) :
       actual.action_target!==target || actual.action_tool!==op ||
       (op==='read'?actual.action_actor!=='none':actual.action_actor!=='midscene' ||
        actual.dispatch_count!==1 || actual.dispatch_outcome!=='returned' || !text(actual.action_receipt_ref) ||
        !actual.native_actions?.some(a=>a.verified && a.action_receipt_ref===actual.action_receipt_ref &&
          a.actor==='midscene' && a.tool===op && a.target===target)))
    return disabled('native-action-unverified');
  const inspected=qualified(context).get(prior.step_id);
  if(!inspected) return disabled('native-original-unverified');
  const {ids,effective}=inspected;
  if(pageOnly(step,actual)) {
    const accepted=actual.write_result.acceptance==='accepted';
    const verified=actual.write_state==='write_succeeded_verified' || ['verified','passed'].includes(effective);
    const write=writeAction(plan) || actual.write_state || op!=='read';
    if(effective==='mismatch' || (accepted ? !inspected.accepted_notice : write && !verified))
      return disabled('ambiguous-or-unconfirmed-outcome');
  }
  const results=[],missing=[];
  for(const check of wanted) {
    const criterion=source.result_checks.filter(c=>c.id===check.id);
    if(criterion.length!==1 || !equal(criterion[0],check)) return disabled('native-criterion-mismatch');
    const observed=(actual.results??[]).filter(r=>r.result_id===check.id);
    if(observed.length===1 && ids.includes(check.id)) results.push(observed[0]);
    else missing.push(check.id);
  }
  const proof={results,missing,action_actor:actual.action_actor,verification_actor:actual.verification_actor,
    action_receipt_ref:actual.action_receipt_ref??null,condition,business_object:object,source_step_id:prior.step_id};
  const technical=technicalChecks(step,source,actual,ids);
  if(technical.length) proof.technical=technical;
  if(pageOnly(step,actual)) {
    proof.interface=actual.interface_result?.status??'unknown';
    proof.acceptance=actual.write_result.acceptance;
  }
  const required=[source,plan,actual,step].map(s=>s.evidence_required).filter(Boolean);
  if(required.includes('original-page')) {
    const hasPage=actual.images?.some(image=>image.full_page===true && image.path && !image.missing_reason);
    proof.original_page=originalAtStep(inspected,context,plan,actual,object)?'verified':hasPage?'unverified':'missing';
  }
  if(required.some(value=>value!=='original-page' || proof.original_page!=='verified'))
    return {...disabled('missing-required-visual-evidence'),proof};
  // The replayed history is scoped to this occurrence in this attempt. Keep the original
  // assertion intact when a later reply supersedes it, including a subsequent reopening.
  const adverse=evidenceScope(plan,actual,context,step).findings.flatMap(f=>{
    const last=f.history.at(-1);
    return last?.decision==='confirm_fail' && wanted.some(c=>c.id===last.counterevidence?.required_id)
      ? [{occurrence_id:f.occurrence_id,reply_id:last.reply_id,...last.counterevidence}] : [];
  });
  if (adverse.length) {
    proof.counterevidence=adverse;
    return {...disabled('observed-mismatch'),proof};
  }
  if (results.some(r=>r.status==='mismatch')) return {...disabled('observed-mismatch'),proof};
  if (missing.length) return {reason:'native-result-missing',proof,unavailable:request!=='read' ||
    step.recoverable!==true || step.transient===true || source.transient===true || plan.transient===true};
  return {proof};
}

function gapStep(step,entry) {
  const missing=entry.prior_ref?.scope?.native?.missing;
  return missing?.length ? {...step,result_checks:step.result_checks.filter(c=>missing.includes(c.id))} : step;
}


function classify(step, p0, context, verifyOther) {
  const {row,plan,route,observations,observations_sha256,plan_sha256} = context;
  const written = p0.steps.filter(prior => sameIntent(prior,step) &&
    (!step.source_step_id || prior.step_id===step.source_step_id));
  const base = {step_id:step.step_id,p0_step_ids:written.map(s=>s.step_id),execution:'not-executed',
    current_ref:null,status:'not-executed'};
  if (step.source_step_id && !written.length)
    return {...base,classification:'insufficient-evidence',reason:'source-step-mismatch',unavailable:true,p0_ref:null};
  let reason = 'missing-or-mismatched-evidence';
  const chrome = route === 'explore-chrome';
  for (const prior of written) {
    const original = unique(plan,prior.step_id);
    const actual = unique(row?.steps,prior.step_id);
    if (!original || !actual) {
      reason = 'missing-or-ambiguous-step-scope';
      continue;
    }
    const selected = chrome ? originalStep(original,actual,row) : original;
    const ref={observations,observations_sha256,stage:route,plan_sha256,run_id:row.run_id,
      case_id:row.case_id,branch_id:row.branch_id,attempt_ref:row.attempt_ref,step_id:prior.step_id};
    if (step.result_checks) {
      ref.scope=evidenceScope(original,actual,context,step);
      base.prior_ref??=ref;
    }
    if (unsafeOutcome(step,actual)) {
      reason = 'ambiguous-or-unconfirmed-outcome';
      continue;
    }
    if (!objectMatches(step,prior,selected,actual) ||
        (prior.business_object !== undefined && selected.business_object !== undefined &&
          prior.business_object !== selected.business_object) ||
        (step.business_object !== selected.business_object && selected.business_object !== undefined &&
          !step.field_identity) || (step.field_identity && !fieldMatches(step.field_identity,actual.control))) {
      reason = 'business-object-mismatch';
      continue;
    }
    if ((prior.data !== undefined && !equal(prior.data,selected.data)) || !equal(step.data,selected.data)) {
      reason = 'business-input-mismatch';
      continue;
    }
    const versions=[context.case_version,row.case_version,row.version,row.binding?.version]
      .filter(value=>value!==undefined);
    const version = versions.length ? versions[0] : 'sha256:'+plan_sha256;
    if (!text(version) || versions.some(v=>v!==version) ||
        [p0.version,p0.case_version].some(v=>v!==undefined && v!==version)) {
      reason = 'case-version-mismatch';
      continue;
    }
    ref.case_version=version;
    const scope = ref.scope ??= evidenceScope(original,actual,context,step);
    if (scope.review_gap) {
      reason = scope.review_gap;
      continue;
    }
    // A step can prove its own scoped no-error assertion, never a whole process.
    if (step.evidence_required === 'error-free-process' ||
        [step.feedback,step.chrome?.feedback].some(spec=>spec?.expectation==='no-error') &&
          !(chrome && monitored(step,selected,actual,row))) {
      reason = scope.monitoring_gap ? 'process-monitoring-gap' : 'process-not-proven';
      continue;
    }
    if (step.result_checks) {
      const fact=nativeFact(step,prior,original,actual,context);
      if(fact.proof) scope.native=fact.proof;
      if(step.transient && fact.reason)
        return {...base,classification:'insufficient-evidence',p0_ref:null,prior_ref:ref,
          reason:'instant-expired',unavailable:true};
      if(fact.reason) return {...base,classification:'insufficient-evidence',p0_ref:null,prior_ref:ref,
        reason:fact.reason,unavailable:fact.unavailable};
      delete base.prior_ref;
      return {...base,classification:'reference',p0_ref:ref};
    }
    const viewport = selected.target?.strategy === 'viewport';
    if (step.evidence_required === 'color') {
      reason = 'color-requires-verified-original-image';
      continue;
    }
    if (step.evidence_required && !(step.evidence_required === 'visual-click' && viewport)) {
      reason = 'missing-required-visual-evidence';
      continue;
    }
    if (viewport) reason = 'viewport-requires-before-image-mapping-and-readback';
    const fill = step.chrome ? ['fill','select'].includes(step.chrome.action) : step.operation === 'aiInput';
    const verify = step.chrome?.verify ?? step.observe;
    const planned = chrome ? selected.verify : selected.observe;
    if (!sameFrame(verify?.frame, planned?.frame, actual)) {
      reason = 'frame-scope-mismatch';
      continue;
    }
    const onlyControl = fill && verify?.control && !verify.visible && !verify.response;
    let fact;
    if (onlyControl) {
      fact = controlFact(step,prior,selected,actual,row,chrome);
      if (!fact) continue;
    } else if (!verifyOther(selected,actual)) {
      if (!viewport && chrome && (!text(selected.condition) || !text(selected.business_object)))
        reason = 'missing-or-ambiguous-step-scope';
      continue;
    }
    if(fact) ref.fact=fact;
    return {...base,classification:'reference',p0_ref:ref};
  }
  return {...base,classification:written.length?'insufficient-evidence':'new-branch',p0_ref:null,
    ...(written.length && {reason}),
    ...(step.result_checks && written.length && {unavailable:true})};
}

module.exports = {sourceCase,nativeFact,gapStep,priorP1Write,overlaps,writeAction,classify,controlFact,sameIntent,verifiedResult,evidenceScope,objectMatches};
