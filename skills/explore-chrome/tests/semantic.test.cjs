'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const {runChromeCase}=require('../scripts/chrome_step.cjs');
const binding={url:'http://127.0.0.1:8080/',timeOrigin:100,pageId:7,targetId:'page7'};
const step={step_id:'query',action:'click',intent:'Filter by current site',expected_result:'Site B',
  risk_level:'r0-read-only',verify:{native:true},target:{strategy:'semantic',area:'Filter',role:'button',name:'Search'},
  result_checks:[{id:'site',area:'Result',target:'Site',expected:'B'}]};
const snapshot=(uid,value)=>`uid=0_0 RootWebArea "Local"
  uid=0_1 region "History"
    uid=0_2 button "Search"
  uid=0_3 region "Filter"
    uid=${uid} button "Search"
  uid=0_4 region "Result"
    uid=0_5 textbox "Site" value="${value}"`;
function fixture(t,overrides={}) {
  const project=fs.mkdtempSync(path.join(require('node:os').tmpdir(),'semantic-'));
  t.after(()=>fs.rmSync(project,{recursive:true,force:true}));
  const output=path.join(project,'run');
  fs.mkdirSync(output);
  const plan={run_id:'run',approval_ref:'local',case_id:'filter',branch_id:'main',attempt_ref:'A1',
    target_url:binding.url,steps:[step],...overrides};
  const raw=JSON.stringify(plan);
  const plan_sha256=require('node:crypto').createHash('sha256').update(raw).digest('hex');
  fs.writeFileSync(path.join(output,'chrome-plan.json'),raw);
  fs.writeFileSync(path.join(output,'.chrome-plan-approval.json'),JSON.stringify({run_id:'run',approval_ref:'local',plan_sha256}));
  const actions=[],views=[snapshot('1_1','A'),snapshot('2_1','A'),snapshot('3_1','B')];
  let n=0;
  const options={project,output,plan_sha256,bound:{binding,async assertCurrent(){},
      async capturePage(output,entry){Object.assign(entry,{path:"controlled.png",capture_id:"stub-"+entry.step_id});}},
    tools:['take_snapshot','click','fill','evaluate_script'],host:{source:'chrome-devtools-mcp',version:'controlled'},
    async call(tool,args) {
      assert.equal(args.pageId,7);
      if(tool==='evaluate_script') return {ref:'hit',text:JSON.stringify({...binding,clear:true})};
      const ref='receipt-'+(++n);
      if(tool==='take_snapshot') return {ref,text:views.shift()};
      actions.push([tool,args]);
      return {ref};
    }};
  return {options,actions,views,plan,run:()=>runChromeCase(options)};
}
test('the approved case resolves the current field and records an independent fresh value without secondary checks',async t=>{
  const f=fixture(t);
  const {steps:[row]}=await f.run();
  assert.equal(row.status,'passed',JSON.stringify(row));
  assert.deepEqual(f.actions,[['click',{pageId:7,uid:'2_1'}]]);
  const [result]=row.readback.results;
  assert.equal(result.actual,'B');
  assert.equal(result.assertion.execution_ref,'receipt-4');
  assert.equal(result.verification_actor,'codex');
  const [fact]=JSON.parse(fs.readFileSync(path.join(f.options.project,result.evidence.file)));
  assert.equal(fact.value,'B');
  assert.equal(fact.label,'Site');
  assert.equal(fact.attempt_id,'A1');
  assert.equal(fact.assertion.passed,true);
});

