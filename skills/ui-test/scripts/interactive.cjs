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
async function readChecks(page,checks,phase='after') {
  requireFact(Array.isArray(checks) && checks.length,'CHECKS_MISSING');
  const rows=[];
  for (const {id,label,locator,kind,expected,private:hide=false} of checks) {
    requireFact(text(id) && text(label) && !rows.some(r=>r.id===id) &&
      ['string','boolean'].includes(typeof expected),'CHECK');
    requireFact(locator?.page()===page && !page.isClosed?.(),'CHECK_BINDING');
    requireFact(await locator.count()===1 && await locator.isVisible(),'CHECK_AMBIGUOUS');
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
function claimWrite(h,action,subject,proof) {
  if (h.stage==='midscene' && h.model_decision)
    requireFact(proof?.verified && proof.phase==='before' && proof.action===action.id &&
      proof.write===action.write && proof.remaining[0]===action.write,'EFFECT_PROOF');
  const index=h.scope.writes.indexOf(action.write);
  requireFact(index>=0 && text(subject) && text(action.id),'NOT_APPROVED');
  for (let i=0;i<index;i++) {
    const item=read(writeFile(h,i)),prior=read(writeFile(h,i,true));
    requireFact(prior.run_id===h.run_id && prior.id===h.scope.writes[i] && prior.subject===subject &&
      item.run_id===prior.run_id && item.id===prior.id && item.action_id===prior.action_id &&
      item.subject===subject && prior.outcome==='accepted','WRITE_PRECONDITION');
  }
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
  requireFact(resolve(suite,'..','explore-chrome','scripts')===observer &&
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
  if (!text(proof?.actual) || !checks.length || requests.length>1) return 'unknown';
  if (proof.outcome==='rejected') return requests[0]?.accepted===true?'unknown':'rejected';
  const proves=id=>checks.some(c=>c.id===id && c.passed);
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
  return checks.map(c=>c.label+'「'+c.actual+'」'+(c.passed?'':'，应为「'+c.expected+'」')).join('，');
}

async function runInteractive(host) {
  const plan=reservation(host),h=structuredClone(host.handoff);
  const {page,pageId}=host;
  const {run_id,request_sha256,plan_sha256,stage,observer,output}=h;
  const chrome=stage==='explore-chrome';
  requireFact([host.validatePage,host.reviewPage,host.read,host.guard].every(f=>typeof f==='function') &&
    (!h.scope.writes.length || [host.subject,host.matchTraffic,host.writeProof].every(f=>typeof f==='function')) &&
    (!chrome && !h.scope.credential_entry || Number.isSafeInteger(pageId)),'HOST');
  const binding=await pageBinding(page,pageId);
  if (!chrome) binding.page_ref??=randomUUID();
  const origin=new URL(page.url()).origin;
  const poc=h.scope.poc && require('./poc_boundary.cjs').pocBoundary(host,page,h.scope.poc);
  const validate=async(credentials=false)=>{
    try {
      requireFact(!page.isClosed() && new URL(page.url()).origin===origin &&
        await host.validatePage(page,structuredClone(h.scope))===true,'SCOPE');
      if (pageId!==undefined)
        requireFact((await pageBinding(page,pageId)).targetId===binding.targetId,'TARGET');
      if (poc) await poc.inspect(credentials);
    } catch (error) {
      // A later safe view cannot restore a failed binding, even for a stop image.
      if (poc) poc.deny('SCOPE');
      throw error;
    }
  };
  // A changed POC is recorded as a stopped first step, with no external action.
  if (!poc) await validate();
  const start={run_id,request_sha256,plan_sha256,stage,binding,started_at:now()};
  const startFile=join(output,'interactive-start.json');
  if (h.attempt) require(join(h.child_skill,'scripts','attempt_binding.cjs'))
    .start(h.attempt,h.project,host.runner,'interactive-midscene');
  emit(startFile,start);
  const records=[],actors=new Map();
  let stop=null,modelActions=0,context;
  function protectedAdapter(login) {
    if (!poc) return {};
    const {credentialCall,chooseCredential,resolveCredential}=host;
    if (login && ![credentialCall,chooseCredential,resolveCredential].every(fn=>typeof fn==='function'))
      poc.deny('CREDENTIALS');
    return {
      async call(tool,args) {
        await validate(login);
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
        return value;
      }
    };
  }
  async function actorFor(step) {
    const useChrome=chrome || step.credential_entry;
    const entry=join(useChrome?observer:join(h.child_skill,'scripts'),'interactive.cjs');
    const login=!!step.credential_entry, actorKey=login && poc?'local-credentials':entry;
    if (!actors.has(actorKey)) {
      const api=require(entry);
      const agent=useChrome?null:api.createInteractiveAgent({page,midsceneRoot:host.midsceneRoot,
        modelService:host.modelService,decision:h.model_decision,outputRoot:h.project,
        poc,requestLimit:h.scope.model_calls,validateModelPage:validate});
      const actor=api.createInteractiveActor({...host,...protectedAdapter(login),agent,runId:run_id,output,
        beforeDispatch:action=>context.permit(action),
        verifyHit:async(action,point)=>{
          await context.guard(action);
          return await host.verifyHit(action,point);
        }});
      actors.set(actorKey,actor);
      await actor.ready();
    }
    return actors.get(actorKey);
  }

  const effects=!chrome && h.model_decision && h.scope.writes.length ?
    require('./effect_guard.cjs').effectGuard({handoff:h,host,page,readChecks,poc,validate,plan}) : null;
  const session=observeTraffic(page,host.matchTraffic);
  try {
    for (const [index,key] of plan.order.entries()) {
      await runStep(index,key);
      if (stop) break;
    }
  } finally {
    session.stop();
    for (const actor of actors.values()) await actor.close();
  }
  async function runStep(index,key) {
    const owner=plan.cases.find(c=>c.steps.some(s=>s.step_id===key));
    const {case_id,branch_id,attempt_ref}=owner;
    const step=owner.steps.find(s=>s.step_id===key);
    const ids={stage,run_id,case_id,branch_id,attempt_ref,step_id:key};
    const row={...ids,plan_sha256,request_sha256,sequence:index+1,started_at:now(),binding,
      actions:[],checks:[],images:[],object_ref:step.intent,actual_result:'',write:null,stop:null};
    const login=!!step.credential_entry;
    let denied;
    try { checkPermission(); } catch (error) { denied=error; }
    const window=await beginWindow(h,page,binding,step,host,session,poc,!!denied);
    const {savePage}=require(join(observer,'page_evidence.cjs'));
    const {collect}=require(join(observer,'onsite.cjs'));
    let active=null,claimed=null,armed=false,ended=false;
    function subject() {
      const object=host.subject?.();
      return text(object)?object:null;
    }
    // A newly requested read needs current consent. Already dispatched
    // actions still require their own same-object result reconciliation.
    function checkRead() {
      if (!row.actions.some(a=>a.dispatched || a.disposition==='unknown')) checkPermission();
    }
    async function checks(phase) {
      checkRead();
      await validate();
      checkRead();
      const items=await host.read(key,phase);
      checkRead();
      const results=await readChecks(page,poc?items.map(item=>({...item,private:false})):items,phase);
      if (poc) await poc.clean(results);
      // Check the baseline before dispatch and the final reads before using
      // them for a write outcome or allowing another step.
      const before=phase==='before';
      requireFact(orderedReadbacks(row.actions,before?results:[...row.checks,...results],before),'CHECK_TIME');
      const expected=phase==='after'?step.checks:step.before_checks;
      requireFact(equal(results.map(c=>c.id),expected),'CHECK_SCOPE');
      await validate();
      return results;
    }
    let invoked;
    async function picture(point,observation,signal,reviewPage=host.reviewPage) {
      if (!denied) checkRead();
      const object_ref=denied?row.object_ref:subject()||row.object_ref;
      const masks=denied || poc || window.blocked()?[]:await host.masks?.(key,point)??[];
      const image={...ids,point,object_ref,full_page:point!=='locator',moment_ref:point,observation,
        ...(['receipt','notice'].includes(point) && {moment_ref:point+':'+key+':'+claimed.id,feedback_ref:null}),
        support:point==='locator'?'context':'direct',role:['locator','ordinary'].includes(point)?'ordinary':'key',
        caption:[object_ref,point,observation].join(' · ')};
      const missing=denied?'本步许可已失效，未取图':poc?.stopped()?'未能核实测试项目或隔离认证画面，未保存或传输，缺少本步原图':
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
      const result=await collect({image,images:row.images,reviewPage,repairPage:poc && host.repairPage?async input=>{
          await validate();
          return host.repairPage(input);
        }:host.repairPage,
        readback:row.checks,protect:true,masks,take:(item,review)=>savePage(page,output,item,{
          masks,check:async()=>{await validate();checkRead();},originalBusiness:!!poc,review,sample:signal?sample:undefined,requireReview:item.full_page,missingReason:missing})});
      if (!missing) await window.mark('image_received');
      if (poc?.stopped()) throw Error(poc.stopped());
      if (point!=='notice')
        requireFact(!result.full_page || result.onsite?.decision==='verified','IMAGE_UNVERIFIED');
    }
    function checkPermission() {
      if (!chrome && h.model_decision) {
        try { require(join(h.child_skill,'scripts','first_consent.cjs')).assertCurrent(h.model_decision,key); }
        catch (error) { denied=error;throw error; }
      }
    }
    const writeIndex=step.actions.findIndex(a=>a.write);
    const guarding=action=>effects && writeIndex>=0 && step.actions.findIndex(a=>a.id===action.id)<=writeIndex;
    let proof;
    async function guard(action) {
      await validate(login);
      if (guarding(action)) proof=await effects.verify(row,step,action,'before');
      requireFact(!ended && active && equal(active,action) && await host.guard(structuredClone(action))===true,'TARGET_CHANGED');
      if (action.write) {
        const observed=await checks('before');
        const comparable=items=>items.map(({at,...rest})=>rest);
        requireFact(text(subject()) && row.object_ref===subject() && observed.every(c=>c.passed) &&
          equal(comparable(row.checks),comparable(observed)),'WRITE_PRECONDITION');
      }
    }
    context={guard,async permit(action){
      requireFact(!armed,'REPEATED_ACTION');
      await guard(action);
      if (!chrome && !step.credential_entry && !action.focused) modelActions++;
      if (action.write) {
        await session.flush();
        requireFact(session.safe(),'LATE_RESPONSE');
        checkPermission();
        if (h.attempt) require(join(h.child_skill,'scripts','attempt_binding.cjs')).claimEffect(h.attempt,key,row.object_ref);
        claimWrite(h,action,row.object_ref,proof);
        effects?.claim(action.write);
        claimed=action;
        window.traffic.start(action.write);
      }
      await window.mark(action.kind);
      requireFact(!ended,'STOPPED');
      requireFact(session.safe(),'LATE_RESPONSE');
      if (poc) await validate(login);
      checkPermission();
      armed=true;
      // A dialog or page loss during the tool call must never appear as a proven non-dispatch.
      row.actions.at(-1).disposition='unknown';
      return true;
    }};

    async function dispatch(planned) {
      checkPermission();
      // A follow-up navigation in this step must not erase a conflicting write scene.
      if (claimed) requireFact(writeTimesMatch(window.traffic.writes(claimed.write),writeAction().evidence,h),
        'WRITE_UNKNOWN');
      const action={...planned,step_id:key};
      if (poc) await validate(login);
      const skip=await host.prepareAction?.(structuredClone(action));
      if (skip) {
        requireFact(planned.optional===true && !planned.write && text(skip),'SKIP');
        row.actions.push({...action,evidence:null,dispatched:false,disposition:'skipped',reason:skip});
        return;
      }
      row.object_ref=subject()||row.object_ref;
      if (action.write) {
        row.checks=await checks('before');
        requireFact(row.checks.every(c=>c.passed) && text(subject()),'WRITE_PRECONDITION');
        await picture('pre_submit',reportText(row.checks));
      }
      const actor=await actorFor(step);
      if (action.intent.includes('{{object}}')) requireFact(text(subject()),'SUBJECT');
      active={...action,...(guarding(action) && {require_hit:true}),case_id,intent:action.intent.replaceAll('{{object}}',()=>subject())};
      armed=false;
      if (poc && !login) await poc.clean(active);
      const record={...action,dispatched:false,disposition:'not-dispatched',evidence:null};
      row.actions.push(record);
      try {
        record.evidence=await actor.act(active);
        requireFact(armed && record.evidence?.receipt?.ref,'RECEIPT');
        record.dispatched=true;
        record.disposition='dispatched';
      } catch (error) {
        if (error.action) record.evidence=error.action;
        else if (error.receipt) {
          const {receipt}=error;
          record.evidence={actor:'midscene',receipt,tool:receipt.tool,basis:'SDK 未确认',
            started_at:receipt.started_at,ended_at:receipt.ended_at};
        }
        if (error.message==='E_CHROME_INTERACTIVE_NOT_DISPATCHED') record.disposition='not-dispatched';
        throw error;
      } finally {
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
            if (poc) await validate();
            if (!ended && !window.blocked()) return host.reviewPage?.(input);
          }).catch(error=>error);
        };
        try {
          const signal=await window.waitReceipt(action.id,invoked,4000,supplement);
          requireFact(!ended && !window.blocked() && !page.isClosed(),'PAGE_BLOCKED');
          await picture('receipt','回执缺口：未能确认即时提示在取图时仍可见，仅保留当前页面',signal);
        } finally {
          release();
          const error=await extra;
          if (error) throw error;
        }
      }
      await host.afterAction?.(structuredClone(action),window.traffic.writes(action.write));
    }

    const writeAction=()=>row.actions.find(item=>item.id===claimed.id);
    function result(outcome,actual,transition) {
      const {write:id,id:action_id}=claimed;
      const object=row.object_ref;
      row.write={id,action_id,subject:object,outcome,actual,traffic:window.traffic.writes(id),
        ...(transition && {transition})};
    }
    try {
      await window.guard(async()=>{
        if (denied) throw denied;
        await validate(login);
        await window.mark('observe');
        checkPermission();
        await host.prepareStep?.(key);
        checkPermission();
        if (poc) await validate(login);
        row.object_ref=subject()||step.intent;
        if (step.actions.length && !step.credential_entry)
          await picture('locator',poc?'本步操作前的业务视口，仅用于辅助定位':'本步操作前的脱敏视口，仅用于辅助定位');
        for (const action of step.actions) await dispatch(action);
        const observations=await checks('after');
        row.checks.push(...observations);
        row.actual_result=reportText(observations);
        if (claimed) {
          await window.traffic.flush();
          const traffic=window.traffic.writes(claimed.write);
          const proof=await host.writeProof(claimed.write,structuredClone(observations),structuredClone(traffic));
          requireFact(subject()===row.object_ref,'WRITE_PRECONDITION');
          let outcome=settleWrite(traffic,observations,proof,step,writeAction().evidence,h);
          if (effects && plan.linked_call && outcome==='accepted') {
            if (traffic.length!==1 || traffic[0].accepted!==true || traffic[0].transport!=='finished')
              outcome='unknown';
            else if (h.scope.writes.indexOf(claimed.write)===0)
              await effects.verify(row,step,claimed,'after');
          }
          result(outcome,outcome==='unknown'?'写入结果未核实，停止依赖操作，不能确认送达':
            proof?.actual||'缺少写入结果的独立证明',proof?.transition);
          if (outcome==='accepted') requireFact(!step.expected_rejection,'UNEXPECTED_WRITE');
          else requireFact(expectedRejection(step,observations,row.write),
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
      stop=row.stop=poc?.stopped() || code(error);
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
    Object.assign(row,await window.finish(!!stop,refusal,row.actions));
    if (poc?.stopped()) stop=row.stop=poc.stopped();
    if (row.signals.late_responses.some(session.blocks) && !stop)
      stop=row.stop='E_INTERACTIVE_LATE_RESPONSE';
    if (row.write) {
      row.write.traffic=row.signals.traffic.filter(r=>r.write===row.write.id);
      // Multiple matches cannot override a confirmed MCP non-dispatch.
      // Retain every event, the original stop and the single claimed intent.
      if (row.write.outcome!=='not-dispatched' && row.write.traffic.length>1) {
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
      finishWrite(h,claimed,row.object_ref,write.outcome);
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
  }
  const end={...start,ended_at:now(),records,stop,start_sha256:fileHash(startFile)};
  emit(join(output,'interactive-end.json'),end);
  return end;
}

module.exports={readChecks,claimWrite,finishWrite,reservation,settleWrite,expectedRejection,runInteractive};
