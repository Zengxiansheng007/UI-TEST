/** Capture the live page only at the observation reported by the authorized case. */
const path = require('node:path');
const points = new Set(['pre_submit','receipt','final','timeout','failure','blocked','unknown','query','author','ordinary']);
function caseCapture(row, output, caseMasks = [], shared = path.resolve(__dirname,'../../explore-chrome/scripts')) {
  const {savePage}=require(path.join(shared,'page_evidence.cjs'));
  return async function capture(page, step, moment, missingReason) {
    const { point, object_ref, observation, reason, fullPage = true, maskSelectors = [] } = moment;
    const { preferred = false, support = 'direct', state_ref, moment_ref, final_goal } = moment;
    const qualifiers = Object.fromEntries(Object.entries({state_ref, moment_ref, final_goal})
      .filter(([, value]) => value !== undefined));
    if (!points.has(point) || typeof fullPage !== 'boolean' ||
        typeof preferred !== 'boolean' || !['context','direct'].includes(support) ||
        (final_goal !== undefined && (point !== 'receipt' || support !== 'direct')) ||
        ![object_ref,observation,step.step_id,step.action,...Object.values(qualifiers),...(point === 'author' ? [reason] : [])]
          .every(value => typeof value === 'string' && value.trim()))
      throw new Error('Invalid capture point, identity or observation');
    let entry = row.steps.find(item => item.step_id === step.step_id);
    if (!entry) {
      entry = structuredClone(step);
      row.steps.push(entry);
    } else if (entry.action !== step.action) {
      throw new Error('Conflicting capture step identity');
    }
    const caption = [object_ref, point, observation].join(' · ');
    const image = {stage:'midscene',run_id:row.run_id,case_id:row.case_id,branch_id:row.branch_id,attempt_ref:row.attempt_ref,
      step_id:step.step_id,point,object_ref,observation,caption,role:point === 'ordinary' ? 'ordinary' : 'key',
      full_page:fullPage,preferred,support,...qualifiers};
    if (reason) { image.reason = reason; entry.key_reason = reason; }
    entry.actual_result = observation;
    (entry.images ||= []).push(image);
    const doc=step.readback?.document;
    const expected=moment.document || doc?.after;
    const rebound=step.new_document;
    const approved=!!doc?.after && step.operation==='aiTap' && rebound?.verification_actor==='playwright' &&
      rebound.document?.url===doc?.after?.url && rebound.document?.timeOrigin===doc?.after?.timeOrigin;
    if (doc && step.operation!=='goto' && !approved && (!doc.after || doc.before.timeOrigin!==doc.after.timeOrigin ||
        doc.before.url!==doc.after.url)) missingReason ??= '无法确认原业务文档，未借用其他页面';
    const check=async()=>{
      if (!expected) return;
      const current=await page.evaluate(()=>({url:location.href,timeOrigin:performance.timeOrigin}));
      if (expected.url!==current.url || expected.timeOrigin!==current.timeOrigin) throw Error('page changed');
    };
    return savePage(page,output,image,{check,missingReason,reveal:moment.reveal,masks:[...caseMasks,...maskSelectors]});
  };
}

module.exports = { caseCapture };
