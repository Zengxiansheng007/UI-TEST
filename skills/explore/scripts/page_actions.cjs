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
    ids.add(s.step_id);
    if (!s.expect && !s.observe?.visible && !s.observe?.response) throw Error('Missing deterministic assertion');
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

async function runPageSteps({page, PlaywrightAgent, steps, record, capture, stop, agentOptions = {}}) {
  let agent;
  for (const [index,s] of steps.entries()) {
    const next = steps[index+1]?.step_id;
    const step = {step_id:s.step_id,action:s.action,phase:s.phase, operation:s.operation, action_actor:'none',
      verification_actor:'none', expected_result:s.expected_result || JSON.stringify(s.expect || s.observe),
      status:'blocked'};
    let point = 'blocked';
    async function act() {
      if (actors[s.operation] === 'midscene') {
        agent ??= new PlaywrightAgent(page, {...agentOptions,screenshotShrinkFactor:1});
        if (typeof agent[s.operation] !== 'function') throw Error('SDK method unavailable');
      }
      step.action_actor = actors[s.operation]; // Attribute the attempted call, even if the SDK subsequently throws.
      if (s.operation === 'aiTap') await agent.aiTap(s.target);
      else if (s.operation === 'aiInput') await agent.aiInput(s.target,{value:s.value});
      else if (s.operation === 'aiQuery') {
        step.action_actor = 'none'; step.observation_actor = 'midscene';
        step.model_observation = await agent.aiQuery(s.target);
      } else if (s.operation === 'click') await page.locator(s.target).click();
      else await page.goto(s.target);
    }
    try {
      if (s.observe) {
        const {observeStep} = require('./step_observation.cjs'); // Listen before the single authorized action.
        Object.assign(step,await observeStep(page,s.observe,act));
      } else { await act(); step.status = 'passed'; }
      if (s.expect) {
        step.verification_actor = 'playwright';
        step.readback = await readExpected(page,s.expect);
        if (step.readback.status !== 'passed') step.status = 'failed';
        step.actual_result = [step.actual_result, JSON.stringify(step.readback)].filter(Boolean).join(' · ');
      }
      if (s.operation === 'aiQuery') step.actual_result += ' · Model observation '+JSON.stringify(step.model_observation);
      point = step.status === 'passed' ? 'ordinary' : step.status === 'failed' ? 'failure' : 'blocked';
    } catch (error) {
      // Keep errors local and bounded; SDK exceptions can include full prompts and request data.
      point = error.name === 'TimeoutError' || /timed?\s*out|timeout/i.test(error.message) ? 'timeout':'blocked';
      step.reason = s.operation+' '+point+' ('+String(error.name || 'Error').replace(/[^a-z0-9_]/gi,'').slice(0,40)+')';
      step.actual_result = step.reason;
      step.status = 'blocked';
    }
    const scene = await capture(page,step,{point,object_ref:s.step_id,observation:step.actual_result});
    record(step);
    if (step.status !== 'passed') { stop(step.reason || step.actual_result,next,scene); return; }
  }
}

module.exports = {validateSteps,runPageSteps};
