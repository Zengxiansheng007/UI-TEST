'use strict';
// In-memory client and synthetic Responses reply. No network or browser.
const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'), path=require('node:path'), os=require('node:os');
const {createHash}=require('node:crypto');
const {connection}=require('../scripts/model_destination.cjs');
const {checkConsent}=require('../scripts/first_consent.cjs');
const mode={reasoning_effort:'high',service_tier:'priority'};
const model='gpt-6.3-astra';
const usage={input_tokens:9,output_tokens:12,total_tokens:21};
const result={model,status:'completed',service_tier:'priority',reasoning:{effort:'high'},usage};

function sample(t,{reply=result,httpStatus=200,settings=mode,grant=mode,consent=grant,extra={},
    failures=0,requestLimit,recovery='retry',stepState={},afterSuccess=false,validateModelPage}={}) {
  const outputRoot=fs.mkdtempSync(path.join(os.tmpdir(),'model-mode-'));
  t.after(()=>fs.rmSync(outputRoot,{recursive:true,force:true}));
  const route={provider:'fixture',model,destination:'http://127.0.0.1:1/v1',proxy:'direct'};
  const permission={...route,...grant,fallback:'none',cost:'zero',viewport:'sample',data:'synthetic',
    project:'P',environment:'test',entry:'https://example.invalid',account:'A',role:'owner',module:'form',
    effect:'read',object:'case1',recovery,delivery:'local'};
  const step={step_id:'find',permission,action:'Find item',operation:'aiTap',target:'Item',...stepState};
  const approved={...permission,...consent};
  const decision=checkConsent({consent:{task_id:'task1',instruction:{source:'user',ref:'sample',text:'Find item',
    decisions:{find:approved}}},cases:[{steps:[step]}],outputRoot,runId:'run1'});
  const transport=connection({modelService:{routes:{default:route},protocol:'openai-responses',family:'gpt-6',...settings},
    decision,page:{url:()=>permission.entry},outputRoot,requestLimit,validateModelPage});
  const sent=[];
  t.mock.method(globalThis,'fetch',async(url,init)=>{
    sent.push({url,bytes:init.body});
    if (httpStatus===null || sent.length<=failures || afterSuccess && sent.length>1) throw Error('private-output');
    return new Response(JSON.stringify(reply),{status:httpStatus});
  });
  const run=()=>transport.run(step,async()=>{
    const baseURL=transport.options.modelConfig.MIDSCENE_MODEL_BASE_URL;
    const client=await transport.options.createOpenAIClient({withOptions:opts=>opts},{baseURL});
    const body=JSON.stringify({model,store:false,stream:false,input:'sample',
      reasoning:{effort:'low',context:'current_turn'},...extra});
    if (afterSuccess) await client.fetch(baseURL+'/responses',{method:'POST',body});
    return client.fetch(baseURL+'/responses',{method:'POST',body});
  });
  const log=()=>fs.readFileSync(decision.journal,'utf8').trim().split('\n').map(JSON.parse).filter(r=>r.model_event);
  return {decision,sent,run,log};
}

test('no-response transport failure before the first locator result retries the same authorized bytes once',async t=>{
  const s=sample(t,{failures:1,requestLimit:2});
  assert.deepEqual(await (await s.run()).json(),result);
  assert.equal(s.sent.length,2);
  assert.deepEqual(s.sent[1],s.sent[0]);
  const [action,first,failure,retry,receipt]=s.log();
  assert.equal(action.model_event,'action');
  assert.equal(failure.status,'unknown');
  assert.equal(failure.priority_status,'invalid_response');
  assert.equal(failure.request_id,first.request_id);
  assert.equal(retry.kind,'retry');
  assert.equal(retry.reason,'transport');
  assert.equal(retry.action_id,first.action_id);
  assert.notEqual(retry.request_id,first.request_id);
  assert.equal(retry.used,2);
  assert.equal(retry.remaining,0);
  assert.equal(receipt.request_id,retry.request_id);
  assert.equal(receipt.priority_verified,true);
  assert.doesNotMatch(JSON.stringify(s.log()),/private-output/);
});

