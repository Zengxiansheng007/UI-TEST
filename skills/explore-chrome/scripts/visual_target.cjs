'use strict';

// Bound document evaluation. Return geometry only, never DOM or form content.
function inspectVisual({target,point}) {
  const visible = node => node.getClientRects().length > 0 &&
    !node.closest('[hidden],[inert],[aria-hidden="true"]') &&
    node.checkVisibility({opacityProperty:true,visibilityProperty:true});
  const regions = Array.from(document.querySelectorAll('section[aria-label],[role=region][aria-label]'))
    .filter(node=>visible(node) && node.getAttribute('aria-label').trim() === target.scope);
  if (regions.length !== 1) return {count:0,hit:false};
  const [region] = regions;
  const icon = target.strategy === 'icon';
  const controls = Array.from(region.querySelectorAll(icon ? 'button,[role=button]' : 'canvas'))
    .filter(node=>visible(node) && node.closest('section,[role=region]') === region);
  const view = {scope:target.scope,count:controls.length,hit:false};
  if (controls.length !== 1) return view;
  const [node] = controls;
  if (node.matches(':disabled') || node.closest('[aria-disabled=true]')) return view;
  if (icon ? node.innerText?.trim() || node.getAttribute('aria-label') || node.hasAttribute('aria-labelledby')
           : node.closest('button,[role=button],a[href],input,[onclick][role]') ||
             node.querySelector('button,[role=button],a[href],input')) return view;
  const {x,y,width,height} = node.getBoundingClientRect();
  view.bounds = [x,y,width,height];
  const hit = document.elementFromPoint(point?.x ?? x+width/2,point?.y ?? y+height/2);
  view.hit = icon ? node.contains(hit) : node === hit;
  return view;
}

function iconUID(lines,scope) {
  // A named parent may contain other regions. Keep only the nearest owner,
  // including unnamed regions that must also end the parent's scope.
  const regions=[], buttons=[];
  let matches=0;
  for (const line of lines) {
    const match = /^(\s*)uid=(\S+) (\S+)(?:\s+(.*))?$/.exec(line);
    if (!match) continue;
    const [,indent,uid,role,info='']=match;
    while (regions.at(-1)?.depth >= indent.length) regions.pop();
    if (role === 'region') {
      const selected = info === JSON.stringify(scope) || info.startsWith(JSON.stringify(scope)+' ');
      if (selected) matches++;
      regions.push({depth:indent.length,line:line.trim(),selected});
    } else if (role === 'button' && regions.at(-1)?.selected) {
      // A named button (including an image's accessible name) cannot be
      // substituted with an anonymous button from the same snapshot.
      if (info.includes('disabled') || /^"[^"]/.test(info)) return null;
      buttons.push({uid,snapshot_excerpt:regions.at(-1).line+'\n'+line.trim()});
    }
  }
  return matches === 1 && buttons.length === 1 ? buttons[0] : null;
}

async function resolveVisual({bound,step,call,capabilities,capture,locateViewport,evidence,lines,arm}) {
  const {target,verify}=step;
  const {pageId}=bound.binding;
  const reject=reason=>({reason});
  const icon=target.strategy === 'icon';
  if (step.action !== 'click' || (step.max_actions ?? 1) !== 1 || bound.frame)
    return reject('仅支持当前主文档内获准的一次点击');
  if (!icon && step.allow_click_at !== true) return reject('本步未明确授权纯视觉坐标点击');
  if (step.capture_viewport !== true) return reject('缺少获准的动作前原图');
  if (!capabilities.has('take_screenshot'))
    return reject(!icon && !capabilities.has('click_at') ? '宿主未提供 click_at 和 take_screenshot，缺少原图' :
      '宿主未提供 take_screenshot，缺少原图');
  if (!target.scope?.trim() || !target.name?.trim() || typeof locateViewport !== 'function')
    return reject('缺少可核实的视觉目标及业务区域');
  if (!verify.visible?.before_text || !verify.visible.text || verify.visible.before_text === verify.visible.text)
    return reject('缺少可独立核验的前后状态');
  if (!evidence.host.source || !evidence.host.version) return reject('未核实宿主工具来源与版本');
  const viewport=await bound.viewport();
  evidence.viewport=viewport;
  const view=await bound.visualTarget(target);
  if (view.count !== 1 || view.scope !== target.scope || !view.hit) return reject('业务区域或可操作对象不唯一，或目标被遮挡');
  evidence.view=view;
  let source;
  try { source=await capture('before'); }
  catch { return reject('无法保存获准的动作前原图'); }
  const {filePath,...before}=source;
  evidence.before=before;
  const {width,height,dpr}=viewport;
  if (viewport.scale !== 1 || viewport.offsetLeft || viewport.offsetTop ||
      ![width,height,dpr,before.width,before.height].every(n=>Number.isFinite(n) && n>0) ||
      Math.abs(before.width-width*dpr)>1 || Math.abs(before.height-height*dpr)>1)
    return reject('原图尺寸与 CSS 视口坐标无法可靠对应');
  const point=await locateViewport({filePath,width:before.width,height:before.height});
  if (point?.count !== 1 || point.scope !== target.scope || point.name !== target.name)
    return reject('原图无法唯一核实目标及业务归属');
  evidence.confirmed={scope:point.scope,name:point.name,count:point.count};
  const locator={strategy:target.strategy,pageId,basis:target.scope+' / '+target.name};
  if (icon) {
    if (!capabilities.has('take_snapshot')) return reject('宿主未提供 take_snapshot');
    const snap=await call('take_snapshot',{pageId,verbose:true});
    const chosen=snap?.ref && !snap.error && typeof snap.text === 'string' && iconUID(lines(snap.text),target.scope);
    if (!chosen) return reject('快照无法唯一核实所在区域与无文字按钮');
    Object.assign(locator,chosen,{snapshot_receipt_ref:snap.ref});
  } else {
    if (![point.x,point.y].every(n=>Number.isFinite(n) && n>=0) ||
        point.x>=before.width || point.y>=before.height || point.x/dpr>=width || point.y/dpr>=height)
      return reject('原图内没有可靠的视口坐标');
    Object.assign(locator,{x:point.x/dpr,y:point.y/dpr,image_x:point.x,image_y:point.y,
      device_pixel_ratio:dpr,viewport_image:before.image,viewport_receipt_ref:before.receipt});
  }
  const tool=icon?'click':'click_at';
  if (capabilities.has(tool)) await arm();
  await bound.assertBefore(verify.visible);
  const current=await bound.visualTarget(target,icon?undefined:{x:locator.x,y:locator.y});
  if (JSON.stringify(viewport)!==JSON.stringify(await bound.viewport()))
    return reject('视口在定位后变化，原图定位已失效');
  if (JSON.stringify(view)!==JSON.stringify(current))
    return reject('当前位置无法命中同一区域的业务对象');
  if (!capabilities.has(tool)) return reject('宿主未提供 '+tool);
  return {locator};
}

module.exports={inspectVisual,resolveVisual};
