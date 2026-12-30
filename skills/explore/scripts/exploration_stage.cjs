/** Normal batch boundary for a Midscene fixture. The caller owns the authorized page. */
const fs = require('node:fs');
const path = require('node:path');
const { spawnSync } = require('node:child_process');
const { pathToFileURL } = require('node:url');

const { caseCapture } = require('./stage_capture.cjs');
const { openContinuationWindow } = require('./continuation_window.cjs');

const { validateSteps, runPageSteps } = require('./page_actions.cjs');

class ExplorationStop extends Error {}
class UnknownWrite extends ExplorationStop {}
const unknownWrites = new Set(['unknown','submitted_unknown','write_unknown','write_unconfirmed','write_outcome_unknown']);

function planDependencies(item, root) {
  const base = path.resolve(root);
  const files = new Set(item.dependencies ?? []);
  const seen = new Set();
  function visit(filename) {
    if (!filename || seen.has(filename)) return;
    seen.add(filename);
    const relative = path.relative(base, filename);
    if (path.isAbsolute(relative) || relative.split(path.sep).some(part => ['..', 'node_modules'].includes(part))) return;
    if (!['.js', '.cjs', '.mjs', '.json', '.ts'].includes(path.extname(filename))) return;
    files.add(relative);
    for (const child of require.cache[filename]?.children ?? []) visit(child.filename);
  }
  if (item.planSource) {
    const file = path.resolve(base, item.planSource);
    files.add(path.relative(base, file)); // Explicit source must pass the bridge's containment check.
    visit(file);
  } else visit(require.main?.filename);
  return [...files];
}