test('budget, page checks, and the original one-retry ceiling still apply on no response',async t=>{
  const capped=sample(t,{failures:1,requestLimit:1});
  await assert.rejects(capped.run(),/REQUEST_LIMIT/);
  assert.equal(capped.sent.length,1);
  assert.equal(capped.log().at(-1).remaining,0);
  const twice=sample(t,{httpStatus:null});
  await assert.rejects(twice.run(),/PRIORITY_UNVERIFIED/);
  assert.equal(twice.sent.length,2);
  assert.deepEqual(twice.log().filter(r=>r.model_event==='attempt').map(r=>r.kind),['initial','retry']);
  let checks=0;
  const stale=sample(t,{failures:1,validateModelPage:()=>{if(++checks===2) throw Error('changed');}});
  await assert.rejects(stale.run(),/MODEL_UNVERIFIED/);
  assert.equal(stale.sent.length,1);
  assert.equal(checks,2);
});

test('no retry after model output, business dispatch, uncertain effect or absent retry permission',async t=>{
  for(const stepState of [{dispatched:true},{disposition:'unknown'},{dispatch_outcome:'unconfirmed'},
      {dispatch_count:1},{write_state:'unknown'}]) {
    const s=sample(t,{failures:1,stepState});
    await assert.rejects(s.run(),/PRIORITY_UNVERIFIED/);
    assert.equal(s.sent.length,1);
  }
  const later=sample(t,{afterSuccess:true});
  await assert.rejects(later.run(),/PRIORITY_UNVERIFIED/);
  assert.deepEqual(later.log().filter(r=>r.model_event==='attempt').map(r=>r.kind),['initial','additional']);
  for(const recovery of ['stop','switch']) {
    const s=sample(t,{failures:1,recovery});
    await assert.rejects(s.run(),/PRIORITY_UNVERIFIED/);
    assert.equal(s.sent.length,1);
  }
});

test('a second transport result is evaluated independently, including omission and explicit downgrade',async t=>{
  for(const [service_tier,expected] of [[undefined,'pending_confirmation'],['default','non_priority'],['bad','invalid_tier']]){
    const s=sample(t,{failures:1,reply:{...result,service_tier}});
    if (service_tier===undefined) assert.equal((await s.run()).status,200);
    else await assert.rejects(s.run(),/PRIORITY_UNVERIFIED/);
    assert.equal(s.sent.length,2);
    assert.deepEqual(s.log().filter(r=>r.model_event==='result').map(r=>r.priority_status),['invalid_response',expected]);
  }
  const redirect=sample(t,{httpStatus:307});
  await assert.rejects(redirect.run(),/REDIRECT/);
  assert.equal(redirect.sent.length,1);
});

test('authorized high priority applies to actual Responses bytes and both journal records',async t=>{
  const s=sample(t);
  assert.equal((await s.run()).status,200);
  assert.equal(s.sent.length,1);
  const [{url,bytes}]=s.sent;
  assert.equal(url,'http://127.0.0.1:1/v1/responses');
  assert.deepEqual(JSON.parse(bytes),{model,store:false,stream:false,input:'sample',
    reasoning:{effort:'high',context:'current_turn'},service_tier:'priority'});
  const [,attempt,receipt]=s.log();
  assert.equal(attempt.body_sha256,createHash('sha256').update(bytes).digest('hex'));
  assert.equal(attempt.reasoning_effort,'high');
  assert.equal(attempt.service_tier,'priority');
  assert.equal(receipt.request_id,attempt.request_id);
  assert.equal(receipt.response_model,model);
  assert.equal(receipt.service_tier,'priority');
  assert.equal(receipt.priority_status,'verified');
  assert.equal(receipt.priority_verified,true);
  assert.deepEqual(receipt.usage,usage);
});

