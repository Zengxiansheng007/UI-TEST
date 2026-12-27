'use strict';

// Chrome can verify structured fields and reviewed snapshots. Neither
// producer can bind a Midscene prompt to an observed value.
function checkChromeStep(step) {
  if (step?.result_checks?.some(c=>c && Object.hasOwn(c,'read_hint')))
    throw Error('E_CHROME_PLAN: read_hint is only supported by Midscene');
}

function checkChromePlan(plan) {
  // A single-case consumer still uses the root fields when cases is present.
  for (const item of [plan, ...(plan.cases ?? [])]) {
    for (const step of item.steps ?? []) checkChromeStep(step);
    for (const step of item.original_case?.steps ?? []) checkChromeStep(step);
  }
}

module.exports={checkChromePlan,checkChromeStep};
