'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {runExplorationStage} = require('../scripts/exploration_stage.cjs');

test('a dangling linked call fails before any SDK effect through the normal entry', async t => {
  const outputRoot = fs.mkdtempSync(path.join(require('node:os').tmpdir(), 'mid-link-'));
  t.after(()=>fs.rmSync(outputRoot,{recursive:true,force:true}));
  let taps=0;
  class Agent {async aiTap(){taps++;}}
  const page={context:()=>({}), locator:()=>({count:async()=>1,isVisible:async()=>true})};
  const cases=[{id:'A',usesStagePage:true,linked_call:{packet_id:'P-B',resume_step:'A10'},steps:[
    {step_id:'A09',action:'Create',phase:'test',operation:'aiTap',target:'Submit',expect:{selector:'h1',visible:true}}]}];
  await assert.rejects(runExplorationStage({runId:'bad',outputRoot,cases,page,PlaywrightAgent:Agent}),/E_MIDSCENE_LINK/);
  assert.equal(taps,0);
});

test('a pure business read records no SDK action or fabricated dispatch', async()=>{
  const {runPageSteps,validateSteps}=require('../scripts/page_actions.cjs');
  const steps=[{step_id:'B03',action:'Check approval',phase:'test',operation:'read',target:'approval',
    expect:{selector:'#status',text:'approved'}}];
  const page={locator:()=>({count:async()=>1,isVisible:async()=>true,innerText:async()=>'approved'})};
  const saved=[];
  validateSteps(steps);
  await runPageSteps({page,steps,record:s=>saved.push(s),capture:async()=>{},stop:assert.fail});
  const [row]=saved;
  assert.equal(row.status,'passed');
  assert.equal(row.action_actor,'none');
  assert.equal(row.verification_actor,'playwright');
  assert.equal(row.action_receipt_ref,undefined);
  assert.equal(row.dispatch_count??0,0);
});

test('a planned navigation cannot request a different URL before or within a linked case',async()=>{
  const {runPageSteps}=require('../scripts/page_actions.cjs');
  const entry='https://sample.invalid/approved';
  const step={step_id:'navigate',operation:'goto',phase:'preparation',action:'Open',
    permission:{entry},target:entry+'-other',expect:{selector:'h1',visible:true}};
  const calls=[];
  const page={url:()=>entry,goto:async url=>calls.push(url),
    locator:()=>({count:()=>1,isVisible:()=>true})};
  const decision={decisions:[{step_id:step.step_id,allowed:true,scope:{entry}}]};
  for (const linked of [undefined,{guard:async()=>{},after:async()=>{}}]) {
    const rows=[];
    await runPageSteps({page,steps:[step],decision,linked,record:s=>rows.push(s),capture:async()=>{},stop:()=>{}});
    assert.deepEqual(calls,[]);
    assert.equal(rows[0].status,'blocked');
    assert.match(rows[0].reason,/E_CONSENT_ENTRY/);
    assert.equal(rows[0].dispatch_count,undefined);
  }
});

const shared=path.resolve(__dirname,'../../explore-chrome/scripts');
test('a linked pair and an independent case stop separately before dispatch',async t=>{
  for (const variant of ['A09','B02','C01','withdraw-opening','withdraw-before']) {
    await runIndependent(t,variant);
  }
});

test('revocation during opening stops explicit POC navigation before the first step',async t=>{
  await runIndependent(t,'withdraw-goto');
});

test('revocation on landing suppresses business checks and failure capture',async t=>{
  await runIndependent(t,'withdraw-landing');
});

