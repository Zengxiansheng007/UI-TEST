'use strict';
// The caller has already checked user decisions. A hash, a prior receipt or a
// technical review can never substitute for that check.
const fs = require('node:fs');
const path = require('node:path');
const {createHash, randomUUID} = require('node:crypto');
const {isDeepStrictEqual:equal} = require('node:util');
const hash = bytes => createHash('sha256').update(bytes).digest('hex');
const read = file => JSON.parse(fs.readFileSync(file,'utf8'));
const emit = (file,item) => fs.writeFileSync(file,JSON.stringify(item),{flag:'wx',flush:true});
const text = value => typeof value==='string' && !!value.trim();

function fileIn(root,name) {
  const file = fs.realpathSync(path.resolve(root,name));
  const rel = path.relative(root,file);
  if (path.isAbsolute(rel) || rel.split(path.sep).includes('..') || !fs.statSync(file).isFile())
    throw Error('E_ATTEMPT_PATH');
  return file;
}

function reviewedChanges(root,previous,current,content,review) {
  if (!previous) return [];
  const {runner,plan_file,steps_file,files,executor} = current;
  const changes = Object.keys(files).filter(key=>files[key]!==previous.files[key]);
  if (previous.executor!==executor || previous.mode!==current.mode ||
      !equal(Object.keys(files).sort(),Object.keys(previous.files).sort()) ||
      previous.runner!==runner || previous.plan_file!==plan_file || previous.steps_file!==steps_file)
    throw Error('E_ATTEMPT_IDENTITY');
  // Source and execution plans have their own semantic comparisons. A change
  // to executable code or another dependency needs a separate reviewed copy.
  for (const name of changes) {
    if (name===plan_file || name===steps_file) continue;
    if (review?.previous_ref!==previous.dispatch_ref || review.executor!==executor ||
        !text(review.ref) || !text(review.reason) || !text(review.copies?.[name]))
      throw Error('E_ATTEMPT_UNREVIEWED');
    const copy = fileIn(root,review.copies[name]);
    const source = fileIn(root,name);
    if (fs.statSync(copy).ino===fs.statSync(source).ino || !fs.readFileSync(copy).equals(content.get(name)))
      throw Error('E_ATTEMPT_UNREVIEWED');
  }
  const scope = item => {
    const {approval_ref,case_version,...target} = item.scope ?? {};
    return target;
  };
  if (!equal(previous.intent,current.intent) || !equal(scope(previous),scope(current)) ||
      !equal(previous.order,current.order) || !equal(previous.linked_call,current.linked_call))
    throw Error('E_ATTEMPT_INPUT');
  return changes;
}

function intent(cases) {
  // Compare executable arguments, not just a caller-supplied scope. Leave
  // selectors used for independent reads and attempt labels out of identity.
  return cases.map(c=>({
    id:c.id ?? c.case_id,branch_id:c.branch_id,target_url:c.target_url,dependsOn:c.dependsOn,
    linked_call:c.linked_call,session_guard:c.session_guard,
    steps:c.steps.map(s=>({
      step_id:s.step_id,action:s.action ?? s.intent,operation:s.operation,phase:s.phase,
      target:s.operation==='read'?undefined:s.target,value:s.value,business_object:s.business_object,
      actions:s.actions,write:s.observe?.write,expected_result:s.expected_result,
      effect_guard:s.effect_guard,autosave:s.autosave,display_only:s.display_only,
      confirmation:s.confirmation,write_guard:s.write_guard,recovery_guard:s.recovery_guard,rebind_to:s.rebind_to,checks:s.checks,
      before_checks:s.before_checks,required_for_next:s.required_for_next,takeover:s.takeover,
      expect:s.expect && {...s.expect,selector:undefined}
    }))
  }));
}

