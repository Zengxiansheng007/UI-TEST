'use strict';
const fs=require('node:fs');
const {join,dirname}=require('node:path');
const {isDeepStrictEqual:equal}=require('node:util');
const {createHash}=require('node:crypto');
const {caseCapture}=require('./stage_capture.cjs');
const {runPageSteps}=require('./page_actions.cjs');
const hash=value=>createHash('sha256').update(JSON.stringify(value)).digest('hex');
const text=value=>typeof value==='string' && !!value.trim();
const fail=()=>{throw Error('E_MIDSCENE_LINK');};
const exclusive=(file,data)=>fs.writeFileSync(file,JSON.stringify(data),{flag:'wx',flush:true});

// Project the original selected steps for the suite's common call, effect and
// recovery checks. The SDK still locates its own target from the business prompt.
function linkedPlan(cases,runId,shared) {
  const [outer,child]=cases;
  const link=outer.linked_call;
  if (!link || !child || !text(outer.approval_ref) || !text(outer.target_url) ||
      !equal(child.session_guard,outer.session_guard) || !equal(child.target_url,outer.target_url) ||
      child.approval_ref!==outer.approval_ref || link.packet_id!==child.packet_id ||
      new Set(cases.map(c=>c.id)).size!==cases.length || new Set(cases.map(c=>c.packet_id)).size!==cases.length ||
      cases.slice(1).some(c=>c.linked_call!==undefined)) fail();
  const fields=[outer.session_guard,link.object,link.state,link.permission];
  if (fields.some(f=>!text(f?.selector)||!text(f?.text)) || !text(link.state.after) || !text(link.permission.after) ||
      new Set(fields.map(f=>f.selector)).size!==4) fail();
  const plan={run_id:runId,approval_ref:outer.approval_ref,cases:cases.map((c,index)=>{
    if (!text(c.packet_id) || !c.usesStagePage || !c.steps?.length || !Array.isArray(c.dependsOn) ||
        index<2 && c.dependsOn.length) fail();
    const {id,packet_id,session_guard,target_url,approval_ref,linked_call,dependsOn,steps}=c;
    return {case_id:id,branch_id:c.branch_id??id,attempt_ref:c.attempt??'1',packet_id,session_guard,target_url,
      approval_ref,linked_call,depends_on:dependsOn,steps:steps.map(s=>{
        const write=!!s.observe?.write;
        if (!!s.write_guard!==write || write && (index>1 || !equal(s.write_guard.object,link.object) ||
            s.operation!=='aiTap' || s.phase!=='test' || s.takeover || s.interactive || !s.business_target ||
            s.business_target.name!==s.target) || s.confirmation && (!write || index!==1 ||
            ![s.confirmation.selector,s.confirmation.name,s.confirmation.empty_input].every(text)) ||
            s.rebind_to && (s.operation!=='aiTap' || write || !text(s.rebind_to) ||
            new URL(s.rebind_to).origin!==new URL(outer.target_url).origin)) fail();
        return {...s,action:write?'click':s.operation,target:s.business_target,verify:s.observe??{}};
      })};
  })};
  const [a,b]=plan.cases;
  const cut=a.steps.findIndex(s=>s.step_id===link.resume_step);
  const writes=steps=>steps.filter(s=>s.write_guard);
  const before=writes(a.steps.slice(0,cut)), approval=writes(b.steps), after=writes(a.steps.slice(cut));
  if (cut<1 || before.length!==1 || approval.length!==1 ||
      !equal(approval[0].write_guard.state,link.state) ||
      approval[0].write_guard.permission.text!==link.permission.text ||
      approval[0].write_guard.permission.selector!==link.permission.selector ||
      after.length && !equal(after[0].write_guard.permission,{selector:link.permission.selector,text:link.permission.after}))
    fail();
  const effects=[...before,...approval,...after];
  // checkConsent verifies user decisions. Also bind them to the actual guarded
  // transition, independently of the button label or its position in a file.
  if (cases.slice(0,2).some(item=>item.steps.some(s=>s.permission!==undefined))) {
    for (const [i,s] of effects.entries()) {
      const {permission:p,write_guard:g}=s;
      if (!p || p.environment!=='test' || p.entry!==outer.target_url ||
          p.account!==outer.session_guard.text || (p.object?.startsWith('set:')?s.business_object:p.object)!==g.object.text ||
          p.recipients!==g.audience.text || p.count!==1 ||
          !(i===0 ? ['create','publish','submit'].includes(p.effect) :
            i===1 ? p.effect==='approve' : i===2 && p.effect==='send')) fail();
    }
  }
  const buttons=new Set(effects.flatMap(s=>[s.target.name,s.confirmation?.name].filter(Boolean)));
  for (const [itemIndex,item] of plan.cases.entries()) {
    for (const [index,s] of item.steps.entries()) {
      const original=cases[itemIndex].steps[index];
      if (s.autosave && !s.write_guard || s.risk_level==='r3-high-impact' || s.operation==='click' ||
          !s.write_guard && (s.business_target || s.operation==='aiTap' && buttons.has(original.target))) fail();
    }
  }
  require(join(shared,'write_chain.cjs')).checkPlan(effects);
  return structuredClone(plan);
}

