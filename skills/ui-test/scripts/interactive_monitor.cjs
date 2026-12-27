'use strict';
// No active requests, response rewriting or request replay. The site-specific
// matcher and optional receipt classifier see raw values only in memory.
const {randomUUID}=require('node:crypto');
const {join}=require('node:path');

function observeTraffic(page,match,permitsPending=()=>false) {
  const requests=new Map(),pending=[],unresolved=new Set();
  const late=new Map();
  // Transport completion releases the live request map before stopTech().
  // Retain only this window's index, keyed by the actual Playwright Request.
  let indices=new WeakMap();
  let rows=[],stepId=null,armed=null,partial=false;
  let active=true,unavailable=false;
  function open(key) {
    active=true;
    stepId=key;
    indices=new WeakMap();
    partial=unavailable;
    rows=[];
    armed=null;
  }
  function end() {
    active=false;
    for (const item of requests.values()) {
      if (item.source===stepId && item.row.write) unresolved.add(item);
    }
    const snapshot=structuredClone(rows);
    late.clear();
    return snapshot;
  }
  // Keep the original Playwright Request identity, never match a URL or a later row.
  // The live row stays with Request until transport ends. Queue just the
  // events observed since the last snapshot, including inter-step arrivals.
  function record(item,field) {
    const at=new Date().toISOString();
    item.row[field]=at;
    if (active && item.source===stepId) return;
    if (!late.has(item)) late.set(item,{source_step_id:item.source,request_index:item.row.index});
    late.get(item)[field]=at;
  }
  function arrivals() {
    return Array.from(late,([item,event])=>{
      const {http_status,transport,accepted}=item.row;
      return {...event,http_status,transport,...(typeof accepted==='boolean' && {accepted}),
        ...(item.row.transport_timeout && {transport_timeout:true}),
        ...(item.lateReceipt && {receipt_state:item.lateReceipt})};
    });
  }
  const confirmed=row=>row?.transport==='finished' && row.accepted===true &&
    row.http_status>=200 && row.http_status<300;
  const inconclusive=item=>['missing','accepted'].includes(item.lateReceipt??item.row.receipt_state) &&
    (['pending','finished'].includes(item.row.transport) ||
      item.row.transport==='failed' && item.row.transport_timeout===true) &&
    !Object.hasOwn(item.row,'accepted') &&
    (item.row.http_status===null || item.row.http_status>=200 && item.row.http_status<300);
  const lookup=item=>permitsPending(item.source,item.row.index,stepId) && inconclusive(item);
  const safe=(readonly=false)=>[...unresolved].every(item=>confirmed(item.row) || readonly===true && lookup(item));
  const blocks=event=>[...unresolved].some(item=>item.source===event.source_step_id &&
    item.row.index===event.request_index && !confirmed(event) && !lookup(item));
  function request(req) {
    if (!active) return;
    let frame;
    try {frame=req.frame();} catch {partial=true;return;}
    if (frame.page()!==page) return;
    const method=req.method();
    const row={index:rows.length+1,method,transport:'pending',http_status:null,write:null,
      started_at:new Date().toISOString()};
    rows.push(row);
    requests.set(req,{row,source:stepId});
    indices.set(req,row.index);
    if (armed) {
      try {
        const key=match({method,body:req.postData(),url:req.url(),frame});
        if (key?.candidate===armed) {
          row.receipt_state='unattributed';
          for (const prior of rows) if (prior.write===armed) {
            prior.receipt_state='ambiguous';
            // settleWrite rechecks at window close after host.writeProof.
            // Explicitly veto an earlier positive result at that boundary.
            prior.accepted=false;
          }
        } else if (key===armed || key?.write===armed) {
          row.write=armed;
          if (rows.some(r=>r.receipt_state==='unattributed')) row.receipt_state='ambiguous';
          if (typeof key.decideReceipt==='function') {
            requests.get(req).decideReceipt=key.decideReceipt;
            row.receipt_state??='missing';
          }
          if (Array.isArray(key.matches))
            row.matches=key.matches.filter(field=>typeof field==='string' && /^[a-z_]{1,40}$/.test(field));
        }
      } catch {partial=true;}
    }
  }
  // A response header can arrive without the body ever finishing. Bound
  // observation only: never cancel the site's request or process a late body.
  const expired=Symbol();
  async function readBody(row,read) {
    let timer;
    try {
      const value=await Promise.race([read(),new Promise(resolve=>{
        timer=setTimeout(()=>resolve(expired),3000);
      })]);
      if (value!==expired) return value;
      row.receipt_state??='missing';
      row.body_timeout=true;
      delete row.accepted;
      return expired;
    } finally {
      clearTimeout(timer);
    }
  }
  function response(res) {
    const item=requests.get(res.request());
    if (!item) return;
    const {row}=item;
    if (item.decideReceipt && row.response_at) {
      row.receipt_state='duplicate';
      row.accepted=false;
      return;
    }
    record(item,'response_at');
    row.http_status=res.status();
    if (item.decideReceipt) {
      // Only a bounded vocabulary can leave the site adapter. Never fall back
      // to parsed JSON after losing a duplicate key or a conflicting signal.
      pending.push((async()=>{
        let raw,state;
        try {
          raw=await readBody(row,()=>res.text());
        } catch {
          // A rejected body read can precede or follow requestfailed. Only a
          // known transport timeout makes it missing, never an adapter error.
          item.unreadable=true;
          if (row.transport_timeout) state='missing';
        }
        if (raw===expired) return;
        if (!item.unreadable) {
          try {state=item.decideReceipt(raw);}
          catch { /* A malformed body remains invalid even after a timeout. */ }
        }
        if (row.receipt_state!=='missing') return;
        if (!active || item.source!==stepId) {
          // Keep a late refusal visible without rewriting the source receipt.
          item.lateReceipt=['accepted','rejected','conflict','missing'].includes(state)?state:'invalid';
          row.receipt_state='late';
          return;
        }
        row.receipt_state=['accepted','rejected','conflict','missing'].includes(state)?state:'invalid';
        if (state==='accepted' || state==='rejected') row.accepted=state==='accepted';
      })());
    } else if (item.row.write && typeof res.json==='function') {
      // Inspect only an already returned response. Keep no free text, identifiers
      // or raw payload in the run folder.
      pending.push((async()=>{
        try {
          const data=await readBody(row,()=>res.json());
          if (data===expired || row.body_timeout) return;
          const decisions=[data?.success,data?.accepted,data?.ok].filter(x=>typeof x==='boolean');
          if (decisions.length && row.receipt_state!=='ambiguous') row.accepted=decisions.every(Boolean);
        } catch { /* Transport only. A non-JSON response is not a decision. */ }
      })());
    }
  }
  function finish(req,transport) {
    const item=requests.get(req);
    if (!item) return;
    item.row.transport=transport;
    record(item,'ended_at');
    requests.delete(req);
  }
  function requestfailed(req) {
    const reason=req.failure?.()?.errorText;
    const item=requests.get(req),row=item?.row;
    if (row?.write && (item.decideReceipt || row.receipt_state==='missing') &&
        /^(?:net::)?ERR_(?:CONNECTION_)?TIMED_OUT$/.test(reason)) {
      row.transport_timeout=true;
      if (item.unreadable) {
        if (row.receipt_state==='invalid') row.receipt_state='missing';
        if (row.receipt_state==='late' && item.lateReceipt==='invalid') item.lateReceipt='missing';
      }
    }
    finish(req,/ABORTED|CANCELLED|CANCELED/i.test(reason)?'cancelled':'failed');
  }
  const listeners={request,response,requestfinished:req=>finish(req,'finished'),requestfailed};
  const stop=()=>{for (const pair of Object.entries(listeners)) page.off(...pair);return rows;};
  async function flush() {
    // A second response may be queued while the first body is being read.
    while (pending.length) await Promise.all(pending.splice(0));
  }
  // Even an empty flush() yields to the microtask queue. A response may
  // enqueue a body between its last check and the awaiting continuation.
  // Recheck here and in checkpoint(false) in the same turn as sealing or
  // deciding. The final checkpoint detaches listeners before draining.
  async function snapshot() {
    do {await flush();} while (pending.length);
    return {late_responses:arrivals(),requests:end(),ended_at:new Date().toISOString()};
  }
  async function checkpoint(final) {
    // Keep the listener through proof collection and progress. Leave harmless
    // inter-step events for the next window. Never amend a signed step.
    if (!final) {
      do {await flush();} while (pending.length);
      // The write's own window has closed but its first read has not
      // opened. Defer an inconclusive event to that window. This grants
      // no access: safe() still checks the exact request and next step.
      const items=[...late.keys()];
      if (!arrivals().some((event,i)=>blocks(event) &&
          (event.source_step_id!==stepId || !inconclusive(items[i])))) return;
    }
    stop();
    await flush();
    return arrivals();
  }
  try {for (const pair of Object.entries(listeners)) page.on(...pair);}
  catch {stop();partial=unavailable=true;}
  // A candidate is deliberately absent from writes(key). Consult the full
  // current window before a follow-up action can leave the write scene.
  const extraWrite=()=>!!armed && (rows.some(row=>row.receipt_state==='unattributed') ||
    rows.filter(row=>row.write===armed).length>1);
  return {open,end,safe,blocks,extraWrite,late:arrivals,start(key){if (armed || !key) throw Error('E_INTERACTIVE_TRAFFIC');armed=key;},
    requestIndex(req) {return indices.get(req);},
    position:()=>({through:rows.length,at:new Date().toISOString()}),
    flush,snapshot,checkpoint,
    writes:key=>structuredClone(rows.filter(row=>row.write===key)),stop,available:()=>!unavailable,partial:()=>partial};
}