async function runIndependent(t,variant) {
    const revoke=variant.startsWith('withdraw');
    const missing=revoke?'B02':variant;
    const root=fs.mkdtempSync(path.join(require('node:os').tmpdir(),'linked-consent-'));
    t.after(()=>fs.rmSync(root,{recursive:true,force:true}));
    const cases=fixture();
    const c={...cases[1],id:'C',packet_id:'P-C',target_url:'http://127.0.0.1/independent',steps:[{...cases[0].steps[1],
      step_id:'C01',expect:{selector:'#state',text:'draft'}}]};
    cases.push(c);
    if (revoke) {
      fs.writeFileSync(path.join(root,'ui-test.project.yaml'),'sample');
      cases.push({...c,id:'D',packet_id:'P-D',target_url:'http://127.0.0.1/later',
        steps:[{...c.steps[0],step_id:'D01'}]});
    }
    if (['withdraw-goto','withdraw-landing'].includes(variant))
      Object.assign(c.steps[0],{operation:'goto',target:c.target_url,phase:'preparation'});
    const decisions={};
    for(const item of cases) for (const s of item.steps){
      const effect=({A09:'create',B02:'approve',A12:'send'})[s.step_id]??'read';
      s.permission={project:'sample',environment:'test',entry:item.target_url,account:'owner',role:'editor',
        module:'notices',object:'T-02',effect,count:1,recipients:'team',provider:'fixture',model:'sample',
        fallback:'none',proxy:'direct',destination:'fixture',cost:'zero',viewport:'sample',data:'test',
        recovery:'stop',delivery:'local'};
      if (s.step_id!==missing) decisions[s.step_id]=s.permission;
    }
    const consent={task_id:'one',instruction:{source:'user',ref:'example',text:'Only selected cases',decisions}};
    if(revoke) Object.assign(consent.instruction,{mode:'explore',
      requested:Object.fromEntries(cases.flatMap(c=>c.steps.map(s=>[s.step_id,s.permission])))});
    const input={consent,cases,runId:'sample',outputRoot:root};
    const decision=require('../scripts/first_consent.cjs').checkConsent(input);
    assert.equal(decision.allowed,true,missing);
    assert.deepEqual(decision.blocked_cases.map(c=>c.index),missing==='C01'?[2]:[0,1]);
    if(missing==='C01') return;
    const runner=path.join(root,'read.cjs');
    input.sameWindow=missing==='A09';
    if(revoke) {
      input.when=variant;
      input.id=decision.decisions.find(d=>d.step_id==='C01').project_ref;
      assert.ok(input.id);
    }
    fs.writeFileSync(path.join(root,'input.json'),JSON.stringify(input));
    fs.writeFileSync(runner,`
      const fs=require('node:fs');
      const {runExplorationStage}=require(${JSON.stringify(require.resolve('../scripts/exploration_stage.cjs'))});
      const {png,dimensions,reviewPage}=require(${JSON.stringify(require.resolve('../../explore-chrome/tests/page_sample.cjs'))});
      const input=require('./input.json');
      async function revoke() {
        input.when=null;
        const result=await runExplorationStage({outputRoot:input.outputRoot,consent:{task_id:'change',
          instruction:{mode:'change',source:'user',ref:'cancel',text:'Stop C',id:input.id,action:'revoke'}}});
        if(result.status!=='changed') throw Error('expected withdrawal');
      }
      let windows=0;
      const page={context:()=>context,frames:()=>[],url:()=>input.cases[0].target_url,
        screenshot:async()=>png,mainFrame:()=>({evaluate:async()=>dimensions}),
        locator:()=>({count:()=>1,isVisible:()=>true,innerText:()=>{fs.appendFileSync('calls','wrong');return 'other';}})};
      let fresh;
      function openPage() {
        let url='about:blank';
        const landing=input.when==='withdraw-landing' && windows===1;
        return {...page,url:()=>url,goto:async to=>{
          url=to;fs.appendFileSync('calls',to);
          if(landing) await revoke();
        },close:async()=>{},
          screenshot:async()=>{if(landing) fs.appendFileSync('calls',' capture');return png;},
          frames:()=>landing && url!=='about:blank'?[{evaluate:async()=>{fs.appendFileSync('calls',' surface');return [];}}]:[],
          locator:()=>({count:()=>1,isVisible:()=>true,innerText:()=>{fs.appendFileSync('calls',' read');return 'draft';}})};
      }
      const context={
        newCDPSession:async target=>({detach:async()=>{},send:async()=>({
          targetInfo:{targetId:target===page?'first':'next',browserContextId:'same'}})}),
        browser:()=>({newBrowserCDPSession:async()=>({detach:async()=>{},send:async(command,args)=>{
          if(command==='Browser.getWindowForTarget' && args.targetId==='first' && !windows &&
              input.when==='withdraw-before') await revoke();
          if(command==='Target.createTarget' && args.newWindow) {
            windows++;
            fresh=openPage();
            if(['withdraw-opening','withdraw-goto'].includes(input.when) && windows===1) await revoke();
            return {targetId:'next'};
          }
          return {windowId:input.sameWindow || args.targetId==='first'?1:2};
        }})}),
        waitForEvent:async(_,opts)=>{if(await opts.predicate(fresh)) return fresh;throw Error('wrong target');}
      };
      class Agent {async aiTap(){fs.appendFileSync('calls','write');}}
      if(['withdraw-goto','withdraw-landing'].includes(input.when)) {
        const poc={source:'confirmed-test-data',product:'sample',project_group:'fixture',system:'notice',environment:'test'};
        Object.assign(input,{poc,currentPoc:p=>p.url()==='about:blank'?null:{poc,surface:'business'},
          credentialFree:()=>true});
      }
      runExplorationStage({...input,PlaywrightAgent:Agent,page,reviewPage})
        .then(result=>fs.writeFileSync('result.json',JSON.stringify({...result,windows})));
    `);
    const child=require('node:child_process').spawnSync(process.execPath,[runner],{cwd:root,encoding:'utf8',timeout:120000});
    assert.equal(child.status,0,child.stderr);
    const receipt=JSON.parse(fs.readFileSync(path.join(root,'result.json')));
    assert.ok(receipt.observations,receipt.reason);
    const rows=JSON.parse(fs.readFileSync(receipt.observations)).cases;
    if(revoke) {
      const calls=fs.readFileSync(path.join(root,'calls'),'utf8');
      if (variant==='withdraw-landing') {
        assert.equal(calls,c.target_url+'http://127.0.0.1/later read');
        const [step]=rows[2].steps;
        assert.equal(step.dispatch_outcome,'returned');
        assert.equal(step.status,'blocked');
        assert.match(step.reason,/E_CONSENT_REVOKED/);
        assert.ok(step.images[0].missing_reason);
        assert.equal(rows[3].steps[0].status,'passed');
        return;
      }
      assert.equal(calls,'http://127.0.0.1/later read');
      assert.equal(receipt.windows,variant==='withdraw-before'?1:2);
      assert.deepEqual(rows.map(r=>r.steps.length),[0,0,0,1]);
      assert.equal(rows[2].stopped_before,'C01');
      assert.match(rows[2].reason,/E_CONSENT_REVOKED/);
      assert.equal(rows[3].steps[0].status,'passed');
      return;
    }
    if(input.sameWindow) {
      assert.deepEqual(rows.map(r=>r.steps.length),[0,0,0]);
      assert.match(rows[2].reason,/separate browser window/);
      assert.equal(fs.existsSync(path.join(root,'calls')),false);
      return;
    }
    assert.deepEqual(rows.map(r=>r.steps.length),[0,0,1]);
    assert.equal(fs.readFileSync(path.join(root,'calls'),'utf8'),'http://127.0.0.1/independent read');
    assert.deepEqual(rows[2].browser_window,{original_window_id:1,window_id:2});
    assert.equal(rows[2].steps[0].status,'passed');
}

