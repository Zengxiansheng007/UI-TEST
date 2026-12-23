'use strict';
// Both the selected workflow and the independent stage assess the same concrete steps.
// The caller supplies user-turn references separately from all page and case material.
const fs = require('node:fs');
const path = require('node:path');
const {createHash} = require('node:crypto');
const {isDeepStrictEqual} = require('node:util');
const hash = text => createHash('sha256').update(text).digest('hex');
const present = x => typeof x === 'string' && !!x.trim();
const common = ['project','environment','entry','account','role','module','effect','count','object'];
const model = ['provider','model','fallback','proxy','destination','cost','viewport','data'];

function requirements(cases) {
  const seen = new Set();
  return cases.flatMap(item => {
    if (!item.steps?.length || item.run) throw Error('E_CONSENT_PLAN');
    return item.steps.map(step => {
      const {step_id, permission = {}, operation} = step;
      if (!present(step_id) || seen.has(step_id)) throw Error('E_CONSENT_IDENTITY');
      seen.add(step_id);
      const fields = permission.effect==='read' ? common.filter(key=>key!=='count') : [...common];
      if (['publish','send'].includes(permission.effect) || permission.recipients !== undefined)
        fields.push('recipients');
      if (operation.startsWith('ai') || item.original_case?.version==='1.3' || step.native_verification===true) {
        fields.push(...model);
        if (Object.hasOwn(permission,'reasoning_effort') || Object.hasOwn(permission,'service_tier'))
          fields.push('reasoning_effort','service_tier');
      }
      fields.push('recovery','delivery');
      const scope = Object.fromEntries(fields.map(key => [key, permission[key] ?? null]));
      const materials = fields.filter(key => key === 'count' ? scope.count !== 1 : !present(scope[key]));
      const write = step.observe?.write;
      const verb = typeof write === 'string' ? write : write?.effect;
      const effect = ({insert:'create',update:'edit'})[verb] || verb;
      if (effect && scope.effect !== effect && !materials.includes('effect')) materials.push('effect');
      // Only an explicit, finite set authorizes distinct test data. Never infer
      // a pattern from a prior title, the plan, or a previous successful run.
      const grouped = typeof scope.object==='string' && scope.object.startsWith('set:');
      if (grouped) {
        const objects = JSON.parse(scope.object.slice(4));
        if (!Array.isArray(objects) || !objects.every(present) || !objects.includes(step.business_object))
          throw Error('E_CONSENT_EFFECT');
      }
      if (!grouped && step.business_object && scope.object && step.business_object !== scope.object ||
          step.observe?.write && scope.effect === 'read' ||
          operation === 'read' && scope.effect !== 'read')
        throw Error('E_CONSENT_EFFECT');
      return {step_id, scope, materials, purpose:step.action, ...(grouped && {business_object:step.business_object})};
    });
  });
}

const p1Sources = Symbol('verified P1 field sources');
const userTurn = turn => turn?.source === 'user' && present(turn.ref) && present(turn.text);

// An explicit mismatch overrides an older field value. Only a verified
// answer on the current request may supply a replacement.
function fieldSource(given,key,scope,ref,prior) {
  const value=scope[key];
  if (key==='count' && Object.hasOwn(given??{},'effect') && given.effect!==scope.effect) return;
  if (given?.[key]===value) return ref;
  if ((key==='effect' || key==='count') && prior?.scope.effect!==scope.effect) return;
  if (!Object.hasOwn(given??{},key) && prior?.scope[key]===value) return prior.sources[key];
}
function fieldDuration(answer,step_id,key) {
  const choice=answer.choices?.[step_id]?.[key] ?? answer.duration ?? 'project';
  if (['project','task'].includes(choice)) return answer.duration==='task'?'task':choice;
}

