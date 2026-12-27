'use strict';
const {createHash} = require('node:crypto');
const {readFile,writeFile,lstat} = require('node:fs/promises');
const {join,dirname,relative,sep} = require('node:path');
const {isDeepStrictEqual:equal} = require('node:util');
const {setTimeout:delay} = require('node:timers/promises');
const {checkPlan,reason} = require('./write_chain.cjs');
const {nativeObject}=require('./semantic.cjs');
const {resolveButton} = require('./row_target.cjs');

const sha = bytes=>createHash('sha256').update(bytes).digest('hex');
const isCompound = step=>step.target?.strategy==='query' || step.from_step!==undefined ||
  step.verify?.dialog!==undefined || step.allowed_actions!==undefined;

// Canonical JSON with typed binary64 numbers avoids rounding and key-order
// differences across JS/Python. Never duplicate screenshot or page content.
function canonical(value) {
  if (typeof value==='number') {
    const bytes=Buffer.alloc(8);
    bytes.writeDoubleBE(value || 0);
    return ['number',bytes.toString('hex')];
  }
  if (Array.isArray(value)) return ['array',value.map(canonical)];
  if (value && typeof value==='object')
    return ['object',Object.keys(value).sort().map(k=>[k,canonical(value[k])])];
  return value;
}

function observationDigest(plan_sha256,step,binding,row) {
  // Guarded reads and recovery append their own checks after the executor returns.
  const {guard_before,guard_after,...observed}=row;
  const data=JSON.parse(JSON.stringify([plan_sha256,step,binding,observed]));
  return sha(JSON.stringify(canonical(data)));
}

// Only executor observations from this plan, page and attempt can satisfy a
// native prerequisite. A passed label, a tool receipt or a secondary read
// cannot replace the original fact file.
async function nativeDependency({output,project,plan_sha256},run_id,item,index,binding,step,row) {
  const read=row.readback, trace=read?.native_trace, locator=row.locator;
  const checks=step.result_checks, isRead=step.action==='read';
  const object=nativeObject(step);
  const action={read:'take_snapshot',select:'fill',fill:'fill',click:'click'}[step.action];
  if (!project || !Number.isSafeInteger(binding?.pageId) || !binding.targetId ||
      !Number.isFinite(binding.timeOrigin) || !step.verify?.native || row.evidence_source==='external' || row.deviation ||
      row.status!=='passed' || read?.status!=='passed' || read.verification_actor!=='codex' ||
      read.object_id!==object || !checks?.length || read.results?.length!==checks.length ||
      trace?.tool!=='take_snapshot' || trace.host?.source!=='chrome-devtools-mcp' || !trace.host.version ||
      trace.pageId!==binding.pageId || locator?.pageId!==binding.pageId ||
      !action || row.action_tool!==action || row.dispatch_count!==(isRead && trace.native_version!==2?0:1) ||
      locator.identity?.name!==step.target.name || locator.identity?.role!==step.target.role ||
      (step.target.row && !equal(locator.identity.row,step.target.row)) ||
      !trace.execution_ref || trace.execution_ref===row.selection_ref ||
      trace.action_receipt_ref!==row.action_receipt_ref || !row.selection_ref ||
      (isRead ? trace.execution_ref!==row.action_receipt_ref || locator.snapshot_receipt_ref!==row.selection_ref :
        !trace.before_ref || trace.before_ref!==locator.snapshot_receipt_ref ||
        [trace.before_ref,row.action_receipt_ref].includes(trace.execution_ref))) return false;
  if (step.verify.write && (read.write_result?.acceptance!==step.verify.write.level ||
      read.write_result?.object_id!==step.verify.response.object.value || !row.claim))
    return false;
  const required=checks.filter(c=>(c.kind??'business')==='business');
  if (!required.length || !checks.every((c,i)=>read.results[i].result_id===c.id)) return false;
  const digest=read.results.find(r=>r.evidence)?.evidence.sha256;
  if (!/^[0-9a-f]{64}$/.test(digest)) return false;
  const path=join(output,'native-'+digest+'.json'), file=relative(project,path).split(sep).join('/');
  const seal=join(output,'.chrome-observation-'+index+'-'+step.step_id+'.sha256');
  try {
    if (!(await lstat(seal)).isFile() || !(await lstat(path)).isFile() ||
        await readFile(seal,'utf8')!==observationDigest(plan_sha256,step,binding,row)) return false;
    const raw=await readFile(path);
    if (sha(raw)!==digest) return false;
    const facts=JSON.parse(raw);
    const recorded=read.results.filter(r=>r.evidence);
    if (!Array.isArray(facts) || facts.length!==recorded.length) return false;
    return checks.every((check,i)=>{
      const r=read.results[i];
      if (['technical','diagnostic'].includes(check.kind)) return true;
      const n=recorded.indexOf(r), f=facts[n];
      return r?.status==='passed' && r.result_id===check.id && r.verification_actor==='codex' &&
        equal(r.expected,check.expected) && r.assertion?.passed===true && r.assertion.excerpt?.length &&
        Object.entries(trace).every(([k,v])=>equal(r.assertion[k],v)) &&
        equal(r.evidence,{file,sha256:digest,pointer:'/'+n+'/value'}) &&
        f?.run_id===run_id && f.case_id===item.case_id && f.branch_id===item.branch_id &&
        f.attempt_id===item.attempt_ref && f.step_id===step.step_id && f.id===check.id &&
        f.object_id===object && f.case_plan_sha256===step.case_plan_sha256 &&
        f.source_branch_id===step.case_binding?.branch_id && f.verification_actor==='codex' &&
        f.strategy==='explore-chrome' && f.ready===true && f.area===check.area &&
        f.label===(check.target??check.label) && Object.hasOwn(f,'value') &&
        equal(f.value,r.actual) && equal(f.assertion,r.assertion);
    });
  } catch {return false;}
}

