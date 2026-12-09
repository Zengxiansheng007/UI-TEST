/** Compare the completed draft with one selected P0 attempt before opening a page. */
const fs = require('node:fs');
const path = require('node:path');
const {createHash} = require('node:crypto');
const {isDeepStrictEqual} = require('node:util');
const {validateSteps} = require('./page_actions.cjs');
const {readChromePlan, provenChrome} = require('./chrome_p0.cjs');
const text = s => typeof s === 'string' && s.trim().length > 0;
// Normalize prose layout only. Quoted literals, executable inputs, selectors and assertions stay exact.
const layout = s => typeof s === 'string' ? s.trim().replace(/("[^"]*"|'[^']*'|`[^`]*`|“[^”]*”|‘[^’]*’)|[ \t\r\n]+/g,(value,literal)=>literal ?? ' ') : s;
const sameIntent = (a,b) => ['condition','action','expected_result'].every(key => layout(a[key]) === layout(b[key]));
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
function archivedAttempt(p0) {
  if (p0.observations == null) return {plan:[]}; // A written case may have no evidence at all.
  if (!text(p0.observations) || path.basename(p0.observations) !== 'observations.json' ||
      ![p0.run_id,p0.branch_id,p0.attempt_ref].every(text)) throw Error('Select an explicit P0 archive and attempt');
  const archive = loadJson(p0.observations);
  const matches = archive.cases?.filter(r=>r.run_id===p0.run_id && r.case_id===p0.id &&
    r.branch_id===p0.branch_id && r.attempt_ref===p0.attempt_ref);
  if (!['midscene','explore-chrome'].includes(archive.stage) || archive.run_id!==p0.run_id || matches?.length!==1)
    throw Error('Selected P0 evidence does not identify one stage attempt');
  const row = matches[0];
  if (archive.stage==='explore-chrome') return {row,plan:readChromePlan(p0.observations,archive,row),route:archive.stage};
  const b = row.binding;
  if (!b || b.node_id!==row.node_id || b.source!=='selected-plan.json' || !/^[a-f0-9]{64}$/.test(b.sha256) ||
      b.entry!=='版本/'+b.sha256.slice(0,32)+'.json') return {row,plan:[]};
  const root = path.resolve(path.dirname(p0.observations),'../..');
  const source = path.join(root,b.entry);
  if (!fs.existsSync(source) || path.relative(fs.realpathSync(root),fs.realpathSync(source)).split(path.sep).join('/')!==b.entry)
    return {row,plan:[]};
  const bytes=fs.readFileSync(source);
  if (createHash('sha256').update(bytes).digest('hex') !== b.sha256) return {row,plan:[]};
  return {row,plan:JSON.parse(bytes).page_steps || []};
}
function proven(p1,selected,observed) {
  if (!selected || !sameIntent(p1,selected) || !observed || observed.action!==selected.action ||
    observed.expected_result!==selected.expected_result || observed.operation!==selected.operation ||
    observed.first_attempt || observed.takeover || observed.status!=='passed' || observed.verification_actor!=='playwright') return false;
  if (!['operation','phase','target','value','expect','observe','business_object','data'].every(k=>isDeepStrictEqual(selected[k],p1[k]))) return false;
  const actor = {aiTap:'midscene',aiInput:'midscene',aiQuery:'none',click:'playwright',goto:'playwright'}[selected.operation];
  if (observed.action_actor!==actor || (selected.operation==='aiQuery' && observed.observation_actor!=='midscene')) return false;
  return (!selected.expect || observed.readback?.status==='passed') &&
    (!selected.observe?.visible || observed.page_result?.status==='passed') &&
    (!selected.observe?.response || observed.interface_result?.status==='passed');
}
function classifyP1(p0,draft) {
  if (!draft || draft.status!=='complete' || !text(draft.id) || !text(draft.version) || !text(p0?.id))
    throw Error('Supply the completed, versioned P1 draft and written P0 case');
  businessSteps(draft.steps); validateSteps(draft.steps); businessSteps(p0.steps);
  const {plan,row,route}=archivedAttempt(p0);
  return draft.steps.map(s=>{
    const written=p0.steps.filter(prior=>sameIntent(prior,s));
    const hit=written.find(prior=>{
      const selected=plan.find(x=>x.step_id===prior.step_id);
      const observed=row?.steps?.find(x=>x.step_id===prior.step_id);
      return route==='explore-chrome' ? provenChrome(s,selected,observed,row,p0.observations,sameIntent) : proven(s,selected,observed);
    });
    return {step_id:s.step_id,classification:hit?'reference':written.length?'insufficient-evidence':'new-branch',
      p0_step_ids:written.map(prior=>prior.step_id),p0_ref:hit?evidenceRef(p0.observations,row,hit.step_id):null,execution:'not-executed',current_ref:null,status:'not-executed'};
  });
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
  const directory=path.resolve(outputRoot,'P1评审',runId);
  fs.mkdirSync(path.dirname(directory),{recursive:true});
  if (path.dirname(fs.realpathSync(path.dirname(directory)))!==fs.realpathSync(outputRoot)) throw Error('P1 handoff must stay in the project');
  fs.mkdirSync(directory); // One exclusive review handoff for each request.
  const p1_handoff=path.join(directory,'p1-handoff.json');

  let delivery={},interrupted;
  if (selected.size) {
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
  const source={id:p0.id,run_id:p0.run_id,branch_id:p0.branch_id,attempt_ref:p0.attempt_ref,
    observations:p0.observations?path.resolve(p0.observations):null};
  fs.writeFileSync(p1_handoff,JSON.stringify({schema:'ui-test.p1-handoff.v1',draft,p0:source,entries},null,2),{flag:'wx'});
  delivery={...delivery,next_action:'review',p1_handoff};
  if (interrupted) throw Object.assign(interrupted,{delivery});
  return delivery;
}
module.exports={classifyP1,runP1Exploration};