test('interactive verification binds the latest action, checks current authority and refuses reuse',async t=>{
  const f=fixture(t), events=[];
  const {createInteractiveActor}=require('../scripts/interactive.cjs');
  const actor=createInteractiveActor({...f.options,pageId:7,runId:'run',
    page:{evaluate:async()=>({url:binding.url,timeOrigin:100}),isClosed:()=>false},
    chooseTarget:({snapshot})=>({uid:snapshot.text.match(/uid=(\d_1) button/)[1],basis:'Filter button'}),
    beforeDispatch:async()=>true,beforeVerify:async()=>{events.push('verify');return true;},
    call:async(name,args)=>name==='evaluate_script' && !args.args?
      {ref:'doc',text:JSON.stringify({url:binding.url,timeOrigin:100})}:f.options.call(name,args)});
  await actor.ready();
  const action=await actor.act({id:'child1',kind:'click',intent:step.intent,target:step.target});
  const spec={step_id:'parent1',case_id:'C',branch_id:'main',attempt_id:'1',
    result_checks:step.result_checks,action_receipt_ref:action.receipt.ref};
  const result=await actor.verify(spec);
  assert.equal(result.status,'passed');
  assert.equal(result.results[0].actual,'B');
  assert.deepEqual(events,['verify']);
  await assert.rejects(actor.verify(spec));
});

for(const scenario of ['duplicate','wrong-scope','occluded','other-tab','host','missing-tool','changed','chosen-wrong','ambiguous-row']) {
  test('no trial click: '+scenario,async t=>{
    const f=fixture(t);
    if(scenario==='duplicate') f.views[1]=f.views[1].replace('uid=2_1','uid=5_2 button "Search"\n    uid=2_1');
    if(scenario==='wrong-scope') f.views[1]=f.views[1].replace('"Filter"','"History"');
    if(scenario==='host') f.options.host.source='script';
    if(scenario==='missing-tool') f.options.tools=['take_snapshot'];
    if(scenario==='changed') f.views[1]=f.views[1].replace('uid=2_1','uid=5_4 group "Other"\n      uid=2_1');
    if(scenario==='chosen-wrong') f.options.chooseTarget=()=>({uid:'0_2',basis:'wrong area'});
    if(scenario==='ambiguous-row') f.views[1]=f.views[1].replace('uid=2_1','uid=6_1 row "Same"\n      uid=6_2 button "Search"\n    uid=6_3 row "Same"\n      uid=2_1');
    if(scenario==='occluded' || scenario==='other-tab'){
      const call=f.options.call;
      f.options.call=(tool,args)=>tool==='evaluate_script'?
        {ref:'hit',text:JSON.stringify({...binding,clear:scenario==='other-tab',timeOrigin:scenario==='other-tab'?999:100})}:call(tool,args);
    }
    const {steps:[row]}=await f.run();
    assert.equal(row.status,'blocked');
    assert.equal(f.actions.length,0);
    if(['duplicate','wrong-scope','chosen-wrong'].includes(scenario)) assert.ok(row.candidates.length);
  });
}

test('old notice cannot supply the required new acceptance even with a fresh call reference',async t=>{
  const f=fixture(t);
  f.views.splice(0,3,...f.views.map(v=>v.replace('textbox "Site"','status "Site"').replace('value="A"','value="B"')));
  const {steps:[row]}=await f.run();
  assert.equal(row.readback.results[0].status,'unreadable');
  assert.equal(f.actions.length,1);
});
test('same stable object still showing wrong value is a real mismatch',async t=>{
  const f=fixture(t);
  f.views[2]=f.views[1];
  const {steps:[row]}=await f.run();
  assert.equal(row.readback.results[0].status,'mismatch');
  assert.equal(row.readback.results[0].actual,'A');
  assert.equal(row.status,'failed');
});

test('lost snapshot never retries and cannot pass on dispatch alone',async t=>{
  const f=fixture(t);
  f.views.pop();
  const {steps:[row]}=await f.run();
  assert.equal(row.status,'unknown');
  assert.equal(f.actions.length,1);
});

test('unrequested query is absent after a complete initial field read, auxiliary failure stays separate',async t=>{
  const read={...step,action:'read',target:{strategy:'semantic',role:'textbox',name:'Site',area:'Result'},
    verify:{native:true,auxiliary:{selector:'#site',before_text:'B'}}};
  const f=fixture(t,{steps:[read]});
  f.options.bound.assertBefore=()=>{throw Error('timeout');};
  f.views.shift();
  const {steps:[row]}=await f.run();
  assert.equal(row.status,'passed');
  assert.equal(row.readback.auxiliary.status,'failed');
  assert.equal(f.actions.length,0);
});

