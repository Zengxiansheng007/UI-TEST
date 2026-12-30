/** Capture the live page only at the observation reported by the authorized case. */
const path = require('node:path');
const points = new Set(['pre_submit','receipt','final','timeout','failure','blocked','unknown','query','author','ordinary']);
function caseCapture(row, output, caseMasks = [], shared = path.resolve(__dirname,'../../ui-test/scripts/observer'),hooks={}) {
  const {savePage}=require(path.join(shared,'page_evidence.cjs'));
  return async function capture(page, step, moment, missingReason) {
    const {poc,decision}=hooks;
    // The stage also captures interrupted and unknown results outside the
    // step callback. Recheck those against their own step, never the last URL.
    let stopped=false;
    const permit=moment.permit ?? (decision && (()=>{
      if (stopped) return false;
      try { require('./first_consent.cjs').assertCurrent(decision,step.step_id,'capture');return true; }
      catch { stopped=true; return false; }
    }));
    const authorize=()=>{
      if (permit && !permit()) throw Error('E_CAPTURE_PERMISSION');
    };
    if (step.navigation_unverified) missingReason='导航未返回或未能核实许可、入口与业务面，未采集页面';
    else if (moment.permissionDenied) missingReason='许可失效，未采集页面';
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
    const image = {...(poc && {poc:poc.scope}),stage:'midscene',run_id:row.run_id,case_id:row.case_id,branch_id:row.branch_id,attempt_ref:row.attempt_ref,
      step_id:step.step_id,point,object_ref,observation,caption,role:point === 'ordinary' ? 'ordinary' : 'key',
      full_page:fullPage,preferred,support,...qualifiers};
    if (reason) { image.reason = reason; entry.key_reason = reason; }
    entry.actual_result = observation;
    entry.images ||= [];
    const doc=step.readback?.document;
    const expected=moment.document || doc?.after;
    const rebound=step.new_document;
    const approved=!!doc?.after && step.operation==='aiTap' && rebound?.verification_actor==='playwright' &&
      rebound.document?.url===doc?.after?.url && rebound.document?.timeOrigin===doc?.after?.timeOrigin;
    if (doc && step.operation!=='goto' && !approved && (!doc.after || doc.before.timeOrigin!==doc.after.timeOrigin ||
        doc.before.url!==doc.after.url)) missingReason ??= '无法确认原业务文档，未借用其他页面';
    const masks=poc?[]:[...caseMasks,...maskSelectors];
    const check=async()=>{
      authorize();
      if (poc) {
        await poc.inspect(false,permit);
        authorize();
        await poc.clean({observation,object_ref,readback:step.readback});
      }
      if (!expected) return;
      authorize();
      const current=await page.evaluate(()=>({url:location.href,timeOrigin:performance.timeOrigin}));
      if (expected.url!==current.url || expected.timeOrigin!==current.timeOrigin) throw Error('page changed');
    };
    const {collect}=require(path.join(shared,'onsite.cjs'));
    const protect=moment.originalOnly===true && (moment.protect===true || point==='pre_submit');
    const readFields=async fields=>{
      await check();
      const values={};
      for (const [key,selector] of Object.entries(fields)) {
        authorize();
        const target=page.locator(selector);
        if (await target.count()!==1) throw Error('ambiguous field');
        authorize();
        if (!await target.isVisible()) throw Error('ambiguous field');
        authorize();
        values[key]=await target.innerText({timeout:1500});
      }
      await check();
      authorize();
      if (poc) await poc.clean(values);
      authorize();
      return values;
    };
    const guarded=callback=>callback && ((...args)=>{
      authorize();
      return callback(...args);
    });
    return collect({image,images:entry.images,reviewPage:guarded(hooks.reviewPage),repairPage:guarded(hooks.repairPage),
      readback:{...step.readback,model_observation:step.model_observation},protect,
      rule:step.status==='passed' && !moment.originalOnly && !step.readback?.frame ? moment.revisit:undefined,readFields,
      url:expected?.url,masks,reveal:moment.reveal,
      take:(entry,review)=>savePage(page,output,entry,{authorize,check,missingReason,reveal:moment.reveal,
        originalBusiness:!!poc,review,requireReview:moment.originalOnly || !!entry.repair_of,
        masks})});
  };
}

module.exports = { caseCapture };
