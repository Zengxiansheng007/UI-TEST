/** Compare a complete Chrome P1 draft with one selected P0 attempt offline. */
const {sourceCase,gapStep,classify,sameIntent,overlaps,writeAction,priorP1Write} = require('./p1_facts.cjs');
const fs = require('node:fs');
const path = require('node:path');
const {createHash} = require('node:crypto');
const {isDeepStrictEqual: equal, parseArgs} = require('node:util');

const MIDSCENE = 'midscene';
const CHROME = 'explore-chrome';
const text = value => typeof value === 'string' && Boolean(value.trim());
const safeId = value => typeof value === 'string' && /^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$/.test(value);
const hash = data => createHash('sha256').update(data).digest('hex');
const read = filename => JSON.parse(fs.readFileSync(filename, 'utf8'));
const write = (filename, value) => fs.writeFileSync(filename, JSON.stringify(value, null, 2), {flag: 'wx'});
const within = (root, filename) => {
  const relative = path.relative(root, filename);
  return Boolean(relative) && relative !== '..' && !relative.startsWith('..' + path.sep) && !path.isAbsolute(relative);
};
const methods = {
  read: ['read', 'none'],
  aiTap: ['click', 'midscene'],
  aiInput: ['fill', 'midscene'],
  aiQuery: ['read', 'none'],
  click: ['click', 'playwright'],
};

function unique(rows, predicate) {
  const matches = Array.isArray(rows) ? rows.filter(predicate) : [];
  return matches.length === 1 ? matches[0] : null;
}

function businessSteps(steps) {
  if (!Array.isArray(steps) || new Set(steps.map(step => step?.step_id)).size !== steps.length ||
      steps.some(step => !step || !safeId(step.step_id) ||
        !['condition', 'action', 'expected_result'].every(key => text(step[key])))) {
    throw new Error('Expected distinct step IDs, business conditions, actions and expected results');
  }
}

function businessUrl(value) {
  if (!text(value)) return undefined;
  try {
    const url = new URL(value);
    if (['http:', 'https:'].includes(url.protocol) && !url.username && !url.password) return url.href;
  } catch {
    return undefined;
  }
}

function archivedJson(project, binding) {
  if (!binding || !/^[a-f0-9]{64}$/.test(binding.sha256) ||
      binding.entry !== '版本/' + binding.sha256.slice(0, 32) + '.json') return undefined;
  try {
    const source = fs.realpathSync(path.join(project, binding.entry));
    if (path.relative(project, source).split(path.sep).join('/') !== binding.entry) return undefined;
    const original = fs.readFileSync(source);
    return hash(original) === binding.sha256 ? JSON.parse(original) : undefined;
  } catch {
    return undefined;
  }
}

function checkedAttempt(p0, approvedUrl) {
  if (p0.observations == null) return {plan: []}; // A written P0 may have no observation yet.
  if (path.basename(p0.observations) !== 'observations.json' ||
      ![p0.run_id, p0.branch_id, p0.attempt_ref].every(safeId) ||
      !/^[a-f0-9]{64}$/.test(p0.observations_sha256)) {
    throw new Error('Select an exact P0 observation archive and attempt');
  }

  const observations = fs.realpathSync(p0.observations);
  const bytes = fs.readFileSync(observations);
  if (hash(bytes) !== p0.observations_sha256) throw new Error('Selected P0 observations changed');
  const archive = JSON.parse(bytes);
  const row = unique(archive.cases, item => item.run_id === p0.run_id && item.case_id === p0.id &&
    item.branch_id === p0.branch_id && item.attempt_ref === p0.attempt_ref);
  if (![MIDSCENE, CHROME].includes(archive.stage) || archive.run_id !== p0.run_id || !row) {
    throw new Error('Selected P0 evidence does not identify one exploration stage attempt');
  }

  const context = {route: archive.stage, row, observations, plan: []};
  if (archive.stage === CHROME) {
    const directory = path.dirname(observations);
    const source = path.join(directory, 'chrome-plan.json');
    if (archive.execution_method !== CHROME || !/^[a-f0-9]{64}$/.test(archive.plan_sha256) ||
        !fs.existsSync(source) || fs.realpathSync(source) !== source) return context;
    const original = fs.readFileSync(source);
    if (hash(original) !== archive.plan_sha256) return context;
    const plan = JSON.parse(original);
    const selected = unique(plan.cases ?? [plan], item => ['case_id', 'branch_id', 'attempt_ref']
      .every(key => item[key] === row[key]));
    const binding = row.browser_binding;
    if (plan.run_id !== row.run_id || !selected || !binding || !Number.isInteger(binding.pageId)
        || binding.pageId < 0 || !Number.isFinite(binding.timeOrigin) || !text(binding.targetId)
        || businessUrl(binding.url) !== approvedUrl
        || businessUrl(selected.target_url ?? plan.target_url) !== approvedUrl) return context;
    if(row.original_requirements?.version==='1.3' && !equal(selected.original_case,row.original_requirements)) return context;
    return {...context, case_version:selected.case_version, plan: selected.steps, plan_sha256: archive.plan_sha256,
      approval_ref:plan.approval_ref,caseIndex:(plan.cases ?? [plan]).indexOf(selected)};
  }

  const binding = row.binding;
  if (!binding || binding.node_id !== row.node_id || binding.source !== 'selected-plan.json') {
    return context;
  }
  const project = path.resolve(path.dirname(observations), '..', '..');
  const scope = unique(binding.dependencies, item => item?.source === 'confirmed-scope.json');
  if (businessUrl(archivedJson(project, scope)?.url) !== approvedUrl &&
      !(row.original_requirements?.version==='1.3' && !binding.dependencies?.some(d=>d.source==='confirmed-scope.json')
        && businessUrl(row.browser_binding?.url)===approvedUrl)) return context;
  const selected=archivedJson(project,binding);
  if (row.original_requirements?.version==='1.3' && !equal(selected?.original_case,row.original_requirements)) return context;
  const page_steps = selected?.page_steps;
  return Array.isArray(page_steps) ? {...context, case_version:selected.case_version, plan: page_steps, plan_sha256: binding.sha256} : context;
}

