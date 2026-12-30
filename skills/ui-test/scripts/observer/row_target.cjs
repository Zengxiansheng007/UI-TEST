function inspectActions(target) {
  const all = (root,selector) => Array.from(root.querySelectorAll(selector));
  const clean = value => (value ?? '').trim().replace(/\s+/g,' ');
  const text = node => clean(node.innerText);
  const visible = node => node.getClientRects().length > 0 &&
    !node.closest('[hidden],[inert],[aria-hidden="true"]') &&
    node.checkVisibility({opacityProperty:true,visibilityProperty:true});
  const label = node => {
    const ids = clean(node.getAttribute('aria-labelledby'));
    if (ids) return ids.split(' ').map(id=>document.getElementById(id)).filter(Boolean).filter(visible).map(text).join(' ');
    return clean(node.getAttribute('aria-label'));
  };
  const regions = name => all(document,'aside,section,article,fieldset,[role="region"],[aria-label],[aria-labelledby]')
    .filter(node=>visible(node) && (label(node) === name ||
      all(node,':scope > :is(h1,h2,h3,h4,h5,h6,legend,[role="heading"])').some(h=>visible(h) && text(h) === name)));
  const only = list => list.length === 1 ? list[0] : null;
  const scope = target.strategy === 'row' ? only(regions(target.scope)) : document;
  if (!scope) return {reason:'业务区域缺失或不唯一',candidates:[]};
  const view = {scope:target.scope,viewport:[innerWidth,innerHeight,scrollX,scrollY],candidates:[]};
  let records = [];
  if (target.strategy === 'row') {
    const origin = only(regions(target.source));
    if (!origin || origin === scope) return {...view,reason:'本轮前序记录缺失或不唯一'};
    const cells = all(origin,'[data-field],dd,strong,output').filter(visible);
    const byName = field => only(cells.filter(cell=>cell.dataset.field === field.column ||
      (cell.matches('dd') && cell.previousElementSibling?.matches('dt') && text(cell.previousElementSibling) === field.column)));
    const named = cells.some(cell=>cell.hasAttribute('data-field') || cell.matches('dd'));
    if (!named && cells.length !== target.fields.length) return {...view,reason:'前序记录字段无法逐项核对'};
    view.source = target.fields.map((field,index)=>{
      const cell = named ? byName(field) : cells[index];
      return cell ? text(cell) : '';
    });
    for (const table of all(scope,'table').filter(visible)) {
      const headers = all(table,'thead tr:last-child > th').map(th=>visible(th) ? text(th) : '');
      const columns = target.fields.map(field=>headers.indexOf(field.column));
      if (columns.some((index,i)=>index < 0 && !target.fields[i].optional)) continue;
      if (columns.some(i=>i >= 0 && headers.lastIndexOf(headers[i]) !== i))
        return {...view,reason:'表头重复，无法核对列归属'};
      for (const row of all(table,':scope > tbody > tr').filter(visible)) {
        const values = columns.map(i=>row.cells[i] && visible(row.cells[i]) ? text(row.cells[i]) : '');
        records.push({row,values});
      }
    }
    view.rows = records.map(record=>record.values);
  }
  for (const node of all(scope,'button,[role="button"],input[type="button"],input[type="submit"]').filter(visible)) {
    if ((label(node) || (node.matches('input') ? node.value : text(node))) !== target.name) continue;
    const {x,y,width,height} = node.getBoundingClientRect();
    const hit = node.contains(document.elementFromPoint(x+width/2,y+height/2)) &&
      !node.matches(':disabled') && !node.closest('[aria-disabled="true"]');
    const action = {name:target.name,hit,bounds:[x,y,width,height],scroll:[]};
    for (let p=node.parentElement;p;p=p.parentElement)
      if (p.scrollHeight > p.clientHeight || p.scrollWidth > p.clientWidth) action.scroll.push([p.scrollLeft,p.scrollTop]);
    view.candidates.push(action);
    if (target.strategy === 'unique') continue;
    const owner = node.closest('tr,[role="row"]');
    if (!owner) continue;
    const same = records.find(item=>item.row === owner);
    const linked = clean(owner.getAttribute('aria-labelledby'));
    const key = owner.dataset.rowKey;
    const byId = linked && only(records.filter(item=>item.row.id === linked));
    const byKey = key && only(records.filter(item=>item.row.dataset.rowKey === key));
    if (same) {
      action.owner = records.indexOf(same);
      action.association = 'same-row';
    } else if ((byId || byKey) && (!linked || byId && document.querySelectorAll('#'+CSS.escape(linked)).length === 1) &&
               (!key || byKey) && (!linked || !key || byId === byKey)) {
      action.owner = records.indexOf(byId || byKey);
      action.association = [linked && 'aria-labelledby',key && 'data-row-key'].filter(Boolean).join('+');
    }
    action.ownerName = label(owner) || text(owner);
  }
  return view;
}
module.exports={inspectActions};
