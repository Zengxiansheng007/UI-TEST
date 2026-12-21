'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),os=require('node:os');
const {EventEmitter}=require('node:events');
const {runExplorationStage}=require('../scripts/exploration_stage.cjs');

test('one monitored disclosure keeps both actors and grades errors during takeover',async t=>{
  const outputRoot=fs.mkdtempSync(path.join(os.tmpdir(),'disclosure-'));
  t.after(()=>fs.rmSync(outputRoot,{recursive:true,force:true}));
  const modes=['strict','optional','clean','gap'];
  const calls=[];
  let expanded=false,active,clock=0,index=0;
  const page=new EventEmitter();
  const control={
    isVisible:async()=>true,
    dispose:async()=>{index++;expanded=false;},
    evaluate:async(fn,p)=>{
      if(expanded) return null;
      if(p.activate){
        calls.push(['expand',!!active,page.listenerCount('pageerror')]);
        expanded=true;
        if(['strict','optional'].includes(modes[index])) {
          active?.push({node:1,visible:true,at_ms:++clock,text:'Panel failed',change:'added',channel:0,source:null});
          page.emit('pageerror',Error('Panel error'));
        }
      }
      return {closed:true,label:p.target,panel:'panel'};
    }
  };
  Object.assign(page,{
    context:()=>({}),mainFrame:()=>page,frames:()=>[page],evaluate:async()=>({url:'https://sample.invalid/',timeOrigin:123}),
    locator:sel=>({count:async()=>1,isVisible:async()=>sel==='#button'||expanded,elementHandle:async()=>control}),
    evaluateHandle:async()=>{
      if(modes[index]==='gap') throw Error('observer unavailable');
      let release;
      const pending=new Promise(r=>release=r);
      const local=[];
      active=local;
      const api={started_ms:++clock,baseline:[],mark:()=>++clock,read:()=>pending,
        stop:()=>{active=null;release({closed:true,events:local});return {ended_ms:++clock,limits:[]}}};
      return {evaluate:async(fn,arg)=>fn(api,arg),dispose:async()=>{}};
    }
  });
  class Adapter {
    async aiTap(){
      calls.push(['adapter',!!active,page.listenerCount('pageerror')]);
      if (modes[index]!=='optional') throw Error('target not found');
    }
  }
  const step={step_id:'open',action:'Open details',operation:'aiTap',phase:'test',target:'Details',
    expect:{selector:'#panel',visible:true},feedback:{channels:[{kind:'toast',selector:'.toast',severity:'error'}]},
    takeover:{step_id:'open',permitted:true,kind:'expand_control',risk:'low',selector:'#button',
      no_effect:{selector:'#panel',visible:false}}};
  const cases=modes.map(id=>({id,usesStagePage:true,steps:[{...step,
    expected_result:id==='optional'?'面板已展开':'面板已展开，全程无报错'}]}));
  const delivery=await runExplorationStage({outputRoot,runId:'replace',page,PlaywrightAgent:Adapter,cases});
  const result=JSON.parse(fs.readFileSync(delivery.observations));
  assert.deepEqual(result.summary,{completed:4,passed:1,total:4});
  assert.deepEqual(result.cases.map(c=>c.final_passed),[false,false,true,false]);
  assert.equal(calls.length,8);
  const html=fs.readFileSync(delivery.report_html,'utf8');
  for(const [i,c] of result.cases.entries()){
    assert.equal(c.steps.length,1);
    const [s]=c.steps;
    assert.equal(s.status,'passed');
    assert.equal(s.action_actor,'playwright');
    assert.equal(s.dispatch_count,2);
    assert.equal(s.first_attempt.action_actor,'midscene-substitute');
    assert.equal(s.reason,undefined);
    assert.equal(s.first_attempt.readback.actual,false);
    assert.equal(s.first_attempt.readback.binding.page_ref,s.readback.binding.page_ref);
    assert.equal(s.takeover.readback.actual,true);
    assert.equal(s.readback.binding.timeOrigin,123);
    assert.equal(s.images.length,2);
    assert.notEqual(s.first_attempt.action_receipt_ref,s.takeover.action_receipt_ref);
    for(const a of [s.first_attempt,s.takeover]) assert.ok(html.includes(a.action_receipt_ref));
    assert.deepEqual(calls[2*i+1],['expand',i!==3,1]);
    if(i===3) {
      assert.equal(s.monitoring.feedback.status,'missing');
      assert.equal(s.monitoring.verdict,'insufficient');
      continue;
    }
    assert.deepEqual(s.feedback.actions.map(a=>a.tool),['aiTap','expand_control']);
    if(i<2){
      assert.ok(s.findings.some(f=>f.status===(i?'pending':'failed')&&f.impact.includes('Panel failed')&&f.action_index===1));
      assert.ok(s.findings.some(f=>f.status==='pending'&&f.source==='页面脚本'));
    } else {
      assert.equal(s.monitoring.feedback.status,'clear');
      assert.equal(s.monitoring.technical.status,'clear');
    }
  }
  assert.deepEqual(page.eventNames(),[]);
});
