/** Execute the approved plan on the page supplied by the current stage attempt. */
const nonempty = s => typeof s === 'string' && s.trim().length > 0;
const actors = {read:'none', aiTap:'midscene', aiInput:'midscene', aiQuery:'midscene', click:'playwright', goto:'playwright'};
const phases = new Set(['preparation','test','control']);

function validateSteps(steps, original) {
  if (!Array.isArray(steps) || !steps.length) throw Error('Missing page steps');
  const ids = new Set();
  for (const [index,s] of steps.entries()) {
    const native=original?.version==='1.3';
    if (native) {
      const source=original.steps?.[index];
      if (!source || source.step_id!==s.step_id || source.operation!==s.operation ||
          source.action!==s.action || source.target!==undefined && source.target!==s.target ||
          source.value!==undefined && source.value!==s.value || s.takeover || s.operation==='click')
        throw Error('E_MIDSCENE_ORIGINAL');
    }
    if (!s || !nonempty(s.step_id) || ids.has(s.step_id) || !nonempty(s.action) ||
        !Object.hasOwn(actors,s.operation) || !nonempty(s.target) || !phases.has(s.phase) ||
        (s.phase === 'test' && actors[s.operation] === 'playwright') ||
        (s.operation === 'aiInput' && typeof s.value !== 'string'))
      throw Error('Invalid action, phase or step identity');
    if (s.autosave && !s.write_guard) throw Error('E_MIDSCENE_AUTOSAVE_GUARD');
    if (s.operation==='read' && (s.observe?.response || s.observe?.write || s.takeover))
      throw Error('A pure read cannot dispatch a business action');
    if (s.operation==='aiQuery' && (s.phase==='test' || native))
      throw Error('A model query cannot perform a tested action');
    if (s.interactive && (s.operation!=='aiTap' || s.takeover ||
        ![s.interactive.selector,s.interactive.role,s.interactive.name_prefix].every(nonempty)))
      throw Error('Invalid interactive scope');
    if (s.reveal!==undefined && !nonempty(s.reveal) ||
        s.capture_viewport!==undefined && typeof s.capture_viewport!=='boolean')
      throw Error('Invalid capture options');
    ids.add(s.step_id);
    if (!native && !s.expect && !s.observe?.visible && !s.observe?.response && !s.observe?.control) throw Error('Missing deterministic assertion');
    if (s.expect) {
      const e = s.expect;
      const checks = ['visible','text','value'].filter(k => Object.hasOwn(e,k));
      if (!nonempty(e.selector) || checks.length !== 1 ||
          (checks[0] === 'visible' ? typeof e.visible !== 'boolean' : typeof e[checks[0]] !== 'string'))
        throw Error('Invalid deterministic assertion');
    }
  }
}

async function readExpected(page, expected, authorize) {
  authorize();
  const locator = page.locator(expected.selector);
  const count = await locator.count(); // Multiple matches cannot verify a specific target.
  if (count > 1) return {status:'failed',actual:'Ambiguous target ('+count+' matches)'};
  authorize();
  const visible = !!count && await locator.isVisible();
  const key = Object.hasOwn(expected,'visible') ? 'visible' : Object.hasOwn(expected,'value') ? 'value' : 'text';
  if (key !== 'visible' && !visible) return {status:'failed',actual:'Expected target is not visible'};
  authorize();
  const actual = key === 'visible' ? visible : key === 'value' ? await locator.inputValue({timeout:2000}) : await locator.innerText({timeout:2000});
  return {status: actual === expected[key] ? 'passed':'failed',actual,key};
}

