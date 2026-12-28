'use strict';
const {snapshotNode}=require('./snapshot_node.cjs');
const {isDeepStrictEqual:equal}=require('node:util');
const {checkChromeStep}=require('../../ui-test/scripts/observer/chrome_checks.cjs');
const {compareResult}=require('../../ui-test/scripts/observer/result_comparison.cjs');
const {createHash}=require('node:crypto');
const {join,relative,sep,isAbsolute}=require('node:path');
const {writeFile}=require('node:fs/promises');
const hash=v=>createHash('sha256').update(v).digest('hex');
const named=v=>typeof v==='string' && v.trim().length>0;
function requireState(ok,reason='当前快照或页面身份无法核实') {
  if (!ok) throw Object.assign(Error('E_CHROME_NATIVE'),{reason});
}

function tree(snapshot,frame) {
  requireState(!snapshot?.actor || snapshot.actor==='chrome-devtools-mcp');
  requireState(named(snapshot?.text) && named(snapshot.ref) && !snapshot.error);
  const stack=[],nodes=[],ids=new Set();
  for (const line of snapshot.text.split('\n')) {
    const n=snapshotNode(line);
    if (!n) continue;
    requireState(!ids.has(n.uid));
    ids.add(n.uid);
    while (stack.length && stack.at(-1).depth>=n.depth) stack.pop();
    n.parents=[...stack];
    n.children=[];
    n.flags=n.line.replace(/"(?:[^"\\]|\\.)*"/g,'').split(/\s+/);
    for (const parent of stack) parent.children.push(n);
    nodes.push(n);
    stack.push(n);
  }
  // Scope descendant values as well as actionable controls to one document.
  const within=owner=>{
    const visible=nodes.filter(n=>n.role!=='Iframe' && n.parents.findLast(p=>p.role==='Iframe')===owner);
    const allowed=new Set(visible);
    for (const n of visible) {
      n.children=n.children.filter(child=>allowed.has(child));
      if (owner) n.parents=n.parents.slice(n.parents.indexOf(owner)+1);
    }
    return visible;
  };
  if (!frame) return within(undefined);
  const owners=nodes.filter(n=>n.role==='Iframe' && n.name===frame.title);
  const roots=nodes.filter(n=>n.role==='RootWebArea' && n.parents.at(-1)?.role==='Iframe' &&
    n.line.includes(' url='+JSON.stringify(frame.url)));
  requireState(owners.length===1 && roots.length===1 && roots[0].parents.at(-1)===owners[0],
    '框架身份或当前文档不唯一');
  requireState(!disabled(owners[0]),'指定框架不可用');
  const root=roots[0];
  return within(owners[0]).filter(n=>n===root || n.parents.includes(root));

}
const regions=new Set(['region','form','group','main','table','list','dialog','alertdialog','navigation','search','grid','tabpanel','complementary','RootWebArea']);
const visible=n=>![n,...n.parents].some(p=>p.flags.includes('hidden'));
const disabled=n=>[n,...n.parents].some(p=>p.flags.some(f=>['disabled','hidden','inert','obscured'].includes(f)));
function cells(row) {
  return rowCells(row).map(n=>n.name??'');
}
function rowCells(row) {
  return row.children.filter(n=>['cell','gridcell','rowheader'].includes(n.role) &&
    n.parents.findLast(p=>p.role==='row')===row);
}
function belongs(n,target) {
  const path=[...n.parents,n];
  if (target.area && !path.some(p=>regions.has(p.role) && p.name===target.area)) return false;
  const dialog=path.findLast(p=>['dialog','alertdialog'].includes(p.role));
  if (target.dialog && dialog?.name!==target.dialog) return false;
  const row=path.findLast(p=>p.role==='row');
  return !target.row || !!row && rowCells(row).every(visible) && equal(cells(row),target.row);
}
function select(nodes,step) {
  const t=step.target;
  const similar=nodes.filter(n=>n.role===t.role && n.name===t.name);
  const hits=similar.filter(n=>belongs(n,t) && !disabled(n));
  const candidate=n=>({uid:n.uid,role:n.role,name:n.name,
    scope:n.parents.map(p=>[p.role,p.name??'']),row:cells(n.parents.findLast(p=>p.role==='row')??{children:[]})});
  const candidates=similar.map(candidate);
  if (hits.length!==1) return {candidates};
  const [node]=hits;
  const dialog=node.parents.findLast(p=>['dialog','alertdialog'].includes(p.role));
  if (nodes.some(p=>['dialog','alertdialog'].includes(p.role) && !disabled(p)) && !dialog) return {candidates};
  const items=step.action==='select'?node.children.filter(n=>n.role==='option' && n.name===step.value && !disabled(n)):[];
  if (step.action==='select' && (node.role!=='combobox' || items.length!==1))
    return {candidates,menuPending:node.role==='combobox' && items.length===0};
  const {uid,...identity}=candidate(node);
  return {node,candidates,identity,option_uid:items[0]?.uid};
}
async function resolveTarget({step,snapshot,pageId,chooseTarget,row}) {
  const {node,candidates,identity,option_uid}=select(tree(snapshot,step.verify?.frame),step);
  row.candidates=candidates.map(c=>JSON.stringify(c));
  row.candidate_receipt_ref=snapshot.ref;
  requireState(node,'当前区域、整行、弹层或菜单无唯一可用目标，未派发');
  const selected=chooseTarget?await chooseTarget(structuredClone({step,pageId,snapshot,candidates})):
    {uid:node.uid,basis:step.intent+' · '+JSON.stringify(identity)};
  requireState(selected?.uid===node.uid && named(selected.basis),'交互选择与当前业务目标不符，未派发');
  return {strategy:'semantic',uid:node.uid,pageId,basis:selected.basis,identity,option_uid,
    snapshot_receipt_ref:snapshot.ref,snapshot_excerpt:node.line};
}