// A direct case call cannot spend a dependent write before its handoff.
// Use the same retained serial records as the batch publisher.
async function checkDependencies(options,plan,index) {
  const {output,plan_sha256}=options;
  const load=async file=>{
    const path=join(output,file);
    try {return (await lstat(path)).isFile() ? JSON.parse(await readFile(path)) : null;}
    catch {return null;}
  };
  const start=await load('.batch-start.json');
  if (!equal(start,{run_id:plan.run_id,plan_sha256})) return false;
  const ready=new Set();
  for (const [i,item] of plan.cases.slice(0,index-1).entries()) {
    const {proof,result}=await load('transfer-'+(i+1)+'.json') ?? {};
    if (!proof || !result || proof.packet_id!==item.packet_id ||
        ['case_id','attempt_ref','branch_id'].some(k=>proof[k]!==item[k] || result[k]!==item[k]) ||
        options.transferDigests && sha(JSON.stringify({proof,result}))!==options.transferDigests[i]) continue;
    const stamps=['started_at','actions_started_at','actions_ended_at','ended_at'].map(k=>Date.parse(proof[k]));
    if (result.reason || proof.login_verified!==true || proof.login_retained!==true || proof.session_invalid ||
        !Number.isInteger(proof.current?.windowId) || !equal({...result.binding,windowId:proof.current.windowId},proof.current) ||
        stamps.some((at,n)=>!Number.isFinite(at) || n && at<stamps[n-1]) ||
        !item.depends_on.every(id=>ready.has(id)) || !Array.isArray(result.steps) ||
        result.steps.length!==item.steps.length) continue;
    let usable=true;
    for (const [n,step] of item.steps.entries()) {
      const row=result.steps[n];
      if (row?.step_id!==step.step_id || !row.action_receipt_ref ||
          !equal(row.readback?.binding,result.binding) ||
          !(row.status==='passed' || row.status==='failed' && step.display_only && row.guard_after) ||
          (step.write_guard && (!Array.isArray(row.guard_after?.changed) || reason(row.guard_after))) ||
          !(step.target?.strategy==='semantic'
            ? await nativeDependency(options,plan.run_id,item,i+1,result.binding,step,row)
            : row.readback?.verification_actor==='playwright')) {
        usable=false;
        break;
      }
    }
    if (usable) ready.add(item.packet_id);
  }
  return plan.cases[index-1].depends_on.every(id=>ready.has(id));
}

