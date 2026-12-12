'use strict';

// Playwright runs this whole read in one document evaluation. Only approved
// visible fields leave the page. Keep significant whitespace in business data.
function inspectFields(selectors) {
  return Object.fromEntries(Object.entries(selectors).map(([key,selector])=>{
    const nodes=document.querySelectorAll(selector);
    const el=nodes[0];
    const visible=nodes.length===1 && el.checkVisibility({opacityProperty:true,visibilityProperty:true})
      && el.getClientRects().length && !el.closest('[hidden],[inert],[aria-hidden="true"]');
    return [key,visible?el.innerText:null];
  }));
}

const {isDeepStrictEqual:equal}=require('node:util');
const {validWrite}=require('./write_result.cjs');
const text=value=>typeof value==='string' && value.trim().length>0;
const labels={object:'对象',content:'正文',audience:'受众',permission:'授权',state:'状态',
  attachments:'附件',records:'写入记录',display:'展示'};

// Guarded rows must independently bind both the authorized ID and
// the state. A missing/optional identifier is unsafe for a chained effect.
function guardedTarget(target,guard) {
  if (target.strategy==='snapshot') return text(target.selector);
  if (target.strategy!=='row' || !text(target.scope) || !text(target.source) ||
      !Array.isArray(target.fields) || guard.object?.text===guard.state?.text) return false;
  const required=target.fields.filter(f=>f && !f.optional);
  return [guard.object?.text,guard.state?.text].every(value=>text(value) &&
    required.filter(f=>f.expected===value).length===1);
}

function checkPlan(steps) {
  if (!steps.some(s=>Object.hasOwn(s,'write_guard')) && steps.filter(s=>s.verify?.write).length<2) return;
  const reject=()=>{throw Error('E_CHROME_WRITE_CHAIN');};
  const targets=new Set(),records=new Set();
  let prior;
  for (const step of steps) {
    if (step.action==='read' && !Object.hasOwn(step,'write_guard') && !Object.hasOwn(step.verify,'write'))
      continue;
    const guard=step.write_guard;
    if (!guard || !step.verify?.write || !validWrite(step) || step.risk_level!=='r2-ui-write-test' ||
        step.max_actions!==1 || !guardedTarget(step.target,guard) || !text(step.target.name) || step.verify.frame || step.from_step || step.allowed_actions ||
        !['accepted','sent','delivered'].includes(step.verify.write.level) ||
        ['object','content','audience','state','permission','records'].some(key=>!guard[key]) ||
        Object.entries(guard).some(([k,f])=>!Object.hasOwn(labels,k) || !text(f?.selector) || !text(f.text) ||
          Object.keys(f).length!==(k==='state'?3:2)) ||
        guard.object.text!==step.verify.response.object.value || guard.records.text===guard.object.text ||
        !text(guard.state.after) || guard.state.after===guard.state.text ||
        new Set(Object.values(guard).map(f=>f.selector)).size!==Object.keys(guard).length ||
        targets.has(step.target.name) || records.has(guard.records.selector)) reject();
    if (prior && (prior.state.after!==guard.state.text || prior.state.selector!==guard.state.selector ||
      ['object','content','audience','attachments'].some(k=>!equal(prior[k],guard[k])))) reject();
    targets.add(step.target.name);
    records.add(guard.records.selector);
    prior=guard;
  }
}

async function checkFields(bound,step,history,after=false) {
  const guard=step.write_guard;
  const fields=Object.fromEntries(Object.entries(guard).filter(([key])=>after?key!=='permission':key!=='display'));
  const id=guard.object.text;
  if (after) {
    fields.state={...guard.state,text:guard.state.after};
    fields.records={...guard.records,text:id};
  }
  for (const [index,selector] of history.entries()) fields['prior_'+index]={selector,text:id};
  const selectors=Object.fromEntries(Object.entries(fields).map(([key,field])=>[key,field.selector]));
  let actual;
  try {actual=await bound.writeSnapshot(selectors);} catch {actual=null;}
  const changed=Object.keys(fields).filter(key=>actual?.[key]!==fields[key].text);
  return {actual,verification_actor:'playwright',binding:bound.binding,changed};
}

function reason(check) {
  return check.changed.filter(k=>k!=='display').map(k=>labels[k]??'前序记录').join('、');
}

module.exports={inspectFields,checkFields,checkPlan,reason};
