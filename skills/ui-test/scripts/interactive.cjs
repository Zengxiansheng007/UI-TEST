'use strict';
const fs=require('node:fs');
const {join,resolve,relative,isAbsolute,sep}=require('node:path');
const {createHash,randomUUID}=require('node:crypto');
const {isDeepStrictEqual:equal}=require('node:util');
const {beginWindow,observeTraffic,orderedReadbacks,reviewSuccess}=require('./interactive_monitor.cjs');

const now=()=>new Date().toISOString();
const sha=bytes=>createHash('sha256').update(bytes).digest('hex');
const fileHash=file=>sha(fs.readFileSync(file));
const read=file=>JSON.parse(fs.readFileSync(file,'utf8'));
const emit=(file,row)=>fs.writeFileSync(file,JSON.stringify(row),{flag:'wx',flush:true});
const number=i=>String(i).padStart(2,'0');
const text=v=>typeof v==='string' && v.trim().length>0;
function requireFact(condition,reason) {
  if (!condition) throw Error('E_INTERACTIVE_'+reason);
}

// Host supplies Playwright locators, never a precomputed pass or a value-only assertion.
async function readChecks(page,checks,phase='after',step) {
  requireFact(Array.isArray(checks) && checks.length,'CHECKS_MISSING');
  const rows=[];
  for (const {id,label,locator,kind,expected,private:hide=false} of checks) {
    requireFact(text(id) && text(label) && !rows.some(r=>r.id===id) &&
      ['string','boolean'].includes(typeof expected),'CHECK');
    requireFact(locator?.page()===page && !page.isClosed?.(),'CHECK_BINDING');
    const count=await locator.count();
    const visible=count===1 && await locator.isVisible();
    if (visible!==true) {
      // Only a planned display assertion can be absent. Never guess a
      // target, suppress a locator exception or waive a write prerequisite.
      requireFact(locator.page()===page && !page.isClosed?.(),'CHECK_BINDING');
      requireFact(visible===false && (count===0 || count===1) && phase==='after' && hide===false &&
        !step?.credential_entry && !step?.expected_rejection &&
        Array.isArray(step?.required_for_next) && step.required_for_next.length &&
        !step.required_for_next.includes(id) &&
        (['text','contains'].includes(kind) && text(expected) || kind==='visible' && expected===true),
        'CHECK_AMBIGUOUS');
      rows.push({id,label,kind,actor:'playwright',phase,at:now(),private:false,passed:false,
        display_count:count,actual:count===0?'未找到展示项':'展示项不可见',expected});
      continue;
    }
    const timeout={timeout:3000};
    let observed;
    if (kind==='value') observed=await locator.inputValue(timeout);
    else if (kind==='raw-text') observed=await locator.innerText(timeout);
    else if (kind==='text' || kind==='contains') observed=(await locator.innerText(timeout)).trim();
    else if (kind==='selected') observed=(await locator.getAttribute('aria-selected',timeout))==='true';
    else if (kind==='enabled') observed=await locator.isEnabled(timeout);
    else if (kind==='checked') observed=await locator.isChecked(timeout);
    else if (kind==='editable') observed=await locator.isEditable(timeout);
    else if (kind==='visible') observed=await locator.isVisible();
    else requireFact(false,'CHECK_KIND');
    requireFact(locator.page()===page && !page.isClosed?.(),'CHECK_BINDING');
    const passed=kind==='contains'?text(expected) && observed.includes(expected):observed===expected;
    rows.push({id,label,kind,actor:'playwright',phase,at:now(),private:hide,passed,
      actual:hide?(passed?'受控值一致':'受控值不一致'):observed,expected:hide?'受控值一致':expected});
  }
  return rows;
}

function writeFile(h,index,result=false) {
  return join(h.output,'interactive-'+(result?'result':'write')+'-'+number(index+1)+'.json');
}
const liveReadbacks=new WeakMap();
function claimWrite(h,action,subject,proof) {
  if (h.stage==='midscene' && h.model_decision || h.stage==='explore-chrome' && h.scope.write_targets)
    requireFact(proof?.verified && proof.phase==='before' && proof.action===action.id &&
      proof.write===action.write && proof.remaining[0]===action.write,'EFFECT_PROOF');
  const index=h.scope.writes.indexOf(action.write);
  requireFact(index>=0 && text(subject) && text(action.id),'NOT_APPROVED');
  const targets=h.scope.write_targets, target=targets?.[action.write];
  if (targets) requireFact(target && text(target.object),'NOT_APPROVED');
  const original=require('./effect_guard.cjs').verifiedResume(h);
  if (original?.pending) requireFact(liveReadbacks.get(h)?.pendingSettled?.()===true,'WRITE_PRECONDITION');
  let created=false;
  if (original) {
    const sources=(h.scope.resume_prefix??[]).filter(item=>item.effect==='create');
    for (const source of [original,h.scope.resume_second,...sources].filter(Boolean)) {
      const same=source.object===target.object;
      requireFact(same===(source.subject===subject) && !(same && created),'WRITE_PRECONDITION');
      created ||= same;
    }
  }
  for (let i=0;i<index;i++) {
    const item=read(writeFile(h,i)),prior=read(writeFile(h,i,true));
    const previous=targets?.[prior.id], same=!targets || previous?.object===target.object;
    requireFact(prior.run_id===h.run_id && prior.id===h.scope.writes[i] && text(prior.subject) &&
      (prior.subject===subject)===same &&
      item.run_id===prior.run_id && item.id===prior.id && item.action_id===prior.action_id &&
      item.subject===prior.subject && (prior.outcome==='accepted' ||
        liveReadbacks.get(h)?.reconciled(prior,f=>fileHash(join(h.output,f)))),'WRITE_PRECONDITION');
    if (targets && same) {
      requireFact(previous.effect!==target.effect && previous.effect!=='delete','WRITE_PRECONDITION');
      created ||= previous.effect==='create';
    }
  }
  if (target) requireFact(created===(target.effect!=='create'),'WRITE_PRECONDITION');
  if (h.attempt)
    requireFact(text(action.step_id) && proof?.step_id===action.step_id,'EFFECT_PROOF');
  // Reserve the actual business effect before any route-specific dispatch.
  // Run, account, packet, temporary aliases and model do not renew it.
  // A proven non-dispatch may only resume via the existing cancellation ledger.
  if (h.project && !(h.attempt && h.scope.resume_cancelled && h.scope.resume_cancelled.step_id===action.step_id)) {
    const folder=join(h.project,'临时','workflow');
    fs.mkdirSync(folder,{recursive:true});
    const intent=target?.effect ?? ({insert:'create',update:'edit'})[action.write] ?? action.write;
    const key=sha(JSON.stringify([h.scope.environment,subject,intent]));
    const receipt={run_id:h.run_id,id:action.write,step_id:action.step_id,action_id:action.id,at:now()};
    try {
      if (h.task_binding && target) {
        // Keep the original project-wide subject lock too: a different task or
        // executor must not be able to retry an already dispatched effect.
        const effectKey=sha(JSON.stringify([h.task_binding.task_id,target.object,intent]));
        emit(join(folder,'task-effect-'+effectKey+'.json'),receipt);
      }
      emit(join(folder,'interactive-effect-'+key+'.json'),receipt);
    } catch (error) {
      requireFact(error.code!=='EEXIST','EFFECT_SPENT');
      throw error;
    }
  }
  if (h.attempt)
    require(join(h.child_skill,'scripts','attempt_binding.cjs')).claimEffect(h.attempt,action.step_id,subject);
  emit(writeFile(h,index),{run_id:h.run_id,id:action.write,action_id:action.id,subject,at:now()});
}
function finishWrite(h,action,subject,outcome) {
  const index=h.scope.writes.indexOf(action.write);
  requireFact(index>=0 && ['accepted','rejected','not-dispatched','unknown'].includes(outcome),'WRITE_RESULT');
  const item=read(writeFile(h,index));
  requireFact(item.run_id===h.run_id && item.id===action.write && item.action_id===action.id &&
    item.subject===subject,'WRITE_BINDING');
  emit(writeFile(h,index,true),{...item,outcome,at:now()});
}

