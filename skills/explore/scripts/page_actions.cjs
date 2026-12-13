/** Execute the approved plan on the page supplied by the current stage attempt. */
const nonempty = s => typeof s === 'string' && s.trim().length > 0;
const actors = {aiTap:'midscene', aiInput:'midscene', aiQuery:'midscene', click:'playwright', goto:'playwright'};
const phases = new Set(['preparation','test','control']);

function validateSteps(steps) {
  if (!Array.isArray(steps) || !steps.length) throw Error('Missing page steps');
  const ids = new Set();
  for (const s of steps) {
    if (!s || !nonempty(s.step_id) || ids.has(s.step_id) || !nonempty(s.action) ||
        !Object.hasOwn(actors,s.operation) || !nonempty(s.target) || !phases.has(s.phase) ||
        (s.phase === 'test' && actors[s.operation] === 'playwright') ||
        (s.operation === 'aiInput' && typeof s.value !== 'string'))
      throw Error('Invalid action, phase or step identity');
    if (s.operation==='aiQuery' && s.phase==='test')
      throw Error('A model query cannot perform a tested action');
    if (s.interactive && (s.operation!=='aiTap' || s.takeover ||
        ![s.interactive.selector,s.interactive.role,s.interactive.name_prefix].every(nonempty)))
      throw Error('Invalid interactive scope');
    ids.add(s.step_id);
    if (!s.expect && !s.observe?.visible && !s.observe?.response && !s.observe?.control) throw Error('Missing deterministic assertion');
    if (s.expect) {
      const e = s.expect;
      const checks = ['visible','text','value'].filter(k => Object.hasOwn(e,k));
      if (!nonempty(e.selector) || checks.length !== 1 ||
          (checks[0] === 'visible' ? typeof e.visible !== 'boolean' : typeof e[checks[0]] !== 'string'))
        throw Error('Invalid deterministic assertion');
    }
  }
}

async function readExpected(page, expected) {
  const locator = page.locator(expected.selector);
  const count = await locator.count(); // Multiple matches cannot verify a specific target.
  if (count > 1) return {status:'failed',actual:'Ambiguous target ('+count+' matches)'};
  const visible = !!count && await locator.isVisible();
  const key = Object.hasOwn(expected,'visible') ? 'visible' : Object.hasOwn(expected,'value') ? 'value' : 'text';
  if (key !== 'visible' && !visible) return {status:'failed',actual:'Expected target is not visible'};
  const actual = key === 'visible' ? visible : key === 'value' ? await locator.inputValue({timeout:2000}) : await locator.innerText({timeout:2000});
  return {status: actual === expected[key] ? 'passed':'failed',actual,key};
}

