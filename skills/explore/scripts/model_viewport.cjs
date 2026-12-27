'use strict';
const {createHash}=require('node:crypto');
const {isDeepStrictEqual:equal}=require('node:util');
const sha=bytes=>createHash('sha256').update(bytes).digest('hex');
const scopeName='poc-business-viewport+adjacent-rows+display-names';
// Audited static Midscene 1.17.7 gpt-6 locator instructions. Reject extensions
// and extra fields, including previous responses, arbitrary context and DOM.
const locator='6c2d4d40ad26aea2da945f9d88fff01fd6eaf6f472a669ce44ee08afcd726add';

// Midscene 1.17.7 default Chinese insight protocol. Only one current image,
// no reference images, DOM, temporal sequence, custom context or prompt suffix.
const insightSystem='ce65f40ea013de6f46e1c9aa1033f081a18be0c4fcbe568b4867ba708fbfae13';
const insightPrefix='This is the current screenshot to evaluate. Unless <DATA_DEMAND> explicitly asks for comparison or matching against reference images, base your answer on this screenshot and its contents when provided.';
function demandText(method,target) {
  const demand=method==='aiAssert'?{StatementIsTruthy:'Boolean, based on the current screenshot and its contents if provided, unless the user explicitly asks to compare with reference images, whether the following statement is true: '+target}:target;
  return '\n<PageDescription>\n\n</PageDescription>\n\n<DATA_DEMAND>\n'+
    (typeof demand==='string'?demand:JSON.stringify(demand,null,2))+'\n</DATA_DEMAND>\n  ';
}

function matches(body,image,text,expectedSystem=locator,priority) {
  const insight=expectedSystem===insightSystem;
  const system=body.input?.[0]?.content;
  return !!image && typeof system==='string' && sha(system)===expectedSystem && equal(body,{
    store:false,...(!insight && {text:{format:{type:'json_object'}}}),reasoning:{effort:priority?'high':'low',context:'current_turn'},
    ...(priority && {service_tier:'priority'}),
    model:body.model,stream:false,input:[
      {role:'system',content:system},
      {role:'user',content:[...(insight?[{type:'input_text',text:insightPrefix}]:[]),{type:'input_image',image_url:image,detail:insight?'high':'original'},
                            {type:'input_text',text}]}]});
}

function authorized(scope,poc) {
  return scope?.viewport===scopeName && typeof scope.data==='string' && !!scope.data.trim() &&
    poc?.source==='confirmed-test-data' && poc.environment==='test' &&
    scope.project===poc.product && scope.environment===poc.environment;
}

// Pin one native read (including its assertions) before any host positioning.
const {AsyncLocalStorage}=require('node:async_hooks');
const prepared=new AsyncLocalStorage();
function nativeView(agent,poc) {
  const view=agent.interface,page=view?.underlyingPage;
  const url=page?.url?.();
  let document;
  async function check() {
    // Offline SDK substitutes without a page never own a POC transport.
    if (poc || page?.mainFrame || url!==undefined) {
      const stamp=await page.mainFrame().evaluate(()=>performance.timeOrigin);
      document??=stamp;
      if (!url || page.url()!==url || page.isClosed?.() || !Number.isFinite(stamp) || stamp!==document)
        throw Error('E_MIDSCENE_VIEW');
    }
    if (agent.interface!==view || view?.underlyingPage!==page) throw Error('E_MIDSCENE_VIEW');
  }
  // The model creates a fresh owner per tool. Carry the earlier binding
  // through that call only, without adding anything to its prompt or log.
  return {check,run:fn=>prepared.run({page,url,document},fn)};
}

