const {resolve} = require('node:path');
const {writeFile} = require('node:fs/promises');

function findTargets(snapshot, target) {
  const matches = [];
  for (const line of snapshot.split('\n')) {
    const match = /^\s*uid=(\S+) ([\w-]+) "((?:[^"\\]|\\.)*)"(?:\s|$)/.exec(line);
    if (match?.[2] === target.role && match[3].replace(/\\(["\\])/g,'$1') === target.name) {
      matches.push({uid:match[1],snapshot_excerpt:match[0].trim()});
    }
  }
  return matches;
}

async function runChromeStep({bound,step,call,tools,output,caseIndex,locateViewport}) {
  const {pageId} = bound.binding;
  if (!/^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$/.test(step.step_id)) throw new Error('E_CHROME_PLAN_STEP');
  if (caseIndex !== undefined && (!Number.isSafeInteger(caseIndex) || caseIndex < 1))
    throw new Error('E_CHROME_PLAN_CASES');
  const row = {step_id:step.step_id};
  const capabilities = new Map(tools.map(tool => typeof tool === 'string' ? [tool,{}] : [tool.name,tool]));
  const visible = step.target.strategy === 'viewport';
  const action = visible ? 'click_at' : {read:'take_snapshot',fill:'fill',click:'click'}[step.action];
  const needs = visible ? [action,'take_screenshot'] : ['take_snapshot',action];
  let armed;
  let viewport;

  function missingImageReason(error) {
    return error.code ? `当前视口原图不可用（${error.code}）` :
      error.message === 'E_CHROME_PAGE_CHANGED' ? '原业务标签页或授权页面已无法确认' :
      step.capture_viewport !== true ? '本步视口原图未获授权' :
      !capabilities.has('take_screenshot') ? '宿主未提供 take_screenshot' : '宿主未保存可读取的原始视口图';
  }

  async function capture(point, {afterAction = false} = {}) {
    if (!output || step.capture_viewport !== true) throw new Error('viewport authorization or output missing');
    if (!capabilities.has('take_screenshot')) throw new Error('take_screenshot unavailable');
    await bound.assertCurrent({afterAction});
    const prefix = caseIndex === undefined ? '' : `case-${caseIndex}-`;
    const image = `${prefix}${step.step_id}-${point}.png`;
    const filePath = resolve(output,image);
    const result = await call('take_screenshot',{pageId,format:'png',fullPage:false});
    await bound.assertCurrent();
    const png = result?.image;
    if (!result?.ref || result.error || !Buffer.isBuffer(png)) throw new Error('take_screenshot not confirmed');
    if (png.length < 24 || png.subarray(0,8).toString('hex') !== '89504e470d0a1a0a' || png.toString('ascii',12,16) !== 'IHDR') {
      throw new Error('original viewport not saved as PNG');
    }
    await writeFile(filePath,png,{flag:'wx'});
    return {image,filePath,receipt:result.ref,width:png.readUInt32BE(16),height:png.readUInt32BE(20)};
  }

  async function stop(status,reason,captureOptions) {
    await armed?.cancel();
    Object.assign(row,{status,reason});
    try {
      const evidence = await capture('failure',captureOptions);
      row.image = evidence.image;
      row.image_receipt_ref = evidence.receipt;
    } catch (error) {
      row.image_missing_reason = missingImageReason(error);
    }
    return row;
  }

  const missing = needs.find(tool => !capabilities.has(tool));
  if (missing) {
    row.missing_capability = missing;
    return stop('blocked',`宿主未提供 ${missing}`);
  }
  const args = {pageId};
  try {
    if (step.verify.visible?.before_text !== undefined) row.before_readback = await bound.assertBefore(step.verify.visible);
    if (visible) {
      if (step.action !== 'click' || typeof locateViewport !== 'function' || !row.before_readback) {
        return stop('blocked','无已确认的视觉目标定位');
      }
      viewport = await bound.viewport();
      const source = await capture('before');
      if (viewport.scale !== 1 || !Number.isFinite(viewport.dpr) || viewport.dpr <= 0 ||
          Math.abs(source.width - viewport.width * viewport.dpr) > 1 ||
          Math.abs(source.height - viewport.height * viewport.dpr) > 1) {
        return stop('blocked','原图尺寸与 CSS 视口坐标无法可靠对应');
      }
      const point = await locateViewport({filePath:source.filePath,width:source.width,height:source.height});
      if (!Number.isFinite(point?.x) || !Number.isFinite(point?.y) ||
          point.x < 0 || point.y < 0 || point.x >= source.width || point.y >= source.height) {
        return stop('blocked','视口原图内没有可确认的点击坐标');
      }
      const [x,y] = [point.x / viewport.dpr,point.y / viewport.dpr];
      Object.assign(args,{x,y});
      row.locator = {strategy:'viewport',pageId,x,y,image_x:point.x,image_y:point.y,device_pixel_ratio:viewport.dpr,
        viewport_image:source.image,viewport_receipt_ref:source.receipt};
    } else {
      if (step.action === 'read') armed = await bound.begin(step.verify,{allowNavigation:false});
      await bound.assertCurrent();
      const candidates = [];
      if (!await bound.assertTarget(step.target,candidates)) {
        row.candidates = candidates;
        return stop('blocked','确认范围内没有唯一的可见业务目标');
      }
      const scoped = capabilities.get('take_snapshot').inputSchema?.properties?.selector;
      const snapshot = await call('take_snapshot',{pageId,...(scoped && {selector:step.target.selector})});
      if (snapshot?.error || !snapshot?.ref || typeof snapshot.text !== 'string') {
        return stop('blocked','当前控件快照不可用');
      }
      if (step.action === 'read') {
        row.action_tool = action;
        row.action_receipt_ref = snapshot.ref;
      }
      const matches = findTargets(snapshot.text,step.target);
      if (matches.length !== 1) {
        row.candidates = matches.map(item => item.snapshot_excerpt);
        row.candidate_receipt_ref = snapshot.ref;
        return stop(step.action === 'read' ? 'failed' : 'blocked','当前快照没有唯一的业务目标');
      }
      const [selected] = matches;
      row.locator = {strategy:'snapshot',pageId,selector:step.target.selector,...selected,snapshot_receipt_ref:snapshot.ref};
      args.uid = selected.uid;
      if (step.action === 'fill') args.value = step.value;
    }
    armed ??= await bound.begin(step.verify);
    await bound.assertCurrent();
    if (viewport && JSON.stringify(viewport) !== JSON.stringify(await bound.viewport())) {
      return stop('blocked','视口在定位后变化，原图坐标已失效');
    }
  } catch {
    return stop('blocked','执行前无法确认当前目标、视口或核验订阅');
  }

  if (step.action !== 'read') {
    row.action_tool = action;
    try {
      const result = await call(action,args);
      if (result?.ref) row.action_receipt_ref = result.ref;
      if (result?.outcome === 'not-dispatched' && result.ref) {
        row.dispatch_outcome = 'not-dispatched';
        return stop('blocked','宿主确认操作未发生');
      }
      if (result?.error || !result?.ref) return stop('unknown','未确认 MCP 动作的业务结果',{afterAction:true});
    } catch {
      return stop('unknown','MCP 动作已发起，结果未知',{afterAction:true});
    }
  }
  try {
    row.readback = await armed.finish();
  } catch (error) {
    const reason = error?.message === 'E_CHROME_PAGE_CHANGED' ? '独立回读时原业务标签页或授权页面已变化' :
      '原业务标签页的独立回读未完成';
    return stop(step.action === 'read' ? 'blocked' : 'unknown',reason);
  }
  if (row.readback.status !== 'passed') return stop(row.readback.status,row.readback.actual_result);
  row.status = 'passed';
  if (step.capture_viewport === true) {
    try {
      const evidence = await capture('after');
      row.image = evidence.image;
      row.image_receipt_ref = evidence.receipt;
    } catch (error) {
      row.image_missing_reason = missingImageReason(error);
    }
  }
  return row;
}

// Only approved, snapshot-only reads can continue past a display mismatch.
async function runChromeCase({plan,bound,...adapter}) {
  const {case_id,branch_id,attempt_ref,read_guard:guard,steps,stopped_before} = plan;
  if (!guard?.selector?.trim() || !guard.text?.trim() || !steps.length ||
      plan.target_url !== bound.binding.url ||
      (stopped_before != null && !steps.some(s=>s.step_id===stopped_before)) ||
      new Set(steps.map(s=>s.step_id)).size !== steps.length ||
      steps.some(s=>s.action!=='read' || s.target?.strategy!=='snapshot' ||
        !s.verify?.visible || Object.keys(s.verify).length!==1 ||
        s.verify.visible.before_text!==undefined)) throw new Error('E_CHROME_READ_PLAN');
  const receipt = {case_id,branch_id,attempt_ref,binding:bound.binding,steps:[]};
  const checkObject = () => bound.assertBefore({selector:guard.selector,before_text:guard.text});
  for (const step of steps) {
    if (step.step_id===stopped_before) {
      if (!receipt.steps.length) delete receipt.binding;
      receipt.reason = '到达批准停点，未执行 '+step.step_id;
      break;
    }
    let before;
    try {
      before = await checkObject();
    } catch (error) {
      receipt.reason = '步骤前无法确认同页对象或必要前提，未执行 '+step.step_id;
      if (!receipt.steps.length) {
        const actual = error?.actual ?? null;
        receipt.steps.push({
          step_id:step.step_id,status:'blocked',reason:receipt.reason,
          guard_before:{selector:guard.selector,actual,verification_actor:'playwright'},
          candidates:[guard.selector+' · '+(actual ?? '无法唯一读取')],
          image_missing_reason:'未确认授权对象，未采集现场图'
        });
      }
      break;
    }
    const row = await runChromeStep({...adapter,bound,step});
    row.guard_before = before;
    receipt.steps.push(row);
    if (!row.readback) {
      receipt.reason = row.reason;
      break;
    }
    try {
      row.guard_after = await checkObject();
    } catch {
      receipt.reason = '回读后无法确认同页对象或必要前提，停止后续读取';
      break;
    }
    const page = row.readback.page_result;
    const mismatch = row.status==='failed' && page?.status==='failed' && page.cause==='mismatch' &&
      page.selector===step.verify.visible.selector && page.expected===step.verify.visible.text &&
      typeof page.actual==='string' && page.actual.trim()!==page.expected;
    if (row.status!=='passed' && !(step.display_only===true && mismatch)) {
      receipt.reason = row.reason;
      break;
    }
  }
  return receipt;
}

module.exports = {runChromeStep,runChromeCase};
