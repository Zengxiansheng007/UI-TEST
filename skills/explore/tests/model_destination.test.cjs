'use strict';
// Synthetic SDK calls, real loopback HTTP receivers. No real browser or credentials.
const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'), path=require('node:path'), os=require('node:os');
const {createServer}=require('node:http');
const {runPageSteps}=require('../scripts/page_actions.cjs');
const {checkConsent}=require('../scripts/first_consent.cjs');

async function receiver(t,reply) {
  const arrivals=[];
  const server=createServer(async(req,res)=>{
    let raw='';
    for await (const chunk of req) raw+=chunk;
    arrivals.push({url:req.url,body:JSON.parse(raw)});
    reply(req,res,arrivals.length);
  });
  await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
  t.after(()=>new Promise(resolve=>server.close(resolve)));
  return {arrivals,destination:'http://127.0.0.1:'+server.address().port+'/v1'};
}
function ok(req,res) {
  res.setHeader('Content-Type','application/json');
  res.end(JSON.stringify({choices:[{message:{content:'ok'}}],usage:{prompt_tokens:2,completion_tokens:1}}));
}
function fixture(t,primary,fallback,roles=['default'],grantedModel='sample') {
  const outputRoot=fs.mkdtempSync(path.join(os.tmpdir(),'model-'));
  t.after(()=>fs.rmSync(outputRoot,{recursive:true,force:true}));
  const route={provider:'fixture',model:'sample',destination:primary.destination,proxy:'direct'};
  const backup=fallback&&{...route,model:'alternate',destination:fallback.destination};
  const permission={...route,model:grantedModel,fallback:backup?JSON.stringify(backup):'none',cost:'zero',viewport:'sample',data:'synthetic',
    project:'P',environment:'test',entry:'https://example.invalid',account:'A',role:'owner',module:'form',
    effect:'submit',count:1,object:'case1',recovery:'retry-and-switch',delivery:'local'};
  const step={step_id:'submit',permission,action:'Submit',operation:'aiTap',target:'Submit',
    phase:'test',expect:{selector:'#done',visible:true}};
  const consent={task_id:'task1',instruction:{source:'user',ref:'sample',text:'Submit once',decisions:{submit:permission}}};
  const decision=checkConsent({consent,cases:[{id:'case1',steps:[step]}],outputRoot,runId:'run1'});
  let writes=0;
  const page={url:()=>permission.entry,locator:()=>({count:async()=>1,isVisible:async()=>!!writes})};
  const modelService={routes:{default:route},fallback:backup};
  const rows=[];
  class Agent {
    constructor(page,opts) {this.opts=opts;}
    async aiTap() {
      const {modelConfig,createOpenAIClient}=this.opts;
      for (const role of roles) {
        const prefix=role==='default'?'MIDSCENE_MODEL_':'MIDSCENE_'+role.toUpperCase()+'_MODEL_';
        const baseURL=modelConfig[prefix+'BASE_URL'];
        const model=modelConfig[prefix+'NAME'];
        const client=await createOpenAIClient({withOptions:opts=>opts},{baseURL});
        const body=JSON.stringify({model,messages:[{role:'user',content:'synthetic-image'}]});
        const result=await client.fetch(baseURL+'/chat/completions',{body,method:'POST'});
        assert.equal(result.status,200);
      }
      writes++;
    }
  }
  const run=()=>runPageSteps({page,PlaywrightAgent:Agent,steps:[step],modelService,decision,outputRoot,
    record:s=>rows.push(s),capture:async()=>{},stop:()=>{}});
  return {run,page,outputRoot,Agent,consent,step,rows,modelService,decision,writes:()=>writes};
}
test('one SDK action can use the approved backup without asking again or repeating the write',async t=>{
  const main=await receiver(t,(_,res)=>{res.writeHead(503);res.end();});
  const backup=await receiver(t,ok);
  const sample=fixture(t,main,backup);
  await sample.run();
  assert.deepEqual(main.arrivals.map(x=>x.body.model),['sample']);
  assert.deepEqual(backup.arrivals.map(x=>x.body.model),['alternate']);
  assert.equal(sample.writes(),1);
  assert.equal(sample.rows[0].status,'passed');
  assert.equal(sample.decision.counts.business,0);
});

