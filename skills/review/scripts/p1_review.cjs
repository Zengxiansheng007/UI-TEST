/** Offline revision of the frozen P1 handoff; an explicit decision is required for new actions. */
const fs=require('node:fs'), path=require('node:path');
const {isDeepStrictEqual:equal}=require('node:util');
const {createHash,randomUUID}=require('node:crypto');
const {spawnSync}=require('node:child_process');
const read=file=>JSON.parse(fs.readFileSync(file,'utf8'));
const fail=message=>{throw Error(message);};
const nonempty=s=>typeof s==='string' && !!s.trim();
const digest=data=>createHash('sha256').update(data).digest('hex');
const CHROME='explore-chrome';
const MIDSCENE='midscene';
function producerPath(suite,name) {
  const layout=read(path.join(suite,'references/suite-layout.json'));
  return path.resolve(suite,layout[name]??'../'+name);
}
const evidenceFields=['readback','control_result','page_result','interface_result'];
function evidence(ref){
  if(!ref || !path.isAbsolute(ref.observations) || path.basename(ref.observations)!=='observations.json') fail('Invalid evidence archive');
  const original=fs.readFileSync(ref.observations);
  if(ref.observations_sha256 && digest(original)!==ref.observations_sha256) fail('Evidence original changed');
  const archive=JSON.parse(original);
  const rows=archive.cases?.filter(r=>['run_id','case_id','branch_id','attempt_ref'].every(k=>r[k]===ref[k]));
  const steps=rows?.[0]?.steps.filter(s=>s.step_id===ref.step_id);
  if(!['midscene','explore-chrome'].includes(archive.stage) || archive.run_id!==ref.run_id || rows?.length!==1 || steps?.length!==1) fail('Evidence identity mismatch');
  return {archive,row:rows[0],actual:steps[0]};
}
const allowedPaths=['control.label','control.name','control.id','readback.actual','page_result.actual'];
// Re-open the original bound plan. A blocked step may prove a particular value only.
function checkReference(h,step,entry,source,producer,context){
  const ref=entry.p0_ref;
  if (!ref?.stage) return false; // Older handoffs keep whole-step review.
  const {archive,row,actual}=source;
  const chrome=archive.stage===CHROME;
  const dir=path.dirname(ref.observations);
  const planHash=chrome?archive.plan_sha256:row.binding?.sha256;
  if (archive.stage!==ref.stage || !ref.observations_sha256 ||
      planHash!==ref.plan_sha256 || !/^[a-f0-9]{64}$/.test(planHash)) fail('Evidence version mismatch');
  const file=chrome?path.join(dir,'chrome-plan.json'):path.resolve(dir,'../../版本',planHash.slice(0,32)+'.json');
  if(fs.realpathSync(file)!==file || digest(fs.readFileSync(file))!==planHash) fail('Evidence plan changed');
  const plan=read(file);
  const cases=chrome?(plan.cases??[plan]).filter(c=>['case_id','branch_id','attempt_ref'].every(k=>c[k]===row[k])):[];
  const member=chrome?cases[0]:plan;
  const versions=[member?.case_version,row.case_version,row.version,row.binding?.version]
    .filter(value=>value!==undefined);
  const fallback='sha256:'+planHash;
  const version=versions.length?versions[0]:fallback;
  // Older handoffs recorded only the verified digest. Keep them readable
  // without treating that digest as a declared business version.
  const legacy=ref.case_version===fallback && h.p0.version===undefined && h.p0.case_version===undefined;
  if ((chrome && (cases.length!==1 || plan.run_id!==row.run_id)) || !nonempty(version) ||
      versions.some(value=>value!==version) || !legacy && ref.case_version!==version ||
      [h.p0.version,h.p0.case_version].some(value=>value!==undefined && value!==version))
    fail('Evidence version mismatch');
  if(!ref.fact && !ref.scope) return false;
  const steps=chrome?member.steps:plan.page_steps;
  const selected=steps && steps.filter(x=>x.step_id===ref.step_id);
  const prior=h.p0.steps?.find(s=>s.step_id===ref.step_id);
  const {nativeFact,controlFact,evidenceScope,verifiedResult,objectMatches}=require(path.resolve(producer,'scripts/p1_facts.cjs'));
  if(!prior || selected?.length!==1 || entry.classification!=='reference') fail('Evidence fact mismatch');
  if(ref.scope){
    Object.assign(context,{row,observations:ref.observations,observations_sha256:ref.observations_sha256,route:ref.stage});
    const scope=evidenceScope(selected[0],actual,context,step);
    if(step.result_checks){
      if(!equal(member.original_case,row.original_requirements)) fail('Native P1 original case changed');
      const fact=nativeFact(step,prior,selected[0],actual,context);
      if(fact.reason || !fact.proof) fail('Native P1 evidence changed');
      scope.native=fact.proof;
    }
    if(!objectMatches(step,prior,selected[0],actual) || !equal(ref.scope,scope)) fail('Evidence scope or review history changed');
  }
  if(ref.fact){
    if(!equal(ref.fact,controlFact(step,prior,selected[0],actual,row,chrome))) fail('Evidence fact mismatch');
    return true;
  }
  return !!ref.scope?.native || actual.status==='failed' && verifiedResult(step,actual);
}
// Business success is independent of the verdict for newly observed anomalies.
// Rebuild this list from the original on re-entry, including older journals.
function currentIssues(h) {
  const issues=[];
  for(const entry of h.entries){
    if(!entry.current_ref) continue;
    const ref=entry.current_ref, {archive,actual}=evidence(ref);
    if(archive.stage!==CHROME) continue;
    if(ref.plan_sha256 && ref.plan_sha256!==archive.plan_sha256) fail('P1 plan changed');
    const finding=actual.findings?.find(f=>f.status==='failed') ??
      actual.findings?.find(f=>f.status!=='note');
    const unknown=actual.write_state==='write_outcome_unknown';
    if((finding || unknown) && actual.status==='passed' && actual.interface_result?.status!=='insufficient')
      issues.push({step_id:entry.step_id,status:unknown?'outcome-unknown':finding.status,
        reason:unknown?'Write outcome unknown':finding.impact || 'Unresolved Chrome anomaly',
        ref,current_anomaly:true});
  }
  return issues;
}

