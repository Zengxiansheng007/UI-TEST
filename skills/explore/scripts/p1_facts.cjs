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

// Use the selected suite's read-only T11 reader to replay reply scope, corrections,
// original digest and registered prefix. Cache for one comparison, never across reviews.
function readHistory(context) {
  if (context.route!=='explore-chrome') return {};
  const fs=require('node:fs'), path=require('node:path');
  const dir=path.dirname(context.observations);
  const journal=path.join(dir,'anomaly-decisions.json'), stage=path.join(dir,'stage.json');
  try {
    if (!fs.existsSync(journal) && (!fs.existsSync(stage) ||
        fs.realpathSync(stage)===stage && !JSON.parse(fs.readFileSync(stage)).anomaly_review)) return {};
    const main=path.resolve(__dirname,'../../ui-test');
    const reader=path.resolve(__dirname,'../../review/scripts/inspect_steps.py');
    const result=require('node:child_process').spawnSync('python',
      ['-B',reader,'--anomalies',context.observations],{windowsHide:true,encoding:'utf8',
        timeout:60000,maxBuffer:16*1024*1024,
        env:{...process.env,PYTHONPATH:path.join(main,'scripts'),UI_TEST_SUITE:process.env.UI_TEST_SUITE || main}});
    if (result.status!==0) return {gap:result.stderr?.includes('E_REVIEW_JOURNAL_CONFLICT')
      ? 'review-history-conflict' : 'review-history-unverified'};
    const view=JSON.parse(result.stdout);
    if (view.source_sha256!==context.observations_sha256 || view.run_id!==context.row.run_id ||
        view.schema_version!=='ui-test.chrome-anomaly-review.v1') return {gap:'review-history-conflict'};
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

// For a historical write the button and URL do not identify the business record.
// Bind both the request and the independently observed result to the same ID.
function objectMatches(step, prior, plan, actual) {
  const id=plan.write_guard?.object?.text ?? plan.object_id ?? plan.verify?.response?.object?.value;
  if ((prior.object_id!==undefined && prior.object_id!==id) ||
      (step.object_id!==undefined && step.object_id!==id)) return false;
  if (!plan.write_guard && !plan.verify?.write) return true;
  const result=actual.interface_result;
  return text(id) && step.object_id===id && actual.write_result?.object_id===id &&
    actual.write_result.acceptance==='accepted' && result?.status==='passed' &&
    result.matches===1 && result.object?.value===id && result.response_object===id &&
    plan.verify?.response?.object?.value===id &&
    (!step.chrome?.write_guard || equal(step.chrome.write_guard,plan.write_guard)) &&
    (!step.chrome?.verify?.write || equal(step.chrome.verify.write,plan.verify.write));
}

function evidenceScope(selected,actual,context,step) {
  const chrome=context.route==='explore-chrome';
  const view=context.review ??= readHistory(context);
  const coverage=actual.feedback?.coverage;
  const findings=(actual.findings??[]).map(f=>{
    const history=(view.history??[]).filter(h=>h.selected.includes(f.occurrence_id))
      .map(({revision,reply_id,group_id,decision,revise,basis})=>({revision,reply_id,group_id,decision,revise,basis}));
    return {...f,history,effective:history.at(-1)?.decision ?? f.status};
  });
  const plan=chrome ? originalStep(selected,actual,context.row) : selected;
  return {
    source_status:actual.status, condition:plan.condition ?? (chrome ? context.row.browser_binding?.url : null),
    business_object:plan.business_object ?? actual.control?.selector ?? plan.target?.heading ?? null,
    object_id:plan.write_guard?.object?.text ?? plan.object_id ?? plan.verify?.response?.object?.value ?? null,
    action:chrome ? plan.intent : plan.action, operation:actual.operation,
    data:plan.data ?? null, value:plan.value ?? null, expected_result:plan.expected_result,
    assertion:step.chrome?.verify ?? step.observe ?? step.expect ?? null,
    process:step.chrome?.feedback ?? step.feedback ?? null, required:step.evidence_required ?? null,
    image_missing_reason:actual.image_missing_reason ?? null,
    findings, feedback_coverage:coverage ?? null,
    technical_coverage:actual.technical?.coverage ?? null,
    monitoring_gap:coverage?.gap ?? (coverage?.termination==='complete' ? null : 'monitoring-not-recorded'),
    review_revision:view.revision ?? null, review_gap:view.gap ?? null, sync_required:!!view.sync_required
  };
}

function classify(step, p0, context, verifyOther) {
  const {row,plan,route,observations,observations_sha256,plan_sha256} = context;
  const written = p0.steps.filter(prior => sameIntent(prior,step));
  const base = {step_id:step.step_id,p0_step_ids:written.map(s=>s.step_id),execution:'not-executed',
    current_ref:null,status:'not-executed'};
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
    if (actual.first_attempt || actual.takeover || actual.write_state === 'write_outcome_unknown' ||
        ['unknown','conflict'].includes(actual.write_result?.acceptance)) {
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
    const scope = evidenceScope(original,actual,context,step);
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
    const p0_ref = {observations,observations_sha256,stage:route,case_version:version,plan_sha256,
      run_id:row.run_id,case_id:row.case_id,branch_id:row.branch_id,attempt_ref:row.attempt_ref,
      step_id:prior.step_id,scope,...(fact && {fact})};
    return {...base,classification:'reference',p0_ref};
  }
  return {...base,classification:written.length?'insufficient-evidence':'new-branch',p0_ref:null,
    ...(written.length && {reason})};
}

module.exports = {classify,controlFact,sameIntent,verifiedResult,evidenceScope,objectMatches};