function reserve({outputRoot,runId,cases,consent,execution},decision,p1Review) {
  const root = fs.realpathSync(outputRoot);
  const {explore:exp,plan,scope,packets,request_sha256} = execution;
  const {runner,files,executor='midscene',technical={},mode='standard',repair_review} = exp;
  if (executor!=='midscene' || exp.run_id!==runId || !decision.allowed || decision.task_id!==consent.task_id ||
      !['standard','interactive','standalone'].includes(mode)) throw Error('E_ATTEMPT_IDENTITY');
  if (Object.keys(technical).some(k=>!['locator','layout','wait_ms','browser','login_state'].includes(k)) ||
      Object.values(technical).some(v=>!(text(v) || Number.isSafeInteger(v))))
    throw Error('E_ATTEMPT_TECHNICAL');
  if (mode!=='standalone' && new Set([runner,plan.file,exp.steps]).size!==3) throw Error('E_ATTEMPT_FILE');
  const content = new Map();
  for (const [name,expected] of Object.entries(files)) {
    const bytes = fs.readFileSync(fileIn(root,name));
    if (hash(bytes)!==expected) throw Error('E_ATTEMPT_FILE');
    content.set(name,bytes);
  }
  const interactive = mode==='interactive' && JSON.parse(content.get(exp.steps));
  const actual = interactive ? interactive.cases : cases;
  if (mode==='standard' && !equal(JSON.parse(content.get(exp.steps)),cases)) throw Error('E_ATTEMPT_FILE');
  const folder = decision.journal+'.attempts';
  if (!fs.existsSync(folder)) fs.mkdirSync(folder);
  if (fs.lstatSync(folder).isSymbolicLink()) throw Error('E_ATTEMPT_PATH');
  const file = path.join(folder,hash(runId)+'.json');
  const versions = actual.map(c=>({case_id:c.case_id ?? c.id,branch_id:c.branch_id,
    case_version:c.case_version ?? hash(JSON.stringify(c)),attempt_ref:c.attempt_ref ?? c.attempt ?? '1'}));
  const current = {...(p1Review && {p1Review}),task_id:decision.task_id,run_id:runId,executor,mode,runner,files,versions,technical,
    ...(interactive && {order:interactive.order,linked_call:interactive.linked_call}),
    plan_file:plan.file,steps_file:exp.steps,scope,instruction_ref:consent.instruction.ref,
    decisions:decision.decisions,intent:JSON.parse(JSON.stringify(intent(actual)))};
  const content_sha256 = hash(JSON.stringify({current,packets,cases,repair_review}));
  if (fs.existsSync(file)) {
    const old = read(file);
    if (old.content_sha256!==content_sha256 || !equal(old.files,files) ||
        !fs.readFileSync(path.join(old.snapshot,'runner')).equals(content.get(runner)) ||
        !equal(read(path.join(old.snapshot,'steps.json')),actual) ||
        !equal(read(path.join(old.snapshot,'packets.json')),packets))
      throw Error('E_ATTEMPT_CHANGED');
    return old;
  }
  const history = fs.readFileSync(decision.journal,'utf8').trim().split('\n').map(line=>JSON.parse(line));
  // Compare repairs within a phase, while sharing task-level effects and request usage.
  const last = history.findLast(row=>row.dispatch_ref && row.p1Review===p1Review);
  const previous = last && read(path.join(folder,hash(last.run_id)+'.json'));
  const changed_files = reviewedChanges(root,previous,current,content,repair_review);
  const withheld = new Set(decision.blocked_cases.flatMap(({index})=>cases[index].steps.map(s=>s.step_id)));
  const writes = decision.decisions.filter(d=>d.allowed && !withheld.has(d.step_id) && d.scope.effect!=='read');
  for (const d of writes) {
    const file=effectFile(folder,d.scope);
    if (history.some(row=>row.effect_reservation===path.basename(file)) ||
        fs.existsSync(file) ||
        mode!=='interactive' && fs.existsSync(projectEffect(folder,d.business_object??d.scope.object,d.scope.effect)))
      throw Error('E_ATTEMPT_WRITE_RESERVED');
  }
  if (writes.length) {
    const turn = path.join(path.dirname(folder),'turn-'+hash(current.instruction_ref)+'.json');
    try { emit(turn,{task_id:current.task_id}); }
    catch (error) {
      if (error.code!=='EEXIST' || read(turn).task_id!==current.task_id)
        throw Error('E_ATTEMPT_TASK');
    }
  }
  const dispatch_ref = randomUUID();
  const snapshot = path.join(folder,dispatch_ref);
  fs.mkdirSync(snapshot);
  fs.writeFileSync(path.join(snapshot,'runner'),content.get(runner),{flag:'wx'});
  emit(path.join(snapshot,'packets.json'),packets);
  emit(path.join(snapshot,'steps.json'),actual);
  const receipt = {...current,step_records:1,content_sha256,request_sha256,dispatch_ref,snapshot,changed_files,
    previous_ref:previous?.dispatch_ref,repair_review,at:new Date().toISOString()};
  emit(file,receipt);
  const {task_id,run_id} = receipt;
  const receipt_sha256=hash(JSON.stringify(receipt));
  fs.appendFileSync(decision.journal,JSON.stringify({task_id,run_id,dispatch_ref,content_sha256,file,p1Review,receipt_sha256})+'\n');
  return read(file);
}