function fields(nodes,rule) {
  const label=rule.target??rule.label;
  // Verbose MCP repeats the field label under LabelText and the value under
  // generic containers. Static text is only a target for an explicit text check.
  return nodes.filter(n=>visible(n) && n.name===label && (!rule.role || n.role===rule.role) &&
    (rule.attribute==='text' || !['StaticText','text','InlineTextBox'].includes(n.role)) && belongs(n,rule));
}
function observe(nodes,rule) {
  const hits=fields(nodes,rule);
  if (!named(rule.target??rule.label) || !named(rule.area) || hits.length!==1) return;
  const [n]=hits;
  const values=n.children.filter(p=>visible(p) && ['StaticText','text'].includes(p.role));
  const selected=n.children.filter(p=>visible(p) && p.role==='option' && p.flags.includes('selected'));
  const raw=/(?:^|\s)value=("(?:[^"\\]|\\.)*")/.exec(n.line.replace(/^uid=\S+ \S+ "(?:[^"\\]|\\.)*"/,''));
  let value=raw?JSON.parse(raw[1]):undefined;
  if (n.role==='combobox' && selected.length) {
    if (selected.length!==1 || value!==undefined && value!==selected[0].name) return;
    value=selected[0].name;
  }
  if (value===undefined && values.length===1) value=values[0].name;
  if (rule.attribute==='checked' && ['checkbox','radio','switch'].includes(n.role)) value=n.flags.includes('checked');
  if (rule.attribute==='text' && ['text','StaticText'].includes(n.role)) value=n.name;
  if (value===undefined) return;
  const row=n.parents.findLast(p=>p.role==='row');
  const dialog=n.parents.findLast(p=>['dialog','alertdialog'].includes(p.role));
  return {value,label:n.name,area:rule.area,controls:1,role:n.role,
    ...(rule.row && row && {row:cells(row)}),...(rule.dialog && dialog && {dialog:dialog.name}),
    ...(rule.attribute && {attribute:rule.attribute}),
    excerpt:[...new Set([...n.parents,...(rule.row && row?rowCells(row):[]),n,...selected,...values])].map(p=>p.line)};
}
// A host can select the evidence, never override a pinned comparison. Only
// explicitly approved interactive checks accept host-selected snapshot data.
async function reviewed(nodes,check,step,snapshot,pageId,reviewSnapshot) {
  requireState(typeof reviewSnapshot==='function' && named(check.area) && named(check.target) &&
    !check.row && !check.dialog && !check.require_change && !check.selector);
  const answer=await reviewSnapshot({snapshot:structuredClone(snapshot),pageId,
    step:step.step_id,check:structuredClone(check)});
  requireState(answer?.snapshot===snapshot.ref && answer.pageId===pageId &&
    answer.step===step.step_id && answer.id===check.id && named(answer.basis) &&
    ['insufficient','mismatch','confirmed'].includes(answer.verdict));
  if (answer.verdict==='insufficient') return {gap:answer.basis};
  const ids=answer.uids;
  requireState(Array.isArray(ids) && ids.length && ids.length===new Set(ids).size);
  const selected=ids.map(id=>nodes.find(n=>n.uid===id));
  requireState(selected.every(n=>n && visible(n)));
  const judgment=check.attribute==='judgment';
  requireState(!check.attribute || judgment);
  const [primary]=selected;
  const quoted=/\svalue=("(?:[^"\\]|\\.)*")/.exec(primary.line.replace(/^uid=\S+ \S+ "(?:[^"\\]|\\.)*"/,''));
  const value=judgment?answer.verdict==='confirmed':quoted?JSON.parse(quoted[1]):primary.name;
  requireState(named(answer.observed) && (judgment?check.expected===true:
    value===answer.observed && compareResult(value,check.expected,check.compare)===(answer.verdict==='confirmed')));
  requireState(!check.role || primary.role===check.role);
  return {value,label:check.target,area:check.area,controls:1,role:primary.role,
    ...(judgment && {attribute:'judgment'}),excerpt:selected.map(n=>n.line),
    review:{uids:ids,basis:answer.basis,observed:answer.observed}};
}
async function assertions({step,before,after,binding,identity,actionRef,project,output,host,reviewSnapshot,capture}) {
  checkChromeStep(step);
  const nodes=tree(after,step.verify?.frame);
  requireState(!before || after.ref!==before.ref && after.ref!==actionRef,'缺操作后的独立快照');
  const facts=[],results=[];
  const object_id=nativeObject(step);
  const prior=before && tree(before,step.verify?.frame);
  const native_trace={native_version:2,tool:'take_snapshot',execution_ref:after.ref,action_receipt_ref:actionRef,
    ...(capture && {capture}),snapshot_sha256:hash(after.text),before_ref:before?.ref,pageId:binding.pageId,host:{source:host.source,version:host.version}};
  for (const check of step.result_checks) {
    const {id:result_id,expected,source,wait}=check;
    const result={result_id,expected,source,wait,verification_actor:'codex'};
    results.push(result);
    const actual=check.source==='codex-snapshot'?
      await reviewed(nodes,check,step,after,binding.pageId,reviewSnapshot):observe(nodes,check);
    if (actual?.gap) {
      Object.assign(result,{status:'unreadable',reason:actual.gap});
      continue;
    }
    if (check.source==='codex-snapshot' && check.wait==='receipt' &&
        (!prior || prior.some(n=>n.name===actual?.value))) {
      Object.assign(result,{status:'unreadable',reason:'无法排除操作前的同文提示'});
      continue;
    }
    const old=prior && observe(prior,check);
    const feedback=['status','alert','log'].includes(actual?.role);
    if (prior && feedback && !old && fields(prior,check).length) {
      Object.assign(result,{status:'unreadable',reason:'操作前同名提示有歧义，无法证明本次新增'});
      continue;
    }
    if (!actual || (check.require_change && !old) || (old && (check.require_change || ['status','alert','log'].includes(actual.role)) &&
          equal(actual.value,old.value))) {
      Object.assign(result,{status:'unreadable',reason:actual?'旧反馈未变化':'区域或实际值不唯一'});
      continue;
    }
    const passed=compareResult(actual.value,expected,check.compare);
    if (passed===undefined) {
      Object.assign(result,{status:'unreadable',reason:'值无法按原判据比较'});
      continue;
    }
    const assertion={...native_trace,role:actual.role,passed,before:old?.value,excerpt:actual.excerpt,...actual.review};
    const fact={...identity,id:result_id,step_id:step.step_id,object_id,...actual,
      case_plan_sha256:step.case_plan_sha256,source_branch_id:step.case_binding?.branch_id,
      strategy:'explore-chrome',ready:true,verification_actor:'codex',assertion};
    Object.assign(result,{actual:actual.value,ownership:'label',assertion,status:passed?'passed':'mismatch',
      evidence:{pointer:'/'+facts.length+'/value'}});
    facts.push(fact);
  }
  if (facts.length) {
    const data=JSON.stringify(facts),sha256=hash(data);
    const path=join(output,'native-'+sha256+'.json');
    const file=relative(project,path).split(sep).join('/');
    requireState(!isAbsolute(file) && !file.startsWith('../'));
    await writeFile(path,data,{flag:'wx'});
    for (const r of results) if (r.evidence) Object.assign(r.evidence,{file,sha256});
  }
  const business=results.filter((_,i)=>(step.result_checks[i].kind??'business')==='business');
  const mismatch=business.some(r=>r.status==='mismatch');
  const status=mismatch?'failed':business.length && business.every(r=>r.status==='passed')?'passed':'blocked';
  const actual_result=results.map(r=>r.result_id+' · '+(r.reason??String(r.actual))).join('，');
  return {verification_actor:'codex',binding,status,actual_result,results,object_id,native_trace,
    interface_result:{status:'unknown',reason:'未取得可归属接口依据'}};
}