function fixture() {
  const field=(key,text)=>({selector:'#'+key,text});
  const base={usesStagePage:true,dependsOn:[],approval_ref:'isolated',target_url:'http://127.0.0.1/',
    session_guard:field('signed','owner')};
  const states=['draft','pending','approved','sent'];
  const write=(step_id,target,i)=>({step_id,operation:'aiTap',action:target,phase:'test',target,
    business_target:{strategy:'snapshot',role:'button',name:target,selector:'#action'+i},
    risk_level:'r2-ui-write-test',max_actions:1,
    write_guard:{object:field('id','T-02'),content:field('body','Hello'),audience:field('who','team'),
      permission:field('perm',target),state:{...field('state',states[i]),after:states[i+1]},
      records:field('rec'+i,'none')},
    observe:{write:{level:'accepted',allow_receipt_only:true},response:{origin:'http://127.0.0.1',method:'POST',pathname:'/submit/'+i,
      object:{source:'json',key:'id',value:'T-02'},business:{key:'accepted',value:true},timeoutMs:1000}}});
  const linked_call={packet_id:'P-B',resume_step:'A10',object:field('id','T-02'),
    state:{...field('state','pending'),after:'approved'},permission:{...field('perm','Approve'),after:'Send'}};
  return [{...base,id:'A',packet_id:'P-A',linked_call,steps:[write('A09','Create',0),
    {step_id:'A10',operation:'read',action:'Resume',phase:'test',target:'Approval',expect:field('state','approved')},write('A12','Send',2)]},
    {...base,id:'B',packet_id:'P-B',steps:[write('B02','Approve',1)]}];
}

test('reject alternate objects, unknown prerequisites and linked budget aliases before the first call',()=>{
  const {linkedPlan}=require('../scripts/linked_stage.cjs');
  const plan=linkedPlan(fixture(),'run',shared);
  assert.equal(plan.cases[0].linked_call.resume_step,'A10');
  for (const mutate of [
    ([a,b])=>b.steps[0].write_guard.object.text='other',
    ([a,b])=>b.approval_ref='other',
    ([a,b])=>b.packet_id=a.packet_id,
    ([a,b])=>b.steps[0].operation='click',
    ([a,b])=>{
      const alias=structuredClone(b.steps[0]);
      Object.assign(alias,{step_id:'alternate',target:'Accept',observe:{visible:{selector:'#state',text:'approved'}}});
      delete alias.write_guard;
      a.steps.splice(2,0,alias);
    },
    ([a,b])=>a.steps.splice(2,0,{step_id:'fake-retry',target:'Approve',operation:'aiTap',phase:'test'}),
    ([a,b])=>a.steps.splice(2,0,{step_id:'blind',target:'#confirm',operation:'click',phase:'control'}),
    ([a,b])=>delete b.steps[0].write_guard,
    ([a,b])=>b.steps[0].write_guard.records=a.steps[0].write_guard.records,
    ([a,b])=>b.dependsOn=['A'],
    ([a,b])=>a.linked_call.state.text='draft',
    ([a,b])=>a.steps[1].rebind_to='https://other.invalid',
    ([a,b])=>a.steps[1].confirmation={name:'approve'}]) {
    const cases=fixture();
    mutate(cases);
    assert.throws(()=>linkedPlan(cases,'run',shared),/E_MIDSCENE_LINK|E_CHROME_WRITE_CHAIN/);
  }
});

