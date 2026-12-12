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

  if (actual.status !== 'passed' && !(actual.status === 'blocked' && chrome && bound &&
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

function classify(step, p0, context, verifyOther) {
  const {row,plan,route,observations,observations_sha256,plan_sha256} = context;
  const written = p0.steps.filter(prior => sameIntent(prior,step));
  const base = {step_id:step.step_id,p0_step_ids:written.map(s=>s.step_id),execution:'not-executed',
    current_ref:null,status:'not-executed'};
  let reason = 'missing-or-mismatched-evidence';
  const chrome = route === 'explore-chrome';
  for (const prior of written) {
    const selected = unique(plan,prior.step_id);
    const actual = unique(row?.steps,prior.step_id);
    if (!selected || !actual || actual.first_attempt || actual.takeover || actual.write_state === 'write_outcome_unknown') continue;
    if (prior.business_object !== undefined && selected.business_object !== undefined &&
        prior.business_object !== selected.business_object) continue;
    const version = row.version ?? row.binding?.version ?? 'sha256:'+plan_sha256;
    if (p0.version !== undefined && p0.version !== version) continue;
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
    if (!sameFrame(verify?.frame, planned?.frame, actual)) continue;
    const onlyControl = fill && verify?.control && !verify.visible && !verify.response;
    let fact;
    if (onlyControl) {
      fact = controlFact(step,prior,selected,actual,row,chrome);
      if (!fact) continue;
    } else if ((step.field_identity && !fieldMatches(step.field_identity,actual.control)) ||
        !verifyOther(selected,actual)) continue;
    const p0_ref = {observations,observations_sha256,stage:route,case_version:version,plan_sha256,
      run_id:row.run_id,case_id:row.case_id,branch_id:row.branch_id,attempt_ref:row.attempt_ref,
      step_id:prior.step_id,...(fact && {fact})};
    return {...base,classification:'reference',p0_ref};
  }
  return {...base,classification:written.length?'insufficient-evidence':'new-branch',p0_ref:null,
    ...(written.length && {reason})};
}

module.exports = {classify,controlFact,sameIntent};
