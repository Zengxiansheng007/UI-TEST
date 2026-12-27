'use strict';
// The SDK client is scoped to one stage. Browser traffic is never intercepted.
const {createRequire}=require('node:module');
const {resolve}=require('node:path');
const {createHash,randomUUID}=require('node:crypto');
const fs=require('node:fs');
const fields=['provider','model','destination','proxy'];
const digest=value=>createHash('sha256').update(value).digest('hex');
const stop=reason=>{throw Error('E_MIDSCENE_MODEL_'+reason);};

function routeOf(input) {
  if (!input || fields.some(k=>typeof input[k]!=='string' || !input[k].trim())) stop('ROUTE');
  return Object.fromEntries(fields.map(k=>[k,input[k]]));
}
function approved(scope,role,backup) {
  const primary=routeOf(scope);
  if (primary.model.startsWith('{')) {
    const names=JSON.parse(primary.model);
    primary.model=Object.hasOwn(names,role)?names[role]:names.default;
  }
  if (!backup) return primary;
  if (!scope.fallback || scope.fallback==='none') return {};
  if (scope.fallback.startsWith('{')) return routeOf(JSON.parse(scope.fallback));
  return {...primary,model:scope.fallback};
}
function address(value,proxy=false) {
  let u;
  try {u=new URL(value);} catch {stop('ROUTE');}
  if (u.username || u.password || u.search || u.hash ||
      (proxy ? u.origin!==value : u.href!==value || value.endsWith('/')) ||
      !(u.protocol==='https:' || u.protocol==='http:' && u.hostname==='127.0.0.1')) stop('ROUTE');
  return u;
}
function differences(scope,role,route,backup) {
  const expected=approved(scope,role,backup);
  const changed=fields.filter(k=>route[k]!==expected[k]);
  return backup && changed.length?['fallback']:changed;
}
function reportUsage(reply) {
  const keys=['prompt_tokens','completion_tokens','input_tokens','output_tokens','total_tokens'];
  const usage=Object.fromEntries(keys.filter(k=>Number.isSafeInteger(reply?.usage?.[k]) &&
    reply.usage[k]>=0).map(k=>[k,reply.usage[k]]));
  return Object.keys(usage).length?usage:'unknown';
}
function amount(item) {
  if (!Number.isFinite(item?.amount) || item.amount<0 || !/^[A-Z]{3}$/.test(item.currency)) return 'unknown';
  return {amount:item.amount,currency:item.currency};
}

// The SDK's locator body remains subject to the original strict viewport
// comparison. Only these two transport settings may change after verification.
function priorityRequest(scope,service,route,suffix,input) {
  const selected=value=>value?.reasoning_effort!==undefined || value?.service_tier!==undefined;
  if (!selected(scope) && !selected(service) && input.service_tier===undefined) return;
  const approved=value=>value?.reasoning_effort==='high' && value.service_tier==='priority';
  if (!approved(scope) || !approved(service) || service.fallback || scope.fallback!=='none' ||
      service.family!=='gpt-6' || service.protocol!=='openai-responses' || suffix!=='/responses' ||
      route.model!=='gpt-6.3-astra' || selected(input) || input.stream!==false || input.store!==false ||
      input.reasoning?.effort!=='low' || input.reasoning.context!=='current_turn')
    stop('PRIORITY_SCOPE');
  return {reasoning_effort:scope.reasoning_effort,service_tier:scope.service_tier};
}

function responseModel(name,actual) {
  if (actual===name) return name;
  if (typeof actual==='string' && actual.startsWith(name+'-')) {
    const date=actual.slice(name.length+1);
    if (/^\d{4}-\d{2}-\d{2}$/.test(date) && Number.isFinite(Date.parse(date)) &&
        new Date(date).toISOString().slice(0,10)===date) return actual;
  }
  return 'unverified';
}