async function runPageSteps({page, poc, original, identity, output, PlaywrightAgent, steps, record, capture, stop, modelService, decision, outputRoot, agentOptions = {}, chooseTarget, midsceneRoot, linked,
    shared = require('node:path').resolve(__dirname,'../../ui-test/scripts/observer')}) {
  const {monitorCase,agentSource}=require('./stage_monitor.cjs');
  const native=original?.version==='1.3';
  if(native) {
    if (!decision || !identity || !output || !modelService) throw Error('E_MIDSCENE_CONSENT');
    if (steps.some(s=>!decision.decisions.some(d=>d.allowed && d.step_id===s.step_id) ||
        s.permission?.effect!=='read' && !decision.attempt)) throw Error('E_MIDSCENE_CONSENT');
    if (steps.some(s=>['aiTap','aiInput'].includes(s.operation)) && typeof modelService.verifyHit!=='function')
      throw Error('E_MIDSCENE_HIT');
  }
  let denied;
  const check=step=>{
    // An in-flight feedback wait and the foreground step can both observe
    // revocation. Record the first stop once and keep this attempt stopped.
    // The transport may already have recorded the rejection at request,
    // retry or switch. Keep that stop during cleanup instead of recording
    // another action. Other model failures do not imply lost permission.
    if (!denied && model?.stopped==='REVOKED') denied=Error('E_CONSENT_REVOKED');
    if (denied) throw denied;
    try { return require('./first_consent.cjs').assertCurrent(decision,step.step_id); }
    catch (error) { denied=error; throw error; }
  };
  function checkLanding(s) {
    check(s);
    if (decision && page.url()!==s.permission.entry) throw Error('E_CONSENT_ENTRY');
  }
  const observe=monitorCase(page,shared,linked,poc,decision?check:undefined,checkLanding);
  const actor=agentSource(PlaywrightAgent,midsceneRoot);
  if (native && actor!=='midscene') throw Error('E_MIDSCENE_MODEL_AGENT');
  const restricted=decision?.model_calls!==undefined ||
    decision?.decisions.some(d=>d.allowed && d.scope.cost && !['zero','approved-unlimited'].includes(d.scope.cost));
  const model=modelService || actor==='midscene' || restricted
    ? require('./model_destination.cjs').connection({modelService,decision,outputRoot,page,midsceneRoot,actor,
        poc,validateModelPage:poc?()=>poc.inspect():undefined}) : null;
  let agent,activeStep,activeGuard,hitChecked;
  for (const [index,s] of steps.entries()) {
    const source=native && original.steps.find(o=>o.step_id===s.step_id);
    const next = steps[index+1]?.step_id;
    const bootstrap = index===0 && s.operation==='goto' && poc?.beforeNavigation;
    const inspectSource = bootstrap || poc?.inspect;
    const protectedNavigation = s.operation==='goto' && !!(decision || poc);
    const step = {step_id:s.step_id,action:s.action,phase:s.phase, operation:s.operation, action_actor:'none',
      verification_actor:'none', expected_result:source?.expected_result || s.expected_result || JSON.stringify(s.expect || s.observe),
      status:'blocked'};
    // A timeout, a dialog or revocation may leave a new, unapproved page
    // behind. Even failure evidence must wait for a verified landing.
    if (protectedNavigation) step.navigation_unverified=true;
    const {probe} = require('./step_takeover.cjs');
    let baseline; // Bind the closed control before Midscene attempts the action.
    let point = 'blocked';
    let caseStop = true;
    const protect=!!linked || steps.slice(index+1).some(next=>!['aiQuery','read'].includes(next.operation));
    // A receipt for a previous read cannot authorize a later image. Share
    // the live decision with each capture, including takeover and retakes.
    let captureError;
    function permit() {
      if (captureError || denied || step.navigation_unverified) return false;
      try {
        if (protectedNavigation) checkLanding(s);
        else check(s);
        return true;
      } catch (error) {
        captureError=error;
        if (protectedNavigation) step.navigation_unverified=true;
        return false;
      }
    }
    function noteStop() {
      if (!captureError || step.write_state==='write_outcome_unknown') return;
      describeFailure(captureError);
      delete step.continuation;
    }
    async function take(item,moment) {
      if (decision) {
        // Keep the callback local, outside the serializable observation.
        Object.defineProperty(moment,'permit',{value:permit});
        if (!permit()) moment.permissionDenied=true;
      }
      const image=await capture(page,item,moment);
      if (decision && !permit()) noteStop();
      return image;
    }
    const snapshot=(point,observation,extra={})=>take(step,{
      protect:protect && point!=='receipt',revisit:s.revisit,originalOnly:s.evidence_required==='original-page',
      point,object_ref:[s.business_object,s.observe?.response?.object?.value,step.action_target,s.target].find(nonempty),
      observation,moment_ref:point+'-'+(step.dispatch_count||0),...extra});
    const atAction=async (when,document)=>{
      if (when==='before' && s.capture_viewport===true && s.operation.startsWith('ai'))
        await snapshot('ordinary',poc?'动作前本地业务视口，不代表实际模型输入':'动作前本地脱敏视口，不代表实际模型输入',
          {fullPage:false,support:'context',moment_ref:'locator',document});
      if (s.observe?.write && (when!=='before' || !s.confirmation || step.dispatch_count===1)) {
        const image=await snapshot(when==='before'?'pre_submit':'receipt',when==='before'?'提交前':'动作返回时画面，回执内容待核对',{document});
        if (when==='before' && captureError) throw captureError;
        if (when==='before' && image?.onsite?.decision==='pause') {
          step.capture_pause='提交前整页待补，保留本例唯一现场';
          throw Error('capture interrupted');
        }
      }
    };
    function ensureAgent() {
      if (agent) return;
      const checked=(native || poc) && model;
      const options={...agentOptions,...model?.options,screenshotShrinkFactor:1};
      if (checked) Object.assign(options,{generateReport:false,persistExecutionDump:false,autoPrintReportMsg:false});
      if (native) Object.assign(options,{forceChromeSelectRendering:false,forceSameTabNavigation:false});
      if (checked || decision) options.beforeInvokeAction=async(name,param)=>{
        if (native && (!activeGuard || hitChecked)) throw Error('E_MIDSCENE_MODEL_HIT');
        await agentOptions.beforeInvokeAction?.(name,param);
        if (checked) await model.verifyPoint(agent,name,param);
        if (native) {await activeGuard();hitChecked=true;}
        check(activeStep);
      };
      agent=new PlaywrightAgent(page,options);
      model?.bind(agent);
      if (native && actor==='midscene' && (agent.interface?.underlyingPage!==page || agent.dryMode ||
          agent.frozenUIContext || agent.taskCache || agent.dump?.sdkVersion!=='1.17.7' ||
          agent.opts?.customActions || agent.interface.onBeforeInvokeAction!==options.beforeInvokeAction ||
          agent.modelConfigManager?.getUploadTestServerUrl())) throw Error('E_MIDSCENE_MODEL_PAGE');
    }
    let nativeBaseline;
    function nativeSpec() {
      const checks=(s.result_checks??[]).map(c=>source.result_checks.find(r=>r.id===c.id));
      return {...identity,step_id:s.step_id,case_binding:s.case_binding,case_plan_sha256:s.case_plan_sha256,
        object_id:s.object_id??identity.object_id,
        action_target:step.action_target,action_receipt_ref:step.action_receipt_ref,result_checks:checks};
    }
    async function beforeNative(guard) {
      activeStep=s;
      ensureAgent();
      nativeBaseline=await require('./native_results.cjs').nativeBefore({
        spec:nativeSpec(),agent,actor,poc,model,check:guard});
    }
    async function verifyNative(guard) {
      activeStep=s;
      ensureAgent();
      const spec=nativeSpec();
      if (s.expect || s.observe) step.diagnostic={status:step.status,actual_result:step.actual_result,
        readback:step.readback,verification_actor:step.verification_actor};
      delete step.readback;
      const proof=await require('./native_results.cjs').nativeResults({spec,output,agent,actor,poc,model,
        check:guard,baseline:nativeBaseline,action:step.native_actions?.at(-1)});
      Object.assign(step,proof);
      if(s.operation==='read') step.observation_actor=actor;
      if (s.permission.effect!=='read' && proof.status!=='passed' &&
          !['accepted','rejected'].includes(step.write_result?.acceptance)) step.write_state='write_outcome_unknown';
      if (step.diagnostic) step.actual_result+=' · 辅助核验 '+step.diagnostic.actual_result;
      if (step.write_state==='write_outcome_unknown') step.status='unknown';
    }
    async function act(target,scope,guard) {
      activeStep=s;
      activeGuard=guard;
      hitChecked=false;
      check(s);
      if (poc) {
        await poc.clean(target);
        await inspectSource();
      }
      if (actors[s.operation] === 'midscene') {
        ensureAgent();
        if (typeof agent[s.operation] !== 'function') throw Error('SDK method unavailable');
      }
      if (s.operation==='goto' && typeof page.goto!=='function') throw Error('SDK method unavailable');
      const grant=check(s);
      if (grant?.model_calls!==undefined && !model && actors[s.operation]==='midscene')
        throw Error('E_MIDSCENE_MODEL_RETRIES_UNVERIFIED');
      if (model && actors[s.operation]==='midscene') return model.run(s,()=>invoke(target,scope),target);
      return invoke(target,scope);
    }
    async function invoke(target,scope) {
      check(s);
      if (!linked && decision?.attempt) require('./attempt_binding.cjs').claimEffect(decision.attempt,s.step_id);
      if (bootstrap && page.url()!=='about:blank') poc.deny('SCOPE');
      // The monitor is armed before consent/model checks. Only reaching the
      // actual tool is a dispatch, even if it subsequently throws.
      step.action_actor = actors[s.operation]==='midscene' ? actor : actors[s.operation];
      step.dispatched = true;
      if (native && ['aiTap','aiInput'].includes(s.operation)) {
        const index=agent.dump?.executions?.length;
        const start=Date.now();
        try {
          if(s.operation==='aiTap') await agent.aiTap(target);
          else await agent.aiInput(target,{value:s.value});
        } finally {
          const entry=require('./interactive.cjs').trace(agent.dump?.executions?.slice(index)??[],
            s.operation==='aiTap'?'Tap':'Input',start,Date.now());
          activeGuard=undefined;
          entry.verified=entry.verified && hitChecked;
          (step.native_actions??=[]).push({...entry,action_receipt_ref:step.action_receipt_ref,
            target,tool:s.operation,actor,input:s.value});
        }
        if(!step.native_actions.at(-1).verified) throw Error('E_MIDSCENE_MODEL_TRACE');
      } else if (s.operation === 'aiTap') await agent.aiTap(target);
      else if (s.operation === 'aiInput') await agent.aiInput(s.target,{value:s.value});
      else if (s.operation === 'aiQuery') {
        step.action_actor = 'none'; step.observation_actor = actor;
        step.model_observation = await agent.aiQuery(s.target);
      } else if (s.operation === 'click') await scope.locator(s.target).click();
      else {
        if (bootstrap) delete poc.beforeNavigation;
        await page.goto(s.target);
        if (step.interval) return; // Never amend an interrupted step on late completion.
        step.dispatch_outcome='returned'; // Landing and scope are separate checks.
        checkLanding(s);
        if (poc) await poc.inspect();
        checkLanding(s);
      }
    }
    function describeFailure(error) {
      // Keep errors local and bounded; SDK exceptions can include full prompts and request data.
      const message = typeof error?.message === 'string' ? error.message.slice(0,2048) : '';
      const category = /^(E_CONSENT_(?:REVOKED|ENTRY)|E_CHROME_PRECONDITION|E_MIDSCENE_MODEL_[A-Z_]+)$/.test(message) ? message :
        error?.name === 'TimeoutError' || /timed?\s*out|timeout/i.test(message) ? 'timeout' :
        /page changed|E_CHROME_FRAME_IDENTITY/i.test(message) ? 'page changed' :
        /native dialog/i.test(message) ? 'native dialog' :
        /Write precondition revoked/i.test(message) ? 'write precondition revoked' :
        /strict mode violation|ambiguous|multiple (?:matching |matched )?(?:elements|targets|matches)/i.test(message) ? 'ambiguous target' :
        /not found|no (?:matching )?(?:element|target)|cannot (?:locate|find)/i.test(message) ? 'missing target' :
        /SDK method unavailable/i.test(message) ? 'SDK method unavailable' :
        /target closed|page.*closed|context.*closed/i.test(message) ? 'page closed' : 'unclassified failure';
      // Keep unclassified host, SDK and page-loss failures at batch scope.
      caseStop = ['ambiguous target','missing target','write precondition revoked','page changed',
        'timeout','native dialog','E_CONSENT_REVOKED','E_CONSENT_ENTRY','E_CHROME_PRECONDITION'].includes(category) ||
        category.startsWith('E_MIDSCENE_MODEL_');
      point = category === 'timeout' ? 'timeout':'blocked';
      step.reason = s.operation+' '+(step.verification_actor === 'playwright' ? 'readback' : 'execution')+' · '+category; // Only allowlisted diagnostics leave the SDK boundary.
      step.actual_result = step.reason;
      step.status = 'blocked';
    }
    async function recover(error,dispatch) {
      if (error?.message==='E_CONSENT_REVOKED' || model?.stopped || step.action_actor!==actor || step.write_state || s.observe) return false;
      if (error) describeFailure(error);
      else point='failure';
      if (point==='timeout' || !(await probe(page,s,baseline))) return false;
      const initial=step.readback || await readExpected(page,s.expect,()=>check(s)).catch(()=>null);
      if (initial?.actual!==false) return false;
      const first=step.first_attempt={
        action_actor:actor,action_tool:s.operation,action_receipt_ref:step.action_receipt_ref,
        dispatch_outcome:step.dispatch_outcome,status:step.status,actual_result:step.actual_result,
        reason:step.reason||step.actual_result,point,readback:{...initial,verification_actor:'playwright'},
        no_effect:{selector:s.expect.selector,visible:false}};
      // The capture cache merges the first snapshot with the final outcome.
      // Keep its diagnostic and failed read in the first attempt only.
      await take({...step,reason:undefined,readback:undefined},
        {point,object_ref:step.action_target || s.target,observation:first.actual_result,moment_ref:'first-attempt'});
      if (captureError) throw captureError;
      delete step.readback;
      const takeover=step.takeover={action_actor:'none',operation:s.takeover.kind,selector:s.takeover.selector,
        basis:'Step permission, low risk, same identified control and panel still closed',status:'denied'};
      try {
        const active=await dispatch(()=>probe(page,s,baseline,true,()=>check(s)));
        if (!active) {
          step.reason='Activation unconfirmed; no retry';
          step.status='blocked';
          step.actual_result=step.reason;
          takeover.status='unknown';
          return true;
        }
        step.verification_actor='playwright';
        try { step.readback=await readExpected(page,s.expect,()=>check(s)); }
        catch { step.readback={status:'blocked',actual:'Final read unavailable'}; }
        takeover.readback=step.readback;
        step.status=takeover.status=step.readback.status;
        step.actual_result=JSON.stringify(step.readback);
        if (step.status==='passed') delete step.reason;
        else step.reason='Takeover final read did not confirm the expected state';
        return true;
      } finally {
        if (step.dispatch_count===2) {
          Object.assign(takeover,{action_actor:step.action_actor,action_tool:step.action_tool,
            action_receipt_ref:step.action_receipt_ref,dispatch_outcome:step.dispatch_outcome});
          if (takeover.status==='denied') takeover.status='unknown';
        }
      }
    }
    try {
      if (decision && s.operation==='goto' &&
          decision.decisions.find(d=>d.step_id===s.step_id && d.allowed)?.scope.entry!==s.target)
        throw Error('E_CONSENT_ENTRY');
      check(s);
      if (poc) await inspectSource();
      baseline = await probe(page,s);
      const needsBefore=native && ['aiTap','aiInput'].includes(s.operation) &&
        nativeSpec().result_checks.some(c=>(c.kind??'business')==='business' && c.require_change===true);
      await observe(s,step,chooseTarget,act,async scope=>{
        check(s);
        if (poc) await poc.inspect();
        step.verification_actor = 'playwright';
        try { step.readback = await readExpected(scope,s.expect,()=>check(s)); }
        catch(error) {
          if(!native) throw error;
          check(s);
          step.readback={status:'blocked',reason:'辅助回读不可用'};
        }
        if (step.readback.status !== 'passed' && step.status!=='unknown') step.status = 'failed';
        step.actual_result = [step.actual_result, JSON.stringify(step.readback)].filter(Boolean).join(' · ');
      },baseline?recover:undefined,atAction,inspectSource,native?verifyNative:undefined,
        needsBefore?beforeNative:undefined);
      if (s.operation === 'aiQuery') step.actual_result += ' · Model observation '+JSON.stringify(step.model_observation);
      point = step.status === 'passed' ? (step.takeover?'final':'ordinary') : step.status === 'failed' ? 'failure' : 'blocked';
    } catch (error) {
      if (error.nativeProof) {
        Object.assign(step,error.nativeProof);
        if (s.operation==='read') step.observation_actor=actor;
      }
      if (native && s.permission.effect!=='read' && step.dispatched && !step.write_state &&
          !['accepted','rejected'].includes(step.write_result?.acceptance)) step.write_state='write_outcome_unknown';
      if (!step.dispatched && !step.subactions?.length) {
        // A monitor can be armed before the SDK constructor returns. This
        // is a stop before dispatch, not an unknown or completed write.
        for (const key of ['dispatch_count','dispatch_outcome','action_receipt_ref','write_state']) delete step[key];
      } else if (s.operation!=='goto' && s.permission && s.permission.effect!=='read' && !/^E_(CONSENT_REVOKED|MIDSCENE_MODEL_)/.test(error?.message) &&
                 step.action_actor!=='none' && step.dispatch_outcome==='unconfirmed') {
        step.write_state='write_outcome_unknown';
      }
      if (step.capture_pause) {
        step.reason=step.actual_result=step.capture_pause;
        step.status='blocked';
      } else describeFailure(error);
    }
    if (!permit()) noteStop();
    if (poc) {
      // A later independent window may consult this same boundary as its
      // source. Never let a failed navigation supply that business surface.
      const lostLanding=step.navigation_unverified && step.dispatched && !poc.stopped();
      const landingReason=lostLanding && step.reason;
      try {
        if (lostLanding) poc.deny('SCOPE');
        if (permit()) await poc.inspect(false,permit);
        await poc.clean(step);
      } catch {
        const write=step.write_state==='write_outcome_unknown' || !!(s.observe?.write && step.dispatch_count);
        for (const key of Object.keys(step)) {
          if (!['step_id','action','phase','operation','action_actor','action_tool','action_receipt_ref',
                'dispatch_count','dispatch_outcome','dispatched','expected_result','interval','navigation_unverified'].includes(key)) delete step[key];
        }
        if (write) step.write_state='write_outcome_unknown';
        if (!lostLanding) caseStop=true;
        step.status=point='blocked';
        step.verification_actor='none';
        step.reason=step.actual_result=landingReason || '测试项目或认证边界无法确认，停止采集和后续操作';
      }
    }
    if (linked && !poc?.stopped() && permit()) await linked.after(step);
    if (!permit()) noteStop();
    if (step.interval?.termination==='timeout') point='timeout';
    if (step.write_state==='write_outcome_unknown') {step.status='unknown';point='unknown';}
    if (point==='ordinary' && s.observe?.write) point='final';
    if (point==='ordinary' && ['aiQuery','read'].includes(s.operation)) point='query';
    let scene=await snapshot(point,step.actual_result);
    if (s.reveal && step.status==='passed' && scene?.onsite?.decision!=='pause')
      scene=await snapshot(point,step.actual_result,{moment_ref:'after-scroll',reveal:s.reveal});
    if (baseline) await baseline.dispose().catch(()=>{});

    // A missing auxiliary image alone is harmless. A closed page also
    // invalidates every dependent action on this page, even after a pass.
    if (!denied && scene?.missing_reason && page.isClosed?.()) {
      scene.onsite={...scene.onsite,decision:'pause'};
      step.capture_pause='原业务页关闭，保留已取得的读值并停止本页后续操作';
    }
    if (caseStop && !denied && !step.navigation_unverified && scene?.onsite?.decision==='pause') step.capture_pause ||= '整页待补，保留本例唯一现场';
    if (decision?.attempt) require('./attempt_binding.cjs').recordStep(decision.attempt,step);
    record(step);
    if (step.capture_pause) { stop(step.capture_pause,next,scene); return; }
    if (step.status !== 'passed' && !step.continuation) { stop(step.reason || step.actual_result,next,scene,caseStop); return; }
  }
}

module.exports = {validateSteps,runPageSteps};
