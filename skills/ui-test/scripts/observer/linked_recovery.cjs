'use strict';
const {createHash}=require('node:crypto');
const {join,dirname}=require('node:path');
const {readFile,writeFile,readdir}=require('node:fs/promises');
const hash=bytes=>createHash('sha256').update(bytes).digest('hex');
const exclusive=(file,data)=>writeFile(file,JSON.stringify(data),{flag:'wx',flush:true});

// UI aliases, steps, principals and run IDs cannot renew a business effect.
// Keep the older per-button claim too. A partial reservation is never released.
function effectFile(output,approval,step) {
  const {state}=step.write_guard??{};
  const {object,origin,method,pathname}=step.verify.response;
  const intent=state ? [state.text,state.after] : [origin,method,pathname];
  const key=hash(JSON.stringify([approval,object.value,intent]));
  return join(dirname(output),'.ui-effect-'+key+'.json');
}
async function reserveEffect(output,approval,step,claim,key) {
  // Changing an approval reference does not release an earlier dispatch.
  // Keep the approval-bound receipt for replay of existing attempts.
  await exclusive(effectFile(output,null,step),{...claim,key});
  await exclusive(effectFile(output,approval,step),{...claim,key});
}

const {isDeepStrictEqual:equal}=require('node:util');
const load=async file=>JSON.parse(await readFile(file));
const unavailable=()=>{throw Error('E_CHROME_RESUME');};
const prefix=index=>'.linked-'+index+'-';

async function checkpoint({output,caseIndex,plan_sha256,batchOrigin},result) {
  const position=result.linked.trace.timeline.length;
  const file=join(output,prefix(caseIndex)+position);
  // Write once. An incomplete body or missing seal cannot authorize recovery.
  const data=JSON.stringify({plan_sha256,caseIndex,batchOrigin,result});
  await writeFile(file+'.json',data,{flag:'wx',flush:true});
  await writeFile(file+'.sha256',hash(data),{flag:'wx',flush:true});
}

async function latest({output,caseIndex,plan_sha256}) {
  const name=prefix(caseIndex);
  const files=(await readdir(output)).filter(s=>s.startsWith(name)&&s.endsWith('.json'));
  if (!files.length) unavailable();
  const file=join(output,name+files.length);
  const data=await readFile(file+'.json');
  if (hash(data)!==await readFile(file+'.sha256','utf8')) unavailable();
  const saved=JSON.parse(data);
  if (saved.caseIndex!==caseIndex || saved.plan_sha256!==plan_sha256 ||
      saved.result.linked.trace.timeline.length!==files.length) unavailable();
  return saved;
}

async function closeAttempt({output,caseIndex}) {
  await exclusive(join(output,prefix(caseIndex)+'closed'),{at:new Date().toISOString()});
}

async function budget(output,plan,step) {
  try {return await load(effectFile(output,plan.approval_ref,step));}
  catch(error){if(error.code==='ENOENT')return null;throw error;}
}

// A pending network write can only be cleared by its own positive response.
// Request handles cannot be reconstructed after a disconnect.
function unresolved(result) {
  const {trace,result:other}=result.linked;
  const rows=[...result.steps,...other.steps];
  const late=rows.flatMap(row=>row.technical?.late_responses??[]);
  return rows.some(row=>row.claim && row.readback?.interface_result?.events?.some((event,index)=>
    event.transport==='pending' && event.accepted!==true && !late.some(reply=>
      reply.accepted===true && reply.request_index===index && reply.source_step_id===row.step_id &&
      reply.source_ref?.action_receipt_ref===row.action_receipt_ref && reply.source_ref?.packet_id===
        trace.timeline.find(t=>t.claim===row.claim)?.packet_id)));
}

async function originalClaim(output,key) {
  try {return await load(join(dirname(output),'.chrome-'+key+'.json'));}
  catch (error) {if (error.code==='ENOENT') return null;throw error;}
}