function verifyPriority(result,reply,route) {
  result.response_model=responseModel(route.model,reply?.model);
  const tier=reply && Object.hasOwn(reply,'service_tier')?reply.service_tier:undefined;
  result.service_tier_type=tier===undefined?'missing':tier===null?'null':Array.isArray(tier)?'array':typeof tier;
  const {input_tokens,output_tokens,total_tokens}=result.usage;
  const valid=result.status===200 && reply?.status==='completed' &&
    reply.error==null && reply.incomplete_details==null && result.response_model!=='unverified' &&
    (reply.reasoning?.effort===undefined || reply.reasoning.effort==='high') &&
    input_tokens>0 && output_tokens>0 && input_tokens+output_tokens===total_tokens;
  // An error body cannot establish the tier used for a successful request.
  result.service_tier=valid && ['priority','fast','default','flex','standard','auto'].includes(tier)?tier:'unverified';
  result.priority_verified=valid && (tier==='priority' || tier==='fast');
  if (!valid) result.priority_status='invalid_response';
  else if (tier==null) result.priority_status='pending_confirmation';
  else if (result.priority_verified) result.priority_status='verified';
  else result.priority_status=result.service_tier==='unverified'?'invalid_tier':'non_priority';
  return result.priority_verified || result.priority_status==='pending_confirmation';
}

// Only the isolated test fixture can promise zero charges. Post hoc
// estimates and reported usage cannot enforce a monetary limit.
function costProblem(cost,route) {
  if (cost==='approved-unlimited') return;
  if (cost==='zero' && new URL(route.destination).origin.startsWith('http://127.0.0.1:')) return;
  return 'COST_UNVERIFIED';
}

function transport(route,midsceneRoot) {
  if (route.destination.startsWith('http:') && route.proxy==='direct' && !midsceneRoot)
    return {post:(url,options)=>fetch(url,options)};
  if (!midsceneRoot) stop('TRANSPORT');
  // Resolve the same dispatcher implementation as this specific SDK.
  const web=createRequire(resolve(midsceneRoot,'package.json')).resolve('@midscene/web/playwright');
  const core=createRequire(web).resolve('@midscene/core');
  const {Agent,ProxyAgent,fetch:post}=createRequire(core)('undici');
  const dispatcher=route.proxy==='direct'?new Agent():new ProxyAgent({uri:route.proxy});
  return {post:(url,options)=>post(url,{...options,dispatcher}),close:()=>dispatcher.close()};
}

