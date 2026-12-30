'use strict';
const {createHash}=require('node:crypto');
const {join}=require('node:path');
const {readFile,writeFile,readdir}=require('node:fs/promises');
const {openCase,inspect}=require('./chrome_window.cjs');

const sha=data=>createHash('sha256').update(data).digest('hex');
const now=()=>new Date().toISOString();
async function check({output,plan_sha256,packet,packet_sha256,run_id,approval_ref,poc}) {
  const raw=await readFile(join(output,'chrome-plan.json'));
  const approval=JSON.parse(await readFile(join(output,'.chrome-plan-approval.json')));
  const plan=JSON.parse(raw);
  if (!plan.cases?.length || !equal(approval.poc,poc) || sha(raw)!==plan_sha256 || sha(await readFile(packet))!==packet_sha256 ||
      approval.plan_sha256!==plan_sha256 || plan.run_id!==run_id || approval.run_id!==run_id ||
      !approval_ref || approval.approval_ref!==approval_ref || plan.approval_ref!==approval_ref)
    throw Error('E_CHROME_BATCH_AUTHORITY');
  return plan;
}

const equal=require('node:util').isDeepStrictEqual;
const load=async(output,file)=>JSON.parse(await readFile(join(output,file)));
const childJournal=handoff=>require(join(handoff.child_skill,'scripts/linked_recovery.cjs'));

// Reading a retained attempt never opens workflow execution or a page.
async function inspectChromeBatch(handoff) {
  const {output,run_id,plan_sha256}=handoff;
  const raw=await readFile(join(output,'chrome-plan.json'));
  if (sha(raw)!==plan_sha256 || JSON.parse(raw).run_id!==run_id ||
      !equal(await load(output,'.batch-start.json'),{run_id,plan_sha256})) throw Error('E_CHROME_RESUME');
  const plan=JSON.parse(raw);
  const receipt=await load(output,'chrome-receipt.json');
  if (receipt.run_id!==run_id || receipt.plan_sha256!==plan_sha256) throw Error('E_CHROME_RESUME');
  const {budget}=childJournal(handoff);
  const cases=[];
  for (const [i,item] of plan.cases.entries()) {
    const row=receipt.cases[i],proof=receipt.transfers[i];
    if (!equal(await load(output,'transfer-'+(i+1)+'.json'),{proof,result:row})) throw Error('E_CHROME_RESUME');
    const effects=[];
    for (const [j,step] of item.steps.entries()) {
      if (!step.verify?.write) continue;
      const original=row.steps[j],held=await budget(output,plan,step);
      effects.push({step_id:step.step_id,status:original?.status??'not_executed',
        dispatched:original?.dispatch_count??0,claim:original?.claim??held?.key??null,
        remaining:original?.claim||held||original?.dispatch_count?0:null});
    }
    cases.push({packet_id:item.packet_id,attempt_ref:item.attempt_ref,effects,
      remaining_steps:item.steps.slice(row.steps.length).map(s=>s.step_id),reason:row.reason,
      linked_call:proof.linked_call});
  }
  return {run_id,plan_sha256,read_only:true,cases};
}

async function recoverBatch(handoff,plan) {
  const {run_id,output,plan_sha256,packet_sha256}=handoff;
  const files=await readdir(output);
  if (!files.includes('.batch-start.json') || files.includes('chrome-receipt.json') ||
      files.includes('observations.json') ||
      !equal(await load(output,'.batch-start.json'),{run_id,plan_sha256})) throw Error('E_CHROME_RESUME');
  const index=plan.cases.findIndex((_,i)=>!files.includes('transfer-'+(i+1)+'.json'));
  if (!plan.cases[index]?.linked_call) throw Error('E_CHROME_RESUME');
  const {batchOrigin}=await childJournal(handoff).latest({output,caseIndex:index+1,plan_sha256});
  if (!batchOrigin || batchOrigin.packet_sha256!==packet_sha256 ||
      batchOrigin.proof.packet_id!==plan.cases[index].packet_id ||
      batchOrigin.proof.original) throw Error('E_CHROME_RESUME');
  return {index,batchOrigin};
}