function revise(h,edits,reviewId,producer,context){
  const draft=structuredClone(h.draft), revisions=[],conflicts=[],unresolved=[];
  const facts=new Map();
  for(const s of draft.steps){
    const entry=h.entries.find(e=>e.step_id===s.step_id) || fail('Missing handoff entry');
    if(entry.current_ref && entry.p0_ref?.scope)
      checkReference(h,s,entry,evidence(entry.p0_ref),producer,context);
    const ref=entry.current_ref || entry.p0_ref;
    if(!ref){
      unresolved.push({step_id:s.step_id,reason:entry.reason || 'No executed step evidence',classification:entry.classification,status:'not-executed',ref:null});
      continue;
    }
    if(entry.current_ref ? (ref.case_id!==draft.id || ref.step_id!==s.step_id || ref.run_id!==reviewId) :
      (!['run_id','attempt_ref','branch_id','observations'].every(k=>ref[k]===h.p0[k]) || ref.case_id!==h.p0.id ||
      !entry.p0_step_ids.includes(ref.step_id))) fail('Reference outside handoff scope');
    const source=evidence(ref);
    const {actual,row}=source;
    const scoped=!entry.current_ref && checkReference(h,s,entry,source,producer,context);
    facts.set(s.step_id,{ref,actual,row,scoped});
    if(scoped) continue;
    if(actual.status!=='passed' || actual.interface_result?.status==='insufficient')
      unresolved.push({step_id:s.step_id,status:actual.status,reason:actual.interface_result?.reason || actual.reason || actual.actual_result || 'Step was not verified',ref});
    for(const part of evidenceFields){
      const result=actual[part];
      if(result?.status==='failed') conflicts.push({step_id:s.step_id,expected:s.expected_result,actual:result.actual??result.reason,
        ref,evidence_path:[part],status:'awaiting-user-ruling'});
    }
  }
  for(const e of edits){
    const s=draft.steps.find(s=>s.step_id===e.step_id), fact=facts.get(e.step_id);
    if(!s || !fact) fail('Edit lacks a selected observation');
    const {ref,actual,row}=fact;
    if(e.field==='expected_result'){
      if(e.before!==s.expected_result || !nonempty(e.after)) fail('Stale expectation proposal');
      const existing=conflicts.filter(c=>c.step_id===s.step_id);
      if(!existing.length) fail('Submit the new unverified expectation as an individual review point');
      for(const conflict of existing) conflict.proposed=e.after; // Preserve the confirmed expectation.
      continue;
    }
    if(e.field==='order'){
      const i=draft.steps.indexOf(s), previous=draft.steps[i-1], prior=facts.get(previous?.step_id);
      if(!prior || e.before_step!==previous.step_id || !['observations','run_id','case_id','branch_id','attempt_ref'].every(k=>prior.ref[k]===ref[k]) ||
        row.steps.indexOf(actual)>=row.steps.findIndex(a=>a.step_id===prior.ref.step_id)) fail('Order correction lacks same-attempt chronology');
      draft.steps.splice(i-1,2,s,previous);
      if(draft.steps.some((x,j)=>x.requires?.some(id=>!draft.steps.slice(0,j).some(p=>p.step_id===id)))) fail('Order conflicts with a required arrival');
      revisions.push({step_id:s.step_id,field:e.field,before:[previous.step_id,s.step_id],after:[s.step_id,previous.step_id],ref,previous_ref:prior.ref});continue;
    }
    if(e.field==='evidence_ref'){
      const before=s.evidence_ref??null;
      if(!equal(before,e.before)) fail('Stale evidence reference');
      s.evidence_ref=ref;revisions.push({step_id:s.step_id,field:e.field,before,after:ref,ref});continue;
    }
    if(fact.scoped) fail('A scoped value cannot prove other wording');
    if(e.field!=='action' || s.action!==e.before || !nonempty(e.old_text) || s.action.split(e.old_text).length!==2 ||
      !Array.isArray(e.evidence_path) || !allowedPaths.includes(e.evidence_path.join('.')) || e.evidence_path.length!==2) fail('Invalid or stale wording correction');
    const [section,key]=e.evidence_path;
    if(actual.verification_actor!=='playwright' || section==='control' && actual.control?.gap ||
        section!=='control' && actual[section]?.status!=='passed') fail('Wording lacks observed field or readback');
    const value=actual[section]?.[key]; if(!nonempty(value)) fail('No observed text');
    s.action=s.action.replace(e.old_text,()=>value);
    revisions.push({step_id:s.step_id,field:'action',before:e.before,after:s.action,ref,evidence_path:e.evidence_path});
  }
  return {draft,revisions,conflicts,unresolved};
}
function validatePoints(points,draft,method,exploreDir,validateChrome){
  if(!Array.isArray(points)) fail('Expected individual review points');
  const ids=new Set(), steps=new Set(draft.steps.map(s=>s.step_id));
  for(const p of points){
    if(!p || !/^[a-zA-Z0-9_-]{1,80}$/.test(p.id) || typeof p.id!=='string' || ids.has(p.id) ||
       !nonempty(p.question) || !nonempty(p.step?.condition) || !nonempty(p.step?.expected_result) ||
       steps.has(p.step.step_id) || p.step.requires?.length) fail('Expected distinct, independently executable review points');
    if(method===CHROME){
      const step=p.step, spec=step.chrome;
      if(!nonempty(step.business_object) || !nonempty(step.action) ||
         !spec || spec.from_step !== undefined ||
         (spec.action==='select' && spec.target?.heading!==step.business_object) ||
         (spec.target?.selector!==undefined && spec.target.selector!==step.business_object))
        fail('Expected an exact Chrome proposal, approved target URL and scoped verification');
      validateChrome(chromePointPlan(p,draft.id,'review-proposal','review-proposal'));
    }else{
      require(path.join(exploreDir,'scripts/page_actions.cjs')).validateSteps([p.step]);
    }
    ids.add(p.id);steps.add(p.step.step_id);
  }
}
function save(file,state){
  const tmp=file+'.'+randomUUID()+'.tmp';
  fs.writeFileSync(tmp,JSON.stringify(state,null,2),{flag:'wx'});
  fs.renameSync(tmp,file); // Publish the claim before opening a page; interruption cannot grant a retry.
}
async function ownReview(file,python='python'){
  const helper=require('node:child_process').spawn(python,['-B',path.join(__dirname,'p1_review_lock.py'),file],
    {windowsHide:true,stdio:['pipe','pipe','ignore']});
  const closed=new Promise(resolve=>helper.once('close',resolve));
  await new Promise((resolve,reject)=>{
    helper.once('error',reject);
    helper.once('close',code=>reject(Error(code===3?'Review is already active':'Could not own review lock')));
    helper.stdout.once('data',data=>String(data).trim()==='READY'?resolve():reject(Error('Invalid lock response')));
  });
  return async()=>{helper.stdin.end();await closed;};
}
function acceptObservation(state, point, ref, actual){
  const unknown=actual.status==='unknown' || actual.write_state==='write_outcome_unknown';
  const anomaly=actual.findings?.find(f=>f.status==='failed') ?? actual.findings?.find(f=>f.status!=='note');
  const status=actual.status==='passed' && anomaly ? (anomaly.status==='failed'?'failed':'blocked') : actual.status;
  Object.assign(point,{status:unknown?'outcome-unknown':status,ref});
  if(anomaly) point.findings=actual.findings;
  if(actual.reason) point.reason=actual.reason;
  if(point.status==='passed'){
    const added={...point.step,evidence_ref:ref};
    state.draft.steps.push(added);
    state.revisions.push({step_id:point.step.step_id,field:'step',before:null,after:added,ref});
  }
  for(const part of evidenceFields){
    const result=actual[part];
    if(result?.status==='failed') state.conflicts.push({step_id:point.step.step_id,
      expected:point.step.expected_result,actual:result.actual??result.reason,ref,evidence_path:[part],status:'awaiting-user-ruling'});
  }
}
function chromePointPlan(point, caseId, runId, approvalRef){
  const {step,target_url}=point;
  return {run_id:runId,case_id:caseId,branch_id:caseId,attempt_ref:'1',
    target_url,approval_ref:approvalRef,steps:[{...step.chrome,
      step_id:step.step_id,intent:step.action,condition:step.condition,
      business_object:step.business_object,expected_result:step.expected_result,data:step.data}]};
}