function assertActual(kind, scope, wanted, selected, observed) {
  if (kind === 'label' || kind === 'value') {
    const control = observed.control_result;
    if (selected.observe?.control?.selector === scope && selected.observe.control[kind] === wanted &&
        control?.status === 'passed' && control.actual?.selector === scope && control.actual[kind] === wanted) return true;
  }
  if (kind === 'text') {
    const result = observed.page_result;
    if (selected.observe?.visible?.selector === scope && selected.observe.visible.text === wanted &&
        result?.status === 'passed' && result.selector === scope && result.actual === wanted) return true;
  }
  const readback = observed.readback;
  return selected.expect?.selector === scope && selected.expect[kind] === wanted &&
    readback?.status === 'passed' && readback.key === kind && readback.actual === wanted;
}

function verified(verify, selected, observed, {chrome = false} = {}) {
  if (verify.control && !['label', 'value']
    .filter(key => Object.hasOwn(verify.control, key))
    .every(key => assertActual(key, verify.control.selector, verify.control[key], selected, observed))) return false;
  if (verify.visible && !assertActual('text', verify.visible.selector, verify.visible.text, selected, observed)) return false;
  if (!verify.response) return true;

  const expected = verify.response;
  const planned = selected.observe?.response;
  const actual = observed.interface_result;
  return ['origin', 'pathname', 'method', 'object', 'business'].every(key => equal(expected[key], planned?.[key])) &&
    actual?.status === 'passed' &&
    (!chrome || actual.origin === expected.origin) &&
    ['pathname', 'method', 'object'].every(key => equal(expected[key], actual[key])) &&
    actual.field === expected.business.key && equal(actual.actual, expected.business.value);
}

function chromeViewport(selected, observed, row, observations) {
  const locator = observed.locator;
  const visible = selected.verify?.visible;
  const before = observed.before_readback;
  if (locator.strategy !== 'viewport' || !text(locator.viewport_image) || !text(locator.viewport_receipt_ref)
      || !text(visible?.before_text) || visible.before_text === visible.text
      || before?.selector !== visible.selector || before.actual !== visible.before_text
      || before.verification_actor !== 'playwright' ||
      !assertActual('text', visible.selector, visible.text, {observe: selected.verify}, observed)) return false;
  const {x, y, image_x, image_y, device_pixel_ratio: ratio} = locator;
  if (![x, y, image_x, image_y, ratio].every(value => Number.isFinite(value) && value >= 0) || ratio <= 0
      || Math.abs(x * ratio - image_x) > 1e-6 || Math.abs(y * ratio - image_y) > 1e-6) return false;
  const directory = path.dirname(observations);
  const image = unique(observed.images, item => item.point === 'before' && item.stage === CHROME
    && item.source_ref === locator.viewport_receipt_ref && item.step_id === observed.step_id
    && ['case_id', 'branch_id', 'attempt_ref', 'run_id'].every(key => item[key] === row[key]));
  if (!image || !/^[a-f0-9]{64}$/.test(image.sha256) ||
      path.resolve(directory, locator.viewport_image) !== image.path) return false;
  try {
    const source = fs.realpathSync(image.path);
    if (!within(directory, source)) return false;
    const bytes = fs.readFileSync(source);
    return hash(bytes) === image.sha256 && bytes.length >= 24 && bytes.subarray(0, 8).toString('hex') === '89504e470d0a1a0a'
      && bytes.toString('ascii', 12, 16) === 'IHDR'
      && image_x < bytes.readUInt32BE(16) && image_y < bytes.readUInt32BE(20);
  } catch {
    return false;
  }
}

const {verifiedResult,evidenceScope} = require('./p1_facts.cjs');