function effectFile(folder,scope) {
  // Task, object and actual effect survive changes of run, executor session,
  // model, script and account. A missing result never restores a consumed write.
  return path.join(folder,'write-'+hash(JSON.stringify([scope.object,scope.effect]))+'.json');
}

// The concrete business object, not the model, actor, grant, run or step,
// identifies an already spent effect within this project. Retain the original
// task ledger too: an unresolved request cannot switch data on its next try.
function projectEffect(folder,object,effect) {
  return path.join(path.dirname(folder),'effect-'+hash(JSON.stringify([object,effect]))+'.json');
}

function claimEffect(attempt,stepId,subject) {
  if (!attempt) return;
  const decision = attempt.decisions.find(d=>d.step_id===stepId && d.allowed);
  if (!decision) throw Error('E_ATTEMPT_SCOPE');
  if (decision.scope.effect==='read') return;
  const {task_id,run_id,dispatch_ref,snapshot} = attempt;
  const file = effectFile(path.dirname(snapshot),decision.scope);
  try {
    const object = subject ?? decision.business_object ?? decision.scope.object;
    if (!text(object) || decision.business_object && decision.business_object!==object)
      throw Error('E_ATTEMPT_SCOPE');
    const claim={task_id,run_id,dispatch_ref,step_id:stepId,scope:decision.scope,object,at:new Date().toISOString()};
    emit(file,claim);
    emit(projectEffect(path.dirname(snapshot),object,decision.scope.effect),claim);
    // Keep a witness in the original task journal. Losing both files cannot
    // make a dispatched effect look like one that was never reserved.
    const journal=path.join(path.dirname(path.dirname(snapshot)),hash(task_id)+'.jsonl');
    if (!fs.existsSync(journal)) throw Error('E_ATTEMPT_JOURNAL');
    const witness={task_id,run_id,attempt_ref:dispatch_ref,step_id:stepId,
      effect_reservation:path.basename(file),claim_sha256:hash(JSON.stringify(claim))};
    fs.appendFileSync(journal,JSON.stringify(witness)+'\n',{flush:true});
  } catch (error) {
    if (error.code==='EEXIST') throw Error('E_ATTEMPT_WRITE_RESERVED');
    throw error;
  }
}

function start(attempt,root,runner,actor) {
  const {task_id,run_id,dispatch_ref,snapshot,files} = attempt;
  const folder = path.join(fs.realpathSync(root),'临时','workflow','midscene-consent',hash(task_id)+'.jsonl.attempts');
  if (attempt.previous_ref) {
    const earlier = path.join(folder,attempt.previous_ref,'started.json');
    if (fs.existsSync(earlier) && read(earlier).actor!==actor) throw Error('E_ATTEMPT_EXECUTOR');
  }
  if (snapshot!==path.join(folder,dispatch_ref) || !equal(read(path.join(folder,hash(run_id)+'.json')),attempt) ||
      fs.realpathSync(runner)!==fileIn(root,attempt.runner) ||
      !fs.readFileSync(runner).equals(fs.readFileSync(path.join(snapshot,'runner'))))
    throw Error('E_ATTEMPT_EXECUTOR');
  for (const [name,expected] of Object.entries(files)) {
    if (hash(fs.readFileSync(fileIn(root,name)))!==expected) throw Error('E_ATTEMPT_FILE');
  }
  try {
    emit(path.join(snapshot,'started.json'),{task_id,run_id,dispatch_ref,actor,at:new Date().toISOString()});
  } catch (error) {
    if (error.code==='EEXIST') throw Error('E_ATTEMPT_ALREADY_STARTED');
    throw error;
  }
}