// One durable allowance per approved batch, including interruptions and unconfirmed writes.
async function runChromeBatch(options) {
  const {handoff,browser,call,tools,official_guides=[]}=options;
  const {run_id,output,plan_sha256}=handoff;
  if (options.signal?.aborted) throw Error('E_CHROME_INTERRUPTED');
  const plan=await check(handoff);
  require('./observer/chrome_checks.cjs').checkChromePlan(plan);
  const {runChromeCase}=require(join(handoff.child_skill,'scripts/chrome_step.cjs'));
  const resume=options.resume===true ? await recoverBatch(handoff,plan) : null;
  if (!resume) await writeFile(join(output,'.batch-start.json'),JSON.stringify({run_id,plan_sha256}),{flag:'wx'});
  const receipt={run_id,plan_sha256,started_at:resume?.batchOrigin.started_at??now(),official_guides,cases:[],transfers:[]};
  const complete=new Set(), expired=new Set(), protectedScenes=[], transferDigests=[];
  // A called Packet occupies its original manifest slot exactly once. Its
  // attempt belongs inside the caller's interval, never in a second window.
  let called;
  for (const [index,item] of plan.cases.entries()) {
    if (resume && index<resume.index) {
      const {proof,result}=await load(output,'transfer-'+(index+1)+'.json');
      if (proof.packet_id!==item.packet_id || result.reason || !proof.login_retained ||
          result.steps.length!==item.steps.length || result.steps.some(s=>s.status!=='passed'))
        throw Error('E_CHROME_RESUME_PREFIX');
      transferDigests[index]=sha(JSON.stringify({proof,result}));
      receipt.cases.push(result);
      receipt.transfers.push(proof);
      complete.add(item.packet_id);
      continue;
    }
    const recovering=resume?.index===index;
    let seal=false;
    const parent=plan.cases[index-1];
    const isCalled=!!parent?.linked_call && parent.linked_call.packet_id===item.packet_id;
    if (!isCalled) await check(handoff);
    const current={target_url:plan.target_url,...item};
    const {packet_id,case_id,branch_id,attempt_ref,session_guard:guard}=current;
    const proof=recovering?structuredClone(resume.batchOrigin.proof):{packet_id,case_id,branch_id,attempt_ref,started_at:now()};
    const result={case_id,branch_id,attempt_ref,steps:[]};
    receipt.cases.push(result);
    receipt.transfers.push(proof);
    const missing=current.depends_on.filter(id=>!complete.has(id));
    let scene;
    const verifySession=async()=>{
      await scene.bound.assertBefore({selector:guard.selector,before_text:guard.text});
    };
    try {
      seal=true;
      if (isCalled) {
        if (!called) {
          result.reason='未执行，调用者未抵达交接点';
        } else {
          Object.assign(result,called.result);
          const {trace,outer}=called;
          if (result.steps.length) {
            const events=trace.timeline.filter(t=>t.packet_id===packet_id);
            proof.started_at=proof.actions_started_at=events[0].started_at;
            proof.ended_at=proof.actions_ended_at=events.at(-1).ended_at;
            proof.current=outer.current;
            proof.login_verified=true;
            proof.login_retained=!!trace.returned && !trace.returned.changed.includes('session');
            if (trace.returned?.changed.includes('session')) proof.session_invalid=true;
            if (!result.reason && trace.returned?.authorized && !trace.returned.changed.length &&
                outer.login_retained) complete.add(packet_id);
          }
        }
        called=undefined;
        continue;
      }
      if (missing.length) {result.reason='未执行，依赖未满足 '+missing.join('、');continue;}
      if (expired.has(guard.text)) {result.reason='未执行，共享登录失效';continue;}
      if (current.stopped_before===current.steps[0].step_id) {
        result.reason='未执行，已到达批准停点 '+current.stopped_before;continue;
      }
      try {
        scene=await openCase(options,current.target_url,protectedScenes.at(-1),proof,
          recovering ? proof.current : null);
      } catch (error) {
        if (recovering) {seal=false;throw Error('E_CHROME_RESUME_TARGET',{cause:error});}
        proof.limit=/^E_CHROME_[A-Z_]+$/.test(error.message)?error.message:
          /Target.createTarget/.test(error.message)?'E_CHROME_WINDOW_CREATION':'E_CHROME_WINDOW_UNAVAILABLE';
        result.reason='未执行，无法确认独立顶层窗口、原现场或同页目标绑定';
        continue;
      }
      try {
        // Retain original evidence even if the session has expired. The
        // journal checks identity before any resumed work.
        if (!recovering) await verifySession();
        proof.login_verified=true;
      } catch (err) {
        proof.login_verified=false;
        if (err.actual!==undefined) {proof.session_invalid=true;expired.add(guard.text);}
        result.reason='未执行，无法确认登录身份';
        protectedScenes.push(scene);
        continue;
      }
      const checkedCall=async(name,args,markDispatched)=>{
        if (args.pageId!==scene.bound.binding.pageId) throw Error('E_CHROME_PAGE_CHANGED');
        if (!['take_screenshot','take_snapshot'].includes(name)) {
          await check(handoff);
          // A matching native prompt suspends renderer reads. The step checked
          // its frame, message, approved choice and trigger immediately before
          // this call. Keep the batch, page ID and browser-side target checks.
          if (name==='handle_dialog') {
            await inspect(browser,scene,{nativePrompt:true});
          } else {
            await inspect(browser,scene);
            await verifySession();
          }
        }
        markDispatched?.();
        return call(name,args);
      };
      proof.actions_started_at??=now();
      const batchOrigin={proof:structuredClone(proof),started_at:receipt.started_at,packet_sha256:handoff.packet_sha256};
      seal=false;
      const row=await runChromeCase({project:options.project??handoff.project,plan:current,batchOrigin,transferDigests,resume:recovering,signal:options.signal,bound:scene.bound,call:checkedCall,callMarksDispatch:true,tools,
        currentPoc:options.currentPoc,credentialFree:options.credentialFree,
        output,plan_sha256,caseIndex:index+1,reviewPage:options.reviewPage,repairPage:options.repairPage,chooseTarget:options.chooseTarget,host:options.host,locateViewport:options.locateViewport});
      // Only an explicit pre-dispatch refusal can seal an unstarted case.
      // An interrupted or uncertain operation must retain its original journal.
      if (row.dependency_blocked) {
        delete proof.actions_started_at;
        result.reason='未执行，依赖交接原件或断言无法核实';
        seal=true;
        continue;
      }
      if (row.paused) return {run_id,plan_sha256,paused:true,packet_id,attempt_ref,
        timeline:row.linked.trace.timeline};
      seal=true;
      proof.actions_ended_at=now();
      if (row.linked) {
        const {linked,...original}=row;
        proof.linked_call=linked.trace;
        called={...linked,outer:proof};
        Object.assign(result,original);
      } else Object.assign(result,row);
      try {await verifySession();proof.login_retained=true;}
      catch (err) {
        proof.login_retained=false;
        if (err.actual!==undefined) {proof.session_invalid=true;expired.add(guard.text);}
      }
      // The child can stop on a failed postcondition even when the receipt
      // was accepted. Only its verified, display-only exceptions may continue.
      const usable=!row.reason && row.steps.length===current.steps.length && row.steps.every((s,i)=>
        s.status==='passed' || s.status==='failed' && current.steps[i].display_only===true && s.guard_after);
      if (usable && proof.login_retained) complete.add(packet_id);
      if (!usable || !proof.login_retained || recovering) protectedScenes.push(scene);
      if (proof.original) proof.retained_after=await inspect(browser,protectedScenes.find(s=>
        s.bound.binding.targetId===proof.original.targetId));
    } finally {
      proof.ended_at??=now();
      if (seal) {
        const data=JSON.stringify({proof,result});
        await writeFile(join(output,'transfer-'+(index+1)+'.json'),data,{flag:'wx'});
        transferDigests[index]=sha(data);
      }
    }
  }
  receipt.ended_at=now();
  await writeFile(join(output,'chrome-receipt.json'),JSON.stringify(receipt),{flag:'wx'});
  return receipt;
}

module.exports={runChromeBatch,inspectChromeBatch};
