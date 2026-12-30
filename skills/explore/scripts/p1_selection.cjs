'use strict';
// Only the Midscene entry consumes this decision. A historical fact, a
// permission for an effect and a request to test a new goal are independent.
const fs=require('node:fs'),path=require('node:path');
const {createHash}=require('node:crypto');
const {isDeepStrictEqual:equal}=require('node:util');
const {sameIntent,evidenceScope,writeAction}=require('./p1_facts.cjs');
const {requirements,userTurn,audit,p1Sources,fieldSource,fieldDuration}=require('./first_consent.cjs');
const digest=value=>createHash('sha256').update(JSON.stringify(value)).digest('hex');
const text=s=>typeof s==='string' && !!s.trim();

function original(step,entry,context) {
  if (step.result_checks) return entry.prior_ref?.scope?.native && !entry.unavailable ? entry.prior_ref.step_id : undefined;
  if (entry.p0_step_ids.length!==1) return;
  const [id]=entry.p0_step_ids;
  const matches=context.plan.filter(s=>s.step_id===id);
  if (matches.length!==1) return;
  const [planned]=matches;
  const chrome=context.route==='explore-chrome';
  const source=chrome?{...planned,action:planned.intent}:planned;
  if (!sameIntent(source,step) || !['business_object','object_id','data','value'].every(k=>equal(source[k],step[k])) ||
      !text(step.business_object) || (chrome ? planned.action : planned.operation)!==step.operation ||
      !equal(chrome?planned.verify:planned.observe,step.observe) || !equal(planned.expect,step.expect) ||
      !chrome && !equal(planned.target,step.target)) return;
  const actual=context.row.steps.filter(s=>s.step_id===id);
  if (actual.length>1) return;
  if (actual.length && !entry.p0_ref) {
    const {observations,observations_sha256,route,plan_sha256,row}=context;
    entry.prior_ref={observations,observations_sha256,stage:route,plan_sha256,step_id:id,
      run_id:row.run_id,case_id:row.case_id,branch_id:row.branch_id,attempt_ref:row.attempt_ref,
      scope:evidenceScope(planned,actual[0],context,step)};
  }
  return id;
}

const readOnly=s=>!writeAction(s) && !s.autosave && !s.write_guard && !s.takeover &&
  s.permission?.effect==='read' && (['read','aiQuery'].includes(s.operation) ||
    s.phase==='preparation' && ['goto','click','aiTap'].includes(s.operation) &&
    ['r0-read-only','r1-read-only-authenticated'].includes(s.risk_level));

// A free-standing answer cannot grant a field. Match the task's recorded
// combination, the user turn and the exact field value before projecting it.
function recordedAnswer(consent,outputRoot,runId) {
  const {task_id,instruction,answer}=consent;
  if(!userTurn(answer) || answer.status==='deny') return [];
  const {history}=audit(outputRoot,task_id,runId);
  if(!history.some(r=>r.event?.kind==='business' && r.event.ref===answer.question_ref)) return [];
  return history.findLast(r=>r.instruction_ref===instruction.ref &&
    r.answer_ref===answer.ref && r.decisions)?.decisions??[];
}

function grantFor(required,instruction,answer,recorded,old,project,offered) {
  const id=Object.hasOwn(instruction.decisions??{},required.step_id) ? required.step_id : old??required.step_id;
  const prior=recorded.find(d=>d.step_id===id && d.allowed);
  // Compare one live combination. Never borrow individual fields from other grants.
  const baseline=project?.baseline(required.scope,offered);
  if(offered?.base_ref && !baseline) throw Error('P1 question changed');
  const inherited=new Set();
  const given=instruction.decisions?.[id];
  const sources=Object.create(null),missing=[];
  for(const [key,value] of Object.entries(required.scope)){
    const source=fieldSource(given,key,required.scope,instruction.ref,baseline);
    if(source) {
      sources[key]=source;
      if(!Object.hasOwn(given??{},key)) inherited.add(key);
    }
    else if(prior && prior.scope.effect===required.scope.effect && prior.sources[key]===answer.ref && prior.scope[key]===value &&
            answer.decisions?.[id]?.[key]===value) sources[key]=answer.ref;
    else missing.push(key);
  }
  return {missing,sources,baseline,inherited};
}