// No browser or model. This uses real shared observers with unavailable DOM
// feedback, a passive response and an isolated page-owned state machine.
async function execute(t,variant,existing){
  const root=existing??fs.mkdtempSync(path.join(require('node:os').tmpdir(),'linked-'));
  if(!existing)t.after(()=>fs.rmSync(root,{recursive:true,force:true}));
  const recovery=variant.startsWith('reconcile-');
  const fresh=variant==='fresh', runId=fresh?'newRun':'run', id=fresh?'T-03':'T-02';
  const output=path.join(root,runId);
  fs.mkdirSync(output);
  const cases=JSON.parse(JSON.stringify(fixture()).replaceAll('T-02',id));
  if(fresh) for(const c of cases) Object.assign(c,{approval_ref:'new-test-only',attempt:'2'});
  cases[1].steps[0].confirmation={selector:'#confirm',name:'Confirm',empty_input:'#reason'};
  const {linkedPlan,runPair}=require('../scripts/linked_stage.cjs');
  if(variant==='display') Object.assign(cases[1].steps[0],{display_only:true,expect:{selector:'#notice',text:'normal'}});
  let decision;
  if(recovery || fresh) {
    // Confirm emits the synthetic approval request only after Approve, the
    // pre-submit capture and the second guard, all in one observation window.
    // Cover both the original dispatch and its independent fresh-task control.
    cases[1].steps[0].observe.response.timeoutMs=4000;
    const permissions={},requested={};
    const runner=path.join(root,'sample.cjs');
    if(!existing){
      fs.writeFileSync(runner,'// Substitute page and observer');
      fs.writeFileSync(path.join(root,'ui-test.project.yaml'),'sample');
    }
    cases[0].steps.push({...cases[0].steps[1],step_id:'A13',expect:{selector:'#state',text:'sent'}});
    if(variant==='reconcile-tail') cases.push({...cases[1],id:'C',packet_id:'P-C',
      steps:[{...cases[0].steps[1],step_id:'C01',expect:{selector:'#state',text:'sent'}}]});
    for(const item of cases) for(const s of item.steps) {
      const effect=({A09:'create',B02:'approve',A12:'send'})[s.step_id]??'read';
      permissions[s.step_id]=s.permission={project:'sample',entry:item.target_url,environment:'test',
        role:'editor',module:'notices',account:'owner',object:'set:["T-02","T-03"]',recipients:'team',effect,count:1,
        provider:'local',model:'fixture',fallback:'spare',proxy:'direct',destination:'fixture',
        cost:'zero',viewport:'sample',data:'test',recovery:'switch',delivery:'local'};
      s.business_object=id;
      requested[s.step_id]={...s.permission,business_object:id};
    }
    const consent={task_id:fresh?'new-task':'original',instruction:{source:'user',ref:fresh?'second':'first',mode:'explore',
      text:fresh?'Run a new complete exploration on T-03.':'Approve these combinations for T-02 and T-03. Run T-02 now.',
      decisions:fresh?{}:permissions,requested}};
    const input={cases,consent,outputRoot:root,runId};
    decision=require('../scripts/first_consent.cjs').checkConsent(input);
    decision.attempt=require('../scripts/attempt_binding.cjs').stageAttempt({
      ...input,decision,runner,actor:'midscene-substitute'});
    assert.equal(decision.counts.business,0);
  }
  if (variant==='capture') cases[1].steps[0].evidence_required='original-page';
  const plan=linkedPlan(cases,runId,shared);
  const rows=cases.map(c=>({case_id:c.id,branch_id:c.id,attempt_ref:c.attempt??'1',run_id:runId,steps:[],planned_steps:c.steps}));
  const values={'#signed':'owner','#id':id,'#body':'Hello','#who':'team','#state':'draft',
    '#perm':'Create','#rec0':'none','#rec1':'none','#rec2':'none','#reason':''};
  let origin=1, url=cases[0].target_url;
  const logs=[],clicks=[],controller=new AbortController();
  const {png,dimensions,reviewPage}=require("../../explore-chrome/tests/page_sample.cjs");
  const page=new (require('node:events').EventEmitter)();
  Object.assign(page,{url:()=>url, mainFrame:()=>page, context:()=>({}),frames:()=>[],isClosed:()=>false,
    evaluate:async(fn,arg)=>String(fn).includes('document.scrollingElement')?{...dimensions,origin}:arg?Object.fromEntries(Object.entries(arg).map(([k,v])=>[k,values[v]])):{url,timeOrigin:origin},
    locator:selector=>({count:async()=>1,isVisible:async()=>true,isEnabled:async()=>true,
      and(){return this;},innerText:async()=>values[selector],inputValue:async()=>values[selector]}),
    getByRole:()=>page.locator(),screenshot:async()=>png});
  class Agent{
    async aiTap(name){
      clicks.push(name);
      if(name==='Approve')return;
      const i=logs.length;
      const req={url:()=>url+'submit/'+i,method:()=>'POST',frame:()=>page,redirectedFrom:()=>null,postData:()=>JSON.stringify({id})};
      page.emit('request',req);
      logs.push(i);
      Object.assign(values,{'#state':['pending','approved','sent'][i],'#perm':['Approve','Send','done'][i],['#rec'+i]:id});
      if(recovery && i===2){
        page.emit('requestfailed',req);
        throw Error('connection lost after dispatch');
      }
      page.emit('response',{request:()=>req,status:()=>200,ok:()=>true,json:async()=>({id,accepted:true})});
      page.emit('requestfinished',req);
      if(i===1 && variant==='display') values['#notice']='error';
      else if(i===1 && !recovery && !fresh){controller.abort();if(variant==='lost')throw Error('lost');}
    }
  }
  const options={cases,plan,output,shared,page,decision,outputRoot:root,PlaywrightAgent:Agent,rows,checkpoint:()=>{},authorize:async()=>true,
    reviewPage:args=>variant==='capture' && args.image.step_id==='B02' && args.image.point==='pre_submit' ?
      {...args.image,object_ref:'wrong',readable:true,context:'another review'} : reviewPage(args)};
  const paused=await runPair({...options,signal:controller.signal});
  function receipt() {
    return {task_id:decision.task_id,runId,id,attempt:rows[0].attempt_ref,dispatch:decision.attempt.dispatch_ref,
      approval:rows[1].steps[0].claim,send:rows[0].steps.find(s=>s.step_id==='A12').claim};
  }
  if(recovery || fresh) {
    const approval=rows[1].steps[0];
    assert.deepEqual(logs,[0,1,2],JSON.stringify({variant,clicks,logs,approval:approval?.status,
      timing:approval?.timing,matches:approval?.interface_result?.matches,reason:approval?.interface_result?.reason}));
  }
  if(fresh) {
    assert.deepEqual(clicks,['Create','Approve','Confirm','Send']);
    assert.equal(rows[0].steps.at(-1).status,'passed');
    assert.equal(rows[1].steps[0].status,'passed');
    assert.equal(decision.decisions[0].sources.account,'first');
    return receipt();
  }
  if(recovery) {
    assert.equal(rows[0].steps.at(-1).status,'unknown');
    const {dispatch_ref}=decision.attempt;
    const before=structuredClone(rows);
    const consent={task_id:'original',instruction:{source:'user',ref:'after-disconnect',
      mode:'reconcile',text:'Read only, verify the original message and approval.',
      run_id:'run',dispatch_ref,object:'T-02',account:'owner',recipients:'team'}};
    const reenter=runId=>runExplorationStage({consent,outputRoot:root,runId,page,
      authorize:async request=>request.operation==='read' && request.object==='T-02'});
    if(variant.startsWith('reconcile-missing-')) {
      const task=path.dirname(decision.attempt.snapshot), project=path.dirname(task);
      for (const [folder,prefix] of [[task,'write-'],[project,'effect-']]) {
        if (variant.endsWith('task') && folder===project || variant.endsWith('project') && folder===task) continue;
        const file=fs.readdirSync(folder).find(name=>name.startsWith(prefix) &&
          JSON.parse(fs.readFileSync(path.join(folder,name))).step_id==='A12');
        fs.renameSync(path.join(folder,file),path.join(folder,'lost-'+file));
      }
      values['#state']='approved';
      values['#rec2']='none';
      let reads=0;
      page.evaluate=async()=>{reads++;throw Error('missing original');};
      await assert.rejects(reenter('incomplete'),/E_RECONCILE_CLAIM/);
      assert.equal(reads,0);
      assert.deepEqual(logs,[0,1,2]);
      return;
    }
    if(variant==='reconcile-unknown' || variant==='reconcile-tail') values['#rec2']='none';
    if(variant==='reconcile-rollback') values['#state']='pending';
    if(variant==='reconcile-audience') values['#who']='other';
    if(variant==='reconcile-object') values['#id']='T-03';
    if(variant==='reconcile-account') values['#signed']='other';
    if(variant==='reconcile-approval') values['#rec1']='none';
    if(variant==='reconcile-revoked') {
      const id=decision.decisions.find(d=>d.scope.effect==='send').project_ref;
      const revoked=await runExplorationStage({outputRoot:root,consent:{task_id:'original',instruction:{
        mode:'change',source:'user',ref:'owner-revocation',text:'Stop this send permission',id,action:'revoke'}}});
      assert.equal(revoked.status,'changed');
    }
    const result=await reenter('reopened');
    if(variant==='reconcile-revoked') {
      assert.ok(result.cases.every(c=>!c.actual && !c.effects[2].active));
      assert.ok(fs.readFileSync(decision.journal,'utf8').trim().split('\n').map(s=>JSON.parse(s))
        .some(r=>r.phase==='resume' && r.consent_event==='revoked' && r.change_ref==='owner-revocation'));
    }
    const ok=variant==='reconcile-sent';
    assert.equal(result.status,ok?'reconciled':'unknown');
    assert.equal(result.original.dispatch_ref,dispatch_ref);
    assert.deepEqual(result.cases.map(c=>c.case_id),['A','B']);
    for(const c of result.cases) {
      assert.equal(c.verified,ok);
      assert.deepEqual(c.effects.map(e=>e.remaining),[0,0,0]);
      assert.equal(c.effects[1].step_id,'B02');
      assert.equal(c.effects[1].dispatch_ref,dispatch_ref);
    }
    if(!ok) assert.match(result.not_executed.find(s=>s.step_id==='A13').reason,/未知/);
    if(variant==='reconcile-tail') {
      assert.deepEqual(result.not_executed.map(s=>s.step_id),['A13','C01']);
      // A terminal summary alone cannot substitute for the current stage's readback.
      const previous=fs.readFileSync(decision.journal);
      fs.appendFileSync(decision.journal,JSON.stringify({task_id:'original',run_id:runId,
        attempt_ref:dispatch_ref,outcomes:[{case_id:'C',status:'observed',steps:[{step_id:'C01',status:'passed'}]}]})+'\n');
      await assert.rejects(reenter('summary-only'),/E_RECONCILE_STEP/);
      fs.writeFileSync(decision.journal,previous); // Restore only the disposable fixture.
      await require('../scripts/page_actions.cjs').runPageSteps({page,shared,decision,steps:cases[2].steps,
        record:s=>assert.equal(s.status,'passed'),capture:async()=>{},stop:assert.fail});
      const terminal=await reenter('after-independent');
      assert.deepEqual(terminal.not_executed.map(s=>s.step_id),['A13']);
    }
    assert.deepEqual(rows,before);
    assert.deepEqual(clicks,['Create','Approve','Confirm','Send']);
    if(ok || variant==='reconcile-unknown') {
      const runner=path.join(root,'sample.cjs');
      const rejected=[];
      for (const change of ['run','model','account','p1','script']) {
        const retry=structuredClone(cases), requested={};
        for(const c of retry) for(const s of c.steps) {
          if(change==='model') s.permission.model='spare';
          if(change==='account') s.permission.account='reviewer';
          requested[s.step_id]={...s.permission,business_object:s.business_object};
        }
        const prior=decision.attempt;
        const input={outputRoot:root,cases:retry,runId:'recheck-'+change,
          consent:{task_id:decision.task_id,instruction:{source:'user',ref:'first',text:'Original sample only',
            mode:'explore',requested,decisions:requested}}};
        if(change==='script') {
          fs.writeFileSync(runner,'// Rechecked substitute runner');
          fs.copyFileSync(runner,path.join(root,'copy.cjs'));
          input.consent.repair_review={ref:'technical',previous_ref:prior.dispatch_ref,
            reason:'read-only technical comparison',executor:'midscene',copies:{'sample.cjs':'copy.cjs'}};
        }
        const check=require('../scripts/first_consent.cjs').checkConsent(input);
        assert.ok(check.allowed);
        assert.throws(()=>require('../scripts/attempt_binding.cjs').stageAttempt({
          ...input,decision:check,runner,actor:'midscene-substitute',p1Review:change==='p1'?'review':undefined
        }),/E_ATTEMPT_WRITE_RESERVED/);
        rejected.push(change);
      }
      const inspection=await runExplorationStage({outputRoot:root,consent:{instruction:{
        source:'user',ref:'review',text:'View project decisions only',mode:'inspect'}}});
      assert.equal(inspection.status,'inspection');
      const after=await reenter('after-review');
      assert.equal(after.status,result.status);
      assert.deepEqual(after.cases.map(c=>c.effects),result.cases.map(c=>c.effects));
      assert.deepEqual(logs,[0,1,2]);
      assert.deepEqual(clicks,['Create','Approve','Confirm','Send']);
      console.log(JSON.stringify({variant,rejected,review:after.status,clicks}));
    }
    if(ok) {
      const first=receipt(), second=await execute(t,'fresh',root);
      for(const k of Object.keys(first)){
        assert.ok(first[k] && second[k],k);
        assert.notEqual(first[k],second[k],k);
      }
      console.log(JSON.stringify({first,second,counts:decision.counts}));
    }
    console.log(JSON.stringify({variant,clicks,logs,result}));
    return;
  }
  if(variant==='display') {
    assert.deepEqual(logs,[0,1,2]);
    assert.equal(rows[1].steps[0].status,'failed');
    assert.equal(rows[1].steps[0].readback.actual,'error');
    assert.equal(rows[1].steps[0].continuation.effect,'accepted');
    assert.deepEqual(paused.trace.returned.remaining,['A12']);
    assert.equal(rows[0].steps.at(-1).write_result.delivered,'unknown');
    return;
  }
  if (variant==='capture') {
    assert.deepEqual(clicks,['Create','Approve']);
    assert.deepEqual(logs,[0]);
    const [review]=rows[1].steps;
    assert.equal(review.dispatch_count,1);
    assert.match(review.capture_pause,/提交前/);
    assert.equal(review.images.find(i=>i.point==='pre_submit').onsite.decision,'pause');
    assert.equal(rows[0].stopped_before,'A10');
    return;
  }
  assert.equal(paused.paused,true,JSON.stringify(rows));
  assert.deepEqual(clicks,['Create','Approve','Confirm']);
  if(variant==='other')values['#id']='T-01';
  if(variant==='rollback')values['#state']='pending';
  if(variant==='audience')values['#who']='other team';
  if(variant==='identity')values['#signed']='reviewer';
  if(variant==='revoked')options.authorize=async()=>false;
  if(variant==='permission')values['#perm']='denied';
  if(variant==='changed-url')url+='wrong';
  if(variant==='other-page') {
    await assert.rejects(runPair({...options,page:{...page},resume:true}),/RESUME/);
    assert.deepEqual(logs,[0,1]);
    return;
  }
  if(variant==='different-plan') {
    const changed=structuredClone(plan);
    changed.cases[0].attempt_ref='2';
    await assert.rejects(runPair({...options,plan:changed,resume:true}),/RESUME/);
    assert.deepEqual(logs,[0,1]);
    return;
  }
  if(variant==='missing-record')values['#rec1']='none';
  if(variant==='reload')origin++;
  const final=await runPair({...options,resume:true});
  const ok=['normal','reload'].includes(variant);
  assert.deepEqual(logs,ok?[0,1,2]:[0,1]);
  assert.equal(final.trace.reconciliations[0].can_continue,ok);
  const approval=rows[1].steps[0];
  assert.equal(approval.dispatch_count,2);
  assert.deepEqual(approval.images.filter(i=>i.point==='pre_submit').map(i=>i.moment_ref),['pre_submit-1']);
  assert.equal(approval.images.filter(i=>i.point==='receipt').length,variant==='lost'?0:1);
  assert.deepEqual(final.trace.timeline.map(e=>e.step_id),ok?['A09','B02','A10','A12']:['A09','B02']);
  assert.equal(rows[1].steps.length,1);
  if(variant==='lost')assert.equal(rows[1].steps[0].status,'unknown');
  await assert.rejects(runPair({...options,resume:true}),/RESUME/);
  assert.equal(clicks.length,ok?4:3);
}
for(const variant of ['display','capture','normal','reload','lost','other','rollback','audience','identity',
  'revoked','permission','changed-url','missing-record','other-page','different-plan'])test('restore only the original attempt: '+variant,t=>execute(t,variant));