// A page reference is stable through a reload. Every actual document has
// its own evidence and must independently pass the current business checks.
const livePages=new WeakMap();
async function pageKey(page) {
  if (page.context().newCDPSession) {
    const cdp=await page.context().newCDPSession(page);
    try {
      const {targetInfo}=await cdp.send('Target.getTargetInfo');
      if (!targetInfo.targetId) fail();
      return targetInfo.targetId;
    } finally {await cdp.detach();}
  }
  if (!livePages.has(page)) livePages.set(page,require('node:crypto').randomUUID());
  return livePages.get(page);
}

async function confirmTarget(page,target,shared,row) {
  if (target.strategy==='snapshot') {
    const button=page.locator(target.selector).and(page.getByRole('button',{name:target.name,exact:true}));
    const count=await page.getByRole('button',{name:target.name,exact:true}).count();
    if (count!==1 || await button.count()!==1 || !await button.isVisible() || !await button.isEnabled()) {
      row.candidate_evidence={name:target.name,count};
      throw Error('ambiguous target');
    }
    return {basis:'唯一可见的授权按钮',name:target.name};
  }
  const {inspectActions}=require(join(shared,'row_target.cjs'));
  const view=await page.evaluate(inspectActions,target);
  const {source,rows,candidates}=view;
  row.candidate_evidence={source,rows,reason:view.reason,
    controls:candidates.map(({owner,association,hit})=>({owner,association,hit}))};
  if (view.reason || !source || target.fields.some((f,i)=>!source[i] ||
      f.expected!==undefined && f.expected!==source[i])) fail();
  const hits=rows.filter(row=>equal(row,source));
  if (hits.length!==1) throw Error('ambiguous target');
  const controls=candidates.filter(c=>c.owner===rows.indexOf(hits[0]) && c.association);
  if (controls.length!==1 || !controls[0].hit) fail();
  return {basis:target.scope+' · '+source.join(' · '),name:target.name,identity:source,
    association:controls[0].association};
}

