/** Only a case-authorized, independently observed opening action may be taken over. */
const id = /^#[A-Za-z_][A-Za-z0-9_-]*$/;
function eligible(s) {
  const p=s.takeover;
  return p?.permitted===true && p.step_id===s.step_id && ['expand_details','expand_control'].includes(p.kind) &&
    p.risk==='low' && s.phase==='test' && s.operation==='aiTap' && !s.observe &&
    s.write_state===undefined && id.test(p.selector) && s.expect?.visible===true && id.test(s.expect.selector) &&
    p.no_effect?.selector===s.expect.selector && p.no_effect.visible===false;
}

// This function runs in the page. Recheck identity and state immediately before the one synchronous activation.
function inspect(control,{selector,panel,target,kind,activate}) {
  const details=control.parentElement, nodes=document.querySelectorAll(panel);
  if(document.querySelectorAll(selector).length!==1 || !control.matches(selector) || !control.isConnected ||
    control.closest('[inert],[aria-disabled=true],:disabled,a[href]') ||
    control.querySelector('a,button,input,select,textarea,[role=button]') || nodes.length!==1 || nodes[0]===control) return null;
  let label=control.getAttribute('aria-label') || [...(control.labels??[])].map(l=>l.innerText).join(' ') || control.innerText;
  if(control.hasAttribute('aria-labelledby')) {
    const ids=control.getAttribute('aria-labelledby').trim().split(/\s+/);
    const labels=ids.map(id=>document.querySelectorAll('#'+CSS.escape(id)));
    if(labels.some(matches=>matches.length!==1)) return null;
    label=labels.map(matches=>matches[0].textContent).join(' ');
  }
  if(label?.trim()!==target) return null;
  if(kind==='expand_details') {
    if(!control.matches('summary') || !details?.matches('details:not([open])') ||
      details.querySelector(':scope > summary')!==control || !details.contains(nodes[0]) || control.contains(nodes[0])) return null;
  } else if(!control.matches('button[type=button],div[role=button],span[role=button],div[role=combobox],input[role=combobox]:is([type=text],[type=search],:not([type]))') ||
    control.getAttribute('aria-expanded')!=='false' || control.getAttribute('aria-controls')!==nodes[0].id) return null;
  const box=control.getBoundingClientRect(), hit=document.elementFromPoint(box.x+box.width/2,box.y+box.height/2);
  if(!hit || !control.contains(hit)) return null; // Never force an obscured or offscreen control.
  if(activate) control.click();
  return {closed:true,label:target,panel:nodes[0].id};
}
async function probe(page,s,held,activate=false,check) {
  if(!eligible(s)) return null;
  let handle=held;
  try {
    const control=page.locator(s.takeover.selector), panel=page.locator(s.expect.selector);
    if(await control.count()!==1 || await panel.count()!==1 || await panel.isVisible()) return null;
    handle ??=await control.elementHandle({timeout:1000});
    if(!handle || !(await handle.isVisible())) return null;
    if (activate) check?.();
    const snapshot=await handle.evaluate(inspect,{selector:s.takeover.selector,panel:s.expect.selector,target:s.target,kind:s.takeover.kind,activate});
    if(snapshot?.closed && snapshot.label===s.target && snapshot.panel===s.expect.selector.slice(1)) return handle;
  } catch (error) {
    if (error?.message==='E_CONSENT_REVOKED') throw error;
    // Detached, unreadable or otherwise uncertain targets are never retried.
  }
  if(!held && handle) await handle.dispose().catch(()=>{});
  return null;
}
module.exports={probe};
