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
function fixture(t,primary,fallback,roles=['default'],grantedModel='sample',limits={}) {
  const outputRoot=fs.mkdtempSync(path.join(os.tmpdir(),'model-'));
  t.after(()=>fs.rmSync(outputRoot,{recursive:true,force:true}));
  const route={provider:'fixture',model:'sample',destination:primary.destination,proxy:'direct'};
  const backup=fallback&&{...route,model:'alternate',destination:fallback.destination};
  const permission={...route,model:grantedModel,fallback:backup?JSON.stringify(backup):'none',cost:'zero',viewport:'sample',data:'synthetic',
    project:'P',environment:'test',entry:'https://example.invalid',account:'A',role:'owner',module:'form',
    effect:'submit',count:1,object:'case1',recovery:'retry-and-switch',delivery:'local'};
  const step={step_id:'submit',permission,action:'Submit',operation:'aiTap',target:'Submit',
    phase:'test',expect:{selector:'#done',visible:true}};
  const consent={task_id:'task1',instruction:{...limits,source:'user',ref:'sample',text:'Submit once',decisions:{submit:permission}}};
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
      await this.opts.beforeInvokeAction?.('Tap',{});
      writes++;
    }
  }
  const run=(capture=async()=>{})=>runPageSteps({page,PlaywrightAgent:Agent,steps:[step],modelService,decision,outputRoot,
    record:s=>rows.push(s),capture,stop:()=>{}});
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