// Read-only hit testing. Never click, focus, scroll or change the DOM here.
function hit(node,expectedText) {
  const doc=node.ownerDocument;
  const identity={url:location.href,timeOrigin:performance.timeOrigin};
  let element=node,r;
  const textTarget=node.nodeType===3 || expectedText!==undefined;
  if (textTarget) {
    // A text UID may resolve to its carrying Element. Never use the box of
    // that whole control as evidence that its selected text is reachable.
    element=node.nodeType===3?node.parentElement:node;
    if (!node.isConnected || element?.nodeType!==1) return {...identity,clear:false};
    const children=Array.from(element.childNodes);
    const leaves=children.filter(n=>n.nodeType===3 && n.textContent.trim());
    const [leaf]=leaves;
    const controls='a[href],button,input,select,textarea,[role=button],[role=link],[tabindex],[contenteditable]';
    if (leaves.length!==1 || !leaf.isConnected || leaf.parentElement!==element ||
        (node.nodeType===3 && leaf!==node) ||
        (expectedText!==undefined && leaf.textContent.trim()!==expectedText.trim()) ||
        children.some(n=>n!==leaf && (n.textContent?.trim() ||
          n.nodeType===1 && (n.matches(controls) || n.querySelector(controls)))))
      return {...identity,clear:false};
    const range=doc.createRange();
    range.selectNodeContents(leaf);
    const rects=Array.from(range.getClientRects()).filter(b=>b.width>0 && b.height>0);
    if (rects.length!==1) return {...identity,clear:false};
    [r]=rects;
  } else r=node.getBoundingClientRect();
  const top=doc.elementFromPoint((r.left+r.right)/2,(r.top+r.bottom)/2);
  return {...identity,clear:element.isConnected && element.checkVisibility({opacityProperty:true,visibilityProperty:true})
    && !element.closest('[inert],[hidden],[aria-hidden="true"],[aria-disabled="true"],:disabled')
    && !element.matches(':disabled') && (element===top || (!textTarget && element.contains(top)))};
}
async function checkHit(call,binding,uid,anchor) {
  let fn=hit.toString();
  if (anchor?.role==='text' || anchor?.role==='StaticText') {
    requireState(anchor.uid===uid && named(anchor.name));
    // MCP arguments are UID references. Encode the selected label as one
    // literal and return only the page identity and yes/no hit test.
    fn='node=>('+fn+')(node,'+JSON.stringify(anchor.name)+')';
  }
  const result=await call('evaluate_script',{pageId:binding.pageId,function:fn,args:[uid]});
  const data=JSON.parse(result?.text?.match(/\{.*\}/s)?.[0]??'null');
  requireState(result?.ref && !result.error && data?.url===binding.url &&
    data.timeOrigin===binding.timeOrigin && data.clear===true,'原页面或控件可点击区域无法确认，未派发');
  return result.ref;
}

