'use strict';

// Keep the observer in a private JSHandle in the bound document. Never modify
// the page, install a global callback, inspect network traffic or drive a UI.
function monitor(options) {
  const originalBusiness=!Array.isArray(options) && options.originalBusiness===true;
  const channels=Array.isArray(options)?options:options.channels;
  const modal=channels.find(rule=>rule.track_dialog)?.selector;
  const started_ms=performance.now();
  let next=0, previous=new Map(), closed=false, wake;
  const baseline=[], events=[], ids=new WeakMap(), limits=new Set();
  const frames=new WeakSet();
  // A fragment navigation keeps this handle live. Suspend in the renderer,
  // before control returns to the host, including mutation and CSS callbacks.
  let paused=false;
  function scan(initial=false) {
    if (closed || paused) return;
    const at_ms=performance.now(),wall_ms=Date.now();
    const current=new Map();
    // No descendant document is searched. Record only the surface type.
    for (const el of document.querySelectorAll('iframe,canvas')) {
      if (!el.checkVisibility({opacityProperty:true,visibilityProperty:true})) continue;
      if (el.localName==='canvas') limits.add('canvas');
      else {
        if (!initial && !frames.has(el)) limits.add('dynamic-frame');
        frames.add(el);
        limits.add(el.contentDocument ? 'frame' : 'cross-origin-frame');
      }
    }
    for (const [channel,rule] of channels.entries()) {
      for (const node of document.querySelectorAll(rule.selector)) {
        if (current.has(node)) continue; // One node matching multiple channels.
        if (!ids.has(node)) ids.set(node,++next);
        const visible=node.checkVisibility({opacityProperty:true,visibilityProperty:true}) &&
          !node.closest('[hidden]') && node.getClientRects().length>0;
        const source=node.getAttribute('data-action-id');
        const record={node:ids.get(node),channel,visible,
          text:visible ? (originalBusiness ? node.innerText : node.innerText.trim().slice(0,512)) : '',
          source:visible && /^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$/.test(source||'') ? source : null};
        // Channel precedence must not hide a dialog containing the notice.
        if (modal) record.in_dialog=!!node.closest(modal);
        current.set(node,record);
        if (initial) { baseline.push(record); continue; }
        const old=previous.get(node);
        const change=!old ? 'added' : old.visible!==visible ? (visible?'shown':'hidden') :
          old.text!==record.text || old.source!==record.source || old.channel!==channel ||
          old.in_dialog!==record.in_dialog ? 'changed' : null;
        if (change) events.push({...record,at_ms,wall_ms,change});
      }
    }
    for (const [node,old] of previous) {
      if (!current.has(node)) events.push({...old,text:'',source:null,visible:false,at_ms,wall_ms,
        change:node.isConnected?'unmatched':'removed'});
    }
    previous=current;
    if (events.length) wake?.();
  }
  scan(true);
  paused=options.pauseAfterBaseline===true;
  // The renderer cannot check the local grant. A guarded callback may
  // wake the pending wait, but only the host can request a fresh scan.
  let dirty=false;
  const refresh=()=>{
    if (!options.guarded) return scan();
    if (paused || closed) return;
    dirty=true;
    wake?.();
  };
  const observer=new MutationObserver(refresh);
  const transitions=['transitionstart','transitionend','animationstart','animationend'];
  observer.observe(document,{childList:true,subtree:true,attributes:true,characterData:true});
  for (const name of transitions) document.addEventListener(name,refresh,true);
  return {
    started_ms,baseline,
    async read() {
      if (!closed && !dirty && !events.length) await new Promise(resolve=>{wake=resolve;});
      return {closed,events:events.splice(0),dirty:dirty && !closed};
    },
    collect() {
      dirty=false;
      scan();
      return events.splice(0);
    },
    mark() { if (!paused) scan(); return performance.now(); },
    resume() {
      if (closed || !paused) return;
      paused=false;
      scan();
    },
    stop(selector,finalScan) {
      if (!finalScan) paused=true;
      try { if (!paused) scan(); }
      finally {
        closed=true;
        observer.disconnect();
        for (const name of transitions) document.removeEventListener(name,refresh,true);
        wake?.();
      }
      const result={ended_ms:performance.now(),limits:[...limits]};
      if (!paused && selector) {
        try {
          const targets=document.querySelectorAll(selector);
          const node=targets[0];
          // Object identity, never matching copy, color or apparent position.
          if (targets.length===1 && previous.get(node)?.visible) {
            if (node.getAttribute('role')==='status') result.status_target={node:ids.get(node),selector};
            else if (node.getAttribute('role')==='alert') result.alert_target={node:ids.get(node),selector};
          }
        } catch { /* A non-CSS locator cannot establish this extra identity. */ }
      }
      return result;
    }
  };
}

