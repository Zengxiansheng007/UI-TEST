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

async function choose(scope,step,binding,frame,chooseTarget) {
  const {selector,role,name_prefix}=step.interactive;
  const area=scope.locator(selector);
  const fail=()=>{throw Error('ambiguous target');};
  if (await area.count()!==1 || !await area.isVisible()) fail();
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

function monitorCase(page,shared) {
  const {documentIdentity,childDocument}=require(join(shared,'chrome_page.cjs'));
  const {watchFeedback}=require(join(shared,'feedback.cjs'));
  const {beginSignals}=require(join(shared,'technical.cjs'));
  const {assessWrite,validWrite}=require(join(shared,'write_result.cjs'));
  const {watchDialogs}=require(join(shared,'native_dialog.cjs'));
  const pendingWrites=new Map();
  let binding,prior,revoked;
  return async function observe(s,step,chooseTarget,act,read) {
    const verify=s.observe??{};
    if (verify.write && (s.operation!=='aiTap' || !validWrite({action:'click',verify,
        target:{role:s.interactive?.role??'button',strategy:'snapshot'}}))) throw Error('Invalid write plan');
    if (revoked) throw Error('Write precondition revoked');
    const document=page.evaluate?await documentIdentity(page):null;
    if (prior && !equal(document,prior)) throw Error('page changed');
    if (document && (!Number.isFinite(document.timeOrigin) || typeof document.url!=='string')) throw Error('page changed');
    if (document) binding??={...document,page_ref:randomUUID()};
    const {scope,frame}=verify.frame?await childDocument(page,verify.frame):{scope:page};
    const check=async()=>{
      if (frame && (await childDocument(page,frame)).scope!==scope ||
          document && !equal(document,await documentIdentity(page))) throw Error('page changed');
    };
    if (s.interactive) {
      step.choice=await choose(scope,s,binding,frame,chooseTarget);
      step.decision_reason=step.choice.basis;
      await check();
    }
    const plan={...s,verify};
    step.action_target=step.choice?.name??s.target;
    let monitor,finish,dialogs,markDispatched,termination='cancelled';
    const started_at=new Date().toISOString();
    async function dispatch() {
      await check();
      if (document) {
        if (page.context?.().newCDPSession) dialogs=await watchDialogs(page,binding,plan);
        monitor=await watchFeedback(scope,binding,document,frame,plan,page);
        await monitor.mark(s.operation);
        dialogs?.mark(s.operation,1);
        finish=beginSignals(page,scope,verify,pendingWrites,document);
      }
      markDispatched?.();
      step.action_tool=s.operation;
      step.action_receipt_ref=randomUUID();
      step.dispatch_count=1;
      const work=act(step.choice?.name??s.target,scope);
      if (dialogs) await Promise.race([work,dialogs.interrupted.then(()=>{throw Error('native dialog');})]);
      else await work;
      step.dispatch_outcome='returned';
      if (s.operation!=='goto') await check();
    }
    try {
      if (s.observe) {
        const observed=await observeStep(page,verify,dispatch,{scope,onArmed:mark=>{markDispatched=mark;},
          onPending:(req,request_index,started)=>{
            if (document && verify.write) pendingWrites.set(req,{source_step_id:s.step_id,request_index,started,
              document,object:verify.response.object});
          }});
        Object.assign(step,verify.write?assessWrite(verify,observed):observed);
        if (step.status==='unknown') step.write_state='write_outcome_unknown';
      } else { await dispatch();step.status='passed'; }
      if (s.expect) await read(scope);
      if (s.operation!=='goto') await check();
      prior=document?await documentIdentity(page):null;
      const timedOut=['visible','control'].some(key=>{
        const r=step[key==='visible'?'page_result':'control_result'];
        return verify[key] && r?.status==='failed' &&
          (r.cause==='timeout'||step.timing?.ui_checked_ms>=(verify[key].timeoutMs??3000));
      });
      termination=timedOut?'timeout':'complete';
    } catch (err) {
      if (step.dispatch_count && !step.dispatch_outcome) step.dispatch_outcome='unconfirmed';
      if (/timeout|timed out/i.test(err.message)) termination='timeout';
      if (verify.write && step.dispatch_count) step.write_state='write_outcome_unknown';
      throw err;
    } finally {
      if (finish) {
        step.technical=finish();
        if (step.technical.late_responses?.some(e=>e.accepted===false)) revoked=true;
      }
      if (dialogs?.record) step.native_dialog=dialogs.record;
      await dialogs?.close();
      if (monitor) {
        step.feedback=dialogs?.record?monitor.interrupt(dialogs.completed):await monitor.close();
        step.feedback.coverage.termination=termination;
        if (termination!=='complete' && step.technical) step.technical_termination=termination;
      }
      step.interval={started_at,ended_at:new Date().toISOString(),termination};
      if (document) {
        const after=dialogs?.record?null:await documentIdentity(page).catch(()=>null);
        step.readback={...step.readback,binding,document:{before:document,after},...(frame&&{frame}),
          ...(step.verification_actor==='playwright' && {verification_actor:'playwright',status:step.status})};
        if (!equal(document,after) && step.feedback) {
          if (step.technical) step.technical_termination='document';
          const cov=step.feedback.coverage;
          cov.limits=[...new Set([...(cov.limits??[]),'document'])];
        }
      }
    }
  };
}
module.exports={agentSource,monitorCase};