function finding(source,impact,status) {
  const recommendation={pending:'核对与当前对象和业务结果的关系',failed:'对照原步骤的明确要求检查',
    insufficient:'保留监测缺口，不能据此确认全程无错',
    note:'与已核实的业务结果分列，保留范围说明'}[status];
  return {occurrence_id:randomUUID(),source,impact,recommendation,status};
}
const channels=[
  ['error','.el-message--error,.el-notification .el-icon-error,.ant-message-error,.ant-notification-notice-error,.next-message-error,.next-feedback-error'],
  ['success','.next-message-success,.el-message--success,.ant-message-success'],
  ['toast','.toast,.el-message,.ant-message-notice,.layui-layer-msg,.van-toast'],
  ['message','.message,[role="alert"],.el-form-item__error,.next-message,.next-feedback'],
  ['notification','.notification,.el-notification,.ant-notification-notice,[role="status"]'],
  ['modal','dialog,[role="alertdialog"],[role="dialog"],.el-message-box,.ant-modal,.next-dialog']
].map(([kind,selector])=>({kind,selector,severity:kind==='error'?'error':'unknown'}));
function feedbackFindings(view,required,frame_index=0,refusal) {
  const result=[];
  const first=view.actions?.[0]?.at_ms;
  for (const [event_index,ev] of view.events.entries()) {
    if (!ev.visible || Number.isFinite(first) && ev.at_ms<first) continue;
    const {kind}=view.channels[ev.channel];
    if (kind==='modal') continue;
    const expected=refusal && ev.source===refusal.action && ['text','native'].includes(refusal.check.kind) &&
      !refusal.check.private && ev.text && ev.text!=='（受控内容）' && ev.text===refusal.check.actual;
    const forbidden=kind==='error' && required && ev.receipt_origin!=='other';
    const status=expected?'note':forbidden?'failed':'pending';
    result.push({...finding('网页提示','本步新增提示，节点 '+ev.node+'（'+kind+'）',status),
      frame_index,event_index});
  }
  return result;
}

