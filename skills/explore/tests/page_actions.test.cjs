const test = require('node:test');
const assert = require('node:assert/strict');
const { runPageSteps, validateSteps } = require('../scripts/page_actions.cjs');

test('one SDK tap changes the bound page, and the independent read reports the action owner', async () => {
  let opened = false, bound, taps = 0;
  const page = { locator: () => ({count: async()=>1, isVisible: async()=>opened}) };
  class Agent { constructor(p) { bound = p; } async aiTap(target) { assert.equal(target,'Open form'); opened=true; taps++; } }
  const steps = [{step_id:'open', action:'Open business form', operation:'aiTap', phase:'test', target:'Open form',expect:{selector:'#form',visible:true}}];
  const recorded=[];
  validateSteps(steps);
  await runPageSteps({page,PlaywrightAgent:Agent,steps,record:s=>recorded.push(s),capture:async()=>{}, stop:assert.fail});
  assert.equal(bound,page); assert.equal(taps,1);
  assert.equal(recorded[0].action_actor,'midscene-substitute');
  assert.equal(recorded[0].verification_actor,'playwright');
  assert.equal(recorded[0].status,'passed');
});
const fs = require('node:fs'), os = require('node:os'), path = require('node:path');
const {runExplorationStage} = require('../scripts/exploration_stage.cjs');
test('the normal stage separates script preparation, model observation and tested menu action in the report', async t => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(),'roles-'));
  t.after(()=>fs.rmSync(root,{recursive:true,force:true}));
  let open = false, clicked = 0, agentCalls = 0;
  const {dimensions,png,reviewPage}=require('../../explore-chrome/tests/page_sample.cjs');
  const page = {context:()=>({}),frames:()=>[],screenshot:async()=>png,
    mainFrame:()=>({evaluate:async()=>dimensions}),
    locator:sel=>({count:async()=>1, click:async()=>{clicked++;},isVisible:async()=>sel==='#start' || open})};
  class Agent { async aiQuery(){return 'Menu';} async aiTap(){agentCalls++; open = true;} }
  const steps = [
    {step_id:'prep',action:'Restore saved section',phase:'preparation',operation:'click',target:'#start',expect:{selector:'#start',visible:true}},
    {step_id:'read',action:'Read menu label',phase:'control',operation:'aiQuery',target:'Read label',expect:{selector:'#start',visible:true}},
    {step_id:'menu',action:'Expand tested menu',phase:'test',operation:'aiTap',target:'Menu',expect:{selector:'#form',visible:true}},
    {step_id:'bad',action:'Verify wrong state',phase:'test',operation:'aiTap',target:'Menu',expect:{selector:'#form',visible:false}},
    {step_id:'later',action:'Dependent tap',phase:'test',operation:'aiTap',target:'Never',expect:{selector:'#form',visible:true}}];
  const d = await runExplorationStage({page, PlaywrightAgent:Agent, outputRoot:root,runId:'roles',reviewPage,cases:[{id:'menu',usesStagePage:true,steps}]});
  const [c] = JSON.parse(fs.readFileSync(d.observations)).cases;
  assert.equal(c.stopped_before,'later'); assert.equal(clicked,1); assert.equal(agentCalls,2);
  assert.deepEqual(c.steps.map(x=>[x.phase,x.action_actor,x.status]),[['preparation','playwright','passed'],['control','none','passed'],['test','midscene-substitute','passed'],['test','midscene-substitute','failed']]);
  assert.equal(c.steps[1].observation_actor,'midscene-substitute'); assert.equal(c.steps[3].images[0].point,'failure');
  const html=fs.readFileSync(d.report_html,'utf8');
  for (const s of ['动作执行方','前置准备','模型观察','未执行']) assert.ok(html.includes(s),s);
});
test('rejects using scripted navigation as a tested action before effects',()=>{
  assert.throws(()=>validateSteps([{step_id:'menu',action:'Test navigation',operation:'goto',phase:'test',target:'https://example.org',expect:{selector:'#form',visible:true}}]));
});

test('unconfirmed takeover stops on its second capture',async()=>{
  let after=false; const scenes=[]; let stopped;
  const handle={isVisible:async()=>true,dispose:async()=>{},evaluate:async(_,p)=>{
    if(p.activate){after=true;throw Error('detached');} return {closed:true,label:p.target,panel:'panel'};}};
  const page={locator:()=>({count:async()=>1,isVisible:async()=>false,elementHandle:async()=>handle})};
  class Agent{async aiTap(){throw Error('target not found');}}
  const s={step_id:'open',action:'Open',phase:'test',operation:'aiTap',target:'Open',expect:{selector:'#panel',visible:true},
    takeover:{step_id:'open',permitted:true,risk:'low',kind:'expand_control',selector:'#button',no_effect:{selector:'#panel',visible:false}}};
  await runPageSteps({steps:[s],page,PlaywrightAgent:Agent,record:()=>{},capture:async(p,s,m)=>{
    const receipt={after,point:m.point,observation:m.observation};scenes.push(receipt);return receipt;},stop:(r,n,img)=>stopped=img});
  assert.deepEqual(scenes.map(i=>i.after),[false,true]);assert.equal(stopped,scenes[1]);assert.match(stopped.observation,/unconfirmed/);
});
test('SDK failure categories preserve useful context without raw prompts or headers',async()=>{
  for(const [msg,expected] of [['strict mode violation: multiple elements','ambiguous'],['element not found','missing'],['timed out','timeout'],['service failure','unclassified']]){
    class Agent{async aiTap(){throw Object.assign(Error(msg+' prompt=DO_NOT_ECHO Authorization: Bearer <fixture-secret>'),{name:'SENSITIVE_NAME'});}}
    let got;await runPageSteps({steps:[{step_id:'open',action:'Open',phase:'test',operation:'aiTap',target:'Open',expect:{selector:'#panel',visible:true}}],
      page:{},PlaywrightAgent:Agent,record:s=>got=s,capture:async()=>{},stop:()=>{}});
    assert.match(got.reason,new RegExp(expected));assert.match(got.reason,/aiTap/);assert.doesNotMatch(JSON.stringify(got),/SENSITIVE_NAME|DO_NOT_ECHO|fixture-secret|Authorization/);
  }
});

test('versioned original result checks do not need a selector or Playwright assertion',()=>{
  const step={step_id:'list',action:'查看首行',phase:'test',target:'列表首行',operation:'read',
    result_checks:[{id:'name',target:'标题',area:'列表首行',expected:'测试甲'}]};
  const page=require('../scripts/page_actions.cjs');
  assert.doesNotThrow(()=>page.validateSteps([step],{version:'1.3',steps:[step]}));
  assert.throws(()=>page.validateSteps([step]),/Missing deterministic/);
  assert.throws(()=>page.validateSteps([{...step,operation:'aiTap',action:'二次筛选'}],
    {version:'1.3',steps:[step]}),/ORIGINAL/);
});
