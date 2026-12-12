/** Compare the completed draft with one selected P0 attempt before opening a page. */
const {classify,sameIntent} = require('./p1_facts.cjs');
const fs = require('node:fs');
const path = require('node:path');
const {createHash} = require('node:crypto');
const {isDeepStrictEqual} = require('node:util');
const {validateSteps} = require('./page_actions.cjs');
const {readChromePlan, provenChrome} = require('./chrome_p0.cjs');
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
  if (archive.stage==='explore-chrome') return {...context,plan_sha256:archive.plan_sha256,
    plan:readChromePlan(observations,archive,row)};
  const b = row.binding;
  if (!b || b.node_id!==row.node_id || b.source!=='selected-plan.json' || !/^[a-f0-9]{64}$/.test(b.sha256) ||
      b.entry!=='版本/'+b.sha256.slice(0,32)+'.json') return {row,plan:[]};
  const root = path.resolve(path.dirname(p0.observations),'../..');
  if (url) {
    const scopes = b.dependencies?.filter(d=>d.source==='confirmed-scope.json');
    if (scopes?.length!==1) return {plan:[]};
    const [scope] = scopes;
    if (!/^[a-f0-9]{64}$/.test(scope.sha256) || scope.entry!=='版本/'+scope.sha256.slice(0,32)+'.json') return {plan:[]};
    const file = path.join(root,scope.entry);
    if (!fs.existsSync(file) || fs.realpathSync(file)!==file) return {plan:[]};
    const rawScope=fs.readFileSync(file);
    if (createHash('sha256').update(rawScope).digest('hex')!==scope.sha256 ||
        new URL(JSON.parse(rawScope).url).href!==new URL(url).href) return {plan:[]};
  }
  const source = path.join(root,b.entry);
  if (!fs.existsSync(source) || path.relative(fs.realpathSync(root),fs.realpathSync(source)).split(path.sep).join('/')!==b.entry)
    return {row,plan:[]};
  const bytes=fs.readFileSync(source);
  if (createHash('sha256').update(bytes).digest('hex') !== b.sha256) return {row,plan:[]};
  return {...context,plan_sha256:b.sha256,plan:JSON.parse(bytes).page_steps || []};
}
function proven(p1,selected,observed) {
  if (!selected || !sameIntent(p1,selected) || !observed || observed.action!==selected.action ||
    observed.expected_result!==selected.expected_result || observed.operation!==selected.operation ||
    observed.first_attempt || observed.takeover || observed.status!=='passed' || observed.verification_actor!=='playwright') return false;
  if (!['operation','phase','target','value','expect','observe','business_object','data'].every(k=>isDeepStrictEqual(selected[k],p1[k]))) return false;
  const actor = {aiTap:'midscene',aiInput:'midscene',aiQuery:'none',click:'playwright',goto:'playwright'}[selected.operation];
  if (observed.action_actor!==actor || (selected.operation==='aiQuery' && observed.observation_actor!=='midscene')) return false;
  return (!selected.expect || observed.readback?.status==='passed' &&
      selected.expect[observed.readback.key]===observed.readback.actual) &&
    (!selected.observe?.control || observed.control_result?.status==='passed' &&
      Object.entries(selected.observe.control).every(([k,v])=>isDeepStrictEqual(observed.control_result.actual?.[k],v))) &&
    (!selected.observe?.visible || observed.page_result?.status==='passed' &&
      observed.page_result.actual===selected.observe.visible.text && observed.page_result.selector===selected.observe.visible.selector) &&
    (!selected.observe?.response || observed.interface_result?.status==='passed');
}
function classifyP1(p0,draft) {
  if (!draft || draft.status!=='complete' || !text(draft.id) || !text(draft.version) || !text(p0?.id))
    throw Error('Supply the completed, versioned P1 draft and written P0 case');
  businessSteps(draft.steps); validateSteps(draft.steps); businessSteps(p0.steps);
  const context=archivedAttempt(p0,draft.target_url);
  if (draft.target_url && context.plan.length && context.route==='explore-chrome' &&
      new URL(draft.target_url).href!==new URL(context.row.browser_binding.url).href) context.plan=[];
  return draft.steps.map(s=>classify(s,p0,context,(selected,observed)=>
    context.route==='explore-chrome' ? provenChrome(s,selected,observed,context.row,context.observations,sameIntent)
      : proven(s,selected,observed)));
}

async function runP1Exploration({outputRoot,runId,p0,draft,...stage}) {
  draft=structuredClone(draft);
  if (typeof runId!=='string' || !/^[A-Za-z0-9][A-Za-z0-9_-]{0,127}$/.test(runId)) throw Error('Invalid P1 review ID');
  const entries=classifyP1(p0,draft);
  const selected=new Set(entries.filter(e=>e.classification!=='reference').map(e=>e.step_id));
  const prior=new Set();
  for (const step of draft.steps) {
    if (step.requires!==undefined && (!Array.isArray(step.requires) || step.requires.some(id=>!prior.has(id))))
      throw Error('P1 arrival requirements must name earlier steps in this draft');
    prior.add(step.step_id);
  }
  for (const step of [...draft.steps].reverse()) {
    if (selected.has(step.step_id)) for (const id of step.requires || []) selected.add(id);
  }
  for(const option of [stage.compare_only,stage.review_only])
    if(option!==undefined && typeof option!=='boolean') throw Error('Expected boolean P1 options');
  if (stage.compare_only === true) return {entries,next_action:'compare'};
  const directory=path.resolve(outputRoot,'P1评审',runId);
  fs.mkdirSync(path.dirname(directory),{recursive:true});
  if (path.dirname(fs.realpathSync(path.dirname(directory)))!==fs.realpathSync(outputRoot)) throw Error('P1 handoff must stay in the project');
  fs.mkdirSync(directory); // One exclusive review handoff for each request.
  const p1_handoff=path.join(directory,'p1-handoff.json');

  let delivery={},interrupted;
  if (!stage.review_only && selected.size) {
    const {page,python,PlaywrightAgent,agentOptions,nativeReplay,maskSelectors,captureUnknown}=stage;
    try {
      delivery=await require('./exploration_stage.cjs').runExplorationStage({outputRoot,runId,page,python,
        PlaywrightAgent,agentOptions,nativeReplay,cases:[{id:draft.id,usesStagePage:true,maskSelectors,captureUnknown,
          steps:draft.steps.filter(s=>selected.has(s.step_id))}]});
    } catch (error) {
      if (!error.delivery) throw error; // No finalized normal archive can support a current evidence link.
      delivery=error.delivery;
      interrupted=error;
    }
    const current=loadJson(delivery.observations).cases[0];
    for (const entry of entries) {
      const actual=current.steps.find(s=>s.step_id===entry.step_id);
      if (!actual) continue; // Preserve genuinely unexecuted dependencies after a stop.
      entry.execution=entry.classification==='reference'?'arrival':'gap';
      entry.current_ref=evidenceRef(delivery.observations,current,entry.step_id);
      entry.status=actual.status;
    }
  }
  const source={id:p0.id,steps:p0.steps,run_id:p0.run_id,branch_id:p0.branch_id,attempt_ref:p0.attempt_ref,
    observations:p0.observations?fs.realpathSync(p0.observations):null};
  fs.writeFileSync(p1_handoff,JSON.stringify({schema:'ui-test.p1-handoff.v1',draft,p0:source,entries},null,2),{flag:'wx'});
  delivery={...delivery,next_action:'review',p1_handoff};
  if (interrupted) throw Object.assign(interrupted,{delivery});
  return delivery;
}
module.exports={classifyP1,runP1Exploration};
