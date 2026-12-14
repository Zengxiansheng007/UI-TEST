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

const shared=path.resolve(__dirname,'../../explore-chrome/scripts');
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
async function execute(t,variant){
  const root=fs.mkdtempSync(path.join(require('node:os').tmpdir(),'linked-'));
  t.after(()=>fs.rmSync(root,{recursive:true,force:true}));
  const output=path.join(root,'run');
  fs.mkdirSync(output);
  const cases=fixture();
  cases[1].steps[0].confirmation={selector:'#confirm',name:'Confirm',empty_input:'#reason'};
  const {linkedPlan,runPair}=require('../scripts/linked_stage.cjs');
  if(variant==='display') Object.assign(cases[1].steps[0],{display_only:true,expect:{selector:'#notice',text:'normal'}});
  const plan=linkedPlan(cases,'run',shared);
  const rows=cases.map(c=>({case_id:c.id,branch_id:c.id,attempt_ref:'1',run_id:'run',steps:[],planned_steps:c.steps}));
  const values={'#signed':'owner','#id':'T-02','#body':'Hello','#who':'team','#state':'draft',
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
      const req={url:()=>url+'submit/'+i,method:()=>'POST',frame:()=>page,redirectedFrom:()=>null,postData:()=>'{"id":"T-02"}'};
      page.emit('request',req);
      logs.push(i);
      Object.assign(values,{'#state':['pending','approved','sent'][i],'#perm':['Approve','Send','done'][i],['#rec'+i]:'T-02'});
      page.emit('response',{request:()=>req,status:()=>200,ok:()=>true,json:async()=>({id:'T-02',accepted:true})});
      page.emit('requestfinished',req);
      if(i===1 && variant==='display') values['#notice']='error';
      else if(i===1){controller.abort();if(variant==='lost')throw Error('lost');}
    }
  }
  const options={cases,plan,output,shared,page,PlaywrightAgent:Agent,rows,checkpoint:()=>{},authorize:async()=>true,
    reviewPage:args=>variant==='capture' && args.image.step_id==='B02' && args.image.point==='pre_submit' ?
      {...args.image,object_ref:'wrong',readable:true,context:'another review'} : reviewPage(args)};
  const paused=await runPair({...options,signal:controller.signal});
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