function audit(outputRoot, task_id, run_id) {
  const root = fs.realpathSync(outputRoot);
  let dir = root;
  for (const part of ['临时','workflow','midscene-consent']) {
    dir = path.join(dir,part);
    if (fs.existsSync(dir)) {
      if (fs.lstatSync(dir).isSymbolicLink() || !fs.statSync(dir).isDirectory()) throw Error('E_CONSENT_PATH');
    } else fs.mkdirSync(dir);
  }
  const file = path.join(dir,hash(task_id)+'.jsonl');
  if (fs.existsSync(file) && !fs.lstatSync(file).isFile()) throw Error('E_CONSENT_PATH');
  const history = fs.existsSync(file) ? fs.readFileSync(file,'utf8').trim().split('\n').map(line=>JSON.parse(line)) : [];
  // A later entry must not turn a lost task ledger into a fresh budget.
  if (history.some(row=>row.task_id!==task_id) ||
      !history.some(row=>row.instruction_ref) &&
      ['.attempts','.inputs','.request-lock'].some(suffix=>fs.existsSync(file+suffix)))
    throw Error('E_CONSENT_JOURNAL');
  const counts = {host:0,system:0,captcha:0,adjudication:0,business:0};
  const interruptions = [];
  const waiting = new Set();
  function append(data) {
    const row = {...data,task_id,run_id,at:new Date().toISOString()};
    fs.appendFileSync(file,JSON.stringify(row)+'\n');
    history.push(row);
  }
  function event({kind,ref,reason}) {
    if (!Object.hasOwn(counts,kind)) return false;
    if (!present(ref) || !present(reason)) throw Error('E_CONSENT_EVENT');
    const prior = interruptions.find(item=>item.ref===ref);
    if (prior) {
      if (prior.kind!==kind || prior.reason!==reason) throw Error('E_CONSENT_CONFLICT');
      return false;
    }
    counts[kind]++;
    interruptions.push({kind,ref,reason});
    return true;
  }
  function hold(item) {
    if (item.pending === true) waiting.add(item.ref);
    if (item.pending === false) waiting.delete(item.ref);
  }
  for (const row of history) if (row.event) {
    event(row.event);
    hold(row.event);
  }
  return {file,history,append,counts,interruptions,waiting,record(item) {
    if (!Object.hasOwn(counts,item.kind)) return false;
    const first = event(item);
    const before = waiting.has(item.ref);
    hold(item);
    if (first || waiting.has(item.ref)!==before) append({event:item});
    return first;
  }};
}

// A task can span decisions, runs, model routes and fresh execution packages.
function requestBudget(history,...limits) {
  let model_calls,used=0;
  function constrain(value) {
    if (value===undefined) return;
    if (!Number.isSafeInteger(value) || value<0) throw Error('E_CONSENT_MODEL_LIMIT');
    model_calls=model_calls===undefined?value:Math.min(model_calls,value);
  }
  limits.forEach(constrain);
  for (const row of history) {
    constrain(row.model_calls);
    if (row.model_event==='attempt') used++;
  }
  return {model_calls,used};
}

// The scope comes from requirements() in a fixed field order. A finite
// set also needs the concrete business object selected for this action.
const scopeKey=({scope,business_object})=>JSON.stringify([scope,business_object]);

// Only carry stop conditions between plans. A grant ID can invalidate
// a later match, but cannot answer a question or supply a field value.
function rememberRestriction(rules,row,d,planRef) {
  const key=scopeKey(d);
  if (!rules.has(key)) rules.set(key,{stops:new Map(),approved:new Set(),held:new Set()});
  const rule=rules.get(key);
  if (d.allowed || d.status==='interrupted' && !d.missing.length) rule.bound??=d.project_ref;
  rule.revoked??=d.revoked_by;
  if (d.allowed && d.project_ref) rule.approved.add(d.step_id);
  // A complete instruction can be paused before the first project record.
  // Remember only the step identity, never an answer supplied during a hold.
  if (row.held && d.status==='interrupted' && !d.missing.length && d.absent?.length===0 &&
      Object.keys(d.scope).every(key=>d.sources?.[key]===row.instruction_ref))
    rule.held.add(d.step_id);
  if (!row.plan_ref || row.plan_ref===planRef) return;
  if (d.allowed) rule.stops.delete(d.step_id);
  else if (['deny','defer','pending','partial','timeout'].includes(d.status))
    rule.stops.set(d.step_id,{blocked_by_plan:row.plan_ref,status:d.status,missing:d.missing});
  else if (row.held && d.missing.length && !rule.stops.has(d.step_id))
    rule.stops.set(d.step_id,{blocked_by_plan:row.plan_ref,status:'pending',missing:d.missing});
}