function provenChrome(step, selected, observed, row, observations) {
  if (!selected || !observed || !verifiedResult(step,observed) || !text(observed.actual_result)
      || observed.action_actor !== 'chrome-devtools-mcp' || observed.verification_actor !== 'playwright'
      || !text(observed.action_receipt_ref) || observed.locator?.pageId !== row.browser_binding.pageId
      || !sameIntent(step, {...selected, action: selected.intent}) || observed.action !== selected.intent
      || observed.expected_result !== selected.expected_result || observed.operation !== selected.action
      || step.chrome.action !== selected.action || !equal(step.data, selected.data) || step.business_object !== selected.business_object
      || !equal(step.chrome.value, selected.value)) return false;
  const {locator} = observed;
  const viewport = selected.target?.strategy === 'viewport';
  const tool = viewport ? 'click_at' : selected.action === 'read' ? 'take_snapshot' : selected.action;
  if (observed.action_tool !== tool ||
      (step.chrome.target && !equal(step.chrome.target, selected.target))) return false;
  const visible = step.chrome.verify.visible;
  const before = observed.before_readback;
  if (visible && Object.hasOwn(visible, 'before_text') &&
      (selected.verify?.visible?.before_text !== visible.before_text ||
      before?.selector !== visible.selector || before.actual !== visible.before_text ||
      before.verification_actor !== 'playwright')) return false;
  if (viewport) {
    if (!chromeViewport(selected, observed, row, observations)) return false;
  } else if (!text(locator.uid) || !text(locator.snapshot_excerpt)
      || !locator.snapshot_excerpt.split(/\s+/).includes('uid=' + locator.uid)
      || (locator.selector ?? observed.control_result?.actual?.selector ?? observed.page_result?.selector) !== step.business_object
      || (selected.action === 'click' && locator.selector !== step.business_object)) return false;
  return verified(step.chrome.verify, {observe: selected.verify}, observed, {chrome: true});
}

function proven(step, selected, observed) {
  if (!selected || !sameIntent(step, selected) || !observed || observed.action !== selected.action ||
      observed.expected_result !== selected.expected_result || observed.operation !== selected.operation ||
      observed.first_attempt || observed.takeover || !verifiedResult(step,observed) ||
      observed.verification_actor !== 'playwright' || observed.write_state === 'write_outcome_unknown') return false;
  if (!Object.hasOwn(methods, selected.operation)) return false;

  const [action, actor] = methods[selected.operation];
  if (step.chrome.action !== action || observed.action_actor !== actor ||
      (selected.operation === 'aiQuery' && observed.observation_actor !== 'midscene') ||
      !equal(step.data, selected.data) ||
      (action === 'fill' && step.chrome.value !== selected.value)) return false;

  const scope = step.business_object;
  if (selected.business_object !== undefined && selected.business_object !== scope) return false;
  const nativeTarget = selected.operation === 'click' && selected.target === scope;
  const checkedField = selected.observe?.control?.selector === scope &&
    observed.control?.selector === scope && !observed.control.gap &&
    text(observed.control.label || observed.control.accessible_name);
  const readTarget = action === 'read' && selected.business_object === scope &&
    (selected.expect?.selector === scope || selected.observe?.visible?.selector === scope);
  return (nativeTarget || checkedField || readTarget) && verified(step.chrome.verify, selected, observed);
}

function evidenceRef(observations, row, step_id, observations_sha256) {
  return {observations, run_id: row.run_id, case_id: row.case_id, branch_id: row.branch_id,
    attempt_ref: row.attempt_ref, step_id, observations_sha256};
}

function pureRead(action) {
  if (action?.action!=='read') return false;
  if (action.verify?.native===true && equal(action.verify,{native:true}) && action.target?.strategy==='semantic' &&
      ['r0-read-only','r1-read-only-authenticated'].includes(action.risk_level) &&
      Object.keys(action).every(k=>['action','target','verify','risk_level'].includes(k))) return true;
  const fields=['action','risk_level','verify','target','feedback','capture_viewport','display_only','presentation'];
  if (Object.keys(action).some(k=>!fields.includes(k)) ||
      !['r0-read-only','r1-read-only-authenticated',undefined].includes(action.risk_level) ||
      (action.target && action.target.strategy!=='snapshot') ||
      !(action.verify?.visible || action.verify?.control) ||
      Object.keys(action.verify).some(k=>!['visible','control','frame'].includes(k)))
    throw Error('Expected a read-only observation without extra actions');
  return true;
}