function verifyCandidate(h) {
  const files=[];
  const layout=read(join(h.suite,'references','suite-layout.json'));
  const report=fs.realpathSync(resolve(h.suite,layout['execution-report']??'../execution-report'));
  requireFact(fs.statSync(join(report,'SKILL.md')).isFile(),'TASK_CANDIDATE');
  for (const root of [h.suite,h.child_skill,report]) {
    const dir=join(root,'scripts');
    for (const name of fs.readdirSync(dir,{recursive:true})) {
      if (!/\.(py|cjs|js|mjs|json)$/.test(name) || !fs.statSync(join(dir,name)).isFile()) continue;
      files.push([root.split(sep).at(-1)+'/scripts/'+name.split(sep).join('/'),fileHash(join(dir,name))]);
    }
  }
  files.sort(([a],[b])=>a<b?-1:a>b?1:0);
  requireFact(h.task_binding?.candidate===sha(JSON.stringify(files)),'TASK_CANDIDATE');
}

function reservation({handoff:h,runner,approvedSha256}) {
  const {suite,request,files,plan,observer,project,stage,run_id,output}=h;
  function inside(folder,file) {
    const rel=relative(folder,file);
    return rel && !isAbsolute(rel) && !rel.split(sep).includes('..') &&
      fs.realpathSync(file)===resolve(file);
  }
  requireFact(fileHash(request)===approvedSha256 && h.request_sha256===approvedSha256,'APPROVAL');
  const source=read(request), exp=source.explore, chrome=exp.executor==='chrome';
  requireFact(resolve(suite,'scripts','interactive.cjs')===__filename && h.entry===__filename &&
    resolve(source.suite)===suite && resolve(source.project)===project &&
    ['chrome','midscene'].includes(exp.executor) && exp.mode==='interactive' && exp.run_id===run_id &&
    stage===(chrome?'explore-chrome':'midscene') && source.plan.kind==='packets' &&
    equal(source.scope,h.scope) && equal(files,exp.files),'REQUEST');
  const leaf=(chrome?'x':'m')+sha(JSON.stringify([run_id])).slice(0,16);
  requireFact(output===join(project,'运行',leaf) && inside(join(project,'运行'),output) && inside(output,plan) &&
    equal(read(join(output,'interactive-reservation.json')),h),'RESERVATION');
  requireFact(resolve(suite,'scripts','observer')===observer &&
    resolve(suite,'..',chrome?'explore-chrome':'explore')===h.child_skill &&
    resolve(runner)===h.runner && h.runner===resolve(project,exp.runner),'RUNNER');
  for (const key of new Set([source.plan.file,exp.runner,exp.steps,...Object.keys(files)])) {
    const p=resolve(project,key);
    requireFact(inside(project,p) && fileHash(p)===files[key],'FILE');
  }
  const claim={request_sha256:h.request_sha256,plan_sha256:h.plan_sha256};
  const trace=join(project,'临时','workflow');
  requireFact(equal(read(join(trace,run_id,'explore-claim.json')),claim) &&
    equal(read(join(trace,'interactive-'+sha(h.dispatch_ref ?? h.scope.approval_ref)+'.json')),claim),'CLAIM');
  if (!chrome && h.scope.poc)
    requireFact(source.midscene_consent && h.model_decision &&
      h.model_decision.task_id===source.midscene_consent.task_id &&
      equal(h.model_decision.decisions,h.attempt?.decisions) &&
      h.model_decision.decisions.every(d=>d.allowed===true),'CONSENT');
  if (!chrome && source.midscene_consent) {
    const attempt=h.attempt;
    requireFact(text(h.dispatch_ref) && attempt?.dispatch_ref===h.dispatch_ref &&
      attempt.run_id===run_id && attempt.executor===exp.executor && attempt.mode===exp.mode &&
      attempt.request_sha256===approvedSha256 && equal(attempt.files,files) &&
      attempt.task_id===source.midscene_consent.task_id &&
      equal(read(join(attempt.snapshot,'steps.json')),read(plan).cases) &&
      fileHash(join(attempt.snapshot,'runner'))===fileHash(runner),'ATTEMPT');
  }
  const approved=read(plan);
  requireFact(fileHash(plan)===files[exp.steps] && files[exp.steps]===h.plan_sha256 &&
    approved.executor===exp.executor && approved.run_id===run_id,'PLAN');
  if (Object.hasOwn(h.scope,'resume_prefix'))
    requireFact(!chrome && h.scope.resume_create && approved.serial_batch===true,'RESUME');
  if (approved.serial_batch) {
    verifyCandidate(h);
    requireFact(equal(h.task_binding,read(join(trace,run_id,'task-binding.json'))),'TASK_IDENTITY');
    const id=h.attempt?.task_id??h.scope.task_id??h.scope.chrome_continuation?.request_sha256??h.request_sha256;
    requireFact(h.task_binding.task_id===id && (!Object.hasOwn(h.scope,'task_id') || h.scope.task_id===id),'TASK_IDENTITY');
  }
  if (chrome) require('./observer/chrome_checks.cjs').checkChromePlan(approved);
  for (const item of approved.cases) {
    requireFact(text(h.scope.case_version) && item.case_version===h.scope.case_version,'IDENTITY');
    for (const step of item.steps) {
      for (const ids of [step.checks,...(step.actions.some(a=>a.write)?[step.before_checks]:[])])
        requireFact(Array.isArray(ids) && ids.length && ids.every(text) && new Set(ids).size===ids.length,'CHECK_SCOPE');
    }
  }
  return approved;
}

// The matcher is armed before target selection finishes. Use the actual MCP
// call or SDK Action Space task, keeping the original evidence unchanged.
function writeInvocation(action,h) {
  const {actor,receipt,tool,pageId}=action;
  let start,end;
  if (actor==='chrome-devtools-mcp') {
    const ref=receipt?.ref;
    if (typeof ref!=='string' || !/^[a-zA-Z0-9][a-zA-Z0-9_.-]{0,159}$/.test(ref)) return false;
    let call;
    try {
      const path=join(h.output,ref);
      if (!fs.lstatSync(path).isFile()) return false;
      call=read(path);
    } catch {return false;}
    if (call?.ref!==ref || call.run_id!==h.run_id || call.tool!==tool ||
        call.pageId!==pageId || call.outcome!=='dispatched') return false;
    start=Date.parse(call.started_at);
    end=Date.parse(call.ended_at);
  } else if (actor==='midscene' && receipt?.verified===true && receipt.returned===true) {
    start=receipt.execution?.start_ms;
    end=receipt.execution?.end_ms;
    if (!Number.isSafeInteger(receipt.locate?.end_ms) || receipt.locate.end_ms>start) return false;
  } else return false;
  return Number.isSafeInteger(start) && Number.isSafeInteger(end) &&
    Date.parse(action.started_at)<=start && start<=end && end<=Date.parse(action.ended_at) ? start : false;
}

function writeTimesMatch(requests,action,h) {
  const start=writeInvocation(action,h);
  return start!==false && requests.every(r=>Date.parse(r.started_at)>=start);
}

// A technical response alone does not establish the business effect. Absence of
// traffic can only be overcome by an approved, independently re-read transition.
function settleWrite(requests,checks,proof,step={},action,h) {
  if (action && !writeTimesMatch(requests,action,h)) return 'unknown';
  if (step.result_checks) {
    const required=new Set(step.result_checks.filter(c=>(c.kind??'business')==='business').map(c=>c.id));
    checks=checks.filter(c=>required.has(c.id));
  }
  if (!text(proof?.actual) || !checks.length || requests.length>1) return 'unknown';
  const state=requests[0]?.receipt_state;
  if (state!==undefined && (state!==proof.outcome ||
      !['accepted','rejected'].includes(state) || requests[0].accepted!==(state==='accepted'))) return 'unknown';
  if (proof.outcome==='rejected') return requests[0]?.accepted===true?'unknown':'rejected';
  const proves=id=>checks.some(c=>c.id===id && c.passed);
  if (step.result_checks?.[0]?.source==='midscene-receipt') {
    const [first,last]=step.result_checks;
    const notice=checks.find(c=>c.id===first.id);
    if (notice?.receipt_conflict || !require('./interactive_native.cjs').compatibleNotice(notice,first.expected,step.permission?.effect) ||
        last && !proves(last.id) ||
        !notice.passed && (!last || !equal(step.required_for_next,[last.id]))) return 'unknown';
  }
  const decisive=proof.transition?[proof.transition]:step.required_for_next;
  if (proof.outcome!=='accepted' || (decisive?.length?!decisive.every(proves):checks.some(c=>!c.passed)))
    return 'unknown';
  const [row]=requests;
  if (!row || row.transport==='pending' && row.http_status===null)
    return text(proof.transition)?'accepted':'unknown';
  return row.accepted!==false && row.transport==='finished' && row.http_status>=200 && row.http_status<300?'accepted':'unknown';
}