// A task can have an effective decision without any question. Keep its
// binding through a pause, but never use a journal entry to grant access.
function planDecisions(history,planRef,instruction,items) {
  const previous=new Map(), restrictions=new Map();
  if (!planRef) return {previous,restrictions};
  for (const row of history) {
    if (!row.decisions || row.instruction_ref!==instruction.ref) continue;
    for (const d of row.decisions)
      if (!d.excluded && !d.blocked_by_plan) rememberRestriction(restrictions,row,d,planRef);
    if (row.plan_ref) {
      if (row.plan_ref!==planRef) continue;
    } else {
      // Older journals lack plan_ref. Only use a recorded answer or
      // project binding that matches the full ordered scope.
      if (!row.answer_ref && !row.decisions.some(d=>d.project_ref || d.revoked_by)) continue;
      if (row.decisions.length!==items.length ||
          !items.every(({step_id,scope,business_object},i)=>row.decisions[i].step_id===step_id &&
            row.decisions[i].business_object===business_object && isDeepStrictEqual(row.decisions[i].scope,scope))) continue;
    }
    for (const d of row.decisions) {
      if (d.excluded || d.blocked_by_plan) continue;
      // A hold does not overwrite an answer. A hold on first entry may
      // already be bound to a live project grant that can later be revoked.
      if (row.held && !d.revoked_by && (!d.project_ref || previous.has(d.step_id))) continue;
      previous.set(d.step_id,d);
    }
  }
  return {previous,restrictions};
}