function validateDraft(draft) {
  businessSteps(draft.steps);
  if (!draft.steps.length) throw new Error('Supply a completed P1 draft with business steps');
  const prior = new Set();
  for (const step of draft.steps) {
    const {chrome, business_object: scope} = step;
    const semantic=step.result_checks!==undefined;
    if(!semantic) pureRead(chrome);
    const {control, visible} = chrome?.verify ?? {};
    const controlKeys = control && ['label', 'value'].filter(key => Object.hasOwn(control, key));
    const native = chrome?.action === 'select';
    const compound = chrome?.target?.strategy === 'query' || chrome?.from_step !== undefined ||
      chrome?.verify?.dialog !== undefined || chrome?.allowed_actions !== undefined;
    if (semantic) {
      if (!text(scope) || !['read','click','fill','select'].includes(chrome?.action) ||
          chrome.target?.strategy!=='semantic' || !text(chrome.target.name) || !text(chrome.target.role) ||
          !equal(chrome.verify,{native:true}) || Object.keys(chrome).some(k=>!['target','verify','risk_level','action','value'].includes(k)) ||
          !['r0-read-only','r1-read-only-authenticated'].includes(chrome.risk_level) ||
          (['fill','select'].includes(chrome.action) ? typeof chrome.value!=='string' : chrome.value!==undefined))
        throw Error('Invalid native Chrome P1 step');
    } else if (compound) {
      const query = chrome.target?.strategy === 'query';
      const sequence = query ? ['fill','check','click','wait'] : ['click','inspect'];
      const key = query ? 'query' : 'dialog';
      if (!text(scope) || chrome.action !== 'click' || chrome.risk_level !== 'r2-ui-write-test' ||
          chrome.max_actions !== 1 || !equal(chrome.allowed_actions, sequence) ||
          !equal(Object.keys(chrome.verify ?? {}), [key]) || !text(chrome.verify[key]?.text) ||
          (query ? chrome.from_step !== undefined : !prior.has(chrome.from_step) ||
            !step.requires?.includes(chrome.from_step)))
        throw Error('Invalid original compound P1 action or approval: ' + step.step_id);
    } else if (!text(scope) || !['read', 'fill', 'select', 'click'].includes(chrome?.action) ||
        (native && (chrome.target?.heading !== scope || !text(chrome.value) ||
          typeof control?.value !== 'string' || control.selector !== undefined || visible || chrome.verify.response)) ||
        !(controlKeys?.length || visible) ||
        (control && (!native && !text(control.selector) || controlKeys.some(key => typeof control[key] !== 'string'))) ||
        (visible && (!text(visible.selector) || !text(visible.text))) ||
        (chrome.target?.selector !== undefined && chrome.target.selector !== scope) ||
        (chrome.action === 'fill' && (control?.selector !== scope || typeof chrome.value !== 'string' ||
          typeof control.value !== 'string'))) {
      throw new Error('Expected an exact Chrome action and scoped deterministic verification for ' + step.step_id);
    }
    if (step.requires !== undefined && (!Array.isArray(step.requires) || step.requires.some(id => !prior.has(id)))) {
      throw new Error('P1 arrival requirements must name earlier steps in this draft');
    }
    prior.add(step.step_id);
  }
}

// A coverage gap is not permission to recreate the state of a previous submission.
function unsafeStep(steps, selected, context, approvalRef) {
  const required = new Set(steps.filter(s=>selected.has(s.step_id)).flatMap(s=>s.requires ?? []));
  for (const step of steps) {
    if (!selected.has(step.step_id)) continue;
    const action = step.chrome ?? step;
    const click = action.action === 'click' || ['aiTap','click'].includes(action.operation);
    const query = action.target?.strategy === 'query';
    // A distinct, read-only reconciliation does not resend a prior command.
    if (action.action === 'read') continue;
    const prior = context.row?.steps?.filter(old => {
      // A claim consumes the old allowance even when a pre-click check
      // stopped the action. Only a newly approved guarded write can use
      // proof of non-dispatch. Never infer that proof from empty fields.
      const preflight=text(old.claim) && old.guard_before?.authorized===true &&
        old.guard_before.remaining===1 && !old.action_tool && !old.action_receipt_ref &&
        old.dispatch_outcome===undefined && text(approvalRef) && approvalRef!==context.approval_ref &&
        action.write_guard && action.verify?.write;
      if (context.route===CHROME && context.plan_sha256 && old.dispatch_count===0 &&
          old.status==='blocked' && (old.dispatch_outcome==='not-dispatched' || preflight)) {
        context.unused ??= unusedWrites(path.dirname(context.observations),context.plan_sha256,context);
        if (context.unused.some(([i,id])=>i===context.caseIndex && id===old.step_id)) return false;
      }
      const original = context.plan.find(s=>s.step_id===old.step_id);
      return overlaps(step,original,old);
    }) ?? [];
    const dispatched = prior.find(old => ['unknown','outcome-unknown'].includes(old.status) ||
      ['accepted','unknown','conflict'].includes(old.write_result?.acceptance) ||
      (writeAction(old) || context.plan.some(s=>s.step_id===old.step_id && writeAction(s))) && (old.status === 'passed' || old.action_receipt_ref ||
          old.dispatch_count > 0 || old.claim) && !query ||
      ['write_succeeded_verified','write_outcome_unknown'].includes(old.write_state) ||
      (click && old.operation !== 'read' && (old.status === 'passed' || old.action_receipt_ref) &&
        !query && action.phase !== 'preparation' && action.risk_level !== 'r0-read-only'));
    if (dispatched || required.has(step.step_id) && !query &&
        (action.risk_level === 'r2-ui-write-test' || action.verify?.write || action.write_guard ||
          click && action.phase !== 'preparation' &&
          !['r0-read-only','r1-read-only-authenticated'].includes(action.risk_level)))
      return {step_id:step.step_id, reason:'prior-write-or-unsafe-arrival',
        ...(dispatched && {prior_step_id:dispatched.step_id,
          write_state:dispatched.write_state ?? dispatched.write_result?.acceptance ?? dispatched.status})};
  }
}