async function runPageSteps({page, PlaywrightAgent, steps, record, capture, stop, agentOptions = {}, chooseTarget, midsceneRoot,
    shared = require('node:path').resolve(__dirname,'../../explore-chrome/scripts')}) {
  const {monitorCase,agentSource}=require('./stage_monitor.cjs');
  const observe=monitorCase(page,shared);
  const actor=agentSource(PlaywrightAgent,midsceneRoot);
  let agent;
  for (const [index,s] of steps.entries()) {
    const next = steps[index+1]?.step_id;
    const step = {step_id:s.step_id,action:s.action,phase:s.phase, operation:s.operation, action_actor:'none',
      verification_actor:'none', expected_result:s.expected_result || JSON.stringify(s.expect || s.observe),
      status:'blocked'};
    const {probe} = require('./step_takeover.cjs');
    const baseline = await probe(page,s); // Bind the closed control before Midscene attempts the action.
    let point = 'blocked';
    async function act(target,scope) {
      if (actors[s.operation] === 'midscene') {
        agent ??= new PlaywrightAgent(page, {...agentOptions,screenshotShrinkFactor:1});
        if (typeof agent[s.operation] !== 'function') throw Error('SDK method unavailable');
      }
      step.action_actor = actors[s.operation]==='midscene' ? actor : actors[s.operation]; // Attribute the attempted call, even if the SDK subsequently throws.
      if (s.operation === 'aiTap') await agent.aiTap(target);
      else if (s.operation === 'aiInput') await agent.aiInput(s.target,{value:s.value});
      else if (s.operation === 'aiQuery') {
        step.action_actor = 'none'; step.observation_actor = actor;
        step.model_observation = await agent.aiQuery(s.target);
      } else if (s.operation === 'click') await scope.locator(s.target).click();
      else await page.goto(s.target);
    }
    try {
      await observe(s,step,chooseTarget,act,async scope=>{
        step.verification_actor = 'playwright';
        step.readback = await readExpected(scope,s.expect);
        if (step.readback.status !== 'passed' && step.status!=='unknown') step.status = 'failed';
        step.actual_result = [step.actual_result, JSON.stringify(step.readback)].filter(Boolean).join(' · ');
      });
      if (s.operation === 'aiQuery') step.actual_result += ' · Model observation '+JSON.stringify(step.model_observation);
      point = step.status === 'passed' ? 'ordinary' : step.status === 'failed' ? 'failure' : 'blocked';
    } catch (error) {
      // Keep errors local and bounded; SDK exceptions can include full prompts and request data.
      const message = typeof error?.message === 'string' ? error.message.slice(0,2048) : '';
      const category = error?.name === 'TimeoutError' || /timed?\s*out|timeout/i.test(message) ? 'timeout' :
        /page changed|E_CHROME_FRAME_IDENTITY/i.test(message) ? 'page changed' :
        /native dialog/i.test(message) ? 'native dialog' :
        /Write precondition revoked/i.test(message) ? 'write precondition revoked' :
        /strict mode violation|ambiguous|multiple (?:matching |matched )?(?:elements|targets|matches)/i.test(message) ? 'ambiguous target' :
        /not found|no (?:matching )?(?:element|target)|cannot (?:locate|find)/i.test(message) ? 'missing target' :
        /SDK method unavailable/i.test(message) ? 'SDK method unavailable' :
        /target closed|page.*closed|context.*closed/i.test(message) ? 'page closed' : 'unclassified failure';
      point = category === 'timeout' ? 'timeout':'blocked';
      step.reason = s.operation+' '+(step.verification_actor === 'playwright' ? 'readback' : 'execution')+' · '+category; // Only allowlisted diagnostics leave the SDK boundary.
      step.actual_result = step.reason;
      step.status = 'blocked';
    }
    if (step.interval?.termination==='timeout') point='timeout';
    if (step.write_state==='write_outcome_unknown') {step.status='unknown';point='unknown';}
    let scene = await capture(page,step,{point,object_ref:s.step_id,observation:step.actual_result});
    if (step.status !== 'passed' && step.action_actor === actor && !step.native_dialog && s.takeover) {
      step.first_attempt = {action_actor:step.action_actor,status:step.status,actual_result:step.actual_result,
        reason:step.reason || step.actual_result,point}; // The preceding capture remains on this step.
      step.takeover = {action_actor:'none',status:'denied'};
      if (point !== 'timeout' && baseline && await probe(page,s,baseline)) {
        step.takeover = {action_actor:'playwright',operation:s.takeover.kind,selector:s.takeover.selector,
          basis:'Step permission, low risk, same identified control and panel still closed',status:'attempted'};
        if (await probe(page,s,baseline,true)) {
          step.verification_actor = 'playwright';
          try { step.readback = await readExpected(page,s.expect); }
          catch { step.readback = {status:'blocked',actual:'Final read unavailable'}; }
          step.status = step.readback.status;
          step.takeover.status = step.status;
          step.action_actor='playwright';
          step.actual_result = JSON.stringify(step.readback);
          if (step.status === 'passed') delete step.reason;
          else step.reason = 'Takeover final read did not confirm the expected state';
          scene = await capture(page,step,{point:step.status === 'passed'?'final':'failure',object_ref:s.step_id,
            observation:step.actual_result});
        } else {
          step.reason = 'Activation unconfirmed; no retry';
          step.takeover.status = 'unknown'; step.status = 'blocked';
          step.actual_result = step.reason;
          scene = await capture(page,step,{point:'blocked',object_ref:s.step_id,observation:step.reason}); // Preserve the post-activation viewport or its missing reason.
        }
      }
    }
    if (baseline) await baseline.dispose().catch(()=>{});

    record(step);
    if (step.status !== 'passed') { stop(step.reason || step.actual_result,next,scene); return; }
  }
}

module.exports = {validateSteps,runPageSteps};
