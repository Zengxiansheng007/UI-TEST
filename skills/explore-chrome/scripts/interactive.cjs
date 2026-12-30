'use strict';
const {checkChromeStep}=require('../../ui-test/scripts/observer/chrome_checks.cjs');
const {snapshotNode}=require('./snapshot_node.cjs');
const {isDeepStrictEqual:equal}=require('node:util');
const text=value=>typeof value==='string' && value.trim().length>0;
const reference=value=>typeof value==='string' && /^[a-zA-Z0-9_.-]{1,160}$/.test(value);
const now=()=>new Date().toISOString();

class InteractionError extends Error {
  constructor(code,action) {
    super('E_CHROME_INTERACTIVE_'+code);
    if (action) {
      this.action=action;
      this.receipt=action.receipt;
    }
  }
}

function requireFact(condition,code) {
  if (!condition) throw new InteractionError(code);
}

// A regenerated UID does not prove continuity. Compare role and label in
// the original scope, including every cell when a row is not named.
function targetIdentity(snapshot,uid,tool) {
  const press=tool==='press_key',typing=tool==='type_text';
  const nodes=snapshot.text.split('\n').map(snapshotNode).filter(Boolean);
  const matches=nodes.filter(n=>n.uid===uid);
  requireFact(reference(uid) && matches.length===1,'TARGET');
  const [target]=matches;
  if (target.role==='text' || target.role==='StaticText')
    requireFact(text(target.name) && (tool==='click' || tool==='hover'),'TARGET');
  const flags=n=>n.line.replace(/"(?:[^"\\]|\\.)*"/g,'').split(/\s+/);
  // Keyboard text is routed by focus, not by the chosen UID.
  if (typing) {
    const focused=nodes.filter(node=>flags(node).includes('focused'));
    requireFact(focused.length===1 && focused[0]===target,'TARGET');
  }
  // Anonymous layout wrappers can be rebuilt between observations. They
  // grant no identity; retain all labels, cells, dialogs and control roles.
  const wrapper=n=>!text(n.name) && ['generic','none','presentation'].includes(n.role);
  const stack=[],candidates=[];
  for (const [index,node] of nodes.entries()) {
    while (stack.length && stack.at(-1).depth>=node.depth) stack.pop();
    stack.push({...node,index});
    if (node.role!==target.role || node.name!==target.name) continue;
    if (node===target)
      requireFact(!stack.some(n=>flags(n).includes('disabled')) &&
        (!press || flags(node).includes('focused')),'TARGET');
    const scope=stack.filter(n=>n.index===index || !wrapper(n)).map(n=>[n.role,n.name]);
    const row=stack.findLast(n=>n.role==='row');
    const fields=[];
    if (row) {
      for (let i=row.index+1;i<nodes.length && nodes[i].depth>row.depth;i++)
        if(!wrapper(nodes[i])) fields.push([nodes[i].role,nodes[i].name]);
    }
    candidates.push({node,identity:{scope,fields}});
  }
  const {identity}=candidates.find(c=>c.node===target);
  requireFact(candidates.filter(c=>equal(c.identity,identity)).length===1,'TARGET');
  return identity;
}

