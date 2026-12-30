'use strict';
// Synthetic SDK input and prior viewport approval, real loopback POST.
// The independent SDK viewport denial cases live in model_viewport.test.cjs.
const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'), path=require('node:path'), os=require('node:os');
const {createServer}=require('node:http');
const {createHash}=require('node:crypto');
const {connection}=require('../scripts/model_destination.cjs');
const {checkConsent}=require('../scripts/first_consent.cjs');
const sha=v=>createHash('sha256').update(v).digest('hex');

async function send(t,alter=()=>{}) {
  const outputRoot=fs.mkdtempSync(path.join(os.tmpdir(),'model-egress-'));
  const received=[];
  const server=createServer(async(req,res)=>{
    const chunks=[];
    for await (const chunk of req) chunks.push(chunk);
    received.push({url:'http://'+req.headers.host+req.url,bytes:Buffer.concat(chunks)});
    res.end(JSON.stringify({model:route.model,status:'completed',service_tier:'fast',
      usage:{input_tokens:2,output_tokens:1,total_tokens:3}}));
  });
  await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
  t.after(async()=>{
    await new Promise(resolve=>server.close(resolve));
    fs.rmSync(outputRoot,{recursive:true,force:true});
  });
  const route={provider:'fixture',model:'gpt-6.3-astra',proxy:'direct',
    destination:'http://127.0.0.1:'+server.address().port+'/v1'};
  const mode={reasoning_effort:'high',service_tier:'priority'};
  const permission={...route,...mode,fallback:'none',cost:'zero',recovery:'stop',delivery:'local',
    viewport:'poc-business-viewport+adjacent-rows+display-names',data:'synthetic',
    project:'P',environment:'test',entry:'https://example.invalid',account:'A',role:'owner',
    module:'form',effect:'read',object:'row-2'};
  const step={id:'a1',step_id:'find',intent:'row-2 button',permission,operation:'aiTap'};
  const decision=checkConsent({consent:{task_id:'task1',instruction:{source:'user',ref:'sample',
    text:'Find row',decisions:{find:permission}}},cases:[{steps:[step]}],outputRoot,runId:'run1'});
  const text='Find: '+step.intent,system='synthetic-locator',image=Buffer.from('synthetic-viewport');
  const approved={source:'current-business-viewport',text_sha256:sha(text),system_sha256:sha(system),
    object_sha256:sha(permission.object),image_sha256:sha(image)};
  t.mock.method(require('../scripts/model_viewport.cjs'),'viewport',()=>({
    inspect:async()=>{},verify:async()=>({...approved})
  }));
  const model=connection({modelService:{routes:{default:route},family:'gpt-6',protocol:'openai-responses',...mode},
    decision,page:{url:()=>permission.entry},outputRoot});
  const body={model:route.model,store:false,stream:false,text:{format:{type:'json_object'}},
    reasoning:{effort:'low',context:'current_turn'},input:[{role:'system',content:system},{role:'user',content:[
      {type:'input_image',image_url:'data:image/jpeg;base64,'+image.toString('base64'),detail:'original'},
      {type:'input_text',text}]}]};
  alter(body);
  const run=()=>model.run(step,async()=>{
    const baseURL=model.options.modelConfig.MIDSCENE_LOCATE_MODEL_BASE_URL;
    const client=await model.options.createOpenAIClient({withOptions:o=>o},{baseURL});
    return client.fetch(baseURL+'/responses',{body:JSON.stringify(body),method:'POST'});
  });
  const log=()=>fs.readFileSync(decision.journal,'utf8').trim().split('\n').map(JSON.parse);
  return {received,run,log,journal:decision.journal,route,step};
}

test('post-transform evidence binds the one actual recipient and bytes without copying a request',async t=>{
  const s=await send(t);
  await s.run();
  assert.equal(s.received.length,1);
  const [attempt,result]=s.log().filter(x=>x.request_id);
  const [{url,bytes}]=s.received;
  assert.equal(attempt.body_sha256,sha(bytes));
  assert.equal(JSON.parse(bytes).reasoning.effort,'high');
  assert.equal(result.service_tier,'fast');
  assert.equal(result.request_id,attempt.request_id);
  assert.equal(result.egress.recipient_sha256,sha(url));
  assert.equal(result.egress.transport,'loopback');
  assert.equal(result.egress.auth,'none');
  assert.equal(result.egress.response_url,'matched');
  assert.equal(result.egress.body_sha256,sha(bytes));
  assert.deepEqual(fs.readdirSync(s.journal+'.inputs').sort(),[attempt.request_id+'.jpg',attempt.request_id+'.txt']);
  assert.doesNotMatch(JSON.stringify(s.log()),/synthetic-locator|data:image|Find: row|Bearer/);
});

