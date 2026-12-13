'use strict';
const {readFileSync}=require('node:fs');
const {join}=require('node:path');
const {createHash}=require('node:crypto');
const {isDeepStrictEqual:equal}=require('node:util');

// Derive ownership from the same frozen plan for case, batch, linked
// segments and direct step entry. A tool callback cannot choose its owner.
function pageCollector({output,plan_sha256,caseIndex,bound,step}) {
  if (!output || !plan_sha256) return;
  let owner;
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
    owner={stage:'explore-chrome',run_id:plan.run_id,case_id,branch_id,attempt_ref,step_id:step.step_id};
  } catch { return; }
  const pages=[];
  let immediate;
  async function collect(point,observation,{row,reveal,missingReason}={}) {
    const object_ref=[step.business_object,step.verify.response?.object?.value,row?.locator?.choice?.name,
      step.target?.name,step.target?.heading,step.intent].find(v=>typeof v==='string' && v.trim());
    const image={...owner,point,observation,object_ref,full_page:point!=='locator',support:point==='locator'?'context':'direct',
      moment_ref:reveal?'after-scroll':point,role:['ordinary','locator'].includes(point)?'ordinary':'key',
      caption:[object_ref,point,observation].join(' · '),requested_at:new Date().toISOString()};
    pages.push(image);
    if (missingReason || !bound.capturePage) {
      image.missing_reason=missingReason || '未提供同页整页采集能力';
      return;
    }
    try { await bound.capturePage(output,image,{reveal,masks:step.maskSelectors??[]}); }
    catch { image.missing_reason='无法保存本步同页原图'; }
  }
  return {
    viewport:()=>collect('locator','动作前本地脱敏视口，与 MCP 定位原件分开'),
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
      if (row.status==='passed' && step.reveal)
        await collect(point,actual,{row,reveal:step.reveal});
      row.pages=pages;
    }
  };
}
module.exports={pageCollector};