const phrases=require('./native_effects.json');
function outcome(value,id) {
  if (typeof value==='string') {
    for (const [state,templates] of Object.entries(phrases))
      if (templates.some(pattern=>value===pattern.replace('{id}',()=>id))) return state;
  }
  return 'unknown';
}

async function assessNativeWrite(step,result,observeResponse,snap,authorized) {
  const level=step.verify.write.level,id=step.verify.response.object.value;
  const effect={object_id:id,level,acceptance:'unknown',sent:'unknown',delivered:'unknown'};
  result.write_result=effect;
  const response=await observeResponse();
  if (response) Object.assign(result,response);
  const receipt=result.interface_result;
  const natural=['passed','failed'].includes(receipt.status) ?
    (receipt.actual?'accepted':'rejected'):'unknown';
  const business=c=>(c.kind??'business')==='business';
  const notices=result.results.filter((r,i)=>business(step.result_checks[i]) && r.assertion && ['status','alert'].includes(r.assertion.role)
    && r.assertion.before!==r.actual && outcome(r.actual,id)!=='unknown');
  const observed=new Set(notices.map(r=>outcome(r.actual,id)));
  let acceptance=observed.size===1?[...observed][0]:observed.size?'conflict':'unknown';
  if (level==='rejected') {
    const stateField=step.verify.write.state_field??'State';
    const index=step.result_checks.findIndex(c=>business(c) && c.id==='unchanged' && equal(c.row,step.target.row) &&
      c.area===step.target.area && c.dialog===step.target.dialog && c.target===stateField &&
      (c.compare??'equal')==='equal' && c.expected!==id);
    const state=result.results[index];
    const local=state?.assertion && !['status','alert','log'].includes(state.assertion.role) &&
      state.assertion.before!==undefined && state.assertion.before===step.result_checks[index].expected;
    effect.required={unchanged:!local?'unknown':equal(state.assertion.before,state.actual)?'passed':'failed'};
  }
  if (natural!=='unknown' && observed.size && (observed.size>1 || natural!==acceptance)) {
    acceptance='conflict';
    // One fresh read of the originally approved field, never a second invocation of the action.
    const first=notices[0],check=step.result_checks.find(c=>c.id===first.result_id);
    try {
      requireState(await authorized());
      const next=await snap();
      const {before_ref,execution_ref,action_receipt_ref}=result.native_trace;
      requireState(![before_ref,execution_ref,action_receipt_ref].includes(next.ref));
      const actual=observe(tree(next,step.verify.frame),check);
      requireState(actual?.role===first.assertion.role);
      effect.recheck={result_id:first.result_id,execution_ref:next.ref,snapshot_sha256:hash(next.text),
        actual:actual.value,excerpt:actual.excerpt};
      if (observed.size===1 && outcome(actual.value,id)===natural) acceptance=natural;
    } catch {effect.recheck={reason:'未能在当前许可内核实原对象，禁止重提'};}
  }
  effect.acceptance=acceptance;
  if (result.status==='failed' || effect.required?.unchanged==='failed' ||
      ['accepted','rejected'].includes(acceptance) && level!==acceptance) result.status='failed';
  else if (result.status!=='passed' || acceptance!==level || effect.required?.unchanged==='unknown')
    result.status='unknown';
  if (result.status!=='passed') result.actual_result+='，受理判定 '+acceptance+
    (effect.required?'，未生效核验 '+effect.required.unchanged:'')+'，禁止重提';
}