// Local performance clocks belong to individual documents. Never combine
// a start in one document with the end or action marks of another.
const tick=value=>Number.isFinite(value) && value>=0;
function completeFrame(view,tools) {
  const {started_ms:start,ended_ms:end}=view.coverage;
  if (!tick(start) || !tick(end) || end<=start || view.actions.length!==tools.length) return false;
  return [view.actions,view.events].every(items=>items.every(({at_ms:at,tool},i)=>
    tick(at) && at>=(i?items[i-1].at_ms:start) && at<=end && (items!==view.actions || tool===tools[i])));
}

const markedActions=actions=>actions.filter(a=>a.evidence || !['skipped','not-dispatched'].includes(a.disposition));

// Keep the public stop code. Only this collector may classify a lost sample
// as a gap after excluding ownership, clock and duplicate-node conflicts.
class ReceiptGap extends Error {
  constructor() { super('E_INTERACTIVE_RECEIPT_WINDOW'); }
}

async function beginWindow(h,page,binding,step,host,traffic,poc,denied=false) {
  const {watchFeedback}=require(join(h.observer,'feedback.cjs'));
  const {beginSignals}=require(join(h.observer,'technical.cjs'));
  traffic.open(step.step_id);
  const stopTech=beginSignals(page,page,{requestIndex:traffic.requestIndex},null,null);
  const marks=new Map(),records=[],tasks=[];
  const started_at=new Date().toISOString();
  let blocked=false,gap=false,disposed=false;
  const stop=new AbortController();
  const interrupt=()=>stop.abort(Error('E_INTERACTIVE_PAGE_BLOCKED'));
  const error=()=>{gap=true;};
  let release,changed;
  const wait=new Promise(resolve=>{release=resolve;});
  // An unexpected native prompt is evidence. Do not answer it.
  let native=null;
  const dialog=d=>{native={type:d.type(),at:new Date().toISOString()};blocked=true;interrupt();release('dialog');};
  const close=()=>{gap=true;interrupt();release('closed');};
  const listen=frame=>{
    if (disposed || blocked || !frame || frame.isDetached()) return;
    const old=marks.get(frame);
    const task=(async()=>{
      try {
        const origin=await frame.evaluate(()=>performance.timeOrigin);
        if (old?.origin===origin || disposed || frame.isDetached()) return;
        const owner=frame===page.mainFrame()?null:{title:'frame',timeOrigin:origin};
        const view=await watchFeedback(frame,binding,{timeOrigin:origin},owner,
          {step_id:step.step_id,verify:{},feedback:{channels,onChange:()=>changed?.()}},page,!!poc && !step.credential_entry);
        records.push(view);
        if (old) gap=true;
        marks.set(frame,{origin,view});
      } catch {error();}
    })();
    tasks.push(task);
    return task;
  };
  const listeners={dialog,close,framenavigated:listen};
  if (!denied) {
    for (const pair of Object.entries(listeners)) page.on(...pair);
    await Promise.all(page.frames().map(listen));
  }
  function safe() {
    stop.signal.throwIfAborted();
    if (blocked || page.isClosed()) throw Error('E_INTERACTIVE_PAGE_BLOCKED');
  }
  async function guard(fn) {
    safe();
    return Promise.race([fn(),wait.then(()=>{throw Error('E_INTERACTIVE_PAGE_BLOCKED');})]);
  }
  let receiptStart,receiptDocument,sampled;
  async function checkReceiptDocument() {
    safe();
    const {frame,stamp}=receiptDocument??{};
    if (!frame || frame!==page.mainFrame() || frame.isDetached() ||
        stamp!==await frame.evaluate(()=>performance.timeOrigin)) throw Error('E_INTERACTIVE_RECEIPT_DOCUMENT');
  }
  async function mark(tool,receiptId=null) {
    safe();
    const frame=receiptId && page.mainFrame(),owner=receiptId && marks.get(frame);
    const stamp=receiptId && await frame.evaluate(()=>performance.timeOrigin);
    await Promise.all([...marks].filter(([f])=>!f.isDetached()).map(([,m])=>m.view.mark(tool)));
    if (receiptId) {
      if (receiptStart || !Number.isFinite(stamp) || frame!==page.mainFrame() || frame.isDetached() ||
          owner!==marks.get(frame) || owner && owner.origin!==stamp) throw Error('E_INTERACTIVE_RECEIPT_WINDOW');
      const data=owner?.view.current();
      const action=data?.actions.at(-1);
      receiptDocument={frame,stamp};
      receiptStart={id:receiptId,frame,owner,stamp,action,
        monitored:action?.tool===tool && tick(action.at_ms) && !data.coverage.gap};
    }
  }
  // A write mark can precede an MCP refresh or SDK location. Check the
  // actual invocation in UTC as well as the mark in this document's clock.
  async function waitReceipt(id,invoked,timeout=4000,onNotice,sampleNotice=false,selected=null) {
    const views=[...marks].filter(([frame,{view}])=>{
      const data=view.current?.();
      return (!selected || view===selected) && !frame.isDetached() &&
        tick(data?.actions.at(-1)?.at_ms) && !data.coverage.gap;
    });
    if (!views.length || !Number.isSafeInteger(invoked)) return null;
    let timer;
    try {
      const visible=new Promise(resolve=>{
        timer=setTimeout(()=>resolve(null),timeout);
        const deadline=performance.now()+timeout;
        changed=()=>{
          if (disposed || blocked || page.isClosed() || performance.now()>deadline) return resolve(null);
          let receipt=null,component=null,notice=null,sample=null;
          for (const [frame,{view}] of views) {
            const data=view.current();
            if (frame.isDetached() || marks.get(frame)?.view!==view || data.coverage.gap) continue;
            const seen=new Set();
            for (let i=data.events.length-1;i>=0;i--) {
              const event=data.events[i];
              if (event.at_ms<=data.actions.at(-1).at_ms) break;
              if (seen.has(event.node)) continue;
              seen.add(event.node);
              const kind=data.channels[event.channel].kind;
              if (!event.visible || !event.text?.trim() || event.in_dialog || kind==='modal' ||
                  !Number.isSafeInteger(event.wall_ms) || event.wall_ms<invoked || event.wall_ms>Date.now()) continue;
              const ref={frame_index:records.indexOf(view),event_index:i};
              if (event.source===id) receipt??=ref;
              // An unattributed status, message or toast can be background progress.
              // Keep it in the monitor without consuming the one write's receipt window.
              if (!event.source && (kind==='success' || kind==='error')) component??=ref;
              if (!event.source && (kind==='toast' || kind==='message')) notice??=ref;
              // In a native sample the text match selects the frame trigger only.
              // sampleReceipt checks uniqueness and freshness around capture.
              if (sampleNotice && (!event.source || event.source===id) && sampleNotice(event.text)) sample??=ref;
            }
          }
          // An unbound, unmatched component is still recorded and classified,
          // but must not spend the one native frame on unrelated activity.
          if (sampleNotice && (sample || receipt)) return resolve(sample ?? receipt);
          // A generic flash can disappear before a trusted receipt arrives.
          // Start one supplemental image, leaving the main window open.
          if (notice && onNotice) {
            const notify=onNotice;
            onNotice=null;
            notify(notice);
          }
          if (!sampleNotice && (receipt || component)) resolve(receipt ?? component);
        };
        changed();
      });
      return await Promise.race([visible,wait.then(()=>null)]);
    } finally {
      clearTimeout(timer);
      changed=null;
    }
  }

  // Only absence of a monitor at dispatch permits an immediate independent
  // sample. A timeout or a lost signal cannot grant another sampling window.
  async function sampleReceipt(id,invoked,onNotice,select,capture,timeout=4000) {
    // Pin the document and monitoring availability before the write, not
    // when the SDK returns. A missing mark in a new document is not an opt-out.
    const start=receiptStart;
    receiptStart=undefined;
    const fail=()=>{throw Error('E_INTERACTIVE_RECEIPT_WINDOW');};
    if (!start || start.id!==id || !Number.isSafeInteger(invoked)) fail();
    const {frame,owner,monitored}=start;
    const signal=monitored?await waitReceipt(id,invoked,timeout,onNotice,select,owner.view):null;
    async function current() {
      safe();
      const stamp=await frame.evaluate(()=>performance.timeOrigin);
      const now=Date.now();
      if (disposed || stamp!==start.stamp || frame!==page.mainFrame() ||
          frame.isDetached() || owner!==marks.get(frame) ||
          invoked>=now || now>invoked+12000) fail();
      if (!owner) return;
      const {events,baseline,coverage,actions}=owner.view.current();
      const event=signal && events[signal.event_index];
      // A second toast must not cause a still-visible earlier success to
      // become the new observation. A dismissed node and a fresh one differ.
      const visible=new Map();
      for (const item of [...baseline,...events]) visible.set(item.node,item);
      for (const item of visible.values())
        if (item!==event && item.visible && item.text && select(item.text)) fail();
      if (start.action!==actions.at(-1)) fail();
      if (!monitored) return;
      // waitReceipt filters foreign and early events. A timeout must not
      // turn those discarded matches into permission to continue.
      for (const item of events) {
        if (!item.visible || !item.text || !select(item.text)) continue;
        // A dismissed post-dispatch match remains part of this write's
        // history. Only a dismissed pre-existing baseline may be replaced.
        if (signal && item!==event || item.source && item.source!==id || item.in_dialog ||
            !(item.at_ms>start.action.at_ms) || !Number.isSafeInteger(item.wall_ms) ||
            item.wall_ms<=invoked || item.wall_ms>now) fail();
      }
      if (!signal) throw new ReceiptGap();
      if (owner.view!==records[signal.frame_index]) fail();
      if (!event?.visible || event.wall_ms<=invoked || event.wall_ms>now ||
          baseline.some(e=>e.visible && e.node===event.node && e.text===event.text) ||
          events.some((e,i)=>e.node===event.node && i<signal.event_index &&
            e.visible && e.text===event.text && e.wall_ms<=invoked)) fail();
      if (events.slice(signal.event_index+1).some(e=>e.node===event.node)) {
        if (visible.get(event.node)?.visible) fail();
        throw new ReceiptGap();
      }
      if (coverage.gap) throw new ReceiptGap();
    }
    await current();
    await capture();
    await current();
    sampled=signal;
    return signal;
  }

  async function visibleReceipt(signal,phase,point='receipt') {
    if (!signal || disposed || blocked || page.isClosed()) return false;
    const view=records[signal.frame_index];
    await view.mark(point+'_'+phase);
    const data=view.current(),event=data.events[signal.event_index];
    return !data.coverage.gap && tick(data[point+'_'+phase+'_ms']) &&
      [...marks].some(([frame,m])=>!frame.isDetached() && m.view===view) &&
      !data.events.slice(signal.event_index+1).some(item=>item.node===event.node);
  }

  async function finish(cancelled,resolveRefusal,actions=step.actions,finalScan=true,reading=undefined) {
    disposed=true;
    changed?.();
    for (const pair of Object.entries(listeners)) page.off(...pair);
    if (!blocked) await Promise.allSettled(tasks);

    const feedback=await Promise.all(records.map(async view=>blocked?
      view.interrupt(new Promise(resolve=>page.once('close',resolve))):await view.close(finalScan)));
    const {late_responses,requests,ended_at}=await traffic.snapshot();
    const technical=stopTech();
    const refusal=resolveRefusal?.(requests.filter(r=>r.write));
    const basis=h.required_steps[step.step_id];
    const required=!!basis;
    if (cancelled) gap=true;
    const findings=[];
    const gaps=new Set();
    if (blocked) findings.push(finding('原生弹框','发生未获准处理的浏览器原生弹框','pending'));
    // Keep occurrence identities and timing. No arbitrary page text is persisted.
    // A tool may report non-dispatch after the pre-dispatch mark.
    const tools=['observe',...markedActions(actions).map(a=>a.kind)];
    const write=actions.find(action=>action.write);
    // Compare only the cleared SDK reading, while original event text is
    // still available. Standalone sample callers can use the selected node.
    const message=step.credential_entry ? null : reading===undefined && sampled ?
      feedback[sampled.frame_index]?.events[sampled.event_index]?.text : reading;
    const filtered=[];
    for (const [fi,view] of feedback.entries()) {
      if (!completeFrame(view,tools)) gaps.add('网页提示时段或动作标记不完整');
      if (view.coverage.gap) gaps.add('文档切换或提示监听中断');
      for (const limit of view.coverage.limits||[]) {
        if (['dynamic-frame','detached-frame','popup','canvas'].includes(limit)) gaps.add(limit);
      }
      // Keep attribution without persisting foreign page identifiers.
      if (write) for (const event of view.events)
        event.receipt_origin=!event.source?'unbound':event.source===write.id?'action':'other';
      if (!write) for (const ev of view.events) {
        if (ev.source && ev.source!==actions.at(-1)?.id) ev.receipt_origin='other';
      }
      for (const [i,ev] of [...view.baseline,...view.events].entries()) {
        const compare=ev.visible && !!ev.text && typeof message==='string' && !!message;
        const original=ev.text;
        if (!refusal || ev.source!==refusal.action) delete ev.source;
        if (ev.text && poc) {
          // Login and recovery never contribute business feedback text.
          if (step.credential_entry || poc.stopped()) ev.text='（认证或停点画面未收录）';
          else {
            try {await poc.clean(ev.text);}
            catch {ev.text='（认证内容未收录）';}
          }
        } else if (ev.text) {
          const clean=host.describeFeedback?.(ev.text);
          ev.text=typeof clean==='string' && clean.trim()?clean.slice(0,180):'（受控内容）';
        }
        if (compare && ev.text!==original) {
          // Never let an adapter's replacement look like a literal observation.
          if (!poc) ev.text='（受控内容）';
          ev.receipt_match=original===message;
          filtered.push([fi,i-view.baseline.length,ev.node,ev.receipt_match]);
        }
      }
    }
    feedback.forEach((view,index)=>findings.push(...feedbackFindings(view,required,index,refusal)));
    if (gap) gaps.add(cancelled?'观察在停点收尾':'页面或框架发生变化');
    const trouble=technical.signals.filter(s=>s.channels.some(c=>['error','pageerror'].includes(c)));
    const failures=requests.filter(row=>row.transport==='failed' || row.http_status>=400);
    for (const sig of trouble) findings.push(finding('技术异常','页面 '+sig.channels.join(' / ')+' 信号，尚未确定业务影响','pending'));
    for (const row of failures) findings.push({...finding('自然流量','请求 '+row.index+' · '+(row.http_status||row.transport)+
      (row.write?' · '+row.write:' · 未证明与本步对象有关'),row.write && !refusal?'pending':'note'),request_index:row.index});
    for (const item of late_responses) {
      const {source_step_id,request_index,http_status,transport}=item;
      findings.push({...finding('迟到响应',source_step_id+' · 请求 '+request_index+' · '+(http_status?http_status+' · ':'')+transport,
        traffic.blocks(item)?'pending':'note'),source_step_id,request_index});
    }
    const techMissing=technical.coverage.script==='unavailable';
    const bodyTimeout=requests.some(row=>row.body_timeout);
    const partial=traffic.partial() || technical.coverage.network==='unavailable' || blocked;
    // 两个监听器独立注册。脚本监听失败不抹去仍可用的自然请求窗口或已收到的事件。
    const techObserved=!techMissing || technical.coverage.network!=='unavailable' || traffic.available() ||
      technical.signals.length || requests.length || late_responses.length;
    const covered=feedback.some(v=>tick(v.coverage.started_ms));
    const state=(missing,part,found)=>missing?'missing':part?'partial':found?'detected':'clear';
    const monitoring={source:'standard',kind:step.actions.length?'action':'read',required,
      feedback:{status:state(!covered,gaps.size||blocked,findings.some(f=>['网页提示','原生弹框'].includes(f.source))),
        events:covered?feedback.reduce((n,v)=>n+v.events.length,0):null,
        reason:covered?[...gaps].join('、'):'未能建立网页提示观察'},
      technical:{status:state(!techObserved,techMissing || partial || bodyTimeout,trouble.length+failures.length+late_responses.length),
        events:technical.signals.length+failures.length+late_responses.length,
        reason:[bodyTimeout && '写入响应正文读取超时', (techMissing || partial) && '技术通道部分不可用或请求来源不可确认']
          .filter(Boolean).join('、') || '限同页脚本信号与可归属的自然请求'}};
    if (required) monitoring.basis=basis;
    if ([monitoring.feedback,monitoring.technical].some(s=>['missing','partial'].includes(s.status)))
      monitoring.verdict=required?'insufficient':'note';
    if (monitoring.verdict==='insufficient')
      findings.push(finding('监测覆盖','必验的无错时段未完整覆盖','insufficient'));
    for (const item of findings) item.observed_step_id=step.step_id;
    return {monitoring,signals:{started_at,ended_at,native,
      termination:cancelled?'cancelled':'complete',feedback,...(filtered.length && {filtered}),technical,traffic:requests,late_responses},findings};
  }
  // Use the already registered main-frame handle. Action marks alone are
  // broadcast to every frame and cannot locate the actual native observation.
  function mainDocument() {
    const frame=page.mainFrame(), mark=marks.get(frame);
    if (!mark || frame.isDetached() || mark.view.current().coverage.gap) return null;
    return {frame_index:records.indexOf(mark.view),timeOrigin:mark.origin};
  }
  function currentFeedback() {
    return records.map(view=>view.current());
  }
  return {mark,guard,finish,traffic,waitReceipt,sampleReceipt,visibleReceipt,mainDocument,currentFeedback,
    checkReceiptDocument,signal:stop.signal,blocked:()=>blocked};
}
// Playwright and the executor both record host UTC timestamps. Frame-local
// performance marks are not comparable to these times.
function orderedReadbacks(actions,checks,preparingWrite=false) {
  const actual=actions.filter(a=>a.dispatched);
  const write=actual.findIndex(a=>a.write);
  const previous=write<0?actual.at(-1):actual[write-1];
  return checks.every(({phase,at})=>{
    if (typeof at!=='string') return false;
    if (phase==='after') return !actual.length || at>=actual.at(-1).evidence?.ended_at;
    return phase==='before' && (preparingWrite || write>=0) && (!previous || at>=previous.evidence?.ended_at) &&
      (write<0 || at<=actual[write].evidence?.started_at);
  });
}

