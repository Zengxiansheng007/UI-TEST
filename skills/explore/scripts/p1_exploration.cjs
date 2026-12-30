/** Compare the completed draft with one selected P0 attempt before opening a page. */
const {sourceCase,gapStep,classify,verifiedResult,sameIntent,overlaps,writeAction,priorP1Write} = require('./p1_facts.cjs');
const fs = require('node:fs');
const path = require('node:path');
const {createHash} = require('node:crypto');
const {isDeepStrictEqual} = require('node:util');
const {validateSteps} = require('./page_actions.cjs');
const {readChromeCase, provenChrome} = require('./chrome_p0.cjs');
const text = s => typeof s === 'string' && s.trim().length > 0;
const loadJson = filename => JSON.parse(fs.readFileSync(filename,'utf8'));
function businessSteps(steps) {
  if (!Array.isArray(steps) || new Set(steps.map(s=>s?.step_id)).size !== steps.length ||
    steps.some(s=>!s || !['step_id','condition','action','expected_result'].every(k=>text(s[k]))))
    throw Error('Expected distinct steps with complete business conditions, actions and expected results');
}
function evidenceRef(observations,row,step_id) {
  return {observations:path.resolve(observations),run_id:row.run_id,case_id:row.case_id,
    branch_id:row.branch_id,attempt_ref:row.attempt_ref,step_id};
}
function archivedAttempt(p0,url) {
  if (p0.observations == null) return {plan:[]}; // A written case may have no evidence at all.
  if (!text(p0.observations) || path.basename(p0.observations) !== 'observations.json' ||
      ![p0.run_id,p0.branch_id,p0.attempt_ref].every(text)) throw Error('Select an explicit P0 archive and attempt');
  const observations = fs.realpathSync(p0.observations);
  const raw = fs.readFileSync(observations);
  const observations_sha256 = createHash('sha256').update(raw).digest('hex');
  if (p0.observations_sha256 !== undefined && p0.observations_sha256 !== observations_sha256)
    throw Error('Selected P0 observations changed');
  const archive = JSON.parse(raw);
  const matches = archive.cases?.filter(r=>r.run_id===p0.run_id && r.case_id===p0.id &&
    r.branch_id===p0.branch_id && r.attempt_ref===p0.attempt_ref);
  if (!['midscene','explore-chrome'].includes(archive.stage) || archive.run_id!==p0.run_id || matches?.length!==1)
    throw Error('Selected P0 evidence does not identify one stage attempt');
  const row = matches[0];
  const context = {observations, observations_sha256, route:archive.stage, row};
  if (archive.stage==='explore-chrome') {
    const member=readChromeCase(observations,archive,row);
    if(row.original_requirements?.version==='1.3' && !isDeepStrictEqual(member?.original_case,row.original_requirements))
      return {...context,plan:[]};
    return {...context,plan_sha256:archive.plan_sha256,plan:member?.steps ?? [],case_version:member?.case_version};
  }
  const b = row.binding;
  if (!b || b.node_id!==row.node_id || b.source!=='selected-plan.json' || !/^[a-f0-9]{64}$/.test(b.sha256) ||
      b.entry!=='版本/'+b.sha256.slice(0,32)+'.json') return {...context,plan:[]};
  const root = path.resolve(path.dirname(p0.observations),'../..');
  if (url && !(row.original_requirements?.version==='1.3' &&
      row.browser_binding?.url===url && !b.dependencies?.some(d=>d.source==='confirmed-scope.json'))) {
    const scopes = b.dependencies?.filter(d=>d.source==='confirmed-scope.json');
    if (scopes?.length!==1) return {...context,plan:[]};
    const [scope] = scopes;
    if (!/^[a-f0-9]{64}$/.test(scope.sha256) || scope.entry!=='版本/'+scope.sha256.slice(0,32)+'.json') return {...context,plan:[]};
    const file = path.join(root,scope.entry);
    if (!fs.existsSync(file) || fs.realpathSync(file)!==file) return {...context,plan:[]};
    const rawScope=fs.readFileSync(file);
    if (createHash('sha256').update(rawScope).digest('hex')!==scope.sha256 ||
        new URL(JSON.parse(rawScope).url).href!==new URL(url).href) return {...context,plan:[]};
  }
  const source = path.join(root,b.entry);
  if (!fs.existsSync(source) || path.relative(fs.realpathSync(root),fs.realpathSync(source)).split(path.sep).join('/')!==b.entry)
    return {...context,plan:[]};
  const bytes=fs.readFileSync(source);
  if (createHash('sha256').update(bytes).digest('hex') !== b.sha256) return {...context,plan:[]};
  const selected=JSON.parse(bytes);
  if (row.original_requirements?.version==='1.3' && !isDeepStrictEqual(selected.original_case,row.original_requirements))
    return {...context,plan:[]};
  return {...context,case_version:selected.case_version,plan_sha256:b.sha256,plan:selected.page_steps || []};
}
function proven(p1,selected,observed) {
  if (!selected || !sameIntent(p1,selected) || !observed || observed.action!==selected.action ||
    observed.expected_result!==selected.expected_result || observed.operation!==selected.operation ||
    observed.first_attempt || observed.takeover || !verifiedResult(p1,observed) || observed.verification_actor!=='playwright') return false;
  if (!['operation','phase','target','value','expect','observe','business_object','data'].every(k=>isDeepStrictEqual(selected[k],p1[k]))) return false;
  const actor = {read:'none',aiTap:'midscene',aiInput:'midscene',aiQuery:'none',click:'playwright',goto:'playwright'}[selected.operation];
  if (observed.action_actor!==actor || (selected.operation==='aiQuery' && observed.observation_actor!=='midscene')) return false;
  return (!selected.expect || observed.readback?.status==='passed' &&
      selected.expect[observed.readback.key]===observed.readback.actual) &&
    (!selected.observe?.control || observed.control_result?.status==='passed' &&
      Object.entries(selected.observe.control).every(([k,v])=>isDeepStrictEqual(observed.control_result.actual?.[k],v))) &&
    (!selected.observe?.visible || observed.page_result?.status==='passed' &&
      observed.page_result.actual===selected.observe.visible.text && observed.page_result.selector===selected.observe.visible.selector) &&
    (!selected.observe?.response || observed.interface_result?.status==='passed');
}
// A coverage gap is not permission to recreate the state of a previous submission.
function unsafeStep(steps, selected, context) {
  const required = new Set(steps.filter(s=>selected.has(s.step_id)).flatMap(s=>s.requires ?? []));
  for (const step of steps) {
    if (!selected.has(step.step_id)) continue;
    const action = step.chrome ?? step;
    const click = action.action === 'click' || ['aiTap','click'].includes(action.operation);
    const query = action.target?.strategy === 'query';
    if (['read','aiQuery'].includes(action.operation)) continue;
    const dispatched = context.row?.steps?.find(old => {
      const original=context.plan.find(s=>s.step_id===old.step_id);
      if (!overlaps(step,original,old)) return false;
      return ['unknown','outcome-unknown'].includes(old.status) ||
        ['accepted','unknown','conflict'].includes(old.write_result?.acceptance) ||
        ['write_succeeded_verified','write_outcome_unknown'].includes(old.write_state) ||
        (writeAction(old) || writeAction(original)) &&
          (old.status==='passed' || old.action_receipt_ref || old.dispatch_count>0 || old.claim) ||
        click && old.operation!=='read' && (old.status==='passed' || old.action_receipt_ref) &&
          !query && action.phase!=='preparation' && action.risk_level!=='r0-read-only';
    });
    if (dispatched || required.has(step.step_id) && !query &&
        (writeAction(step) || click && action.phase!=='preparation' &&
          !['r0-read-only','r1-read-only-authenticated'].includes(action.risk_level)))
      return {step_id:step.step_id, reason:'prior-write-or-unsafe-arrival',
        ...(dispatched && {prior_step_id:dispatched.step_id,
          write_state:dispatched.write_state ?? dispatched.write_result?.acceptance ?? dispatched.status})};
  }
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

function checkProposal(project,p0,step,targetUrl) {
  const selected=new Set([step.step_id]);
  return unsafeStep([step],selected,archivedAttempt(p0,targetUrl)) ||
    priorP1Write(project,[step],selected,targetUrl,true);
}

function reserveWrites(directory,run_id,target_url,items,review=false) {
  const steps=items.filter(writeAction);
  if (!steps.length) return;
  const name=(review ? run_id+'.' : '')+'midscene-write.json';
  fs.writeFileSync(path.join(directory,name),JSON.stringify({run_id,target_url,steps}),{flag:'wx'});
}

function compareDraft(p0,draft,{suite,python}={}) {
  if (!draft || draft.status!=='complete' || !text(draft.id) || !text(draft.version) || !text(p0?.id))
    throw Error('Supply the completed, versioned P1 draft and written P0 case');
  businessSteps(draft.steps); validateSteps(draft.steps,sourceCase(draft,draft.steps)); businessSteps(p0.steps);
  const context={...archivedAttempt(p0,draft.target_url),suite,python};
  if (draft.target_url && context.plan.length && context.route==='explore-chrome' &&
      new URL(draft.target_url).href!==new URL(context.row.browser_binding.url).href) context.plan=[];
  const entries=draft.steps.map(s=>classify(s,p0,context,(selected,observed)=>
    context.route==='explore-chrome' ? provenChrome(s,selected,observed,context.row,context.observations,sameIntent)
      : proven(s,selected,observed)));
  return {entries,context};
}

function classifyP1(p0,draft) {
  return compareDraft(p0,draft).entries;
}

async function runP1Exploration({outputRoot,runId,p0,draft,...stage}) {
  draft=structuredClone(draft);
  if (typeof runId!=='string' || !/^[A-Za-z0-9][A-Za-z0-9_-]{0,127}$/.test(runId)) throw Error('Invalid P1 review ID');
  const {entries,context}=compareDraft(p0,draft,stage);
  const prior=new Set();
  for (const step of draft.steps) {
    if (step.requires!==undefined && (!Array.isArray(step.requires) || step.requires.some(id=>!prior.has(id))))
      throw Error('P1 arrival requirements must name earlier steps in this draft');
    prior.add(step.step_id);
  }
  for(const option of [stage.compare_only,stage.review_only])
    if(option!==undefined && typeof option!=='boolean') throw Error('Expected boolean P1 options');
  if (stage.compare_only === true) return {entries,next_action:'compare'};
  const directory=path.resolve(outputRoot,'P1评审',runId);
  fs.mkdirSync(path.dirname(directory),{recursive:true});
  if (path.dirname(fs.realpathSync(path.dirname(directory)))!==fs.realpathSync(outputRoot)) throw Error('P1 handoff must stay in the project');
  const scoped=!stage.review_only && (draft.steps.some(s=>s.result_checks) || stage.consent!==undefined || stage.p1_answer!==undefined ||
    draft.steps.some(step=>step.permission!==undefined));
  const plan=scoped && require('./p1_selection.cjs').planSelection({
    stage,draft,entries,context,unsafeStep,outputRoot,runId,directory,p0
  });
  if (plan?.pending) return plan.pending;
  const selected=plan?.selected ?? selectApproved(draft.steps,entries,stage.review_only?[]:stage.approved_step_ids,stage.approval_ref);
  let stop=plan?.stop ?? unsafeStep(draft.steps,selected,context);
  for (const entry of entries) {
    const requiredBy=draft.steps.filter(s=>selected.has(s.step_id) && s.requires?.includes(entry.step_id));
    if (requiredBy.length) entry.required_by=requiredBy.map(s=>s.step_id);
  }
  const approval=plan?.approval ?? {approval_ref:stage.approval_ref,step_ids:draft.steps.filter(s=>selected.has(s.step_id)).map(s=>s.step_id)};
  const p1_handoff=path.join(directory,'p1-handoff.json');
  const request_sha256=createHash('sha256').update(JSON.stringify({
    draft,p0,approval,review_only:!!stage.review_only,source:context.observations_sha256
  })).digest('hex');
  if (fs.existsSync(directory)) {
    if (fs.realpathSync(directory)!==directory || !fs.existsSync(p1_handoff) ||
        fs.realpathSync(p1_handoff)!==p1_handoff || loadJson(p1_handoff).request_sha256!==request_sha256)
      throw Error('P1 review already reserved, incomplete or request changed');
    return {next_action:'review',p1_handoff};
  }
  stop ??= priorP1Write(outputRoot,draft.steps,selected,draft.target_url,true);
  fs.mkdirSync(directory); // A pending claim never grants a retry.

  let delivery={},interrupted;
  if (!stop && !stage.review_only && selected.size) {
    const selectedSteps=draft.steps.filter(s=>selected.has(s.step_id)).map(s=>
      gapStep(s,entries.find(e=>e.step_id===s.step_id)));
    const original_case=sourceCase(draft,selectedSteps);
    reserveWrites(directory,runId,draft.target_url,selectedSteps);
    const {page,python,PlaywrightAgent,agentOptions,nativeReplay,maskSelectors,captureUnknown}=stage;
    try {
      delivery=await require('./exploration_stage.cjs').runExplorationStage({outputRoot,runId,page,python,
        consent:plan?.consent,modelService:stage.modelService,poc:stage.poc,currentPoc:stage.currentPoc,
        credentialFree:stage.credentialFree,
        [require('./p1_selection.cjs').reviewKey]:plan?.reviewKey,
        PlaywrightAgent,agentOptions,nativeReplay,chooseTarget:stage.chooseTarget,reviewPage:stage.reviewPage,repairPage:stage.repairPage,midsceneRoot:stage.midsceneRoot,cases:[{id:draft.id,usesStagePage:true,
          ...(maskSelectors!==undefined && {maskSelectors}),...(captureUnknown!==undefined && {captureUnknown}),
          ...(original_case && {original_case}),steps:selectedSteps}]});
    } catch (error) {
      if (!error.delivery) throw error; // No finalized normal archive can support a current evidence link.
      delivery=error.delivery;
      interrupted=error;
    }
    if (!delivery.observations) {
      stop={step_id:selectedSteps[0].step_id,reason:delivery.reason??'stage-not-started'};
    } else {
      const bytes=fs.readFileSync(delivery.observations);
      const currentDigest=createHash('sha256').update(bytes).digest('hex');
      const current=JSON.parse(bytes).cases[0];
      for (const entry of entries) {
        const actual=current.steps.find(s=>s.step_id===entry.step_id);
        if (!actual) continue; // Preserve genuinely unexecuted dependencies after a stop.
        if (actual.operation==='read' && ['playwright','midscene'].includes(actual.verification_actor) ||
            actual.action_actor && actual.action_actor!=='none' || ['midscene','midscene-substitute'].includes(actual.observation_actor))
          entry.execution=entry.required_by || entry.classification==='reference'?'arrival':'gap';
        entry.current_ref={...evidenceRef(delivery.observations,current,entry.step_id),
          observations_sha256:currentDigest};
        entry.status=actual.status;
      }
    }
  }
  const source={id:p0.id,version:p0.version ?? p0.case_version,steps:p0.steps,run_id:p0.run_id,branch_id:p0.branch_id,attempt_ref:p0.attempt_ref,
    observations_sha256:context.observations_sha256,
    observations:p0.observations?fs.realpathSync(p0.observations):null};
  fs.writeFileSync(p1_handoff,JSON.stringify({schema:'ui-test.p1-handoff.v1',request_sha256,draft,p0:source,entries,approval,stop},null,2),{flag:'wx'});
  delivery={...delivery,next_action:'review',p1_handoff};
  if (interrupted) throw Object.assign(interrupted,{delivery});
  return delivery;
}
module.exports={reserveWrites,checkProposal,classifyP1,runP1Exploration};