// A previous approved plan may already have left the browser. Missing receipts
// cannot restore its write allowance. Also check claims issued from review.
function priorClaim(project, steps, selected, url, runtime) {
  if (!steps.some(s=>selected.has(s.step_id) && !pureRead(s.chrome))) return;
  return priorP1Write(project,steps,selected,url,false) ||
    scanClaims(path.join(project,'P1评审'),steps,selected,url,runtime) ||
    scanClaims(path.join(project,'运行'),steps,selected,url,runtime);
}

// Only the original publisher can reconcile the registration, receipt,
// sealed observations and evidence. An unavailable reader proves nothing.
function unusedWrites(dir,digest,{suite,python}={}) {
  if (!fs.existsSync(path.join(dir,'stage.json'))) return [];
  try {
    const main=suite || process.env.UI_TEST_SUITE || path.resolve(__dirname,'../../ui-test');
    const result=require('node:child_process').spawnSync(python || process.env.UI_TEST_PYTHON || 'python',
      ['-X','utf8','-B',path.join(__dirname,'publish.py'),'--suite',main,'--project',path.dirname(path.dirname(dir)),
       'check-undispatched',dir,digest],{windowsHide:true,encoding:'utf8',timeout:60000});
    return result.status===0 ? JSON.parse(result.stdout) : [];
  } catch {return [];}
}

function scanClaims(reviews, steps, selected, url, runtime) {
  if (!fs.existsSync(reviews)) return;
  if (fs.realpathSync(reviews)!==reviews) throw Error('Invalid Chrome history directory');
  for (const folder of fs.readdirSync(reviews,{withFileTypes:true})) {
    if (!folder.isDirectory() || !safeId(folder.name)) continue;
    const dir = path.join(reviews,folder.name);
    if (fs.realpathSync(dir)!==dir) throw Error('Invalid P1 history directory');
    for (const name of fs.readdirSync(dir)) {
      if (name!=='chrome-plan.json' && !/^review-[a-f0-9]{32}\.chrome-plan\.json$/.test(name)) continue;
      const file = path.join(dir,name);
      if (fs.realpathSync(file)!==file) throw Error('Invalid P1 history plan');
      const bytes=fs.readFileSync(file);
      const past=JSON.parse(bytes);
      let unused;
      for (const [index,item] of (past.cases ?? [past]).entries()) {
        if (businessUrl(item.target_url ?? past.target_url)!==url) continue;
        const writes = item.steps.filter(s=>s.verify?.write || s.write_guard ||
          s.action==='click' && s.risk_level==='r2-ui-write-test' && s.target?.strategy!=='query');
        if (!writes.length) continue;
        const recorded = writes.map(s=>({step_id:s.step_id,action:s.intent,operation:s.action,
          write_state:'write_outcome_unknown',status:'unknown'}));
        const check=stepsRecorded=>unsafeStep(steps,selected,{row:{steps:stepsRecorded},plan:writes});
        let stop=check(recorded);
        if (stop?.prior_step_id && path.basename(reviews)==='运行') {
          unused ??= unusedWrites(dir,hash(bytes),runtime);
          stop=check(recorded.filter(s=>!unused.some(([i,id])=>i===index && s.step_id===id)));
        }
        if (stop) return {...stop,prior_run_id:past.run_id,reason:'prior-write-plan-reserved'};
      }
    }
  }
}

function checkProposal(project,p0,step,targetUrl,approvalRef,runtime) {
  const url = businessUrl(targetUrl);
  if (!url) throw Error('Invalid proposal URL');
  // Pure observations cannot replay a submission. Legacy cross-route review
  // handoffs may lack the archive digest required to authorize a new click.
  if (pureRead(step.chrome)) return;
  const selected = new Set([step.step_id]);
  const context={...checkedAttempt(p0,url),suite:runtime?.suite,python:runtime?.python};
  return unsafeStep([step],selected,context,approvalRef) ||
    priorClaim(project,[step],selected,url,runtime);
}