// This can annotate a known success only *after* the independent checks
// and write reconciliation. It never supplies evidence for either one.
function capturedWriteSuccess(row,item,frame,event,invoked) {
  const marked=markedActions(row.actions);
  const pos=marked.findIndex(a=>a.write);
  const image=row.images?.find(pic=>pic.point==='receipt' && pic.feedback_ref?.frame_index===item.frame_index &&
    pic.feedback_ref.event_index===item.event_index);
  if (!marked[pos]?.dispatched || !image?.full_page || image.missing_reason ||
      image.onsite?.decision!=='verified' || image.object_ref!==row.write.subject ||
      event.in_dialog!==false || !['action','unbound'].includes(event.receipt_origin) ||
      !Number.isSafeInteger(invoked) || !(invoked<=event.wall_ms && event.wall_ms<=Date.parse(image.captured_at)) ||
      !(frame.actions[pos+1]?.at_ms<event.at_ms && event.at_ms<=frame.receipt_start_ms &&
        frame.receipt_start_ms<=frame.receipt_end_ms) ||
      frame.events.slice(item.event_index+1).some(e=>e.node===event.node && e.at_ms<=frame.receipt_end_ms)) return false;
  const next=marked[pos+1];
  if (!next) return true;
  const [response]=row.write.traffic;
  return row.write.traffic.length===1 && response.accepted===true && response.transport==='finished' &&
    response.http_status>=200 && response.http_status<300 && frame.receipt_end_ms<=frame.actions[pos+2]?.at_ms &&
    image.completed_at<=next.evidence?.started_at;
}