function stageAttempt({handoff,outputRoot,runId,consent,cases,decision,runner,actor,p1Review,poc}) {
  const root = fs.realpathSync(outputRoot);
  const file = fileIn(root,runner);
  const name = path.relative(root,file);
  const attempt = handoff?.attempt ?? reserve({outputRoot,runId,consent,cases,execution:{
    explore:{run_id:runId,mode:'standalone',runner:name,files:{[name]:hash(fs.readFileSync(file))},
      technical:consent.technical,repair_review:consent.repair_review},plan:{},scope:{poc:poc??null},packets:cases
  }},decision,p1Review);
  if (attempt.run_id!==runId || attempt.task_id!==decision.task_id ||
      !equal(attempt.scope?.poc??null,poc??null) ||
      !equal(cases,read(path.join(attempt.snapshot,'steps.json'))) ||
      !equal(attempt.decisions,JSON.parse(JSON.stringify(decision.decisions)))) throw Error('E_ATTEMPT_INPUT');
  start(attempt,root,file,actor);
  return attempt;
}

function originalClaim(root,folder,attempt,decision,witness,requestedObject) {
  const {dispatch_ref,task_id,run_id}=attempt;
  const file=effectFile(folder,decision.scope);
  const reserved=fs.existsSync(file);
  const claim=reserved ? read(fileIn(root,file)) : null;
  const subject=decision.business_object ?? decision.scope.object;
  const object=attempt.mode==='interactive' ? claim?.object??requestedObject : subject;
  const project=projectEffect(folder,object,decision.scope.effect);
  if (!reserved) {
    if (witness || fs.existsSync(project)) throw Error('E_RECONCILE_CLAIM');
    return null;
  }
  if (!claim || !fs.existsSync(project) || !equal(read(fileIn(root,project)),claim) ||
      claim.dispatch_ref!==dispatch_ref || claim.step_id!==decision.step_id ||
      claim.task_id!==task_id || claim.run_id!==run_id || !text(claim.object) || claim.object!==object ||
      !equal(claim.scope,decision.scope)) throw Error('E_RECONCILE_CLAIM');
  if (witness && (witness.effect_reservation!==path.basename(file) ||
      witness.claim_sha256!==hash(JSON.stringify(claim)))) throw Error('E_RECONCILE_CLAIM');
  return claim;
}

function executionOrder(attempt) {
  const [outer,child,...tail]=attempt.intent;
  const interactive=attempt.mode==='interactive';
  const link=interactive ? attempt.linked_call : outer.linked_call;
  const steps=[...outer.steps];
  if (link) {
    const cut=steps.findIndex(s=>s.step_id===link.resume_step);
    if (!child || cut<1 || interactive && (link.caller!==outer.id || link.callee!==child.id ||
        link.source_step!==steps[cut-1].step_id)) throw Error('E_RECONCILE_ORDER');
    steps.splice(cut,0,...child.steps);
  } else if (child) {
    if (interactive) throw Error('E_RECONCILE_ORDER');
    steps.push(...child.steps);
  }
  for (const item of tail) steps.push(...item.steps);
  if (interactive && !equal(attempt.order,steps.map(s=>s.step_id))) throw Error('E_RECONCILE_ORDER');
  return steps;
}

// A terminal report can be absent. Pin each completed observation at the point
// the stage owns it, before progress callbacks, delivery or the next action.
function stepFile(root,attempt,index) {
  const number=String(index+1).padStart(2,'0');
  if (attempt.mode==='interactive')
    return path.join(root,'运行','m'+hash(JSON.stringify([attempt.run_id])).slice(0,16),'interactive-'+number+'.json');
  return path.join(attempt.snapshot,'step-'+number+'.json');
}