// Load the reserved original for either entry. Never execute a caller's expanded
// step list. The private per-case context is created only by this adapter.
async function runReserved(options,execute,runGuardedReads,singleStep) {
  const {output,caseIndex,plan_sha256,bound} = options;
  const raw = await readFile(join(output,'chrome-plan.json'));
  const approval = JSON.parse(await readFile(join(output,'.chrome-plan-approval.json'),'utf8'));
  const plan = JSON.parse(raw.toString('utf8'));
  if (sha(raw)!==plan_sha256 || approval.plan_sha256!==plan_sha256 ||
      approval.run_id!==plan.run_id || !plan.approval_ref || approval.approval_ref!==plan.approval_ref)
    throw Error('E_CHROME_PLAN_APPROVAL');
  require('../../ui-test/scripts/observer/chrome_checks.cjs').checkChromePlan(plan);
  const current = plan.cases ? Number.isSafeInteger(caseIndex) && plan.cases[caseIndex-1] :
    caseIndex===undefined && plan;
  if (!current || (current.target_url ?? plan.target_url)!==bound.binding.url ||
      bound.frame && !singleStep?.verify.frame)
    throw Error('E_CHROME_PLAN_CASES');
  if (singleStep && (plan.cases || !equal(current.steps,[singleStep]) || current.stopped_before!=null))
    throw Error('E_CHROME_PLAN_APPROVAL');
  if (plan.cases && current.depends_on?.length && !await checkDependencies(options,plan,caseIndex)) {
    if (options.batchOrigin && !options.resume) return {dependency_blocked:true};
    throw Error('E_CHROME_CASE_DEPENDENCY');
  }
  const result = {binding:bound.binding,steps:[]};
  if (plan.cases?.some(c=>c.linked_call && c.linked_call.packet_id===current.packet_id))
    throw Error('E_CHROME_LINK_ORDER');
  if (!current.linked_call) checkPlan(current.steps);
  const context = {
    identity:{run_id:plan.run_id,case_id:current.case_id,branch_id:current.branch_id,attempt_id:current.attempt_ref},
    history:[],pendingWrites:new WeakMap(),
    async authorized() {
      try {
        const file=await readFile(join(output,'chrome-plan.json'));
        const now=JSON.parse(await readFile(join(output,'.chrome-plan-approval.json'),'utf8'));
        return !options.signal?.aborted && sha(file)===plan_sha256 && equal(approval,now);
      } catch {return false;}
    },
    async reserve(step,operation,identity) {
      // Independent of run, attempt and step names. An uncertain handoff
      // consumes the same allowance as a successful one.
      const name = step.target.name;
      const key = sha(JSON.stringify([plan.approval_ref,identity,operation,name]));
      const claim = {run_id:plan.run_id,step_id:step.step_id,operation,plan_sha256};
      if (step.verify?.write) {
        const {reserveEffect}=require('./linked_recovery.cjs');
        await reserveEffect(output,plan.approval_ref,step,claim,key);
      }
      await writeFile(join(dirname(output),'.chrome-'+key+'.json'),JSON.stringify(claim),{flag:'wx'});
      return key;
    },
  };
  if (current.linked_call) {
    const {runLinked}=require('./linked_case.cjs');
    return runLinked({plan,caseIndex,context,bound,result,options,run:async(item,steps,index,record)=>{
      await runSegment({...item,steps},{...options,caseIndex:index},context,record,execute,runGuardedReads);
    }});
  }
  if (current.read_guard && !singleStep && current.steps.every(s=>s.action==='read'))
    return runGuardedReads({...options,readContext:context,
      plan:{...current,target_url:current.target_url??plan.target_url}});
  if (current.steps.some(step=>Object.hasOwn(step,'navigation_recovery')))
    return navigate(current,options,context,execute,result);
  return runSegment(current,options,context,result,execute,runGuardedReads);
}