// A denial qualifies its own assertion. A reason such as lack of permission
// must not cancel a separate failure in this notice.
function reportsError(text) {
  for (const clause of text.split(/[，,。！!；;：:.\r\n]|但是|不过|但/)) {
    const match=clause.trim().match(/(?:错误|出错|失败|异常|\b(?:error|failed|failure))$/i);
    if (!match) continue;
    const prefix=match.input.slice(0,match.index).trim();
    if (/(?:无|没有|没|未|未见|不存在|不含|不曾|不会)(?:发生|出现|发现|检测到|遇到)?\s*(?:任何|新的?|明显|相关|其他)?\s*(?:系统|网络|业务|应用|服务|服务端|程序|操作|执行|校验|保存|提交|请求|上传)?\s*$/.test(prefix)) continue;
    if (!/并非|不是|未发现|未检测到|已解决|如果|若发生|若出现|\b(?:no|not|without|resolved)\b/i.test(prefix)) return true;
  }
  return false;
}

// Generic notification roles do not establish a verdict. Use only a fresh,
// attributable message on the native read's document. Keep ambiguous copy pending.
function noticeKind(row,frame,index,event) {
  const doc=row.native_readback?.notice_document, text=event.text;
  if (!doc || frame.frame || doc.frame_index!==index || !tick(doc.timeOrigin) ||
      frame.document?.timeOrigin!==doc.timeOrigin || !event.visible || event.in_dialog ||
      !['message','notification','toast'].includes(frame.channels[event.channel].kind) ||
      !['added','shown','changed'].includes(event.change) || event.receipt_origin==='other' ||
      typeof text!=='string' || !text.trim() || !tick(event.at_ms) ||
      !tick(frame.actions.at(-1)?.at_ms) || event.at_ms<=frame.actions.at(-1).at_ms ||
      !tick(frame.coverage?.ended_ms) || event.at_ms>frame.coverage.ended_ms ||
      frame.baseline.some(e=>e.visible && (e.text===text || e.node===event.node && event.change!=='changed'))) return;
  if (reportsError(text)) return 'error';
  if (/未发现|没有|不存在|无|并非|已解决|未发生|未检测到|\b(?:no|not|without|resolved)\b/i.test(text)) return;
  if (!/(?:成功|完成|\b(?:success|successful|completed|saved))\s*[!！。.]*$/i.test(text) ||
      /未成功|不成功|未完成|错误|出错|失败|异常|\b(?:error|failed|failure)\b/i.test(text)) return;
  if (frame.events.filter(e=>e.visible && e.text===text).length!==1) return;
  if (row.checks.some(c=>c.kind==='native' && c.phase==='after' && !c.private &&
      c.expected===text && c.actual===text && c.passed)) return 'success';
}

