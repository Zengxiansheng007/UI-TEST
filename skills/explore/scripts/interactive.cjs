'use strict';
// The stage owns the current page, authorization, observation and write ledger.
// This adapter performs one semantic SDK call. No page actions or retry fallback.
const fs = require('node:fs');
const {join,dirname,resolve} = require('node:path');
const {devNull} = require('node:os');
const {createRequire} = require('node:module');
const {createHash,randomUUID} = require('node:crypto');
const {agentSource} = require('./stage_monitor.cjs');
const digest = data=>createHash('sha256').update(data).digest('hex');
const id = v=>typeof v==='string' && /^[a-zA-Z0-9][a-zA-Z0-9_.:-]{0,127}$/.test(v);
const safeRef = value=>typeof value==='string' && value ? digest(value) : null;
const reject = code=>{throw Error('E_MIDSCENE_'+code);};
const sessions=new WeakMap();
const prepared=new Map();

function checkVersion(file,name) {
  for (let dir=dirname(file);dir!==dirname(dir);dir=dirname(dir)) {
    const manifest=join(dir,'package.json');
    if (!fs.existsSync(manifest)) continue;
    const pkg=JSON.parse(fs.readFileSync(manifest,'utf8'));
    if (pkg.name===name && pkg.version==='1.17.7') return;
    break;
  }
  reject('SDK_VERSION');
}

// Only for an isolated stage process. Resolve the logger from the web package,
// not a possibly different top-level version. No SDK source or network hooks.
function createInteractiveAgent({page,midsceneRoot,modelService,decision,outputRoot,requestLimit,validateModelPage,poc}) {
  if (!midsceneRoot || !page || page.isClosed() || process.env.DEBUG ||
      process.env.MIDSCENE_DEBUG_MODE || process.env.MIDSCENE_DEBUG_LOG_JSON ||
      process.env.MIDSCENE_DEBUG_MODEL_RESPONSE) reject('RUNTIME');
  const loader=createRequire(resolve(midsceneRoot,'package.json'));
  const entry=loader.resolve('@midscene/web/playwright');
  const web=createRequire(entry);
  const core=web.resolve('@midscene/core');
  const logger=web.resolve('@midscene/shared/logger');
  if (createRequire(core).resolve('@midscene/shared/logger')!==logger) reject('LOGGER');
  checkVersion(entry,'@midscene/web');
  checkVersion(core,'@midscene/core');
  checkVersion(logger,'@midscene/shared');
  if (!prepared.has(entry)) {
    if ([entry,core,logger].some(file=>require.cache[file])) reject('PRELOADED');
    const logging=web(logger);
    logging.setLogDirectoryResolver(()=>devNull);
    prepared.set(entry,logging);
  }
  const logging=prepared.get(entry);
  const state={quiet:run=>logging.runWithConsoleLogHandler(()=>{},run),
    checkPermission:step=>require('./first_consent.cjs').assertCurrent(decision,step),
    poc,sequence:0,busy:false,closed:false,attempted:new Set()};
  state.model=require('./model_destination.cjs').connection({
    modelService,decision,outputRoot,page,midsceneRoot,requestLimit,validateModelPage,poc});
  state.hook=async(name,param)=>{
    if (!state.check) reject('HIT');
    await state.check(name,param);
  };
  try {
    const agent=state.quiet(()=>{
      const {PlaywrightAgent}=loader(entry);
      return new PlaywrightAgent(page,{...state.model.options,cache:false,screenshotShrinkFactor:1,forceSameTabNavigation:false,
        forceChromeSelectRendering:false,generateReport:false,persistExecutionDump:false,
        autoPrintReportMsg:false,beforeInvokeAction:state.hook});
    });
    state.model.bind(agent);
    sessions.set(agent,state);
    return agent;
  } catch {reject('RUNTIME');}
}
const tools = new Map([
  ['click',['aiTap','Tap']], ['hover',['aiHover','Hover']],
  ['fill',['aiInput','Input']], ['type_text',['aiInput','Input']], ['press_key',['aiKeyboardPress','KeyboardPress']]
]);

function validate(action) {
  if (!id(action?.id) || action.case_id!==undefined && !id(action.case_id) ||
      action.step_id!==undefined && !id(action.step_id) ||
      typeof action.intent!=='string' || !action.intent.trim() || action.secret ||
      !tools.has(action.kind)) reject('ACTION');
  const {kind,value,value_ref,key}=action;
  if (action.focused!==undefined && typeof action.focused!=='boolean' ||
      action.focused && (kind!=='press_key' || key!=='Enter' || action.write)) reject('FOCUS');
  if (kind==='type_text') {
    if (!id(value_ref) || value!==undefined || action.write) reject('INPUT');
  } else if (kind==='fill') {
    if (value_ref===undefined ? typeof value!=='string' : !id(value_ref) || value!==undefined) reject('INPUT');
  } else if (value!==undefined || value_ref!==undefined) reject('INPUT');
  if (kind==='press_key' ? typeof key!=='string' || !key.trim() : key!==undefined) reject('KEY');
  return tools.get(kind);
}

