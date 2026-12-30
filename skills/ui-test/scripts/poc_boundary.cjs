'use strict';
const {isDeepStrictEqual:equal}=require('node:util');

// Extract only the approved business surface in memory. The site adapter is
// authoritative for project identity, non-text surfaces and login/recovery.
// Never move credentials to a page script to check for their presence.
function businessSurface() {
  const controls=[...document.querySelectorAll('input,textarea')].filter(el=>el.getClientRects().length);
  if (controls.some(el=>el.matches('[data-ui-credential],input[type=password],[autocomplete=one-time-code],[autocomplete=current-password],[autocomplete=new-password]')))
    return null;
  return [document.body.innerText,...controls.map(el=>el.value)];
}

function pocBoundary(host,page,poc,beforeRetry) {
  if (poc?.source!=='confirmed-test-data' || poc.environment!=='test' ||
      !['project_group','product','system'].every(k=>typeof poc[k]==='string' && poc[k].trim()))
    throw Error('E_INTERACTIVE_POC_SCOPE');
  poc=structuredClone(poc);
  let stop;
  const deny=code=>{
    stop??='E_INTERACTIVE_POC_'+code;
    throw Error(stop);
  };
  async function clean(value) {
    if (stop) throw Error(stop);
    try { if (await host.credentialFree(value)===true) return; } catch { /* No exception text. */ }
    deny('CREDENTIALS');
  }
  async function inspect(credentials=false,permit) {
    if (stop) throw Error(stop);
    // Retry only the read-only surface probe, never an action, credential
    // entry, model call, or failed identity check. Discard all exception text.
    const url=page.url?.();
    const frames=page.frames().map(f=>[f,f.url?.()]);
    let state;
    try {state=await host.currentPoc(page);} catch (error) {
      if (credentials || error?.name!=='TimeoutError' || !url) deny('SCOPE');
      const samePage=()=>{
        const current=page.frames();
        return !page.isClosed() && page.url()===url && current.length===frames.length &&
          frames.every(([frame,original])=>current.includes(frame) && frame.url?.()===original);
      };
      if (stop) throw Error(stop);
      if (!samePage()) deny('SCOPE');
      if (permit && !permit()) deny('TIMEOUT');
      beforeRetry?.();
      try {state=await host.currentPoc(page);} catch (again) {
        deny(again?.name==='TimeoutError'?'TIMEOUT':'SCOPE');
      }
      if (!samePage()) deny('SCOPE');
    }
    if (stop) throw Error(stop);
    if (!equal(state?.poc,poc)) deny('SCOPE');
    if (credentials && state.surface==='credentials') return;
    if (credentials || state.surface!=='business') deny('CREDENTIALS');
    // A capture grant can expire while the host identifies the project.
    if (permit && !permit()) return;
    for (const frame of page.frames()) {
      if (permit && !permit()) return;
      let visible;
      try {visible=await frame.evaluate(businessSurface);} catch {deny('CREDENTIALS');}
      if (!Array.isArray(visible)) deny('CREDENTIALS');
      await clean(visible);
    }
  }
  return {scope:Object.freeze(poc),inspect,clean,deny,stopped:()=>stop};
}
module.exports={pocBoundary};
