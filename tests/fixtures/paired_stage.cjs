'use strict';
// A controlled page and agent, no SDK, network or browser.
const {EventEmitter} = require('node:events');
const {readFileSync, writeFileSync} = require('node:fs');
const {runExplorationStage} = require('../../skills/explore/scripts/exploration_stage.cjs');
const {png, dimensions, reviewPage} = require('../../skills/explore-chrome/tests/page_sample.cjs');

async function compare(outputRoot) {
  const page = new EventEmitter();
  const calls = [];
  const effects = ['clean', 'flash', 'gap'];
  const identity = {url: 'https://sample.invalid/', timeOrigin: 7};
  let events;
  const button = {
    count: async () => 1, isVisible: async () => true, innerText: async () => 'T-02 completed',
    ariaSnapshot: async () => '- button "Check T-02"', getByRole: () => button,
    nth: () => button, and: () => button, or: () => button,
  };
  Object.assign(page, {
    context: () => ({}), mainFrame: () => page, frames: () => [page],
    locator: () => button, getByRole: () => button, url: () => identity.url,
    screenshot: async () => png,
    evaluate: async fn => String(fn).includes('document.scrollingElement') ? dimensions : identity,
    evaluateHandle: async () => {
      if (effects[Math.floor(calls.length / 2)] === 'gap') throw Error('no observation');
      events = [];
      let resolve;
      const end = new Promise(finish => { resolve = finish; });
      const observer = {started_ms: 1, baseline: [], mark: () => 2, read: () => end,
        stop() {
          resolve({closed: true, events});
          events = undefined;
          return {ended_ms: 350, limits: []};
        }};
      return {evaluate: async (fn, arg) => fn(observer, arg), dispose: async () => {}};
    },
  });
  class Adapter {
    async aiTap(target) {
      const effect = effects[Math.floor(calls.length / 2)];
      calls.push({target, effect, observed: !!events, technical: page.listenerCount('pageerror')});
      if (effect === 'flash') {
        const event = {node: 1, source: null, channel: 0};
        events?.push({...event, text: 'flash', visible: true, at_ms: 5, change: 'added'},
                     {...event, text: '', visible: false, at_ms: 305, change: 'removed'});
      }
    }
  }
  const cases = effects.flatMap(effect => ['standard', 'interactive'].map(mode => ({
    id: effect + '-' + mode, usesStagePage: true,
    steps: [{step_id: 'check', action: 'Inspect T-02', phase: 'test', operation: 'aiTap',
      target: 'Check T-02', expected_result: '全程无报错',
      observe: {visible: {selector: '#result', text: 'T-02 completed', timeoutMs: 500}},
      feedback: {channels: [{kind: 'toast', selector: '.toast', severity: 'error'}]},
      ...(mode === 'interactive' && {interactive: {selector: '#task', role: 'button', name_prefix: 'Check '}})}],
  })));
  let choices = 0;
  const delivery = await runExplorationStage({
    page, cases, outputRoot, runId: 'compare', reviewPage, PlaywrightAgent: Adapter,
    chooseTarget({candidates}) {
      choices++;
      return {uid: candidates[0].uid, basis: 'Current T-02'};
    },
  });
  const actual = JSON.parse(readFileSync(delivery.observations));
  writeFileSync(process.argv[3], JSON.stringify({calls, choices, listeners: page.eventNames(), actual, report: delivery.report_html}));
}

compare(process.argv[2]).catch(error => {console.error(error); process.exitCode = 1;});