test('the two original plans keep seventeen slots, one return and one confirmation pair',()=>{
  const {linkedPlan}=require('../scripts/linked_stage.cjs');
  const cases=fixture(), [a,b]=cases;
  const read=step_id=>({step_id,action:'Read '+step_id,phase:'test',target:'Status',
    operation:'read',expect:{selector:'#state',visible:true}});
  const [create,resume,send]=a.steps;
  a.steps=[...['COMMON-01','COMMON-02','A01','A02','A03','A05','A06','A07','A08'].map(read),
    create,resume,read('A11'),send,read('A13')];
  b.steps[0].confirmation={selector:'#confirm',name:'Confirm',empty_input:'#reason'};
  b.steps=[read('B01'),...b.steps,read('B03')];
  const {cases:[caller,callee]}=linkedPlan(cases,'layout',shared);
  assert.equal(caller.steps.length,14);
  assert.equal(callee.steps.length,3);
  assert.deepEqual(callee.steps.map(s=>s.step_id),['B01','B02','B03']);
  assert.equal(caller.steps[10].step_id,caller.linked_call.resume_step);
  assert.equal(callee.steps.filter(s=>s.write_guard).length,1);
  assert.equal(caller.steps.some(s=>s.step_id==='A04'),false);
});

function approvedPair() {
  const cases=fixture();
  for (const item of cases) for (const s of item.steps) {
    s.permission={entry:item.target_url,environment:'test',account:'owner',object:'T-02',
      effect:({A09:'create',B02:'approve',A12:'send'})[s.step_id] || 'read',recipients:'team',count:1};
  }
  return cases;
}

