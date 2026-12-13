'use strict';
// No active requests, response rewriting or request replay. The site-specific
// matcher sees the request in memory. Only the approved write key may leave it.
const {randomUUID}=require('node:crypto');
const {join}=require('node:path');

function observeTraffic(page,match) {
  const requests=new Map(),rows=[],pending=[];
  let armed=null,partial=false;
  function request(req) {
    let frame;
    try {frame=req.frame();} catch {partial=true;return;}
    if (frame.page()!==page) return;
    const method=req.method();
    const row={index:rows.length+1,method,transport:'pending',http_status:null,write:null,
      started_at:new Date().toISOString()};
    rows.push(row);
    requests.set(req,row);
    if (armed) {
      try {
        const key=match({method,body:req.postData(),url:req.url(),frame});
        if (key===armed || key?.write===armed) {
          row.write=armed;
          if (Array.isArray(key.matches))
            row.matches=key.matches.filter(field=>typeof field==='string' && /^[a-z_]{1,40}$/.test(field));
        }
      } catch {partial=true;}
    }
  }
  function response(res) {
    const row=requests.get(res.request());
    if (!row) return;
    row.http_status=res.status();
    if (row.write && typeof res.json==='function') {
      // Inspect only an already returned response. Keep no free text, identifiers
      // or raw payload in the run folder.
      pending.push((async()=>{
        try {
          const data=await res.json();
          const decisions=[data?.success,data?.accepted,data?.ok].filter(x=>typeof x==='boolean');
          if (decisions.length) row.accepted=decisions.every(Boolean);
        } catch { /* Transport only. A non-JSON response is not a decision. */ }
      })());
    }
  }
  function finish(req,transport) {
    const row=requests.get(req);
    if (!row) return;
    row.transport=transport;
    row.ended_at=new Date().toISOString();
    requests.delete(req);
  }
  const listeners={request,response,requestfinished:req=>finish(req,'finished'),
    requestfailed:req=>finish(req,/ABORTED|CANCELLED|CANCELED/i.test(req.failure?.()?.errorText)?'cancelled':'failed')};
  const stop=()=>{for (const pair of Object.entries(listeners)) page.off(...pair);return rows;};
  try {for (const pair of Object.entries(listeners)) page.on(...pair);}
  catch {stop();partial=true;}
  return {start(key){if (armed || !key) throw Error('E_INTERACTIVE_TRAFFIC');armed=key;},
    async flush(){await Promise.all(pending);},
    writes:key=>structuredClone(rows.filter(row=>row.write===key)),stop,partial:()=>partial};
}

function finding(source,impact,status) {
  const recommendation={pending:'核对与当前对象和业务结果的关系',failed:'对照原步骤的明确要求检查',
    insufficient:'保留监测缺口，不能据此确认全程无错',
    note:'与已核实的业务结果分列，保留范围说明'}[status];
  return {occurrence_id:randomUUID(),source,impact,recommendation,status};
}
const channels=[
  ['error','.el-message--error,.el-notification .el-icon-error,.ant-message-error,.ant-notification-notice-error,.next-message-error,.next-feedback-error,[role="alertdialog"]'],
  ['toast','.toast,.el-message,.ant-message-notice,.layui-layer-msg,.van-toast'],
  ['message','.message,[role="alert"],.el-form-item__error,.next-message,.next-feedback'],
  ['notification','.notification,.el-notification,.ant-notification-notice,[role="status"]'],
  ['modal','dialog,[role="dialog"],.el-message-box,.ant-modal,.next-dialog']
].map(([kind,selector])=>({kind,selector,severity:kind==='error'?'error':'unknown'}));
function feedbackFindings(view,required) {
  const result=[];
  const first=view.actions?.[0]?.at_ms;
  const seen=new Map();
  for (const ev of view.events) {
    if (Number.isFinite(first) && ev.at_ms<first) continue;
    if (!ev.visible) {seen.delete(ev.node);continue;}
    const rule=view.channels[ev.channel];
    if (seen.get(ev.node)===ev.text || !rule) continue;
    seen.set(ev.node,ev.text);
    if (rule.kind==='error' || rule.severity==='error' ||
        /失败|错误|异常|不允许|超时|无权限|未成功|不能为空|\b(error|failed|unsuccessful|denied)\b/i.test(ev.text)) {
      result.push(finding('网页提示','本步新增异常提示，节点 '+ev.node+'（'+rule.kind+'）',required?'failed':'pending'));
    }
  }
  return result;
}

