'use strict';

// Keep the observer in a private JSHandle in the bound document. Never modify
// the page, install a global callback, inspect network traffic or drive a UI.
function monitor(channels) {
  const started_ms=performance.now();
  let next=0, previous=new Map(), closed=false, wake;
  const baseline=[], events=[], ids=new WeakMap();
  function scan(initial=false) {
    if (closed) return;
    const at_ms=performance.now();
    const current=new Map();
    for (const [channel,rule] of channels.entries()) {
      for (const node of document.querySelectorAll(rule.selector)) {
        if (current.has(node)) continue; // One node matching multiple channels.
        if (!ids.has(node)) ids.set(node,++next);
        const visible=node.checkVisibility({opacityProperty:true,visibilityProperty:true}) &&
          !node.closest('[hidden]') && node.getClientRects().length>0;
        const source=node.getAttribute('data-action-id');
        const record={node:ids.get(node),channel,visible,
          text:visible ? node.innerText.trim().slice(0,512) : '',
          source:visible && /^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$/.test(source||'') ? source : null};
        current.set(node,record);
        if (initial) { baseline.push(record); continue; }
        const old=previous.get(node);
        const change=!old ? 'added' : old.visible!==visible ? (visible?'shown':'hidden') :
          old.text!==record.text || old.source!==record.source || old.channel!==channel ? 'changed' : null;
        if (change) events.push({...record,at_ms,change});
      }
    }
    for (const [node,old] of previous) {
      if (!current.has(node)) events.push({...old,text:'',source:null,visible:false,at_ms,
        change:node.isConnected?'unmatched':'removed'});
    }
    previous=current;
    if (events.length) wake?.();
  }
  scan(true);
  const refresh=()=>scan();
  const observer=new MutationObserver(refresh);
  const transitions=['transitionstart','transitionend','animationstart','animationend'];
  observer.observe(document,{childList:true,subtree:true,attributes:true,characterData:true});
  for (const name of transitions) document.addEventListener(name,refresh,true);
  return {
    started_ms,baseline,
    async read() {
      if (!closed && !events.length) await new Promise(resolve=>{wake=resolve;});
      return {closed,events:events.splice(0)};
    },
    mark() { scan(); return performance.now(); },
    stop(selector) {
      try { scan(); }
      finally {
        closed=true;
        observer.disconnect();
        for (const name of transitions) document.removeEventListener(name,refresh,true);
        wake?.();
      }
      const result={ended_ms:performance.now()};
      if (selector) {
        try {
          const targets=document.querySelectorAll(selector);
          const node=targets[0];
          // Object identity, never matching copy, color or apparent position.
          if (targets.length===1 && node.getAttribute('role')==='status' && previous.get(node)?.visible)
            result.status_target={node:ids.get(node),selector};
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

async function watchFeedback(scope,binding,document,frame,step) {
  const channels=step.feedback?.channels ?? defaults;
  const data={binding,document,frame:frame??null,step_id:step.step_id,channels,baseline:[],events:[],actions:[],
    coverage:{started_ms:null,ended_ms:null}};
  const coverage=data.coverage;
  const gap=()=>{coverage.gap='同页提示监听不可用或原文档已离开，不能证明全程无错';};
  let handle,drain;
  try {
    handle=await scope.evaluateHandle(monitor,channels);
    const start=await handle.evaluate(m=>({started_ms:m.started_ms,baseline:m.baseline}));
    data.baseline=start.baseline;
    coverage.started_ms=start.started_ms;
    // Stream mutations as they arrive so a later navigation cannot erase them.
    drain=(async()=>{
      for (;;) {
        const part=await handle.evaluate(m=>m.read());
        data.events.push(...part.events);
        if (part.closed) return;
      }
    })().catch(gap);
  } catch { gap(); }
  return {
    async mark(tool) {
      if (coverage.gap) return;
      try {
        const at_ms=await handle.evaluate(m=>m.mark());
        if (tool==='take_screenshot') data.image_ms=at_ms;
        else data.actions.push({tool,at_ms});
      } catch { gap(); }
    },
    interrupt(closed) {
      coverage.gap='原生弹框阻塞页面，网页提示观察提前结束';
      const partial=structuredClone(data);
      void closed.then(()=>this.close());
      return partial;
    },
    async close() {
      if (handle) {
        try {
          const end=await handle.evaluate((m,selector)=>m.stop(selector),step.verify.visible?.selector);
          coverage.ended_ms=end.ended_ms;
          if (end.status_target) data.status_target=end.status_target;
          await drain;
        }
        catch { gap(); }
        finally { await handle.dispose().catch(gap); }
      }
      return data;
    }
  };
}
module.exports={watchFeedback};