function taskTrace(task,kind) {
  const status = ['finished','failed','cancelled','running','pending'].includes(task?.status) ? task.status : 'missing';
  const stamp = key=>Number.isSafeInteger(task?.timing?.[key]) ? task.timing[key] : null;
  return {task_ref:safeRef(task?.taskId),status,start_ms:stamp('call'+kind+'Start'),end_ms:stamp('call'+kind+'End')};
}

// Select only numeric geometry and opaque references. The original SDK objects
// can include prompts, screenshots, field values, raw model replies and errors.
function trace(added,operation,start,end,source) {
  const entry = added.length===1 ? added[0] : null;
  const tasks = Array.isArray(entry?.tasks) ? entry.tasks : [];
  if (source) {
    const [press]=tasks;
    const execution=taskTrace(press,'Action');
    if (press?.subType===operation) execution.operation=operation;
    const times=[start,execution.start_ms,execution.end_ms,end];
    const verified=tasks.length===1 && !!entry.id && !!execution.task_ref &&
      press.type==='Action Space' && execution.operation==='KeyboardPress' &&
      execution.status==='finished' &&
      times.every((stamp,i)=>Number.isSafeInteger(stamp) && (!i || times[i-1]<=stamp));
    return {execution_ref:safeRef(entry?.id),execution,verified,locate:{
      status:'inherited',source_action_id:source.action_id,source_execution_ref:source.execution_ref,
      source_receipt_ref:source.ref,source_sha256:source.sha256,task_ref:source.locate.task_ref}};
  }
  const [first,second] = tasks;
  const locate = taskTrace(first,'Ai');
  const execution = taskTrace(second,'Action');
  const center = first?.output?.element?.center;
  if (Array.isArray(center) && center.length===2 && center.every(Number.isFinite)) locate.center=[...center];
  if (typeof first?.usage?.model_name==='string') locate.model_ref=safeRef(first.usage.model_name);
  if (typeof first?.usage?.response_model_name==='string')
    locate.response_model_ref=safeRef(first.usage.response_model_name);
  const {width,height}=first?.uiContext?.shotSize??{};
  if ([width,height].every(v=>Number.isSafeInteger(v) && v>0)) locate.viewport_px=[width,height];
  const times=[start,locate.start_ms,locate.end_ms,execution.start_ms,execution.end_ms,end];
  const verified=tasks.length===2 && !!entry.id && !!locate.task_ref && !!execution.task_ref &&
    first?.type==='Planning' && first.subType==='Locate' && !first.hitBy &&
    second?.type==='Action Space' && second.subType===operation &&
    locate.status==='finished' && execution.status==='finished' &&
    times.every((stamp,i)=>Number.isSafeInteger(stamp) && (!i || times[i-1]<=stamp));
  if (second?.subType===operation) execution.operation=operation;
  return {execution_ref:safeRef(entry?.id),locate,execution,verified};
}