async function performNative(opts,context,row) {
  checkChromeStep(opts.step);
  const {step,call,dispatch,host,chooseTarget,project,output,capabilities,action}=opts;
  let {bound}=opts;
  const {binding}=bound,{pageId}=binding;
  const read=step.action==='read',write=!!step.verify.write;
  const needed=['take_snapshot',action,...read?[]:['evaluate_script']];
  const missing=needed.find(tool=>!capabilities.has(tool));
  if (missing) row.missing_capability=missing;
  const block=(reason,status='blocked')=>Object.assign(row,{status,reason});
  if (missing || !context || !project || host?.source!=='chrome-devtools-mcp' || !named(host.version))
    return block('缺少官方 MCP、原计划或项目目录，未派发');
  const snap=async()=>{
    await bound.assertCurrent();
    const answer=await call('take_snapshot',{pageId,verbose:true});
    await bound.assertCurrent();
    return answer;
  };
  try {
    const frame=step.verify.frame;
    if (frame) bound=await bound.forFrame(frame);
    const choose=snapshot=>resolveTarget({snapshot,step,pageId,row,chooseTarget});
    let before=await snap();
    if (step.action==='select' && select(tree(before,frame),step).menuPending) {
      row.menu_recovery={observed:before.ref,dispatched:false,reason:'所属菜单暂未展示选项，仅重取当前快照'};
      before=await snap();
    }
    const initial=await choose(before);
    row.selection_ref=before.ref;
    if (!read) {
      const latest=await snap();
      const current=await choose(latest);
      requireState(equal(initial.identity,current.identity),'业务对象已变化，未派发');
      row.locator=current;
      before=latest;
      current.hit_ref=await checkHit(call,binding,current.uid,{uid:current.uid,...current.identity});
    } else row.locator=initial;
    delete row.candidates;
    delete row.candidate_receipt_ref;
    if (bound.frame) row.locator.frame=bound.frame;
    await bound.assertCurrent();
    requireState(await context.authorized(),'当前授权已变，未派发');
    if (write) {
      const id=step.verify.response.object.value;
      requireState(row.locator.identity.row.includes(id),'写入对象不在核实的目标行');
      row.claim=await context.reserve(step,action,[id]);
    }
    const args=read?{pageId,verbose:true}:{pageId,uid:row.locator.uid};
    if (action==='fill') args.value=step.value;
    row.action_tool=action;
    row.dispatch_count=1;
    const input=action==='fill' ? args.value : undefined;
    let started_at=new Date().toISOString();
    const answer=await dispatch(bound,action,args);
    let ended_at=new Date().toISOString();
    if (answer?.ref) row.action_receipt_ref=answer.ref;
    if (answer?.actor && answer.actor!=='chrome-devtools-mcp' ||
        answer?.uid && answer.uid!==row.locator.uid || answer?.pageId!==undefined && answer.pageId!==pageId ||
        answer?.tool && answer.tool!==action) {
      row.deviation={actor:answer.actor,uid:answer.uid,tool:answer.tool,pageId:answer.pageId};
      return block('实际执行者、目标或页面偏离原计划，禁止追加派发','unknown');
    }
    if (!read && answer?.outcome==='not-dispatched' && answer.ref) {
      row.dispatch_count=0;
      row.dispatch_outcome='not-dispatched';
      return block('宿主确认未派发');
    }
    requireState(!answer?.error && named(answer?.ref) && (!answer.outcome || answer.outcome==='dispatched') &&
      !opts.state.stopped,'派发结果未核实，停止后续操作');
    await bound.assertCurrent();
    if (typeof input==='string' && input===args.value && args.uid===row.locator.uid)
      row.input_fingerprint=hash(JSON.stringify([answer.ref,args.uid,input]));
    if (!read) started_at=new Date().toISOString();
    const after=read?answer:await snap();
    if (!read) ended_at=new Date().toISOString();
    // A standard read dispatches the snapshot itself. For all other operations
    // the observation window opens only after the action returns.
    const source=after?.source;
    const capture=source && {started_at,ended_at,operation:step.action,step_id:step.step_id,
      plan_sha256:opts.plan_sha256,selection_ref:row.selection_ref,
      source:{file:source.file,line:source.line,line_sha256:source.line_sha256}};
    requireState(after?.ref!==row.selection_ref,'读取到初次选择的旧快照，未能核实当前状态');
    const result=await assertions({step,before:read?null:before,after,binding,identity:context.identity,
      actionRef:answer.ref,project,output,host,capture});
    row.readback=result;
    if (step.verify.auxiliary) {
      try {result.auxiliary=await bound.assertBefore(step.verify.auxiliary);}
      catch {result.auxiliary={status:'failed',reason:'辅助回读未完成'};}
    }
    if (write) await assessNativeWrite(step,result,opts.observeResponse,snap,()=>context.authorized());
    if (result.status!=='passed') return block(result.actual_result,result.status);
    row.status='passed';
    return row;
  } catch (e) {
    return block(e.reason??(row.action_tool?'核验未完成，禁止重复派发':'未能核对原页面、控件或授权，未派发'),
      row.dispatch_count?'unknown':'blocked');
  }
}
function validSemanticWrite(step) {
  const {write,response}=step.verify;
  const id=response?.object?.value;
  return step.action==='click' && step.target.role==='button' && step.risk_level==='r2-ui-write-test' &&
      step.target.row?.includes(id) && named(id) &&
      [step.object_id,step.case_binding?.object_id].every(v=>v===undefined || v===id) && (step.max_actions??1)===1 &&
      ['accepted','rejected'].includes(write?.level) && write.allow_receipt_only===false &&
      response.business?.key==='accepted' && response.business.value===(write.level==='accepted');
}
function nativeObject(step) {
  return step.case_binding?.object_id??step.object_id??step.verify?.response?.object?.value;
}
module.exports={nativeObject,validSemanticWrite,performNative,resolveTarget,assertions,checkHit};
