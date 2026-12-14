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
  if (!equal(previous.intent,current.intent) || !equal(scope(previous),scope(current)))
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
      confirmation:s.confirmation,write_guard:s.write_guard,rebind_to:s.rebind_to,checks:s.checks,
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
  const actual = mode==='interactive' ? JSON.parse(content.get(exp.steps)).cases : cases;
  if (mode==='standard' && !equal(JSON.parse(content.get(exp.steps)),cases)) throw Error('E_ATTEMPT_FILE');
  const folder = decision.journal+'.attempts';
  if (!fs.existsSync(folder)) fs.mkdirSync(folder);
  if (fs.lstatSync(folder).isSymbolicLink()) throw Error('E_ATTEMPT_PATH');
  const file = path.join(folder,hash(runId)+'.json');
  const versions = actual.map(c=>({case_id:c.case_id ?? c.id,branch_id:c.branch_id,
    case_version:c.case_version ?? hash(JSON.stringify(c)),attempt_ref:c.attempt_ref ?? c.attempt ?? '1'}));
  const current = {...(p1Review && {p1Review}),task_id:decision.task_id,run_id:runId,executor,mode,runner,files,versions,technical,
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
  if (decision.decisions.some(d=>d.allowed && d.scope.effect!=='read' && fs.existsSync(effectFile(folder,d.scope))))
    throw Error('E_ATTEMPT_WRITE_RESERVED');
  const dispatch_ref = randomUUID();
  const snapshot = path.join(folder,dispatch_ref);
  fs.mkdirSync(snapshot);
  fs.writeFileSync(path.join(snapshot,'runner'),content.get(runner),{flag:'wx'});
  emit(path.join(snapshot,'packets.json'),packets);
  emit(path.join(snapshot,'steps.json'),actual);
  const receipt = {...current,content_sha256,request_sha256,dispatch_ref,snapshot,changed_files,
    previous_ref:previous?.dispatch_ref,repair_review,at:new Date().toISOString()};
  emit(file,receipt);
  const {task_id,run_id} = receipt;
  fs.appendFileSync(decision.journal,JSON.stringify({task_id,run_id,dispatch_ref,content_sha256,file,p1Review})+'\n');
  return read(file);
}

function effectFile(folder,scope) {
  // Task, object and actual effect survive changes of run, executor session,
  // model, script and account. A missing result never restores a consumed write.
  return path.join(folder,'write-'+hash(JSON.stringify([scope.object,scope.effect]))+'.json');
}

function claimEffect(attempt,stepId) {
  if (!attempt) return;
  const decision = attempt.decisions.find(d=>d.step_id===stepId && d.allowed);
  if (!decision) throw Error('E_ATTEMPT_SCOPE');
  if (decision.scope.effect==='read') return;
  const {task_id,run_id,dispatch_ref,snapshot} = attempt;
  const file = effectFile(path.dirname(snapshot),decision.scope);
  try {
    emit(file,{task_id,run_id,dispatch_ref,step_id:stepId,scope:decision.scope,at:new Date().toISOString()});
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

function stageAttempt({handoff,outputRoot,runId,consent,cases,decision,runner,actor,p1Review}) {
  const root = fs.realpathSync(outputRoot);
  const file = fileIn(root,runner);
  const name = path.relative(root,file);
  const attempt = handoff?.attempt ?? reserve({outputRoot,runId,consent,cases,execution:{
    explore:{run_id:runId,mode:'standalone',runner:name,files:{[name]:hash(fs.readFileSync(file))},
      technical:consent.technical,repair_review:consent.repair_review},plan:{},packets:cases
  }},decision,p1Review);
  if (attempt.run_id!==runId || attempt.task_id!==decision.task_id ||
      !equal(cases,read(path.join(attempt.snapshot,'steps.json'))) ||
      !equal(attempt.decisions,JSON.parse(JSON.stringify(decision.decisions)))) throw Error('E_ATTEMPT_INPUT');
  start(attempt,root,file,actor);
  return attempt;
}

module.exports = {reserve,stageAttempt,start,claimEffect};