// Only retain a boolean. A selector, assertion verdict or timeout alone
// cannot stand in for an independently read value. False and '' are values.
function hasReadback(row) {
  if (row.verification_actor!=='playwright') return false;
  const {readback,page_result,control,control_result}=row;
  if (readback?.key==='visible' && typeof readback.actual==='boolean' ||
      ['text','value'].includes(readback?.key) && typeof readback.actual==='string' ||
      typeof page_result?.actual==='string') return true;
  if (control_result) {
    return ['label','value'].some(key=>typeof control_result.actual?.[key]==='string');
  }
  return !!control && !control.gap && text(control.label);
}

function recordStep(attempt,row,receipt) {
  if (!attempt?.step_records) return;
  const {task_id,run_id,dispatch_ref,snapshot}=attempt;
  const index=executionOrder(attempt).findIndex(s=>s.step_id===row.step_id);
  if (index<0) throw Error('E_ATTEMPT_STEP');
  const directory=path.dirname(path.dirname(snapshot));
  const root=path.resolve(directory,'../../..');
  const file=stepFile(root,attempt,index);
  const identity={task_id,run_id,attempt_ref:dispatch_ref,step_id:row.step_id};
  if (attempt.mode==='interactive') {
    if (receipt?.file!==path.basename(file) || receipt.sha256!==hash(JSON.stringify(row)))
      throw Error('E_ATTEMPT_STEP');
  } else {
    // Keep the fact of an independent result, never another copy of its value,
    // screenshot, raw page content or model response in the attempt directory.
    const {operation,verification_actor,dispatch_count,dispatch_outcome,action_receipt_ref,
      status,action_actor,write_state}=row;
    const readback=hasReadback(row);
    emit(file,{...identity,operation,verification_actor,readback,dispatch_count,dispatch_outcome,action_receipt_ref,
      status,action_actor,write_state,dispatched:row.dispatched===true});
  }
  const step_record=receipt??{file:path.basename(file),sha256:hash(fs.readFileSync(file))};
  const journal=path.join(directory,hash(task_id)+'.jsonl');
  if (!fs.existsSync(journal)) throw Error('E_ATTEMPT_JOURNAL');
  fs.appendFileSync(journal,JSON.stringify({...identity,step_record})+'\n',{flush:true});
}

function executionFact(attempt,step,row,index) {
  if (row.step_id!==step.step_id) throw Error('E_RECONCILE_STEP');
  if (attempt.mode==='interactive') {
    const owner=attempt.intent.findIndex(c=>c.steps.includes(step));
    const version=attempt.versions[owner];
    if (row.stage!=='midscene' || row.run_id!==attempt.run_id || row.sequence!==index+1 ||
        row.case_id!==version.case_id || row.branch_id!==version.branch_id || row.attempt_ref!==version.attempt_ref ||
        row.request_sha256!==attempt.request_sha256 || row.plan_sha256!==attempt.files[attempt.steps_file])
      throw Error('E_RECONCILE_STEP');
    const returned=row.actions.some(a=>a.dispatched && a.disposition==='dispatched' && a.evidence?.receipt?.ref);
    const unknown=row.actions.filter(a=>a.disposition==='unknown');
    if (unknown.length) {
      // An SDK return without verified target evidence cannot prove success.
      return returned || unknown.some(a=>a.evidence?.receipt?.ref && a.evidence.receipt.returned===true)
        ? 'dispatched' : 'unknown';
    }
    if (returned || row.checks.some(c=>c.actor==='playwright' && c.phase==='after' && step.checks.includes(c.id) &&
        Object.hasOwn(c,'actual'))) return 'observed';
    return;
  }
  if (row.operation!==step.operation) throw Error('E_RECONCILE_STEP');
  if (step.operation==='read') return row.verification_actor==='playwright' && row.readback===true ? 'observed' : undefined;
  if (!row.action_receipt_ref || !(row.dispatch_count>0)) return;
  if (row.dispatch_outcome==='returned' && !['blocked','unknown'].includes(row.status)) return 'observed';
  if (row.dispatched || row.dispatch_outcome==='returned') return 'dispatched';
  if (row.dispatched===undefined && row.dispatch_outcome==='unconfirmed') return 'unknown';
}