function entries(sample) {
  return fs.readFileSync(sample.decision.journal,'utf8').trim().split('\n')
    .map(JSON.parse).filter(r=>r.model_event);
}
test('default, locate, planning and insight each verify the actual route, no implicit model or proxy',async t=>{
  const main=await receiver(t,ok),other=await receiver(t,ok);
  for (const role of ['default','locate','planning','insight']) {
    for (const [field,value] of Object.entries({proxy:other.destination,model:'other',provider:'unknown',destination:other.destination})) {
      const sample=fixture(t,main,null,[role]);
      sample.modelService.routes[role]={...sample.modelService.routes.default,[field]:value};
      await sample.run();
      assert.equal(sample.writes(),0);
      assert.deepEqual(entries(sample).at(-1).missing,[field]);
    }
  }
  assert.equal(main.arrivals.length+other.arrivals.length,0);
});
test('one business call, multiple actual requests, no total cap and no invented usage or billing',async t=>{
  const main=await receiver(t,(req,res,n)=>{
    if (n===1) {res.writeHead(503);res.end();}
    else if (n===2) res.end('{"choices":[{}]}');
    else ok(req,res);
  });
  const roles=Array.from({length:12},(_,i)=>['planning','default','insight'][i%3]);
  const sample=fixture(t,main,null,roles);
  await sample.run();
  assert.equal(sample.writes(),1);
  assert.equal(main.arrivals.length,13);
  const log=entries(sample);
  const attempts=log.filter(x=>x.model_event==='attempt');
  assert.equal(attempts.length,13);
  assert.equal(new Set(attempts.map(x=>x.action_id)).size,1);
  assert.deepEqual(attempts.slice(0,4).map(a=>a.role),['planning','planning','default','insight']);
  assert.equal(attempts[1].kind,'retry');
  const results=log.filter(x=>x.model_event==='result');
  assert.equal(results[0].status,503);
  assert.equal(results[1].usage,'unknown');
  assert.equal(results[1].settled,'unknown');
  assert.equal(results[1].estimate,'unknown');
  assert.deepEqual(results[2].usage,{prompt_tokens:2,completion_tokens:1});
  assert.equal(results.length,13);
  assert.doesNotMatch(JSON.stringify(log),/synthetic-image/);
});
test('refuse unknown backup, unapproved redirects and a persistent outage without replaying page actions',async t=>{
  const blocked=await receiver(t,ok);
  for (const mode of ['unapproved','redirect','outage']) {
    const main=await receiver(t,(_,res)=>{
      if (mode==='redirect') res.writeHead(307,{Location:blocked.destination});
      else res.writeHead(502);
      res.end();
    });
    const sample=fixture(t,main);
    if (mode==='unapproved') sample.modelService.fallback={...sample.modelService.routes.default,destination:blocked.destination};
    await sample.run();
    assert.equal(sample.writes(),0);
    assert.equal(blocked.arrivals.length,0);
    assert.equal(main.arrivals.length,mode==='outage'?2:1);
    const last=entries(sample).at(-1);
    assert.equal(last.model_event,'stop');
    assert.equal(last.reason,mode==='outage'?'NO_PROGRESS':mode==='redirect'?'REDIRECT':'SCOPE');
    assert.equal(last.last_status,mode==='redirect'?307:502);
  }
});

test('a normal stage takes its decisions from the consent check and uses the same receiver',async t=>{
  const main=await receiver(t,ok);
  const role='locate';
  const sample=fixture(t,main,null,[role]);
  const {runExplorationStage}=require('../scripts/exploration_stage.cjs');
  const {dimensions,png,reviewPage}=require('../../explore-chrome/tests/page_sample.cjs');
  const {page,outputRoot,Agent,consent,step,modelService}=sample;
  Object.assign(page,{context:()=>({}),frames:()=>[],screenshot:async()=>png,
    mainFrame:()=>({evaluate:async()=>dimensions})});
  const result=await runExplorationStage({page,PlaywrightAgent:Agent,modelService,outputRoot,consent,
    runId:'run2',reviewPage,cases:[{id:'case1',usesStagePage:true,steps:[step]}]});
  assert.equal(main.arrivals.length,1);
  assert.equal(sample.writes(),1);
  assert.equal(result.consent.counts.business,0);
  assert.equal(JSON.parse(fs.readFileSync(result.observations)).cases[0].steps[0].status,'passed');
  assert.equal(entries(sample).find(e=>e.model_event==='attempt').role,'locate');
});

test('provider counters stay distinct from estimates, settlement, and unknowns',async t=>{
  const main=await receiver(t,(_,res)=>{
    res.end(JSON.stringify({usage:{input_tokens:0,total_tokens:12},settled:{amount:0.014,currency:'USD'},
      estimate:{amount:0.02,currency:'USD'}}));
  });
  const sample=fixture(t,main);
  await sample.run();
  const [result]=entries(sample).filter(r=>r.model_event==='result');
  assert.deepEqual(result.usage,{input_tokens:0,total_tokens:12});
  assert.deepEqual(result.settled,{amount:0.014,currency:'USD'});
  assert.deepEqual(result.estimate,{amount:0.02,currency:'USD'});
});

test('before transmission stop a changed approved page, unverified route and missing model scope',async t=>{
  const main=await receiver(t,ok);
  for (const reason of ['PAGE','ROUTE','SCOPE']) {
    const sample=fixture(t,main);
    if (reason==='PAGE') sample.page.url=()=> 'https://elsewhere.invalid';
    if (reason==='ROUTE') sample.modelService.routes.default.proxy=null;
    if (reason==='SCOPE') sample.decision.decisions[0].allowed=false;
    await sample.run();
    assert.equal(sample.writes(),0);
    assert.equal(main.arrivals.length,0);
    if (reason==='ROUTE') assert.equal(entries(sample).at(-1).reason,'ROUTE');
    assert.match(sample.rows[0].reason,new RegExp('E_MIDSCENE_MODEL_'+reason));
  }
});

test('a prohibited planning role cannot inherit a valid default',async t=>{
  const main=await receiver(t,ok);
  const sample=fixture(t,main,null,['planning'],JSON.stringify({default:'sample',planning:null}));
  await sample.run();
  assert.equal(main.arrivals.length,0);
  assert.equal(sample.writes(),0);
  assert.deepEqual(entries(sample).at(-1).missing,['model']);
});
