const {resolveButton} = require('./row_target.cjs');
const {resolve} = require('node:path');
const {assessWrite,validWrite} = require('./write_result.cjs');
const {writeFile} = require('node:fs/promises');

const {resolveSelection,assessSelection} = require('./native_selection.cjs');

function scopedLines(snapshot, frame) {
  const lines = [];
  const stack = [];
  let names = 0, documents = 0, roots = 0;
  for (const line of snapshot.split('\n')) {
    const node = /^(\s*)uid=\S+ (\S+)/.exec(line);
    if (!node) continue;
    const depth = node[1].length;
    while (depth <= stack.at(-1)?.depth) stack.pop();
    const attributes = line.slice(node[0].length).trimStart();
    if (node[2] === 'Iframe') {
      // An accessibility name may come from aria-label instead of the DOM title.
      const named = frame && attributes.startsWith(JSON.stringify(frame.title));
      if (named) names++;
      stack.push({depth,iframe:true,named});
      continue;
    }
    if (frame && node[2] === 'RootWebArea') {
      const owner = stack.at(-1);
      const url = /^"(?:[^"\\]|\\.)*"\s+(?:focused\s+)?url=("(?:[^"\\]|\\.)*")(?:\s|$)/.exec(attributes)?.[1];
      const sameURL = owner?.iframe && url === JSON.stringify(frame.url);
      if (sameURL) documents++;
      if (owner?.named) roots++;
      stack.push({depth,active:owner?.named && sameURL});
      continue;
    }
    if (frame ? stack.at(-1)?.active : !stack.length) lines.push(line);
  }
  if (frame && (names !== 1 || documents !== 1 || roots !== 1)) return [];
  return lines;
}