// A terminal receipt can contradict a step or establish that evidence is
// missing. It can never replace the exact bytes registered at execution.
function checkTerminal(root,attempt,rows,records,steps) {
  const end=rows.filter(r=>Object.hasOwn(r,'outcomes'));
  if (attempt.mode==='interactive') {
    if (end.length) throw Error();
    const directory=path.dirname(stepFile(root,attempt,0));
    const file=path.join(directory,'interactive-end.json');
    if (!fs.existsSync(file)) return; // Interrupted before closure.
    const terminal=read(fileIn(root,file));
    const start=fs.readFileSync(fileIn(root,path.join(directory,'interactive-start.json')));
    if (terminal.start_sha256!==hash(start) || terminal.run_id!==attempt.run_id ||
        terminal.stage!=='midscene' || terminal.request_sha256!==attempt.request_sha256 ||
        terminal.plan_sha256!==attempt.files[attempt.steps_file] ||
        terminal.stop!==steps.get(attempt.order[records.length-1])?.stop ||
        !equal(terminal.records,records.map(r=>r.step_record)) ||
        (!terminal.stop && records.length!==attempt.order.length)) throw Error();
    return;
  }
  if (!end.length) return;
  const outcomes=end[0].outcomes;
  if (end.length!==1 || !Array.isArray(outcomes) || outcomes.length!==attempt.intent.length) throw Error();
  for (const [index,item] of attempt.intent.entries()) {
    const c=outcomes[index];
    const recorded=item.steps.map(s=>steps.get(s.step_id)).filter(Boolean);
    if (c.case_id!==item.id || !Array.isArray(c.steps) || c.steps.length!==recorded.length ||
        !['observed','blocked','not-executed'].includes(c.status) ||
        c.status==='observed' && (c.steps.length!==item.steps.length ||
          c.steps.some(s=>['blocked','unknown'].includes(s.status))) ||
        c.status==='not-executed' && c.steps.length) throw Error();
    // Linked callers resume in their own plan, not at the next global
    // step. A prepared but undispatched step still occupies a recorded slot.
    const next=item.steps[recorded.length];
    if (Object.hasOwn(c,'stopped_before')) {
      // Consent can withhold the whole case at a later missing decision
      // before its first step starts. Window and dependency stops use step 1.
      const withheld=c.status==='not-executed' && item.steps.find(s=>
        attempt.decisions.some(d=>d.step_id===s.step_id && !d.allowed));
      if (c.stopped_before!==(withheld || next)?.step_id || !next) throw Error();
    } else if (c.status==='blocked' && next) throw Error();
    for (const [i,summary] of c.steps.entries()) {
      const actual=recorded[i];
      if (summary.step_id!==item.steps[i].step_id || summary.step_id!==actual.step_id ||
          !['passed','failed','blocked','unknown'].includes(summary.status)) throw Error();
      if (actual.status!==undefined && ['status','action_actor','write_state'].some(k=>actual[k]!==summary[k]))
        throw Error();
      // A failed assertion may have no readable value. Keep its failure
      // without granting an observed read when reconciling remaining steps.
      const missingRead=actual.operation==='read' && actual.status==='failed' &&
        actual.verification_actor==='playwright' && actual.readback===false;
      if (['passed','failed'].includes(summary.status) && !missingRead &&
          executionFact(attempt,item.steps[i],actual)!=='observed') throw Error();
    }
  }
}