// Re-read state and all receipts together. A changed principal, missing
// allowance or uncertain dispatch blocks the suffix even after a reconnect.
async function restore(options,plan,ordered,context,bound) {
  const {caseIndex,output,plan_sha256}=options;
  const files=await readdir(output);
  if (['chrome-receipt.json','observations.json','transfer-'+caseIndex+'.json',
       prefix(caseIndex)+'closed'].some(name=>files.includes(name))) unavailable();
  const saved=await latest(options);
  const {result}=saved,{trace}=result.linked;
  const count=trace.timeline.length;
  if (!equal(result.binding,bound.binding) || !equal(saved.batchOrigin,options.batchOrigin)) unavailable();
  const completed=ordered.slice(0,count),pending=ordered.slice(count);
  const writes=completed.filter(s=>s.write_guard);
  const remaining=pending.filter(s=>s.write_guard);
  const guard=remaining[0]?.write_guard??writes.at(-1).write_guard;
  const fields={session:plan.cases[caseIndex-1].session_guard,...guard};
  delete fields.display;
  if (!remaining.length) {
    fields.state={...guard.state,text:guard.state.after};
    delete fields.permission;
    delete fields.records;
  }
  writes.forEach(({write_guard:g},i)=>{fields['prior_'+i]={...g.records,text:g.object.text};});
  let actual=null;
  try {
    actual=await bound.writeSnapshot(Object.fromEntries(Object.entries(fields).map(([k,f])=>[k,f.selector])));
  } catch { /* An inaccessible original is not evidence of success. */ }
  const changed=Object.keys(fields).filter(key=>actual?.[key]!==fields[key].text);
  const authorized=await context.authorized();
  const effects=[];
  for(const [i,step] of ordered.entries()) {
    if (!step.write_guard) continue;
    const held=await budget(output,plan,step);
    const spent=await budget(output,{approval_ref:null},step);
    const event=trace.timeline[i];
    const expected=event?.claim;
    const key=hash(JSON.stringify([plan.approval_ref,[step.write_guard.object.text],'click',step.target.name]));
    const original=await originalClaim(output,key);
    const claim={run_id:plan.run_id,step_id:step.step_id,operation:'click',plan_sha256};
    const valid=i<count ? expected===key && equal(held,{...claim,key}) && equal(original,claim)
      : held===null && original===null;
    if (!valid || !equal(held,spent)) changed.push('budget_'+i);
    effects.push({step_id:step.step_id,claim:held?.key??expected??null,remaining:spent||held||original||expected?0:1});
  }
  const failed=result.reason || result.linked.result.reason ||
    (unresolved(result) && '前序自然请求回执未确认') ||
    trace.timeline.some(event=>event.status!=='passed' &&
      !(event.status==='failed' && ordered[event.sequence-1].display_only)) ||
    [...result.steps,...result.linked.result.steps].some(row=>
      row.dispatch_outcome==='unconfirmed' || row.technical?.late_responses?.some(e=>e.accepted!==true));
  const can_continue=authorized && !failed && !changed.length;
  const audit={at:new Date().toISOString(),verification_actor:'playwright',binding:bound.binding,
    actual,changed,authorized,effects,can_continue,after_sequence:count,next_step:pending[0]?.step_id??null};
  (trace.reconciliations??=[]).push(audit);
  await exclusive(join(output,prefix(caseIndex)+count+'.reconciled'),audit);
  if (can_continue) context.history.push(...writes.map(s=>s.write_guard.records.selector));
  else {
    result.reason ||= '中断后只读对账未通过，停止依赖动作，禁止重提。'+
      (failed || (!authorized?'原授权失效':changed.join('、')));
    result.linked.result.reason ||= '关联执行中断，'+result.reason;
    if (!result.linked.result.steps.length) delete result.linked.result.binding;
  }
  return {result,can_continue,count};
}

module.exports={unresolved,reserveEffect,checkpoint,latest,restore,closeAttempt,budget};
