const {assessPresentation} = require('./presentation.cjs');
const {resolveVisual} = require('./visual_target.cjs');
const {resolveButton} = require('./row_target.cjs');
const {resolve} = require('node:path');
const {isDeepStrictEqual:equal} = require('node:util');
const {checkFields,reason:guardReason} = require('./write_chain.cjs');
const {assessWrite,validWrite} = require('./write_result.cjs');
const {writeFile} = require('node:fs/promises');
const {createHash} = require('node:crypto');

// Keep a separate, exclusive record before returning control to the caller.
async function keepObservation({output,caseIndex,plan_sha256,bound,step},row) {
  if (!output || !plan_sha256 || !row) return;
  const name='.chrome-observation-'+(caseIndex??0)+'-'+step.step_id+'.sha256';
  const digest=observationDigest(plan_sha256,step,bound.binding,row);
  try { await writeFile(resolve(output,name),digest,{flag:'wx'}); }
  catch { row.evidence_source='external'; }
}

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
  const matches = findTargets(snapshot,target,frame);
  return matches.length === 1 ? matches[0] : null;
}

function findTargets(snapshot, target, frame) {
  const matches = [];
  for (const line of scopedLines(snapshot,frame)) {
    const match = /^\s*uid=(\S+) ([\w-]+) "((?:[^"\\]|\\.)*)"(?:\s|$)/.exec(line);
    if (match?.[2] === target.role && match[3].replace(/\\(["\\])/g,'$1') === target.name) {
      matches.push({uid:match[1],snapshot_excerpt:match[0].trim()});
    }
  }
  return matches;
}

const {snapshotNode} = require('./snapshot_node.cjs');

// The host may choose an object, never the operation, proof or verification.
async function chooseCurrent({step,bound,call,chooseTarget,row}) {
  const {pageId}=bound.binding, {frame}=bound;
  const {role,name_prefix}=step.target;
  row.candidates=[];
  const snapshot=await call('take_snapshot',{pageId});
  if (snapshot?.error || !snapshot?.ref || typeof snapshot.text!=='string')
    throw Error('E_CHROME_SNAPSHOT');
  row.candidate_receipt_ref=snapshot.ref;
  if (!name_prefix?.trim() || !chooseTarget) throw Error('E_CHROME_SELECTION');
  const nodes=scopedLines(snapshot.text,frame).map(snapshotNode);
  const candidates=nodes.filter(n=>n?.role===role && n.name?.startsWith(name_prefix))
    .map(({uid,role,name})=>({uid,role,name}));
  row.candidates=candidates.map(n=>n.role+' '+n.name);
  if (!candidates.length) throw Error('E_CHROME_SELECTION');
  const choice=await chooseTarget(structuredClone({step,pageId,frame:frame??null,
    snapshot:{text:snapshot.text,ref:snapshot.ref},candidates}));
  const hits=candidates.filter(n=>n.uid===choice?.uid);
  if (hits.length!==1 || typeof choice.basis!=='string' || !choice.basis.trim() ||
      candidates.filter(n=>n.name===hits[0].name).length!==1)
    throw Error('E_CHROME_SELECTION');
  await bound.assertCurrent();
  return {...hits[0],basis:choice.basis,actor:'codex',snapshot_receipt_ref:snapshot.ref};
}

const {runReserved,observationDigest,isCompound,runActions} = require('./step_actions.cjs');

async function runChromeCase(options) {
  if (options.plan?.read_guard && !options.output && !options.plan.steps?.some(s=>s.verify?.write)) {
    require('../../ui-test/scripts/observer/chrome_checks.cjs').checkChromePlan(options.plan);
    return runGuardedReads(options);
  }
  return runReserved(options,execute,runGuardedReads);
}

async function runChromeStep(options) {
  require('../../ui-test/scripts/observer/chrome_checks.cjs').checkChromeStep(options.step);
  const {step}=options;
  if ((step.verify?.write || step.verify?.native || step.target?.name_prefix) && !step.write_guard && !step.native_dialog && !isCompound(step)
      && options.output && options.plan_sha256) {
    const result=await runReserved(options,execute,runGuardedReads,step);
    return result.steps[0];
  }
  return execute(options);
}

async function execute(options,context) {
  const {step,output,plan_sha256}=options;
  if (output && plan_sha256) {
    const {readFileSync,existsSync}=require('node:fs');
    const file=resolve(output,'.chrome-plan-approval.json');
    const approval=existsSync(file) && JSON.parse(readFileSync(file));
    if (approval && Object.hasOwn(approval,'poc')) {
      const raw=readFileSync(resolve(output,'chrome-plan.json'));
      const plan=JSON.parse(raw);
      const item=plan.cases?plan.cases[options.caseIndex-1]:plan;
      if (approval.plan_sha256!==plan_sha256 || createHash('sha256').update(raw).digest('hex')!==plan_sha256 ||
          approval.run_id!==plan.run_id || approval.approval_ref!==plan.approval_ref ||
          (item.target_url??plan.target_url)!==options.bound.binding.url || !item.steps.some(s=>equal(s,step)))
        throw Error('E_CHROME_PLAN_APPROVAL');
      options={...options,bound:options.bound.withPoc(options,approval.poc)};
    }
  }
  const {poc}=options.bound;
  // Batch checks may await plan, target and session reads. Mark the actual
  // dispatch only at the final host call, after those reads and any PoC checks.
  const invoke=options.callMarksDispatch?options.call:((tool,args,markDispatched)=>{
    markDispatched?.();
    return options.call(tool,args);
  });
  const call=!poc?invoke:async(tool,args,markDispatched)=>{
    await options.bound.assertCurrent();
    await poc.clean(args);
    const result=await invoke(tool,args,markDispatched);
    if (tool==='take_snapshot') await poc.clean(result.text);
    return result;
  };
  const pages=require('./chrome_pages.cjs').pageCollector(options);
  let monitor,row,dialogs,endSignals,actionRef,stopped=false,sequence=0;
  const state={get stopped(){return stopped;}};
  const check=async promise=>{
    if(!dialogs || dialogs.record) return promise;
    return Promise.race([promise,dialogs.interrupted.then(()=>{stopped=true;throw Error('E_CHROME_DIALOG');})]);
  };
  // One observation covers the parent step, including a compound fill and click.
  async function startFeedback(bound) {
    dialogs ??= await bound.watchDialogs?.(step);
    monitor ??= await bound.watchFeedback?.(step);
  }
  async function dispatch(bound,tool,args,armed) {
    if (!step.write_guard) await startFeedback(bound);
    await monitor?.mark(tool);
    // A query's second browser operation follows its independent field check.
    dialogs?.mark(tool,step.target.strategy==='query' && tool==='click' ? 3 : ++sequence);
    endSignals ??= bound.beginSignals?.(step,context?.pendingWrites);
    let answer;
    try {
      answer=await call(tool,args,()=>{
        armed?.markDispatched?.();
        endSignals?.markDispatched?.();
      });
      actionRef=answer?.ref;
    }
    catch (error) {
      if (!dialogs?.record) throw error;
      stopped=true;
      return {error:true};
    }
    if(dialogs && !await dialogs.check(answer,call,options.tools,context?.authorized)) {
      stopped=true;
      return {...answer,error:true};
    }
    if (step.verify.write && answer?.outcome!=='not-dispatched') pages?.returned();
    return answer;
  }
  const observedCall=async(tool,args)=>{
    if (tool!=='take_screenshot') return call(tool,args);
    await monitor?.mark(tool);
    const result=await call(tool,args);
    if (result?.image && !result.error) await monitor?.mark('image_received');
    return result;
  };
  try {
    if (poc) {
      try {await options.bound.assertCurrent();await poc.clean(step);}
      catch {
        row={step_id:step.step_id,status:'blocked',dispatch_count:0,
          reason:'未能核实测试项目或隔离认证画面，未派发',image_missing_reason:'未核实业务画面'};
        return row;
      }
    }
    if (step.capture_viewport===true) await pages?.viewport();
    if (step.verify?.write && await pages?.before()===false) {
      row={step_id:step.step_id,status:'blocked',dispatch_count:0,
        reason:'提交前整页待补，保留本例原现场，未派发',image_missing_reason:'保留提交前采集故障，未派发'};
      return row;
    }
    row=await perform({...options,call:observedCall,dispatch,startFeedback,state,check,
      observeResponse:()=>endSignals?.nativeResponse?.(step.step_id,
        context?.linkedOwner && {...context.linkedOwner,action_receipt_ref:actionRef})},context);
    if (dialogs?.record) row.native_dialog=dialogs.record;
    if (stopped) {
      const event=dialogs?.record;
      const unknown=!!step.verify.write || !event?.trigger?.receipt || !event.matched || event.handler!==null;
      row.status=unknown?'unknown':'blocked';
      row.reason=unknown?'原生弹框控制权或操作结果未核实，可能已产生效果，禁止重提':
        step.native_dialog.choice==='observe'?'原生弹框未获准处理，保留现场，禁止重提':'无法核实 MCP 处理能力或控制权，保留原生弹框，禁止重提';
      row.image_missing_reason=event && !event.closed_at?'原生弹框阻塞页面，未取网页原图':'未取得可证明原生弹框的原图';
    }
    return row;
  } finally {
    await dialogs?.close();
    if (endSignals) {
      const technical=endSignals();
      if (row) row.technical=technical;
      if (row?.readback && endSignals.nativeScope && (step.verify.write || technical.late_responses))
        Object.assign(row.readback,endSignals.nativeScope);
    }
    if (monitor) {
      const feedback=stopped ? monitor.interrupt(dialogs.completed) : await monitor.close();
      if (row && (!step.write_guard || row.action_tool)) {
        const read=row.readback;
        const timeout=read && ['visible','control'].some(key=>{
          const result=read[key==='visible'?'page_result':'control_result'];
          return step.verify[key] && result?.status==='failed' &&
            (result.cause==='timeout' || read.timing?.ui_checked_ms >= (step.verify[key].timeoutMs??3000));
        });
        feedback.coverage.termination=!read?'cancelled':timeout?'timeout':'complete';
        row.feedback=feedback;
      }
    }
    if (poc && row) {
      try {
        await poc.inspect();
        await poc.clean(row);
      } catch {
        const dispatched=!!(step.verify.write && row.dispatch_count);
        for (const key of ['feedback','readback','native_dialog','candidates','locator','target_evidence'])
          delete row[key];
        row.poc_stop=poc.stopped();
        row.status=dispatched?'unknown':'blocked';
        row.reason='测试项目或凭据边界无法确认，停止后续操作';
      }
    }
    if (row) await pages?.finish(row,stopped);
    await keepObservation(options,row);
  }
}

async function perform(options,context) {
  const {step,call,dispatch,startFeedback,state,check,tools,output,caseIndex,host,locateViewport,chooseTarget}=options;
  let {bound}=options;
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
  const icon = step.target.strategy === 'icon';
  const visual = icon || visible;
  const needs = visual ? [] : ['take_snapshot',action];
  let armed;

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
    if (state.stopped) return row;
    try {
      const evidence = await capture('failure',captureOptions);
      row.image = evidence.image;
      row.image_receipt_ref = evidence.receipt;
    } catch (error) {
      row.image_missing_reason = missingImageReason(error);
    }
    return row;
  }

  if (step.navigation_recovery && !context)
    return stop('blocked','导航恢复只能在原批准计划和首次失败之后执行');
  if (write && !step.write_guard && !context) return stop('blocked','缺少本次写入的原始计划和授权预留');
  if (Object.hasOwn(step,'write_guard') && !context)
    return stop('blocked','连续写入需要原始计划和逐项授权');
  if (Object.hasOwn(step.verify ?? {},'write') && !(step.target.strategy==='semantic' ? require('./semantic.cjs').validSemanticWrite(step) : validWrite(step))) return stop('blocked','未获准使用本层次的业务回执或操作次数不符');
  if (step.target.strategy==='semantic') {
    const result=await require('./semantic.cjs').performNative({...options,action,capabilities},context,row);
    if (result.status!=='passed') return stop(result.status,result.reason);
    return complete();
  }
  const linkedWrite = step.from_step !== undefined && !!write;
  const feedback = step.from_step !== undefined && step.action==='read';
  if (linkedWrite || feedback) {
    const previous = context?.previous;
    if (!previous || previous.step.step_id!==step.from_step || previous.row.status!=='passed')
      return stop('blocked','未能核实同一用例尝试的前序步骤');
    row.source = previous.row.source;
    if (linkedWrite) {
      if (!equal(previous.step.target.result,step.target) || step.max_actions!==1 ||
          step.risk_level!=='r2-ui-write-test' || !equal(step.allowed_actions,['click']) ||
          !row.source?.values?.some((value,index)=>value===step.verify.response.object.value &&
            row.source.fields[index].expected===undefined))
        return stop('blocked','授权动作或回执对象与本次查询结果不符');
    } else {
      const prior = previous.row.readback?.write_result;
      if (!prior || !row.source || step.risk_level!=='r0-read-only' ||
          step.target.strategy!=='snapshot' || !equal(Object.keys(step.verify),['visible']) ||
          previous.step.verify.visible?.selector!==step.verify.visible.selector)
        return stop('blocked','未能将反馈对应到前序写入和同页提示');
      row.prior_write=prior;
      row.prior_receipt_ref=previous.row.action_receipt_ref;
    }
  } else if (isCompound(step)) {
    const compoundCall=(tool,args)=>['fill','click'].includes(tool)?dispatch(bound,tool,args):call(tool,args);
    await runActions({step,bound,call:compoundCall,capabilities,context,row,findTarget,lines:text=>scopedLines(text)});
    if (row.status!=='passed') return stop(row.status,row.reason);
    return complete();
  }

  if (visual) {
    if (!capabilities.has(action)) row.missing_capability = action;
    row.visual_evidence = {target:step.target,host:{
      source:host?.source,version:host?.version,tools:[...capabilities.keys()]}};
  }
  const missing = needs.find(tool => !capabilities.has(tool));
  if (missing) {
    row.missing_capability = missing;
    return stop('blocked',`宿主未提供 ${missing}`);
  }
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
      if (linkedWrite) {
        const current = await bound.actionCandidates(step.target);
        if (!equal(current.source,row.source.values)) return stop('blocked','查询后前序身份变化，未派发');
        try {
          const before=await capture('before');
          row.pre_submit={image:before.image,image_receipt_ref:before.receipt};
        } catch (error) {
          row.pre_submit={image_missing_reason:missingImageReason(error)};
        }
      }
      row.target_evidence = {target:step.target,attempts:[]};
      const result = await resolveButton({bound,step,call,evidence:row.target_evidence,
        arm:async()=>{ armed = await bound.begin(step.verify,{allowNavigation:!step.write_guard}); },
        cancel:async()=>{ await armed?.cancel(); armed = undefined; },
        lines:text=>scopedLines(text)});
      if (!result.locator) return stop('blocked',result.reason);
      row.locator = result.locator;
      if (write && step.target.strategy==='row' && !row.locator.identity.includes(step.verify.response.object.value))
        return stop('blocked','待核对的回执对象与本次目标行身份不符');
      if (linkedWrite && !equal(row.locator.identity,row.source.values))
        return stop('blocked','派发前任务身份已变化，未派发');
      args.uid = result.locator.uid;
    } else if (visual) {
      const before = row.before_readback;
      if (!before || before.verification_actor !== 'playwright' || before.selector !== step.verify.visible.selector ||
          before.actual !== step.verify.visible.before_text)
        return stop('blocked','缺少经同页独立核验的动作前状态');
      const result = await resolveVisual({bound,step,call,capabilities,capture,locateViewport,
        evidence:row.visual_evidence,lines:text=>scopedLines(text),
        arm:async()=>{armed=await bound.begin(step.verify);}});
      if (!result.locator) return stop('blocked',result.reason);
      row.locator=result.locator;
      if (icon) args.uid=row.locator.uid;
      else Object.assign(args,{x:row.locator.x,y:row.locator.y});
    } else {
      await bound.assertCurrent();
      const choice = Object.hasOwn(step.target,'name_prefix')
        ? await chooseCurrent({step,bound,call,chooseTarget,row}) : null;
      if (choice && context && !await context.authorized())
        return stop('blocked','交互选择后原计划或授权已变化');
      const target = choice ? {...step.target,name:choice.name} : step.target;
      const candidates = [];
      if (!await bound.assertTarget(target,candidates)) {
        row.candidates = candidates;
        return stop('blocked','确认范围内没有唯一的可见业务目标');
      }
      const scoped = !choice && !bound.frame && capabilities.get('take_snapshot').inputSchema?.properties?.selector;
      if (step.action === 'read') {
        armed = await bound.begin(step.verify,{allowNavigation:false});
      }
      const snapshotArgs={pageId,...(scoped && {selector:step.target.selector})};
      const snapshot = step.action==='read' ? await dispatch(bound,'take_snapshot',snapshotArgs,armed) :
        await call('take_snapshot',snapshotArgs);
      if (snapshot?.error || !snapshot?.ref || typeof snapshot.text !== 'string') {
        return stop('blocked','当前控件快照不可用');
      }
      if (step.action === 'read') {
        row.action_tool = action;
        row.action_receipt_ref = snapshot.ref;
      }
      const matches = findTargets(snapshot.text,target,bound.frame);
      if (matches.length !== 1) {
        row.candidates = matches.map(item => item.snapshot_excerpt);
        row.candidate_receipt_ref = snapshot.ref;
        return stop(step.action === 'read' ? 'failed' : 'blocked','当前快照没有唯一的业务目标');
      }
      const [selected] = matches;
      row.locator = {strategy:'snapshot',pageId,selector:step.target.selector,...(bound.frame && {frame:bound.frame}),...selected,snapshot_receipt_ref:snapshot.ref};
      if (choice) {
        row.locator.choice=choice;
        delete row.candidates;
        delete row.candidate_receipt_ref;
      }
      if (step.action!=='read') {
        if (step.verify.visible?.before_text !== undefined) await bound.assertBefore(step.verify.visible);
        if (!await bound.assertTarget(target) || context && !await context.authorized())
          return stop('blocked','派发前目标或授权已变化');
      }
      args.uid = selected.uid;
      if (step.action === 'fill') args.value = step.value;
    }
    if (!row.target_evidence && !visual) await bound.assertCurrent();
    armed ??= step.write_guard || context?.navigation ? await bound.begin(step.verify,{allowNavigation:false}) : await bound.begin(step.verify);
  } catch (error) {
    if (error.message === 'E_CHROME_PRECONDITION' && step.verify.visible?.before_text!==undefined) {
      row.candidates=[step.verify.visible.selector+' · '+(error.actual ?? '无法唯一读取')];
      return stop('blocked','当前必要前提已变化或无法确认，未派发依赖动作');
    }
    if (error.message === 'E_CHROME_SELECTION') return stop('blocked','交互选择缺失、超出批准范围或目标不唯一');
    if (error.message === 'E_CHROME_FRAME_IDENTITY') return stop('blocked','未能确认本步唯一的目标框架及文档');
    return stop('blocked','执行前无法确认当前目标、视口或核验订阅');
  }

  if (step.action !== 'read') {
    if (step.native_dialog) {
      if (isCompound(step) || !context || !bound.watchDialogs || step.action!=='click' || step.max_actions!==1)
        return stop('blocked','缺少已保留的原生弹框计划或观察能力');
      if (!await context.authorized()) return stop('blocked','原生弹框计划或授权已变化，未派发');
      try {
        if (!step.write_guard) row.dialog_claim=await context.reserve(step,action,[step.native_dialog.object]);
      }
      catch { return stop('blocked','入口已预留或无法保留本次次数，禁止重提'); }
    }
    if (write && !step.write_guard && !step.native_dialog) {
      if (!await context.authorized()) return stop('blocked','本次原计划或授权已变化，未派发');
      const identity=linkedWrite ? row.source.values : [step.verify.response.object.value];
      try {
        row.claim=await context.reserve(step,action,identity);
      } catch (error) {
        return stop('blocked',error.code==='EEXIST'?'本授权已预留或使用过该动作，禁止重提':'无法保留本次写入次数');
      }
    }
    if (step.write_guard) {
      try {
        await startFeedback(bound);
        if (step.target.strategy==='snapshot' && !await bound.assertTarget(step.target))
          return stop('blocked','派发前当前按钮已变化');
      } catch {
        return stop('blocked','派发前无法核实原页面和按钮');
      }
      const authorized=await context.authorized();
      if (authorized) {
        try {row.claim=await context.reserve(step,action,[step.write_guard.object.text]);}
        catch (error) {
          row.budget_error=error.code==='EEXIST'?'reserved':'unavailable';
        }
      }
      row.guard_before={...await checkFields(bound,step,context.history),authorized,
        remaining:row.claim?1:row.budget_error==='reserved'?0:null};
      if (!authorized) return stop('blocked','原授权已失效，未派发');
      if (!row.claim) return stop('blocked','授权次数已用或无法核实，禁止重提');
      if (step.native_dialog) row.dialog_claim=row.claim;
      if (row.guard_before.changed.length)
        return stop('blocked',guardReason(row.guard_before)+'已变化或无法核验，未派发');
      if (step.target.strategy==='row') {
        // Claim and field checks also take time. Recheck the same row, scroll
        // and button ownership after them, never reuse a stale row ordinal.
        const {comparison,basis,selected,snapshot_receipt_ref,...view}=row.target_evidence.attempts.at(-1);
        try {
          if (!equal(view,await bound.actionCandidates(step.target)))
            return stop('blocked','派发前业务行或按钮归属变化，未派发');
          row.row_rechecked=true;
        } catch { return stop('blocked','派发前无法核实当前业务行，未派发'); }
      }
    }
    row.action_tool = action;
    try {
      if (write) row.dispatch_count = 1;
      const result = await dispatch(bound,action,args,armed);
      if (result?.ref) row.action_receipt_ref = result.ref;
      if (result?.outcome === 'not-dispatched' && result.ref) {
        row.dispatch_outcome = 'not-dispatched';
        if (write) row.dispatch_count = 0;
        return stop('blocked','宿主确认操作未发生');
      }
      if (state.stopped) {
        if (write && !result?.ref) row.dispatch_outcome='unconfirmed';
        return stop('unknown','原生弹框停点');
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
    const result = await check(armed.finish(context?.pendingWrites,step.step_id,
      context?.linkedOwner && {...context.linkedOwner,action_receipt_ref:row.action_receipt_ref}));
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
  if (step.presentation) {
    let data=null;
    try { data=await bound.presentation(step.verify.visible,step.presentation); }
    catch { /* Missing visual proof never passes. */ }
    assessPresentation(step,data,row.readback);
  }
  if (step.write_guard) row.guard_after=await checkFields(bound,step,context.history,true);
  if (row.readback.status !== 'passed') return stop(row.readback.status,row.readback.actual_result);
  return complete();
  async function complete() {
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

}

// Only approved, snapshot-only reads can continue past a display mismatch.
async function runGuardedReads({plan,bound,...adapter}) {
  const {case_id,branch_id,attempt_ref,read_guard:guard,steps,stopped_before} = plan;
  if (bound.frame || !guard?.selector?.trim() || !guard.text?.trim() || !steps.length ||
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
    const row = await execute({...adapter,bound,step},adapter.readContext);
    row.guard_before = before;
    receipt.steps.push(row);
    if (row.capture_pause) {receipt.reason=row.capture_pause;break;}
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
    const displayFailure=step.presentation ? row.status==='failed' && row.readback.source_valid &&
      (mismatch || page?.status==='passed') : mismatch;
    if (row.status!=='passed' && !(step.display_only===true && displayFailure)) {
      receipt.reason = row.reason;
      break;
    }
  }
  return receipt;
}

module.exports = {runChromeStep,runChromeCase,
  createInteractiveActor:require('./interactive.cjs').createInteractiveActor,
  revisitStable:options=>require('./revisit.cjs').revisitStable('explore-chrome',options)};