// The workflow owns the live Playwright page, authorization, monitors and
// durable effect budget. This adapter never opens, navigates or closes a tab.
function createInteractiveActor({page,pageId,call,tools,runId,chooseTarget,beforeDispatch,resolveInput,reviewSnapshot,
    beforeVerify,navigationHash,editNavigation,host,project,output}) {
  const {assertions,resolveTarget,checkHit}=require('./semantic.cjs');
  let last;
  const capabilities=new Set((tools??[]).map(t=>typeof t==='string'?t:t.name));
  let ready=false,closed=false,busy=false;
  const spent=new Set();
  async function inspect(tool,args) {
    const result=await call(tool,{...args,pageId});
    requireFact(result?.pageId===undefined || result.pageId===pageId,'PAGE');
    requireFact(!result?.error && reference(result?.ref) && text(result.text),'OBSERVATION');
    return {ref:result.ref,text:result.text};
  }
  async function current(original) {
    const observed=await inspect('evaluate_script',{
      function:'() => ({url: location.href, timeOrigin: performance.timeOrigin})'});
    const expected=await page.evaluate(()=>({url:location.href,timeOrigin:performance.timeOrigin}));
    const match=observed.text.match(/\{.*\}/s);
    requireFact(!page.isClosed() && text(expected.url) && Number.isFinite(expected.timeOrigin) &&
      match && equal(JSON.parse(match[0]),expected) && (!original || equal(original,expected)),'PAGE');
    return expected;
  }
  async function initialize() {
    requireFact(!closed && text(runId) && Number.isSafeInteger(pageId) && pageId>=0 &&
      capabilities.has('take_snapshot') && capabilities.has('evaluate_script') &&
      [chooseTarget,beforeDispatch,call].every(fn=>typeof fn==='function'),'HOST');
    try {await current();} catch {throw Error('E_CHROME_INTERACTIVE_PAGE');}
    ready=true;
  }
  async function perform(action) {
    const {kind:tool,id,value,value_ref,secret,key}=action;
    const fill=tool==='fill',press=tool==='press_key',typing=tool==='type_text';
    requireFact(text(id) && !spent.has(id) && text(action.intent) &&
      ['click','hover','fill','press_key','type_text'].includes(tool) && capabilities.has(tool) &&
      (secret===undefined || typeof secret==='boolean') &&
      (!typing || (text(value_ref) && /^[a-z0-9][a-z0-9:._-]{0,127}$/i.test(value_ref) &&
        !/^credential:/i.test(value_ref) && !['text','value','key','secret','write','submitKey'].some(k=>Object.hasOwn(action,k)))) &&
      (fill || typing ? (typeof value==='string' && value_ref===undefined && !secret ||
        text(value_ref) && value===undefined && typeof resolveInput==='function'):
        value===undefined && value_ref===undefined) &&
      (press ? text(key) : key===undefined),'ACTION');

    requireFact(!last?.arrive,'PAGE');
    const original=await current(last?.destination);
    // A protected host may bind this particular click to one exact in-document
    // destination before dispatch. No post-action URL is used to grant permission.
    let destination;
    if (navigationHash && tool==='click' && !secret && text(action.step_id)) {
      const from=new URL(original.url);
      const hash=navigationHash({pageId,actionId:id,stepId:action.step_id,caseId:action.case_id,
        write:action.write,fromHash:from.hash});
      if (hash!==undefined) {
        requireFact(typeof hash==='string' && /^#\/[^#\s]+$/.test(hash) &&
          ['http:','https:'].includes(from.protocol) && !from.username && !from.password,'PAGE');
        from.hash=hash;
        requireFact(from.hash===hash,'PAGE');
        destination={...original,url:from.href};
      }
    }
    const snapshot=await inspect('take_snapshot',{verbose:true});
    const selection={...action};
    delete selection.value;
    delete selection.value_ref;
    async function choose(view) {
      const choice=await chooseTarget(structuredClone({action:selection,pageId,snapshot:view}));
      requireFact(text(choice?.basis),'TARGET');
      return {uid:choice.uid,basis:secret?'受控输入，已核实当前字段':choice.basis,
        identity:targetIdentity(view,choice.uid,tool)};
    }
    const first=await choose(snapshot);
    const args=press?{pageId,key}:{pageId};
    if (typing) {
      args.text=await resolveInput(value_ref);
      requireFact(text(args.text) && !/[\r\n]/.test(args.text),'INPUT');
    } else if (fill) {
      args.value=value_ref===undefined?value:await resolveInput(value_ref);
      requireFact(typeof args.value==='string' && (!secret || args.value.length>0),'INPUT');
    }

    await current(original);
    requireFact(!closed && await beforeDispatch(action)!==false,'DENIED');
    spent.add(id);
    requireFact(!closed,'INACTIVE');
    await current(original);
    const fresh=await inspect('take_snapshot',{verbose:true});
    const {uid,basis,identity}=fresh.text===snapshot.text ? first : await choose(fresh);
    requireFact(equal(first.identity,identity),'TARGET');
    if (action.target?.strategy==='semantic') {
      const row={};
      try {
        const resolved=await resolveTarget({step:{...selection,action:tool},pageId,row,snapshot:fresh});
        requireFact(resolved.uid===uid,'TARGET');
      } catch {
        const failure=new InteractionError('TARGET');
        if (!secret) failure.candidates=row.candidates;
        throw failure;
      }
    }
    if (beforeVerify && (host || action.target?.strategy==='semantic') && !press && !typing) {
      const [role,name]=identity.scope.at(-1);
      await checkHit(call,{pageId,...original},uid,{uid,role,name});
    }
    const arrive=editNavigation && !secret ? await editNavigation(selection,original,fresh,uid) : undefined;
    requireFact(!arrive || !destination && !action.write && tool==='click' && typeof arrive==='function','PAGE');
    if (!press && !typing) args.uid=uid;
    await current(original);
    requireFact(!closed,'INACTIVE');
    const started_at=now();
    let result;
    try {result=await call(tool,args);}
    catch {result=null;}
    const receipt=reference(result?.ref)?{ref:result.ref}:null;
    const evidence={actor:'chrome-devtools-mcp',tool,pageId,uid,basis,receipt,
      snapshot_ref:fresh.ref,selection_ref:snapshot.ref,started_at,ended_at:now()};
    if (!receipt || result.error || result.actor && result.actor!=='chrome-devtools-mcp' ||
        result.uid && result.uid!==uid || result.pageId!==undefined && result.pageId!==pageId || (result.outcome!==undefined && result.outcome!=='dispatched')) {
      closed=true;
      throw new InteractionError(receipt && result?.outcome==='not-dispatched'?'NOT_DISPATCHED':'UNKNOWN',evidence);
    }
    last=secret?null:{selection_ref:snapshot.ref,before:fresh,original,destination,arrive,stepId:action.step_id,caseId:action.case_id,actionRef:receipt.ref};
    return evidence;
  }
  async function act(action) {
    checkChromeStep(action);
    requireFact(ready && !closed && !busy,'INACTIVE');
    busy=true;
    try {return await perform(structuredClone(action));}
    catch (error) {
      // No page text, resolved inputs or exceptions from the host may leak.
      if (error instanceof InteractionError) throw error;
      throw new InteractionError('BLOCKED');
    } finally {busy=false;}
  }
  async function captureReceipt(spec) {
    checkChromeStep(spec);
    requireFact(ready && !closed && !busy && last && !last.receipt &&
      spec.action_receipt_ref===last.actionRef && typeof reviewSnapshot==='function' &&
      spec.result_checks?.length && spec.result_checks.every(c=>c.wait==='receipt' && c.source==='codex-snapshot'),'SCOPE');
    busy=true;
    try {
      requireFact(await beforeVerify(structuredClone(spec))===true && !closed,'DENIED');
      await current(last.original);
      const snapshot=await inspect('take_snapshot',{verbose:true});
      await current(last.original);
      last.receipt={snapshot,spec:structuredClone(spec)};
    } finally {busy=false;}
  }
  async function verify(spec) {
    checkChromeStep(spec);
    requireFact(ready && !closed && !busy && typeof beforeVerify==='function','INACTIVE');
    busy=true;
    try {
      const step=structuredClone(spec);
      const {step_id,case_id,branch_id,attempt_id,action_receipt_ref}=step;
      const read=step.operation==='read';
      requireFact(host?.source==='chrome-devtools-mcp' && text(host.version) && output && project &&
        [step_id,case_id,branch_id,attempt_id].every(text) && step.result_checks?.length &&
        (read?!action_receipt_ref:last && action_receipt_ref===last.actionRef),'ASSERTION');
      if (last?.destination || last?.arrive) {
        requireFact(!read && !last.receipt && step_id===last.stepId && (!last.caseId || case_id===last.caseId),'PAGE');
      }
      const expected=await current(read || last?.arrive?null:(last.destination??last.original));
      if(last?.arrive) last.arrive(expected);
      requireFact(await beforeVerify(structuredClone(step))===true && !closed,'DENIED');
      const receipt=!read && last.receipt;
      const immediate=step.result_checks.some(c=>c.wait==='receipt' && c.source==='codex-snapshot');
      requireFact(immediate?receipt && equal(receipt.spec,step):!receipt,'SCOPE');
      if (!read && last.destination) await current(expected);
      const after=immediate?receipt.snapshot:await inspect('take_snapshot',{verbose:true});
      await current(expected);
      requireFact(read || after.ref!==last.selection_ref,'ASSERTION');
      const before=read?null:last.before;
      last=null;
      return await assertions({step,before,after,binding:{...expected,pageId},identity:{run_id:runId,case_id,branch_id,attempt_id},
        actionRef:action_receipt_ref??after.ref,project,output,host,
        reviewSnapshot:reviewSnapshot && (async input=>{
          const answer=await reviewSnapshot(input);
          requireFact(await beforeVerify(structuredClone(step))===true && !closed,'DENIED');
          await current(expected);
          return answer;
        })});
    } catch (error) {
      if (error instanceof InteractionError) throw error;
      throw new InteractionError('ASSERTION');
    } finally {busy=false;}
  }
  return {executor:'explore-chrome',ready:initialize,act,verify,captureReceipt,close(){closed=true;last=null;}};
}
module.exports={createInteractiveActor};