async function runSegment(current,options,context,result,execute,runGuardedReads) {
  const {bound}=options;
  for (const step of current.steps) {
    if (step.step_id===current.stopped_before) {
      if (!result.steps.length) delete result.binding;
      result.reason='到达原计划停点 '+step.step_id;
      break;
    }
    if (current.read_guard && step.action==='read') {
      // Preserve the existing before/after object check and display-only rule.
      const read=await runGuardedReads({...options,readContext:context,plan:{...current,steps:[step],
        target_url:bound.binding.url,stopped_before:null}});
      result.steps.push(...read.steps);
      if (read.reason) {result.reason=read.reason;break;}
      context.previous={step,row:read.steps[0]};
      continue;
    }
    const row = await execute({...options,step},context);
    result.steps.push(row);
    if (row.capture_pause) { result.reason=row.capture_pause;break; }
    if (row.status!=='passed') {result.reason=row.reason;break;}
    if (step.write_guard) {
      const issue=reason(row.guard_after);
      if (issue) {
        result.reason=issue+'与批准成果不符或缺少核验，停止后续写入';
        break;
      }
      context.history.push(step.write_guard.records.selector);
    }
    context.previous = {step,row};
  }
  return result;
}

// Runs only in the bound document. Store no page text outside the declared
// field, button and required result. A pre-existing result cannot prove refresh.
function inspectQuery({target,expected}) {
  const visible = node=>node.checkVisibility({opacityProperty:true,visibilityProperty:true}) &&
    !node.closest('[hidden],[inert],[aria-hidden="true"]') && node.getClientRects().length;
  const nodes = (root,selector)=>[...root.querySelectorAll(selector)].filter(visible);
  const name = node=>node.getAttribute('aria-label')?.trim() ||
    (node.getAttribute('aria-labelledby') || '').split(/\s+/).map(id=>document.getElementById(id))
      .filter(el=>el && visible(el)).map(el=>el.innerText.trim()).join(' ') ||
    [...(node.labels||[])].filter(visible).map(el=>el.innerText.trim()).join(' ') || node.innerText.trim();
  const areas = nodes(document,'form,section,fieldset,[role="search"],[role="region"]')
    .filter(el=>name(el)===target.scope || nodes(el,':scope > :is(h1,h2,h3,h4,legend)').some(h=>name(h)===target.scope));
  if (areas.length!==1) return null;
  const [area]=areas;
  const fields=nodes(area,'input:not([type]),input[type="text"],textarea').filter(el=>name(el)===target.field);
  const buttons=nodes(area,'button,[role="button"]').filter(el=>name(el)===target.name);
  if (fields.length!==1 || buttons.length!==1 || fields[0].readOnly ||
      [...fields,...buttons].some(el=>el.matches(':disabled') || el.closest('[aria-disabled="true"]'))) return null;
  const matches=nodes(area,'p,output,span,div,[role="status"]').filter(el=>el.innerText.trim()===expected);
  const leaf=matches.filter(el=>!matches.some(other=>other!==el && el.contains(other)));
  return {field:name(fields[0]),button:name(buttons[0]),value:fields[0].value,
    condition:leaf.length===1 ? leaf[0].innerText.trim() : null,ambiguous:leaf.length>1};
}

async function until(timeout,read) {
  const end=performance.now()+timeout;
  do {
    const value=await read();
    if (value) return value;
    await delay(Math.min(50,Math.max(0,end-performance.now())));
  } while (performance.now()<end);
  return null;
}

