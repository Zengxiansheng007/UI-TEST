// Observe only the selected Page. No script text, URLs, stack traces or arbitrary IDs leave the listener.
function beginSignals(page,scope,spec,pendingWrites,document,frame) {
  const late=[];
  let closed=false;
  async function previousResponse(res) {
    const req=res.request(), source=pendingWrites.get(req);
    if (!source || !sameFrame(req)) return;
    pendingWrites.delete(req);
    const at=req.timing?.().startTime;
    if (!document || source.document.url!==document.url || source.document.timeOrigin!==document.timeOrigin ||
        source.frame && (source.frame.url!==frame?.url || source.frame.timeOrigin!==frame?.timeOrigin) ||
        at>0 && at<source.started) return;
    const {source_step_id,request_index,object}=source;
    const event={source_step_id,request_index,http_status:res.status(),offset_ms:performance.now()-started};
    if (source.source_ref) event.source_ref=source.source_ref;
    late.push(event);
    try {
      const body=await res.json();
      if (!closed && body?.[object.key]===object.value && typeof body.accepted==='boolean' &&
          (!body.accepted || res.ok())) event.accepted=body.accepted;
    } catch { /* Only HTTP status was observed in this window. */ }
  }
  const signals=[], pairs=new Map();
  const id=spec.response?.object?.value;
  const started=performance.now();
  const coverage={script:'page',network:spec.response?'object':'status-only'};
  const current=scope===page?page.mainFrame?.():scope;
  const sameFrame=req=>{
    try {return req.frame()===current;} catch {return false;}
  };
  const requests=new Set();
  const failures=new Map(), resourceErrors=[];
  // Resource console messages lack a frame id. A frame disappearing before
  // finalization does not restore ownership for this observation window.
  let canPair=typeof spec.requestIndex==='function' && scope===page && page.frames?.().length===1;
  const loseOwnership=()=>{canPair=false;};
  function request(req) {
    if (sameFrame(req)) requests.add(req);
    else loseOwnership();
  }
  function transport(req) {
    if (!requests.has(req)) return;
    const error=req.failure()?.errorText;
    const cancelled=/ABORTED|CANCELLED|CANCELED/i.test(error);
    const item=add(cancelled?'cancelled':'failed','');
    if (canPair && !cancelled && /^net::ERR_[A-Z0-9_]+$/.test(error)) failures.set(req,{error,item});
  }
  function response(res) {
    if (requests.has(res.request()) && res.status()>=400) add('http','',res.status());
  }
  function add(channel,text,http) {
    const offset_ms=performance.now()-started;
    // An explicit event identity is required to pair channels. Never collapse
    // recurring exceptions by message, component or time proximity alone.
    const eventId=/\[event:([a-zA-Z0-9_-]{1,64})\]/.exec(text)?.[1];
    // Page-level errors cannot identify one of several frame documents.
    const unambiguous=scope===page && (!page.frames || page.frames().length===1);
    const linked=unambiguous && typeof id==='string' && text.split(id).some((left,i,parts)=>
      i+1<parts.length && !/[a-zA-Z0-9_-]/.test(left.slice(-1)+parts[i+1].slice(0,1)));
    const key=eventId && JSON.stringify([eventId,linked,text]);
    const group=key && pairs.get(key);
    if (group && !group.channels.includes(channel) &&
        (channel==='pageerror' || group.channels.includes('pageerror'))) {
      group.channels.push(channel);
      group.offsets_ms.push(offset_ms);
      pairs.delete(key);
      return;
    }
    const item={channels:[channel],offsets_ms:[offset_ms],linked,...(http && {http_status:http})};
    signals.push(item);
    if (key) pairs.set(key,item);
    return item;
  }
  const log=msg=>{
    const channel=msg.type();
    if (!['error','warning','log','info','debug'].includes(channel)) return;
    const text=msg.text(),item=add(channel,text);
    if (!canPair || channel!=='error' || !item || !/^Failed to load resource: net::ERR_[A-Z0-9_]+$/.test(text)) return;
    try {
      const at=msg.location();
      if (at.url && (at.line??at.lineNumber)===0 && (at.column??at.columnNumber)===0 && msg.args().length===0)
        resourceErrors.push({url:at.url,text,item});
    } catch { /* Missing browser metadata leaves the original error unpaired. */ }
  };
  // Chromium can emit both requestfailed and a resource console error. Retain
  // both facts. Export only a verified index, never a URL or a console payload.
  function pairResources() {
    if (!canPair || !resourceErrors.length || !failures.size || page.frames?.().length!==1) return;
    for (const [req,{error,item}] of failures) {
      const url=req.url();
      if ([...requests].some(other=>other!==req && other.url()===url)) continue;
      const entries=resourceErrors.filter(e=>e.url===url && e.text==='Failed to load resource: '+error);
      if (entries.length!==1 || entries[0].item.channels.length!==1) continue;
      const index=spec.requestIndex(req);
      if (Number.isSafeInteger(index) && index>0) item.resource_request_index=entries[0].item.resource_request_index=index;
    }
  }
  const error=exception=>add('pageerror',String(exception.message??''));
  const listeners={console:log,pageerror:error};
  if (canPair) Object.assign(listeners,{frameattached:loseOwnership,framedetached:loseOwnership});
  let native;
  if (spec.native && spec.response && spec.write) {
    // Native execution does not arm the legacy Playwright page assertion.
    // Reuse only its scoped passive request window with this dispatch boundary.
    try {
      const timing={};
      const watch=require('./step_observation.cjs').watchResponse(page,spec.response,current,timing,
        ()=>performance.now()-started,spec.write,{startAtDispatch:true});
      native={watch,timing};
    } catch {coverage.network='status-only';}
  }
  if (coverage.network==='status-only') Object.assign(listeners,{request,response,requestfailed:transport});
  if (pendingWrites) {
    const own=listeners.response;
    listeners.response=res=>{own?.(res);void previousResponse(res);};
  }
  const stop=()=>{
    closed=true;
    native?.watch.close();
    for (const [type,handler] of Object.entries(listeners)) page.off?.(type,handler);
    try {pairResources();} catch { /* Detached or untraceable requests keep separate signals. */ }
    return {signals,coverage,...(late.length && {late_responses:late}),elapsed_ms:performance.now()-started};
  };
  try {
    if (typeof page.off!=='function' || typeof page.on!=='function') throw Error('listener support missing');
    for (const [type,handler] of Object.entries(listeners)) page.on(type,handler);
  } catch {
    stop();
    coverage.script='unavailable';
    if (!spec.response || spec.native) coverage.network='unavailable';
  }
  if (spec.native && document)
    stop.nativeScope={document:{before:{url:document.url,timeOrigin:document.timeOrigin}},...(frame && {frame})};
  if (native) stop.markDispatched=native.watch.markDispatched;
  if (native) stop.nativeResponse=async(source_step_id,source_ref)=>{
    const {origin,method,pathname,object}=spec.response;
    const receipt=await native.watch.finish((req,request_index,started)=>{
      if (pendingWrites && source_step_id && document && (!spec.frame || frame))
        pendingWrites.set(req,{source_step_id,request_index,started,document,frame,object,...(source_ref && {source_ref})});
    });
    return {timing:native.timing,interface_result:{...receipt,origin,method,pathname,object}};
  };
  return stop;
}

module.exports={beginSignals};
