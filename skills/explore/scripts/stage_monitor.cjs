'use strict';
// The selected suite owns both observers. Midscene only supplies the actual action.
const {join,resolve}=require('node:path');
const {createRequire}=require('node:module');
const {randomUUID}=require('node:crypto');
const {isDeepStrictEqual:equal}=require('node:util');
const {observeStep}=require('./step_observation.cjs');

function agentSource(Agent,root) {
  if (!Agent) return 'none';
  const entry='@midscene/web/playwright';
  // Compare against an already loaded export, never import another model or use a caller's label.
  try {
    const loader=root?createRequire(resolve(root,'package.json')):require.main?.require
      ?createRequire(require.main.filename):require;
    const loaded=require.cache[loader.resolve(entry)];
    if (loaded?.loaded && loaded.exports.PlaywrightAgent===Agent) return 'midscene';
  } catch { /* Custom adapters and alternate loaders cannot attest the SDK. */ }
  return 'midscene-substitute';
}

async function choose(scope,step,binding,frame,chooseTarget,allowMissing=false) {
  const {selector,role,name_prefix}=step.interactive;
  const area=scope.locator(selector);
  const fail=()=>{throw Error('ambiguous target');};
  const count=await area.count();
  if (count>1) fail();
  if (!count || !await area.isVisible()) {
    if (allowMissing) return null;
    fail();
  }
  const controls=area.and(scope.getByRole(role)).or(area.getByRole(role));
  const candidates=[];
  for (let i=0,n=await controls.count();i<n;i++) {
    const item=controls.nth(i);
    if (!await item.isVisible()) continue;
    const line=(await item.ariaSnapshot({timeout:1500})).split('\n')[0];
    const match=/^\s*- ([\w-]+) "((?:[^"\\]|\\.)*)"/.exec(line);
    const name=match?.[2].replace(/\\(["\\])/g,'$1');
    if (match?.[1]===role && name.startsWith(name_prefix)) candidates.push({name,role,uid:randomUUID()});
  }
  if (!candidates.length && allowMissing) return null;
  if (!candidates.length || typeof chooseTarget!=='function') fail();
  const result=await chooseTarget(structuredClone({step,binding,frame:frame??null,candidates}));
  const selected=candidates.find(item=>item.uid===result?.uid);
  if (!selected || typeof result.basis!=='string' || !result.basis.trim() ||
      candidates.filter(c=>c.name===selected.name).length!==1) fail();
  const exact={name:selected.name,exact:true};
  const current=area.and(scope.getByRole(role,exact)).or(area.getByRole(role,exact));
  if (await area.count()!==1 || !await area.isVisible() || await current.count()!==1 ||
      !await current.isVisible() || await scope.getByRole(role,exact).count()!==1) fail();
  return {...selected,basis:result.basis,actor:'interactive'};
}

function monitorCase(page,shared,linked,poc,checkCurrent,checkLanding) {
  const {documentIdentity,childDocument}=require(join(shared,'chrome_page.cjs'));
  const {watchFeedback}=require(join(shared,'feedback.cjs'));
  const {beginSignals}=require(join(shared,'technical.cjs'));
  const {assessWrite,validWrite}=require(join(shared,'write_result.cjs'));
  const {watchDialogs}=require(join(shared,'native_dialog.cjs'));
  const pendingWrites=linked?.pendingWrites??new Map();
  let binding=linked?.binding,prior,revoked;
  return async function observe(s,step,chooseTarget,act,read,recover,atAction,inspectSource=poc?.inspect,nativeRead,beforeNative) {
    const verify=s.observe??{};
    if (verify.write && (s.operation!=='aiTap' || !validWrite({action:'click',verify,
        target:{role:s.interactive?.role??'button',strategy:'snapshot'}}))) throw Error('Invalid write plan');
    if (revoked) throw Error('Write precondition revoked');
    const protectedNavigation=step.navigation_unverified===true;
    let permissionError,aborted=false;
    function authorize() {
      if (permissionError) throw permissionError;
      try {
        if (protectedNavigation && !step.navigation_unverified) checkLanding(s);
        else checkCurrent?.(s);
      } catch (error) {
        permissionError=error;
        throw error;
      }
    }
    function identity() {
      authorize();
      return documentIdentity(page);
    }
    const document=page.evaluate?await identity():null;
    if (nativeRead && !document) throw Error('page changed');
    if (prior && !equal(document,prior)) throw Error('page changed');
    if (document && (!Number.isFinite(document.timeOrigin) || typeof document.url!=='string')) throw Error('page changed');
    if (document) binding??={...document,page_ref:randomUUID()};
    const {scope,frame}=verify.frame?await childDocument(page,verify.frame):{scope:page};
    let activeDocument=document;
    const check=async()=>{
      authorize();
      if (poc) await inspectSource();
      if (frame && (await childDocument(page,frame)).scope!==scope ||
          activeDocument && !equal(activeDocument,await identity())) throw Error('page changed');
    };
    if (s.interactive) {
      // Only refresh candidate discovery. The callback and tool have not run yet.
      const relocate=!!nativeRead && s.operation==='aiTap' && s.permission?.effect==='read' &&
        s.permission.recovery==='relocate-once' && !verify.write && !s.confirmation && !linked;
      step.choice=await choose(scope,s,binding,frame,chooseTarget,relocate);
      if (!step.choice) {
        step.relocation={reason:'no visible candidate',dispatched_before:false};
        await check();
        step.choice=await choose(scope,s,binding,frame,chooseTarget);
      }
      step.decision_reason=step.choice.basis;
      await check();
    }
    const plan={...s,verify};
    step.action_target=step.choice?.name??s.target;
    let monitor,finish,dialogs,markDispatched,immediate,termination='cancelled';
    const started_at=new Date().toISOString();
    async function dispatch(activate) {
      await check();
      if (linked) await linked.guard(step,document);
      const tool=activate?s.takeover.kind:s.operation;
      if (document) {
        // Keep a single observer pair alive through the first read, evidence
        // capture and authorized disclosure. Never stitch disjoint intervals.
        if (!activate) {
          if (page.context?.().newCDPSession) dialogs=await watchDialogs(page,binding,plan);
          monitor=await watchFeedback(scope,binding,document,frame,plan,page,!!poc,protectedNavigation,
            checkCurrent?authorize:undefined);
        }
        if (dialogs?.record) throw Error('native dialog');
        await monitor.mark(tool);
        dialogs?.mark(tool,activate?2:1);
        finish??=beginSignals(page,scope,verify,pendingWrites,document);
      }
      checkCurrent?.(s);
      markDispatched?.();
      step.action_tool=tool;
      if (s.operation==='read') return; // Still observe both channels through the independent read.
      step.action_receipt_ref=randomUUID();
      step.dispatch_count=activate?2:1;
      step.dispatch_outcome='unconfirmed';
      if (activate) step.action_actor='playwright';
      if (step.business_target?.identity) {
        step.action_target=[linked.active.target.scope,...step.business_target.identity,step.business_target.name].join(' · ');
      }
      const invoke=async()=>{
        const action=async target=>{
          const event={operation:s.operation,tool,action_tool:tool,parent_step_id:s.step_id,
            sequence:step.subactions.length+1,action_receipt_ref:step.action_receipt_ref,
            target,dispatch_outcome:'unconfirmed',started_at:new Date().toISOString()};
          step.subactions.push(event);
          try {
            await act(target,scope,check);
            event.dispatch_outcome='returned';
          } finally {
            event.actor=event.action_actor=step.action_actor;
            event.dispatched=event.actor!=='none';
            event.ended_at=new Date().toISOString();
          }
        };
        step.subactions=[];
        await action(step.action_target);
        await check();
        // The confirmation dialog is the final pre-submit scene of this write.
        await atAction?.('before',document);
        await check();
        await linked.guard(step,document,true);
        if (dialogs?.record) throw Error('native dialog');
        await monitor.mark(tool);
        dialogs?.mark(tool,2);
        checkCurrent?.(s);
        step.action_receipt_ref=randomUUID();
        step.dispatch_count=2;
        await action(s.confirmation.name);
      };
      const work=activate?activate():linked && s.confirmation?invoke():act(step.action_target,scope,check);
      const result=dialogs?await Promise.race([work,dialogs.interrupted.then(()=>{throw Error('native dialog');})]):await work;
      if (protectedNavigation) {
        // Only the winning, verified action may open the observer. A late
        // goto completion behind a native prompt cannot change the stop.
        if (dialogs?.record) throw Error('native dialog');
        delete step.navigation_unverified;
        await monitor?.resume();
        authorize();
      }
      if (!activate || result) step.dispatch_outcome='returned';
      if (linked && s.rebind_to) activeDocument=await linked.rebind(step,s.rebind_to);
      if (s.operation!=='goto') await check();
      if (verify.write && !activate) immediate=atAction?.('returned',document);
      return result;
    }
    try {
      // Resolve mandatory old values before arming a write or any confirmation subaction.
      if (beforeNative) {
        await beforeNative(check);
        await check();
      }
      if (verify.write && !s.confirmation || s.capture_viewport===true) {
        await atAction?.('before',document);
        await check();
      }
      if (s.observe) {
        const observed=await observeStep(page,verify,dispatch,{scope,authorize:checkCurrent?authorize:undefined,onArmed:mark=>{markDispatched=mark;},
          onPending:(req,request_index,started)=>{
            if (document && verify.write) pendingWrites.set(req,{source_step_id:s.step_id,request_index,started,
              ...(linked && {source_ref:{...linked.linkedOwner,action_receipt_ref:step.action_receipt_ref}}),
              document,object:verify.response.object});
          }});
        Object.assign(step,verify.write?assessWrite(verify,observed):observed);
        if (step.status==='unknown') step.write_state='write_outcome_unknown';
        if (s.expect) await read(scope);
      } else {
        let failure;
        try {
          await dispatch();
          step.status='passed';
          if (s.expect) await read(scope);
        } catch (error) {
          if (!recover || dialogs?.record) throw error;
          failure=error;
        }
        if (recover && (failure || step.status!=='passed')) {
          await check();
          const handled=await recover(failure,dispatch);
          if (!handled && failure) throw failure;
        }
      }
      if (s.operation!=='goto') await check();
      if (nativeRead) {
        if (s.operation==='goto') activeDocument=await identity();
        await check();
        await nativeRead(check);
        await check();
      }
      prior=document?await identity():null;
      const timedOut=['visible','control'].some(key=>{
        const r=step[key==='visible'?'page_result':'control_result'];
        return verify[key] && r?.status==='failed' &&
          (r.cause==='timeout'||step.timing?.ui_checked_ms>=(verify[key].timeoutMs??3000));
      });
      termination=timedOut?'timeout':'complete';
    } catch (err) {
      aborted=true;
      if (/timeout|timed out/i.test(err.message)) termination='timeout';
      if (verify.write && step.dispatch_count) step.write_state='write_outcome_unknown';
      throw err;
    } finally {
      await immediate;
      if (finish) {
        step.technical=finish();
        if (step.technical.late_responses?.some(e=>e.accepted===false)) revoked=true;
      }
      if (dialogs?.record) step.native_dialog=dialogs.record;
      await dialogs?.close();
      // Cleanup is unconditional. A failed grant disables the last scan
      // and identity read, including a rejection from the background drain.
      try { authorize(); } catch { /* rethrow after releasing the handle */ }
      if (monitor) {
        step.feedback=dialogs?.record?monitor.interrupt(dialogs.completed):
          await monitor.close(!permissionError && !step.navigation_unverified);
      }
      if (permissionError) {
        if (protectedNavigation) step.navigation_unverified=true;
        termination='cancelled';
      }
      if (monitor) {
        if (protectedNavigation) step.feedback.coverage.gap??='导航核验期间未读取网页提示，不能证明全程无错';
        step.feedback.coverage.termination=termination;
        if (termination!=='complete' && step.technical) step.technical_termination=termination;
      }
      step.interval={started_at,ended_at:new Date().toISOString(),termination};
      if (document) {
        let after=null;
        if (!dialogs?.record && !permissionError && !step.navigation_unverified) {
          try { after=await identity(); } catch { /* unavailable or no longer permitted */ }
        }
        step.readback={...step.readback,binding,document:{before:document,after},...(frame&&{frame}),
          ...(['playwright','midscene'].includes(step.verification_actor) && {verification_actor:step.verification_actor,status:step.status})};
        if (step.first_attempt) {
          Object.assign(step.first_attempt.readback,{binding,document:{before:document}});
        }
        if (step.takeover && step.dispatch_count===2) step.takeover.readback=step.readback;
        if (!equal(document,after) && step.feedback) {
          if (step.technical) step.technical_termination='document';
          const cov=step.feedback.coverage;
          cov.limits=[...new Set([...(cov.limits??[]),'document'])];
        }
      }
      // Preserve the original failure (including an unconfirmed write)
      // when revocation is first detected during cleanup.
      if (permissionError && !aborted) throw permissionError;
    }
  };
}
module.exports={agentSource,monitorCase};