function findTarget(snapshot, target, frame) {
  const matches = [];
  for (const line of scopedLines(snapshot,frame)) {
    const match = /^\s*uid=(\S+) ([\w-]+) "((?:[^"\\]|\\.)*)"(?:\s|$)/.exec(line);
    if (match?.[2] === target.role && match[3].replace(/\\(["\\])/g,'$1') === target.name) {
      matches.push({uid:match[1],snapshot_excerpt:match[0].trim()});
    }
  }
  return matches.length === 1 ? matches[0] : null;
}

async function runChromeStep({bound,step,call,tools,output,caseIndex,locateViewport}) {
  const {pageId} = bound.binding;
  if (!/^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$/.test(step.step_id)) throw new Error('E_CHROME_PLAN_STEP');
  if (caseIndex !== undefined && (!Number.isSafeInteger(caseIndex) || caseIndex < 1))
    throw new Error('E_CHROME_PLAN_CASES');
  const row = {step_id:step.step_id};
  const write = step.verify?.write;
  if (write) row.dispatch_count = 0;
  const capabilities = new Map(tools.map(tool => typeof tool === 'string' ? [tool,{}] : [tool.name,tool]));
  const visible = step.target.strategy === 'viewport';
  const action = visible ? 'click_at' : {read:'take_snapshot',fill:'fill',select:'fill',click:'click'}[step.action];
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

  if (Object.hasOwn(step.verify ?? {},'write') && !validWrite(step)) return stop('blocked','未获准使用本层次的业务回执或操作次数不符');
  const missing = needs.find(tool => !capabilities.has(tool));
  if (missing) return stop('blocked',`宿主未提供 ${missing}`);
  const args = {pageId};
  try {
    if (step.verify.frame) bound = await bound.forFrame(step.verify.frame);
    if (step.verify.visible?.before_text !== undefined) row.before_readback = await bound.assertBefore(step.verify.visible);
    if (step.action === 'select') {
      await bound.assertCurrent();
      const snapshot = await call('take_snapshot',{pageId});
      if (snapshot?.error || !snapshot?.ref || typeof snapshot.text !== 'string') {
        return stop('blocked','当前控件快照不可用');
      }
      const candidates = await bound.selectionCandidates(step);
      const {locator,evidence,reason} = resolveSelection(snapshot,step,candidates);
      if (!locator) {
        row.selection_evidence = evidence;
        return stop('blocked',reason+'（快照候选 '+evidence.candidates.length+'，可见控件 '+candidates.length+'）');
      }
      row.locator = {...locator,pageId};
      Object.assign(args,{uid:locator.uid,value:step.value});
      armed = await bound.begin({control:{...step.verify.control,selector:locator.selector}});
      if (JSON.stringify(candidates) !== JSON.stringify(await bound.selectionCandidates(step)))
        return stop('blocked','下拉框或所属选项已变化');
    } else if (['row','unique'].includes(step.target.strategy)) {
      if (step.action !== 'click' || (step.max_actions ?? 1) !== 1 || bound.frame)
        return stop('blocked','仅支持当前主文档内获准的一次按钮操作');
      row.target_evidence = {target:step.target,attempts:[]};
      const result = await resolveButton({bound,step,call,evidence:row.target_evidence,
        arm:async()=>{ armed = await bound.begin(step.verify); },
        cancel:async()=>{ await armed?.cancel(); armed = undefined; },
        lines:text=>scopedLines(text)});
      if (!result.locator) return stop('blocked',result.reason);
      row.locator = result.locator;
      if (write && step.target.strategy==='row' && !row.locator.identity.includes(step.verify.response.object.value))
        return stop('blocked','待核对的回执对象与本次目标行身份不符');
      args.uid = result.locator.uid;
    } else if (visible) {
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
      await bound.assertCurrent();
      if (!await bound.assertTarget(step.target)) return stop('blocked','确认范围内没有唯一的可见业务目标');
      const scoped = !bound.frame && capabilities.get('take_snapshot').inputSchema?.properties?.selector;
      if (step.action === 'read') armed = await bound.begin(step.verify);
      const snapshot = await call('take_snapshot',{pageId,...(scoped && {selector:step.target.selector})});
      if (snapshot?.error || !snapshot?.ref || typeof snapshot.text !== 'string') {
        return stop('blocked','当前控件快照不可用');
      }
      if (step.action === 'read') {
        row.action_tool = action;
        row.action_receipt_ref = snapshot.ref;
      }
      const selected = findTarget(snapshot.text,step.target,bound.frame);
      if (!selected) return stop(step.action === 'read' ? 'failed' : 'blocked','当前快照没有唯一的业务目标');
      row.locator = {strategy:'snapshot',pageId,selector:step.target.selector,...(bound.frame && {frame:bound.frame}),...selected,snapshot_receipt_ref:snapshot.ref};
      args.uid = selected.uid;
      if (step.action === 'fill') args.value = step.value;
    }
    if (!row.target_evidence) await bound.assertCurrent();
    if (viewport && JSON.stringify(viewport) !== JSON.stringify(await bound.viewport())) {
      return stop('blocked','视口在定位后变化，原图坐标已失效');
    }
    armed ??= await bound.begin(step.verify);
  } catch (error) {
    if (error.message === 'E_CHROME_FRAME_IDENTITY') return stop('blocked','未能确认本步唯一的目标框架及文档');
    return stop('blocked','执行前无法确认当前目标、视口或核验订阅');
  }

  if (step.action !== 'read') {
    row.action_tool = action;
    try {
      if (write) row.dispatch_count = 1;
      const result = await call(action,args);
      if (result?.ref) row.action_receipt_ref = result.ref;
      if (result?.outcome === 'not-dispatched') {
        if (write) Object.assign(row,{dispatch_count:0,dispatch_outcome:'not-dispatched'});
        return stop('blocked','宿主确认操作未发生');
      }
      if (result?.error || !result?.ref) {
        if (!write) return stop('unknown','未确认 MCP 动作的业务结果',{afterAction:true});
        row.dispatch_outcome = 'unconfirmed';
      }
    } catch {
      if (!write) return stop('unknown','MCP 动作已发起，结果未知',{afterAction:true});
      row.dispatch_outcome = 'unconfirmed';
    }
  }
  try {
    const result = await armed.finish();
    row.readback = step.action === 'select' ? assessSelection(step,result,row.locator) : write ? assessWrite(step.verify,result) : result;
  } catch (error) {
    const reason = error?.message === 'E_CHROME_PAGE_CHANGED' ? '独立回读时原业务标签页或授权页面已变化' :
      '原业务标签页的独立回读未完成';
    return stop(step.action === 'read' ? 'blocked' : 'unknown',reason);
  }
  if (row.dispatch_outcome==='unconfirmed') {
    row.readback.status='unknown';
    row.readback.actual_result+='。工具派发回执缺失，保留只读对账，停止后续动作';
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

module.exports = {runChromeStep};