test('authorized subject, account, recipients and business effect bind the entire linked plan',()=>{
  const {linkedPlan}=require('../scripts/linked_stage.cjs');
  linkedPlan(approvedPair(),'run',shared);
  for (const change of [
    {recipients:'other'},{object:'T-01'},{account:'another'},
    {effect:'create'},{entry:'https://other.invalid/'},{count:2},{recipients:undefined}
  ]) {
    const cases=approvedPair();
    Object.assign(cases[0].steps[2].permission,change);
    assert.throws(()=>linkedPlan(cases,'run',shared),/E_MIDSCENE_/,JSON.stringify(change));
  }
});

test('automatic saving on input or blur cannot precede the approved write guard',()=>{
  const {linkedPlan}=require('../scripts/linked_stage.cjs');
  for (const operation of ['aiInput','aiTap']) {
    const cases=approvedPair();
    cases[0].steps.unshift({operation,step_id:'draft',phase:'test',
      action:'Set draft',target:'draft',value:'content',autosave:true,
      permission:{...cases[0].steps[0].permission,effect:'read'},expect:{selector:'#note',visible:true}});
    assert.throws(()=>linkedPlan(cases,'run',shared),/E_MIDSCENE_/);
  }
});

for (const side of ['task','project','both'])
  test('missing send reservation must stop before read: '+side,t=>execute(t,'reconcile-missing-'+side));