const {reviewKey}=require('./p1_selection.cjs');
async function runExplorationStage({ [reviewKey]:p1Review, poc, currentPoc, credentialFree, consent, modelService, runId, outputRoot, cases, page, PlaywrightAgent, agentOptions, chooseTarget, reviewPage, repairPage, midsceneRoot, nativeReplay, signal, resume = false, authorize, python = 'python' }) {
  if (!process.env.UI_TEST_CONSENT_FILE && ['inspect','change'].includes(consent?.instruction?.mode)) {
    const view = require('./first_consent.cjs').checkConsent({consent,outputRoot});
    return {status:view.status,consent:view};
  }
  if (!/^[A-Za-z0-9][A-Za-z0-9_-]{0,127}$/.test(runId) || typeof runId !== 'string')
    throw new Error('Invalid exploration run ID');
  const handoff = process.env.UI_TEST_CONSENT_FILE;
  if (!handoff && consent?.instruction?.mode==='reconcile') {
    const boundary = poc && require('../../ui-test/scripts/poc_boundary.cjs')
      .pocBoundary({currentPoc,credentialFree},page,poc);
    return require('./reconcile.cjs').reconcile({consent,outputRoot,runId,page,authorize,poc:boundary});
  }
  let requestLimit;
  const expected = handoff && JSON.parse(fs.readFileSync(handoff,'utf8'));
  if (handoff) {
    if (expected.runId !== runId || path.resolve(expected.outputRoot) !== path.resolve(outputRoot) ||
        !require('node:util').isDeepStrictEqual(expected.cases, cases)) throw Error('E_CONSENT_CHANGED');
    if (poc !== undefined && !require('node:util').isDeepStrictEqual(poc,expected.poc))
      throw Error('E_MIDSCENE_POC_SCOPE');
    poc = expected.poc;
    consent = expected.consent;
    requestLimit = expected.requestLimit;
  }
  let decision;
  if (consent !== undefined || cases.some(c=>c.steps?.some(s=>s.permission !== undefined))) {
    decision = require('./first_consent.cjs').checkConsent({consent,cases,runId,outputRoot,requestLimit});
    if (!decision.allowed) return {status:'stopped',reason:'E_MIDSCENE_CONSENT',consent:decision};
    cases = structuredClone(cases);
    for (const [index,item] of cases.entries()) {
      if (decision.blocked_cases.some(c=>c.index===index)) continue;
      for (const step of item.steps) {
        const actual = item.target_url || page?.url?.();
        if (!actual || new URL(actual).origin !== new URL(step.permission.entry).origin)
          throw Error('E_CONSENT_ENTRY');
      }
    }
  }
  if (poc && (!decision || !page || cases.some(item=>!item.steps || !item.usesStagePage)))
    throw Error('E_MIDSCENE_POC_SCOPE');
  const boundaries=new WeakMap();
  function boundaryFor(target) {
    if (!poc) return;
    if (!boundaries.has(target)) {
      const {pocBoundary}=require('../../ui-test/scripts/poc_boundary.cjs');
      boundaries.set(target,pocBoundary({currentPoc,credentialFree},target,poc));
    }
    return boundaries.get(target);
  }
  if (poc) {
    const initial=boundaryFor(page);
    await initial.clean(cases);
    for (const item of cases) for (const step of item.steps)
      if (step.permission.project!==poc.product || step.permission.environment!==poc.environment)
        initial.deny('SCOPE');
  }
  const linked = cases.some(c=>c.linked_call !== undefined);
  if (linked && (!cases[0]?.linked_call?.packet_id || !cases[1]?.packet_id ||
      cases[0].linked_call.packet_id !== cases[1].packet_id || cases.slice(1).some(c=>c.linked_call !== undefined)))
    throw Error('E_MIDSCENE_LINK');
  if (!linked && (resume || cases.some(c=>c.steps?.some(s=>s.write_guard || s.confirmation || s.rebind_to))))
    throw Error('E_MIDSCENE_LINK');
  if (linked) cases=structuredClone(cases);
  const runLinked=linked && !decision?.blocked_cases.some(c=>c.index<2);
  if (runLinked && typeof authorize!=='function') throw Error('E_MIDSCENE_LINK_AUTHORITY');
  const bridge = path.join(__dirname, 'publish_observations.py');
  // Resolve the shared observers from the same suite as this stage.
  const validated=spawnSync(python,['-X','utf8',bridge,'--prepare-monitor',outputRoot,runId],{
    input:JSON.stringify(cases.map(({id,branch_id,attempt,steps,original_case,expected_result})=>
      ({case_id:id,branch_id:branch_id??id,attempt_ref:attempt??'1',steps,original_case,expected_result}))),
    encoding:'utf8',windowsHide:true});
  if (validated.status!==0) throw Error(validated.stderr || 'Monitoring configuration unavailable');
  const shared=JSON.parse(validated.stdout);
  const approvedCases = cases;
  cases = cases.map(item => {
    if (item.steps === undefined) return {...item,steps:undefined}; // Preserve existing callback contracts.
    if (item.run !== undefined || item.plannedSteps !== undefined || item.usesStagePage !== true)
      throw Error('Page steps require one plan and the authorized stage page');
    const steps = structuredClone(item.steps); // Freeze the selected intent before the first action.
    for (const [index,s] of steps.entries()) {
      if (item.original_case?.steps?.[index]?.evidence_required==='original-page') s.evidence_required='original-page';
    }
    validateSteps(steps,item.original_case);
    if (item.original_case?.version==='1.3' && !decision) throw Error('E_MIDSCENE_CONSENT');
    if ((item.original_case?.version==='1.3' || steps.some(s => s.operation.startsWith('ai'))) && typeof PlaywrightAgent !== 'function')
      throw Error('Supply the installed Midscene PlaywrightAgent constructor');
    if (agentOptions?.screenshotShrinkFactor !== undefined && agentOptions.screenshotShrinkFactor !== 1)
      throw Error('Scaled model screenshots are not supported');
    return {...item, steps, original_case:structuredClone(item.original_case), plannedSteps:steps.map(({step_id,action,expected_result,result_checks,case_binding,case_plan_sha256}) =>
      ({step_id,action,expected_result,result_checks,case_binding,case_plan_sha256})),
      run:(record,stop,capture,page) => runPageSteps({modelService,decision,outputRoot,steps,
        output,original:item.original_case,identity:{run_id:runId,case_id:item.id,branch_id:item.branch_id??item.id,attempt_id:item.attempt??'1'},record,stop,capture,page,poc:boundaryFor(page),PlaywrightAgent,agentOptions,chooseTarget,midsceneRoot,shared})};
  });
  const ids = cases.map(item => JSON.stringify([item.id, item.branch_id ?? item.id, item.attempt ?? '1']));
  if (!cases.length || new Set(ids).size !== ids.length || cases.some(item =>
    typeof (item.attempt ?? '1') !== 'string' || !(item.attempt ?? '1').trim() ||
    (item.branch_id !== undefined && (typeof item.branch_id !== 'string' || !item.branch_id.trim())) ||
    typeof item.id !== 'string' || !item.id.trim() || typeof item.run !== 'function'))
    throw new Error('Expected distinct case attempts and runnable cases');
  const priorCases = new Set();
  for (const item of cases) {
    if (item.dependsOn !== undefined && (!Array.isArray(item.dependsOn) ||
        item.dependsOn.some(id => !priorCases.has(id) || id === item.id)))
      throw new Error('Case dependencies must precede the case');
    if (item.usesStagePage && !page?.context) throw new Error('Missing authorized stage page');
    priorCases.add(item.id);
    const plan = item.plannedSteps ?? [];
    if (!Array.isArray(plan) || plan.some(step => !step || typeof step.step_id !== 'string' ||
      !step.step_id.trim() || typeof step.action !== 'string' || !step.action.trim()) ||
      new Set(plan.map(step => step.step_id)).size !== plan.length) throw new Error('Invalid step plan');
  }
  if (decision) {
    try {
      const actor = require('./stage_monitor.cjs').agentSource(PlaywrightAgent,midsceneRoot);
      decision.attempt = require('./attempt_binding.cjs').stageAttempt({
        handoff:expected,outputRoot,runId,consent,p1Review,poc,cases:approvedCases,decision,runner:require.main?.filename,actor
      });
    } catch (error) {
      const reason = /^E_ATTEMPT_/.test(error.message) ? error.message : 'E_ATTEMPT_BINDING';
      return {status:'stopped',reason,consent:{...decision,allowed:false,stop_reason:reason}};
    }
  }
  const pair=linked && require('./linked_stage.cjs');
  const plan=linked && pair.linkedPlan(cases,runId,shared);
  fs.mkdirSync(outputRoot, { recursive: true });
  if (fs.existsSync(path.join(outputRoot, 'midscene', runId)))
    throw Object.assign(new Error('Existing exploration run'), {code: 'EEXIST'});
  const allocation = spawnSync(python, ['-X','utf8',bridge,resume?'--allocate':'--reserve',outputRoot,runId],
    { encoding: 'utf8', windowsHide: true });
  if (allocation.error) throw allocation.error;
  if (allocation.status !== 0) throw new Error(allocation.stderr.trim() || 'Exploration allocation failed');
  const output = JSON.parse(allocation.stdout);
  if (output === null) throw Object.assign(new Error('Existing exploration run'), {code:'EEXIST'});
  if (resume && ['observations.json','.linked-1-closed'].some(name=>fs.existsSync(path.join(output,name))))
    throw Error('E_MIDSCENE_RESUME');
  const started_at = resume ? JSON.parse(fs.readFileSync(path.join(output,'start.json'))).started_at : new Date().toISOString();
  const rows = cases.map(item => ({
    start_module: item.start_module, topic: item.topic,
    branch_id: item.branch_id ?? item.id, case_id: item.id, node_id: item.id, run_id: runId, attempt_ref: item.attempt || '1',
    status: 'not-executed', planned_steps: structuredClone(item.plannedSteps ?? []), steps: []
  }));
  function checkpoint(event, data) {
    const result = spawnSync(python, ['-X', 'utf8', bridge, '--event', output, runId, event],
      {input: JSON.stringify(data), encoding: 'utf8', windowsHide: true});
    if (result.error) throw result.error;
    if (result.status !== 0) throw new Error(result.stderr.trim() || 'Stage checkpoint failed');
    if (result.stdout.trim() !== 'null') console.warn('Catalog refresh pending: ' + result.stdout.trim());
  }
  if (!resume) checkpoint('start', {started_at, owners: rows.map(({case_id, branch_id}) => ({case_id, branch_id}))});
  let failure;
  let blocked = false;
  const waiting = new Set(); // A later attempt at the same business case must also wait.
  function bindingInput(item,row) {
    const selected = { ...(linked && {linked_plan:plan}), planned_steps: row.planned_steps, callback: Function.prototype.toString.call(item.run), ...(item.steps && {page_steps:item.steps,original_case:item.original_case,expected_result:item.expected_result}),
      ...(item.dependsOn !== undefined && {dependsOn:item.dependsOn}), ...(item.usesStagePage && {usesStagePage:true}),
      ...(item.captureUnknown === false && {captureUnknown:false}) };
    return {node_id:row.node_id, selected_plan:selected, dependencies:planDependencies(item,outputRoot)};
  }
  function bind(items,targets) {
    const binding = spawnSync(python, ['-X', 'utf8', bridge, '--bind-plans', outputRoot], {
      input: JSON.stringify(items.map((item,i)=>bindingInput(item,targets[i]))),
      encoding: 'utf8', windowsHide: true
    });
    if (binding.error || binding.status !== 0) throw new Error(binding.stderr || 'Exploration plan binding failed');
    const bindings=JSON.parse(binding.stdout);
    targets.forEach((row,i)=>{
      row.binding=bindings[i];
      row.version=row.binding.version;
    });
  }
  let trace;
  if (runLinked) {
    bind(cases,rows);
    const outcome=await pair.runPair({modelService,decision,outputRoot,cases,plan,output,shared,page,PlaywrightAgent,rows,checkpoint,authorize,
      signal,resume,agentOptions,chooseTarget,midsceneRoot,reviewPage,repairPage,poc:boundaryFor(page)});
    if (outcome.paused) return outcome;
    trace=outcome.trace;
    for (const row of rows.slice(0,2)) if (row.status!=='observed') {
      waiting.add(row.case_id);
      blocked=true;
    }
  }
  for (const [index, item] of cases.entries()) {
    if (runLinked && index<2) continue; // The listed callee already owns its one actual attempt.
    const row = rows[index];
    const withheld = decision?.blocked_cases.find(c=>c.index===index);
    if (withheld) {
      row.reason = withheld.reason;
      row.stopped_before = withheld.step_id;
      waiting.add(item.id);
      blocked = true;
      continue;
    }
    if (waiting.size) {
      const dependencies = (item.dependsOn || []).filter(id => waiting.has(id));
      if (waiting.has(item.id)) dependencies.push(item.id);
      if (dependencies.length) row.reason = 'Waiting for original result of ' + dependencies.join(', ');
      else if (!item.dependsOn || !item.usesStagePage)
        row.reason = 'Independent continuation requires declared dependencies and a fresh stage page';
      if (row.reason) {
        waiting.add(item.id);
        continue;
      }
    }
    let pause;
    let unknownStep;
    let attemptStarted = false;
    const recorded = new Set(); // Only a capture-created step may be completed by its first record.
    function checkWrite(step) {
      if (!unknownWrites.has(step.write_state)) return;
      unknownStep = step;
      step.write_state = 'write_outcome_unknown';
      step.status = 'unknown';
      const position = row.planned_steps.findIndex(planned => planned.step_id === step.step_id);
      if (position >= 0 && row.planned_steps[position+1]) row.stopped_before = row.planned_steps[position+1].step_id;
      pause = new UnknownWrite('Confirm original write result before resuming step ' + step.step_id);
      throw pause;
    }
    function record(step) {
      if (pause) throw pause;
      if (typeof step?.action !== 'string' || !step.action.trim()) throw new Error('Missing action');
      const copy = structuredClone({step_id: String(row.steps.length + 1), ...step});
      const previous = row.steps.find(entry => entry.step_id === copy.step_id);
      if (recorded.has(copy.step_id) || (previous && previous.action !== copy.action))
        throw new Error('Conflicting recorded step identity');
      recorded.add(copy.step_id);
      if (previous) Object.assign(previous, copy, previous.images ? {images:previous.images} : {});
      else row.steps.push(copy);
      checkWrite(previous || copy);
    }
    let latestCapture;
    let stopScene;
    function stop(reason, beforeStep, scene, caseStop = false) {
      if (typeof reason !== 'string' || !reason.trim()) throw new Error('Missing stopping point');
      if (beforeStep !== undefined) {
        if (!row.planned_steps.some(step => step.step_id === beforeStep)) throw new Error('Unknown stop boundary');
        row.stopped_before = beforeStep;
      }
      if (scene && scene === latestCapture && ['failure','blocked','timeout'].includes(scene.point) &&
          row.steps.at(-1)?.images?.at(-1) === scene) stopScene = scene; // Accept only the current step's own receipt.
      if (row.steps.at(-1)?.capture_pause || item.steps && caseStop) {
        pause=new ExplorationStop(reason);
        throw pause;
      }
      throw new ExplorationStop(reason);
    }
    try {
      if (!runLinked) bind([item],[row]);
      let freshPage;
      const separate = waiting.size || runLinked && !item.dependsOn.length;
      if (separate || decision) {
        const first = item.steps?.[0];
        const check = phase => {
          if (decision) require('./first_consent.cjs').assertCurrent(decision,first.step_id,phase);
        };
        try {
          const target = item.target_url ?? first?.permission?.entry;
          if (decision) {
            // An origin match alone cannot identify the approved business page.
            if (target!==first.permission.entry ||
                item.steps.some(s=>s.operation==='goto' && s.target!==s.permission.entry) ||
                !separate && first.operation!=='goto' && page.url()!==target)
              throw Error('E_CONSENT_ENTRY');
          }
          if (linked && (!item.target_url || new URL(target).origin!==new URL(plan.cases[0].target_url).origin))
            throw Error('E_MIDSCENE_LINK');
          if (separate) {
            const checkWindow = () => check('window');
            checkWindow();
            const source = boundaryFor(page);
            if (source) await source.inspect();
            const opened = await openContinuationWindow(page,checkWindow);
            if (opened.page===page) throw Error('E_CONSENT_ENTRY');
            freshPage = opened.page;
            row.browser_window = opened.evidence;
            check('navigation'); // Opening a window can race revocation.
            // An explicit first navigation runs once, through the ordinary monitored step.
            if (source) {
              // A CDP-created blank target is only a starting point. It never
              // qualifies for a business read, model call or screenshot.
              const destination = boundaryFor(freshPage);
              const checkBlank = async () => {
                await source.inspect();
                if (freshPage.url()!=='about:blank') destination.deny('SCOPE');
              };
              if (first.operation==='goto') destination.beforeNavigation=checkBlank;
              else await checkBlank();
            }
            if ((linked || decision) && first?.operation!=='goto') {
              check('navigation');
              await freshPage.goto(target);
              const checkLanding = () => {
                check('navigation');
                if (freshPage.url()!==target) throw Error('E_CONSENT_ENTRY');
              };
              checkLanding();
              if (source) await boundaryFor(freshPage).inspect();
              checkLanding();
            }
          }
        } catch (error) {
          if (freshPage) await freshPage.close().catch(()=>{});
          row.reason = /^E_(?:CONSENT|INTERACTIVE_POC)_[A-Z_]+$/.test(error.message) ? error.message :
            'Waiting for a verified separate browser window in the authorized context';
          row.stopped_before = first?.step_id;
          blocked = true;
          waiting.add(item.id);
          continue;
        }
      }
      checkpoint('attempt', {...row, status: 'running'});
      attemptStarted = true;
      const activePage = freshPage || page;
      let evidencePage = item.usesStagePage ? activePage : undefined; // Legacy callers identify their authorized page on the first explicit capture.
      const captureEvidence = caseCapture(row, output, item.maskSelectors, shared, {decision,reviewPage,repairPage,poc:boundaryFor(activePage)});
      async function scopedCapture(target, step, moment) {
        const excluded = item.captureUnknown === false && (moment.point === 'unknown' || unknownWrites.has(step.write_state));
        const missingReason = step.native_dialog ? 'Native dialog interrupts page capture' : excluded ? 'Unknown-scene screenshot excluded by the case capture scope'
          : !target ? 'No authorized active page supplied for the unknown write' : undefined;
        return captureEvidence(target, step, moment, missingReason);
      }
      async function capture(target, step, moment) {
        if (pause) throw pause;
        if (evidencePage && target !== evidencePage) throw new Error('Capture belongs to another page');
        evidencePage ??= target;
        const image = await scopedCapture(target, step, moment);
        latestCapture = image;
        if (!item.steps && unknownWrites.has(step.write_state)) {
          const entry = row.steps.find(saved => saved.step_id === step.step_id);
          entry.write_state = step.write_state;
          checkWrite(entry);
        }
        return image;
      }
      try {
        await item.run(record, stop, capture, activePage);
        if (pause) throw pause;
      } catch (error) {
        // Only a terminal observation identifies the interrupted step. Never reassign an earlier image.
        if (!pause && !stopScene && evidencePage) {
          let step = row.steps.at(-1);
          const kind = {failure:'failure', failed:'failure', error:'failure', blocked:'blocked', timeout:'timeout'};
          const point = error?.name === 'TimeoutError' ? 'timeout'
            : kind[step?.status] || (error instanceof ExplorationStop ? 'blocked' : 'failure');
          if (!kind[step?.status]) {
            // A callback can throw between two business steps; preserve the scene without guessing the action.
            let id = 'interruption';
            const ids = new Set([...row.steps, ...row.planned_steps].map(item => item.step_id));
            while (ids.has(id)) id += '-';
            step = {step_id:id, action:'Capture execution interruption', status:point};
          }
          await scopedCapture(evidencePage, step, {point, moment_ref:'stop-boundary', object_ref:step.object_ref || row.case_id,
            observation:step.actual_result || (error instanceof ExplorationStop ? error.message : 'Executor interrupted at current viewport')});
          const i = row.planned_steps.findIndex(item => item.step_id === step.step_id);
          if (!row.stopped_before && i >= 0 && row.planned_steps[i+1])
            row.stopped_before = row.planned_steps[i+1].step_id;
        }
        throw error;
      } finally {
        if (unknownStep && !unknownStep.images?.some(image => image.point === 'unknown')) {
          await scopedCapture(evidencePage, unknownStep, {point:'unknown',
            object_ref:unknownStep.object_ref || row.case_id,
            observation:unknownStep.actual_result || 'Original write result unconfirmed'});
        }
        // Leave the original scene available for read-only reconciliation of an unknown result.
        if (freshPage && !pause) await freshPage.close();
      }
      if (!row.steps.length) stop('No observation recorded');
      row.status = 'observed';
    } catch (error) {
      blocked = true;
      row.status = 'blocked';
      row.reason = pause?.message || (error instanceof ExplorationStop ? error.message : 'Executor interrupted; see last recorded observation');
      if (pause && error===pause) {
        waiting.add(item.id);
        continue;
      }
      if (!(error instanceof ExplorationStop)) failure = { cause: error };
      for (const remaining of rows.slice(index + 1)) remaining.reason = 'Batch stopped at ' + item.id;
    } finally {
      if (attemptStarted) checkpoint('attempt', row);
    }
    if (row.status === 'blocked') break;
  }
  if (!poc && nativeReplay && fs.existsSync(nativeReplay) && fs.statSync(nativeReplay).isFile()) {
    rows[0].native_replay_url = pathToFileURL(path.resolve(nativeReplay)).href;
  }
  const batch = { stage: 'midscene', run_id: runId, started_at, ended_at: new Date().toISOString(), cases: rows };
  // Only the stage-owned step loop can produce a standard observation. A legacy
  // callback may record facts, but cannot supply its own monitoring verdict.
  const plans=cases.map(({steps,id,branch_id,original_case,expected_result})=>
    steps?{steps,case_id:id,branch_id:branch_id??id,original_case,expected_result}:null);
  const payload=JSON.stringify({batch,plans,...(runLinked && {plan,trace})});
  fs.writeFileSync(path.join(output,'.midscene-observation.sha256'),
    require('node:crypto').createHash('sha256').update(payload).digest('hex'),{flag:'wx'});
  const child = spawnSync(python, ['-X', 'utf8', bridge, output], {
    input: payload, maxBuffer:32*1024*1024, encoding: 'utf8', windowsHide: true
  });
  if (child.error) throw child.error;
  if (child.status !== 0) throw new Error(child.stderr.trim() || 'Exploration publication failed');
  const delivery = JSON.parse(child.stdout);
  delivery.next_action=blocked || delivery.review_required || delivery.summary && delivery.summary.passed<delivery.summary.total?'review':'verify';
  console.log('Midscene exploration report ' + delivery.report_url);
  if (failure) throw Object.assign(new Error('Exploration executor interrupted', failure), { delivery });
  if (decision) {
    fs.appendFileSync(decision.journal, JSON.stringify({task_id:decision.task_id,run_id:runId,attempt_ref:decision.attempt.dispatch_ref,
      at:new Date().toISOString(),stage_record:delivery.stage_record,
      outcomes:rows.map(row=>({case_id:row.case_id,status:row.status,stopped_before:row.stopped_before,
        steps:row.steps.map(({step_id,status,action_actor,write_state})=>({step_id,status,action_actor,write_state}))}))
    })+'\n');
    delivery.consent = decision;
  }
  return delivery;
}

async function revisitStable(options) {
  const bridge = path.join(__dirname, 'publish_observations.py');
  const selected=spawnSync(options.python || 'python',['-X','utf8',bridge,'--prepare-monitor'],
    {input:'[]',encoding:'utf8',windowsHide:true});
  if (selected.status!==0) throw Error('E_REVISIT_SUITE');
  return require(path.join(JSON.parse(selected.stdout),'revisit.cjs')).revisitStable('midscene',options);
}

module.exports = { revisitStable, runExplorationStage, ...require('./interactive.cjs'), ...require('./p1_exploration.cjs') };