// Bind a single approved page to the SDK's original sample, never to a later
// screenshot of an animated page or to the stage's full-page report image.
function viewport({page,poc,active,deny}) {
  async function inspect(owner) {
    if (!poc && owner.scope.viewport!==scopeName) return;
    if (!authorized(owner.scope,poc?.scope)) deny(owner,'VIEW_SCOPE');
    try {
      await poc.inspect();
      if (owner.receipt && page.url()!==owner.receipt) throw Error('receipt page changed');
      const stamp=await page.mainFrame().evaluate(()=>performance.timeOrigin);
      const pin=prepared.getStore();
      if (pin && (pin.page!==page || pin.url!==page.url() || pin.document!==stamp))
        throw Error('page changed');
      if (!Number.isFinite(stamp) || owner.document!==undefined && stamp!==owner.document)
        throw Error('page changed');
      owner.document=stamp;
      await poc.clean(owner.target);
    } catch {deny(owner,'SURFACE');}
  }
  function bind(agent) {
    if (!poc) return;
    const view=agent.interface;
    if (view?.underlyingPage!==page || typeof view.screenshotBase64!=='function')
      throw Error('E_MIDSCENE_MODEL_VIEWPORT');
    const screenshot=view.screenshotBase64.bind(view);
    view.screenshotBase64=async()=>{
      const owner=active();
      if (!owner || owner.stopped || owner.receipt) throw Error('E_MIDSCENE_MODEL_VIEWPORT');
      await inspect(owner);
      const image=await screenshot();
      await inspect(owner);
      if (active()!==owner || typeof image!=='string' || !image.startsWith('data:image/jpeg;base64,'))
        deny(owner,'VIEWPORT');
      owner.image=image;
      return image;
    };
  }
  async function verify(owner,body,endpoint) {
    if (!poc && owner.scope.viewport!==scopeName) return;
    await inspect(owner);
    const system=body.input?.[0]?.content;
    const text=owner.insight?demandText(owner.insight.method,owner.target):'Find: '+owner.target;
    const image=owner.image;
    if (endpoint!=='/responses' || !matches(body,image,text,owner.insight?insightSystem:locator)) deny(owner,'INPUT');
    try {await poc.clean([system,text]);} catch {deny(owner,'SURFACE');}
    return {source:'current-business-viewport',image_sha256:sha(Buffer.from(image.split(',')[1],'base64')),
      text_sha256:sha(text),system_sha256:sha(system),object_sha256:sha(owner.scope.object)};
  }
  async function checkAction() {
    if (!poc) return;
    const owner=active();
    if (!owner || owner.stopped) throw Error('E_MIDSCENE_MODEL_HIT');
    if (!owner.received || owner.checked) deny(owner,'HIT');
    await inspect(owner);
    owner.checked=true;
  }
  return {bind,inspect,verify,checkAction};
}

// The SDK hook receives raw image coordinates. Resolve the same CSS point the
// SDK is about to use, then compare against today's unique business control.
async function checkPoint(agent,name,param,step,verifyHit) {
  const task=agent.dump?.executions?.at(-1)?.tasks?.at(-1);
  const ratio=task?.uiContext?.shrunkShotToLogicalRatio;
  const center=param?.locate?.center;
  if (name!==({aiTap:'Tap',aiInput:'Input'})[step.operation] ||
      task?.type!=='Action Space' || task.subType!==name || task.status!=='running' ||
      !Array.isArray(center) || center.length!==2 || !center.every(Number.isFinite) ||
      !Number.isFinite(ratio) || ratio<=0) return false;
  const [x,y]=center.map(v=>Math.round(v/ratio));
  return Number.isSafeInteger(x) && Number.isSafeInteger(y) &&
    await verifyHit(structuredClone(step),{x,y})===true;
}


// Preserve only the already approved wire components. The journal records the
// exact outgoing body hash separately; neither a local copy nor a 2xx response
// certifies what a remote provider retained.
function saveInput(journal,id,body,proof) {
  if (!proof) return;
  const fs=require('node:fs'),path=require('node:path');
  const directory=journal+'.inputs';
  if (!fs.existsSync(directory)) fs.mkdirSync(directory);
  if (!fs.lstatSync(directory).isDirectory() || fs.lstatSync(directory).isSymbolicLink())
    throw Error('E_MIDSCENE_MODEL_INPUT');
  const [image,text]=body.input[1].content.slice(-2);
  const save=(extension,bytes,expected)=>{
    const ref=id+extension;
    const file=path.join(directory,ref);
    fs.writeFileSync(file,bytes,{flag:'wx',flush:true});
    if (sha(fs.readFileSync(file))!==expected) throw Error('E_MIDSCENE_MODEL_INPUT');
    return path.basename(directory)+'/'+ref;
  };
  proof.image_ref=save('.jpg',Buffer.from(image.image_url.split(',')[1],'base64'),proof.image_sha256);
  proof.text_ref=save('.txt',text.text,proof.text_sha256);
}

// Inspect the final serialized POST, after any authorized priority changes.
// Only a verified viewport yields a proof. No SDK headers are forwarded.
function inspectPost(details,url,options,key) {
  const {route,model_input:proof,endpoint,body_sha256,service_tier,reasoning_effort}=details;
  const bytes=options.body;
  const secure=url.startsWith('https:');
  const headers={'content-type':'application/json'};
  if (secure) {
    if (typeof key!=='string' || !key || bytes.includes(key) || bytes.includes(JSON.stringify(key).slice(1,-1)))
      return;
    headers.authorization='Bearer '+key;
  }
  const priority=service_tier==='priority' && reasoning_effort==='high';
  if (proof.source!=='current-business-viewport' || endpoint!=='/responses' ||
      url!==route.destination+endpoint || options.method!=='POST' || options.redirect!=='manual' ||
      !equal(options.headers,headers) || body_sha256!==sha(bytes) ||
      (!priority && (service_tier!==undefined || reasoning_effort!==undefined))) return;
  const body=JSON.parse(bytes);
  const [image,text]=body.input[1].content.slice(-2);
  const prefix='data:image/jpeg;base64,';
  const data=Buffer.from(image.image_url.slice(prefix.length),'base64');
  if (JSON.stringify(body)!==bytes || body.model!==route.model || !data.length ||
      sha(data)!==proof.image_sha256 || sha(text.text)!==proof.text_sha256 ||
      !matches(body,prefix+data.toString('base64'),text.text,proof.system_sha256,priority)) return;
  return {recipient_sha256:sha(url),transport:secure?'https':'loopback',
    body_sha256,auth:secure?'header-only':'none'};
}