for (const kind of ['sent','unknown','tail','rollback','audience','object','account','approval','revoked'])
  test('read-only reentry after send: '+kind,t=>execute(t,'reconcile-'+kind));


test('a missing navigation tool cannot be counted as a dispatch',async()=>{
  const entry='https://sample.invalid/';
  const s={step_id:'open',action:'Open',operation:'goto',phase:'preparation',target:entry,
    expect:{selector:'#title',text:'Ready'}};
  const seen=[];
  await require('../scripts/page_actions.cjs').runPageSteps({page:{url:()=>entry},steps:[s],
    record:step=>seen.push(step),capture:async()=>{},stop:()=>{}});
  assert.equal(seen[0].status,'blocked');
  assert.equal(seen[0].action_actor,'none');
  assert.equal(seen[0].action_receipt_ref,undefined);
  assert.equal(seen[0].dispatch_count,undefined);
});


test('only a failed local precondition permits independent continuation, not a lost host',async()=>{
  const {runPageSteps}=require('../scripts/page_actions.cjs');
  const step={step_id:'send',action:'Send',operation:'aiTap',phase:'test',target:'Send',
    observe:{visible:{selector:'#state',before_text:'idle',text:'done'}}};
  for (const kind of ['ambiguous','missing','hidden','mismatch','host']) {
    const stops=[],steps=[],calls=[];
    const page={locator:()=>({
      count:()=>{if(kind==='host') throw Error('Host bridge disconnected');return kind==='ambiguous'?2:kind==='missing'?0:1;},
      isVisible:()=>kind!=='hidden',innerText:()=> 'busy'
    })};
    class Agent {async aiTap(){calls.push('tap');}}
    await runPageSteps({page,PlaywrightAgent:Agent,steps:[step],record:s=>steps.push(s),
      capture:async()=>({point:'blocked',...(kind==='host' && {onsite:{decision:'pause'}})}),
      stop:(reason,next,scene,caseStop)=>stops.push(caseStop)});
    assert.deepEqual(calls,[]);
    assert.equal(steps[0].dispatch_count,undefined);
    assert.deepEqual(stops,[kind!=='host'],kind);
    assert.match(steps[0].reason,kind==='host'?/unclassified failure/:/E_CHROME_PRECONDITION/);
  }
});

test('a failed ordinary POC navigation cannot become a later source, even on the same project',async()=>{
  const {runPageSteps}=require('../scripts/page_actions.cjs');
  const {pocBoundary}=require('../../ui-test/scripts/poc_boundary.cjs');
  const entry='https://sample.invalid/allowed';
  const scope={source:'confirmed-test-data',product:'sample',project_group:'fixture',system:'notice',environment:'test'};
  for (const outcome of ['timeout','redirect','allowed']) {
    let url='https://sample.invalid/original';
    const calls=[],rows=[];
    const page={url:()=>url,frames:()=>[{evaluate:async()=>{calls.push(url);return [];}}],
      goto:async to=>{url=outcome==='allowed'?to:to+'-other';if(outcome==='timeout') throw Error('timeout');},
      locator:()=>({count:()=>1,isVisible:()=>true})};
    const poc=pocBoundary({currentPoc:()=>({poc:scope,surface:'business'}),credentialFree:()=>true},page,scope);
    const step={step_id:'open',action:'Open',operation:'goto',phase:'preparation',target:entry,
      permission:{entry},expect:{selector:'#title',visible:true}};
    const decision={decisions:[{step_id:'open',allowed:true,scope:{entry}}]};
    await runPageSteps({page,poc,decision,steps:[step],record:s=>rows.push(s),capture:async()=>{},stop:()=>{}});
    assert.equal(rows[0].dispatch_count,1);
    if (outcome==='allowed') {
      assert.equal(rows[0].status,'passed');
      await poc.inspect();
      assert.ok(calls.includes(entry));
    } else {
      await assert.rejects(poc.inspect(),/E_INTERACTIVE_POC_/);
      assert.ok(calls.every(url=>url.endsWith('/original')));
      assert.equal(rows[0].status,'blocked');
    }
  }
});

