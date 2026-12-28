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

function approvedReview(previous,executor,review) {
  return review?.previous_ref===previous.dispatch_ref && review.executor===executor &&
    text(review.ref) && text(review.reason);
}

// Only a P1 continuation can replace the detached approval. It is still a
// reviewed changed file. Neither old bytes nor a moved copy can grant a run.
function approvalFile(root,attempt) {
  const {scope,files,runner,steps_file,plan_file,order,run_id,executor}=attempt;
  const {limited_read,approval_ref,target_ref,disclosure}=scope;
  const name=limited_read?.authority_file;
  requireResume(['p1-before','p1-after'].includes(limited_read?.phase) && text(name) &&
    ![runner,steps_file,plan_file].includes(name) && Object.hasOwn(files,name) &&
    !name.split('/').some(part=>!part || part==='.' || part==='..' || /[:\\]/.test(part)));
  const file=fileIn(root,name), bytes=fs.readFileSync(file);
  requireResume(file===path.resolve(root,name) && hash(bytes)===files[name] &&
    equal(JSON.parse(bytes),{run_id,executor,plan_sha256:files[steps_file],order,
      approval_ref,target_ref,disclosure,limited_read}));
  return name;
}

function approvalMove(root,previous,current) {
  const prior=previous.scope?.limited_read;
  if (!current.scope?.resume_create || !['p1-before','p1-after'].includes(prior?.phase)) return;
  const from=approvalFile(root,previous),to=approvalFile(root,current);
  requireResume(!Object.hasOwn(previous.files,to) &&
    equal(current.scope.limited_read,{...prior,authority_file:to,limit:current.scope.limited_read.limit}));
  return {from,to};
}

function remainingReads(previous,current,rows) {
  const {limited_read:rule,approval_ref}=previous.scope;
  if (!['p1-before','p1-after'].includes(rule?.phase)) return;
  // A new snapshot grants only the unused portion. Ordinals stay local to
  // each sealed segment, including failed dispatches but never denials.
  let used=0;
  for (const row of rows) {
    if (!Object.hasOwn(row,'limited_reads')) continue;
    requireResume(Array.isArray(row.limited_reads) && row.limited_reads.length===1);
    const [event]=row.limited_reads;
    requireResume(event?.actor==='midscene' && event.approval_ref===approval_ref);
    if (event.outcome==='denied') {
      requireResume(!['ordinal','before','tool_ref','after'].some(key=>Object.hasOwn(event,key)));
    } else {
      requireResume(['attempted','restored'].includes(event.outcome) && event.ordinal===++used);
    }
  }
  const grant=current.scope.limited_read.limit;
  requireResume(Number.isSafeInteger(rule.limit) && Number.isSafeInteger(grant) && grant>0 && grant<=rule.limit-used);
}

function resumedScope(current,original) {
  const limited=original.limited_read;
  // approvalMove has verified both files before the scope comparison.
  return {...original,approval_ref:current.scope.approval_ref,
    ...(['p1-before','p1-after'].includes(limited?.phase) &&
      {limited_read:{...limited,authority_file:current.scope.limited_read.authority_file,
        limit:current.scope.limited_read.limit}})};
}

function serialInputDirectory(root,previous,current,review,witness,approval) {
  if (!Object.hasOwn(review??{},'input_directory')) return '';
  const dir=review.input_directory;
  if (!previous || !approvedReview(previous,current.executor,review)) throw Error('E_ATTEMPT_UNREVIEWED');
  if (current.mode!=='interactive' || current.serial_batch!==true || !text(dir) ||
      !/^[a-zA-Z0-9_-]+$/.test(dir) || /^(con|prn|aux|nul|com\d|lpt\d)$/i.test(dir) ||
      witness?.receipt_sha256!==hash(JSON.stringify(previous)) || witness.dispatch_ref!==previous.dispatch_ref ||
      previous.task_id!==current.task_id || witness.run_id!==previous.run_id)
    throw Error('E_ATTEMPT_IDENTITY');
  const moved=name=>name===approval?.from?approval.to:dir+'/'+name;
  if (!equal(Object.keys(current.files).sort(),Object.keys(previous.files).map(moved).sort()))
    throw Error('E_ATTEMPT_IDENTITY');
  for (const name of Object.keys(previous.files)) {
    if (name.split('/').some(part=>!part || part==='.' || part==='..' || /[:\\]/.test(part)))
      throw Error('E_ATTEMPT_PATH');
    for (const file of [name,moved(name)]) {
      if (fileIn(root,file)!==path.resolve(root,file)) throw Error('E_ATTEMPT_PATH');
    }
  }
  return dir+'/';
}

// Old receipts omitted the serial marker. Only a verified original can
// establish input identity for a new attempt, never an old observation.
function legacySerialPlan(root,previous,current,prefix) {
  if (!prefix || Object.hasOwn(previous,'serial_batch') || !previous.scope?.write_targets ||
      current.serial_batch!==true || previous.linked_call!==undefined) return false;
  const bytes=fs.readFileSync(fileIn(root,previous.steps_file));
  if (hash(bytes)!==previous.files[previous.steps_file]) return false;
  const plan=JSON.parse(bytes);
  const saved=read(fileIn(root,path.join(previous.snapshot,'steps.json')));
  return plan.serial_batch===true && !Object.hasOwn(plan,'linked_call') && equal(plan.cases,saved) &&
    equal(plan.order,previous.order) && equal(plan.order,saved.flatMap(c=>c.steps.map(s=>s.step_id))) &&
    equal(previous.intent,JSON.parse(JSON.stringify(intent(saved))));
}

function reviewedChanges(root,previous,current,content,review,witness,verified) {
  const approval=previous && approvalMove(root,previous,current);
  const prefix=serialInputDirectory(root,previous,current,review,witness,approval);
  const resume=Object.hasOwn(current.scope??{},'resume_create');
  const cancelled=Object.hasOwn(current.scope??{},'resume_cancelled');
  const second=Object.hasOwn(current.scope??{},'resume_second');
  if (Object.hasOwn(current.scope??{},'resume_prefix') && (!resume || cancelled || second ||
      !Array.isArray(current.scope.resume_prefix) || !current.scope.resume_prefix.length)) throw Error('E_RESUME_CREATE');
  if (second && (!resume || cancelled || !current.scope.resume_second)) throw Error('E_RESUME_CREATE');
  if (cancelled && (!resume || !current.scope.resume_cancelled)) throw Error('E_RESUME_CANCELLED');
  if (resume && (!prefix || !previous)) throw Error('E_RESUME_CREATE');
  if (!previous) return [];
  const {runner,plan_file,steps_file,files,executor} = current;
  const moved=name=>prefix?prefix+name:name;
  if (previous.executor!==executor || previous.mode!==current.mode ||
      (!prefix && !equal(Object.keys(files).sort(),Object.keys(previous.files).sort())) ||
      moved(previous.runner)!==runner || moved(previous.plan_file)!==plan_file || moved(previous.steps_file)!==steps_file)
    throw Error('E_ATTEMPT_IDENTITY');
  const changes = Object.keys(files).filter(key=>key===approval?.to || files[key]!==previous.files[key.slice(prefix.length)]);
  // Source and execution plans have their own semantic comparisons. A change
  // to executable code or another dependency needs a separate reviewed copy.
  for (const name of changes) {
    if (name===plan_file || name===steps_file) continue;
    if (!approvedReview(previous,executor,review) || !text(review.copies?.[name]))
      throw Error('E_ATTEMPT_UNREVIEWED');
    const copy = fileIn(root,review.copies[name]);
    const source = fileIn(root,name);
    if (fs.statSync(copy).ino===fs.statSync(source).ino || !fs.readFileSync(copy).equals(content.get(name)))
      throw Error('E_ATTEMPT_UNREVIEWED');
  }
  if (resume) {
    if (second) checkSecond(root,current,previous,witness);
    else if (cancelled) checkCancelled(root,current,previous);
    else checkResume(root,current,previous,review,witness,undefined,verified);
    return changes;
  }
  const scope = item => {
    const {approval_ref,case_version,...target} = item.scope ?? {};
    return target;
  };
  if (!equal(previous.intent,current.intent) || !equal(scope(previous),scope(current)) ||
      (previous.serial_batch!==current.serial_batch && !legacySerialPlan(root,previous,current,prefix)) ||
      !equal(previous.order,current.order) ||
      !equal(previous.linked_call,current.linked_call))
    throw Error('E_ATTEMPT_INPUT');
  return changes;
}