// Keep the transport evidence. A single attributable disconnect already
// appears as an unknown write, including its uniquely linked browser signal.
function reviewDisconnect(row,invoked) {
  const {write,signals,actions}=row;
  if (write?.outcome!=='unknown' || !Number.isSafeInteger(invoked) ||
      write.subject!==row.object_ref || !write.id || write.traffic?.length!==1 ||
      !actions.some(a=>a.id===write.action_id && a.write===write.id && a.dispatched)) return;
  const candidates=signals.traffic.filter(t=>t.write || t.receipt_state==='unattributed');
  const request=candidates[0];
  if (candidates.length!==1 || request.write!==write.id || request.transport!=='failed' ||
      request.http_status!==null || !request.matches?.length || 'accepted' in request ||
      ![undefined,'missing'].includes(request.receipt_state) || !(Date.parse(request.started_at)>=invoked)) return;
  const index=request.index;
  row.monitoring.technical.write_risk_request=index;
  const paired=signals.technical.signals.filter(s=>s.resource_request_index===index);
  const linked=paired.length===2 && ['failed','error'].every(kind=>
    paired.some(s=>s.channels.length===1 && s.channels[0]===kind));
  const trouble=signals.technical.signals.filter(s=>s.channels.some(c=>['error','pageerror'].includes(c)));
  let n=0;
  for (const finding of row.findings) {
    if (finding.source==='技术异常') {
      const signal=trouble[n++];
      if (!linked || !paired.includes(signal)) continue;
      finding.request_index=index;
    } else if (finding.source!=='自然流量' || finding.request_index!==index) continue;
    finding.status='note';
    finding.impact='写入未知 · 请求 '+index+' 传输中断，结果未核实';
    finding.recommendation='单列写入风险，只读核实，禁止重提';
  }
}