function menu(value,owned=true) {
  return 'uid=5_0 region "Filter"\n  uid=5_1 combobox "Source" value="'+value+'"\n'+
    (owned?'    ':'  ')+'uid=5_2 option "Site B"'+(value==='Site B'?' selected':'')+
    '\n  uid=5_3 combobox "Other"\n    uid=5_4 option "Site B"';
}
const selection={...step,step_id:'menu',action:'select',value:'Site B',target:{...step.target,role:'combobox',name:'Source'},
  result_checks:[{id:'selected',area:'Filter',target:'Source',expected:'Site B'}]};
test('two requested queries include the attested selection in the correct menu and both actual results',async t=>{
  const first={...step,step_id:'q1',result_checks:[{...step.result_checks[0],expected:'A'}]};
  const f=fixture(t,{steps:[first,selection,step]});
  f.views.splice(0,0,...Array(3).fill(snapshot('1_1','A')),menu('Site A'),menu('Site A'),menu('Site B'));
  const {steps}=await f.run();
  assert.deepEqual(steps.map(r=>r.readback.results[0].actual),['A','Site B','B']);
  assert.deepEqual(f.actions.map(([name])=>name),['click','fill','click']);
  assert.equal(f.actions[1][1].uid,'5_1');
});

for (const recover of [true,false]) test('menu not open, retry only the snapshot before dispatch '+recover,async t=>{
  const f=fixture(t,{steps:[selection,step]});
  f.views.splice(0,0,menu('Site A',false),menu('Site A',recover),menu('Site A',recover),menu('Site B'));
  const {steps}=await f.run();
  if(recover){
    assert.equal(steps[0].status,'passed');
    assert.equal(f.actions.length,2);
  } else {
    assert.equal(steps.length,1);
    assert.equal(steps[0].status,'blocked');
    assert.equal(f.actions.length,0);
  }
});

test('same-name buttons follow the complete row after reorder',async t=>{
  const expected=['T2','active'];
  const row=(id,uid)=>'  uid='+uid+'_1 row "'+id+'"\n    uid='+uid+'_2 cell "'+id+'"\n    uid='+uid+'_3 cell "active"\n    uid='+uid+'_4 button "Search"';
  const f=fixture(t,{steps:[{...step,target:{...step.target,row:expected}}]});
  f.views[0]='uid=0_0 region "Filter"\n'+row('T1',1)+'\n'+row('T2',2);
  f.views[1]='uid=0_0 region "Filter"\n'+row('T2',3)+'\n'+row('T1',4);
  const {steps:[result]}=await f.run();
  assert.equal(result.status,'passed');
  assert.deepEqual(f.actions,[['click',{pageId:7,uid:'3_4'}]]);
});
test('a frame cannot supply a matching button on the main document',async t=>{
  const f=fixture(t);
  f.views[0]=f.views[1]='uid=0_0 Iframe "wrong"\n  uid=1_0 RootWebArea "List" url="https://example.invalid"\n    uid=1_1 region "Filter"\n      uid=1_2 button "Search"';
  await f.run();
  assert.equal(f.actions.length,0);
});
test('a lost authorization cannot be replaced by a selection callback',async t=>{
  const f=fixture(t);
  f.options.chooseTarget=({snapshot})=>{
    fs.unlinkSync(path.join(f.options.output,'.chrome-plan-approval.json'));
    return {uid:'1_1',basis:'Filter field'};
  };
  await f.run();
  assert.equal(f.actions.length,0);
});
test('the original receipt cannot be presented again as a post-action snapshot',async t=>{
  const f=fixture(t),call=f.options.call;
  f.options.call=async (...args)=>{
    const event=await call(...args);
    if (event.ref==='receipt-4') event.ref='receipt-1';
    return event;
  };
  const {steps:[row]}=await f.run();
  assert.notEqual(row.status,'passed');
  assert.equal(f.actions.length,1);
});