function intent(cases) {
  // Compare executable arguments, not just a caller-supplied scope. Leave
  // selectors used for independent reads and attempt labels out of identity.
  return cases.map(c=>({
    id:c.id ?? c.case_id,branch_id:c.branch_id,original_case:c.original_case?.version==="1.3"?c.original_case:undefined,target_url:c.target_url,dependsOn:c.dependsOn,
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
  if (interactive && interactive.serial_batch!==undefined && typeof interactive.serial_batch!=='boolean')
    throw Error('E_RECONCILE_ORDER');
  if (mode==='standard' && !equal(JSON.parse(content.get(exp.steps)),cases)) throw Error('E_ATTEMPT_FILE');
  const folder = decision.journal+'.attempts';
  if (!fs.existsSync(folder)) fs.mkdirSync(folder);
  if (fs.lstatSync(folder).isSymbolicLink()) throw Error('E_ATTEMPT_PATH');
  const file = path.join(folder,hash(runId)+'.json');
  const versions = actual.map(c=>({case_id:c.case_id ?? c.id,branch_id:c.branch_id,
    case_version:c.case_version ?? hash(JSON.stringify(c)),attempt_ref:c.attempt_ref ?? c.attempt ?? '1'}));
  const current = {...(p1Review && {p1Review}),task_id:decision.task_id,run_id:runId,executor,mode,runner,files,versions,technical,
    ...(interactive && {order:interactive.order,linked_call:interactive.linked_call,
      ...(interactive.serial_batch===true && {serial_batch:true})}),
    plan_file:plan.file,steps_file:exp.steps,scope,instruction_ref:consent.instruction.ref,
    decisions:decision.decisions,intent:JSON.parse(JSON.stringify(intent(actual)))};
  if (interactive) executionOrder(current);
  if (Object.hasOwn(scope??{},'resume_cancelled')) current.readback_sha256=cancelledReadback(root,current);
  const content_sha256 = hash(JSON.stringify({current,packets,cases,repair_review}));
  if (fs.existsSync(file)) {
    const old = read(file);
    if (old.content_sha256!==content_sha256 || !equal(old.files,files) ||
        !fs.readFileSync(path.join(old.snapshot,'runner')).equals(content.get(runner)) ||
        !equal(read(path.join(old.snapshot,'steps.json')),actual) ||
        !equal(read(path.join(old.snapshot,'packets.json')),packets))
      throw Error('E_ATTEMPT_CHANGED');
    // Final delivery reopens this exact receipt after writes. Check the
    // witness again, but only start and fulfillment require it to be unused.
    verifyResumeCreate(root,old);
    return old;
  }
  const history = fs.readFileSync(decision.journal,'utf8').trim().split('\n').map(line=>JSON.parse(line));
  // Compare repairs within a phase, while sharing task-level effects and request usage.
  const last = history.findLast(row=>row.dispatch_ref && row.p1Review===p1Review);
  const previous = last && read(path.join(folder,hash(last.run_id)+'.json'));
  if (Object.hasOwn(scope??{},'resume_create') &&
      decision.journal!==path.join(root,'临时','workflow','midscene-consent',hash(current.task_id)+'.jsonl'))
    throw Error('E_RESUME_CREATE');
  const changed_files = reviewedChanges(root,previous,current,content,repair_review,last);
  const withheld = new Set(decision.blocked_cases.flatMap(({index})=>cases[index].steps.map(s=>s.step_id)));
  const writes = decision.decisions.filter(d=>d.allowed && !withheld.has(d.step_id) && d.scope.effect!=='read');
  for (const d of writes) {
    // checkCancelled has verified both original reservations. Never delete,
    // replace, or grant another reservation for this object.
    if (scope?.resume_cancelled?.step_id===d.step_id) continue;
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
  if (attempt.scope?.resume_second) {
    const root=path.resolve(snapshot,'../../../../..');
    verifyResumeCreate(root,attempt);
    const started=read(fileIn(root,path.join(snapshot,'started.json')));
    requireResume(started.task_id===task_id && started.run_id===run_id &&
      started.dispatch_ref===dispatch_ref && started.actor==='interactive-midscene');
  }
  if (attempt.scope?.resume_cancelled) {
    const root=path.resolve(snapshot,'../../../../..');
    verifyResumeCreate(root,attempt);
    if (stepId===attempt.scope.resume_cancelled.step_id) return fulfillCancelled(root,attempt,subject);
    requireResume(fulfillment(attempt));
  }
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
  verifyResumeCreate(root,attempt);
  if (attempt.scope?.resume_cancelled) requireUnused(attempt);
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
  // Only the sealed batch plan may concatenate interactive cases. Preserve
  // the legacy caller/callee return point for unmarked plans.
  if (interactive && attempt.serial_batch===true) {
    const steps=attempt.intent.flatMap(c=>c.steps);
    const ids=steps.map(s=>s.step_id);
    if (link!==undefined || !attempt.scope?.write_targets || attempt.intent.some(c=>!c.steps.length) ||
        new Set(ids).size!==ids.length || !equal(attempt.order,ids)) throw Error('E_RECONCILE_ORDER');
    return steps;
  }
  if (interactive && tail.length) throw Error('E_RECONCILE_ORDER');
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
  if (row.verification_actor==='midscene') return row.results?.some(r=>
    ['passed','mismatch'].includes(r.status) && r.assertion?.execution_ref && r.evidence?.sha256)===true;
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
  if (attempt.serial_batch===true) {
    // The UI has already saved this row. Do not register an out-of-order
    // observation, even if a caller also permuted its in-memory intent.
    const pinned=read(path.join(path.dirname(snapshot),hash(run_id)+'.json'));
    const history=fs.readFileSync(journal,'utf8').trim().split('\n').map(line=>JSON.parse(line));
    const records=history.filter(r=>r.task_id===task_id && r.run_id===run_id &&
      r.attempt_ref===dispatch_ref && r.step_record);
    if (!equal(pinned,attempt) || row.sequence!==index+1 || records.length!==index ||
        records.some((r,i)=>r.step_id!==attempt.order[i])) throw Error('E_ATTEMPT_STEP');
  }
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
    if (attempt.intent[owner].original_case?.version==='1.3' &&
        hasReadback(row.native_readback??{})) return 'observed';
    if (returned || row.checks.some(c=>c.actor==='playwright' && c.phase==='after' && step.checks.includes(c.id) &&
        Object.hasOwn(c,'actual'))) return 'observed';
    return;
  }
  if (row.operation!==step.operation) throw Error('E_RECONCILE_STEP');
  if (step.operation==='read') return ['midscene','playwright'].includes(row.verification_actor) && row.readback===true ? 'observed' : undefined;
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
  if (attempt.serial_batch===true && records.some((r,i)=>r.step_id!==attempt.order[i]))
    throw Error('E_RECONCILE_STEP');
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
  return reconcileEffects(outputRoot,task_id,run_id,dispatch_ref,requestedObject);
}

function reconcileEffects(outputRoot,task_id,run_id,dispatch_ref,requestedObject,continuation,successor) {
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
    // Later writes may already belong to the verified continuation. Never
    // treat them as original claims or ignore a third attempt's reservation.
    const owner=successor?.dispatch_ref && (successor.scope.resume_cancelled??successor.scope.resume_second).step_id!==step.step_id?
      successor:continuation;
    const own=owner && history.find(r=>r.effect_reservation &&
      r.attempt_ref===owner.dispatch_ref && r.step_id===step.step_id);
    if (own) {
      if (witness || own.run_id!==owner.run_id || own.task_id!==task_id)
        throw Error('E_RECONCILE_CLAIM');
      originalClaim(root,folder,owner,decision,own);
    }
    const claim=own ? null : originalClaim(root,folder,attempt,decision,witness,requestedObject);
    if (original.receipt_sha256 && claim && !witness) throw Error('E_RECONCILE_CLAIM');
    effects.push({step,decision,claim,case_id:attempt.intent.find(c=>c.steps.includes(step)).id});
  }
  const observed=observedSteps(root,attempt,ordered,history);
  return {attempt,journal,effects,ordered,observed};
}

function requireResume(valid) {
  if (!valid) throw Error('E_RESUME_CREATE');
}

// An action return alone does not establish acceptance. Bind it to the
// original dispatch, single natural response and independent page reads.
function remainingCases(cases,keep) {
  return cases.map(c=>{
    const original=c.original_case;
    const filtered={...c,steps:c.steps.filter(keep)};
    if (original?.version==='1.3') filtered.original_case={...original,steps:original.steps.filter(keep)};
    return filtered;
  }).filter(c=>c.steps.length);
}

// A native serial step has no Playwright postcondition in row.checks. Keep the
// separate account/unique-object guards and verify the actual task's raw value.
function nativeCreation(root,row,subject,action) {
  const native=row.native_readback;
  if (native?.verification_actor!=='midscene' || native.action_receipt_ref!==action?.evidence?.receipt?.ref ||
      !hasReadback(native)) return false;
  return native.results.some(r=>{
    if (r.status!=='passed' || r.actual!==subject || r.expected!==subject ||
        r.verification_actor!=='midscene' || r.assertion?.tool!=='aiAssert' || r.assertion.passed!==true ||
        !text(r.assertion.execution_ref) || !row.checks.some(c=>c.id===r.result_id && c.actor==='midscene' &&
          c.phase==='after' && c.actual===subject && c.passed===true)) return false;
    const {file,sha256,pointer}=r.evidence??{};
    const index=/^\/(\d+)\/value$/.exec(pointer);
    if (!text(file) || path.isAbsolute(file) || !index) return false;
    const bytes=fs.readFileSync(fileIn(root,file));
    if (hash(bytes)!==sha256) return false;
    const facts=JSON.parse(bytes),fact=facts[Number(index[1])];
    return Array.isArray(facts) && fact?.value===subject && fact.id===r.result_id &&
      fact.attempt_id===row.attempt_ref && fact.step_id===row.step_id && fact.run_id===row.run_id &&
      fact.case_id===row.case_id && fact.branch_id===row.branch_id && fact.verification_actor==='midscene' &&
      equal(fact.assertion,r.assertion) &&
      (!Object.hasOwn(fact,'action_receipt_ref') || fact.action_receipt_ref===native.action_receipt_ref);
  });
}

function acceptedWrite(root,dir,row,ref,accountRef,native,number,display,edit) {
  const {write,step_id,run_id,subject,object,identity,account}=ref;
  const [action]=row.actions.filter(a=>a.write);
  const {ref:file,sha256,...receipt}=action?.evidence?.receipt??{};
  const result=row.write;
  requireResume(row.actions.filter(a=>a.write).length===1 && !row.stop &&
    (native ? nativeCreation(root,row,display,action) :
      row.checks.every(c=>c.passed===true) && row.checks.some(c=>c.phase==='after' &&
        c.actor==='playwright' && c.actual===display)) &&
    action.write===write && action.disposition==='dispatched' && action.dispatched===true &&
    receipt.actor==='midscene' && receipt.returned===true && receipt.verified===true &&
    receipt.run_id===run_id && receipt.action_id===action.id && receipt.step_id===step_id &&
    receipt.case_id===row.case_id && text(file) && path.basename(file)===file &&
    result?.id===write && result.subject===subject && result.action_id===action.id &&
    result.outcome===(result.pending_readback?'unknown':'accepted') && Array.isArray(result.traffic) &&
    (result.pending_readback && result.traffic.length===0 || result.traffic.length===1 &&
      result.traffic[0].write===write && result.traffic[0].accepted===true && result.traffic[0].transport==='finished'));
  const bytes=fs.readFileSync(fileIn(root,path.join(dir,file)));
  requireResume(hash(bytes)===sha256 && equal(JSON.parse(bytes),receipt));
  for (const kind of ['write','result']) {
    const saved=read(fileIn(root,path.join(dir,'interactive-'+kind+'-'+String(number).padStart(2,'0')+'.json')));
    requireResume(saved.run_id===run_id && saved.id===write && saved.action_id===action.id &&
      saved.subject===subject && (kind!=='result' || saved.outcome===result.outcome));
  }
  const guards=row.effect_checks;
  requireResume(guards.length>=2 && guards[0].phase==='before' && guards.at(-1).phase===(edit?'before':'after'));
  for (const [i,guard] of guards.entries()) {
    const after=!edit && i===guards.length-1;
    const matches=(field,value)=>field?.count===1 && field.actor==='playwright' && field.passed===true &&
      field.phase===guard.phase && field.actual===value && field.expected===value;
    const f=guard.fields;
    requireResume(guard.verified===true && guard.step_id===step_id && guard.write===write &&
      guard.phase===(after?'after':'before') && guard.action===action.id &&
      f.object.ref===object && matches(f.object,display) &&
      (after?matches(f.identity,identity):f.account.ref===accountRef && matches(f.account,account) && matches(f.state,true)));
  }
  return action;
}

// Keep an initially unknown outcome on disk. Only the original, complete
// read-only suffix and its independent evidence can settle it here.
function settledReadback(root,batch,index,action,display) {
  const {dir,rows,terminal}=batch;
  const source=rows[index],write=source.write,request=write.pending_readback;
  const steps=request.steps, end=index+steps.length;
  const closure=rows[end]?.reconciliation, refs=terminal.records.slice(index,end);
  requireResume(steps.length && request.title===display && closure?.id===write.id &&
    closure.subject===write.subject && closure.basis==='durable_readback' && text(closure.object_id) &&
    (!request.object_id || request.object_id===closure.object_id) && equal(closure.steps,steps) &&
    equal(closure.prior_records,refs) && steps.every((id,i)=>{
      const row=rows[index+i+1];
      return row.step_id===id && !row.stop && !row.write && row.object_ref===write.subject;
    }));
  const name='interactive-readback-'+String(index+1).padStart(2,'0')+'.json';
  const data=fs.readFileSync(fileIn(root,path.join(dir,name)));
  requireResume(closure.evidence_ref.file===name && closure.evidence_ref.sha256===hash(data));
  const facts=JSON.parse(data), id=closure.object_id;
  requireResume(facts.run_id===source.run_id && facts.source_step_id===source.step_id &&
    facts.operation_ref===action.evidence.receipt.ref && facts.action_id===action.id &&
    facts.object_id===id && facts.id===write.id && equal(facts.prior_records,refs) &&
    facts.plan_sha256===source.plan_sha256 && facts.request_sha256===source.request_sha256 &&
    equal(facts.readonly_steps,steps) && equal(facts.binding,source.binding) &&
    equal(facts.queries.map(q=>q.step_id),request.expected.query_steps));
  const hits=facts.queries.filter(q=>q.title===display);
  const record=hits[0]?.rows[0];
  requireResume(record?.title===display && hits.every(q=>q.complete===true && equal(q.ids,[id]) &&
    equal(q.rows,[record])) && ['source','type','published'].every(k=>text(record[k]) && record[k]===request.expected[k]));
  return {object_id:id,record};
}

function prefixReceipts(root,batch,previous,effects,refs,stop,verified) {
  const {rows,plan,terminal,dir}=batch, {writes,account_ref,write_targets}=previous.scope;
  const steps=plan.cases.flatMap(c=>c.steps),objects=new Map();
  for (const [i,ref] of refs.entries()) {
    const {decision,claim,step}=effects[i],write=writes[i],target=write_targets[write];
    const index=previous.order.indexOf(step.step_id),row=rows[index],prior=objects.get(target.object);
    const edit=target.effect==='edit',pending=ref.pending===true;
    requireResume(index>=0 && index<stop && claim?.object===ref.subject && ref.write===write &&
      ref.step_id===step.step_id && decision.allowed && decision.scope.account===account_ref &&
      decision.scope.environment===previous.scope.environment && decision.scope.entry===previous.scope.target_ref &&
      !decision.scope.recipients && ref.account===refs[0].account && text(ref.identity) &&
      step.actions.find(a=>a.write===write)?.id===row.write?.action_id &&
      (edit ? prior && prior.identity===ref.identity && prior.subject===ref.subject :
        target.effect==='create' && !prior && ![...objects.values()].some(r=>r.subject===ref.subject)));
    if (i) requireResume(equal(ref,{...target,write,step_id:step.step_id,subject:claim.object,
      identity:ref.identity,account:refs[0].account,...(pending && {pending:true})}));
    const native=plan.cases.find(c=>c.steps.includes(steps[index])).original_case?.version==='1.3';
    const display=target.rename?ref.subject.replace(target.rename.from,()=>target.rename.to):ref.subject;
    requireResume(!target.rename || edit && ref.subject.split(target.rename.from).length===2);
    const readback=row.write.pending_readback;
    requireResume(!pending || readback && native && edit && i===refs.length-1);
    if (readback) requireResume(native && equal(steps[index].readonly_steps,readback.steps) &&
      readback.title===display && row.object_ref===ref.subject);
    const action=acceptedWrite(root,dir,row,{...ref,run_id:previous.run_id},account_ref,native,
      i+1,display,edit);
    const saved={...ref};
    if (pending) {
      const ids=readback.steps,first=steps[index+1];
      requireResume(prior.object_id && readback.object_id===prior.object_id &&
        ['title','source','type','published','region'].every(k=>text(prior.record[k])) &&
        ids.length>1 && (stop===index+1 || stop===index+2) && !first.actions.length &&
        equal(steps.slice(index+1,index+1+ids.length).map(s=>s.step_id),ids) &&
        steps.slice(index+1,index+1+ids.length).every(s=>!s.actions.some(a=>a.write) &&
          !s.autosave && !s.credential_entry && s.permission?.effect==='read' &&
          (!s.permission.object || s.permission.object===target.object)) &&
        !rows[stop].actions.some(a=>a.dispatched || a.disposition==='unknown') &&
        !rows[stop].prior_queries?.length && !rows[stop].reconciliation);
      if (verified) verified.pending={source:row,target,refs:terminal.records.slice(index,stop),
        record:prior.record,object_id:prior.object_id};
    } else if (readback) {
      const settled=settledReadback(root,batch,index,action,display);
      requireResume(!edit || prior.object_id===settled.object_id &&
        equal({...prior.record,title:display},settled.record));
      Object.assign(saved,settled);
    }
    if(!pending) objects.set(target.object,saved);
  }
  if (verified && refs.length>1) {
    verified.candidate=batch.binding?.candidate;
    verified.sources=[...objects.values()].filter(r=>r.object_id &&
      ['title','source','type','published','region'].every(k=>text(r.record[k])));
  }
}

function checkResume(root,current,previous,review,witness,successor,verified) {
  const ref=current.scope.resume_create;
  const keys=['account','dispatch_ref','identity','object','run_id','step_id','subject','write'];
  requireResume(ref && equal(Object.keys(ref).sort(),keys) && keys.every(k=>text(ref[k])) &&
    previous.run_id===ref.run_id && current.run_id!==ref.run_id && previous.dispatch_ref===ref.dispatch_ref &&
    current.instruction_ref===previous.instruction_ref && current.task_id===previous.task_id &&
    !previous.scope.resume_create && previous.executor==='midscene' && previous.mode==='interactive' &&
    previous.serial_batch===true && current.serial_batch===true && previous.p1Review===current.p1Review &&
    approvedReview(previous,current.executor,review) && witness.receipt_sha256===hash(JSON.stringify(previous)));
  const {attempt,ordered,effects,journal,observed}=reconcileEffects(root,current.task_id,
    ref.run_id,ref.dispatch_ref,undefined,current.dispatch_ref?current:undefined,successor);
  const {step,decision,claim}=effects[0];
  const scope=previous.scope, {writes,write_targets}=scope;
  const refs=[ref,...(current.scope.resume_prefix??[])];
  const used=refs.length,targets={...write_targets};
  for (const key of writes.slice(0,used)) delete targets[key];
  requireResume(equal(attempt,previous) && step.step_id===ref.step_id && claim?.object===ref.subject &&
    decision.allowed && decision.scope.effect==='create' && decision.scope.object===ref.object &&
    step.actions.some(a=>a.write===ref.write) &&
    decision.scope.account===scope.account_ref && decision.scope.environment===scope.environment &&
    decision.scope.entry===scope.target_ref && used<=effects.length && effects.slice(used).every(e=>!e.claim) &&
    writes[0]===ref.write && write_targets[ref.write].object===ref.object && write_targets[ref.write].effect==='create' &&
    equal(ordered.flatMap(s=>s.actions.filter(a=>a.write).map(a=>a.write)),writes) &&
    effects.length===writes.length && new Set(writes).size===writes.length &&
    effects.every(({decision,step},i)=>step.actions.some(a=>a.write===writes[i]) &&
      decision.scope.object===write_targets[writes[i]]?.object && decision.scope.effect===write_targets[writes[i]]?.effect) &&
    equal(current.scope,{...resumedScope(current,scope),resume_create:ref,
      ...(used>1 && {resume_prefix:refs.slice(1)}),
      ...(refs.at(-1).pending && !current.scope.writes.length ? {writes:[],write_targets:{}} :
        {writes:writes.slice(used),write_targets:targets})}));
  const history=fs.readFileSync(journal,'utf8').trim().split('\n').map(line=>JSON.parse(line));
  const claims=history.filter(r=>r.effect_reservation);
  const ids=history.filter(r=>r.dispatch_ref && r.p1Review===current.p1Review);
  requireResume(ids.at(-1).dispatch_ref===(successor?.dispatch_ref??current.dispatch_ref??ref.dispatch_ref) &&
    ids.filter(r=>r.dispatch_ref===ref.dispatch_ref || r.run_id===ref.run_id).length===1 &&
    history.every(r=>r.task_id===current.task_id) && claims[0]?.attempt_ref===ref.dispatch_ref &&
    claims[0].run_id===ref.run_id && claims[0].step_id===ref.step_id &&
    claims.length>=used && claims.every((r,i)=>{
      const owner=i<used?previous:i>used && successor?successor:current;
      return owner.dispatch_ref && r.attempt_ref===owner.dispatch_ref &&
        r.run_id===owner.run_id && r.step_id===effects[i]?.step.step_id;
    }));
  const batch=sealedBatch(root,previous,current);
  const {plan,stop,rows,terminal}=batch;
  if (used>1) {
    const marker=read(fileIn(root,path.join('临时','workflow',previous.run_id,'task-binding.json')));
    requireResume(marker.task_id===previous.task_id && text(marker.candidate) && equal(marker,batch.binding));
  }
  const create=previous.order.indexOf(ref.step_id);
  requireResume(create<stop && text(terminal.stop) && previous.decisions[stop].scope.effect==='read' &&
    rows.every((row,i)=>(refs.some(r=>r.step_id===row.step_id) || (!row.write && !row.actions.some(a=>a.write))) &&
      (i===stop || !row.stop && observed.get(row.step_id)==='observed')));
  prefixReceipts(root,batch,previous,effects,refs,stop,verified);

  // Only the initial login/common checks can precede the read that stopped.
  const steps=plan.cases.flatMap(c=>c.steps);
  const cut=steps.findIndex(s=>s.step_id!==scope.credential_entry && !/\/common_preconditions\/\d+$/.test(s.source_ref));
  requireResume(cut>=0 && cut<=create && previous.decisions.slice(0,cut).every(d=>d.scope.effect==='read'));
  // A first return belongs to the original write. A later screen cannot
  // recreate it, even when a stop prevented the first reading entirely.
  const last=refs.at(-1),before=previous.order.indexOf(last.step_id);
  const missed=stop===before+1 && !steps[stop].actions.length &&
    (steps[stop].display_order?.visible_order || last.pending);
  const restricted=last.pending && !current.scope.writes.length;
  const end=restricted?before+1+steps[before].readonly_steps.length:previous.order.length;
  const keep=new Set([...previous.order.slice(0,cut),...previous.order.slice(stop+Number(!!missed),end)]);
  const retained=s=>keep.has(s.step_id);
  const projected=cases=>remainingCases(cases,retained);
  requireResume(equal(current.order,[...keep]) && equal(current.intent,projected(previous.intent)) &&
    equal(current.decisions,previous.decisions.filter(retained)) && current.decisions.every(d=>d.allowed));
  samePlan(root,current,projected(plan.cases));
}

function sealedBatch(root,previous,current) {
  const ref=previous, scope=previous.scope;
  for(const [name,digest] of Object.entries(previous.files))
    requireResume(hash(fs.readFileSync(fileIn(root,name)))===digest);
  const dir=path.dirname(stepFile(root,previous,0));
  const saved=name=>read(fileIn(root,path.join(dir,'interactive-'+name+'.json')));
  const sealed=saved('reservation'), terminal=saved('end'), start=saved('start');
  const plan=read(fileIn(root,previous.steps_file));
  requireResume(equal(sealed.attempt,previous) && sealed.project===root && sealed.dispatch_ref===ref.dispatch_ref &&
    sealed.stage==='midscene' && sealed.run_id===ref.run_id && equal(sealed.scope,scope) &&
    sealed.request_sha256===previous.request_sha256 && sealed.plan_sha256===previous.files[previous.steps_file] &&
    hash(fs.readFileSync(fileIn(root,sealed.request)))===sealed.request_sha256 &&
    sealed.plan===path.join(dir,'midscene-plan.json') && hash(fs.readFileSync(fileIn(root,sealed.plan)))===sealed.plan_sha256 &&
    start.run_id===ref.run_id && start.request_sha256===sealed.request_sha256 && start.plan_sha256===sealed.plan_sha256 &&
    equal(plan.cases,read(fileIn(root,path.join(previous.snapshot,'steps.json')))) &&
    equal(read(fileIn(root,previous.plan_file)),read(fileIn(root,path.join(previous.snapshot,'packets.json')))) &&
    hash(fs.readFileSync(fileIn(root,path.join(previous.snapshot,'runner'))))===previous.files[previous.runner]);
  const stop=terminal.records.length-1;
  const rows=terminal.records.map((record,i)=>{
    const bytes=fs.readFileSync(fileIn(root,stepFile(root,previous,i)));
    requireResume(hash(bytes)===record.sha256);
    return JSON.parse(bytes);
  });
  remainingReads(previous,current,rows);
  return {dir,plan,stop,rows,terminal,binding:sealed.task_binding};
}

function samePlan(root,current,cases) {
  const next=read(fileIn(root,current.steps_file));
  const expected=cases.map((c,i)=>({...c,attempt_ref:next.cases[i].attempt_ref}));
  requireResume(equal(next.cases,expected) && next.run_id===current.run_id && next.approval_ref===current.scope.approval_ref);
}

// A second dispatch cannot be justified by a missing receipt. Only one
// failed locator and an explicitly cancelled, never-started SDK action
// combined with an independent empty lookup can consume this exception.
function cancelledReadback(root,current,endedAt) {
  const {resume_cancelled:ref,resume_create:created}=current.scope;
  requireResume(ref && created && equal(Object.keys(ref).sort(),
    ['check','dispatch_ref','run_id','sha256','step_id','subject','write']) &&
    Object.values(ref).every(text) && ref.subject!==created.subject && /^read-check\/check-\d+\/B\.json$/.test(ref.check));
  const base=path.dirname(ref.check);
  const bytes=name=>{
    const file=path.join(root,base,name);
    requireResume(fileIn(root,file)===file);
    return fs.readFileSync(file);
  };
  const hostBytes=bytes('host.json'),host=JSON.parse(hostBytes);
  const name=host.run_id.split('-readback-');
  requireResume(name.length===2 && text(name[0]) && name[1]===path.basename(base) &&
    (ref.run_id===name[0] || ref.run_id.endsWith('-'+name[0])) &&
    host.server.name==='chrome_devtools' && Number.isSafeInteger(host.pageId) &&
    (!endedAt || Date.parse(host.at)>Date.parse(endedAt)));
  const hashes=[hash(hostBytes)];
  const journal=path.join(root,'临时','workflow','midscene-consent',hash(current.task_id)+'.jsonl');
  const events=fs.readFileSync(fileIn(root,journal),'utf8').trim().split('\n').map(JSON.parse)
    .filter(r=>r.run_id===ref.run_id && r.step_id===ref.step_id && r.model_event);
  hashes.push(hash(JSON.stringify(events)));
  let stamp=Date.parse(host.at);
  for(const key of ['B','A']){
    const source=bytes(key+'.json'), item=JSON.parse(source);
    const {data,e}=item, title=key==='B'?ref.subject:created.subject, n=key==='B'?0:1;
    hashes.push(hash(source));
    requireResume(item.key===key && item.title===title && host.pageId===item.pageId && Date.parse(item.at)>stamp &&
      item.sha256===hash(bytes(key+'.png')) && (n===1 || hash(source)===ref.sha256) &&
      equal(data.filters,{title,published:['',''],source:'',effective:['','']}) &&
      data.page===1 && data.loading===false && data.empty===!n && data.hasNext===false &&
      data.state===(n?'ready':'empty') && Array.isArray(data.rows) && data.rows.length===n &&
      e.method==='POST' && e.sequence===n+1 && e.status===200 && e.success===true && e.complete===true &&
      e.page===1 && e.hasNext===false && e.total===n && e.checked===n && e.rows===n &&
      Array.isArray(e.ids) && e.ids.length===n &&
      (!n || text(e.ids[0]) && data.rows[0].title===title && data.rows[0].published===created.identity));
    stamp=Date.parse(item.at);
  }
  return hash(JSON.stringify(hashes));
}

function cancelledModel(root,journal,history,ref,action,scope,receipt) {
  const events=history.filter(r=>r.run_id===ref.run_id && r.model_event &&
    (r.step_id===ref.step_id || r.action_id===action.id));
  const [opened,m,result,stop]=events;
  const digest=s=>typeof s==='string' && /^[a-f0-9]{64}$/.test(s);
  requireResume(equal(events.map(r=>r.model_event),['action','attempt','result','stop']) &&
    events.every(r=>r.action_id===action.id && r.step_id===ref.step_id) &&
    m.attempt===1 && m.kind==='initial' && m.role==='locate' && m.endpoint==='/responses' &&
    m.reasoning_effort===scope.reasoning_effort && m.reasoning_effort==='high' &&
    m.service_tier===scope.service_tier && m.service_tier==='priority' && scope.model==='gpt-6.3-astra' &&
    ['model','provider','proxy','destination'].every(k=>text(scope[k]) && m.route[k]===scope[k]) &&
    digest(m.body_sha256) && /^[a-z0-9-]+$/i.test(m.request_id) && result.request_id===m.request_id &&
    history.filter(r=>r.request_id===m.request_id).length===2 &&
    result.status==='unknown' && result.response_model==='unverified' && result.usage==='unknown' &&
    result.service_tier_type==='missing' && result.service_tier==='unverified' &&
    result.priority_verified===false && result.priority_status==='invalid_response' &&
    stop.reason==='PRIORITY_UNVERIFIED' && stop.last_status==='unknown');
  const {locate,execution}=receipt;
  const times=[Date.parse(receipt.started_at),Date.parse(opened.at),locate.start_ms,Date.parse(m.at),
    Date.parse(result.at),Date.parse(stop.at),locate.end_ms,Date.parse(receipt.ended_at)];
  requireResume(times.every((n,i)=>Number.isSafeInteger(n) && (!i || times[i-1]<=n)) &&
    digest(receipt.execution_ref) && digest(execution.task_ref) && digest(locate.task_ref) &&
    locate.status==='failed' && !Object.hasOwn(locate,'center') && !Object.hasOwn(receipt,'hit') &&
    execution.operation==='Tap' && execution.status==='cancelled' &&
    execution.start_ms===null && execution.end_ms===null);
  const proof=m.model_input;
  requireResume(proof?.source==='current-business-viewport' && proof.object_sha256===hash(scope.object) &&
    proof.system_sha256==='6c2d4d40ad26aea2da945f9d88fff01fd6eaf6f472a669ce44ee08afcd726add' &&
    proof.text_sha256===hash('Find: '+action.intent));
  for(const [key,ext] of [['image','jpg'],['text','txt']]){
    const file=path.join(journal+'.inputs',m.request_id+'.'+ext);
    requireResume(proof[key+'_ref']===path.basename(journal)+'.inputs/'+path.basename(file) &&
      fileIn(root,file)===file && hash(fs.readFileSync(file))===proof[key+'_sha256']);
  }
}

function cancelledAction(root,dir,ref,created,step,scope,row,journal,history) {
  const {run_id,step_id,subject,write}=ref;
  const [action]=row.actions;
  requireResume(row.step_id===step_id && row.stop==='E_MIDSCENE_UNCONFIRMED' && row.actions.length===1 &&
    action.id===step.actions[0].id && action.intent===step.actions[0].intent && action.kind==='click' &&
    action.write===write && action.require_hit===true && action.dispatched===false &&
    action.disposition==='unknown' && action.evidence?.actor==='midscene' &&
    row.write?.id===write && row.write.subject===subject && row.write.action_id===action.id &&
    row.write.outcome==='unknown' && equal(row.write.traffic,[]) && row.signals?.termination==='cancelled' &&
    equal(row.signals.traffic,[]) && equal(row.signals.late_responses,[]) && row.signals.native===null);
  const {ref:file,sha256,...receipt}=action.evidence.receipt;
  requireResume(receipt.actor==='midscene' && receipt.run_id===run_id && receipt.case_id===row.case_id &&
    receipt.step_id===step_id && receipt.action_id===action.id && receipt.tool==='aiTap' &&
    receipt.returned===false && receipt.verified===false && receipt.sdk_version==='1.17.7' &&
    receipt.model_stop==='PRIORITY_UNVERIFIED' && /^midscene-[a-z0-9-]+\.json$/i.test(file));
  const bytes=fs.readFileSync(fileIn(root,path.join(dir,file)));
  requireResume(hash(bytes)===sha256 && equal(JSON.parse(bytes),receipt));
  for(const kind of ['write','result']){
    const item=read(fileIn(root,path.join(dir,'interactive-'+kind+'-01.json')));
    requireResume(item.run_id===run_id && item.id===write && item.subject===subject && item.action_id===action.id &&
      (kind!=='result' || item.outcome==='unknown'));
  }
  const [guard]=row.effect_checks;
  const matches=(field,value)=>field?.passed===true && field.actor==='playwright' && field.phase==='before' &&
    field.actual===value && field.expected===value;
  requireResume(row.effect_checks.length===1 && guard.verified===true && guard.phase==='before' &&
    guard.action===action.id && guard.step_id===step_id && guard.write===write &&
    guard.fields.object.ref===scope.object && guard.fields.account.ref===scope.account &&
    row.checks.length===3 &&
    [['object','title',subject],['account','actor',created.account],['state','ready',true]].every(([key,id,value])=>
      guard.fields[key].count===1 && matches(guard.fields[key],value) && matches(row.checks.find(c=>c.id===id),value)));
  cancelledModel(root,journal,history,ref,action,scope,receipt);
}

// The original claim survives. This exclusive witness belongs to the same
// claim across attempts and is never removed, even if the caller crashes.
function fulfillmentPath(attempt) {
  const {dispatch_ref,step_id}=attempt.scope.resume_cancelled;
  return path.join(path.dirname(attempt.snapshot),'fulfill-'+hash(JSON.stringify([dispatch_ref,step_id]))+'.json');
}

function fulfillment(attempt) {
  const file=fulfillmentPath(attempt);
  const journal=path.dirname(attempt.snapshot).slice(0,-'.attempts'.length);
  const rows=fs.readFileSync(journal,'utf8').trim().split('\n').map(JSON.parse)
    .filter(r=>r.fulfilled===path.basename(file));
  if (!rows.length && !fs.existsSync(file)) return false;
  const record=read(file);
  const {task_id,run_id,dispatch_ref,scope}=attempt;
  requireResume(rows.length===1 && record.task_id===task_id && record.run_id===run_id &&
    record.dispatch_ref===dispatch_ref && equal(record.original,scope.resume_cancelled) &&
    rows[0].task_id===task_id && rows[0].run_id===run_id && rows[0].attempt_ref===dispatch_ref &&
    rows[0].sha256===hash(JSON.stringify(record)));
  return true;
}

function requireUnused(attempt) {
  if (fulfillment(attempt)) throw Error('E_ATTEMPT_WRITE_RESERVED');
}

function fulfillCancelled(root,attempt,subject) {
  const {task_id,run_id,dispatch_ref,snapshot,scope}=attempt;
  const started=read(fileIn(root,path.join(snapshot,'started.json')));
  requireResume(scope.resume_cancelled.subject===subject && started.task_id===task_id && started.run_id===run_id &&
    started.dispatch_ref===dispatch_ref && started.actor==='interactive-midscene');
  requireUnused(attempt);
  const file=fulfillmentPath(attempt);
  const record={task_id,run_id,dispatch_ref,original:scope.resume_cancelled,at:new Date().toISOString()};
  emit(file,record);
  const journal=path.dirname(snapshot).slice(0,-'.attempts'.length);
  const witness={task_id,run_id,attempt_ref:dispatch_ref,fulfilled:path.basename(file),sha256:hash(JSON.stringify(record))};
  fs.appendFileSync(journal,JSON.stringify(witness)+'\n',{flush:true});
}

function checkCancelled(root,current,previous,successor) {
  const {resume_cancelled:ref,resume_create:created}=current.scope;
  requireResume(previous.run_id===ref.run_id && previous.dispatch_ref===ref.dispatch_ref &&
    !previous.scope.resume_cancelled && current.run_id!==previous.run_id &&
    current.instruction_ref===previous.instruction_ref && current.p1Review===previous.p1Review &&
    current.serial_batch===true && equal(current.order,previous.order) &&
    equal(current.intent,previous.intent) && equal(current.decisions,previous.decisions) &&
    equal(current.scope,{...resumedScope(current,previous.scope),resume_cancelled:ref}) &&
    current.scope.writes[0]===ref.write && current.scope.write_targets[ref.write].effect==='create');
  const {journal,effects,observed}=reconcileEffects(root,current.task_id,ref.run_id,ref.dispatch_ref,
    undefined,successor??(current.dispatch_ref?current:undefined));
  const history=fs.readFileSync(journal,'utf8').trim().split('\n').map(JSON.parse);
  const runs=history.filter(r=>r.dispatch_ref && r.p1Review===current.p1Review);
  const offset=successor?-3:current.dispatch_ref?-2:-1;
  const prev=runs.at(offset),source=runs.at(offset-1);
  requireResume(prev.dispatch_ref===ref.dispatch_ref && source.dispatch_ref===created.dispatch_ref &&
    source.run_id===created.run_id && previous.previous_ref===source.dispatch_ref &&
    prev.receipt_sha256===hash(JSON.stringify(previous)));
  const original=read(fileIn(root,path.join(journal+'.attempts',hash(created.run_id)+'.json')));
  checkResume(root,previous,original,previous.repair_review,source,successor??current);
  const {dir,plan,rows,terminal}=sealedBatch(root,previous,current);
  samePlan(root,current,plan.cases);
  const {step,decision,claim}=effects[0];
  requireResume(step.step_id===ref.step_id && step.actions.length===1 && step.actions[0].write===ref.write &&
    claim?.object===ref.subject && decision.allowed && decision.scope.effect==='create' &&
    decision.scope.account===current.scope.account_ref && decision.scope.recovery==='retry' &&
    decision.scope.environment===current.scope.environment && decision.scope.entry===current.scope.target_ref &&
    observed.get(step.step_id)==='unknown' && rows.slice(0,-1).every(row=>!row.stop && !row.write &&
      !row.actions.some(a=>a.write) && observed.get(row.step_id)==='observed') &&
    current.readback_sha256===cancelledReadback(root,current,terminal.ended_at));
  cancelledAction(root,dir,ref,created,step,decision.scope,rows.at(-1),journal,history);
  const used=history.filter(r=>r.fulfilled);
  requireResume(!used.length || current.dispatch_ref && used.length===1 && fulfillment(current));
  if (current.dispatch_ref && !used.length) requireUnused(current);
  if (history.some(r=>r.effect_reservation && r.attempt_ref===current.dispatch_ref))
    requireResume(used.length===1);
}

// A completed retry belongs to the original claim. It is not a new claim.
// Validate the event sequence before accepting the second object's identity.
function orderedTimes(...times) {
  const ms=times.map(t=>typeof t==='string'?Date.parse(t):t);
  requireResume(ms.every((t,i)=>Number.isSafeInteger(t) && (!i || t>=ms[i-1])));
}

function secondReceipt(root,previous,dir,row,ref,history,decision) {
  const {run_id,step_id,write}=ref;
  const scope=decision.scope;
  requireResume(!row.write?.pending_readback);
  acceptedWrite(root,dir,row,ref,scope.account,false,1,ref.subject,false);
  const [action]=row.actions;
  const receipt=action.evidence.receipt;
  const {locate,execution,hit}=receipt;
  const [traffic]=row.write.traffic;
  const saved=kind=>read(fileIn(root,path.join(dir,'interactive-'+kind+'-01.json')));
  const guards=row.effect_checks;
  const events=history.filter(r=>r.run_id===run_id && r.model_event &&
    (r.step_id===step_id || r.action_id===action.id));
  const [opened,m,result]=events;
  const used=history.find(r=>r.fulfilled);
  const fulfilled=read(fileIn(root,fulfillmentPath(previous)));
  const record=history.find(r=>r.run_id===run_id && r.step_record && r.step_id===step_id);
  const prior=history.find(r=>r.run_id===run_id && r.step_record && r.step_id===previous.order[row.sequence-2]);
  requireResume(fulfillment(previous) && prior && history.indexOf(prior)<history.indexOf(used) &&
    history.indexOf(used)<history.indexOf(opened) && history.indexOf(result)<history.indexOf(record) &&
    equal(events.map(r=>r.model_event),['action','attempt','result']) &&
    events.every(r=>r.step_id===step_id && r.action_id===action.id) &&
    m.attempt===1 && m.kind==='initial' && m.role==='locate' && text(m.request_id) &&
    history.filter(r=>r.request_id===m.request_id).length===2 &&
    m.service_tier===scope.service_tier && m.reasoning_effort===scope.reasoning_effort &&
    ['model','provider','proxy','destination'].every(k=>m.route[k]===scope[k]) &&
    result.request_id===m.request_id && result.status===200 && result.response_model===scope.model &&
    result.priority_verified===true && result.priority_status==='verified' &&
    ['fast','priority'].includes(result.service_tier));
  requireResume(row.actions.length===1 && action.evidence.actor==='midscene' && action.require_hit===true &&
    action.kind==='click' && receipt.tool==='aiTap' && hit?.approved===true &&
    locate.status==='finished' && equal(locate.center,[hit.x,hit.y]) &&
    execution.operation==='Tap' && execution.status==='finished' &&
    equal(row.signals.traffic.filter(t=>t.write),[traffic]) && traffic.write===write &&
    traffic.http_status>=200 && traffic.http_status<300 && row.signals.termination==='complete' &&
    guards.length===3 && equal(guards[0].remaining,previous.scope.writes) &&
    guards.slice(1).every(g=>equal(g.remaining,previous.scope.writes.slice(1))));
  const guardTimes=g=>[g.at,...Object.values(g.fields).map(f=>f.at)];
  orderedTimes(row.started_at,...guardTimes(guards[0]),fulfilled.at,saved('write').at,
    receipt.started_at,opened.at,locate.start_ms,m.at,result.at,locate.end_ms,
    ...guardTimes(guards[1]),execution.start_ms,execution.end_ms,receipt.ended_at);
  orderedTimes(execution.start_ms,traffic.started_at,traffic.response_at,traffic.ended_at,
    ...guardTimes(guards[2]),saved('result').at,row.ended_at);
}

function checkSecond(root,current,previous,witness) {
  const {resume_second:ref,resume_create:first}=current.scope;
  const {resume_cancelled:cancelled,...base}=previous.scope;
  const keys=['account','dispatch_ref','identity','object','run_id','step_id','subject','write'];
  requireResume(ref && equal(Object.keys(ref).sort(),keys) && keys.every(k=>text(ref[k])) &&
    cancelled && previous.serial_batch===true && previous.executor==='midscene' &&
    previous.run_id===ref.run_id && previous.dispatch_ref===ref.dispatch_ref &&
    current.run_id!==ref.run_id && current.instruction_ref===previous.instruction_ref &&
    current.p1Review===previous.p1Review && !previous.scope.resume_second &&
    ref.step_id===cancelled.step_id && ref.subject===cancelled.subject && ref.write===cancelled.write &&
    ref.account===first.account && ref.object!==first.object && ref.subject!==first.subject &&
    base.writes[0]===ref.write && equal(base.write_targets[ref.write],{object:ref.object,effect:'create'}));
  const targets={...base.write_targets};
  delete targets[ref.write];
  requireResume(equal(current.scope,{...resumedScope(current,base),
    resume_second:ref,writes:base.writes.slice(1),write_targets:targets}) &&
    Object.values(targets).every(t=>t.effect!=='create'));
  const journal=fileIn(root,path.join('临时','workflow','midscene-consent',hash(current.task_id)+'.jsonl'));
  const history=fs.readFileSync(journal,'utf8').trim().split('\n').map(JSON.parse);
  const runs=history.filter(r=>r.dispatch_ref && r.p1Review===current.p1Review);
  const live=current.dispatch_ref?current:undefined;
  const offset=live?-2:-1;
  const cancelledAttempt=read(fileIn(root,path.join(journal+'.attempts',hash(cancelled.run_id)+'.json')));
  requireResume(equal(runs.at(offset),witness) && previous.previous_ref===cancelled.dispatch_ref &&
    [first,cancelled,ref,...(live?[live]:[])].every(r=>
      history.filter(h=>h.dispatch_ref && (h.dispatch_ref===r.dispatch_ref || h.run_id===r.run_id)).length===1));
  checkCancelled(root,previous,cancelledAttempt,live);
  const {dir,plan,rows,stop,terminal}=sealedBatch(root,previous,current);
  const ordered=executionOrder(previous);
  const observed=observedSteps(root,previous,ordered,history);
  const create=previous.order.indexOf(ref.step_id);
  const step=ordered[create],decision=previous.decisions[create];
  const started=read(fileIn(root,path.join(previous.snapshot,'started.json')));
  const start=read(fileIn(root,path.join(dir,'interactive-start.json')));
  requireResume(previous.snapshot===path.join(journal+'.attempts',ref.dispatch_ref) &&
    started.task_id===current.task_id && started.dispatch_ref===ref.dispatch_ref &&
    started.run_id===ref.run_id && started.actor==='interactive-midscene' &&
    equal(start.binding,terminal.binding) && start.started_at===terminal.started_at &&
    create>0 && create<stop && decision.step_id===ref.step_id && decision.scope.object===ref.object &&
    step.actions.length===1 && step.actions[0].write===ref.write &&
    rows[create].write?.action_id===step.actions[0].id && rows[create].actions[0].intent===step.actions[0].intent &&
    previous.decisions[stop].scope.effect==='read' && terminal.stop==='E_MIDSCENE_AUTHORITY' &&
    rows[stop].actions.length===1 && rows[stop].actions[0].disposition==='not-dispatched' &&
    rows[stop].actions[0].dispatched===false && rows[stop].actions[0].evidence===null &&
    rows[stop].actions[0].id===ordered[stop].actions[0].id && rows[stop].signals.termination==='cancelled' &&
    rows.every((row,i)=>equal(row.binding,start.binding) && equal(row.signals.late_responses,[]) &&
      (i===create || (!row.write && !row.actions.some(a=>a.write) && !row.signals.traffic.some(t=>t.write))) &&
      (i===stop || !row.stop && observed.get(row.step_id)==='observed')));
  orderedTimes(previous.at,start.started_at,started.at,...rows.flatMap(row=>[row.started_at,row.ended_at]),
    terminal.ended_at,live?live.at:Date.now());
  secondReceipt(root,previous,dir,rows[create],ref,history,decision);

  // The completed creation is a consecutive special-precondition group
  // within one case. Preserve all preceding cases and every subsequent read.
  const owner=plan.cases.find(c=>c.steps.some(s=>s.step_id===ref.step_id));
  const end=owner.steps.findIndex(s=>s.step_id===ref.step_id);
  const prefix=(owner.case_id??owner.id)+'/special_preconditions/';
  const index=s=>s?.source_ref?.startsWith(prefix)?Number(s.source_ref.slice(prefix.length)):NaN;
  let begin=end;
  while (begin>0 && index(owner.steps[begin-1])===index(owner.steps[begin])-1) begin--;
  const prep=owner.steps.slice(begin,end+1);
  requireResume(begin<end && prep.every(s=>Number.isSafeInteger(index(s)) && index(s)>0));
  const drop=new Set(prep.map(s=>s.step_id));
  const keep=s=>!drop.has(s.step_id);
  const project=cases=>remainingCases(cases,keep);
  requireResume(equal(current.order,previous.order.filter(id=>!drop.has(id))) &&
    equal(current.intent,project(previous.intent)) &&
    equal(current.decisions,previous.decisions.filter(keep)) && current.decisions.every(d=>d.allowed));
  samePlan(root,current,project(plan.cases));
}

function verifyResumeCreate(outputRoot,attempt,verified) {
  if (Object.hasOwn(attempt.scope??{},'resume_prefix') && !attempt.scope.resume_create)
    throw Error('E_RESUME_CREATE');
  if (Object.hasOwn(attempt.scope??{},'resume_second') && !attempt.scope.resume_create)
    throw Error('E_RESUME_CREATE');
  if (Object.hasOwn(attempt.scope??{},'resume_cancelled') && !attempt.scope.resume_create)
    throw Error('E_RESUME_CANCELLED');
  if (!Object.hasOwn(attempt.scope??{},'resume_create')) return;
  const root=fs.realpathSync(outputRoot);
  const journal=path.join(root,'临时','workflow','midscene-consent',hash(attempt.task_id)+'.jsonl');
  const history=fs.readFileSync(fileIn(root,journal),'utf8').trim().split('\n').map(line=>JSON.parse(line));
  const runs=history.filter(r=>r.dispatch_ref && r.p1Review===attempt.p1Review);
  const witness=runs.at(-2), current=runs.at(-1);
  requireResume(current?.receipt_sha256===hash(JSON.stringify(attempt)) && current.dispatch_ref===attempt.dispatch_ref &&
    current.run_id===attempt.run_id && witness?.dispatch_ref===attempt.previous_ref &&
    equal(read(fileIn(root,path.join(journal+'.attempts',hash(attempt.run_id)+'.json'))),attempt));
  const previous=read(fileIn(root,path.join(journal+'.attempts',hash(witness.run_id)+'.json')));
  const content=new Map();
  for(const [name,digest] of Object.entries(attempt.files)) {
    const bytes=fs.readFileSync(fileIn(root,name));
    requireResume(hash(bytes)===digest);
    content.set(name,bytes);
  }
  reviewedChanges(root,previous,attempt,content,attempt.repair_review,witness,verified);
  return attempt.scope.resume_create;
}

// Replay the exact cancellation exception without reserving, starting or
// fulfilling anything. A later continuation may already own the remaining effects.
function verifyCancelledProjection(outputRoot,current) {
  const root=fs.realpathSync(outputRoot);
  const journal=fileIn(root,path.join('临时','workflow','midscene-consent',hash(current.task_id)+'.jsonl'));
  const runs=fs.readFileSync(journal,'utf8').trim().split('\n').map(JSON.parse)
    .filter(r=>r.dispatch_ref && r.p1Review===current.p1Review);
  const index=runs.findIndex(r=>r.dispatch_ref===current.dispatch_ref);
  requireResume(index>=2 && runs.length-index<=2);
  const load=w=>{
    const a=read(fileIn(root,path.join(journal+'.attempts',hash(w.run_id)+'.json')));
    requireResume(a.task_id===current.task_id && a.dispatch_ref===w.dispatch_ref && a.run_id===w.run_id &&
      a.snapshot===path.join(journal+'.attempts',a.dispatch_ref) && hash(JSON.stringify(a))===w.receipt_sha256);
    return a;
  };
  const attempt=load(runs[index]),previous=load(runs[index-1]);
  requireResume(equal(attempt,current) && attempt.previous_ref===previous.dispatch_ref);
  const next=runs[index+1] && load(runs[index+1]);
  requireResume(!next || next.previous_ref===attempt.dispatch_ref && next.scope.resume_second?.run_id===attempt.run_id);
  fileIn(root,fulfillmentPath(attempt));
  checkCancelled(root,attempt,previous,next);
  return fulfillment(attempt);
}

module.exports = {reserve,stageAttempt,start,claimEffect,recordStep,originalEffects,verifyResumeCreate,verifyCancelledProjection};
