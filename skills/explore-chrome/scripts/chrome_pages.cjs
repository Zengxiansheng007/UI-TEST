'use strict';
const {readFileSync}=require('node:fs');
const {join}=require('node:path');
const {createHash}=require('node:crypto');
const {isDeepStrictEqual:equal}=require('node:util');

// Derive ownership from the same frozen plan for case, batch, linked
// segments and direct step entry. A tool callback cannot choose its owner.
function pageCollector({output,plan_sha256,caseIndex,bound,step,reviewPage,repairPage}) {
  if (!output || !plan_sha256) return;
  let owner,protect,originalOnly;
  try {
    const raw=readFileSync(join(output,'chrome-plan.json'));
    const approval=JSON.parse(readFileSync(join(output,'.chrome-plan-approval.json')));
    const plan=JSON.parse(raw);
    const item=plan.cases?plan.cases[caseIndex-1]:plan;
    if (createHash('sha256').update(raw).digest('hex')!==plan_sha256 ||
        approval.plan_sha256!==plan_sha256 || approval.run_id!==plan.run_id ||
        (item.target_url??plan.target_url)!==bound.binding.url ||
        !item.steps.some(s=>equal(s,step))) return;
    const {case_id,branch_id,attempt_ref}=item;
    const index=item.steps.findIndex(s=>equal(s,step));
    originalOnly=[step,item.original_case?.steps?.[index]].some(s=>s?.evidence_required==='original-page');
    protect=!!item.linked_call || plan.cases?.some(c=>c.linked_call?.packet_id===item.packet_id) ||
      item.steps.slice(index+1).some(s=>s.action!=='read');
    owner={stage:'explore-chrome',run_id:plan.run_id,case_id,branch_id,attempt_ref,step_id:step.step_id};
  } catch { return; }
  const {poc}=bound;
  const masks=poc?[]:step.maskSelectors??[];
  const pages=[];
  let immediate;
  async function collect(point,observation,{row,reveal,missingReason}={}) {
    const object_ref=[step.business_object,step.verify.response?.object?.value,row?.locator?.choice?.name,
      step.target?.name,step.target?.heading,step.intent].find(v=>typeof v==='string' && v.trim());
    const image={...owner,...(poc && {poc:poc.scope}),point,observation,object_ref,full_page:point!=='locator',support:point==='locator'?'context':'direct',
      moment_ref:reveal?'after-scroll':point,role:['ordinary','locator'].includes(point)?'ordinary':'key',
      caption:[object_ref,point,observation].join(' · '),requested_at:new Date().toISOString()};
    // Protect an indispensable original only while a subsequent action can destroy it.
    const unique=originalOnly && (point==='pre_submit' || (protect && !!row && !['timeout','unknown','blocked'].includes(point)));
    const original=await require('./onsite.cjs').collect({
      image,images:pages,reviewPage,repairPage,readback:row?.readback,protect:unique,
      rule:row?.status==='passed' && !originalOnly && !bound.frame ? step.revisit:undefined,
      url:bound.binding.url,masks,reveal,
      readFields:fields=>bound.writeSnapshot(fields),
      take:(entry,review)=>!bound.capturePage ?
        Object.assign(entry,{missing_reason:'未提供同页整页采集能力'}) : bound.capturePage(output,entry,{reveal,masks,missingReason,
        review,requireReview:originalOnly || !!entry.repair_of})});
    if (original.onsite?.decision==='pause') {
      if (row) row.capture_pause='整页待补，保留本例唯一现场，停止后续动作';
      return false;
    }
  }
  return {
    viewport:()=>collect('locator',poc?'动作前本地业务视口，仅作定位参考':'动作前本地脱敏视口，与 MCP 定位原件分开'),
    before:()=>collect('pre_submit','提交前'),
    returned() {
      // Do not shift the time of action return or consume the readback deadline.
      immediate=collect('receipt','操作返回时画面，回执内容待核对');
    },
    async finish(row,interrupted) {
      await immediate;
      const timeout=row.feedback?.coverage?.termination==='timeout';
      const point=row.status==='unknown'?'unknown':timeout?'timeout':row.status==='failed'?'failure':
        row.status!=='passed'?'blocked':step.verify.write?'final':step.action==='read'?'query':'ordinary';
      const actual=row.readback?.actual_result || row.reason || step.intent;
      await collect(point,actual,{row,missingReason:interrupted?'原生弹框中断页面取证':undefined});
      if (!row.capture_pause && row.status==='passed' && step.reveal)
        await collect(point,actual,{row,reveal:step.reveal});
      row.pages=pages;
    }
  };
}
module.exports={pageCollector};