// A choice is not a grant. A partial reply can narrow a single active
// project grant, but cannot dispatch the requested combination.
function applyReply(plan,reply,project,task,runId,instruction,sources) {
  const {step_id,scope}=plan.required;
  const missing=[],temporary=new Set();
  for(const key of plan.missing) {
    const term=fieldDuration(reply,step_id,key);
    if(!term || !fieldSource(reply.permissions?.[step_id],key,scope,reply.ref)) {
      missing.push(key);
      continue;
    }
    sources[key]=reply.ref;
    if(term==='task') temporary.add(key);
  }
  if(missing.length && missing.length<plan.missing.length && plan.baseline &&
      !project.withdrawn(scope)) {
    project.record({step_id,scope,sources,missing,allowed:false},task,runId,instruction.duration,temporary,plan.baseline);
  }
  return {complete:!missing.length,temporary:[...temporary]};
}

function planSelection({stage,draft,entries,context,unsafeStep,outputRoot,runId,directory,p0}) {
  const {consent,p1_answer:reply}=stage;
  const {instruction,task_id}=consent??{};
  const steps=draft.steps,selected=new Set(),decisions=Object.create(null),items=[],goals=[];
  const approval={step_ids:[],question_count:0,answers:{}};
  const plans=new Map();
  let stop;
  const authorized=userTurn(instruction) && text(task_id) && [undefined,'explore'].includes(instruction.mode);
  const project=authorized && instruction.mode==='explore' ? require('./project_consent.cjs').projectConsent(outputRoot,task_id) : null;
  if(project && ![undefined,'project','task'].includes(instruction.duration)) throw Error('E_CONSENT_DURATION');
  const requested=Object.create(null);
  const scope=authorized?requirements([{steps,original_case:require('./p1_facts.cjs').sourceCase(draft,steps)}]):[];
  const recorded=authorized?recordedAnswer(consent,outputRoot,runId):[];
  const request={draft,p0,task_id,instruction,answer:consent?.answer?.ref,runId,source:context.observations_sha256};
  const requestRef=digest(request);
  // Pin by the full request, independently of changes in the ranking of
  // live grants. An empty binding means that no comparison was offered.
  const log=authorized && audit(outputRoot,task_id,runId);
  const offered=project && !fs.existsSync(directory) &&
    log.history.find(r=>r.event?.p1_request===requestRef)?.event.bases;
  const bases=Object.create(null);
  const fieldSources=Object.create(null),temporary=Object.create(null);
  const predecessors=new Set(steps.flatMap(s=>s.requires??[]));
  for(const [i,step] of steps.entries()){
    const id=step.step_id,entry=entries[i];
    const old=original(step,entry,context);
    const {missing,sources,baseline,inherited}=authorized?grantFor(scope[i],instruction,consent.answer,recorded,old,project,offered?.[id]):{missing:[]};
    bases[id]=baseline ? {base_ref:baseline.id} : {};
    const target=instruction?.requested?.[id] ?? (old && instruction?.requested?.[old]);
    const inTask=(!scope[i]?.business_object || target?.business_object===scope[i].business_object) &&
      (!project || Object.entries(scope[i].scope).every(([key,value])=>target?.[key]===value));
    fieldSources[id]=sources;
    const group=new Set((step.requires??[]).flatMap(key=>[...plans.get(key).group]));
    group.add(id);
    plans.set(id,{step,entry,group,missing,required:scope[i],baseline,inherited,inTask});
    if (entry.classification==='reference') continue;
    if (entry.unavailable || !authorized || scope[i].materials.length || step.evidence_required==='error-free-process' ||
        ['case-version-mismatch','review-history-conflict','review-history-unverified','process-monitoring-gap','process-not-proven'].includes(entry.reason)){
      entry.selection='unavailable';
      entry.missing=scope[i]?.materials??['user_instruction'];
      continue;
    }
    if (predecessors.has(id) && step.phase==='preparation') continue;
    const groupSteps=steps.filter(s=>group.has(s.step_id));
    const danger=unsafeStep(groupSteps,group,context);
    const blocked=groupSteps.find(s=>s!==step && (!readOnly(s) || plans.get(s.step_id).entry.selection==='unavailable'));
    if (danger || blocked){
      entry.selection='unsafe-arrival';
      stop??=danger??{step_id:blocked.step_id,reason:'prior-write-or-unsafe-arrival'};
      continue;
    }
    const needed=groupSteps.map(s=>plans.get(s.step_id)).filter(p=>p.missing.length)
      .map(p=>({step_id:p.step.step_id,missing:p.missing,purpose:p.required.purpose,
        scope:Object.fromEntries(p.missing.map(key=>[key,p.required.scope[key]])),
        ...(p.baseline && {base_ref:p.baseline.id}),
        duration:project && instruction.duration!=='task' && p.baseline?.duration!=='task'?'project':task_id}));
    const automatic=old && readOnly(step) && !needed.length && groupSteps.every(s=>plans.get(s.step_id).inTask);
    if(!automatic) items.push({step_id:id,condition:step.condition,action:step.action,expected_result:step.expected_result,
      requires:[...group].filter(key=>key!==id),scope:needed.find(p=>p.step_id===id)?.scope??{},missing,permissions:needed,
      ...(step.business_object && {business_object:step.business_object}),
      reason:old?'authorization-or-action-change':'new-goal'});
    goals.push({step,entry,group,automatic});
  }
  const ref=digest({...request,items});
  const handoff=path.join(directory,'p1-handoff.json');
  if (fs.existsSync(directory)) {
    if (fs.realpathSync(directory)!==directory || !fs.existsSync(handoff) || fs.realpathSync(handoff)!==handoff)
      throw Error('P1 review already reserved or incomplete');
    const prior=JSON.parse(fs.readFileSync(handoff));
    // The accepted delta itself changes the live baseline. Reopen only the
    // same sealed request and answer, without selecting or dispatching again.
    const same=prior.approval?.request_ref ? prior.approval.request_ref===requestRef : prior.approval?.selection_ref===ref;
    if(!same || reply && prior.approval.answer_sha256!==digest(reply))
      throw Error('P1 request changed');
    return {pending:{p1_handoff:handoff,next_action:'review'}};
  }
  approval.selection_ref=ref;
  approval.request_ref=requestRef;
  if(!items.length && fs.existsSync(directory+'.question.json')) throw Error('P1 question changed');
  if(items.length){
    const question={ref,kind:'business',reason:'P1 新增目标与许可差异',items};
    const file=directory+'.question.json';
    const first=!fs.existsSync(file);
    if(first){
      if(reply) throw Error('Present the P1 question before answering');
      fs.writeFileSync(file,JSON.stringify(question),{flag:'wx'});
      log.record({ref,kind:question.kind,reason:question.reason,p1_request:requestRef,bases});
    }else if(fs.realpathSync(file)!==file || !equal(JSON.parse(fs.readFileSync(file)),question)){
      throw Error('P1 question changed');
    }
    if(!reply) return {pending:{next_action:'ask-user',entries,question:first?question:null,question_file:file}};
    if(!userTurn(reply) || reply.question_ref!==ref || !reply.decisions ||
        ['deny','defer','timeout'].includes(reply.status) ||
        Object.entries(reply.decisions).some(([id,choice])=>!items.some(s=>s.step_id===id) ||
          !['approve','deny','defer'].includes(choice))) throw Error('Invalid P1 decision');
    Object.assign(approval,{question_count:1,question_file:file,approval_ref:reply.ref,answer_sha256:digest(reply)});
    approval.answers=Object.fromEntries(items.map(({step_id:id})=>[id,reply.decisions[id]??'unanswered']));
  } else if(reply) throw Error('Unexpected P1 decision');
  for(const {step,entry,group,automatic} of goals){
    const answer=approval.answers[step.step_id];
    if(!automatic && answer!=='approve'){entry.selection=answer;continue;}
    const members=[...group].map(id=>plans.get(id));
    if(members.some(({step:s})=>Object.hasOwn(approval.answers,s.step_id) && approval.answers[s.step_id]!=='approve')){
      entry.selection='unselected-prerequisite';continue;
    }
    for(const plan of members) {
      const id=plan.step.step_id;
      plan.resolution??=applyReply(plan,reply,project,task_id,runId,instruction,fieldSources[id]);
      temporary[id]=plan.resolution.temporary;
    }
    if(members.some(plan=>!plan.resolution.complete)){
      entry.selection='missing-permission';continue;
    }
    entry.selection=automatic?'original-gap':'user-selected';
    for(const {step:s,required} of members){
      selected.add(s.step_id);
      const plan=plans.get(s.step_id);
      if(project) requested[s.step_id]=required.business_object
        ? {...required.scope,business_object:required.business_object} : required.scope;
      // Let the stage re-read a durable grant immediately before dispatch.
      // Reusing a project decision never manufactures a new explicit one.
      const explicit=Object.entries(required.scope).filter(([key])=>!plan.inherited.has(key));
      if(explicit.length) decisions[s.step_id]=Object.fromEntries(explicit);
      plan.entry.permission_sources=fieldSources[s.step_id];
    }
  }
  approval.step_ids=steps.filter(s=>selected.has(s.step_id)).map(s=>s.step_id);
  const reviewKey=digest([p0.run_id,p0.id,p0.branch_id,p0.attempt_ref,draft.id,draft.version]);
  return {selected,approval,stop,reviewKey,consent:{...consent,[p1Sources]:{sources:fieldSources,temporary,bases},instruction:{...instruction,decisions,...(project && {requested})}}};
}
// This internal phase marker cannot be set by a JSON case or a repair packet.
module.exports={planSelection,reviewKey:Symbol('P1 review')};