test('fast receipt verifies the priority request and preserves its exact reported tier',async t=>{
  const reply={...result,service_tier:'fast',usage:{input_tokens:2024,output_tokens:38,total_tokens:2062}};
  const s=sample(t,{reply});
  assert.deepEqual(await (await s.run()).json(),reply);
  assert.equal(s.sent.length,1);
  const request=JSON.parse(s.sent[0].bytes);
  assert.equal(request.model,model);
  assert.equal(request.reasoning.effort,'high');
  assert.equal(request.service_tier,'priority');
  const [,attempt,receipt]=s.log();
  assert.equal(receipt.request_id,attempt.request_id);
  assert.equal(receipt.service_tier,'fast');
  assert.equal(receipt.priority_status,'verified');
  assert.equal(receipt.priority_verified,true);
  assert.equal(receipt.service_tier_type,'string');
});

test('missing service_tier permits the original result once and records pending confirmation',async t=>{
  const reply={model,status:'completed',reasoning:{effort:'high'},error:null,incomplete_details:null,
    usage:{input_tokens:2024,output_tokens:38,total_tokens:2062}};
  const s=sample(t,{reply});
  assert.deepEqual(await (await s.run()).json(),reply);
  assert.equal(s.sent.length,1);
  const [,attempt,receipt]=s.log();
  assert.equal(attempt.reasoning_effort,'high');
  assert.equal(attempt.service_tier,'priority');
  assert.equal(receipt.request_id,attempt.request_id);
  assert.equal(receipt.priority_verified,false);
  assert.equal(receipt.priority_status,'pending_confirmation');
  assert.equal(receipt.service_tier,'unverified');
  assert.equal(receipt.service_tier_type,'missing');
  assert.deepEqual(receipt.usage,reply.usage);
});

test('null is an unreported tier, distinct from omission and not proof of fast processing',async t=>{
  const reply={...result,service_tier:null};
  const s=sample(t,{reply});
  assert.deepEqual(await (await s.run()).json(),reply);
  assert.equal(s.sent.length,1);
  const [,attempt,receipt]=s.log();
  assert.equal(receipt.request_id,attempt.request_id);
  assert.equal(receipt.priority_verified,false);
  assert.equal(receipt.priority_status,'pending_confirmation');
  assert.equal(receipt.service_tier,'unverified');
  assert.equal(receipt.service_tier_type,'null');
});

test('keep the full dated snapshot identifier of the same model',async t=>{
  const snapshot=model+'-2026-12-01';
  const s=sample(t,{reply:{...result,model:snapshot}});
  await s.run();
  assert.equal(s.log().at(-1).response_model,snapshot);
});

test('explicit non-priority and malformed tiers stop without fallback and stay distinguishable',async t=>{
  for (const tier of ['default','standard','auto','flex','','private-output','Fast',' fast','fast ',false,1,{},['fast'],
      {toString:'private-output',valueOf:'fast',constructor:'fast',service_tier:'priority'}]) {
    const s=sample(t,{reply:{...result,service_tier:tier}});
    await assert.rejects(s.run(),/PRIORITY_UNVERIFIED/);
    assert.equal(s.sent.length,1);
    const [,attempt,receipt,stop]=s.log();
    assert.equal(receipt.request_id,attempt.request_id);
    assert.equal(receipt.priority_verified,false);
    const known=['default','standard','auto','flex'].includes(tier);
    assert.equal(receipt.priority_status,known?'non_priority':'invalid_tier');
    assert.equal(receipt.service_tier,known?tier:'unverified');
    assert.equal(receipt.service_tier_type,Array.isArray(tier)?'array':typeof tier);
    assert.equal(stop.reason,'PRIORITY_UNVERIFIED');
    assert.doesNotMatch(JSON.stringify(s.log()),/private-output/);
  }
});