// An approved gap never confers permission to replay an earlier step.
function selectApproved(steps, entries, ids, approvalRef) {
  if (ids === undefined) ids = [];
  if (!Array.isArray(ids) || new Set(ids).size !== ids.length ||
      ids.some(id => !steps.some(s => s.step_id === id)) || (ids.length && !text(approvalRef)))
    throw Error('Expected distinct approved P1 steps and an approval reference');
  // Approval cannot recover an expired state or permit a known failure to be replayed.
  const unavailable=new Set(entries.filter(e=>e.unavailable).map(e=>e.step_id));
  for (const step of steps) if(step.requires?.some(id=>unavailable.has(id))) {
    unavailable.add(step.step_id);
    Object.assign(entries.find(e=>e.step_id===step.step_id),{unavailable:true,selection:'unsafe-arrival'});
  }
  const approved = new Set(ids.filter(id=>!unavailable.has(id)));
  const selected = new Set(entries.filter(e => !e.unavailable && e.classification !== 'reference' &&
    approved.has(e.step_id)).map(e => e.step_id));
  for (const step of [...steps].reverse()) {
    if (!selected.has(step.step_id)) continue;
    for (const id of step.requires ?? []) {
      if (!approved.has(id)) throw Error('P1 prerequisite not approved: ' + id);
      selected.add(id);
    }
  }
  if (selected.size !== approved.size) throw Error('Unnecessary reference in approved P1 actions');
  return selected;
}

function handoffPath(directory) {
  return path.join(directory, 'p1-handoff.json');
}

function deliver(directory, selection, originals = {}) {
  const target = handoffPath(directory);
  const {draft, p0, entries} = selection;
  const handoff = {request_sha256:selection.request_sha256,
    ...(originals.report_html && {report_html:originals.report_html}),schema: 'ui-test.p1-handoff.v1', draft, p0, entries, ...(selection.approval && {approval:selection.approval}),
    ...(selection.stop && {stop:selection.stop}), execution_method: CHROME};
  if (!fs.existsSync(target)) write(target, handoff);
  else if (!equal(read(target), JSON.parse(JSON.stringify(handoff)))) throw new Error('P1 handoff already contains a different delivery');
  return {...originals, next_action: 'review', p1_handoff: target, execution_method: CHROME};
}

// Present one business selection for a new Chrome round. An existing
// per-item approval remains valid through the original approved_step_ids path.
function collectSelection(reviews,input,entries) {
  const {p1_answer:answer,run_id,draft}=input;
  const needed=new Set(entries.filter(e=>!e.unavailable && e.classification!=='reference').map(e=>e.step_id));
  for(const step of [...draft.steps].reverse()) if(needed.has(step.step_id))
    for(const id of step.requires??[]) needed.add(id);
  const items=entries.flatMap((entry,i)=>{
    if(entry.unavailable || !needed.has(entry.step_id)) return [];
    const {step_id,action,condition,expected_result,requires,business_object}=draft.steps[i];
    return [{step_id,action,condition,expected_result,requires,business_object,
      missing:entry.prior_ref?.scope?.native?.missing}];
  });
  if(!items.length) return {ids:[]};
  const ref=hash(JSON.stringify({...input,p1_answer:undefined,entries}));
  const question=JSON.parse(JSON.stringify({kind:'business',ref,items}));
  const file=path.join(reviews,run_id+'.question.json');
  const first=!fs.existsSync(file);
  if(first){
    if(answer) throw Error('Present the P1 question before answering');
    write(file,question);
  } else if(fs.realpathSync(file)!==file || !equal(read(file),question)) throw Error('P1 question changed');
  if(!answer) return {pending:{entries,next_action:'ask-user',question:first?question:null,question_file:file}};
  const {decisions}=answer;
  if(answer.source!=='user' || !text(answer.ref) || !text(answer.text) || answer.question_ref!==ref ||
      !decisions || typeof decisions!=='object' || Array.isArray(decisions) ||
      Object.entries(decisions).some(([key,value])=>!items.some(i=>i.step_id===key) ||
        !['approve','deny','defer'].includes(value))) throw Error('Invalid P1 decision');
  const answers=Object.fromEntries(items.map(({step_id:id})=>[id,decisions[id]??'unanswered']));
  const selected=new Set();
  for(const [i,step] of draft.steps.entries()){
    if(entries[i].classification==='reference' || answers[step.step_id]!=='approve') continue;
    const group=new Set([step.step_id]);
    for(const s of [...draft.steps].reverse()) if(group.has(s.step_id))
      for(const id of s.requires??[]) group.add(id);
    if([...group].every(id=>answers[id]==='approve')) for(const id of group) selected.add(id);
  }
  return {ids:[...selected],approval:{selection_ref:ref,question_count:1,question_file:file,answer_ref:answer.ref,answers}};
}


