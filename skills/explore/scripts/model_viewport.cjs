'use strict';
const {createHash}=require('node:crypto');
const {isDeepStrictEqual:equal}=require('node:util');
const sha=bytes=>createHash('sha256').update(bytes).digest('hex');
const scopeName='poc-business-viewport+adjacent-rows+display-names';
// Audited static Midscene 1.17.7 gpt-6 locator instructions. Reject extensions
// and extra fields, including previous responses, arbitrary context and DOM.
const locator='6c2d4d40ad26aea2da945f9d88fff01fd6eaf6f472a669ce44ee08afcd726add';

function matches(body,image,text) {
  const system=body.input?.[0]?.content;
  return !!image && typeof system==='string' && sha(system)===locator && equal(body,{
    store:false,text:{format:{type:'json_object'}},reasoning:{effort:'low',context:'current_turn'},
    model:body.model,stream:false,input:[
      {role:'system',content:system},
      {role:'user',content:[{type:'input_image',image_url:image,detail:'original'},
                            {type:'input_text',text}]}]});
}

function authorized(scope,poc) {
  return scope?.viewport===scopeName && typeof scope.data==='string' && !!scope.data.trim() &&
    poc?.source==='confirmed-test-data' && poc.environment==='test' &&
    scope.project===poc.product && scope.environment===poc.environment;
}

// Bind a single approved page to the SDK's original sample, never to a later
// screenshot of an animated page or to the stage's full-page report image.
function viewport({page,poc,active,deny}) {
  async function inspect(owner) {
    if (!poc && owner.scope.viewport!==scopeName) return;
    if (!authorized(owner.scope,poc?.scope)) deny(owner,'VIEW_SCOPE');
    try {
      await poc.inspect();
      const stamp=await page.mainFrame().evaluate(()=>performance.timeOrigin);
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
      if (!owner || owner.stopped) throw Error('E_MIDSCENE_MODEL_VIEWPORT');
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
    const text='Find: '+owner.target;
    const image=owner.image;
    if (endpoint!=='/responses' || !matches(body,image,text)) deny(owner,'INPUT');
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
  const [image,text]=body.input[1].content;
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

module.exports={viewport,checkPoint,saveInput};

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