function checkChromePlan(plan, python, chromeDir, suite){
  const raw=JSON.stringify(plan,null,2);
  const planHash=digest(raw);
  // check-plan only imports the standard library. Avoid unrelated site hooks on the approval path.
  const result=spawnSync(python??'python',['-B','-S',path.join(chromeDir,'scripts/publish.py'),
    '--suite',suite,'check-plan','--approved-sha256',planHash],{input:raw,encoding:'utf8',windowsHide:true,timeout:10000});
  if(result.error || result.status!==0) fail(result.stderr?.trim() || 'Chrome plan validation unavailable');
  return {raw,planHash};
}

function openChromePoint(dir, journal, state, point, runId, approvalRef, root, validateChrome){
  const {raw,planHash}=validateChrome(chromePointPlan(point,state.draft.id,runId,approvalRef));
  const planFile=path.join(dir,runId+'.chrome-plan.json');
  Object.assign(point,{status:'attempt-claimed',decision:'approve',run_id:runId,plan_sha256:planHash});
  state.next_action='ask-user';
  save(journal,state);
  fs.writeFileSync(planFile,raw,{flag:'wx'});
  return {execution_method:CHROME,point_id:point.id,run_id:runId,project:root,
    chrome_plan:planFile,plan_sha256:planHash};
}
function within(root,file){
  const relative=path.relative(root,file);
  return Boolean(relative) && relative!=='..' && !relative.startsWith('..'+path.sep) && !path.isAbsolute(relative);
}
function closeChromePoint(state, result, root){
  const point=state.points.find(item=>item.id===result.id);
  if(!point || point.status!=='attempt-claimed' || Boolean(result.delivery)===nonempty(result.unknown_reason))
    fail('Expected one existing Chrome claim and either its sealed delivery or an unknown-outcome reason');
  const {delivery,unknown_reason}=result;
  if(!delivery){
    Object.assign(point,{status:'outcome-unknown',reason:unknown_reason});
    return;
  }
  const observations=fs.realpathSync(delivery.observations);
  const runDirectory=path.dirname(observations);
  const runRoot=path.join(root,'运行');
  if(!within(runRoot,runDirectory) || path.dirname(runDirectory)!==runRoot ||
     ['stage_record','step_evidence'].some(key=>!within(runDirectory,fs.realpathSync(delivery[key]))))
    fail('Expected a sealed Chrome delivery in the review project run');
  const report=fs.realpathSync(delivery.report_html);
  if(report!==path.join(runDirectory,'report.html')){
    const record=read(path.join(runDirectory,'stage.json'));
    if(record.stage_id!==point.run_id || record.stage_type!==CHROME ||
       !within(path.join(root,'report'),report) || path.resolve(root,record.report_ref)!==report ||
       digest(fs.readFileSync(report))!==record.report_owner?.sha256)
      fail('Report does not match the approved stage');
  }
  const plan=fs.readFileSync(path.join(runDirectory,'chrome-plan.json'));
  if(digest(plan)!==point.plan_sha256) fail('Chrome delivery does not match the claimed plan');
  const archive=read(observations);
  const ref={observations,run_id:point.run_id,case_id:state.draft.id,branch_id:state.draft.id,
    attempt_ref:'1',step_id:point.step.step_id,observations_sha256:digest(fs.readFileSync(observations))};
  const [row]=archive.cases??[];
  if(path.basename(observations)!=='observations.json' || archive.stage!==CHROME ||
     archive.run_id!==point.run_id || archive.plan_sha256!==point.plan_sha256 || archive.cases?.length!==1 ||
     !['run_id','case_id','branch_id','attempt_ref'].every(key=>row?.[key]===ref[key]) ||
     !Array.isArray(row.steps) || row.steps.length>1)
    fail('Chrome delivery does not identify the claimed attempt');
  if(row.steps.length){
    const {actual}=evidence(ref);
    if(actual.action!==point.step.action || actual.expected_result!==point.step.expected_result ||
       actual.operation!==point.step.chrome.action ||
       (actual.status==='passed' && (actual.action_actor!=='chrome-devtools-mcp' || actual.verification_actor!=='playwright')))
      fail('Chrome delivery does not identify the approved step and its readback');
    acceptObservation(state,point,ref,actual);
  }else{
    if(row.stopped_before!==point.step.step_id || !nonempty(row.reason)) fail('Chrome delivery lacks an attributable stop');
    Object.assign(point,{status:'blocked',reason:row.reason});
  }
  point.delivery=delivery;
}
async function reviewP1({p1_handoff,edits,points,decisions={},page,PlaywrightAgent,python,agentOptions,maskSelectors,captureUnknown,reviewPage,repairPage,
  suite=process.env.UI_TEST_SUITE || path.resolve(__dirname,'../../ui-test'),
  exploreDir=producerPath(suite,'explore'),chromeDir=producerPath(suite,'explore-chrome'),approval_ref,chrome_result}){
  const context={suite,python};
  const file=fs.realpathSync(p1_handoff),original=fs.readFileSync(file),h=JSON.parse(original);
  if(h.schema!=='ui-test.p1-handoff.v1' || h.draft?.status!=='complete' || path.basename(file)!=='p1-handoff.json' ||
    path.basename(path.dirname(path.dirname(file)))!=='P1评审') fail('Expected a completed P1 handoff');
  const dir=path.dirname(file),root=path.dirname(path.dirname(dir)),reviewId=path.basename(dir);
  const journal=path.join(dir,'p1-review.json'), lock=path.join(dir,'.review-lock');
  const method=h.execution_method??MIDSCENE; // Earlier Midscene producers omitted the marker.
  if(![MIDSCENE,'explore-midscene',CHROME].includes(method)) fail('Unknown P1 exploration execution method');
  // A failed P0 observation is useful history, never the proof for a new read.
  for(const entry of h.entries){
    const ref=entry.prior_ref;
    if(!ref) continue;
    if(!['run_id','attempt_ref','branch_id','observations','observations_sha256'].every(k=>ref[k]===h.p0[k]) ||
        ref.case_id!==h.p0.id || !entry.p0_step_ids.includes(ref.step_id) ||
        evidence(ref).archive.stage!==ref.stage) fail('Prior observation outside handoff scope');
  }
  const hash=digest(original);
  const validateChrome=plan=>checkChromePlan(plan,python,chromeDir,suite);
  const release=await ownReview(lock,python);
  try{
    let state;
    if(fs.existsSync(journal)){
      state=read(journal);
      for(const entry of h.entries){
        if(entry.p0_ref?.stage && (!entry.current_ref || entry.p0_ref.scope))
          checkReference(h,h.draft.steps.find(s=>s.step_id===entry.step_id),entry,evidence(entry.p0_ref),
            method===CHROME?chromeDir:exploreDir,context);
      }
      if(!equal(state.entries,h.entries) || state.source_sha256!==hash || edits!==undefined && !equal(edits,state.edits) ||
        points!==undefined && !equal(points,state.proposals)) fail('Review proposals and source handoff are frozen');
    }else{
      if(Object.keys(decisions).length) fail('Present the individual review questions before recording decisions');
      validatePoints(points??[],h.draft,method,exploreDir,validateChrome);
      const revision=revise(h,edits??[],reviewId,method===CHROME?chromeDir:exploreDir,context);
      state={schema:'ui-test.p1-review.v1',source_sha256:hash,approval:h.approval,stop:h.stop,source_handoff:file,entries:h.entries,edits:edits??[],proposals:points??[],...revision,
        points:(points??[]).map(point=>({...point,status:'awaiting-decision',ref:null}))};
    }
    if(method===CHROME)
      state.unresolved=[...state.unresolved.filter(item=>!item.current_anomaly),...currentIssues(h)];
    state.execution_method=method===CHROME?CHROME:'explore-midscene';
    if(chrome_result!==undefined){
      if(method!==CHROME || !chrome_result || Object.keys(decisions).length) fail('Submit a Chrome result separately from new decisions');
      closeChromePoint(state,chrome_result,root);
    }
    const answers=Object.entries(decisions);
    if(answers.some(([id,a])=>!state.points.some(p=>p.id===id) || !['approve','defer'].includes(a))) fail('Unknown point or decision');
    for(const [id,answer] of answers){
      const p=state.points.find(p=>p.id===id);
      if(answer==='defer' && p.status==='awaiting-decision') Object.assign(p,{status:'deferred',decision:'defer'});
    }
    const approved=answers.filter(([id,answer])=>answer==='approve' &&
      state.points.some(p=>p.id===id && ['awaiting-decision','deferred'].includes(p.status)));
    if(method===CHROME && approved.length>1) fail('Approve at most one new Chrome action per dispatch');
    let exploration_handoff;
    for(const [id] of approved){
      if(state.points.some(p=>['attempt-claimed','outcome-unknown'].includes(p.status))) break;
      const p=state.points.find(p=>p.id===id);
      const runId='review-'+digest(JSON.stringify([reviewId,id,hash])).slice(0,32);
      if(method===CHROME){
        if(!nonempty(approval_ref)) fail('Supply the exact approval reference for this Chrome action');
        const {checkProposal}=require(path.join(chromeDir,'scripts/p1_exploration.cjs'));
        const stop=checkProposal(root,h.p0,p.step,p.target_url,approval_ref,context);
        if(stop){
          state.stop=stop;
          Object.assign(p,{status:'blocked',reason:stop.reason});
          break;
        }
        exploration_handoff=openChromePoint(dir,journal,state,p,runId,approval_ref,root,validateChrome);
        break;
      }
      const {checkProposal,reserveWrites}=require(path.join(exploreDir,'scripts/p1_exploration.cjs'));
      const stop=checkProposal(root,h.p0,p.step,p.target_url ?? h.draft.target_url);
      if(stop){
        state.stop=stop;
        Object.assign(p,{status:'blocked',reason:stop.reason});
        break;
      }
      if(!page?.context || p.step.operation.startsWith('ai') && typeof PlaywrightAgent!=='function') fail('Supply an authorized stage page and required agent');
      Object.assign(p,{status:'attempt-claimed',decision:'approve',run_id:runId});save(journal,state);
      reserveWrites(dir,runId,p.target_url ?? h.draft.target_url,[p.step],true);
      let delivery;
      try{
        delivery=await require(path.join(exploreDir,'scripts/exploration_stage.cjs')).runExplorationStage({
          outputRoot:root,runId,cases:[{id:h.draft.id,steps:[p.step],usesStagePage:true,maskSelectors,captureUnknown}],
          page,PlaywrightAgent,python,agentOptions,reviewPage,repairPage});
      }catch(err){
        if(!err.delivery){Object.assign(p,{status:'outcome-unknown',reason:'Stage did not return an archive'});save(journal,state);break;}
        delivery=err.delivery;
      }
      const ref={observations:delivery.observations,run_id:runId,case_id:h.draft.id,branch_id:h.draft.id,attempt_ref:'1',step_id:p.step.step_id};
      let actual;
      try{
        ref.observations_sha256=digest(fs.readFileSync(ref.observations));
        const fact=evidence(ref);
        if(fact.archive.stage!==MIDSCENE) fail('Expected Midscene evidence');
        actual=fact.actual;
      }catch{
        Object.assign(p,{status:'outcome-unknown',observations:delivery.observations,reason:'No uniquely attributable archived step'});
        save(journal,state);break;
      }
      acceptObservation(state,p,ref,actual);
      save(journal,state);
      if(p.status!=='passed') break; // A subsequent approved action cannot assume a safe page after a stop.
    }
    state.questions=state.points.filter(p=>p.status==='awaiting-decision').map(({id,question,step,target_url})=>({
      id,question,condition:step.condition,action:step.action,expected_result:step.expected_result,...(target_url && {target_url})
    }));
    state.next_action=state.stop || state.questions.length || state.conflicts.length || state.unresolved.length || state.points.some(p=>['attempt-claimed','outcome-unknown','blocked','failed'].includes(p.status))?'ask-user':'deliver';
    save(journal,state);
    return {...state,review_file:journal,...(exploration_handoff && {next_action:'explore',exploration_handoff})};
  }finally{await release();}
}
if(require.main===module){
  (async()=>{
    const [request,python,exploreDir]=process.argv.slice(2);
    const {p1_handoff,edits,points,decisions,approval_ref,chrome_result}=read(request);
    const result=await reviewP1({p1_handoff,edits,points,decisions,approval_ref,chrome_result,python,exploreDir});
    process.stdout.write(JSON.stringify(result)+'\n');
  })().catch(error=>{process.stderr.write(error.message+'\n');process.exitCode=2;});
}
module.exports={reviewP1};