test('a retained attempt forbids restarting a missing task journal under a new run',async t=>{
  const main=await receiver(t,ok);
  const sample=fixture(t,main,null,['default'],'sample',{model_calls:1});
  const {consent,outputRoot,step,decision}=sample;
  await sample.run();
  assert.equal(main.arrivals.length,1);
  // Keep the original ledger aside as well as the on-disk attempt directory.
  fs.mkdirSync(decision.journal+'.attempts');
  fs.renameSync(decision.journal,decision.journal+'.saved');
  assert.throws(()=>checkConsent({consent,outputRoot,cases:[{id:'case1',steps:[step]}],runId:'run2'}),
    /E_CONSENT_JOURNAL/);
  assert.ok(!fs.existsSync(decision.journal));
  assert.equal(main.arrivals.length,1);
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
  // Standalone stages bind a real runner inside the authorized project.
  const {outputRoot,Agent,consent,step,modelService}=sample;
  const runner=path.join(outputRoot,'run.cjs');
  fs.writeFileSync(runner,`
    const fs=require('node:fs'),assert=require('node:assert/strict');
    const {runExplorationStage}=require(${JSON.stringify(require.resolve("../scripts/exploration_stage.cjs"))});
    const {dimensions,png,reviewPage}=require(${JSON.stringify(require.resolve("../../explore-chrome/tests/page_sample.cjs"))});
    const {consent,step,modelService,roles}=JSON.parse(fs.readFileSync('input.json'));
    let writes=0;
    ${Agent.toString()}
    const page={url:()=>step.permission.entry,context:()=>({}),frames:()=>[],screenshot:async()=>png,
      locator:()=>({count:async()=>1,isVisible:async()=>!!writes}),
      mainFrame:()=>({evaluate:async()=>dimensions})};
    runExplorationStage({page,PlaywrightAgent:Agent,modelService,outputRoot:__dirname,consent,
      runId:'run2',reviewPage,cases:[{id:'case1',usesStagePage:true,steps:[step]}]})
      .then(result=>fs.writeFileSync('result.json',JSON.stringify({result,writes})));
  `);
  fs.writeFileSync(path.join(outputRoot,'input.json'),JSON.stringify({consent,step,modelService,roles:[role]}));
  await require('node:util').promisify(require('node:child_process').execFile)(
    process.execPath,[runner],{cwd:outputRoot,timeout:150000});
  const {result,writes}=JSON.parse(fs.readFileSync(path.join(outputRoot,'result.json')));
  assert.equal(main.arrivals.length,1);
  assert.equal(writes,1);
  assert.equal(result.consent.attempt.runner,'run.cjs');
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

test('before transmission stop a changed approved page, unverified route and out-of-scope model',async t=>{
  const main=await receiver(t,ok);
  for (const reason of ['PAGE','ROUTE','SCOPE']) {
    const sample=fixture(t,main);
    if (reason==='PAGE') sample.page.url=()=> 'https://elsewhere.invalid';
    if (reason==='ROUTE') sample.modelService.routes.default.proxy=null;
    if (reason==='SCOPE') sample.modelService.routes.default.model='unapproved';
    assert.equal(sample.decision.decisions[0].allowed,true,reason+' must reach the model boundary');
    await sample.run();
    assert.equal(sample.writes(),0);
    assert.equal(main.arrivals.length,0);
    assert.equal(sample.rows[0].status,'blocked');
    assert.match(sample.rows[0].reason,new RegExp('E_MIDSCENE_MODEL_'+reason+'$'));
    const log=entries(sample);
    assert.deepEqual(log.map(row=>row.model_event),['action','stop']);
    assert.equal(log[1].reason,reason);
    if (reason==='SCOPE') assert.deepEqual(log[1].missing,['model']);
  }
});

test('a disallowed single-use step stops before the SDK even without a project grant',async t=>{
  const main=await receiver(t,ok);
  const sample=fixture(t,main);
  assert.equal(sample.decision.decisions[0].project_ref,undefined);
  sample.decision.decisions[0].allowed=false;
  await sample.run();
  assert.equal(sample.rows[0].status,'blocked');
  assert.match(sample.rows[0].reason,/E_CONSENT_REVOKED$/);
  assert.equal(sample.rows[0].action_actor,'none');
  assert.deepEqual(entries(sample),[]);
  assert.equal(main.arrivals.length,0);
  assert.equal(sample.writes(),0);
});

test('project revocation before dispatch takes precedence even if the model has changed',async t=>{
  const main=await receiver(t,ok);
  for (const model of ['sample','unapproved']) {
    const sample=fixture(t,main);
    const id=projectDecision(sample);
    assert.equal(change(sample,id).status,'changed');
    // The cached receipt still looks valid. The current project decision must win.
    assert.equal(sample.decision.decisions[0].allowed,true);
    sample.modelService.routes.default.model=model;
    await sample.run();
    assert.equal(sample.rows[0].status,'blocked');
    assert.match(sample.rows[0].reason,/E_CONSENT_REVOKED$/);
    assert.equal(sample.rows[0].action_actor,'none');
    assert.deepEqual(entries(sample),[]);
    const stops=fs.readFileSync(sample.decision.journal,'utf8').trim().split('\n')
      .map(JSON.parse).filter(row=>row.consent_event==='revoked');
    assert.deepEqual(stops.map(r=>[r.step_id,r.phase,r.project_ref,r.change_ref]),
      [['submit','action',id,'change-'+id]]);
    assert.equal(main.arrivals.length,0);
    assert.equal(sample.writes(),0);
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

test('a single action stops at ten attempts including parse retry, re-planning and the failed tenth',async t=>{
  const main=await receiver(t,(req,res,n)=>{
    if (n===1) return res.end('{');
    if (n===10) {res.writeHead(503);return res.end();}
    ok(req,res);
  });
  const roles=['planning','locate','planning','insight','default','planning','locate','insight','planning'];
  const sample=fixture(t,main,null,roles,'sample',{model_calls:10});
  await sample.run();
  const log=entries(sample);
  console.log('N26 arrivals',main.arrivals.length,log.map(x=>x.status ?? x.reason ?? x.role ?? x.model_event));
  assert.equal(main.arrivals.length,10);
  assert.equal(sample.writes(),0);
  const attempts=log.filter(r=>r.model_event==='attempt');
  assert.equal(attempts.length,10);
  assert.equal(attempts[1].kind,'retry');
  assert.equal(attempts[1].reason,'parse');
  assert.deepEqual(attempts.slice(1).map(r=>r.role),roles);
  assert.equal(log.at(-2).status,503);
  assert.equal(log.at(-1).reason,'REQUEST_LIMIT');
  assert.equal(log.at(-1).used,10);
  assert.equal(log.at(-1).remaining,0);
});

test('a new run and changed model cannot reset the cap or fund a backup after the final failure',async t=>{
  const main=await receiver(t,(_,res)=>{res.writeHead(503);res.end();});
  const backup=await receiver(t,ok);
  const sample=fixture(t,main,backup,['planning','locate'],'sample',{model_calls:3});
  await sample.run();
  assert.equal(main.arrivals.length,2);
  assert.equal(backup.arrivals.length,1);
  assert.equal(sample.writes(),0);
  const {consent,step,page,Agent,modelService,outputRoot}=sample;
  delete consent.instruction.model_calls;
  step.permission.model=modelService.routes.default.model='replacement';
  const decision=checkConsent({consent,cases:[{id:'case1',steps:[step]}],outputRoot,runId:'rerun'});
  await runPageSteps({page,PlaywrightAgent:Agent,steps:[step],modelService,decision,outputRoot,
    record:()=>{},capture:async()=>{},stop:()=>{}});
  assert.equal(main.arrivals.length+backup.arrivals.length,3);
  assert.equal(entries(sample).at(-1).run_id,'rerun');
  assert.equal(entries(sample).at(-1).remaining,0);
  assert.equal(entries(sample).at(-1).used,3);
  assert.equal(sample.writes(),0);
});
test('a cost ceiling with post hoc estimates sends no request and offers explicit choices',async t=>{
  const main=await receiver(t,(_,res)=>res.end(JSON.stringify({estimate:{amount:0.01,currency:'USD'}})));
  const sample=fixture(t,main);
  sample.step.permission.cost='0.50 USD';
  const {consent,step,outputRoot}=sample;
  Object.assign(sample.decision,checkConsent({consent,cases:[{id:'one',steps:[step]}],outputRoot,runId:'cost'}));
  await sample.run();
  assert.equal(main.arrivals.length,0);
  assert.equal(sample.writes(),0);
  const stop=entries(sample).at(-1);
  assert.equal(stop.reason,'COST_UNVERIFIED');
  assert.deepEqual(stop.choices,['stop','use-guaranteed-pricing','request-new-decision']);
});

test('do not attempt an opaque proxy path under a hard cap',async t=>{
  const main=await receiver(t,ok);
  const sample=fixture(t,main,null,['locate'],'sample',{model_calls:1});
  const {step,consent,modelService,outputRoot}=sample;
  step.permission.proxy=modelService.routes.default.proxy=main.destination.slice(0,-3);
  Object.assign(sample.decision,checkConsent({consent,cases:[{id:'one',steps:[step]}],outputRoot,runId:'opaque'}));
  await sample.run();
  assert.equal(main.arrivals.length,0);
  assert.equal(entries(sample).at(-1).reason,'RETRIES_UNVERIFIED');
  assert.ok(entries(sample).at(-1).choices.includes('use-visible-transport'));
});

test('a capped task refuses an adapter with hidden retries before it receives the action',async t=>{
  const main=await receiver(t,ok);
  const sample=fixture(t,main,null,['default'],'sample',{model_calls:1});
  const {page,step,outputRoot,decision}=sample;
  let called=false;
  class OpaqueAgent {async aiTap(){called=true;}}
  await runPageSteps({page,PlaywrightAgent:OpaqueAgent,steps:[step],decision,outputRoot,
    record:()=>{},capture:async()=>{},stop:()=>{}});
  assert.equal(called,false);
  assert.equal(entries(sample).at(-1).reason,'RETRIES_UNVERIFIED');
  assert.equal(main.arrivals.length,0);
});

test('a missing response still spends the final attempt, another task does not inherit the cap',async t=>{
  const main=await receiver(t,(req,res,n)=>n===1?res.destroy():ok(req,res));
  const sample=fixture(t,main,null,['locate'],'sample',{model_calls:1});
  await sample.run();
  const log=entries(sample);
  assert.equal(main.arrivals.length,1);
  assert.equal(log.at(-2).status,'unknown');
  assert.equal(log.at(-1).reason,'REQUEST_LIMIT');
  const {decision,consent,outputRoot,step}=sample;
  consent.task_id='separate';
  delete consent.instruction.model_calls;
  step.permission.cost='approved-unlimited';
  Object.assign(decision,{model_calls:undefined},checkConsent({consent,cases:[{steps:[step]}],runId:'other',outputRoot}));
  await sample.run();
  assert.equal(main.arrivals.length,2);
  assert.equal(sample.writes(),1);
});


function projectDecision(sample,task='consented') {
  const {outputRoot,step}=sample;
  fs.writeFileSync(path.join(outputRoot,'ui-test.project.yaml'),'{}');
  const consent=structuredClone(sample.consent);
  consent.task_id=task;
  Object.assign(consent.instruction,{ref:'approve-'+task,mode:'explore',requested:{submit:step.permission}});
  Object.assign(sample.decision,checkConsent({outputRoot,runId:task,consent,cases:[{id:'case',steps:[step]}]}));
  return sample.decision.decisions[0].project_ref;
}
function change(sample,id,settings={action:'revoke'}) {
  return checkConsent({outputRoot:sample.outputRoot,consent:{task_id:sample.decision.task_id,
    instruction:{source:'user',ref:'change-'+id,text:'Change this exact permission.',mode:'change',id,...settings}}});
}
test('revocation during a request keeps its result and prevents recovery transmission',async t=>{
  let sample,id,receipt;
  const main=await receiver(t,(_,res)=>{
    receipt=change(sample,id);
    res.writeHead(503);
    res.end();
  });
  const backup=await receiver(t,ok);
  sample=fixture(t,main,backup);
  id=projectDecision(sample);
  const {caseCapture}=require('../scripts/stage_capture.cjs');
  const {dimensions,png}=require('../../explore-chrome/tests/page_sample.cjs');
  const evidence={run_id:sample.decision.run_id,case_id:'case',steps:[]};
  const reads=[];
  sample.page.mainFrame=()=>({evaluate:async()=>{reads.push('measure');return dimensions;}});
  sample.page.screenshot=async()=>{reads.push('screenshot');return png;};
  sample.page.locator=()=>{reads.push('readback');throw Error('unexpected read');};
  await sample.run(caseCapture(evidence,sample.outputRoot,[],undefined,{decision:sample.decision}));
  assert.equal(main.arrivals.length,1);
  assert.equal(backup.arrivals.length,0);
  assert.deepEqual(reads,[]);
  assert.equal(sample.rows.length,1);
  const [step]=sample.rows;
  assert.equal(step.status,'blocked');
  assert.match(step.reason,/E_MIDSCENE_MODEL_REVOKED$/);
  assert.equal(step.interval.termination,'cancelled');
  assert.equal(step.action_actor,'midscene-substitute');
  assert.equal(step.dispatch_count,1); // The SDK was entered, but it did not tap.
  assert.equal(step.dispatch_outcome,'unconfirmed');
  assert.equal(step.verification_actor,'none');
  assert.deepEqual(evidence.steps[0].images.map(i=>[i.point,i.missing_reason]),
    [['blocked','许可失效，未采集页面']]);
  assert.equal(sample.writes(),0);
  assert.equal(receipt.status,'changed');
  const log=entries(sample);
  assert.deepEqual(log.map(row=>row.model_event),['action','attempt','result','stop']);
  assert.equal(log[1].kind,'initial');
  assert.equal(log[1].used,1);
  assert.equal(log[1].route.destination,main.destination);
  assert.equal(log[2].request_id,log[1].request_id);
  assert.equal(log[2].status,503);
  assert.equal(log[3].last_status,503);
  assert.equal(log[3].reason,'REVOKED');
  assert.ok(log.every(row=>row.action_id===log[0].action_id));
  assert.throws(()=>require('../scripts/first_consent.cjs').assertCurrent(sample.decision,'submit','resume'),
    /E_CONSENT_REVOKED/);
  const rows=fs.readFileSync(sample.decision.journal,'utf8').trim().split('\n').map(JSON.parse);
  const stopped=rows.filter(row=>row.consent_event==='revoked');
  assert.deepEqual(stopped.map(row=>row.phase),['switch','resume']);
  assert.deepEqual(rows.map(row=>row.model_event || row.consent_event).filter(Boolean),
    ['action','attempt','result','revoked','stop','revoked']);
  assert.ok(stopped.every(row=>row.project_ref===id && row.step_id==='submit' && row.change_ref==='change-'+id));
  console.log({before:log[1],change:receipt.changes.at(-1),stopped,arrivals:[main.arrivals.length,backup.arrivals.length]});
});


test('a temporary project request allowance expires and cannot raise a task hard limit',async t=>{
  const main=await receiver(t,ok);
  const sample=fixture(t,main,null,['default','default','default']);
  const id=projectDecision(sample);
  const permanent=change(sample,id,{action:'limit',model_calls:1,ref:'project-limit'});
  assert.equal(permanent.grants[0].model_calls,1);
  const temporary=change(sample,id,{action:'limit',model_calls:3,duration:'task',ref:'temporary'});
  assert.equal(temporary.grants[0].model_calls,3);
  await sample.run();
  assert.equal(main.arrivals.length,3);
  assert.equal(sample.writes(),1);
  const next=projectDecision(sample,'next-task');
  const query=()=>checkConsent({outputRoot:sample.outputRoot,consent:{task_id:sample.decision.task_id,
    instruction:{mode:'inspect',source:'user',ref:'inspect',text:'Check the active limit.'}}});
  assert.equal(query().grants[0].model_calls,1);
  await sample.run();
  assert.equal(main.arrivals.length,4);
  assert.equal(sample.writes(),1);
  assert.equal(entries(sample).at(-1).reason,'REQUEST_LIMIT');
  sample.consent.instruction.model_calls=0;
  projectDecision(sample,'hard-limit');
  change(sample,next,{action:'limit',model_calls:5,duration:'task',ref:'raise-project'});
  await sample.run();
  assert.equal(main.arrivals.length,4);
  assert.equal(entries(sample).at(-1).model_calls,0);
  assert.throws(()=>change(sample,id,{action:'limit',model_calls:null,ref:'invalid'}));
  console.log({limits:query().changes.map(row=>[row.ref,row.before.model_calls,row.after.model_calls]),
    nextTask:next,arrivals:main.arrivals.length,writes:sample.writes()});
});


test('revocation while locating prevents the subsequent SDK action',async t=>{
  let sample,id;
  const main=await receiver(t,(req,res)=>{change(sample,id);ok(req,res);});
  sample=fixture(t,main);
  id=projectDecision(sample);
  await sample.run();
  assert.equal(main.arrivals.length,1);
  assert.equal(sample.writes(),0);
  assert.equal(sample.rows[0].status,'blocked');
  assert.match(sample.rows[0].reason,/REVOKED/);
  assert.deepEqual(entries(sample).map(row=>row.model_event),['action','attempt','result']);
});


test('temporary items survive a deferred sibling, but cannot be promoted or spliced',async t=>{
  const sample=fixture(t,{destination:'http://127.0.0.1:1/v1'});
  const original=projectDecision(sample);
  const {step,outputRoot}=sample;
  const wanted={account:'second',data:'temporary',fallback:'later'};
  function ask(task,values,answer) {
    const permission={...step.permission,...values};
    const instruction={mode:'explore',ref:'choose-'+task,source:'user',text:'Use the requested scope only.',
      requested:{submit:permission}};
    return checkConsent({outputRoot,runId:'run-'+task,consent:{task_id:task,instruction,answer},
      cases:[{id:'case',steps:[{...step,permission}]}]});
  }
  const {question}=ask('delta',wanted);
  assert.deepEqual(question.items[0].scope,wanted);
  assert.equal(ask('delta',wanted).allowed,false);
  const result=ask('delta',wanted,{source:'user',ref:'choice',text:'Allow account, data this time, defer backup',
    question_ref:question.ref,decisions:{submit:wanted},choices:{submit:{data:'task',fallback:'defer'}}});
  assert.equal(result.allowed,false);
  assert.equal(result.counts.business,1);
  assert.equal(ask('delta',{account:'second',data:'temporary'}).allowed,true);
  assert.equal(ask('new',{account:'second',data:'temporary'}).allowed,false);
  assert.equal(ask('new',{account:'second'}).allowed,true);
  assert.equal(ask('new',{account:'second',role:'admin'}).allowed,false);
  assert.equal(ask('new',{data:'temporary'}).allowed,false);
  assert.equal(ask('new',{}).decisions[0].project_ref,original);
  const role=ask('pair',{account:'third',role:'admin'}).question;
  ask('pair',{account:'third',role:'admin'},{source:'user',ref:'pair-choice',text:'Role only this time.',
    question_ref:role.ref,decisions:{submit:{account:'third',role:'admin'}},choices:{submit:{role:'task'}}});
  assert.equal(ask('next',{account:'third'}).allowed,false);
  assert.equal(ask('next',{role:'admin'}).allowed,false);
  const update=change(sample,original,{action:'replace',replace:{account:'updated'},ref:'rename'});
  assert.equal(update.changes.at(-1).before.scope.account,'A');
  assert.equal(update.changes.at(-1).after.scope.account,'updated');
  assert.equal(ask('post',{}).allowed,false);
  assert.equal(ask('post',{account:'updated'}).allowed,true);
  assert.equal(ask('post',{account:'second'}).allowed,true);
});


test('a temporary allowance never escapes through an approved account change',t=>{
  const sample=fixture(t,{destination:'http://127.0.0.1:1/v1'});
  const id=projectDecision(sample);
  change(sample,id,{action:'limit',model_calls:2,ref:'default-cap'});
  change(sample,id,{action:'limit',model_calls:9,duration:'task',ref:'temporary-cap'});
  const {outputRoot,step}=sample;
  const permission={...step.permission,account:'alternate'};
  const instruction={mode:'explore',source:'user',ref:'another',text:'Approve second account.',
    requested:{submit:permission},decisions:{submit:{account:'alternate'}}};
  const next=checkConsent({consent:{task_id:'consented',instruction},runId:'second',outputRoot,
    cases:[{id:'sample',steps:[{...step,permission}]}]});
  assert.equal(next.allowed,true);
  change(sample,id,{action:'replace',replace:{account:'new-owner'},ref:'change-owner'});
  const result=checkConsent({outputRoot,consent:{task_id:'later',instruction:{mode:'inspect',source:'user',
    ref:'later',text:'Inspect'}}});
  assert.deepEqual(result.grants.map(row=>[row.scope.account,row.model_calls]).sort(),
    [['alternate',2],['new-owner',2]]);
});


test('a later project cap also blocks an unmetered adapter',async t=>{
  const sample=fixture(t,{destination:'http://127.0.0.1:1/v1'});
  const id=projectDecision(sample);
  change(sample,id,{action:'limit',model_calls:1,ref:'new-cap'});
  const {page,step,decision,outputRoot}=sample;
  let calls=0;
  class Unmetered {async aiTap(){calls++;}}
  await runPageSteps({page,PlaywrightAgent:Unmetered,steps:[step],decision,outputRoot,
    record:row=>sample.rows.push(row),capture:async()=>{},stop:()=>{}});
  assert.equal(calls,0);
  assert.match(sample.rows[0].reason,/RETRIES_UNVERIFIED/);
});