function prepare(project, request, approvedSha256, {suite,python}={}) {
  const bytes = fs.readFileSync(request);
  if (hash(bytes) !== approvedSha256) throw new Error('P1 input differs from the reviewed request');
  const input=JSON.parse(bytes);
  const {draft, p0, compare_only, review_only, approved_step_ids, run_id, branch_id, attempt_ref, target_url, approval_ref}=input;
  if (draft?.status !== 'complete' || !safeId(draft.id) || !text(draft.version) || !safeId(p0?.id) ||
      ![run_id, branch_id, attempt_ref].every(safeId) || !text(approval_ref)) {
    throw new Error('Supply the completed, versioned P1 draft, written P0 and approved round identity');
  }

  for (const option of [compare_only,review_only])
    if (option !== undefined && typeof option !== 'boolean') throw Error('Expected boolean P1 options');
  const approvedUrl = businessUrl(target_url);
  if (!approvedUrl) throw new Error('Invalid P1 target URL');
  validateDraft(draft);
  sourceCase(draft,draft.steps);
  businessSteps(p0.steps);
  const context = {...checkedAttempt(p0, approvedUrl), suite, python, observations_sha256:p0.observations_sha256};
  if(draft.target_url && businessUrl(draft.target_url)!==approvedUrl) throw Error('P1 target URL mismatch');
  const {row, observations, route} = context;
  const entries = draft.steps.map(step => classify(step,p0,context,(selected,observed) =>
    route === CHROME ? provenChrome(step,selected,observed,row,observations) : proven(step,selected,observed)));
  if (compare_only === true) return {entries,next_action:'compare'};
  if (input.p1_answer && !input.collect_selection || input.collect_selection && approved_step_ids!==undefined)
    throw Error('Use one P1 approval path');

  const root = fs.realpathSync(project);
  const reviews = path.join(root, 'P1评审');
  fs.mkdirSync(reviews, {recursive: true});
  if (fs.realpathSync(reviews) !== reviews) throw new Error('P1 review must stay in the project');
  const choice=!review_only && input.collect_selection===true && collectSelection(reviews,input,entries);
  if (choice?.pending) return choice.pending;
  const selected = selectApproved(draft.steps, entries, review_only ? [] : choice?.ids??approved_step_ids, approval_ref);
  const approval = {approval_ref, ...choice?.approval, step_ids:draft.steps.filter(s=>selected.has(s.step_id)).map(s=>s.step_id)};
  const directory = path.join(reviews, run_id);
  if (fs.existsSync(directory)) {
    const target = handoffPath(directory);
    if (fs.realpathSync(directory)!==directory || !fs.existsSync(target) ||
        fs.realpathSync(target)!==target || read(target).request_sha256!==approvedSha256)
      throw Error('P1 review already reserved, incomplete or request changed');
    // A completed request may be reopened for review. Never reissue the action plan.
    return {next_action:'review',p1_handoff:target,execution_method:CHROME};
  }
  const stop = unsafeStep(draft.steps,selected,context,approval_ref) ||
    priorClaim(root,draft.steps,selected,approvedUrl,{suite,python});
  for (const entry of entries) {
    const requiredBy = draft.steps.filter(s=>selected.has(s.step_id) && s.requires?.includes(entry.step_id));
    if (requiredBy.length) entry.required_by = requiredBy.map(s=>s.step_id);
  }
  const source = {id: p0.id, version:p0.version ?? p0.case_version, steps:p0.steps, run_id: p0.run_id, branch_id: p0.branch_id, attempt_ref: p0.attempt_ref, observations_sha256:p0.observations_sha256, observations: observations ?? null};
  const selection = {draft, p0: source, entries, approval, stop, request_sha256:approvedSha256};
  if (stop || review_only || !selected.size) {
    fs.mkdirSync(directory);
    return deliver(directory, selection);
  }

  const subset=draft.steps.filter(step=>selected.has(step.step_id)).map(s=>
    gapStep(s,entries.find(e=>e.step_id===s.step_id)));
  const original_case=sourceCase(draft,subset);
  const steps = subset.map(step =>
    ({...step.chrome, ...(step.result_checks && {result_checks:step.result_checks}), step_id: step.step_id, condition: step.condition, business_object: step.business_object,
      intent: step.action, expected_result: step.expected_result, ...(step.data !== undefined && {data: step.data})}));
  const planPath = path.join(directory, 'chrome-plan.json');
  const actions = steps.map(({step_id}) =>
    ({step_id, execution: entries.find(item => item.step_id === step_id).required_by ? 'arrival' : 'gap'}));
  const p1 = {actions, handoff:path.relative(root,handoffPath(directory)).split(path.sep).join('/'),
    source:{case_id:p0.id,run_id:p0.run_id,branch_id:p0.branch_id,attempt_ref:p0.attempt_ref,
      observations_sha256:p0.observations_sha256}};
  const plan = {run_id, case_id: draft.id, branch_id, attempt_ref, target_url, approval_ref, steps, p1,
    ...(original_case && {original_case})};
  // Check the exact gap and arrival plan before reserving this run. Historical
  // Midscene evidence can remain in the full draft without being dispatched.
  require('../../ui-test/scripts/observer/chrome_checks.cjs').checkChromePlan(plan);
  fs.mkdirSync(directory);
  write(planPath, plan);
  const planDigest = hash(fs.readFileSync(planPath));
  write(path.join(directory, 'p1-selection.json'), {...selection, plan_sha256: planDigest});
  return {next_action: 'explore', execution_method: CHROME, review_id: run_id, chrome_plan: planPath,
    plan_sha256: planDigest, entries, actions};
}