function checkConsent({consent,cases,runId,outputRoot,requestLimit}) {
  const {task_id,instruction,answer,events=[]} = consent || {};
  if (instruction?.mode !== undefined && instruction.mode !== 'explore') {
    const result={allowed:false,question:null,decisions:[],status:'no-task',grants:[]};
    if (!userTurn(instruction) || !['inspect','change'].includes(instruction.mode)) return result;
    const {projectConsent}=require('./project_consent.cjs');
    if (instruction.mode==='change') projectConsent(outputRoot,task_id).change(instruction);
    const {rows,changes}=projectConsent(outputRoot,task_id);
    return {...result,status:instruction.mode==='change'?'changed':'inspection',grants:rows,changes};
  }
  if (!present(runId)) throw Error('E_CONSENT_TASK');
  if (!present(task_id) || !userTurn(instruction)) {
    const missing = userTurn(instruction) ? 'task_id' : 'user_instruction';
    return {allowed:false,run_id:runId,materials:[{missing:[missing]}],question:null,
      stopped_before:cases.map(c=>c.steps[0].step_id),decisions:[]};
  }
  const project = instruction.mode === 'explore' ? require('./project_consent.cjs').projectConsent(outputRoot,task_id) : null;
  if (project && ![undefined,'task','project'].includes(instruction.duration)) throw Error('E_CONSENT_DURATION');
  const items = requirements(cases);
  if (!items.length) throw Error('E_CONSENT_PLAN');
  // Carry the requirement into the selected SDK connection. A reusable
  // legacy grant alone says nothing about the provenance of a native image.
  const nativeSteps=new Set(cases.flatMap(item=>item.steps
    .filter(step=>item.original_case?.version==='1.3' || step.native_verification===true)
    .map(step=>step.step_id)));
  const log = audit(outputRoot,task_id,runId);
  // Reject malformed limits before recording a durable project grant.
  const {model_calls}=requestBudget(log.history,requestLimit,instruction.model_calls);
  for (const {kind,ref,reason,pending} of events) log.record({kind,ref,reason,pending});
  const materials = [], pending = [], decisions = [];
  // The displayed combination belongs to this instruction and full plan.
  // A second grant cannot stand in for a withdrawn base on re-entry.
  const planRef=project && hash(JSON.stringify([task_id,instruction.ref,items]));
  const original=planRef && log.history.find(row=>row.event?.ref===planRef &&
    row.event.kind==='business' && Array.isArray(row.event.items))?.event;
  const offered=original?.items;
  const {previous,restrictions}=planDecisions(log.history,planRef,instruction,items);
  const bases=new Map();
  for (const {step_id,scope,materials:absent,purpose,business_object} of items) {
    if (absent.length) materials.push({step_id,missing:absent});
    const sources = {};
    const given = instruction.decisions?.[step_id];
    const requested = instruction.requested?.[step_id];
    const inTask = (!business_object || requested?.business_object===business_object) &&
      (!project || Object.entries(scope).every(([key,value]) => requested?.[key] === value));
    if (!inTask) {
      decisions.push({step_id,scope,sources,missing:[],absent,excluded:true});
      continue;
    }
    const current=project?.find(scope);
    const last=previous.get(step_id);
    const rule=restrictions.get(scopeKey({scope,business_object}));
    const completedId=(last?.allowed || last?.status==='interrupted' && !last.missing.length) && last.project_ref;
    const item=!completedId && (consent[p1Sources]?.bases?.[step_id] ?? offered?.find(item=>item.step_id===step_id));
    const prior=item ? project?.baseline(scope,item) : current ?? project?.baseline(scope);
    const lostId=(rule?.bound && current?.id!==rule.bound && rule.bound) ||
      (completedId && current?.id!==completedId && completedId) || (!prior && item?.base_ref);
    if (rule?.revoked || lostId) {
      const change=project.changes.findLast(row=>row.action!=='limit' && row.before.id===lostId);
      decisions.push({step_id,scope,sources,missing:[],absent,business_object,revoked_by:rule?.revoked ?? change?.ref ?? lostId});
      continue;
    }
    // Two steps may request the same scope and receive different answers.
    // Preserve their identities. Renaming cannot discard an unresolved stop.
    const explicit=Object.entries(scope).every(([key,value])=>given?.[key]===value);
    const resumed=explicit && !absent.length && rule?.held.has(step_id);
    const stop=rule?.stops.get(step_id) ??
      (!resumed && !rule?.approved.has(step_id) && rule?.stops.values().next().value);
    if (stop) {
      decisions.push({step_id,scope,sources,absent,business_object,...stop,allowed:false});
      continue;
    }
    const revoked=project?.withdrawn(scope);
    if (revoked && (!explicit ||
        Object.values(revoked.before.sources).includes(instruction.ref) ||
        log.history.some(item=>item.instruction_ref===instruction.ref))) {
      decisions.push({step_id,scope,sources,missing:[],absent,business_object,revoked_by:revoked.ref});
      continue;
    }
    // A completed grant stands on its own on reentry. Until then, carry
    // the displayed comparison through field checks and the whole batch.
    bases.set(step_id,prior);
    const missing = [];
    for (const key of Object.keys(scope)) {
      if (absent.includes(key)) continue;
      const ref=fieldSource(given,key,scope,consent[p1Sources]?.sources[step_id]?.[key] ?? instruction.ref,prior);
      if (ref && !item?.missing?.includes(key)) sources[key]=ref;
      else missing.push(key);
    }
    if (missing.length) {
      const delta=prior ? Object.fromEntries(missing.map(k=>[k,scope[k]])) : scope;
      pending.push({step_id,scope:delta,missing:[...missing],purpose,
        ...(prior && {base_ref:prior.id}),
        duration:project && prior?.duration!=='task' && instruction.duration!=='task' ? 'project' : task_id});
    }
    decisions.push({step_id,scope,sources,missing,absent,project_ref:!missing.length && current===prior ? current?.id : undefined,
      ...(nativeSteps.has(step_id) && {native_verification:true}),
      ...(business_object && {business_object})});
  }
  // Bind the response to the full plan even when only the differences
  // are displayed. Partial choices must not trigger another question.
  const ref = planRef || hash(JSON.stringify([task_id,instruction.ref,pending]));
  // The question describes the original batch, not its remaining steps.
  // An answer must never extend to a field the user was not shown.
  if (offered && pending.some(p=>!offered.some(item=>item.step_id===p.step_id &&
      p.missing.every(key=>item.missing.includes(key))))) throw Error('E_CONSENT_CONFLICT');
  const prompt = original ?? {ref,kind:'business',reason:pending.some(i=>i.base_ref)?'项目许可变更':'首次探索授权缺项',items:pending};
  const question = pending.length && log.record(prompt) ? prompt : null;
  const reply = !question && pending.length && answer?.question_ref === ref && userTurn(answer);
  const timedOut = answer?.source==='system' && answer.status==='timeout' && answer.question_ref===ref;
  const held = log.waiting.size > 0;
  const stopped_before = [];
  for (const d of decisions) {
    if (d.blocked_by_plan) {
      stopped_before.push(d.step_id);
      continue;
    }
    const refused=d.missing.length && reply && ['deny','defer','timeout'].includes(answer.status);
    const last=previous.get(d.step_id);
    // Preserve the recorded stop and unresolved fields without reapplying
    // projections or turning an old journal entry into a permission.
    const resumeStop=d.missing.length && !held && !reply && !timedOut &&
      ['deny','defer','partial','timeout'].includes(last?.status);
    if (resumeStop) {
      d.status=last.status;
      d.missing=last.missing;
      d.sources=last.sources;
      d.allowed=false;
      stopped_before.push(d.step_id);
      continue;
    }
    const temporary=new Set(consent[p1Sources]?.temporary[d.step_id]);
    const timeout = d.missing.length && timedOut;
    if (reply && !refused) {
      d.missing = d.missing.filter(key=>{
        const choice=fieldDuration(answer,d.step_id,key);
        if (!choice || !fieldSource(answer.decisions?.[d.step_id],key,d.scope,answer.ref)) return true;
        if (choice==='task') temporary.add(key);
        d.sources[key] = answer.ref;
        return false;
      });
    }
    d.status = d.revoked_by ? 'revoked' : d.excluded ? 'outside-task' : held ? 'interrupted' : d.absent.length ? 'materials' : refused ? answer.status : timeout ? 'timeout'
      : d.missing.length ? (reply ? 'partial' : 'pending') : 'approved';
    d.allowed = d.status==='approved';
    if (!d.allowed) stopped_before.push(d.step_id);
    if (project && !d.revoked_by && !d.project_ref && !held && !d.excluded && !d.absent.length)
      project.record(d,task_id,runId,instruction.duration,temporary,bases.get(d.step_id));
  }
  // An unanswered combination only pauses its own case and dependent ones.
  // Linked pairs cannot be split. A later case must explicitly declare independence.
  const eligible_cases = [], blocked_cases = [];
  const pairBlocked = cases[0].linked_call && cases.slice(0,2).some(c=>
    c.steps.some(s=>stopped_before.includes(s.step_id)));
  for (const [i,item] of cases.entries()) {
    const stop = item.steps.find(s=>stopped_before.includes(s.step_id));
    if (stop || i<2 && pairBlocked ||
        blocked_cases.length && (!Array.isArray(item.dependsOn) ||
          item.dependsOn.some(id=>!eligible_cases.includes(id)))) {
      blocked_cases.push({index:i,step_id:stop?.step_id || item.steps[0].step_id,
        reason:stop ? 'Midscene consent incomplete' : 'Waiting for a dependent case'});
    } else eligible_cases.push(item.id);
  }
  const result = {task_id,run_id:runId,decisions,question,materials,stopped_before,counts:log.counts,
    waiting_for:[...log.waiting],
    interruptions:log.interruptions,journal:log.file,blocked_cases,allowed:eligible_cases.length>0};
  if (model_calls!==undefined) result.model_calls=model_calls;
  log.append({model_calls,plan_ref:planRef || undefined,instruction_ref:instruction?.ref,answer_ref:reply || timedOut ? answer.ref : undefined,
    requested:instruction.requested,choices:reply?answer.choices:undefined,decisions,materials,stopped_before,held});
  return result;
}