test('omission cannot override an invalid model, effort, usage, HTTP error or failed response',async t=>{
  for (const [changed,httpStatus] of [[{model:'wrong'}],[{reasoning:{effort:'low'}}],
      [{usage:undefined}],[{usage:{...usage,total_tokens:1}}],[{status:'incomplete'}],
      [{status:'failed'}],[{},401],[{},503],[{incomplete_details:{reason:'max_output_tokens'}}],
      [{error:{message:'private-output'}}],[{service_tier:'fast',model:'wrong'}],
      [{service_tier:null,reasoning:{effort:'low'}}],[{service_tier:'fast',usage:{...usage,total_tokens:0}}],
      [{service_tier:null,status:'incomplete'}],[{service_tier:'fast'},503]]) {
    const s=sample(t,{reply:{...result,service_tier:undefined,...changed},httpStatus});
    await assert.rejects(s.run(),/PRIORITY_UNVERIFIED/);
    assert.equal(s.sent.length,1);
    const receipt=s.log().at(-2);
    assert.equal(receipt.priority_status,'invalid_response');
    assert.equal(receipt.priority_verified,false);
    assert.doesNotMatch(JSON.stringify(s.log()),/private-output/);
  }
});

test('failed requests do not establish a downgrade, even with a default tier in an error body',async t=>{
  for (const httpStatus of [401,429,503,null]) {
    const s=sample(t,{reply:{...result,service_tier:'default'},httpStatus,recovery:httpStatus===null?'stop':'retry'});
    await assert.rejects(s.run(),/PRIORITY_UNVERIFIED/);
    assert.equal(s.sent.length,1);
    const receipt=s.log().at(-2);
    assert.equal(receipt.status,httpStatus??'unknown');
    assert.equal(receipt.priority_status,'invalid_response');
    assert.equal(receipt.priority_verified,false);
    assert.equal(receipt.service_tier,'unverified');
    assert.doesNotMatch(JSON.stringify(s.log()),/private-output/);
  }
});

test('inconclusive delivery must stop before model output can authorize any UI action',async t=>{
  for (const changed of [{model:'other-private-output'},{model:model+'-mini'},
      {model:model+'-2026-99-99'},{usage:undefined},{usage:{total_tokens:3}},
      {usage:{...usage,total_tokens:3}},{status:'incomplete'},{reasoning:{effort:'low'}}]) {
    const s=sample(t,{reply:{...result,...changed}});
    await assert.rejects(s.run(),/PRIORITY_UNVERIFIED/);
    assert.equal(s.sent.length,1);
    assert.equal(s.log().at(-1).reason,'PRIORITY_UNVERIFIED');
    assert.doesNotMatch(JSON.stringify(s.log()),/private-output/);
  }
});

test('missing or conflicting authority, request parameters and route settings stop before transmission',async t=>{
  for(const problem of [{grant:{}},{settings:{}},{settings:{...mode,service_tier:'default'}},
      {grant:{...mode,service_tier:'fast'}},{settings:{...mode,service_tier:'fast'}},
      {consent:{reasoning_effort:'low'}},{grant:{reasoning_effort:'high'}},
      {extra:{service_tier:'priority'}},{extra:{reasoning:{effort:'high'}}},
      {settings:{...mode,protocol:'openai-chat'}},{settings:{...mode,fallback:{model:'other'}}}]) {
    const s=sample(t,problem);
    await assert.rejects(s.run(),/SCOPE/);
    assert.equal(s.sent.length,0);
  }
});

test('legacy configured mode remains unchanged without an explicit high priority grant',async t=>{
  const s=sample(t,{grant:{},settings:{},reply:{output:[]}});
  await s.run();
  const sent=JSON.parse(s.sent[0].bytes);
  assert.equal(sent.reasoning.effort,'low');
  assert.equal(sent.service_tier,undefined);
  assert.equal(s.log().at(-1).service_tier,undefined);
});
