const {snapshotNode} = require('./snapshot_node.cjs');

'use strict';

// Evaluated on the bound Playwright document. Never scroll, tag or change a node.
const {inspectActions}=require('../../ui-test/scripts/observer/row_target.cjs');

// Use the complete current accessibility tree. A flattened list of button
// names cannot establish ownership, even when its order matches the table.
function snapshotActions(lines,name,target,candidate,actual) {
  const stack = [], matches = [];
  for (const line of lines) {
    const node = snapshotNode(line);
    if (!node) continue;
    while (stack.at(-1)?.depth >= node.depth) stack.pop();
    if (node.role==='row') {
      node.cells=[];
      node.region=stack.findLast(item=>item.role==='region');
    }
    if (stack.at(-1)?.role==='row') stack.at(-1).cells.push(node);
    if (node.role === 'button' && node.name === name) {
      const row = stack.findLast(item=>item.role === 'row');
      matches.push({node,row,parent:stack.at(-1)});
    }
    stack.push(node);
  }
  // Verbose Chrome snapshots can expose a nameless row. Use only a
  // complete row in the approved region, never a flattened ordinal.
  return matches.map(({node,row,parent})=>{
    const basic={uid:node.uid,ownerName:row?.name,
      snapshot_excerpt:[row?.line,node.line].filter(Boolean).join('\n')};
    if (!row || row.name || !actual || candidate.association!=='same-row' ||
        row.region?.name!==target.scope || parent!==row.cells.at(-1)) return basic;
    const values=[...actual,name];
    if (row.cells.length!==values.length || row.cells.some((cell,i)=>
        cell.role!=='cell' || !values[i] || cell.name!==values[i])) return basic;
    const nodes=[row.region,row,...row.cells,node];
    if (new Set(nodes.map(n=>n.uid)).size!==nodes.length) return basic;
    return {uid:node.uid,ownerName:values.join(' '),
      snapshot_excerpt:nodes.map(n=>' '.repeat(n.depth)+n.line).join('\n')};
  });
}

function identify(target,attempt) {
  const {source,rows,candidates} = attempt;
  if (attempt.reason) return {reason:attempt.reason};
  if (target.strategy === 'unique') {
    if (candidates.length !== 1) return {reason:'同名操作不唯一或不可见，缺少区分业务对象的依据'};
    return {index:0,basis:'当前页面只有一个可见的「'+target.name+'」'};
  }
  const missing = value=>!value || ['—','–','-'].includes(value);
  const columns = [];
  for (const [i,field] of target.fields.entries()) {
    if (field.optional && rows.every(values=>missing(values[i]))) continue;
    if (missing(source[i]) || (field.expected !== undefined && field.expected !== source[i]))
      return {reason:'前序记录缺少必需信息或不符合预期：'+field.column};
    columns.push(i);
  }
  if (!columns.some(i=>!target.fields[i].expected) || !columns.some(i=>target.fields[i].expected))
    return {reason:'缺少可核实的业务身份及状态'};
  attempt.comparison = rows.map(values=>({
    different:columns.filter(i=>values[i] !== source[i]).map(i=>target.fields[i].column),
  }));
  const matches = attempt.comparison.filter(item=>!item.different.length);
  if (matches.length !== 1) return {reason:'当前业务区域内与前序记录相符的行数：'+matches.length};
  const owner = attempt.comparison.indexOf(matches[0]);
  const linked = candidates.filter(c=>c.owner === owner && c.association);
  if (linked.length !== 1) return {reason:'同名按钮无法唯一关联到当前业务行'};
  const [selected] = linked;
  const identity = rows[owner].filter(Boolean).join(' ');
  if (selected.ownerName !== identity &&
      !(selected.association === 'same-row' && selected.ownerName === identity+' '+target.name))
    return {reason:'操作行名称无法与已核实的业务身份对应'};
  const basis = target.scope+' / '+columns.map(i=>target.fields[i].column+'='+source[i]).join('，')+
    '，操作归属依据 '+selected.association;
  return {index:candidates.indexOf(selected),basis,actual:rows[owner]};
}

async function resolveButton({bound,step,call,evidence,arm,cancel,lines}) {
  const {pageId} = bound.binding;
  const {target} = step;
  for (let round=0;round<2;round++) {
    const view = await bound.actionCandidates(target);
    const attempt = {...view};
    evidence.attempts.push(attempt);
    const reject = reason=>{attempt.reason=reason;return {reason};};
    if (round && JSON.stringify(view.source)!==JSON.stringify(evidence.attempts[0].source))
      return reject('前序原件已变化，无法重新确认本轮身份');
    const {index,basis,actual,reason} = identify(target,attempt);
    if (reason) return reject(reason);
    const candidate = view.candidates[index];
    if (!candidate.hit) return reject('目标按钮被遮挡、禁用或不在可点击区域');
    const snap = await call('take_snapshot',{pageId,...(target.strategy==='row' && {verbose:true})});
    if (!snap?.ref || snap.error || typeof snap.text !== 'string') return reject('当前控件快照不可用');
    attempt.snapshot_receipt_ref = snap.ref;
    const actions = snapshotActions(lines(snap.text),target.name,target,candidate,actual);
    const matches = actions.filter(item=>target.strategy==='unique' || item.ownerName === candidate.ownerName);
    if (matches.length !== 1) {
      reject('快照无法唯一确认业务对象和操作归属');
      continue;
    }
    await arm();
    if (step.verify.visible?.before_text !== undefined) await bound.assertBefore(step.verify.visible);
    if (JSON.stringify(view) !== JSON.stringify(await bound.actionCandidates(target))) {
      await cancel();
      reject('派发前对象、行、按钮或视口变化，已丢弃旧定位');
      continue;
    }
    const {uid,snapshot_excerpt} = matches[0];
    attempt.basis = basis;
    attempt.selected = {uid,index,name:target.name,hit:true};
    return {locator:{strategy:target.strategy,pageId,uid,snapshot_excerpt,snapshot_receipt_ref:snap.ref,
      basis,...(actual && {identity:view.source,actual})}};
  }
  return {reason:evidence.attempts.at(-1).reason};
}

module.exports = {inspectActions,resolveButton};