for (const mode of ['revoked','timeout','approved','withdraw-after-read','withdraw-before-retry','withdraw-before-mark']) test('protected same-document navigation: '+mode,async t=>{
  const {runPageSteps}=require('../scripts/page_actions.cjs');
  const {EventEmitter}=require('node:events');
  const page=new EventEmitter(),watchers=new Set(),listeners=new Set(),queries=[];
  const entry='https://sample.invalid/#detail',scope={entry,effect:'read'};
  const grant={step_id:'open',scope,allowed:true};
  let url='https://sample.invalid/#list',text='list',row,disposed=0,lateIdentity=0;
  let lateReads=0,lateHandleCalls=0;
  const notice={get innerText(){return text;},checkVisibility:()=>true,closest:()=>null,
    getClientRects:()=>[{}],getAttribute:key=>key==='role'?'status':null};
  global.document={
    querySelectorAll(selector){
      if(url===entry && text!=='confirmed') queries.push(selector);
      return selector.includes('role="status"') || selector==='#result'?[notice]:[];
    },
    addEventListener:name=>listeners.add(name),removeEventListener:name=>listeners.delete(name)
  };
  global.MutationObserver=class {
    constructor(callback){this.callback=callback;}
    observe(){watchers.add(this.callback);}
    disconnect(){watchers.delete(this.callback);}
  };
  t.after(()=>{delete global.document;delete global.MutationObserver;});
  Object.assign(page,{url:()=>url,evaluate:async()=>{
    if (!grant.allowed) lateIdentity++;
    return {url,timeOrigin:7};
  },
    async evaluateHandle(fn,arg){
      const observer=fn(arg);
      return {evaluate:async(f,param)=>{
        // Cleanup may disconnect the original listener. No new wait, mark
        // or DOM scan is authorized after this grant has been withdrawn.
        if (!grant.allowed && param?.finalScan!==false) lateHandleCalls++;
        const result=f(observer,param);
        if (mode==='withdraw-before-mark' && result?.baseline) {
          Object.assign(grant,{allowed:false,revoked_by:'user'});
        }
        return result;
      },dispose:async()=>{disposed++;}};
    },
    locator:()=>({count:()=>1,isVisible:()=>true,innerText:()=>{
      if (!grant.allowed) lateReads++;
      const value=text;
      if(mode.startsWith('withdraw-')) {
        Object.assign(grant,{allowed:false,revoked_by:'user'});
        text='withdrawn';
        queueMicrotask(()=>{for(const callback of watchers) callback();});
      }
      return value;
    }}),
    async goto(to){
      url=to;text='transient';
      await Promise.resolve();
      for(const callback of watchers) callback();
      if(mode==='timeout') throw Error('navigation timeout');
      if(mode==='revoked') Object.assign(grant,{allowed:false,revoked_by:'user'});
      if(mode==='approved'||mode==='withdraw-after-read'||mode==='withdraw-before-retry') text='confirmed';
    }
  });
  const step={step_id:'open',phase:'preparation',operation:'goto',target:entry,permission:scope,
    observe:{visible:{selector:'#result',text:mode==='withdraw-before-retry'?'published':'confirmed',timeoutMs:200}}};
  await runPageSteps({page,decision:{decisions:[grant]},steps:[step],capture:()=>{},record:s=>row=s,stop:()=>{}});
  const feedback=row.feedback;
  assert.equal(lateReads,0,'revoked visible read');
  assert.equal(lateHandleCalls,0,'new feedback call after withdrawal');
  if(mode==='withdraw-before-mark'){
    assert.equal(feedback.actions.length,0,'revoked mark');
    assert.equal(row.dispatched,undefined);
    assert.equal(row.status,'blocked');
    assert.equal(lateIdentity,0);
    assert.equal(disposed,1);
    assert.equal(watchers.size+listeners.size+page.eventNames().length,0);
    return;
  }
  assert.equal(row.dispatched,true);
  assert.equal(row.dispatch_outcome,mode==='timeout'?'unconfirmed':'returned');
  assert.equal(feedback.baseline[0].text,'list');
  assert.equal(feedback.actions[0].tool,'goto');
  assert.equal(queries.length,0,'unverified DOM access');
  assert.equal(lateIdentity,0,'late identity read');
  assert.ok(feedback.coverage.gap);
  assert.equal(disposed,1);
  assert.equal(watchers.size+listeners.size+page.eventNames().length,0);
  if(mode==='approved'){
    assert.equal(row.status,'passed');
    assert.deepEqual(feedback.events.map(e=>e.text),['confirmed']);
    assert.equal(feedback.status_target.selector,'#result');
  } else {
    assert.equal(row.status,'blocked');
    assert.equal(row.navigation_unverified,true);
    assert.match(row.reason,mode==='timeout'?/timeout/:/E_CONSENT_REVOKED/);
    assert.deepEqual(feedback.events.map(e=>e.text),mode==='withdraw-after-read'||mode==='withdraw-before-retry'?['confirmed']:[]);
    assert.equal(feedback.status_target,undefined);
  }
});

test('a revoked monitored read cannot start evidence capture through a stage wrapper',async t=>{
  const {runPageSteps}=require('../scripts/page_actions.cjs');
  const {caseCapture}=require('../scripts/stage_capture.cjs');
  const output=fs.mkdtempSync(path.join(require('node:os').tmpdir(),'revoked-read-'));
  t.after(()=>fs.rmSync(output,{recursive:true,force:true}));
  const scope={entry:'https://sample.invalid/',effect:'read'};
  const grant={step_id:'check',allowed:true,scope};
  const step={step_id:'check',phase:'test',operation:'read',action:'Check',target:'notice',
    permission:scope,expect:{selector:'#notice',text:'confirmed'}};
  let probes=0,result;
  const page={isClosed:()=>{probes++;return false;},locator:()=>({
    count:()=>1,isVisible:()=>true,innerText:()=>{
      Object.assign(grant,{allowed:false,revoked_by:'user'});
      return 'confirmed';
    }
  })};
  const row={run_id:'isolated',attempt_ref:'read',case_id:'notice',branch_id:'example',steps:[]};
  const capture=caseCapture(row,output);
  await runPageSteps({page,steps:[step],decision:{decisions:[grant]},record:s=>result=s,stop:()=>{},
    capture:(target,item,moment)=>capture(target,item,moment)});
  assert.equal(result.status,'blocked');
  assert.match(result.reason,/E_CONSENT_REVOKED/);
  assert.equal(result.readback.actual,'confirmed');
  assert.equal(probes,0,'no page access for a revoked capture');
  assert.match(row.steps[0].images[0].missing_reason,/许可/);
});