function expectedRejection(step,checks,write) {
  const spec=step.expected_rejection;
  if (!spec || write?.outcome!=='rejected') return false;
  const [row]=write.traffic;
  return write.traffic.length<=1 && (!row || row.transport==='finished' && row.accepted!==true &&
    row.http_status>=200 && row.http_status<500) && [spec.rejected,spec.unchanged].every(id=>
    checks.some(c=>c.phase==='after' && c.id===id && c.passed));
}

async function pageBinding(page,pageId) {
  if (pageId===undefined) return {page_ref:randomUUID()};
  requireFact(Number.isSafeInteger(pageId) && pageId>=0,'PAGE_ID');
  const session=await page.context().newCDPSession(page);
  try {
    const {targetInfo}=await session.send('Target.getTargetInfo');
    requireFact(targetInfo.type==='page' && text(targetInfo.targetId) && targetInfo.url===page.url(),'TARGET');
    return {pageId,targetId:targetInfo.targetId};
  } finally {await session.detach();}
}

function code(error) {
  return /^E_(?:INTERACTIVE|MIDSCENE|CHROME_INTERACTIVE|CONSENT)_[A-Z_]{1,65}$/.test(error?.message)?
    error.message:'E_INTERACTIVE_UNCONFIRMED';
}

function reportText(checks) {
  return checks.map(c=>c.label+'「'+(c.actual??'未取得')+'」'+(c.passed?'':'，应为「'+c.expected+'」')).join('，');
}

// Only the frozen adapter can identify an approved, visible business field.
// Never infer one from intent, the plan, network traffic or unrelated checks.
// Match names only, in sync with interactive_projection and the report reader.
const restricted=new RegExp(
  '密码|口令|凭据|令牌|密钥|账号|帐号|用户名|登录名|(?:验证|恢复|认证|备份|登录|重置|安全|找回)(?:代)?码|'+
  'passw(?:or)?d|passcode|token|secret|cookie|authorization|credential|'+
  '(?:api|private|access)[_ .-]?key|user[_ .-]?name|account|session[_ .-]?id|'+
  '(?:recovery|backup|login|reset|verification|auth(?:enticator|entication)?|one[_ .-]?time|two[_ .-]?factor)[_ .-]?code|'+
  '(?:^|[^a-z])(?:auth|otp|totp|mfa|2fa|pin)(?:$|[^a-z])|'+
  '(?:sms|email|login|auth)[_ .-]?(?:totp|otp)|'+
  '(?:^|[^a-z])(?:otp|totp|mfa|2fa|pin)[_ .-]?(?:code|value)','i');
async function recordBusinessData(poc,host,step,record,input,confirmed) {
  if (!poc || poc.stopped() || step.credential_entry || record.secret ||
      record.disposition!=='dispatched' || !record.dispatched || !record.evidence?.receipt?.ref ||
      [step.step_id,record.id,record.value_ref].some(key=>key && restricted.test(key))) return;
  try {
    const data=confirmed?.business_data;
    if (!data || Object.getPrototypeOf(data)!==Object.prototype) return;
    const fields=Object.entries(data);
    const typing=['fill','type_text'].includes(record.kind);
    if (!fields.length && !typing) {
      record.business_data={};
      return;
    }
    if (fields.length!==1 || !typing && !['click','press_key'].includes(record.kind)) return;
    const [[label,value]]=fields;
    if (!text(label) || restricted.test(label) ||
        !(typeof value==='string' || typeof value==='boolean' || Number.isFinite(value)) ||
        typing && (typeof input!=='string' || value!==input)) return;
    if (await host.credentialFree({[label]:value})===true && !poc.stopped())
      record.business_data={[label]:value};
  } catch {
    // Optional display metadata cannot change the outcome or cause a retry.
  }
}

// The captured PNG covers the original document, but does not cover the
// wider layout after the scrollbar disappeared. Never mark it verified.
function finalGutterGap(image) {
  const a=image.document_extent,b=image.document_extent_after;
  return image.point==='final' && image.full_page && image.moment_ref==='final' &&
    image.missing_reason==='未覆盖当前文档，可能只有视口或控件' &&
    image.path && image.capture_id && image.completed_at && !image.visual_review &&
    !image.onsite?.repair_error && Number.isFinite(image.document_time_origin) &&
    a && b && image.document_time_origin===b.origin && a.dpr===b.dpr && a.dpr>0 &&
    a.viewport===b.viewport && a.viewportHeight===b.viewportHeight && a.viewportHeight>0 &&
    a.clientWidth>0 && a.clientWidth<a.viewport && b.clientWidth===b.viewport &&
    a.width===a.clientWidth*a.dpr && b.width===b.viewport*b.dpr && a.width+2<b.width &&
    b.height>a.viewportHeight*a.dpr && b.height<=a.height &&
    image.width===a.width && image.height===a.height && image.sha256===fileHash(image.path);
}

// Only a window interruption can leave an actor running behind the guard.
// Closing an idle actor can itself stall in releaseReceipt or destroy.
async function closeInterrupted(actor,task) {
  let timer;
  try {
    return await Promise.race([
      Promise.resolve().then(()=>actor.close()).then(()=>undefined),
      new Promise(resolve=>{timer=setTimeout(()=>resolve('E_MIDSCENE_CLOSE_TIMEOUT'),1000);})
    ]);
  } catch (error) {
    if (error?.message==='E_MIDSCENE_BUSY' && task) {
      const close=()=>actor.close();
      void task.then(close,close).catch(()=>process.emitWarning('E_MIDSCENE_CLOSE'));
      return 'E_MIDSCENE_BUSY';
    }
    // The adapter normalises release and destroy failures. Never export
    // arbitrary SDK messages or retry a close that may already have run.
    return error?.message==='E_MIDSCENE_BUSY'?'E_MIDSCENE_BUSY':'E_MIDSCENE_CLOSE';
  } finally { clearTimeout(timer); }
}