function reviewSuccess(row,invoked) {
  reviewDisconnect(row,invoked);
  const {write,actions,checks,findings,native_readback:native}=row;
  const actor=native?.verification_actor;
  const last=actions.filter(a=>a.dispatched).at(-1);
  if (native && (!['codex','midscene'].includes(actor) || !last?.evidence?.receipt?.ref ||
      native.action_receipt_ref!==last.evidence.receipt.ref)) return;
  if (native && row.monitoring.required) for (const item of findings) {
    if (item.source!=='网页提示' || item.status!=='pending') continue;
    const frame=row.signals.feedback[item.frame_index], event=frame.events[item.event_index];
    if (noticeKind(row,frame,item.frame_index,event)==='error') {
      item.status='failed';
      item.recommendation='对照原步骤的明确要求检查';
    }
  }
  if (!findings.length || row.stop || !actions.some(a=>a.dispatched) ||
      !orderedReadbacks(actions,checks) || !checks.some(c=>c.phase==='after') ||
      !checks.every(c=>c.passed && c.actor===(native && c.phase==='after'?actor:'playwright')) ||
      (actions.some(a=>a.write) && (write?.outcome!=='accepted' || write.subject!==row.object_ref))) return;
  for (const item of findings) {
    if (item.source!=='网页提示') continue;
    const frame=row.signals.feedback[item.frame_index],event=frame.events[item.event_index];
    if (frame.channels[event.channel].kind!=='success' &&
        !(native && item.status==='pending' && noticeKind(row,frame,item.frame_index,event)==='success')) continue;
    if (native) {
      // A typed component does not identify the subject. Match the current
      // native observation, dispatch and document clock before annotating it.
      if (!event.visible || !event.text || event.text==='（受控内容）' || event.in_dialog ||
          event.receipt_origin==='other' || !(event.at_ms>frame.actions.at(-1)?.at_ms) ||
          !checks.some(c=>c.phase==='after' && c.kind==='native' && c.actual===event.text) ||
          (write && (!last.write || !Number.isSafeInteger(invoked) || !(event.wall_ms>=invoked)))) continue;
    }
    const matched=!native && write && 'receipt_origin' in event
      ?capturedWriteSuccess(row,item,frame,event,invoked)
      :event.at_ms>=frame.actions.at(-1)?.at_ms;
    if (!matched) continue;
    item.status='note';
    item.recommendation='成功组件与本步独立回读一致，仅作附注';
  }
  const remaining=findings.some(item=>['网页提示','原生弹框'].includes(item.source) && item.status!=='note');
  if (!remaining && row.monitoring.feedback.status==='detected') row.monitoring.feedback.status='clear';
}
module.exports={ReceiptGap,observeTraffic,feedbackFindings,beginWindow,orderedReadbacks,reviewSuccess};