function connection({modelService:service,decision,page,midsceneRoot,outputRoot,requestLimit,validateModelPage,actor,poc}) {
  let current,stopped,local;
  const routes=structuredClone(service?.routes || {});
  const fallback=service?.fallback && structuredClone(service.fallback);
  const modelConfig={},slots=new Map();
  // Explicit isolated SDK slots prevent an ambient default or telemetry endpoint
  // from receiving the request. Only the scoped transport resolves the marker.
  for (const role of ['default','locate','planning','insight']) {
    const prefix=role==='default'?'MIDSCENE_MODEL_':'MIDSCENE_'+role.toUpperCase()+'_MODEL_';
    const route=routes[role]??routes.default;
    const base='https://'+role+'.invalid/v1';
    slots.set(base,role);
    modelConfig[prefix+'BASE_URL']=base;
    modelConfig[prefix+'NAME']=route?.model || 'disabled';
    modelConfig[prefix+'FAMILY']=service?.family || 'gpt-6';
    modelConfig[prefix+'API_KEY']='local-dispatch-only';
    modelConfig[prefix+'RETRY_COUNT']='0';
    modelConfig[prefix+'PROTOCOL']=service?.protocol || 'openai-responses';
    modelConfig[prefix+'STREAM_MODE']='non-stream';
  }
  function emit(owner,model_event,data) {
    const {task_id,run_id}=decision;
    const row={task_id,run_id,step_id:owner.step.step_id,action_id:owner.id,at:new Date().toISOString(),model_event,...data};
    if (!fs.existsSync(decision.journal)) stop('LEDGER');
    fs.appendFileSync(decision.journal,JSON.stringify(row)+'\n',{flush:true});
  }
  function deny(owner,reason,data={}) {
    owner.stopped=stopped=reason;
    if (!owner.local) emit(owner,'stop',{reason,last_status:owner.status??'unknown',...data});
    stop(reason);
  }
  const view=require('./model_viewport.cjs').viewport({page,poc,active:()=>current??local,deny});
  const receipt=require('./native_receipt.cjs').receiptFrame(page);
  // Midscene captures the current textarea even for a key-only action. Give
  // this new local capture a page guard, never a model transport owner.
  async function localEnter(step,invoke) {
    if (step.focused!==true || step.kind!=='press_key' ||
        step.key!=='Enter' || step.write) stop('LOCAL_ENTER');
    return localView(step,()=>invoke());
  }
  async function captureReceipt(agent,spec) {
    return localView({step_id:spec.step_id,id:spec.action_receipt_ref,intent:spec.action_target},
      owner=>receipt.capture(agent,spec,owner));
  }
  async function localView(step,invoke) {
    if (current || local || !poc) stop('LOCAL_ENTER');
    const grant=decision?.decisions.find(d=>d.allowed && d.step_id===step.step_id);
    if (!grant) stop('SCOPE');
    stopped=undefined;
    const owner=local={step,id:step.id,scope:structuredClone(grant.scope),target:step.intent,local:true};
    try {
      currentGrant(owner,'action');
      await validateModelPage?.();
      await view.inspect(owner);
      const result=await invoke(owner);
      if (owner.stopped) stop(owner.stopped);
      return result;
    } finally {local=undefined;}
  }
  function currentGrant(owner,phase) {
    try {return require('./first_consent.cjs').assertCurrent(decision,owner.step.step_id,phase);}
    catch {deny(owner,'REVOKED');}
  }
  function reserve(owner,details,body) {
    // Hold the task lock only for the check and durable debit. A crash after
    // debit may leave an unknown result, which still consumes one attempt.
    const lock=decision.journal+'.request-lock';
    try {fs.mkdirSync(lock);} catch {deny(owner,'LEDGER_BUSY');}
    try {
      const history=fs.readFileSync(decision.journal,'utf8').trim().split('\n').map(JSON.parse);
      if (!history.some(row=>row.instruction_ref) || history.some(row=>row.task_id!==decision.task_id))
        deny(owner,'LEDGER',{choices:['stop','verify-original-journal']});
      // A temporary project allowance cannot relax the hard task limit.
      // Preserve the task ceiling separately from this request's effective cap.
      const {model_calls:hardLimit,used}=require('./first_consent.cjs')
        .requestBudget(history,requestLimit,decision.model_calls);
      const grant=currentGrant(owner,details.kind);
      const {model_calls:limit}=require('./first_consent.cjs').requestBudget([],hardLimit,grant?.model_calls);
      const problem=costProblem(owner.scope.cost,details.route);
      if (problem)
        deny(owner,problem,{choices:['stop','use-guaranteed-pricing','request-new-decision']});
      if (limit!==undefined && used>=limit)
        deny(owner,'REQUEST_LIMIT',{model_calls:limit,used,remaining:0,choices:['stop','request-new-decision']});
      if (limit!==undefined && (details.route.proxy!=='direct' ||
          !['openai','openai-responses'].includes(service.protocol || 'openai-responses')))
        deny(owner,'RETRIES_UNVERIFIED',{choices:['stop','use-visible-transport','request-new-decision']});
      require('./model_viewport.cjs').saveInput(decision.journal,details.request_id,body,details.model_input);
      const channel=transport(details.route,midsceneRoot);
      emit(owner,'attempt',{...details,model_calls:hardLimit,effective_limit:limit,used:used+1,
        remaining:limit===undefined?undefined:limit-used-1,attempt:++owner.attempts});
      return channel;
    } finally {fs.rmdirSync(lock);}
  }
  async function createOpenAIClient(client,{baseURL}) {
    const role=slots.get(baseURL);
    if (!role || !current) stop('CLIENT');
    const owner=current;
    return client.withOptions({maxRetries:0,fetch:async(url,init)=>{
      if (current!==owner || owner.stopped) stop('CLIENT');
      if (init.method!=='POST' || !['/chat/completions','/responses'].some(s=>String(url)===baseURL+s))
        deny(owner,'CLIENT');
      try {
        const body=JSON.parse(init.body);
        const primary=routeOf(routes[role]??routes.default);
        if (body.model!==primary.model) deny(owner,'SCOPE',{missing:['model']});
        return await send(owner,role,primary,String(url).slice(baseURL.length),body,init.signal);
      } catch (error) {
        if (owner.stopped) throw error;
        deny(owner,error?.message==='E_MIDSCENE_MODEL_ROUTE'?'ROUTE':'UNVERIFIED',{role});
      }
    }});
  }
  async function run(step,fn,target=step.intent??step.target,insight) {
    stopped=undefined;
    const granted=decision?.decisions.find(d=>d.step_id===step.step_id && d.allowed);
    if (!granted || current || local) {
      stopped='SCOPE';
      stop(stopped);
    }
    const owner=current={step,target,insight,scope:structuredClone(granted.scope),id:step.id||randomUUID(),attempts:0};
    emit(owner,'action',{model_calls:requestLimit});
    try {
      // Substitutes can only exercise the isolated loopback fixture under a
      // limit. Never hand a bounded external task to a custom SDK adapter.
      const grant=currentGrant(owner,'action');
      const capped=decision.model_calls!==undefined || requestLimit!==undefined || grant?.model_calls!==undefined;
      const local=owner.scope.destination?.startsWith('http://127.0.0.1:');
      if (!service || (actor==='midscene-substitute' && capped && !local))
        deny(owner,'RETRIES_UNVERIFIED',{choices:['stop','use-visible-transport','request-new-decision']});
      // Native observations always carry a screenshot. Never route them
      // through the legacy path that accepts an unbound text-only scope.
      if ((insight || granted.native_verification) && !poc) deny(owner,'VIEW_SCOPE');
      await view.inspect(owner);
      currentGrant(owner,'action');
      return await fn();
    }
    finally {
      current=null;
      if (owner.stopped) stop(owner.stopped);
    }
  }
  async function insight(step,method,demand,fn) {
    const proof={method};
    const value=await run({step_id:step.step_id},()=>{
      proof.capture=receipt.attach(step,method,current);
      return fn();
    },demand,proof);
    if (!proof.request_id) stop('INSIGHT_RECEIPT');
    return {value,request_id:proof.request_id,...(proof.capture && {capture:proof.capture})};
  }
  async function send(owner,role,primary,suffix,input,signal) {
    if (owner.insight && (role!=='insight' || owner.received)) deny(owner,'INSIGHT_ROLE');
    const {scope}=owner;
    const recover=['retry','retry-and-switch','switch'].includes(scope.recovery);
    const choices=[primary];
    if (recover && fallback && scope.recovery!=='retry') choices.push(fallback);
    else if (recover && scope.recovery!=='switch') choices.push(primary);
    let reason;
    for (const selected of choices) {
      const route=routeOf(selected);
      const backup=selected!==primary;
      const missing=differences(scope,role,route,backup);
      if (missing.length) deny(owner,'SCOPE',{role,missing});
      address(route.destination);
      if (route.proxy!=='direct') address(route.proxy,true);
      if (new URL(page.url()).origin!==new URL(scope.entry).origin || page.isClosed?.()) deny(owner,'PAGE');
      if (input.stream) deny(owner,'STREAM');
      let priority;
      try {priority=priorityRequest(scope,service,route,suffix,input);}
      catch {deny(owner,'PRIORITY_SCOPE');}
      const body={...input,model:route.model};
      const key=route.destination.startsWith('https:') && await service.resolveKey?.({...route});
      if (route.destination.startsWith('https:') && !key) deny(owner,'KEY');
      let channel;
      const headers={'content-type':'application/json'};
      if (key) headers.authorization='Bearer '+key;
      const request_id=randomUUID();
      const kind=backup?'switch':reason?'retry':owner.attempts?'additional':'initial';
      try {
        await validateModelPage?.();
        const model_input=await view.verify(owner,body,suffix);
        if (priority) {
          body.reasoning={...body.reasoning,effort:priority.reasoning_effort};
          body.service_tier=priority.service_tier;
        }
        const bytes=JSON.stringify(body);
        signal?.throwIfAborted();
        if (current!==owner || new URL(page.url()).origin!==new URL(scope.entry).origin) deny(owner,'PAGE');
        const recipient=route.destination+suffix;
        const options={method:'POST',redirect:'manual',signal,headers,body:bytes};
        const details={request_id,role,slot:routes[role]?role:'default',kind,reason,route,
          model_input,body_sha256:digest(bytes),endpoint:suffix,...priority};
        let egress;
        if (model_input) {
          try {egress=require('./model_viewport.cjs').inspectPost(details,recipient,options,key);}
          catch { /* Never include a malformed body or request headers in errors. */ }
          if (!egress) deny(owner,'EGRESS');
        }
        channel=reserve(owner,details,body);
        let response,text,reply,transportFailed=false;
        try {
          response=await channel.post(recipient,options);
          text=await response.text();
          try {reply=JSON.parse(text);} catch { /* Missing usage is unknown. */ }
        } catch {
          // A body read failure after HTTP headers is not a missing response.
          transportFailed=response===undefined;
        }
        const status=owner.status=response?.status??'unknown';
        const result={request_id,status,usage:reportUsage(reply),estimate:amount(reply?.estimate),
          settled:amount(reply?.settled)};
        if (egress) result.egress={...egress,response_url:!response?.url?'unknown':
          response.url===recipient && !response.redirected?'matched':'mismatch'};
        const allowed=!priority || verifyPriority(result,reply,route);
        emit(owner,'result',result);
        if (result.egress?.response_url==='mismatch') deny(owner,'RECIPIENT');
        if (status>=300 && status<400) deny(owner,'REDIRECT');
        // Retry only the first unsatisfied locator request in this SDK call.
        // No SDK/action replay. Re-enter the normal page, viewport, grant
        // and budget checks with the same role, route and request input.
        if (priority && transportFailed && choices[1]===primary && owner.attempts===1 &&
            !owner.received && !owner.checked && !owner.stopped && !signal?.aborted &&
            !owner.step.dispatched && !owner.step.disposition && !owner.step.dispatch_outcome &&
            !owner.step.dispatch_count && !owner.step.write_state) {
          reason='transport';
          continue;
        }
        if (!allowed) deny(owner,'PRIORITY_UNVERIFIED');
        if (response?.ok && reply) {
          owner.received=true;
          if (owner.insight) owner.insight.request_id=request_id;
          return new Response(text,{status,headers:{'content-type':'application/json'}});
        }
        if (signal?.aborted) deny(owner,'ABORTED');
        if (status>=400 && status<500 && ![408,429].includes(status)) deny(owner,'REJECTED');
        reason=!response?'transport':response.ok?'parse':'HTTP '+status;
      } finally {await channel?.close?.();}
    }
    deny(owner,'NO_PROGRESS',{cause:reason});
  }
  async function verifyPoint(agent,name,param) {
    await view.checkAction();
    try {
      if (await require('./model_viewport.cjs').checkPoint(agent,name,param,current.step,service.verifyHit)) return;
    } catch { /* Site exceptions may include business values. */ }
    deny(current,'HIT');
  }
  return {run,insight,localEnter,captureReceipt,ownsReceipt:receipt.matches,releaseReceipt:receipt.release,
    bind:view.bind,checkAction:view.checkAction,verifyPoint,active:!!service || requestLimit!==undefined || !!decision,
    get stopped(){return stopped;},options:{modelConfig,createOpenAIClient,cache:false}};
}
module.exports={connection};

// Dry-run one planned role before opening a page. This checks configuration,
// never grants permission, and does not count as evidence of delivery.
if (require.main===module && process.argv[2]==='--check') {
  const {scope,role,route,backup=false}=JSON.parse(fs.readFileSync(process.argv[3],'utf8'));
  if (!['default','locate','planning','insight'].includes(role) || typeof backup!=='boolean') stop('ROUTE');
  const missing=differences(scope,role,routeOf(route),backup);
  if (!missing.length) {
    address(route.destination);
    if (route.proxy!=='direct') address(route.proxy,true);
  }
  const problem=!missing.length && Object.hasOwn(scope,'cost')?costProblem(scope.cost,route):undefined;
  console.log(JSON.stringify({role,missing,stop:problem}));
}
