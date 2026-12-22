'use strict';
// Real consent, native observation, transport and local HTTP server. The page
// and SDK are synthetic. No browser, external model or login is involved.
const test=require('node:test'),assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),os=require('node:os');
const {createServer}=require('node:http');
const {checkConsent}=require('../scripts/first_consent.cjs');
const {connection}=require('../scripts/model_destination.cjs');

async function fixture(t) {
  const outputRoot=fs.mkdtempSync(path.join(os.tmpdir(),'native-consent-'));
  fs.writeFileSync(path.join(outputRoot,'ui-test.project.yaml'),'project: P\n');
  const arrivals=[];
  const server=createServer(async(req,res)=>{
    const chunks=[];
    for await(const chunk of req) chunks.push(chunk);
    arrivals.push(JSON.parse(Buffer.concat(chunks)));
    res.end('{"synthetic":true}');
  });
  await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
  t.after(async()=>{
    await new Promise(resolve=>server.close(resolve));
    fs.rmSync(outputRoot,{recursive:true,force:true});
  });
  const route={provider:'fixture',model:'sample',proxy:'direct',
    destination:'http://127.0.0.1:'+server.address().port+'/v1'};
  const permission={...route,project:'P',environment:'test',entry:'https://sample.invalid/',
    account:'writer',role:'editor',module:'notices',object:'R2',effect:'read',
    recovery:'retry',delivery:'local',cost:'zero',fallback:'none',viewport:'summary',data:'fixture'};
  const step={step_id:'read',operation:'read',action:'核对第二行状态',permission};
  const cases=[{id:'A',original_case:{version:'1.3'},steps:[step]}];
  const instruction={source:'user',ref:'turn1',text:'核对第二行',mode:'explore',
    requested:{read:permission},decisions:{read:permission}};
  const input={cases,outputRoot,runId:'run1',consent:{task_id:'T',instruction}};
  const page={url:()=>permission.entry,frames:()=>[],mainFrame:()=>({evaluate:async()=>1})};
  const modelService={routes:{default:route}};
  return {input,page,step,permission,modelService,arrivals};
}

test('native query and assertion cannot use an unbound legacy viewport to send arbitrary content',async t=>{
  const {input,step,page,modelService,arrivals}=await fixture(t);
  const decision=checkConsent(input);
  assert.equal(decision.allowed,true);
  const model=connection({decision,page,modelService});
  for (const method of ['aiQuery','aiAssert']) {
    const send=async()=>{
      const baseURL=model.options.modelConfig.MIDSCENE_INSIGHT_MODEL_BASE_URL;
      const client=await model.options.createOpenAIClient({withOptions:o=>o},{baseURL});
      return client.fetch(baseURL+'/responses',{method:'POST',
        body:JSON.stringify({model:'sample',input:'hidden fake credential'})});
    };
    await assert.rejects(model.insight(step,method,'R2',send),/VIEW_SCOPE/);
  }
  assert.equal(arrivals.length,0);
});

test('a native step cannot bypass the viewport check during planning or location',async t=>{
  const {input,step,page,modelService}=await fixture(t);
  step.operation='aiTap';
  const decision=checkConsent(input);
  const model=connection({decision,page,modelService});
  let actions=0;
  await assert.rejects(model.run(step,async()=>++actions),/VIEW_SCOPE/);
  assert.equal(actions,0);
});

test('native read-only steps reuse the complete choice and stop on cross-entry revocation',async t=>{
  const {input,step,page,permission,modelService,arrivals}=await fixture(t);
  const {runExplorationStage}=require('../scripts/exploration_stage.cjs');
  const {instruction}=input.consent;
  permission.viewport='poc-business-viewport+adjacent-rows+display-names';
  const {viewport,data,...partial}=permission;
  instruction.decisions={read:partial};
  const first=(await runExplorationStage(input)).consent;
  assert.deepEqual(first.question.items.map(x=>x.missing),[['viewport','data']]);
  assert.equal(first.allowed,false);
  input.consent.answer={source:'user',ref:'turn2',text:'允许画面和输入',question_ref:first.question.ref,
    decisions:{read:{viewport,data}}};
  input.consent.events=[{kind:'host',ref:'host',reason:'host check',pending:true}];
  assert.equal(checkConsent(input).allowed,false);
  input.consent.events[0].pending=false;
  const armed=checkConsent(input);
  assert.equal(armed.allowed,true);
  assert.deepEqual(armed.counts,{host:1,system:0,captcha:0,adjudication:0,business:1});
  assert.equal(armed.decisions[0].sources.data,'turn2');
  input.consent={task_id:'next',instruction:{...instruction,ref:'turn3',decisions:{}}};
  const next=checkConsent({...input,runId:'run2'});
  assert.equal(next.allowed,true);
  assert.equal(next.counts.business,0);
  const id=next.decisions[0].project_ref;
  assert.equal(id,armed.decisions[0].project_ref);
  const model=connection({decision:next,page,modelService});
  const changed=await runExplorationStage({outputRoot:input.outputRoot,consent:{
    instruction:{mode:'change',source:'user',ref:'withdraw',text:'撤销',action:'revoke',id}}});
  assert.equal(changed.status,'changed');
  let invoked=false;
  await assert.rejects(model.insight(step,'aiAssert','R2',async()=>{invoked=true;}),/REVOKED/);
  assert.equal(invoked,false);
  assert.equal(arrivals.length,0);
  const rows=fs.readFileSync(next.journal,'utf8').trim().split('\n').map(JSON.parse);
  assert.deepEqual(rows.filter(r=>r.consent_event==='revoked').map(r=>r.change_ref),['withdraw']);
  assert.equal(rows.some(r=>r.model_event==='attempt'),false);
});