function createInteractiveActor({page,agent,midsceneRoot,output,runId,beforeDispatch,resolveInput,verifyHit,beforeVerify,prepareNativeView}) {
  const state=sessions.get(agent);
  function ready(spec) {
    const opts=agent?.opts;
    if (!state || state.closed || !page || page.isClosed() || !id(runId) || typeof beforeDispatch!=='function' ||
        agentSource(agent?.constructor,midsceneRoot)!=='midscene' ||
        Object.getPrototypeOf(agent)!==agent.constructor.prototype ||
        agent.interface?.interfaceType!=='playwright' || agent.interface.underlyingPage!==page ||
        agent.destroyed || agent.dryMode || agent.taskCache ||
        agent.frozenUIContext && (!spec || !state.model.ownsReceipt?.(agent,spec)) ||
        opts?.screenshotShrinkFactor!==1 || opts.generateReport!==false || opts.persistExecutionDump!==false ||
        opts.autoPrintReportMsg!==false || opts.forceSameTabNavigation!==false || opts.forceChromeSelectRendering!==false ||
        opts.customActions || agent.interface.onBeforeInvokeAction!==state.hook ||
        agent.dump?.sdkVersion!=='1.17.7' || !Array.isArray(agent.dump?.executions) ||
        !fs.statSync(output,{throwIfNoEntry:false})?.isDirectory())
      reject('ACTOR');
    for (const [tool] of tools.values())
      if (typeof agent[tool]!=='function' || agent[tool]!==agent.constructor.prototype[tool]) reject('ACTOR');
    return true;
  }
  async function act(action) {
    ready();
    if (state.busy) reject('BUSY');
    const [tool,operation]=validate(action);
    const {kind,intent,id:action_id,case_id,step_id,value,value_ref,key,focused}=action;
    const append=kind==='type_text';
    const prior=state.previous;
    if (focused || append) {
      if (!id(case_id) || !id(step_id) || prior?.kind!==(focused?'fill':'enter') ||
          prior.run_id!==runId || prior.case_id!==case_id || prior.step_id!==step_id ||
          prior.execution_ref!==safeRef(agent.dump.executions.at(-1)?.id)) reject('FOCUS');
    }
    const checkHit=!!(state.poc || focused || append || action.write || action.require_hit);
    if (checkHit && typeof verifyHit!=='function') reject('HIT');
    if (state.attempted.has(action_id)) reject('DUPLICATE');
    if (value_ref!==undefined && typeof resolveInput!=='function') reject('INPUT');
    state.previous=undefined;
    state.lastAction=undefined;
    state.busy=true;
    try {
      let upload;
      try {upload=state.quiet(()=>agent.modelConfigManager.getUploadTestServerUrl());} catch {reject('MODEL_SCOPE');}
      if (upload) reject('MODEL_SCOPE');
      let allowed;
      try {allowed=await beforeDispatch(action);} catch {reject('AUTHORITY');}
      if (allowed===false) reject('AUTHORITY');
      // A target on KeyboardPress would click again and move the caret.
      const args=focused?[key]:[intent];
      if (operation==='Input') {
        let input;
        try {input=value_ref===undefined?value:await resolveInput(value_ref);} catch {reject('INPUT');}
        if (typeof input!=='string' || append && (!input || /[\r\n]/.test(input))) reject('INPUT');
        args.push(append?{value:input,mode:'typeOnly'}:{value:input});
      }
      if (!focused && operation==='KeyboardPress') args.push({keyName:key});
      ready();
      const {executions,sdkVersion}=agent.dump;
      const count=executions.length;
      const start=Date.now();
      let returned=false;
      let hit;
      let checked=false;
      const checkTarget=async(name,param)=>{
        ready();
        if (name!==operation || checked) reject('HIT');
        checked=true;
        if (!checkHit) return;
        if (focused) {
          const tasks=executions[count]?.tasks;
          const press=tasks?.[0];
          if (executions.length!==count+1 || tasks?.length!==1 || param?.locate ||
              param?.keyName!=='Enter' || press?.type!=='Action Space' ||
              press.subType!==operation || press.status!=='running') reject('FOCUS');
          hit={focused:true,approved:false};
          if (await verifyHit(action,{focused:true})!==true) reject('FOCUS');
          ready();
          hit.approved=true;
          return;
        }
        await state.model.checkAction();
        if (append && param?.mode!=='typeOnly') reject('INPUT');
        // 1.17.7 passes the raw screenshot center to beforeInvokeAction.
        // Match parseActionParam's conversion to the Playwright CSS point.
        const [locate,task]=executions[count]?.tasks??[];
        const ratio=task?.uiContext?.shrunkShotToLogicalRatio;
        const center=param?.locate?.center;
        if (executions.length!==count+1 || locate?.type!=='Planning' || locate.subType!=='Locate' ||
            locate.status!=='finished' || locate.hitBy || !(locate.timing?.callAiStart>=start) ||
            !(locate.timing.callAiEnd>=locate.timing.callAiStart) ||
            task?.type!=='Action Space' || task.subType!==operation || task.status!=='running' ||
            !Number.isFinite(ratio) || ratio<=0 || !Array.isArray(center) || center.length!==2 ||
            !center.every((v,i)=>Number.isFinite(v) && v===locate.output?.element?.center?.[i])) reject('HIT');
        const [x,y]=center.map(v=>Math.round(v/ratio));
        hit={x,y,approved:false};
        if (!Number.isSafeInteger(x) || !Number.isSafeInteger(y) ||
            await verifyHit(action,{x,y})!==true) reject('HIT');
        ready();
        hit.approved=true;
      };
      state.check=async(name,param)=>{
        await checkTarget(name,param);
        state.checkPermission(step_id);
      };
      state.attempted.add(action_id);
      try {
        const invoke=()=>state.quiet(()=>agent[tool](...args));
        if (focused && state.poc) await state.model.localEnter(action,invoke);
        else if (focused || !state.model.active) await invoke();
        else await state.model.run(action,invoke);
        returned=true;
      } catch { /* Never export SDK exceptions. They may contain the input. */ }
      finally {state.check=undefined;}
      const end=Date.now();
      const evidence=trace(executions.slice(count),operation,start,end,focused?prior:undefined);
      evidence.verified=!!(evidence.verified && checked && (!checkHit || hit?.approved));
      const ref='midscene-'+randomUUID()+'.json';
      const summary={run_id:runId,case_id,step_id,action_id,sequence:++state.sequence,actor:'midscene',tool,
        started_at:new Date(start).toISOString(),ended_at:new Date(end).toISOString(),returned,
        sdk_version:sdkVersion,hit,model_stop:state.model.stopped,...evidence};
      const bytes=JSON.stringify(summary);
      try {fs.writeFileSync(join(output,ref),bytes,{flag:'wx',flush:true});} catch {reject('TRACE');}
      const receipt={...summary,ref,sha256:digest(bytes)};
      if (!returned || !evidence.verified) throw Object.assign(Error('E_MIDSCENE_UNCONFIRMED'),{receipt});
      state.lastAction={verified:true,actor:'midscene',case_id,step_id,write:!!action.write,execution_ref:receipt.execution_ref,
        action_receipt_ref:receipt.ref};
      if ((kind==='fill' && !action.write) || focused) {
        state.previous={...structuredClone(receipt),kind:focused?'enter':'fill'};
      }
      const basis=focused?'PlaywrightAgent · verified focus → KeyboardPress':
        'PlaywrightAgent · Planning/Locate → Action Space';
      return {actor:'midscene',tool,basis,receipt,
        started_at:summary.started_at,ended_at:summary.ended_at};
    } finally { state.busy=false; }
  }
  async function observe(input,preparing,baseline,capture=false) {
    if (!state) reject('ACTOR');
    if (state.busy || !state.model.active || typeof beforeVerify!=='function') reject('AUTHORITY');
    const spec=structuredClone({...input,run_id:runId});
    state.busy=true;
    let held=false;
    try {
      const last=state.lastAction;
      const action=last?.case_id===spec.case_id && last?.step_id===spec.step_id ? last : undefined;
      const transient=require('./native_receipt.cjs').isReceipt(spec);
      const check=async()=>{
        ready(spec);
        state.checkPermission(spec.step_id);
        if(await beforeVerify(structuredClone(spec))!==true) reject('AUTHORITY');
        ready(spec);
        if ((capture || transient || prepareNativeView!==undefined) && (state.lastAction!==last ||
            (spec.action_receipt_ref??null)!==(action?.action_receipt_ref??null))) reject('AUTHORITY');
      };
      await check();
      if (capture) {
        if (!transient || !action?.write || action===state.lastCaptured ||
            action.execution_ref!==safeRef(agent.dump.executions.at(-1)?.id)) reject('RECEIPT');
        state.lastCaptured=action;
        await state.quiet(()=>state.model.captureReceipt(agent,spec));
        await check();
        held=true;
        return;
      }
      const {nativeBefore,nativeResults}=require('./native_results.cjs');
      const options={agent,spec,output,actor:'midscene',model:state.model,quiet:state.quiet,poc:state.poc,check,prepareNativeView};
      if (preparing) return await nativeBefore(options);
      return await nativeResults({...options,baseline,action});
    } finally {
      try { if (!held) await state.model.releaseReceipt?.(); }
      finally { state.busy=false; }
    }
  }
  async function close() {
    if (!state) reject('ACTOR');
    if (state.busy) reject('BUSY');
    if (state.closed) return;
    state.closed=true;
    try {
      try {await state.model.releaseReceipt?.();}
      finally {await state.quiet(()=>agent.destroy());}
    } catch {reject('CLOSE');}
  }
  return {executor:'midscene',ready:()=>ready(),act,close,baseline:input=>observe(input,true),
    async discardReceipt(){
      if (!state || state.busy || state.closed) reject('ACTOR');
      state.busy=true;
      try {await state.model.releaseReceipt();}
      finally {state.busy=false;}
    },
    captureReceipt:input=>observe(input,false,undefined,true),
    verify:(input,baseline)=>observe(input,false,baseline)};
}

module.exports={createInteractiveAgent,createInteractiveActor,nativeViewVersion:1,nativeReceiptVersion:1};
// Internal: share the SDK task verifier, not the mutable agent session.
Object.defineProperty(module.exports,'trace',{value:trace});
