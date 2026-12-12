/** Reconcile the current MCP accessibility subtree with a separately inspected native form. */
function resolveSelection(snapshot, step, candidates) {
  const nodes = [];
  for (const line of snapshot.text.split('\n')) {
    const match = /^(\s*)uid=(\S+) ([\w-]+)(?: "((?:[^"\\]|\\.)*)")?/.exec(line);
    if (match) nodes.push({depth:match[1].length,uid:match[2],role:match[3],
      name:match[4]?.replace(/\\(["\\])/g,'$1'),line:line.trim()});
  }
  const headings = nodes.filter(n => n.role === 'heading' && n.name === step.target.heading);
  const scope = [];
  if (headings.length === 1) {
    for (const node of nodes.slice(nodes.indexOf(headings[0])+1)) {
      if (node.role === 'heading' || node.depth < headings[0].depth) break;
      scope.push(node);
    }
  }
  const combos = scope.filter(n => n.role === 'combobox');
  const evidence = {heading:step.target.heading,snapshot_receipt_ref:snapshot.ref,
    heading_count:headings.length,candidates:combos.map(n => n.uid),controls:candidates};
  if (combos.length !== 1 || candidates.length !== 1 || !candidates[0].enabled)
    return {evidence,reason:'标题下无法确认唯一可用下拉框'};
  const [combo] = combos;
  const options = [];
  for (const node of scope.slice(scope.indexOf(combo)+1)) {
    if (node.depth <= combo.depth) break;
    if (node.role === 'option' && node.name === step.value) options.push(node);
  }
  if (options.length !== 1 || candidates[0].options !== 1)
    return {evidence,reason:'未能核实该下拉框拥有唯一可用的目标选项'};
  return {evidence,locator:{...evidence,strategy:'snapshot',selector:candidates[0].selector,uid:combo.uid,
    snapshot_excerpt:[headings[0].line,combo.line,options[0].line].join('\n'),
    option_uid:options[0].uid,option:step.value}};
}

// This callback runs only in the already bound document. It never writes to the page.
function inspectSelections({target,value}) {
  const visible = node => node.checkVisibility({checkOpacity:true,checkVisibilityCSS:true}) &&
    node.getClientRects().length > 0 && !node.closest('[hidden],[aria-hidden="true"],[inert]');
  const headings = Array.from(document.querySelectorAll('h1,h2,h3,h4,h5,h6,[role=heading]')).filter(visible);
  const found = headings.filter(node => node.innerText.trim() === target.heading);
  if (found.length !== 1) return [];
  const [heading] = found;
  const region = heading.closest('section,article,fieldset,dialog,form,[role=region],[role=dialog]') || document.body;
  const next = headings[headings.indexOf(heading)+1];
  const follows = (left,right) => Boolean(left.compareDocumentPosition(right) & Node.DOCUMENT_POSITION_FOLLOWING);
  const candidates = Array.from(region.querySelectorAll('select')).filter(node =>
    visible(node) && follows(heading,node) && (!next || follows(node,next)));
  return candidates.map(node => {
    const path = [];
    for (let el=node; el.parentElement; el=el.parentElement) {
      path.unshift(el.localName+':nth-child('+(Array.from(el.parentElement.children).indexOf(el)+1)+')');
    }
    const rect = node.getBoundingClientRect();
    const hit = document.elementFromPoint(rect.left+rect.width/2,rect.top+rect.height/2);
    const matches = Array.from(node.options).filter(item => item.label === value);
    const enabled = !node.matches(':disabled,[aria-disabled=true]') && !node.multiple && node.size <= 1 &&
      node.contains(hit);
    const options = matches.length === 1 && !matches[0].matches(':disabled') &&
      !matches[0].closest('[hidden],[aria-hidden=true]') && getComputedStyle(matches[0]).display !== 'none' ? 1 : 0;
    return {selector:'html > '+path.join(' > '),enabled,options};
  });
}

function assessSelection(step, result, locator) {
  const {control,control_result:check} = result;
  const selected = control?.state?.selected;
  if (control?.role !== 'combobox' || control.selector !== locator.selector ||
      check?.actual?.selector !== locator.selector || typeof check.actual.value !== 'string' ||
      !Array.isArray(selected)) throw new Error('E_CHROME_SELECTION_UNREADABLE');
  const actual = {selected,value:check.actual.value};
  const expected = {selected:[step.value],value:step.verify.control.value};
  const matched = selected.length === 1 && selected[0] === step.value && actual.value === expected.value;
  const selection_result = {status:matched?'passed':'failed',expected,actual};
  const label = control.label || null;
  const required = step.verify.control.label;
  const label_result = {actual:label,required:required !== undefined,
    status:required ? (label === required ? 'passed':'failed') : (label ? 'observed':'missing')};
  if (required) label_result.expected = required;
  const status = matched && label_result.status !== 'failed' ? 'passed':'failed';
  const actual_result = '标题「'+step.target.heading+'」下选中 '+JSON.stringify(selected)+'，值 '+actual.value+
    '，选值'+(matched?'通过':'失败')+'。关联标签'+(label || '缺失')+
    (required ? '，必验「'+required+'」'+(label === required?'通过':'失败') : '（非必验）');
  return {...result,status,actual_result,selection_result,label_result,
    control_result:{...check,status,actual:{...check.actual,label}}};
}

module.exports = {inspectSelections,resolveSelection,assessSelection};