// Receipt identity is immutable. Re-read the local authority at each exit,
// including the recovery path. Legacy single-use packets have no project grant.
function assertCurrent(decision,step_id,phase='action') {
  if (!decision) return;
  const d=decision.decisions.find(item=>item.step_id===step_id);
  if (decision.journal && !fs.existsSync(decision.journal)) throw Error('E_CONSENT_JOURNAL');
  if (d && !d.project_ref && !d.revoked_by && d.allowed!==false) return;
  if (!d?.allowed) throw Error('E_CONSENT_REVOKED');
  const {journal,task_id,run_id}=decision;
  const root=path.resolve(path.dirname(journal),'../../..');
  let project;
  try {project=require('./project_consent.cjs').projectConsent(root,task_id);}
  catch {throw Error('E_CONSENT_REVOKED');}
  const current=project.find(d.scope);
  if (current?.id===d.project_ref) return current;
  const change=project.changes.findLast(row=>row.action!=='limit' && row.before.id===d.project_ref);
  const stopped={consent_event:'revoked',task_id,run_id,step_id,phase,project_ref:d.project_ref,
    change_ref:change?.ref,at:new Date().toISOString()};
  fs.appendFileSync(journal,JSON.stringify(stopped)+'\n',{flush:true});
  throw Error('E_CONSENT_REVOKED');
}

module.exports = {checkConsent,requestBudget,assertCurrent,requirements,userTurn,audit,p1Sources,fieldSource,fieldDuration};
if (require.main === module) {
  const summary = process.argv[2] === '--check';
  const input = JSON.parse(fs.readFileSync(summary ? process.argv[3] : 0,'utf8'));
  const result = checkConsent(input);
  if (result.allowed && input.execution) {
    try {
      result.attempt = require('./attempt_binding.cjs').reserve(input,result);
    } catch (error) {
      result.allowed = false;
      result.stop_reason = /^E_ATTEMPT_/.test(error.message) ? error.message : 'E_ATTEMPT_BINDING';
    }
  }
  if (summary) console.log(result.stop_reason || result.decisions.find(d=>!d.allowed)?.status || (result.allowed ? 'approved' : result.status || 'stopped'));
  else process.stdout.write(JSON.stringify(result));
}