async function runActions({step,bound,call,capabilities,context,row,findTarget,lines}) {
  const {binding}=bound;
  const {pageId}=binding;
  const {target,verify}=step;
  const query=target.strategy==='query';
  const resultTarget=query ? target.result : target;
  const operations=query ? ['fill','check','click','wait'] : ['click','inspect'];
  const stop=(reason,status='blocked')=>Object.assign(row,{status,reason});
  const proof=(status,actual_result,actual)=>({binding,verification_actor:'playwright',status,actual_result,actual});
  row.subactions=[];
  if (!context || step.action!=='click' || step.max_actions!==1 || !equal(step.allowed_actions,operations) ||
      step.risk_level!=='r2-ui-write-test' || resultTarget?.strategy!=='row')
    return stop('缺少已保留的原步骤或动作授权不相符');
  if (!capabilities.has('click') || !capabilities.has('take_snapshot') || query && !capabilities.has('fill'))
    return stop('宿主未提供本步所需的 MCP 操作');
  const child=(operation,name,locator)=> {
    const dispatch=operation==='fill' || operation==='click';
    const sub={parent_step_id:step.step_id,sequence:row.subactions.length+1,operation,
      scope:target.scope,target:name,actor:dispatch?'chrome-devtools-mcp':'playwright',
      tool:dispatch?operation:'readback',dispatched:false,...(locator && {locator})};
    row.subactions.push(sub);
    return sub;
  };
  let pending;
  async function send(sub,args) {
    sub.claim=await context.reserve(step,sub.operation,row.source.values);
    pending=sub;
    sub.dispatched=true;
    if (sub.operation==='click') Object.assign(row,{action_tool:'click',locator:sub.locator});
    const answer=await call(sub.operation,args);
    if (answer?.ref) {
      sub.action_receipt_ref=answer.ref;
      if (sub.operation==='click') row.action_receipt_ref=answer.ref;
    }
    if (answer?.outcome==='not-dispatched') {
      sub.dispatched=false;
      pending=null;
      return stop('宿主确认未派发');
    }
    if (!answer?.ref || answer.error) return stop('操作已发起，回执未知，停止重试','unknown');
  }
  try {
    const original=await bound.actionCandidates(resultTarget);
    const values=original.source;
    row.source={region:resultTarget.source,fields:resultTarget.fields,values,binding,verification_actor:'playwright'};
    if (!values || resultTarget.fields.some(({expected},i)=>!values[i] || ['—','–','-'].includes(values[i]) ||
        expected!==undefined && expected!==values[i]))
      return stop('前序原件缺少必要业务信息或状态不符，请核实本轮身份');
    const column=name=>values[resultTarget.fields.findIndex(f=>f.column===name)];
    if (query) {
      const value=column(target.field);
      if (!value) return stop('前序原件缺少查询值');
      const expected=verify.query.text.replace('{value}',()=>value);
      const scan=async()=>bound.queryView(target,expected);
      const locate=async(role,name)=>{
        const snapshot=await call('take_snapshot',{pageId,verbose:true});
        if (!snapshot?.ref || snapshot.error || typeof snapshot.text!=='string') return null;
        const hit=findTarget(snapshot.text,{role,name});
        if (!hit || !equal((await bound.actionCandidates(resultTarget)).source,values)) return null;
        const view=await scan();
        if (!view || view.ambiguous || view.field!==target.field || view.button!==target.name) return null;
        return {view,locator:{strategy:'query',pageId,...hit,snapshot_receipt_ref:snapshot.ref,
          basis:target.scope+' / '+name+' ← '+resultTarget.source+' / '+target.field}};
      };
      const field=await locate('textbox',target.field);
      if (!field) return stop('当前范围内无法唯一核实输入控件或前序身份');
      const fill=child('fill',target.field,field.locator);
      fill.value=value;
      if (await send(fill,{pageId,uid:field.locator.uid,value})) return row;
      const check=child('check',target.field);
      const actual=await scan();
      const correct=actual?.value===value;
      fill.readback=check.readback=proof(correct?'passed':'failed',correct?'已核实填入值':'填入值未通过同页核验',actual);
      pending=null;
      if (!correct) return stop('填入值未通过同页核验','failed');
      const button=await locate('button',target.name);
      if (!button || button.view.value!==value || button.view.condition===expected)
        return stop('当前查询入口、条件或刷新前基线无法确认');
      const click=child('click',target.name,button.locator);
      click.before=button.view;
      if (await send(click,{pageId,uid:button.locator.uid})) return row;
      const wait=child('wait',resultTarget.scope);
      const refreshed=await until(verify.query.timeoutMs,async()=>{
        const current=await scan();
        if (current?.condition!==expected || current.value!==value) return null;
        const list=await bound.actionCandidates(resultTarget);
        if (!equal(list.source,values) || list.rows.filter(r=>equal(r,values)).length!==1) return null;
        return {condition:current.condition,value,rows:list.rows};
      });
      row.readback=click.readback=wait.readback=proof(refreshed?'passed':'blocked',
        refreshed?'已核实刷新条件和唯一业务行':'未证明本次刷新和唯一业务行',refreshed);
      if (!refreshed) return stop(row.readback.actual_result);
      row.status='passed';
      return row;
    }
    const previous=context.previous;
    if (!previous || previous.step.step_id!==step.from_step || !equal(previous.step.target.result,target) ||
        !equal(previous.row.source?.values,values)) return stop('本轮查询与当前操作身份不一致');
    const id=column(verify.dialog.column);
    if (!id || await bound.dialogView()!==null) return stop('确认对象缺失或页面已存在弹窗');
    row.target_evidence={target,attempts:[]};
    const {locator,reason}=await resolveButton({bound,step,call,evidence:row.target_evidence,
      arm:async()=>{},cancel:async()=>{},lines});
    if (!locator || !equal(locator.identity,values)) return stop(reason || '派发前前序身份变化');
    const click=child('click',target.name,locator);
    if (await send(click,{pageId,uid:locator.uid})) return row;
    const inspect=child('inspect',verify.dialog.column);
    const expected=verify.dialog.text.replace('{value}',()=>id);
    const actual=await until(verify.dialog.timeoutMs,()=>bound.dialogView());
    const match=actual===expected;
    row.confirmation={actual,expected,identity_verified:match,authorized:false,confirm_count:0};
    const status=match?'blocked':'unknown';
    const message=match?'已点击一次并核实确认对象，未获确认授权，停在弹窗':'未核实同一对象的确认弹窗，禁止重提';
    row.readback=click.readback=inspect.readback=proof(status,message,actual);
    return stop(message,status);
  } catch(error) {
    if (error.code==='EEXIST') return stop('本授权已预留或使用过该动作，禁止重提');
    return pending ? stop('已可能派发，未完成独立回读，禁止重提','unknown') : stop('无法安全核对当前页面或保留动作次数');
  }
}