async function runInteractive(host) {
  const plan=reservation(host),h=structuredClone(host.handoff);
  const {page,pageId}=host;
  const {run_id,request_sha256,plan_sha256,stage,observer,output}=h;
  const chrome=stage==='explore-chrome';
  const needsRead=plan.cases.some(c=>c.steps.some(s=>c.original_case?.version!=='1.3' ||
    s.credential_entry || !s.result_checks || s.actions.some(a=>a.write)));
  requireFact([host.validatePage,host.guard].every(f=>typeof f==='function') &&
    (!needsRead || typeof host.read==='function') &&
    (!h.scope.writes.length || [host.subject,host.matchTraffic,host.writeProof].every(f=>typeof f==='function')) &&
    (!chrome && !h.scope.credential_entry || Number.isSafeInteger(pageId)),'HOST');
  const phaseAuthority=require('./limited_read.cjs').phaseAuthority(host,h,plan);
  const binding=await pageBinding(page,pageId);
  if (!chrome) binding.page_ref??=randomUUID();
  const origin=new URL(page.url()).origin;
  let context;
  const poc=h.scope.poc && require('./poc_boundary.cjs').pocBoundary(host,page,h.scope.poc,()=>context?.checkRetry());
  const validate=async(credentials=false)=>{
    try {
      requireFact(!page.isClosed() && new URL(page.url()).origin===origin &&
        await host.validatePage(page,structuredClone(h.scope))===true,'SCOPE');
      if (pageId!==undefined)
        requireFact((await pageBinding(page,pageId)).targetId===binding.targetId,'TARGET');
      if (poc) await poc.inspect(credentials);
    } catch (error) {
      // A later safe view cannot restore a failed binding, even for a stop image.
      if (context?.revoked(error)) throw error;
      if (poc) poc.deny('SCOPE');
      throw error;
    }
  };
  // A changed POC is recorded as a stopped first step, with no external action.
  if (!poc) await validate();
  const effects=(plan.serial_batch || !chrome && h.model_decision) && h.scope.writes.length ||
    Object.hasOwn(h.scope,'chrome_continuation') || Object.hasOwn(h.scope,'resume_create') ||
    Object.hasOwn(h.attempt?.scope??{},'resume_create') ?
    require('./effect_guard.cjs').effectGuard({handoff:h,host,page,readChecks,poc,validate,plan}) : null;
  const continuation=h.scope.chrome_continuation && require('./chrome_continuation.cjs')
    .resume(h,host,page,poc,readChecks,validate,binding,effects.original);
  const start={run_id,request_sha256,plan_sha256,stage,binding,started_at:now()};
  const startFile=join(output,'interactive-start.json');
  if (h.attempt) require(join(h.child_skill,'scripts','attempt_binding.cjs'))
    .start(h.attempt,h.project,host.runner,'interactive-midscene');
  emit(startFile,start);
  const records=[],actors=new Map();
  const readback=require('./durable_readback.cjs').durableReadback(plan,h.scope,host,(data,sequence)=>{
    const file='interactive-readback-'+number(sequence)+'.json';
    const path=join(output,file);
    emit(path,data);
    return {file,sha256:fileHash(path)};
  },continuation);
  if (effects?.original?.sources?.length) {
    readback.seedPrior(effects.original.sources.map(({object,subject,object_id:id,record})=>({
      object,id,record,sequence:0,scope:{run_id,request_sha256,plan_sha256,binding,stage,object_ref:subject}
    })));
  }
  if (effects?.original?.pending) readback.resumePending(effects.original.pending,start,
    file=>fileHash(join(output,file)));
  liveReadbacks.set(h,readback);
  let stop=null,modelActions=0;
  function protectedAdapter(login) {
    // Chrome refreshes the page binding and snapshot after beforeDispatch.
    // Recheck synchronously at the final host boundary, after any POC awaits.
    const beforeTool=tool=>{
      if (tool==='evaluate_script' || tool==='take_snapshot') context.checkReadSubject();
      else context.beforeTool();
    };
    if (!poc) return typeof host.call==='function'?{call(tool,args){
      beforeTool(tool);
      return host.call(tool,args);
    }}:{};
    const {credentialCall,chooseCredential,resolveCredential}=host;
    if (login && ![credentialCall,chooseCredential,resolveCredential].every(fn=>typeof fn==='function'))
      poc.deny('CREDENTIALS');
    return {
      async call(tool,args) {
        await validate(login);
        beforeTool(tool);
        return login?credentialCall(tool,args):host.call(tool,args);
      },
      async chooseTarget(input) {
        await validate(login);
        if (login) {
          const {uid}=await chooseCredential(input);
          return {uid,basis:'本机核对的登录控件'};
        }
        await poc.clean(input);
        return host.chooseTarget(input);
      },
      async resolveInput(ref) {
        await validate(login);
        if (login) return resolveCredential(ref);
        const value=await host.resolveInput(ref);
        await poc.clean(value);
        context.resolved(ref,value);
        return value;
      }
    };
  }
  let midsceneActor,windowSignal,actorTask,midsceneAgent;
  const prepareRead=require('./limited_read.cjs').limitedRead({host,h,validate,agent:()=>midsceneAgent});
  async function actorFor(step) {
    windowSignal.throwIfAborted();
    const useChrome=chrome || step.credential_entry;
    const entry=join(useChrome?resolve(h.suite,'..','explore-chrome','scripts'):join(h.child_skill,'scripts'),'interactive.cjs');
    const login=!!step.credential_entry, actorKey=login && poc?'local-credentials':entry;
    if (!actors.has(actorKey)) {
      const api=require(entry);
      const agent=useChrome?null:api.createInteractiveAgent({page,midsceneRoot:host.midsceneRoot,
        modelService:host.modelService,decision:h.model_decision,outputRoot:h.project,
        poc,requestLimit:h.scope.model_calls,validateModelPage:async()=>{
          await validate();
          context?.checkReadSubject();
        }});
      const actor=api.createInteractiveActor({...host,...protectedAdapter(login),agent,runId:run_id,output,
        project:h.project,editNavigation:continuation?.editNavigation,beforeVerify:spec=>context.permitRead(spec),
        beforeDispatch:action=>context.permit(action),
        verifyHit:async(action,point)=>{
          await context.guard(action);
          const verified=await host.verifyHit(action,point);
          context.beforeTool();
          return verified;
        }});
      actors.set(actorKey,actor);
      if (!useChrome) {midsceneActor=actor;midsceneAgent=agent;}
      await track(actor,actor.ready());
    }
    windowSignal.throwIfAborted();
    return actors.get(actorKey);
  }
  function track(actor,task) {
    if (actor===midsceneActor) actorTask=Promise.resolve(task);
    return task;
  }

  const session=observeTraffic(page,host.matchTraffic,readback.permitsPending);
  let tail,cleanup;
  try {
    for (const [index,key] of plan.order.entries()) {
      await runStep(index,key);
      if (stop) break;
    }
  } finally {
    liveReadbacks.delete(h);
    session.stop();
    for (const actor of actors.values()) {
      if (stop && actor===midsceneActor && windowSignal?.aborted)
        cleanup=await closeInterrupted(actor,actorTask);
      else await actor.close();
    }
  }
  async function runStep(index,key) {
    const owner=plan.cases.find(c=>c.steps.some(s=>s.step_id===key));
    const {case_id,branch_id,attempt_ref}=owner;
    const step=owner.steps.find(s=>s.step_id===key);
    const ids={stage,run_id,case_id,branch_id,attempt_ref,step_id:key};
    const row={...ids,plan_sha256,request_sha256,sequence:index+1,started_at:now(),binding,
      actions:[],checks:[],images:[],object_ref:step.intent,actual_result:'',write:null,stop:null};
    const login=!!step.credential_entry;
    const nativeReceipt=!chrome && !login && owner.original_case?.version==='1.3' &&
      [1,2].includes(step.result_checks?.length) && step.result_checks[0].wait==='receipt' &&
      step.result_checks[0].source==='midscene-receipt';
    let activeChecks=step.result_checks;
    const source=owner.original_case?.steps?.find(s=>s.step_id===key);
    const visual=[step,source].some(s=>s?.evidence_required==='original-page');
    let denied,priorPermit;
    try { checkPermission(); } catch (error) { denied=error; }
    const window=await beginWindow(h,page,binding,step,host,session,poc,!!denied);
    windowSignal=window.signal;
    actorTask=undefined;
    const nativeRead=!login && owner.original_case?.version==='1.3' && !!step.result_checks;
    const pair=nativeReceipt && activeChecks.length===2 ?
      require('./interactive_native.cjs').pairedRead(step,checks=>{activeChecks=checks;},()=>window.checkReceiptDocument()):null;
    const {savePage}=require(join(observer,'page_evidence.cjs'));
    const {collect}=require(join(observer,'onsite.cjs'));
    let active=null,claimed=null,armed=false,ended=false,nativeBaseline;
    function subject() {
      const object=host.subject?.();
      return text(object)?object:null;
    }
    // A newly requested read needs current consent. Already dispatched
    // actions still require their own same-object result reconciliation.
    function verifyReadPermit() {
      if (denied) throw denied;
      try { phaseAuthority?.(key); priorPermit?.(); readPermit?.(); }
      catch (error) {
        // A revoked permission stays revoked, including on the failure image path.
        denied=error;
        throw error;
      }
    }
    function checkRead() {
      verifyReadPermit();
      if (!row.actions.some(a=>a.dispatched || a.disposition==='unknown')) checkPermission();
    }
    async function checks(phase) {
      checkRead();
      await validate();
      checkRead();
      if (phase==='after' && nativeRead) {
        const actor=await actorFor(step);
        const deletion=claimed && h.scope.write_targets?.[claimed.write]?.effect==='delete';
        const document=window.mainDocument();
        if (prepareRead && !row.prior_queries) {
          try {
            readPermit=await prepareRead({row,step,source,subject,window,checkPermission});
          } catch(error) {
            // The stopped scene must not be sent to a reviewer without permission.
            denied=error;
            throw error;
          }
        }
        // Midscene publishes the verified prefix while it runs. Chrome
        // has no partial result contract. Stage it until host checks finish.
        const target=chrome?{...row,checks:row.checks.slice()}:row;
        const observedStep=row.prior_queries && !row.actions.length?{...step,actions:[],operation:'read'}:step;
        const results=await track(actor,require('./interactive_native.cjs').readNative({
          actor,row:target,step:observedStep,source,attempt_ref,subject,chrome,checkPermission,baseline:nativeBaseline,pair,signal:window.signal,
          readOrder:host.readOrder?.bind(host),
          async checkPartial(items,before=row.checks) {
            if (poc) await poc.clean(items);
            requireFact(orderedReadbacks(row.actions,[...before,...items],false),'CHECK_TIME');
          },
          cleanOrder:poc && (async facts=>{await poc.clean(facts);await validate();})
        }));
        verifyReadPermit();
        window.signal.throwIfAborted();
        const stable=equal(document,window.mainDocument())?document:null;
        if (deletion) target.native_readback.feedback_document=stable;
        target.native_readback.notice_document=stable;
        if (chrome) {
          require('./interactive_native.cjs').stageSnapshot(row,observedStep,pageId,target.native_readback);
          if (poc) await poc.clean(results);
          requireFact(orderedReadbacks(row.actions,[...target.checks,...results],false),'CHECK_TIME');
        }
        await validate();
        window.signal.throwIfAborted();
        if (chrome) {
          row.checks=[...target.checks,...results];
          row.native_readback=target.native_readback;
          if (step.display_order) row.display_order=target.display_order;
        }
        return results;
      }
      const items=await host.read(key,phase);
      checkRead();
      const results=await readChecks(page,poc?items.map(item=>({...item,private:false})):items,phase,step);
      if (poc) await poc.clean(results);
      // Check the baseline before dispatch and the final reads before using
      // them for a write outcome or allowing another step.
      const before=phase==='before';
      requireFact(orderedReadbacks(row.actions,before?results:[...row.checks,...results],before),'CHECK_TIME');
      const expected=phase==='after'?step.checks:step.before_checks;
      requireFact(equal(results.map(c=>c.id),expected),'CHECK_SCOPE');
      if (!before && step.display_order) {
        requireFact(poc && !login && !step.actions.length && results.length===1 &&
          results[0].id===step.display_order.heading && results[0].kind==='text','ORDER_SCOPE');
        const facts=structuredClone(items[0].display_order??null);
        if (facts!==null) await poc.clean(facts);
        row.display_order=facts;
      }
      await validate();
      return results;
    }
    let invoked;
    async function picture(point,observation,signal,reviewPage=host.reviewPage) {
      const halted=ended && (pair || window.signal.aborted);
      if (!denied && !halted) checkRead();
      const object_ref=denied || halted?row.object_ref:subject()||row.object_ref;
      const masks=denied || halted || poc || window.blocked()?[]:await host.masks?.(key,point)??[];
      const image={...ids,point,object_ref,full_page:point!=='locator',moment_ref:point,observation,
        ...(['receipt','notice'].includes(point) && {moment_ref:point+':'+key+':'+claimed.id,feedback_ref:null}),
        support:point==='locator'?'context':'direct',role:['locator','ordinary'].includes(point)?'ordinary':'key',
        caption:[object_ref,point,observation].join(' · ')};
      const missing=denied?'本步许可已失效，未取图':halted?'本次写入核验已停止，未再访问页面取图':poc?.stopped()?'未能核实测试项目或隔离认证画面，未保存或传输，缺少本步原图':
        window.blocked()?'原生弹框尚在，停止依赖动作':undefined;
      if (!missing) await window.mark('take_screenshot');
      // Bracket capture itself, not the potentially lengthy human review.
      let visible=false;
      async function sample(phase) {
        if (phase==='start') visible=await window.visibleReceipt(signal,phase,point);
        else if (visible && await window.visibleReceipt(signal,phase,point)) {
          image.feedback_ref=signal;
          image.observation=point==='notice'?'未归属提示的现场补充图，不作为写入回执':
            '写操作后新增提示时段的页面，内容与业务结果另行核对';
          image.caption=[object_ref,point,image.observation].join(' · ');
        }
      }
      const result=await collect({image,images:row.images,reviewPage,repairPage:!missing && host.repairPage?async input=>{
          verifyReadPermit();
          if (poc) await validate();
          verifyReadPermit();
          return host.repairPage(input);
        }:undefined,
        readback:row.checks,protect:true,masks,take:(item,review)=>savePage(page,output,item,{
          masks,authorize:verifyReadPermit,check:async()=>{await validate();checkRead();},originalBusiness:!!poc,review,sample:signal?sample:undefined,requireReview:visual || !!item.repair_of,missingReason:missing})});
      if (!missing) { verifyReadPermit(); await window.mark('image_received'); }
      if (poc?.stopped()) throw Error(poc.stopped());
      if (point==='receipt' && result.missing_reason && !result.visual_review &&
          Number.isFinite(result.document_time_origin) && result.captured_at &&
          (result.missing_reason==='未覆盖当前文档，可能只有视口或控件' && result.path && result.completed_at ||
           result.missing_reason==='Playwright timed out while capturing the business page' && !result.completed_at) &&
          claimed.id===step.actions.at(-1).id && writeAction().dispatched && !ended && !window.blocked()) {
        // Finish the readback on this document, never replay the transient receipt.
        checkPermission();
        await validate();
        const current=await page.mainFrame().evaluate(()=>({origin:performance.timeOrigin}));
        requireFact(current.origin===result.document_time_origin && !ended && !window.blocked(),'IMAGE_UNVERIFIED');
        checkPermission();
        result.onsite={...result.onsite,decision:'missing',checked_origin:current.origin};
        return;
      }
      if (point==='final' && row.write?.pending_readback && result.onsite?.decision==='pause' &&
          claimed.id===step.actions.at(-1).id && writeAction().dispatched &&
          !ended && !window.blocked() && finalGutterGap(image) && finalGutterGap(result) &&
          result.document_time_origin===image.document_time_origin &&
          row.checks.some(c=>c.phase==='after') && row.checks.every(c=>c.actor==='playwright' && c.passed)) {
        checkPermission();
        await validate();
        const current=await page.mainFrame().evaluate(()=>({origin:performance.timeOrigin}));
        requireFact(current.origin===result.document_time_origin && subject()===row.write.subject &&
          !ended && !window.blocked(),'IMAGE_UNVERIFIED');
        checkPermission();
        result.onsite={...result.onsite,decision:'missing',checked_origin:current.origin};
        return;
      }
      // A failed local image is not permission to change documents, bypass a
      // write guard, or retry an action. Keep the exact fault for the report.
      if (!visual && !missing && point!=='notice' && result.full_page && !ended && !window.blocked()) {
        if (result.onsite?.decision==='pending') return;
        if (result.missing_reason && !result.repair_of && !result.onsite?.repair_error &&
            Number.isFinite(result.document_time_origin) && result.captured_at) {
          checkPermission();
          await validate();
          const current=await page.mainFrame().evaluate(()=>({origin:performance.timeOrigin}));
          requireFact(current.origin===result.document_time_origin && !ended && !window.blocked(),'IMAGE_UNVERIFIED');
          checkPermission();
          result.onsite={...result.onsite,decision:'missing',auxiliary:true,checked_origin:current.origin};
          return;
        }
      }
      if (point!=='notice')
        requireFact(!result.full_page || result.onsite?.decision==='verified','IMAGE_UNVERIFIED');
    }
    function checkPermission() {
      if (phaseAuthority) {
        if (denied) throw denied;
        try { phaseAuthority(key); }
        catch (error) { denied=error; throw error; }
      }
      if (!chrome && h.model_decision) {
        try { require(join(h.child_skill,'scripts','first_consent.cjs')).assertCurrent(h.model_decision,key); }
        catch (error) { denied=error;throw error; }
      }
    }
    const writeIndex=step.actions.findIndex(a=>a.write);
    const guarding=action=>effects && writeIndex>=0 && step.actions.findIndex(a=>a.id===action.id)<=writeIndex;
    let proof;
    // Recheck the external dispatch ledger before recovery and again at
    // the last host boundary. A local reservation cannot prove non-dispatch.
    function ledger(action,role) {
      try {
        const prior=host.dispatchState?.({...ids,action_id:action.id,write:action.write,role,plan_sha256,
          approval_ref:h.scope.approval_ref,object_ref:row.object_ref,account:h.scope.limited_read?.account});
        requireFact(prior?.allowed===true && text(prior.ref) &&
          (prior.object_ref===undefined || prior.object_ref===row.object_ref) &&
          (prior.action_id===undefined || prior.action_id===action.id),'PRIOR_DISPATCH');
        return prior;
      } catch (error) { denied=error; throw error; }
    }
    function checkDispatch(action) {
      if (!action) return;
      const role=action.write && prepareRead?'write':step.query_ids?.includes(action.id)?'query':
        step.query_ids?'arrival':null;
      if (!role) return;
      const prior=ledger(action,role);
      const result=source?.post_query_ids?.includes(action.id);
      requireFact(prior.outcome==='not-dispatched' && (role!=='arrival' || prior.non_trigger===true) &&
        (!result || equal(prior.result_action,step.actions.find(a=>a.id===action.id))),
        'PRIOR_DISPATCH');
    }
    function queryTail(trigger) {
      const actions=step.actions;
      if (!Object.hasOwn(source,'post_query_ids')) return actions.at(-1).id===trigger;
      if (!trigger.endsWith('.query') ||
          !equal(actions.filter(a=>a.id.endsWith('.query')).map(a=>a.id),step.query_ids)) return false;
      const tail=actions.slice(1+actions.findIndex(a=>a.id===trigger));
      if (!tail.length || !equal(source.post_query_ids,tail.map(a=>a.id)) ||
          !tail.every(a=>a.kind==='click' && a.optional===true && !Object.hasOwn(a,'write'))) return false;
      if (tail.at(-2)?.id.endsWith('.identity.details') && tail.at(-1).id.endsWith('.identity.back'))
        tail.splice(-2);
      return tail.every(a=>a.id.endsWith('.next'));
    }
    function queryActions() {
      if (owner.original_case?.version!=='1.3' || ![step.operation,source?.operation].includes('query') &&
          !step.query_ids && !source?.query_ids) return step.actions;
      requireFact(nativeRead,'QUERY_SCOPE');
      if (!step.query_ids && step.observe_if_skipped===true && source?.observe_if_skipped===true &&
          step.actions.every(a=>a.optional===true && !a.write)) return step.actions;
      const triggers=step.query_ids,arrival=source?.arrival_ids??[];
      requireFact(step.operation==='query' && source?.operation==='query' && Array.isArray(triggers) &&
        triggers.length && equal(triggers,source.query_ids) && Array.isArray(arrival) &&
        new Set([...triggers,...arrival]).size===triggers.length+arrival.length &&
        step.actions.every(a=>!a.write && (!triggers.includes(a.id) ||
          !a.optional && ['click','fill','press_key'].includes(a.kind))) &&
        equal(step.actions.filter(a=>!arrival.includes(a.id)).map(a=>a.id),triggers) &&
        equal(step.actions.filter(a=>arrival.includes(a.id)).map(a=>a.id),arrival) &&
        (arrival.length ? equal(source.actions,step.actions) && queryTail(triggers.at(-1)) :
          !Object.hasOwn(source,'post_query_ids')),
        'QUERY_SCOPE');
      const prior=[];
      let start=0,pending=false;
      for (const [i,action] of step.actions.entries()) {
        if (!triggers.includes(action.id)) continue;
        const state=ledger(action,'query');
        if (state.outcome==='not-dispatched') { pending=true; continue; }
        requireFact(state.outcome==='dispatched' && !pending && subject()===row.object_ref &&
          !prior.some(item=>item.ref===state.ref),'PRIOR_DISPATCH');
        prior.push({id:action.id,object_ref:row.object_ref,ref:state.ref});
        start=i+1;
      }
      if (prior.length) {
        requireFact(!source.post_query_ids && !host.prepareNativeView &&
          !step.result_checks.some(c=>c.require_change || c.wait==='receipt'),
          'PRIOR_DISPATCH');
        row.prior_queries=prior;
        priorPermit=()=>{
          requireFact(subject()===row.object_ref,'PRIOR_DISPATCH');
          for (const item of prior) {
            const state=ledger(item,'query');
            requireFact(state.outcome==='dispatched' && state.ref===item.ref,'PRIOR_DISPATCH');
          }
        };
      }
      return step.actions.slice(start);
    }
    async function guard(action) {
      await validate(login);
      if (guarding(action)) {
        proof=await effects.verify(row,step,action,'before');
        if (proof.fields.identity?.selection!==undefined) readback.checkSelection(row,proof);
      }
      requireFact(!ended && active && equal(active,action) && await host.guard(structuredClone(action))===true,'TARGET_CHANGED');
      if (action.write) {
        const observed=await checks('before');
        const comparable=items=>items.map(({at,...rest})=>rest);
        requireFact(text(subject()) && row.object_ref===subject() && observed.every(c=>c.passed) &&
          equal(comparable(row.checks),comparable(observed)),'WRITE_PRECONDITION');
      }
    }
    function checkFollowUp(action) {
      if (!claimed || action.id===claimed.id) return;
      requireFact(!window.traffic.extraWrite(),'EXTRA_WRITE_REQUEST');
      const matched=window.traffic.writes(claimed.write);
      requireFact(writeTimesMatch(matched,writeAction().evidence,h) &&
        !matched.some(r=>['ambiguous','duplicate','conflict','invalid','late'].includes(r.receipt_state)),
        'WRITE_UNKNOWN');
    }
    const verifySubject=!chrome && (host.prepareNativeView!==undefined || nativeReceipt) ?
      require('./interactive_native.cjs').bindSubject(step,subject):null;
    let blockedBeforeTool=false,reading,readPermit;
    context={guard,checkReadSubject(){
      window.signal.throwIfAborted();
      if (!active && reading) verifySubject?.(reading);
      verifyReadPermit();
    },async permitRead(spec){
      window.signal.throwIfAborted();
      requireFact(!ended && !login && !active && !window.blocked() &&
        spec.step_id===key && spec.case_id===case_id && spec.branch_id===branch_id &&
        spec.attempt_id===attempt_ref && equal(spec.result_checks,activeChecks),'NATIVE_SCOPE');
      verifySubject?.(spec);
      checkPermission();
      await validate();
      if (pair) await window.checkReceiptDocument();
      window.signal.throwIfAborted();
      verifySubject?.(spec);
      verifyReadPermit();
      reading=spec;
      checkPermission();
      return !ended && !window.blocked();
    },beforeTool(){
      window.signal.throwIfAborted();
      try { verifyReadPermit(); checkFollowUp(active); checkDispatch(active); }
      catch (error) { blockedBeforeTool=true; throw error; }
    },revoked:error=>denied===error && error?.message==='E_CONSENT_REVOKED',checkRetry(){
      checkPermission();
      requireFact(!ended && !window.blocked(),'STOPPED');
      row.surface_retries=(row.surface_retries??0)+1;
    },resolved(ref,value){
      if (active && active.value_ref===ref && !active.secret) context.input=value;
    },async permit(action){
      window.signal.throwIfAborted();
      requireFact(!armed,'REPEATED_ACTION');
      await guard(action);
      checkDispatch(action);
      checkFollowUp(action);
      if (!chrome && !step.credential_entry && !action.focused) modelActions++;
      if (action.write) {
        await session.flush();
        window.signal.throwIfAborted();
        requireFact(session.safe(),'LATE_RESPONSE');
        checkPermission();
        if (plan.serial_batch) verifyCandidate(h);
        continuation?.checkBefore(row,step);
        claimWrite(h,action,row.object_ref,proof);
        effects?.claim(action.write);
        claimed=action;
        window.traffic.start(action.write);
      }
      await window.mark(action.kind,nativeReceipt && action.write ? action.id : null);
      requireFact(!ended,'STOPPED');
      requireFact(session.safe(!action.write),'LATE_RESPONSE');
      if (poc) await validate(login);
      window.signal.throwIfAborted();
      checkPermission();
      readback.before(step);
      checkFollowUp(action);
      armed=true;
      // A dialog or page loss during the tool call must never appear as a proven non-dispatch.
      row.actions.at(-1).disposition='unknown';
      return true;
    }};

    async function dispatch(planned) {
      checkPermission();
      // A follow-up navigation in this step must not erase a conflicting write scene.
      const action={...planned,step_id:key};
      if (poc) await validate(login);
      checkFollowUp(action);
      checkDispatch(action);
      const skip=await host.prepareAction?.(structuredClone(action));
      checkFollowUp(action);
      readback.before(step);
      if (skip) {
        requireFact(planned.optional===true && !planned.write && text(skip),'SKIP');
        row.actions.push({...action,evidence:null,dispatched:false,disposition:'skipped',reason:skip});
        return;
      }
      requireFact(!(nativeRead && step.operation==='query' && !step.query_ids),'QUERY_SCOPE');
      row.object_ref=subject()||row.object_ref;
      if (action.write) {
        row.checks=await checks('before');
        requireFact(row.checks.every(c=>c.passed) && text(subject()),'WRITE_PRECONDITION');
        await picture('pre_submit',reportText(row.checks));
      }
      const actor=await actorFor(step);
      if (action.intent.includes('{{object}}')) requireFact(text(subject()),'SUBJECT');
      const nativeHit=!chrome && !login && owner.original_case?.version==='1.3';
      if (nativeHit && !nativeBaseline) nativeBaseline=await track(actor,require('./interactive_native.cjs').startNative({
        actor,row,step,attempt_ref,subject,chrome,checkPermission
      }));
      window.signal.throwIfAborted();
      active={...action,...((nativeHit || guarding(action) || claimed && !chrome) && {require_hit:true}),
        case_id,intent:action.intent.replaceAll('{{object}}',()=>subject())};
      armed=false;
      if (poc && !login) await poc.clean(active);
      const record={...action,dispatched:false,disposition:'not-dispatched',evidence:null};
      row.actions.push(record);
      let input;
      try {
        readback.before(step);
        checkFollowUp(action);
        window.signal.throwIfAborted();
        const evidence=await track(actor,actor.act(active));
        window.signal.throwIfAborted();
        record.evidence=evidence;
        requireFact(armed && record.evidence?.receipt?.ref,'RECEIPT');
        record.dispatched=true;
        record.disposition='dispatched';
      } catch (error) {
        window.signal.throwIfAborted();
        if (blockedBeforeTool && chrome) {
          record.disposition='not-dispatched';
          checkFollowUp(action);
        }
        if (error.action) record.evidence=error.action;
        else if (error.receipt) {
          const {receipt}=error;
          record.evidence={actor:'midscene',receipt,tool:receipt.tool,basis:'SDK 未确认',
            started_at:receipt.started_at,ended_at:receipt.ended_at};
        }
        if (error.message==='E_CHROME_INTERACTIVE_NOT_DISPATCHED') record.disposition='not-dispatched';
        throw error;
      } finally {
        input=context.input;
        delete context.input;
        active=null;
      }
      if (action.write) {
        invoked=writeInvocation(record.evidence,h);
        // Capture immediately. Serialise visual reviews only after taking the primary
        // receipt, so a slow reviewer cannot cause a second, stronger notice to vanish.
        let release,extra;
        const ready=new Promise(resolve=>{release=resolve;});
        const supplement=ref=>{
          extra=picture('notice','未归属提示在取图期间无法确认，仅保留当时页面',ref,async input=>{
            await ready;
            if (ended) return;
            if (poc) await validate();
            if (!ended && !window.blocked()) return host.reviewPage?.(input);
          }).catch(error=>error);
        };
        try {
          const capture=()=>{
            requireFact(!ended && !window.blocked() && !page.isClosed(),'PAGE_BLOCKED');
            const input={actor,step,row,attempt_ref,subject,chrome};
            window.signal.throwIfAborted();
            return pair?pair.capture(input):actor.captureReceipt(require('./interactive_native.cjs').nativeSpec(input));
          };
          let signal;
          try {
            if (nativeReceipt) {
              const c=step.result_checks[0];
              const {compareResult}=require('./observer/result_comparison.cjs');
              const sample=()=>window.sampleReceipt(action.id,invoked,supplement,
                text=>compareResult(text,c.expected,c.compare)===true,capture);
              // The whole sample owns capture, revalidation and any slow discard.
              try { signal=await track(actor,pair?pair.sample(sample,actor,checkPermission):sample()); }
              catch (error) {
                if (pair) ended=true;
                throw error;
              }
            } else {
              signal=await window.waitReceipt(action.id,invoked,4000,supplement);
              requireFact(!ended && !window.blocked() && !page.isClosed(),'PAGE_BLOCKED');
              if (chrome && !login && step.result_checks?.some(c=>c.wait==='receipt' && c.source==='codex-snapshot'))
                await capture();
            }
          } finally {
            if (!ended && !window.signal.aborted) await picture('receipt','回执缺口：未能确认即时提示在取图时仍可见，仅保留当前页面',signal);
          }
        } finally {
          release();
          const error=await extra;
          if (error && !ended) throw error;
        }
      }
      window.signal.throwIfAborted();
      const confirmed=await host.afterAction?.(structuredClone(action),window.traffic.writes(action.write));
      window.signal.throwIfAborted();
      if (poc && !login && !ended && action.write && step.readonly_steps?.length &&
          Number.isSafeInteger(confirmed?.first_return_ms) &&
          plan.cases.some(c=>c.steps.some(s=>s.step_id===step.readonly_steps[0] && s.display_order?.local_clock)))
        row.first_return_ms=confirmed.first_return_ms;
      if (poc && !login && !ended)
        await recordBusinessData(poc,host,step,record,input,confirmed);
    }

    const writeAction=()=>row.actions.find(item=>item.id===claimed.id);
    let acceptedCreation;
    function result(outcome,actual,transition) {
      const {write:id,id:action_id}=claimed;
      const object=row.object_ref;
      row.write={id,action_id,subject:object,outcome,actual,traffic:window.traffic.writes(id),
        ...(transition && {transition})};
    }
    try {
      await window.guard(async()=>{
        if (denied) throw denied;
        readback.before(step);
        await validate(login);
        await window.mark('observe');
        checkPermission();
        row.object_ref=subject()||step.intent;
        const scheduled=queryActions();
        if (!row.prior_queries) await host.prepareStep?.(key);
        readback.before(step);
        checkPermission();
        if (poc) await validate(login);
        verifyReadPermit();
        row.object_ref=subject()||step.intent;
        if (step.query_ids) for (const action of scheduled) checkDispatch(action);
        if (scheduled.length && !step.credential_entry)
          await picture('locator',poc?'本步操作前的业务视口，仅用于辅助定位':'本步操作前的脱敏视口，仅用于辅助定位');
        for (const action of scheduled) {
          window.signal.throwIfAborted();
          await dispatch(action);
        }
        window.signal.throwIfAborted();
        const observations=await checks('after');
        window.signal.throwIfAborted();
        if (!nativeRead) row.checks.push(...observations);
        row.actual_result=reportText(observations);
        if (continuation) await continuation.observe(row,step);
        if (claimed) {
          await window.traffic.flush();
          window.signal.throwIfAborted();
          const traffic=window.traffic.writes(claimed.write);
          // Snapshot before the adapter yields. The page can emit another
          // request during writeProof, verification, capture or window drain.
          const position=h.scope.resume_cancelled?.write===claimed.write && window.traffic.position();
          const deletion=row.native_readback && h.scope.write_targets?.[claimed.write]?.effect==='delete';
          const captured=deletion && nativeReceipt &&
            row.native_readback.native_trace?.length===2 &&
            row.native_readback.native_trace.every(task=>task.receipt_frame?.image_sha256);
          const proof=await host.writeProof(claimed.write,structuredClone(observations),structuredClone(traffic),
            structuredClone(writeAction()),...(deletion?[readback.notice(row,window.currentFeedback())]:[]),
            ...(pair?[undefined,structuredClone(row.native_readback.native_trace)]:
              captured?[structuredClone(row.native_readback.native_trace)]:[]));
          window.signal.throwIfAborted();
          requireFact(subject()===row.object_ref,'WRITE_PRECONDITION');
          let outcome=settleWrite(traffic,observations,proof,step,writeAction().evidence,h);
          if (continuation) requireFact(proof?.outcome==='pending' &&
            proof.object_id===continuation.prior.object_id,'READBACK');
          if (proof?.outcome==='pending') {
            requireFact(writeTimesMatch(traffic,writeAction().evidence,h),'WRITE_TIME');
            const pending=readback.begin(row,step,proof,writeAction(),traffic);
            if (pending.expected.deletion)
              requireFact(pending.expected.deletion.submit_ms===writeInvocation(writeAction().evidence,h),'WRITE_TIME');
            if (h.scope.write_targets[claimed.write].effect==='create')
              await effects.verify(row,step,claimed,'after');
            window.signal.throwIfAborted();
            result('unknown',proof.actual+'，待独立查回，禁止重复提交');
            row.write.pending_readback=pending;
          } else if (effects && (plan.linked_call || plan.serial_batch) && outcome==='accepted') {
            if (traffic.length!==1 || traffic[0].accepted!==true || traffic[0].transport!=='finished')
              outcome='unknown';
            else if (plan.serial_batch ? h.scope.write_targets[claimed.write].effect==='create' :
                     h.scope.writes.indexOf(claimed.write)===0) {
              const after=await effects.verify(row,step,claimed,'after');
              if (position) acceptedCreation={after,basis:{...position,request:traffic[0]}};
            }
          }
          window.signal.throwIfAborted();
          if (!row.write) result(outcome,outcome==='unknown'?'写入结果未核实，停止依赖操作，不能确认送达':
            proof?.actual||'缺少写入结果的独立证明',proof?.transition);
          if (outcome==='accepted' && step.readonly_steps) {
            row.write.outcome='unknown';
            requireFact(false,'READBACK');
          }
          if (outcome==='accepted') requireFact(!step.expected_rejection,'UNEXPECTED_WRITE');
          else requireFact(row.write.pending_readback || expectedRejection(step,observations,row.write),
            outcome==='rejected'?'WRITE_REJECTED':'WRITE_UNKNOWN');
        }
        const point=observations.some(c=>!c.passed)?'failure':
          claimed?'final':step.actions.length?'ordinary':'query';
        await picture(point,row.actual_result);
        if (step.required_for_next) requireFact(step.required_for_next.every(id=>
          observations.some(c=>c.id===id && c.passed)),'DEPENDENCY');
      });
    } catch (error) {
      ended=true;
      stop=row.stop=poc?.stopped() || code(denied||error);
      if (claimed && !row.write) {
        const recorded=writeAction();
        result(recorded?.disposition==='not-dispatched'?'not-dispatched':'unknown','操作结果未获确认，保留现场');
      }
      row.actual_result||=row.checks.length?reportText(row.checks):'未取得完整独立读值';
      if (!row.images.some(im=>im.full_page && ['failure','final','ordinary','query'].includes(im.point)))
        await picture(row.write?.outcome==='unknown'?'unknown':'blocked',row.actual_result+' · '+stop).catch(()=>{});
    }
    ended=true;
    const refusal=traffic=>expectedRejection(step,row.checks,row.write && {...row.write,traffic})?
      {action:row.write.action_id,check:row.checks.find(c=>c.phase==='after' && c.id===step.expected_rejection.rejected)}:null;
    const noticeReading=nativeReceipt && !row.write?.pending_readback?.expected?.deletion &&
      row.native_readback?.results.find(r=>r.result_id===step.result_checks[0].id);
    const message=['passed','mismatch'].includes(noticeReading?.status)?noticeReading.actual:null;
    Object.assign(row,await window.finish(!!stop,refusal,row.actions,!denied && !window.signal.aborted && !(pair && stop),message));
    if (poc?.stopped()) stop=row.stop=poc.stopped();
    if (row.signals.late_responses.some(session.blocks) && !stop)
      stop=row.stop='E_INTERACTIVE_LATE_RESPONSE';
    if (nativeReceipt && row.write && require('./interactive_native.cjs').closeReceipt(row,step,invoked)) {
      if (row.write.outcome==='accepted') row.write.outcome='unknown';
      if (!stop) stop=row.stop='E_INTERACTIVE_RECEIPT_WINDOW';
    }
    if (!stop) {
      try {
        if (row.write) {
          if (row.write.pending_readback)
            requireFact(writeTimesMatch(window.traffic.writes(claimed.write),writeAction().evidence,h),'WRITE_TIME');
          readback.anchor(row);
        }
        else await readback.observe(row);
      } catch (error) { stop=row.stop=code(error); }
    }
    if (row.write) {
      row.write.traffic=row.signals.traffic.filter(r=>r.write===row.write.id);
      // Multiple matches cannot override a confirmed MCP non-dispatch.
      // Retain every event, the original stop and the single claimed intent.
      if (row.write.outcome!=='not-dispatched' && (row.write.traffic.length>1 ||
          (row.signals.traffic.some(r=>r.receipt_state==='unattributed') &&
            !(row.write.pending_readback?.expected.deletion && !stop)))) {
        row.write.outcome='unknown';
        stop=row.stop='E_INTERACTIVE_EXTRA_WRITE_REQUEST';
      }
      // A response can arrive while the final full-page evidence is being reviewed.
      const after=row.checks.filter(c=>c.phase==='after');
      const write=row.write;
      if (['accepted','rejected'].includes(write.outcome) &&
          settleWrite(write.traffic,after,write,step,writeAction().evidence,h)!==write.outcome) {
        write.outcome='unknown';
        stop=row.stop='E_INTERACTIVE_WRITE_UNKNOWN';
      } else if (write.outcome==='rejected' && !expectedRejection(step,after,write) && !stop) {
        stop=row.stop='E_INTERACTIVE_WRITE_REJECTED';
      }
      if (acceptedCreation && write.outcome==='unknown') {
        write.provisional_create_at=acceptedCreation.after.at;
        acceptedCreation.after.accepted_basis=acceptedCreation.basis;
      }
      finishWrite(h,claimed,row.object_ref,write.outcome);
    }
    for (const image of row.images) {
      if (image.onsite?.auxiliary) continue;
      if (image.point==='final' && image.onsite?.decision==='missing')
        row.findings.push({source:'最终取证',status:'insufficient',occurrence_id:image.request_id,
          observed_step_id:key,impact:'最终整页图未覆盖滚动条变化后的文档，保留取证缺口',
          recommendation:'仅按原计划独立查回，不重复提交，不用后续图替代原图'});
      if (image.point==='receipt' && image.onsite?.decision==='missing')
        row.findings.push({source:'回执取证',status:'insufficient',occurrence_id:image.request_id,
          observed_step_id:key,impact:pair?'即时回执缺少整页图，原生核验单列':'即时回执缺图，无法核实当时提示',
          recommendation:'保留首次采集故障，单独核对同页业务结果，不重办写入'});
    }
    reviewSuccess(row,invoked);
    row.ended_at=now();
    const file='interactive-'+number(index+1)+'.json';
    emit(join(output,file),row);
    const receipt={file,sha256:fileHash(join(output,file))};
    if (!chrome && h.attempt) require(join(h.child_skill,'scripts','attempt_binding.cjs'))
      .recordStep(h.attempt,row,receipt);
    records.push(receipt);
    await host.progress?.(structuredClone({step_id:key,stop,sequence:index+1,modelActions}));
    tail=await session.checkpoint(stop || index+1===plan.order.length);
    if (!stop && tail?.some(session.blocks)) stop='E_INTERACTIVE_LATE_RESPONSE';
    if (!stop) readback.seal(row,receipt);
  }
  const end={...start,ended_at:now(),records,stop,start_sha256:fileHash(startFile)};
  if (tail?.length) end.late_responses=tail;
  if (cleanup) end.actor_cleanup=cleanup;
  emit(join(output,'interactive-end.json'),end);
  return end;
}

module.exports={verifyCandidate,readChecks,claimWrite,finishWrite,reservation,settleWrite,expectedRejection,recordBusinessData,runInteractive};