async function beginWindow(h,page,binding,step,host) {
  const {watchFeedback}=require(join(h.observer,'feedback.cjs'));
  const {beginSignals}=require(join(h.observer,'technical.cjs'));
  const traffic=observeTraffic(page,host.matchTraffic);
  const stopTech=beginSignals(page,page,{},null,null);
  const marks=new Map(),records=[],tasks=[];
  const started_at=new Date().toISOString();
  let blocked=false,gap=false,disposed=false;
  const error=()=>{gap=true;};
  let release;
  const wait=new Promise(resolve=>{release=resolve;});
  // An unexpected native prompt is evidence. Do not answer it.
  let native=null;
  const dialog=d=>{native={type:d.type(),at:new Date().toISOString()};blocked=true;release('dialog');};
  const close=()=>{gap=true;release('closed');};
  const listen=frame=>{
    if (disposed || blocked || !frame || frame.isDetached()) return;
    const old=marks.get(frame);
    const task=(async()=>{
      try {
        const origin=await frame.evaluate(()=>performance.timeOrigin);
        if (old?.origin===origin || disposed || frame.isDetached()) return;
        const owner=frame===page.mainFrame()?null:{title:'frame',timeOrigin:origin};
        const view=await watchFeedback(frame,binding,{timeOrigin:origin},owner,
          {step_id:step.step_id,verify:{},feedback:{channels}},page);
        records.push(view);
        if (old) gap=true;
        marks.set(frame,{origin,view});
      } catch {error();}
    })();
    tasks.push(task);
    return task;
  };
  const listeners={dialog,close,framenavigated:listen};
  for (const pair of Object.entries(listeners)) page.on(...pair);
  await Promise.all(page.frames().map(listen));
  function safe() {
    if (blocked || page.isClosed()) throw Error('E_INTERACTIVE_PAGE_BLOCKED');
  }
  async function guard(fn) {
    safe();
    return Promise.race([fn(),wait.then(()=>{throw Error('E_INTERACTIVE_PAGE_BLOCKED');})]);
  }
  async function mark(tool) {
    safe();
    await Promise.all([...marks].filter(([f])=>!f.isDetached()).map(([,m])=>m.view.mark(tool)));
  }
  async function finish(cancelled) {
    disposed=true;
    for (const pair of Object.entries(listeners)) page.off(...pair);
    if (!blocked) await Promise.allSettled(tasks);
    const technical=stopTech(),requests=traffic.stop();
    const feedback=await Promise.all(records.map(async view=>blocked?
      view.interrupt(new Promise(resolve=>page.once('close',resolve))):await view.close()));
    const basis=h.required_steps[step.step_id];
    const required=!!basis;
    if (cancelled) gap=true;
    const findings=feedback.flatMap(view=>feedbackFindings(view,required));
    const gaps=new Set();
    if (blocked) findings.push(finding('原生弹框','发生未获准处理的浏览器原生弹框',required?'failed':'pending'));
    // Keep occurrence identities and timing. No arbitrary page text is persisted.
    for (const view of feedback) {
      if (view.coverage.gap) gaps.add('文档切换或提示监听中断');
      for (const limit of view.coverage.limits||[]) {
        if (['dynamic-frame','detached-frame','popup','canvas'].includes(limit)) gaps.add(limit);
      }
      for (const ev of [...view.baseline,...view.events]) {
        delete ev.source;
        if (ev.text) {
          const clean=host.describeFeedback?.(ev.text);
          ev.text=typeof clean==='string' && clean.trim()?clean.slice(0,180):'（受控内容）';
        }
      }
    }
    if (gap) gaps.add(cancelled?'观察在停点收尾':'页面或框架发生变化');
    const trouble=technical.signals.filter(s=>s.channels.some(c=>['error','pageerror'].includes(c)));
    const failures=requests.filter(row=>row.transport==='failed' || row.http_status>=400);
    for (const sig of trouble) findings.push(finding('技术异常','页面 '+sig.channels.join(' / ')+' 信号，尚未确定业务影响','pending'));
    for (const row of failures) findings.push(finding('自然流量','请求 '+row.index+' · '+(row.http_status||row.transport)+
      (row.write?' · '+row.write:' · 未证明与本步对象有关'),row.write?'pending':'note'));
    const techMissing=technical.coverage.script==='unavailable';
    const partial=traffic.partial() || technical.coverage.network==='unavailable' || blocked;
    const covered=feedback.some(v=>v.coverage.started_ms!==null);
    const state=(missing,part,found)=>missing?'missing':part?'partial':found?'detected':'clear';
    const monitoring={source:'standard',kind:step.actions.length?'action':'read',required,
      feedback:{status:state(!covered,gaps.size||blocked,findings.some(f=>['网页提示','原生弹框'].includes(f.source))),
        events:covered?feedback.reduce((n,v)=>n+v.events.length,0):null,
        reason:covered?[...gaps].join('、'):'未能建立网页提示观察'},
      technical:{status:state(techMissing && partial,techMissing || partial,trouble.length+failures.length),
        events:technical.signals.length+failures.length,
        reason:techMissing || partial?'技术通道部分不可用或请求来源不可确认':'限同页脚本信号与可归属的自然请求'}};
    if (required) monitoring.basis=basis;
    if ([monitoring.feedback,monitoring.technical].some(s=>['missing','partial'].includes(s.status)))
      monitoring.verdict=required?'insufficient':'note';
    if (monitoring.verdict==='insufficient')
      findings.push(finding('监测覆盖','必验的无错时段未完整覆盖','insufficient'));
    for (const item of findings) item.observed_step_id=step.step_id;
    return {monitoring,signals:{started_at,ended_at:new Date().toISOString(),native,
      termination:cancelled?'cancelled':'complete',feedback,technical,traffic:requests},findings};
  }
  return {mark,guard,finish,traffic,blocked:()=>blocked};
}
module.exports={observeTraffic,feedbackFindings,beginWindow};