const defaults=[
  ['toast','.toast'],['message','.message,[role="alert"]'],
  ['notification','.notification,[role="status"]'],['modal','dialog,[role="dialog"],[role="alertdialog"]']
].map(([kind,selector])=>({kind,selector,severity:'unknown'}));

async function watchFeedback(scope,binding,document,frame,step,page,originalBusiness=false,pauseAfterBaseline=false,authorize) {
  const channels=step.feedback?.channels ?? defaults;
  const data={binding,document,frame:frame??null,step_id:step.step_id,channels,baseline:[],events:[],actions:[],
    coverage:{started_ms:null,ended_ms:null}};
  const coverage=data.coverage;
  const gap=()=>{coverage.gap='同页提示监听不可用或原文档已离开，不能证明全程无错';};
  const limits=new Set();
  const popup=()=>limits.add('popup');
  const detached=child=>{
    if (child===scope || child.parentFrame?.()===scope || scope===page) limits.add('detached-frame');
  };
  const navigated=child=>{
    if (child===scope || child===page.mainFrame?.()) limits.add('document');
  };
  const events=[['popup',popup],['framedetached',detached],['framenavigated',navigated]];
  const listen=page?.on && page?.off;
  if (listen) for (const [name,listener] of events) page.on(name,listener);
  const endSurfaces=()=>{
    if (listen) for (const [name,listener] of events) page.off(name,listener);
    if (limits.size) coverage.limits=[...limits];
  };
  let handle,drain;
  const allowed=()=>{
    try { authorize?.(); return true; }
    catch {
      coverage.gap='当前许可或入口失效，停止网页提示读取，未采用未核实的在途值';
      return false;
    }
  };
  try {
    const interactive=typeof step.feedback?.onChange==='function';
    const rules=interactive?channels.map(rule=>rule.kind==='modal'?{...rule,track_dialog:true}:rule):channels;
    const options=originalBusiness || pauseAfterBaseline || authorize
      ? {channels:rules,originalBusiness,pauseAfterBaseline,guarded:!!authorize} : rules;
    authorize?.();
    handle=await scope.evaluateHandle(monitor,options);
    authorize?.();
    const start=await handle.evaluate(m=>({started_ms:m.started_ms,baseline:m.baseline}));
    authorize?.();
    data.baseline=start.baseline;
    coverage.started_ms=start.started_ms;
    // Stream mutations as they arrive so a later navigation cannot erase them.
    drain=(async()=>{
      while (allowed()) {
        const part=await handle.evaluate(m=>m.read());
        if (!allowed()) return;
        if (part.dirty) {
          const fresh=await handle.evaluate(m=>m.collect());
          if (!allowed()) return;
          part.events.push(...fresh);
        }
        // Preserve the strict standard feedback schema outside interactive capture.
        const changed=step.feedback?.onChange;
        if (typeof changed!=='function') for (const event of part.events) delete event.wall_ms;
        data.events.push(...part.events);
        if (typeof changed==='function') changed();
        if (part.closed) return;
      }
    })().catch(gap);
  } catch { gap(); }
  return {
    // Only the local interactive observer consumes this in-memory stream.
    // Public records still pass through the caller's normal redaction.
    current:()=>data,
    async mark(tool) {
      if (coverage.gap || !allowed()) return;
      try {
        const at_ms=await handle.evaluate(m=>m.mark());
        if (tool==='take_screenshot') data.image_ms=at_ms;
        else if (tool==='image_received') data.image_end_ms=at_ms;
        else if (['receipt_start','receipt_end','notice_start','notice_end'].includes(tool)) data[tool+'_ms']=at_ms;
        else data.actions.push({tool,at_ms});
      } catch { gap(); }
    },
    async resume() {
      if (!pauseAfterBaseline || !handle || coverage.gap || !allowed()) return;
      try { await handle.evaluate(m=>m.resume()); }
      catch { gap(); } // A replaced document cannot supply the original handle.
    },
    interrupt(closed) {
      coverage.gap='原生弹框阻塞页面，网页提示观察提前结束';
      // Host listeners can be removed immediately even while a native
      // prompt blocks the renderer. Keep only the original close observer.
      endSurfaces();
      const partial=structuredClone(data);
      void closed.then(()=>this.close(!pauseAfterBaseline));
      return partial;
    },
    async close(finalScan=true) {
      if (handle) {
        try {
          finalScan=finalScan && allowed();
          const end=await handle.evaluate((m,arg)=>m.stop(arg.selector,arg.finalScan),
            {selector:finalScan?step.verify.visible?.selector:undefined,finalScan});
          coverage.ended_ms=end.ended_ms;
          for (const limit of end.limits) limits.add(limit);
          if (finalScan && allowed()) {
            if (end.status_target) data.status_target=end.status_target;
            if (end.alert_target) data.alert_target=end.alert_target;
          }
          await drain;
        }
        catch { gap(); }
        finally { await handle.dispose().catch(gap); }
      }
      endSurfaces();
      return data;
    }
  };
}
module.exports={watchFeedback};