function finish(project, reviewId, deliveryFilename) {
  if (!safeId(reviewId)) throw new Error('Invalid P1 review ID');
  const root = fs.realpathSync(project);
  const directory = path.join(root, 'P1评审', reviewId);
  if (fs.realpathSync(directory) !== directory) throw new Error('P1 review must stay in the project');
  const selection = read(path.join(directory, 'p1-selection.json'));
  const planPath = path.join(directory, 'chrome-plan.json');
  const bytes = fs.readFileSync(planPath);
  if (hash(bytes) !== selection.plan_sha256) throw new Error('P1 execution plan changed');
  const plan = JSON.parse(bytes);
  const delivery = read(deliveryFilename);
  const observations = fs.realpathSync(delivery.observations);
  if (!within(path.join(root, '运行'), observations) || path.basename(observations) !== 'observations.json') {
    throw new Error('Current P1 evidence must be a project exploration archive');
  }
  const runDirectory = path.dirname(observations);
  for (const name of ['step_evidence', 'stage_record']) {
    if (!within(runDirectory, fs.realpathSync(delivery[name]))) throw new Error('Current P1 delivery path is outside its run');
  }
  const report = fs.realpathSync(delivery.report_html);
  if (report !== path.join(runDirectory, 'report.html')) {
    const record = read(path.join(runDirectory, 'stage.json'));
    if (record.stage_id !== reviewId || record.stage_type !== CHROME ||
        !within(path.join(root, 'report'), report) || path.resolve(root, record.report_ref) !== report ||
        hash(fs.readFileSync(report)) !== record.report_owner?.sha256)
      throw new Error('Report does not match the approved stage');
  }
  const original = fs.readFileSync(observations);
  const archive = JSON.parse(original);
  const row = unique(archive.cases, item => item.run_id === plan.run_id && item.case_id === plan.case_id &&
    item.branch_id === plan.branch_id && item.attempt_ref === plan.attempt_ref);
  if (archive.stage !== CHROME || archive.run_id !== reviewId || !row || plan.run_id !== reviewId ||
      archive.plan_sha256 !== selection.plan_sha256 || !Array.isArray(row.steps) ||
      !equal(row.steps.map(item => item.step_id), plan.steps.slice(0, row.steps.length).map(item => item.step_id))) {
    throw new Error('Current P1 evidence does not match the selected Chrome plan and attempt');
  }
  const currentDigest = hash(original);
  const context = {route:CHROME,row,observations,observations_sha256:currentDigest,review:{}};
  for (const entry of selection.entries) {
    const actual = row.steps.find(step => step.step_id === entry.step_id);
    if (!actual) continue;
    const original = plan.steps.find(step=>step.step_id===entry.step_id);
    const step = selection.draft.steps.find(s=>s.step_id===entry.step_id);
    if (actual.action_actor === 'chrome-devtools-mcp' || actual.subactions?.some(s=>s.dispatched))
      entry.execution = entry.required_by || entry.classification === 'reference' ? 'arrival' : 'gap';
    // Keep the original event verdicts frozen, even after a later human decision.
    entry.current_ref = {...evidenceRef(observations, row, entry.step_id, currentDigest),
      stage:CHROME,plan_sha256:selection.plan_sha256,case_version:selection.draft.version,
      scope:{...evidenceScope(original,actual,context,step),write_state:actual.write_state ?? null,
        disposition:actual.disposition ?? null,reason:actual.decision_reason ?? actual.reason ?? null}};
    entry.status = actual.status;
  }
  return deliver(directory, selection, delivery);
}

if (require.main === module) {
  try {
    const {values, positionals} = parseArgs({
      allowPositionals: true,
      options: {project: {type: 'string'}, 'approved-sha256': {type: 'string'}},
    });
    let result;
    if (positionals.length === 2 && positionals[0] === 'prepare') {
      result = prepare(values.project, positionals[1], values['approved-sha256']);
    } else if (positionals.length === 3 && positionals[0] === 'finish') {
      result = finish(values.project, positionals[1], positionals[2]);
    } else {
      throw new Error('Expected prepare REQUEST or finish REVIEW_ID DELIVERY, with --project');
    }
    process.stdout.write(JSON.stringify(result) + '\n');
  } catch (error) {
    process.stderr.write(error.message + '\n');
    process.exitCode = 2;
  }
}

module.exports = {prepare, finish, checkProposal};