async function runPair({cases,plan,output,shared,page,PlaywrightAgent,rows,checkpoint,authorize,
    signal,resume,modelService,decision,outputRoot,agentOptions,chooseTarget,midsceneRoot,reviewPage,repairPage,poc}) {
  const {runLinked}=require(join(shared,'linked_case.cjs'));
  const {reserveEffect,latest}=require(join(shared,'linked_recovery.cjs'));
  const {checkFields,inspectFields,reason}=require(join(shared,'write_chain.cjs'));
  const {documentIdentity}=require(join(shared,'chrome_page.cjs'));
  const {agentSource}=require('./stage_monitor.cjs');
  const {run_id,approval_ref}=plan;
  const [outer,child]=plan.cases;
  const cut=outer.steps.findIndex(s=>s.step_id===outer.linked_call.resume_step);
  const ordered=[...outer.steps.slice(0,cut),...child.steps,...outer.steps.slice(cut)];
  const writes=ordered.filter(s=>s.write_guard);
  const plan_sha256=hash([plan,rows.map(r=>r.version),agentSource(PlaywrightAgent,midsceneRoot),agentOptions]);
  const options={output,plan_sha256,signal,resume,caseIndex:1,batchOrigin:run_id};
  const stamp=join(output,'.midscene-linked.json');
  const current=await documentIdentity(page);
  const page_ref=await pageKey(page);
  const binding=resume?JSON.parse(fs.readFileSync(stamp)).binding:{...current,page_ref};
  if (!resume) exclusive(stamp,{binding,plan_sha256});
  const saved=resume?(await latest(options)).result:null;
  if (page_ref!==binding.page_ref || !text(current.url) || !Number.isFinite(current.timeOrigin))
    throw Error('E_MIDSCENE_RESUME');
  let expectedURL=outer.target_url;
  for (const s of ordered.slice(0,saved?.linked.trace.timeline.length??0)) expectedURL=s.rebind_to??expectedURL;
  const context={history:[],binding,pendingWrites:new Map(),
    async authorized(){
      try {
        const original=JSON.parse(fs.readFileSync(stamp));
        return !signal?.aborted && equal(original,{binding,plan_sha256}) &&
          await authorize({run_id,approval_ref,plan_sha256,object:outer.linked_call.object.text,
            step_id:context.active?.step_id})===true;
      }catch{return false;}
    }};
  const bound={binding,async writeSnapshot(selectors) {
    const before=await documentIdentity(page);
    if (before.url!==expectedURL) fail();
    const values=await page.evaluate(inspectFields,selectors);
    if (!equal(before,await documentIdentity(page))) fail();
    return values;
  }};
  async function identity(doc) {
    const fields={session:outer.session_guard};
    const previous=writes[context.history.length-1]?.write_guard;
    if (previous) {
      Object.assign(fields,{object:previous.object,state:{...previous.state,text:previous.state.after},
        content:previous.content,audience:previous.audience});
      if (previous.attachments) fields.attachments=previous.attachments;
      context.history.forEach((selector,i)=>fields['prior_'+i]={selector,text:previous.object.text});
    }
    const actual=await bound.writeSnapshot(Object.fromEntries(Object.entries(fields).map(([k,f])=>[k,f.selector])));
    if (!equal(doc,await documentIdentity(page)) || Object.entries(fields).some(([k,f])=>actual[k]!==f.text)) fail();
    return {actual,document:doc,verification_actor:'playwright'};
  }
  context.guard=async(row,doc,confirming=false)=>{
    const s=context.active;
    const fresh=await identity(doc);
    if (!confirming) row.rebound=fresh;
    if (!await context.authorized()) fail();
    if (s.write_guard) {
      const check=await checkFields(bound,s,context.history);
      row[confirming?'guard_confirmation':'guard_before']=check;
      if (reason(check)) fail();
      if (confirming) {
        const reasonInput=page.locator(s.confirmation.empty_input);
        if (await reasonInput.count()!==1 || !await reasonInput.isVisible() ||
            await reasonInput.inputValue({timeout:1500})!=='') fail();
        row.confirmation_target=await confirmTarget(page,{...s.confirmation,strategy:'snapshot'},shared,row);
        row.confirmation_target.reason_empty=true;
      } else {
        row.business_target=await confirmTarget(page,s.target,shared,row);
        const key=hash([approval_ref,[s.write_guard.object.text],'click',s.target.name]);
        const claim={run_id,step_id:s.step_id,operation:'click',plan_sha256};
        require('./first_consent.cjs').assertCurrent(decision,s.step_id);
        if (decision?.attempt) require('./attempt_binding.cjs').claimEffect(decision.attempt,s.step_id);
        await reserveEffect(output,approval_ref,s,claim,key);
        // Preserve the existing per-button ledger in addition to the shared effect.
        exclusive(join(dirname(output),'.chrome-'+key+'.json'),claim);
        row.claim=key;
      }
    }
    if (!equal(doc,await documentIdentity(page)) || signal?.aborted) fail();
  };
  context.rebind=async(row,url)=>{
    expectedURL=url;
    const now=await documentIdentity(page);
    row.new_document=await identity(now);
    return now;
  };
  context.after=async row=>{
    if (row.interface_result) row.readback={...row.readback,interface_result:row.interface_result};
    const s=context.active;
    if (!s.write_guard || !row.claim || row.native_dialog) return;
    row.guard_after=await checkFields(bound,s,context.history,true);
    const displayFailure=s.display_only===true && s.expect && row.readback?.status==='failed' &&
      row.write_result?.acceptance==='accepted' && row.dispatch_outcome==='returned' &&
      row.interface_result?.matches===1 && row.interface_result.actual===true &&
      Object.values(row.write_result.required??{}).every(value=>value==='passed') && row.status==='failed';
    if (row.status!=='passed' && !displayFailure) return;
    if (reason(row.guard_after)) {
      row.status='unknown';
      row.write_state='write_outcome_unknown';
      row.reason='写入后无法核实 '+reason(row.guard_after)+'，仅只读核对';
      row.actual_result+=' · '+row.reason;
      return;
    }
    if (row.readback?.document?.after && !equal(row.readback.document.after,await documentIdentity(page).catch(()=>null))) {
      row.status='unknown';
      row.write_state='write_outcome_unknown';
      row.reason='写入后文档已变化，需重新核实';
      row.actual_result+=' · '+row.reason;
      return;
    }
    if (row.guard_after.changed.includes('display'))
      row.actual_result+=' · 展示检查不符，保留差异，业务结果已核实';
    if (displayFailure) {
      row.continuation={effect:'accepted',original_status:row.status,
        basis:'展示断言失败，独立回读与自然受理回执一致，接续时复核剩余条件'};
      row.actual_result+=' · '+row.continuation.basis;
    }
    context.history.push(s.write_guard.records.selector);
  };
  const started=new Set();
  const result=await runLinked({plan,caseIndex:1,context,bound,options,result:{binding,steps:[]},
    run:async(item,[s],index,record)=>{
      const selected=cases[index-1],row=rows[index-1];
      if (!started.has(index)) {
        checkpoint('attempt',{...row,status:'running'});
        started.add(index);
      }
      context.active=s;
      const original=selected.steps.find(original=>original.step_id===s.step_id);
      const capture=caseCapture({...row,steps:record.steps},output,selected.maskSelectors,shared,{decision,reviewPage,repairPage,poc});
      await runPageSteps({modelService,decision,outputRoot,page,poc,PlaywrightAgent,steps:[original],agentOptions,chooseTarget,midsceneRoot,
        shared,linked:context,output,original:selected.original_case,
        identity:{run_id:row.run_id,case_id:row.case_id,branch_id:row.branch_id,attempt_id:row.attempt_ref},stop:why=>{record.reason=why;},
        capture:(target,step,moment)=>capture(target,step,moment,step.native_dialog?'原生弹窗阻塞截图':
          selected.captureUnknown===false && moment.point==='unknown'?'未知现场不在取图范围':undefined),
        record:step=>{
          const entry=record.steps.find(r=>r.step_id===step.step_id);
          if (!entry) throw Error('E_MIDSCENE_RECORD');
          Object.assign(entry,structuredClone(step));
        }});
    }});
  const trace=result.linked.trace;
  for (const key of ['call','returned']) {
    const boundary=trace[key];
    if (!boundary) continue;
    boundary.remaining=writes.slice(boundary.claims.length).map(s=>s.step_id);
    boundary.subject=outer.linked_call.object.text;
  }
  if (result.paused) return {paused:true,run_id,output,trace};
  for (const [i,record] of [result,result.linked.result].entries()) {
    const row=rows[i];
    row.steps=record.steps;
    row.status=!row.steps.length?'not-executed':record.reason?'blocked':'observed';
    if (record.reason) row.reason=record.reason;
    const next=cases[i].steps[row.steps.length];
    if (next) row.stopped_before=next.step_id;
    if (row.steps.length) checkpoint('attempt',row);
  }
  return {trace};
}

module.exports={linkedPlan,runPair};