test('an explicitly non-MCP action receipt is an execution deviation, no suffix dispatch',async t=>{
  const f=fixture(t,{steps:[step,{...step,step_id:'again'}]});
  const call=f.options.call;
  f.options.call=async(tool,args)=>tool==='click'?{...await call(tool,args),actor:'script'}:call(tool,args);
  const {steps}=await f.run();
  assert.equal(steps[0].status,'unknown');
  assert.equal(steps[0].deviation.actor,'script');
  assert.equal(f.actions.length,1);
});
test('a different dialog never receives an operation and the approved modal retains its current button',async t=>{
  const f=fixture(t,{steps:[{...step,target:{...step.target,dialog:'Details'}}]});
  const modal=name=>'uid=9_0 dialog "'+name+'"\n  uid=9_1 region "Filter"\n    uid=9_2 button "Search"';
  f.views[0]=modal('Details');
  f.views[1]=modal('Different');
  const {steps:[row]}=await f.run();
  assert.equal(row.status,'blocked');
  assert.equal(f.actions.length,0);
});
test('uncertain approved write consumes its durable allowance even without a response',async t=>{
  const write={...step,risk_level:'r2-ui-write-test',target:{...step.target,row:['T2']},
    verify:{native:true,write:{level:'accepted',allow_receipt_only:false},
      response:{origin:'http://127.0.0.1:8080',method:'POST',pathname:'/save',
        object:{source:'json',key:'task',value:'T2'},business:{key:'accepted',value:true}}}};
  const f=fixture(t,{steps:[write]});
  const target='uid=9_0 region "Filter"\n  uid=9_1 row "T2"\n    uid=9_2 cell "T2"\n    uid=9_3 button "Search"';
  f.views.splice(0,3,target,target);
  const first=await f.run();
  assert.equal(first.steps[0].status,'unknown');
  f.views.push(target,target);
  const second=await f.run();
  assert.equal(second.steps[0].status,'blocked');
  assert.equal(f.actions.length,1);
});

// Shape of the official verbose snapshot on the isolated filter sample.
// The ignored structural ancestors contain enabled, named descendants.
test('verbose LabelText and MenuListPopup distinguish each label from its actual field',async t=>{
  const input={...step,step_id:'fill',action:'fill',risk_level:'r2-ui-write-test',value:'needle',
    target:{...step.target,role:'textbox',name:'Key'},
    result_checks:[{id:'key',area:'Filter',target:'Key',expected:'needle'}]};
  const view=(key,value)=>`uid=1_0 RootWebArea "Local filter"
  uid=1_1 ignored
    uid=1_2 ignored
      uid=1_3 region "Filter"
        uid=1_4 LabelText
          uid=1_5 "Key"
          uid=1_6 textbox "Key" value="${key}"
        uid=1_8 LabelText
          uid=1_9 "Source"
          uid=1_10 combobox "Source" expandable haspopup="menu" value="${value}"
            uid=1_11 MenuListPopup
              uid=1_12 ignored
                uid=1_13 option "Site A"${value==='Site A'?' selected':''}
                uid=1_14 option "Site B"${value==='Site B'?' selected':''}`;
  const f=fixture(t,{steps:[input,selection]});
  f.views.splice(0,3,view('','Site A'),view('','Site A'),...Array(3).fill(view('needle','Site A')),view('needle','Site B'));
  const {steps}=await f.run();
  assert.deepEqual(steps.map(s=>s.status),['passed','passed']);
  assert.deepEqual(f.actions.map(([name,args])=>args.uid),['1_6','1_10']);
  for (const [i,row] of steps.entries()) {
    const args=f.actions[i][1];
    assert.equal(row.input_fingerprint,require('node:crypto').createHash('sha256')
      .update(JSON.stringify([row.action_receipt_ref,args.uid,args.value])).digest('hex'));
  }
});