function observedSteps(root,attempt,ordered,history) {
  const {task_id,run_id,dispatch_ref}=attempt;
  const rows=history.filter(r=>r.task_id===task_id && r.run_id===run_id && r.attempt_ref===dispatch_ref);
  const observed=new Map();
  if (!attempt.step_records) {
    // Old standard stages retained only their terminal summary.
    const terminal=rows.find(r=>Array.isArray(r.outcomes));
    if (!terminal || attempt.mode==='interactive') throw Error('E_RECONCILE_STEP');
    for (const c of terminal.outcomes)
      for (const s of c.steps) if (['passed','failed'].includes(s.status) &&
          attempt.intent.some(item=>item.id===c.case_id && item.steps.some(step=>step.step_id===s.step_id)))
        observed.set(s.step_id,'observed');
    return observed;
  }
  const records=rows.filter(r=>r.step_record);
  const steps=new Map();
  for (const [index,step] of ordered.entries()) {
    const file=stepFile(root,attempt,index);
    const matches=records.filter(r=>r.step_id===step.step_id);
    if (!matches.length && !fs.existsSync(file)) continue;
    try {
      const {file:name,sha256}=matches[0].step_record;
      if (matches.length!==1 || name!==path.basename(file) || fileIn(root,file)!==file) throw Error();
      const bytes=fs.readFileSync(file);
      if (hash(bytes)!==sha256) throw Error();
      const saved=JSON.parse(bytes);
      const interactive=attempt.mode==='interactive';
      if (!interactive && (saved.task_id!==task_id || saved.run_id!==run_id ||
          saved.attempt_ref!==dispatch_ref || saved.step_id!==step.step_id)) throw Error();
      steps.set(step.step_id,saved);
      const fact=executionFact(attempt,step,saved,index);
      if (fact) observed.set(step.step_id,fact);
    } catch { throw Error('E_RECONCILE_STEP'); }
  }
  try {
    if (records.length!==steps.size) throw Error();
    checkTerminal(root,attempt,rows,records,steps);
  } catch { throw Error('E_RECONCILE_STEP'); }
  return observed;
}

function originalEffects(outputRoot,task_id,run_id,dispatch_ref,requestedObject) {
  const root = fs.realpathSync(outputRoot);
  const journal = fileIn(root,path.join('临时','workflow','midscene-consent',hash(task_id)+'.jsonl'));
  const folder = journal+'.attempts';
  const attempt = read(fileIn(root,path.join(folder,hash(run_id)+'.json')));
  if (attempt.task_id!==task_id || attempt.run_id!==run_id || attempt.dispatch_ref!==dispatch_ref ||
      attempt.snapshot!==path.join(folder,dispatch_ref)) throw Error('E_RECONCILE_ATTEMPT');
  const started = read(fileIn(root,path.join(attempt.snapshot,'started.json')));
  if (started.dispatch_ref!==dispatch_ref || started.task_id!==task_id || started.run_id!==run_id)
    throw Error('E_RECONCILE_ATTEMPT');
  const ordered=executionOrder(attempt);
  const history=fs.readFileSync(journal,'utf8').trim().split('\n').map(line=>JSON.parse(line));
  const original=history.find(row=>row.dispatch_ref===dispatch_ref && row.run_id===run_id && row.task_id===task_id);
  if (!original || original.content_sha256!==attempt.content_sha256 ||
      original.receipt_sha256 && original.receipt_sha256!==hash(JSON.stringify(attempt)))
    throw Error('E_RECONCILE_ATTEMPT');
  const witnesses=history.filter(row=>row.effect_reservation && row.attempt_ref===dispatch_ref);
  const effects = [];
  for (const step of ordered) {
    const decision = attempt.decisions.find(d=>d.step_id===step.step_id);
    if (!decision) throw Error('E_RECONCILE_SCOPE');
    if (decision.scope.effect==='read') continue;
    const witness=witnesses.find(row=>row.step_id===step.step_id);
    const claim=originalClaim(root,folder,attempt,decision,witness,requestedObject);
    if (original.receipt_sha256 && claim && !witness) throw Error('E_RECONCILE_CLAIM');
    effects.push({step,decision,claim,case_id:attempt.intent.find(c=>c.steps.includes(step)).id});
  }
  const observed=observedSteps(root,attempt,ordered,history);
  return {attempt,journal,effects,ordered,observed};
}

module.exports = {reserve,stageAttempt,start,claimEffect,recordStep,originalEffects};