// Read one selected priority locator. This is a consistency check against the
// supplied plan and original local evidence, not provider-side attestation.
function reviewPost(journal,expected) {
  const fs=require('node:fs'),path=require('node:path');
  const check=value=>{if (!value) throw Error('E_MIDSCENE_MODEL_SAMPLE');};
  try {
    const {request_id:id,intent,object,route,image_sha256}=expected;
    check(/^[0-9a-f-]{36}$/.test(id) && typeof intent==='string' && intent.trim() &&
      typeof object==='string' && object.trim() && fs.lstatSync(journal).isFile());
    const rows=fs.readFileSync(journal,'utf8').trim().split('\n').map(JSON.parse);
    const pair=rows.filter(r=>r.request_id===id);
    const [a,r]=pair;
    check(pair.length===2 && a.model_event==='attempt' && r.model_event==='result' &&
      ['task_id','run_id','step_id','action_id'].every(k=>expected[k] && a[k]===expected[k] && r[k]===a[k]));
    const grant=rows.slice(0,rows.indexOf(a)).findLast(row=>row.task_id===a.task_id &&
      row.run_id===a.run_id && row.instruction_ref)?.decisions?.find(d=>d.step_id===a.step_id);
    const scope=grant?.scope;
    check(grant?.allowed && scope.viewport===scopeName && scope.object===object &&
      equal(a.route,route) && ['destination','provider','proxy','model'].every(k=>route[k]===scope[k]) &&
      scope.reasoning_effort==='high' && scope.service_tier==='priority' &&
      a.reasoning_effort===scope.reasoning_effort && a.service_tier===scope.service_tier &&
      a.role==='locate' && a.endpoint==='/responses' && r.status===200 &&
      ['verified','pending_confirmation'].includes(r.priority_status));
    const proof=a.model_input,wire=r.egress;
    const secure=route.destination.startsWith('https:');
    check((secure || route.destination.startsWith('http://127.0.0.1:')) &&
      proof.source==='current-business-viewport' && proof.object_sha256===sha(object) &&
      (!secure || proof.system_sha256===locator) && proof.text_sha256===sha('Find: '+intent) &&
      proof.image_sha256===image_sha256 && wire.response_url==='matched' &&
      wire.transport===(secure?'https':'loopback') && wire.auth===(secure?'header-only':'none') &&
      wire.recipient_sha256===sha(route.destination+a.endpoint) &&
      /^[a-f0-9]{64}$/.test(a.body_sha256) && wire.body_sha256===a.body_sha256);
    const directory=journal+'.inputs';
    check(fs.lstatSync(directory).isDirectory());
    for (const [part,suffix] of [['image','.jpg'],['text','.txt']]) {
      const file=path.join(directory,id+suffix);
      check(proof[part+'_ref']===path.basename(directory)+'/'+id+suffix &&
        fs.lstatSync(file).isFile() && sha(fs.readFileSync(file))===proof[part+'_sha256']);
    }
    return {request_id:id,transport:wire.transport,auth:wire.auth,recipient_sha256:wire.recipient_sha256,
      body_sha256:wire.body_sha256,priority_status:r.priority_status};
  } catch {throw Error('E_MIDSCENE_MODEL_SAMPLE');}
}

module.exports={viewport,nativeView,checkPoint,saveInput,inspectPost,reviewPost};

if (require.main===module && process.argv[2]==='--review-post') {
  try {
    const expected=JSON.parse(require('node:fs').readFileSync(process.argv[4],'utf8'));
    console.log(JSON.stringify(reviewPost(process.argv[3],expected)));
  } catch {
    console.error('E_MIDSCENE_MODEL_SAMPLE');
    process.exitCode=1;
  }
}

// Check the actual recorded request against an independently supplied
// original viewport and the expected locator. No request is made.
if (require.main===module && process.argv[2]==='--compare') {
  const fs=require('node:fs');
  const read=name=>JSON.parse(fs.readFileSync(name,'utf8'));
  const expected=read(process.argv[3]);
  const image='data:image/jpeg;base64,'+fs.readFileSync(process.argv[4]).toString('base64');
  const body=read(process.argv[5]);
  console.log(matches(body,image,'Find: '+expected.target) && body.model===expected.model?'matched':'mismatch');
}