test('incomparable checkbox does not discard other actual results',async t=>{
  const {assertions}=require('../scripts/semantic.cjs');
  const {options:{project,output,host}}=fixture(t);
  const field={area:'Result',target:'Ready',attribute:'checked'};
  const result_checks=[{...field,id:'invalid',compare:'contains',expected:true},
    {...field,id:'valid',expected:true},{...field,id:'typed',expected:1},
    {area:'Result',target:'Title',id:'text',compare:'contains',expected:'甲'}];
  const after={ref:'read',text:'uid=0_0 region "Result"\n  uid=0_1 checkbox "Ready" checked\n  uid=0_2 textbox "Title" value="记录甲"'};
  const row=await assertions({step:{step_id:'read',result_checks},after,binding,project,output,host});
  assert.deepEqual(row.results.map(r=>r.status),['unreadable','passed','mismatch','passed']);
  assert.equal(row.results[0].evidence,undefined);
  assert.equal(row.results[1].evidence.pointer,'/0/value');
});

for (const hidden of ['field','region','value','option','disabled']) {
  test('actual values exclude hidden nodes but allow visible disabled reads: '+hidden, async t=>{
    const f=fixture(t);
    const flag=key=>key===hidden?' hidden':'';
    const value=hidden==='option'?'combobox "Site"\n      uid=0_6 option "B" selected hidden':
      'status "Site"'+flag('field')+(hidden==='disabled'?' disabled':'')+
      '\n      uid=0_6 StaticText "B"'+flag('value');
    f.views[2]=f.views[2].replace('region "Result"','region "Result"'+flag('region'))
      .replace('textbox "Site" value="B"',value);
    const {steps:[row]}=await f.run();
    const result=row.readback.results[0];
    assert.equal(result.status,hidden==='disabled'?'passed':'unreadable');
    assert.equal(result.actual,hidden==='disabled'?'B':undefined);
    assert.equal(f.actions.length,1);
  });
}

for (const source of ['codex-snapshot','field']) {
  test('unsupported read_hint in a later '+source+' check blocks the first call',async t=>{
    const check={...step.result_checks[0],source,read_hint:'Read only the selected item.'};
    const f=fixture(t,{steps:[step,{...step,step_id:'later',result_checks:[check]}]});
    let calls=0;
    f.options.call=async()=>{calls++;throw Error('unexpected call');};
    await assert.rejects(f.run(),/read_hint/);
    assert.equal(calls,0);
  });
}

test('unreserved Chrome step cannot consume read_hint',async t=>{
  const {runChromeStep}=require('../scripts/chrome_step.cjs');
  const f=fixture(t);
  const rule={...step.result_checks[0],read_hint:'Only first row'};
  await assert.rejects(runChromeStep({...f.options,output:undefined,step:{...step,result_checks:[rule]}}),/read_hint/);
  assert.equal(f.views.length,3);
  assert.deepEqual(f.actions,[]);
});

for (const cases of [[], [{steps:[{step_id:'other'}]}]]) {
  for (const side of ['steps','original_case']) {
    test('mixed Chrome plan with '+cases.length+' cases checks top-level '+side+' before read guard',async()=>{
      const target_url='http://127.0.0.1:8000/';
      const read={step_id:'probe',action:'read',target:{strategy:'snapshot'},verify:{visible:{selector:'#test',text:'T'}}};
      const plan={target_url,read_guard:{selector:'#item',text:'X'},cases,steps:[read],
        original_case:{steps:[{step_id:'probe'}]}};
      let touches=0;
      const bound={binding:{url:target_url},assertBefore(){touches++; throw Error('offline stop');}};
      await runChromeCase({plan,bound});
      assert.equal(touches,1);
      touches=0;
      const target=side==='steps'?read:plan.original_case.steps[0];
      target.result_checks=[{id:'site',read_hint:'Only selected'}];
      await assert.rejects(runChromeCase({plan,bound}),/read_hint/);
      assert.equal(touches,0);
    });
  }
}