test('final bytes cannot diverge from the approved SDK sample before saving or debiting',async t=>{
  for (const alter of [
    body=>body.input[1].content[0].image_url='data:image/jpeg;base64,ZXh0cmE=',
    body=>body.input[1].content[1].text+=' EXTRA',
    body=>body.input[0].content+=' EXTRA',
    body=>body.input[1].content.push({type:'input_text',text:'EXTRA'}),
    body=>body.context='EXTRA'
  ]) {
    const s=await send(t,alter);
    const fetch=t.mock.method(globalThis,'fetch',async()=>{throw Error('must not send');});
    await assert.rejects(s.run(),/E_MIDSCENE_MODEL_EGRESS/);
    assert.equal(fetch.mock.callCount(),0);
    assert.equal(s.log().filter(row=>row.request_id).length,0);
    assert.equal(fs.existsSync(s.journal+'.inputs'),false);
    assert.doesNotMatch(JSON.stringify(s.log()),/EXTRA/);
    fetch.mock.restore();
  }
});

test('review one matching priority locator and reject substitutions without another POST',async t=>{
  const s=await send(t);
  await s.run();
  const [a,r]=s.log().filter(x=>x.request_id);
  const {reviewPost}=require('../scripts/model_viewport.cjs');
  const expected={task_id:'task1',run_id:'run1',step_id:'find',action_id:'a1',
    request_id:a.request_id,intent:s.step.intent,object:'row-2',route:s.route,
    image_sha256:sha('synthetic-viewport')};
  const review=(change={})=>reviewPost(s.journal,{...expected,...change});
  assert.deepEqual(review(),{request_id:a.request_id,transport:'loopback',auth:'none',
    recipient_sha256:sha(s.received[0].url),body_sha256:sha(s.received[0].bytes),
    priority_status:'verified'});
  for (const change of [{task_id:'other'},{run_id:'other'},{action_id:'other'},{step_id:'other'},
      {intent:'other'},{object:'other'},{image_sha256:sha('other')},{route:{...s.route,proxy:'other'}}])
    assert.throws(()=>review(change),/E_MIDSCENE_MODEL_SAMPLE/);
  const rows=s.log(),replace=items=>fs.writeFileSync(s.journal,items.map(x=>JSON.stringify(x)).join('\n')+'\n');
  for (const result of [{...r,egress:undefined},{...r,action_id:'other'},
      {...r,egress:{...r.egress,response_url:'unknown'}},{...r,egress:{...r.egress,auth:'header-only'}},
      {...r,egress:{...r.egress,body_sha256:sha('other')}},{...r,status:'unknown'}]) {
    replace([...rows.slice(0,-1),result]);
    assert.throws(()=>review(),/E_MIDSCENE_MODEL_SAMPLE/);
  }
  replace([...rows,r]);
  assert.throws(()=>review(),/E_MIDSCENE_MODEL_SAMPLE/);
  replace(rows);
  fs.writeFileSync(path.join(s.journal+'.inputs',a.request_id+'.jpg'),'different');
  assert.throws(()=>review(),/E_MIDSCENE_MODEL_SAMPLE/);
  assert.equal(s.received.length,1);
});

test('a synthetic HTTPS header stays outside evidence and payload, with recipient pinned',async t=>{
  const s=await send(t);
  await s.run();
  const details=s.log().find(x=>x.model_event==='attempt');
  const {inspectPost}=require('../scripts/model_viewport.cjs');
  details.route.destination='https://fixture.invalid/v1';
  const url=details.route.destination+'/responses';
  const key='synthetic-only-header-marker';
  const options={method:'POST',redirect:'manual',body:s.received[0].bytes.toString(),
    headers:{authorization:'Bearer '+key,'content-type':'application/json'}};
  const audit=inspectPost(details,url,options,key);
  assert.equal(audit.auth,'header-only');
  assert.equal(audit.transport,'https');
  assert.equal(JSON.stringify(audit).includes(key),false);
  assert.equal(inspectPost(details,url+'?extra',options,key),undefined);
  assert.equal(inspectPost(details,url,{...options,redirect:'follow'},key),undefined);
  assert.equal(inspectPost(details,url,{...options,headers:{...options.headers,extra:'unapproved'}},key),undefined);
  const marker='synthetic-locator';
  assert.equal(inspectPost(details,url,{...options,headers:{...options.headers,authorization:'Bearer '+marker}},marker),undefined);
});