module.exports={runReserved,observationDigest,isCompound,runActions,inspectQuery};

// Only a named follow-up to a specific failed navigation on the original document.
async function navigate(plan,options,context,execute,result) {
  const {steps}=plan,{bound}=options;
  const [first,second]=steps,rule=second?.navigation_recovery;
  const initial=first.verify.visible,recovery=second?.verify.visible;
  if (steps.length!==2 || !rule || first.navigation_recovery || rule.from_step!==first.step_id ||
      !rule.object?.selector || !rule.object.text || !initial || !recovery ||
      steps.some(s=>s.action!=='click'||s.risk_level!=='r0-read-only'||s.max_actions!==1||
        s.target?.strategy!=='snapshot'||s.target.role!=='button'||s.value||s.write_guard||isCompound(s)||
        !equal(Object.keys(s.verify),['visible'])||!s.verify.visible.before_text||s.verify.visible.require_change!==true) ||
      first.target.name===second.target.name || initial.selector!==recovery.selector || initial.text!==recovery.text ||
      new Set([initial.before_text,recovery.before_text,initial.text]).size!==3) throw Error('E_CHROME_NAVIGATION');
  context.navigation=true;
  const check=()=>bound.assertBefore({selector:rule.object.selector,before_text:rule.object.text});
  for (const step of steps) {
    if (step.step_id===plan.stopped_before) {result.reason='到达原计划停点';break;}
    let before;
    try {before=await check();} catch {result.reason='未能核实原导航对象，停止后续操作';break;}
    if (!await context.authorized()) {result.reason='原导航授权已失效';break;}
    const row=await execute({...options,step},context);
    result.steps.push(row);
    row.guard_before=before;
    try {row.guard_after=await check();} catch {
      if (row.status==='passed') {
        row.readback.status=row.status='blocked';
        row.reason='回读后未能确认原导航对象';
      }
      result.reason=row.reason;break;
    }
    if (row.capture_pause) { result.reason=row.capture_pause;break; }
    const page=row.readback?.page_result;
    if (step!==first) break;
    const doc={url:bound.binding.url,timeOrigin:bound.binding.timeOrigin};
    if (row.status!=='failed' || !row.action_receipt_ref || page?.cause!=='mismatch' ||
        page.actual!==recovery.before_text || !equal(row.readback.document,{before:doc,after:doc})) {
      result.reason=row.reason||'首次导航未出现获准恢复的异常，未执行恢复';
      break;
    }
  }
  if (!result.steps.length) delete result.binding;
  return result;
}
