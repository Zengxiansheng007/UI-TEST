'use strict';
// Synthetic SDK/client and page, real loopback HTTP. Real SDK qualification is separate.
const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'), path=require('node:path'), os=require('node:os');
const {createServer}=require('node:http');
const {runPageSteps}=require('../scripts/page_actions.cjs');
const {checkConsent}=require('../scripts/first_consent.cjs');
const {pocBoundary}=require('../../ui-test/scripts/poc_boundary.cjs');

async function fixture(t) {
  const outputRoot=fs.mkdtempSync(path.join(os.tmpdir(),'viewport-'));
  const arrivals=[],rows=[],actions=[];
  const server=createServer(async(req,res)=>{
    const chunks=[];
    for await(const chunk of req) chunks.push(chunk);
    arrivals.push(Buffer.concat(chunks).toString());
    res.end('{"choices":[{}]}');
  });
  await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
  t.after(async()=>{
    await new Promise(resolve=>server.close(resolve));
    fs.rmSync(outputRoot,{recursive:true,force:true});
  });
  const route={provider:'fixture',model:'sample',destination:'http://127.0.0.1:'+server.address().port+'/v1',proxy:'direct'};
  const permission={...route,fallback:'none',cost:'zero',viewport:'poc-business-viewport+adjacent-rows+display-names',
    data:'Current task instructions',project:'sample',environment:'test',entry:'https://example.invalid',
    account:'A',role:'owner',module:'review',effect:'read',object:'R02',recovery:'none',delivery:'local'};
  const step={step_id:'open',permission,action:'Find R02',operation:'aiTap',target:'R02',
    phase:'test',expect:{selector:'#R02',visible:true}};
  const consent={task_id:'task1',instruction:{source:'user',ref:'sample',text:'Observe R02',decisions:{open:permission}}};
  const scope={product:'sample',project_group:'G',system:'S',environment:'test',source:'confirmed-test-data'};
  const page={url:()=>permission.entry,mainFrame:()=>({evaluate:async()=>10}),frames:()=>[],locator:()=>({count:async()=>1,isVisible:async()=>true})};
  const host={currentPoc:()=>({poc:scope,surface:'business'}),credentialFree:v=>!JSON.stringify(v).includes('FAKE-AUTH')};
  const poc=pocBoundary(host,page,scope);
  const modelService={routes:{default:route},verifyHit:async()=>false};
  class Agent {
    constructor(page,opts) {this.opts=opts;this.interface={underlyingPage:page,screenshotBase64:async()=>'data:image/jpeg;base64,QUJD'};}
    async aiTap(target) {
      const {modelConfig,createOpenAIClient,beforeInvokeAction}=this.opts;
      const baseURL=modelConfig.MIDSCENE_MODEL_BASE_URL;
      const client=await createOpenAIClient({withOptions:opts=>opts},{baseURL});
      const image=await this.interface.screenshotBase64();
      const body=JSON.stringify({model:route.model,input:[{role:'user',content:[
        {type:'input_image',image_url:image},{type:'input_text',text:target+' HIDDEN'}]}]});
      await client.fetch(baseURL+'/responses',{body,method:'POST'});
      await beforeInvokeAction?.('Tap',{locate:{center:[40,20]}});
      actions.push(target);
    }
  }
  const run=async()=>{
    const decision=checkConsent({consent,cases:[{id:'case1',steps:[step]}],outputRoot,runId:'run1'});
    await runPageSteps({page,poc,PlaywrightAgent:Agent,steps:[step],modelService,decision,outputRoot,
      record:s=>rows.push(s),capture:async()=>{},stop:()=>{}});
    return fs.readFileSync(decision.journal,'utf8').trim().split('\n').map(JSON.parse).filter(r=>r.model_event);
  };
  return {run,arrivals,actions,rows,host,permission,scope};
}

test('a synthetically appended hidden text must never leave with a POC image', async t=>{
  const s=await fixture(t);
  const log=await s.run();
  assert.equal(s.arrivals.length,0);
  assert.deepEqual(s.actions,[]);
  assert.equal(s.rows[0].status,'blocked');
  assert.equal(log.at(-1).model_event,'stop');
});

test('an explicit model view cannot be widened by legacy view labels or by a different project',async t=>{
  for (const changed of [{viewport:'summary only'},{project:'other'},{environment:'production'}]) {
    const s=await fixture(t);
    Object.assign(s.permission,changed);
    const log=await s.run();
    assert.equal(log.at(-1).reason,'VIEW_SCOPE');
    assert.equal(s.arrivals.length,0);
    assert.equal(s.actions.length,0);
  }
});

test('loss of the approved surface stops a model call before the first transmission',async t=>{
  for (const scenario of ['login','foreign','credentials','unknown']) {
    const s=await fixture(t);
    if (scenario==='credentials') s.host.credentialFree=()=>false;
    else s.host.currentPoc=()=>({poc:scenario==='foreign'?{...s.scope,product:'other'}:s.scope,
      surface:scenario==='login'?'credentials':scenario==='unknown'?undefined:'business'});
    await s.run();
    assert.equal(s.rows[0].status,'blocked');
    assert.equal(s.arrivals.length,0);
    assert.equal(s.actions.length,0);
  }
});

test('the first model inspection still belongs to the document prepared for this native read',async()=>{
  const {viewport}=require('../scripts/model_viewport.cjs');
  const {nativeResults}=require('../scripts/native_results.cjs');
  for (const fault of ['document','url']) {
    let time=1,url='https://sample.invalid/#A',queries=0;
    const page={url:()=>url,mainFrame:()=>({evaluate:async()=>time})};
    const scope={product:'sample',environment:'test',source:'confirmed-test-data'};
    const poc={scope,inspect:async()=>{},clean:async()=>{}};
    const owner={insight:{method:'aiQuery'},scope:{project:'sample',environment:'test',
      viewport:'poc-business-viewport+adjacent-rows+display-names',data:'inspect A'}};
    const view=viewport({page,poc,deny:()=>{throw Error('E_MIDSCENE_MODEL_SURFACE');}});
    const agent={interface:{underlyingPage:page},dump:{executions:[],sdkVersion:'1.17.7'},aiQuery(){queries++;}};
    const spec={step_id:'read',case_id:'sample',run_id:'local',branch_id:'main',attempt_id:'1',
      result_checks:[{id:'title',area:'首行',target:'标题',expected:'A'}]};
    const model={async insight(s,tool,demand,request){
      if (fault==='document') time++;
      else url='https://sample.invalid/#B';
      await view.inspect(owner);
      return {value:await request()};
    }};
    await assert.rejects(nativeResults({spec,agent,actor:'midscene',model,poc,
      prepareNativeView(){},check:()=>true}),/E_MIDSCENE_MODEL_SURFACE/);
    assert.equal(queries,0);
  }
});
