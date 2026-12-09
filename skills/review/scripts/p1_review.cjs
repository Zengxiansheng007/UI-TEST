/** Offline revision of the frozen P1 handoff; an explicit decision is required for new actions. */
const fs=require('node:fs'), path=require('node:path');
const {isDeepStrictEqual:equal}=require('node:util');
const {createHash,randomUUID}=require('node:crypto');
const read=file=>JSON.parse(fs.readFileSync(file,'utf8'));
const fail=message=>{throw Error(message);};
const nonempty=s=>typeof s==='string' && !!s.trim();
const digest=data=>createHash('sha256').update(data).digest('hex');
function evidence(ref){
  if(!ref || !path.isAbsolute(ref.observations) || path.basename(ref.observations)!=='observations.json') fail('Invalid evidence archive');
  const original=fs.readFileSync(ref.observations);
  if(ref.observations_sha256 && digest(original)!==ref.observations_sha256) fail('Evidence original changed');
  const archive=JSON.parse(original);
  const rows=archive.cases?.filter(r=>['run_id','case_id','branch_id','attempt_ref'].every(k=>r[k]===ref[k]));
  const steps=rows?.[0]?.steps.filter(s=>s.step_id===ref.step_id);
  if(!['midscene','explore-chrome'].includes(archive.stage) || archive.run_id!==ref.run_id || rows?.length!==1 || steps?.length!==1) fail('Evidence identity mismatch');
  return {row:rows[0],actual:steps[0]};
}
const allowedPaths=['control.label','control.name','control.id','readback.actual','page_result.actual'];
function revise(h,edits,reviewId){
  const draft=structuredClone(h.draft), revisions=[],conflicts=[],unresolved=[];
  const facts=new Map();
  for(const s of draft.steps){
    const entry=h.entries.find(e=>e.step_id===s.step_id) || fail('Missing handoff entry');
    const ref=entry.current_ref || entry.p0_ref;
    if(!ref){
      unresolved.push({step_id:s.step_id,reason:'No executed step evidence',classification:entry.classification,status:'not-executed',ref:null});
      continue;
    }
    if(entry.current_ref ? (ref.case_id!==draft.id || ref.step_id!==s.step_id || ref.run_id!==reviewId) :
      (!['run_id','attempt_ref','branch_id','observations'].every(k=>ref[k]===h.p0[k]) || ref.case_id!==h.p0.id ||
      !entry.p0_step_ids.includes(ref.step_id))) fail('Reference outside handoff scope');
    const {actual,row}=evidence(ref); facts.set(s.step_id,{ref,actual,row});
    if(actual.status!=='passed' || actual.interface_result?.status==='insufficient')
      unresolved.push({step_id:s.step_id,status:actual.status,reason:actual.interface_result?.reason || actual.reason || actual.actual_result || 'Step was not verified',ref});
    for(const part of ['readback','control_result','page_result','interface_result']){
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
function validatePoints(points,draft){
  if(!Array.isArray(points)) fail('Expected individual review points');
  const ids=new Set(), steps=new Set(draft.steps.map(s=>s.step_id));
  for(const p of points){
    if(!p || !/^[a-zA-Z0-9_-]{1,80}$/.test(p.id) || typeof p.id!=='string' || ids.has(p.id) ||
       !nonempty(p.question) || !nonempty(p.step?.condition) || !nonempty(p.step?.expected_result) ||
       steps.has(p.step.step_id) || p.step.requires?.length) fail('Expected distinct, independently executable review points');
    require('../../explore/scripts/page_actions.cjs').validateSteps([p.step]);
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
async function reviewP1({p1_handoff,edits,points,decisions={},page,PlaywrightAgent,python,agentOptions,maskSelectors,captureUnknown}){
  const file=fs.realpathSync(p1_handoff),h=read(file);
  if(h.schema!=='ui-test.p1-handoff.v1' || h.draft?.status!=='complete' || path.basename(file)!=='p1-handoff.json' ||
    path.basename(path.dirname(path.dirname(file)))!=='P1评审') fail('Expected a completed P1 handoff');
  const dir=path.dirname(file),root=path.dirname(path.dirname(dir)),reviewId=path.basename(dir);
  const journal=path.join(dir,'p1-review.json'), lock=path.join(dir,'.review-lock');
  const hash=digest(fs.readFileSync(file));
  const release=await ownReview(lock,python);
  try{
    let state;
    if(fs.existsSync(journal)){
      state=read(journal);
      if(state.source_sha256!==hash || edits!==undefined && !equal(edits,state.edits) ||
        points!==undefined && !equal(points,state.proposals)) fail('Review proposals and source handoff are frozen');
    }else{
      if(Object.keys(decisions).length) fail('Present the individual review questions before recording decisions');
      validatePoints(points??[],h.draft);
      const revision=revise(h,edits??[],reviewId);
      state={schema:'ui-test.p1-review.v1',source_sha256:hash,source_handoff:file,entries:h.entries,edits:edits??[],proposals:points??[],...revision,
        points:(points??[]).map(({id,question,step})=>({id,question,step,status:'awaiting-decision',ref:null}))};
    }
    const answers=Object.entries(decisions);
    if(answers.some(([id,a])=>!state.points.some(p=>p.id===id) || !['approve','defer'].includes(a))) fail('Unknown point or decision');
    for(const [id,answer] of answers){
      const p=state.points.find(p=>p.id===id);
      if(answer==='defer' && p.status==='awaiting-decision') p.status='deferred';
    }
    for(const [id,answer] of answers){
      const p=state.points.find(p=>p.id===id);
      if(!['awaiting-decision','deferred'].includes(p.status)) continue; // Even failed and uncertain attempts retain their claim.
      if(answer==='defer') continue;
      if(!page?.context || p.step.operation.startsWith('ai') && typeof PlaywrightAgent!=='function') fail('Supply an authorized stage page and required agent');
      const runId='review-'+digest(JSON.stringify([reviewId,id,hash])).slice(0,32);
      Object.assign(p,{status:'attempt-claimed',run_id:runId});save(journal,state);
      let delivery;
      try{
        delivery=await require('../../explore/scripts/exploration_stage.cjs').runExplorationStage({
          outputRoot:root,runId,cases:[{id:h.draft.id,steps:[p.step],usesStagePage:true,maskSelectors,captureUnknown}],
          page,PlaywrightAgent,python,agentOptions});
      }catch(err){
        if(!err.delivery){Object.assign(p,{status:'outcome-unknown',reason:'Stage did not return an archive'});save(journal,state);break;}
        delivery=err.delivery;
      }
      const ref={observations:delivery.observations,run_id:runId,case_id:h.draft.id,branch_id:h.draft.id,attempt_ref:'1',step_id:p.step.step_id};
      let actual;
      try{({actual}=evidence(ref));}catch{
        Object.assign(p,{status:'outcome-unknown',observations:delivery.observations,reason:'No uniquely attributable archived step'});
        save(journal,state);break;
      }
      Object.assign(p,{status:actual.status,ref});
      if(actual.status==='passed'){
        const added={...p.step,evidence_ref:ref};
        state.draft.steps.push(added);
        state.revisions.push({step_id:p.step.step_id,field:'step',before:null,after:added,ref});
      }
      for(const part of ['readback','page_result','interface_result']){
        const result=actual[part];
        if(result?.status==='failed') state.conflicts.push({step_id:p.step.step_id,expected:p.step.expected_result,actual:result.actual??result.reason,ref,evidence_path:[part],status:'awaiting-user-ruling'});
      }
      save(journal,state);
      if(actual.status!=='passed') break; // A subsequent approved action cannot assume a safe page after a stop.
    }
    state.questions=state.points.filter(p=>p.status==='awaiting-decision').map(({id,question,step})=>({id,question,condition:step.condition,action:step.action,expected_result:step.expected_result}));
    state.next_action=state.questions.length || state.conflicts.length || state.unresolved.length || state.points.some(p=>['attempt-claimed','outcome-unknown','blocked','failed'].includes(p.status))?'ask-user':'deliver';
    save(journal,state);return {...state,review_file:journal};
  }finally{await release();}
}
module.exports={reviewP1};
