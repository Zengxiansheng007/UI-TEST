'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),os=require('node:os');
const {nativeResults}=require('../scripts/native_results.cjs');

// Recorded SDK shapes at the local decision seam. No browser, model or trusted stage.
function scenario(t,{pass=true,value='记录甲',controls=1,skip,stale,context}={}) {
  const root=fs.mkdtempSync(path.join(os.tmpdir(),'mid-native-'));
  t.after(()=>fs.rmSync(root,{recursive:true,force:true}));
  const output=path.join(root,'m','one');
  fs.mkdirSync(output,{recursive:true});
  const calls=[],agent={dump:{sdkVersion:'1.17.7',executions:[]}};
  const sdk=(subType,demand,output)=>{
    const id=String(calls.push(subType));
    const task={taskId:'t'+id,type:'Insight',subType,status:'finished',param:{dataDemand:demand},output};
    if(!stale)agent.dump.executions.push({id,tasks:[task]});
  };
  agent.aiQuery=async demand=>{
    const data={area:'首行',label:'标题',ready:true,controls,value,...context};
    sdk('Query',demand,data);
    return data;
  };
  if(!skip)agent.aiAssert=async (prompt,msg,options)=>{
    assert.equal(options.keepRawResponse,true);
    assert.ok(prompt.includes(JSON.stringify(spec.result_checks[0].expected)));
    sdk('Assert',prompt,pass);
    return {pass};
  };
  const spec={case_id:'A',branch_id:'main',step_id:'first',attempt_id:'1',run_id:'sample',action_target:'列表',
    result_checks:[{id:'title',expected:'记录甲',area:'首行',target:'标题',wait:'列表可见'}]};
  const model={insight:async (s,method,text,fn)=>({value:await fn(),request_id:'test-'+calls.length})};
  const options={agent,spec,output,model,check:async()=>{},actor:'midscene'};
  return {options,calls,root};
}
test('isolated comparison preserves a native mismatch, missing assertion, ambiguous target and stale dump',async t=>{
  for(const [fault,status] of [[{},'passed'],[{pass:false,value:'旧记录'},'mismatch'],
      [{pass:true,value:'旧记录'},'unreadable'],[{skip:true},'not-run'],[{controls:2},'unreadable'],[{stale:true},'unreadable']]) {
    const {options,calls,root}=scenario(t,fault);
    const row=await nativeResults(options);
    const result=row.results[0];
    assert.equal(result.status,status);
    if (['passed','mismatch'].includes(status)) {
      assert.deepEqual(calls,['Query','Assert']);
      assert.equal(result.assertion.passed,status==='passed');
      const [fact]=JSON.parse(fs.readFileSync(path.join(root,result.evidence.file)));
      assert.equal(fact.value,result.actual);
      assert.equal(fact.attempt_id,'1');
      assert.equal(fact.assertion.execution_ref,result.assertion.execution_ref);
    } else assert.equal(result.actual,undefined);
  }
});
test('a substitute cannot attest a native result',async t=>{
  const {options}=scenario(t);
  const row=await nativeResults({...options,actor:'midscene-substitute'});
  assert.notEqual(row.results[0].status,'passed');
});

test('an explicit transient observation must not silently read a later page',async t=>{
  const {options,calls}=scenario(t);
  Object.assign(options.spec.result_checks[0],{source:'midscene-receipt',wait:'receipt'});
  options.spec.action_receipt_ref='earlier.json';
  const proof=await nativeResults(options);
  assert.notEqual(proof.results[0].status,'passed');
  assert.deepEqual(calls,[]);
  assert.equal(proof.results[0].actual,undefined);
});

test('interactive native verification carries model scope on a read without a write',()=>{
  const {requirements}=require('../scripts/first_consent.cjs');
  const [r]=requirements([{steps:[{step_id:'A',operation:'read',native_verification:true,permission:{effect:'read'}}]}]);
  assert.ok(r.materials.includes('model') && r.materials.includes('viewport'));
  assert.equal(r.scope.effect,'read');
  assert.equal(Object.hasOwn(r.scope,'count'),false);
});
test('do not copy a claimed object over a different observation',async t=>{
  const {options,calls}=scenario(t);
  options.spec.case_binding={object_id:'row-a'};
  options.spec.object_id='row-b';
  await assert.rejects(nativeResults(options),/IDENTITY/);
  assert.deepEqual(calls,[]);
});

test('Midscene compares observed row and dialog, never copying requested ownership',async t=>{
  for (const row of [['T1'],undefined,['T2']]) {
    const {options,calls}=scenario(t,{context:{row,dialog:'Details'}});
    Object.assign(options.spec.result_checks[0],{row:['T2'],dialog:'Details'});
    const proof=await nativeResults(options);
    const good=row?.[0]==='T2';
    assert.equal(proof.results[0].status,good?'passed':'unreadable');
    assert.deepEqual(calls,good?['Query','Assert']:['Query']);
    if (good) {
      const file=path.join(options.output,fs.readdirSync(options.output).find(n=>n.endsWith('.json')));
      const [fact]=JSON.parse(fs.readFileSync(file));
      assert.deepEqual(fact.row,row);assert.equal(fact.dialog,'Details');
    }
  }
});

test('native results must agree with typed comparisons before publishing a fact',async t=>{
  for(const [compare,value,expected,pass,status] of [
    ['contains','新记录甲','记录甲',true,'passed'],
    ['contains',[[1]],[1],true,'passed'],
    ['contains',true,true,false,'unreadable'],
    ['contains',3,3,false,'unreadable'],
    ['contains',{id:1},{id:1},true,'unreadable'],
    ['at-least','𐀀','\ue000',true,'passed'],
    ['at-least',2,1,true,'passed'],
    ['contains',{},[],false,'mismatch'],
    ['at-least',{a:1},{b:2},true,'unreadable'],
    ['at-most',[10],[2],false,'mismatch'],
    ['at-least',2.5,2,false,'mismatch'],
    ['equal',false,0,false,'mismatch'],
    ['equal',{id:true},{id:1},true,'unreadable'],
  ]) {
    const {options}=scenario(t,{pass,value});
    Object.assign(options.spec.result_checks[0],{compare,expected});
    const [row]=(await nativeResults(options)).results;
    assert.equal(row.status,status,JSON.stringify([compare,value,expected]));
    assert.equal(!!row.evidence,status!=='unreadable');
  }
});

function change(t,{before='记录乙',old={},...options}={}) {
  const sample=scenario(t,options), {agent,spec}=sample.options;
  spec.object_id='task-2';
  Object.assign(spec.result_checks[0],{require_change:true,row:['2']});
  const query=agent.aiQuery;
  agent.aiQuery=async demand=>{
    const data=await query(demand);
    data.row=['2'];
    if(sample.calls.length===1) Object.assign(data,{value:before},old);
    return data;
  };
  const dispatch=()=>{
    sample.calls.push('Tap');
    spec.action_receipt_ref='receipt';
    agent.dump.executions.push({id:'tap',tasks:[{type:'Action Space',status:'finished'}]});
    return {verified:true,actor:'midscene',action_receipt_ref:'receipt',
      execution_ref:require('node:crypto').createHash('sha256').update('tap').digest('hex')};
  };
  return {...sample,dispatch};
}

test('a native change needs a fresh observation on each side of one verified action',async t=>{
  const {options,calls,root,dispatch}=change(t);
  const baseline=await require('../scripts/native_results.cjs').nativeBefore(options);
  const action=dispatch();
  const proof=await nativeResults({...options,baseline,action});
  assert.equal(proof.status,'passed');
  assert.deepEqual(calls,['Query','Tap','Query','Assert']);
  const [row]=proof.results;
  const [fact]=JSON.parse(fs.readFileSync(path.join(root,row.evidence.file)));
  assert.equal(fact.assertion.before,'记录乙');
  assert.equal(fact.value,'记录甲');
  assert.deepEqual(fact.assertion,row.assertion);
  assert.equal(fact.before.query.request_id,'test-1');
  assert.equal(fact.query.request_id,'test-3');
  assert.equal(fact.assertion.request_id,'test-4');
  assert.equal(fact.action_receipt_ref,'receipt');
  assert.deepEqual(fact.before.row,['2']);
  assert.equal(fact.before.area,fact.area);
  assert.equal(fact.before.label,fact.label);
  assert.deepEqual(proof.native_trace.map(e=>e.tool),['aiQuery','aiQuery','aiAssert']);
  assert.equal((await nativeResults({...options,baseline,action})).status,'blocked');
  assert.equal(calls.length,4);
});

test('no baselines for ordinary or diagnostic observations, no unauthorized calls',async t=>{
  const {nativeBefore}=require('../scripts/native_results.cjs');
  const {options,calls}=scenario(t);
  options.spec.result_checks.push({id:'aux',kind:'diagnostic',require_change:true});
  assert.equal(await nativeBefore(options),undefined);
  assert.deepEqual(calls,[]);
  assert.equal((await nativeResults(options)).status,'passed');
  assert.deepEqual(calls,['Query','Assert']);
  const denied=change(t);
  await assert.rejects(nativeBefore({...denied.options,check:async()=>false}),/CONSENT/);
  assert.deepEqual(denied.calls,[]);
  assert.equal((await nativeResults(denied.options)).status,'blocked');
  assert.deepEqual(denied.calls,[]);
});

test('a missing, ambiguous or unrelated old value cannot arm a change check',async t=>{
  const {nativeBefore}=require('../scripts/native_results.cjs');
  for (const old of [{row:['1']},{controls:2},{ready:false},{value:null},{area:'第二行'},{label:'标签'},{object_id:'other'}]) {
    const {options,calls}=change(t,{old});
    await assert.rejects(nativeBefore(options),/BASELINE/);
    assert.deepEqual(calls,['Query']);
  }
});

test('do not pair different attempts, objects, fields or unconfirmed actions',async t=>{
  const {nativeBefore}=require('../scripts/native_results.cjs');
  for (const alter of [
    s=>s.attempt_id='2',s=>s.object_id='other',s=>s.result_checks[0].area='other',
    (_,a)=>a.verified=false,(_,a)=>a.execution_ref='unrelated',(_,a)=>a.action_receipt_ref='stale'
  ]) {
    const {options,calls,dispatch}=change(t);
    const baseline=await nativeBefore(options);
    const action=dispatch();
    alter(options.spec,action);
    const proof=await nativeResults({...options,action,baseline});
    assert.equal(proof.status,'blocked');
    assert.deepEqual(calls,['Query','Tap']);
  }
});

test('old feedback, competing controls and incomplete assertions stay unverified',async t=>{
  const {nativeBefore}=require('../scripts/native_results.cjs');
  for (const [fault,status] of [[{before:'记录甲'},'unreadable'],[{skip:true},'not-run'],
      [{controls:2,old:{controls:1}},'unreadable'],
      [{pass:false},'unreadable'],[{pass:false,value:'记录丙'},'mismatch']]) {
    const {options,calls,dispatch}=change(t,fault);
    const baseline=await nativeBefore(options);
    const [result]=(await nativeResults({...options,action:dispatch(),baseline})).results;
    assert.equal(result.status,status);
    assert.equal(calls.filter(c=>c==='Tap').length,1);
    if (fault.before) assert.deepEqual(calls,['Query','Tap','Query']);
    if (status==='mismatch') assert.equal(result.assertion.before,'记录乙');
    else assert.equal(result.evidence,undefined);
  }
});

test('a hashed execution without a completed SDK action cannot attest a change',async t=>{
  const {options,calls,dispatch}=change(t);
  const baseline=await require('../scripts/native_results.cjs').nativeBefore(options);
  const action=dispatch();
  options.agent.dump.executions.at(-1).tasks[0].status='failed';
  const proof=await nativeResults({...options,baseline,action});
  assert.equal(proof.status,'blocked');
  assert.deepEqual(calls,['Query','Tap']);
});

for (const pass of [true,false]) {
  test('a later SDK failure keeps the first fact in both native entry paths: '+pass, async t=>{
    const {readNative}=require('../../ui-test/scripts/interactive_native.cjs');
    for (const interactive of [false,true]) {
      const {options,calls}=scenario(t,{pass,value:pass?'记录甲':'记录乙'});
      const {spec,agent}=options;
      spec.result_checks.push({...spec.result_checks[0],id:'second'});
      const query=agent.aiQuery;
      agent.aiQuery=async demand=>{
        if(calls.length) throw Error('SDK interrupted');
        return query(demand);
      };
      const row={...spec,actions:[],checks:[]};
      const step={...spec,checks:['title','second'],intent:'列表',operation:'read'};
      const actor={verify:s=>nativeResults({...options,spec:{...s,run_id:spec.run_id}})};
      const read=()=>interactive?readNative({actor,step,row,attempt_ref:'1',subject:()=>null,
        chrome:false,checkPermission:()=>true}):nativeResults(options);
      let proof;
      await assert.rejects(read,error=>{
        proof=interactive?row.native_readback:error.nativeProof;
        return error.message==='E_MIDSCENE_VERIFICATION';
      });
      assert.deepEqual(calls,['Query','Assert']);
      assert.deepEqual(proof.results.map(r=>r.status),[pass?'passed':'mismatch','not-run']);
      if(interactive) assert.deepEqual(row.checks.map(c=>c.actual),[pass?'记录甲':'记录乙',null]);
    }
  });
}

test('the approved technical field gets its own SDK result without changing business',async t=>{
  for (const status of ['passed','mismatch','unreadable']) {
    const {options,calls}=scenario(t);
    const {spec,agent}=options;
    const extra={...spec.result_checks[0],id:'technical',kind:'technical',target:'类型'};
    spec.result_checks.push(extra,{...extra,id:'later',kind:'diagnostic'});
    const query=agent.aiQuery;
    agent.aiQuery=async demand=>{
      const data=await query(demand);
      if(calls.length>1) Object.assign(data,{label:'类型',controls:status==='unreadable'?0:1,
        value:status==='mismatch'?'记录乙':'记录甲'});
      return data;
    };
    const judge=agent.aiAssert;
    agent.aiAssert=async (...args)=>{
      const result=await judge(...args);
      if(calls.length>2 && status==='mismatch') {
        agent.dump.executions.at(-1).tasks[0].output=false;
        result.pass=false;
      }
      return result;
    };
    const proof=await nativeResults(options);
    assert.equal(proof.status,'passed');
    assert.deepEqual(proof.results.map(r=>r.status),['passed',status]);
    assert.equal(calls.length,status==='unreadable'?3:4);
    assert.equal(!!proof.results[1].evidence,status!=='unreadable');
    if(status==='unreadable') assert.ok(proof.results[1].reason);
  }
});

test('each native query and assertion prepares its own authorized viewport',async t=>{
  const {options,calls}=scenario(t);
  const {spec,agent}=options;
  spec.result_checks.push({...spec.result_checks[0],id:'footer',target:'页脚'});
  const order=[];
  let view;
  options.check=()=>{order.push('permission');};
  options.prepareNativeView=async request=>{
    assert.deepEqual(Object.keys(request).sort(),['case_id','result_id','step_id','tool']);
    assert.equal(request.case_id,'A');
    assert.equal(request.step_id,'first');
    assert.equal(order.at(-1),'permission');
    view=request.result_id;
    order.push(view+'-'+request.tool);
  };
  const ask=agent.aiQuery,verify=agent.aiAssert;
  agent.aiQuery=async demand=>{
    assert.equal(order.at(-1),'permission');
    const data=await ask(demand);
    data.ready=!!view;
    if(view==='footer') data.label='页脚';
    view=null;
    return data;
  };
  agent.aiAssert=async (...args)=>{
    assert.ok(view);
    view=null;
    return verify(...args);
  };
  const proof=await nativeResults(options);
  assert.equal(proof.status,'passed');
  assert.deepEqual(calls,['Query','Assert','Query','Assert']);
  assert.deepEqual(order.filter(x=>x!=='permission'),['title-aiQuery','title-aiAssert','footer-aiQuery','footer-aiAssert']);
  assert.equal(proof.native_trace.length,4);
});

test('view failure blocks the affected dispatch, preserves earlier facts and never publishes host input',async t=>{
  for(const mode of ['throw','result','false','denied','revoked','other-action','different-session','changed-tool']){
    const {options,calls}=scenario(t);
    const {agent,spec}=options;
    spec.result_checks.push({...spec.result_checks[0],id:'extra'},{...spec.result_checks[0],id:'last'});
    let allowed=mode!=='denied',prepared=0;
    options.check=()=>allowed;
    options.prepareNativeView=({result_id})=>{
      prepared++;
      if(result_id!=='extra') return;
      if(mode==='throw') throw Error('excluded-content');
      if(mode==='result') return {actual:'excluded-content',passed:true};
      if(mode==='false') return false;
      if(mode==='revoked') allowed=false;
      if(mode==='other-action') agent.dump.executions.push({id:'other'});
      if(mode==='different-session') agent.dump.executions=[];
      if(mode==='changed-tool') agent.aiQuery=async()=>{throw Error('excluded-content');};
    };
    let requests=0;
    const send=options.model.insight;
    options.model.insight=(...args)=>{requests++;return send(...args);};
    const denied=mode==='denied';
    await assert.rejects(nativeResults(options),error=>{
      const proof=error.nativeProof;
      assert.doesNotMatch(error.message+JSON.stringify(proof),/excluded-content/);
      assert.equal(error.message,denied||mode==='revoked'?'E_CONSENT_REVOKED':'E_MIDSCENE_VERIFICATION');
      assert.deepEqual(proof.results.map(r=>r.status),denied?['not-run','not-run','not-run']:['passed','not-run','not-run']);
      assert.equal(proof.native_trace.length,denied?0:2);
      return true;
    });
    assert.equal(prepared,denied?0:3);
    assert.deepEqual(calls,denied?[]:['Query','Assert']);
    assert.equal(requests,calls.length);
  }
});

test('view preparation separates before and after and never supplies business evidence',async t=>{
  const {options,dispatch,calls}=change(t);
  const views=[];
  options.prepareNativeView=({tool})=>{views.push([tool,calls.length]);};
  const baseline=await require('../scripts/native_results.cjs').nativeBefore(options);
  const proof=await nativeResults({...options,baseline,action:dispatch()});
  assert.deepEqual(views,[['aiQuery',0],['aiQuery',2],['aiAssert',3]]);
  assert.equal(proof.results[0].assertion.before,'记录乙');
  assert.equal(proof.results[0].actual,'记录甲');
  const sample=scenario(t);
  sample.options.spec.prepareNativeView='untrusted';
  assert.equal((await nativeResults(sample.options)).status,'passed');
  assert.deepEqual(sample.calls,['Query','Assert']);
});

test('native view preparation cannot retarget a page, document, step or object',async t=>{
  for (const fault of ['page','url','document','step','object','field','between']) {
    const {options,calls}=scenario(t);
    const {agent,spec}=options;
    spec.object_id='A';
    let url='https://sample.invalid/#A',time=1;
    const page={url:()=>url,mainFrame:()=>({evaluate:async()=>time})};
    agent.interface={underlyingPage:page};
    const query=agent.aiQuery;
    agent.aiQuery=async demand=>{
      const data=await query(demand);
      if(fault==='between') time++;
      return data;
    };
    options.prepareNativeView=()=>{
      if(fault==='page') agent.interface.underlyingPage={...page};
      if(fault==='url') url='https://sample.invalid/#B';
      if(fault==='document') time++;
      if(fault==='step') spec.step_id='second';
      if(fault==='object') spec.object_id='B';
      if(fault==='field') spec.result_checks[0].area='第二行';
    };
    await assert.rejects(nativeResults(options),e=>{
      assert.equal(e.nativeProof.results[0].evidence,undefined);
      assert.equal(e.nativeProof.status,'blocked');
      return true;
    },fault);
    assert.deepEqual(calls,fault==='between'?['Query']:[],fault);
  }
});

test('only a confirmed unavailable technical field may be skipped between two safe reads',async t=>{
  for (const fault of ['query','assert','business','unknown','revoked','document','action','subject']) {
    const {options,calls}=scenario(t);
    const {agent,spec}=options;
    const field=spec.result_checks[0];
    spec.result_checks.push({...field,id:'extra',kind:fault==='business'?'business':'technical'},
      {...field,id:'last'});
    let time=1,allowed=true;
    agent.interface={underlyingPage:{url:()=>'https://sample.invalid/',mainFrame:()=>({evaluate:async()=>time})}};
    options.check=()=>allowed;
    options.prepareNativeView=({result_id,tool})=>{
      if (result_id!=='extra' || fault==='assert' && tool==='aiQuery') return;
      if (fault==='revoked') allowed=false;
      if (fault==='document') time++;
      if (fault==='action') agent.dump.executions.push({id:'other'});
      if (fault==='subject') spec.object_id='other';
      throw Error(fault==='unknown'?'E_INTERACTIVE_NATIVE_VIEW':'E_MIDSCENE_VIEW_UNAVAILABLE');
    };
    if (fault==='query' || fault==='assert') {
      const proof=await nativeResults(options);
      assert.equal(proof.status,'passed');
      assert.deepEqual(proof.results.map(r=>r.status),['passed','not-run','passed']);
      assert.match(proof.results[1].reason,/不可见/);
      assert.equal(proof.results[1].evidence,undefined);
      assert.deepEqual(calls,['Query','Assert',...fault==='assert'?['Query']:[],'Query','Assert']);
    } else {
      await assert.rejects(nativeResults(options),error=>{
        assert.deepEqual(error.nativeProof.results.map(r=>r.status),['passed','not-run','not-run']);
        return true;
      },fault);
      assert.deepEqual(calls,['Query','Assert'],fault);
    }
  }
});

test('a read hint qualifies the same short area and target in query and assertion without becoming an answer',async t=>{
  const {options,calls,root}=scenario(t);
  const {spec,agent}=options;
  const hint='仅取本行标题单元格的完整文字，忽略视觉软折行。排除相邻计数与正文引用。';
  spec.result_checks[0].read_hint=hint;
  const proof=await nativeResults(options);
  assert.equal(proof.status,'passed');
  assert.deepEqual(calls,['Query','Assert']);
  const [query,assertion]=agent.dump.executions.map(e=>e.tasks[0].param.dataDemand);
  assert.ok(query.area.includes('"area":"首行"'));
  assert.ok(query.area.includes('"target":"标题"'));
  assert.ok(query.area.includes('"read_hint":'+JSON.stringify(hint)));
  assert.match(query.label,/target/);
  assert.equal(JSON.stringify(query).includes('记录甲'),false);
  assert.ok(assertion.includes(hint));
  const [fact]=JSON.parse(fs.readFileSync(path.join(root,proof.results[0].evidence.file)));
  assert.equal(fact.label,'标题');
  assert.equal(fact.value,'记录甲');
  assert.equal(fact.read_hint_sha256,require('node:crypto').createHash('sha256').update(hint).digest('hex'));
  assert.equal(JSON.stringify(proof).includes(hint),false);
});

test('read identity failures retain one query and only a controlled diagnostic, never a guessed value',async t=>{
  for (const [context,reason] of [
    [{controls:'1'},'目标计数格式无效'],[{controls:0},'未找到匹配目标'],[{controls:2},'匹配到多个目标'],
    [{area:'untrusted'},'区域不匹配'],[{label:'untrusted'},'目标名称不匹配'],
    [{object_id:'untrusted'},'对象不匹配'],[{row:['untrusted']},'所在行不匹配'],
    [{dialog:'untrusted'},'弹窗不匹配'],[{role:'untrusted'},'控件类型不匹配'],
    [{attribute:'untrusted'},'状态属性不匹配']
  ]) {
    const {options,calls}=scenario(t,{context,value:'untrusted'});
    options.spec.object_id='item';
    const c=options.spec.result_checks[0];
    c.read_hint='只读本行指定列，不合并相邻文字';
    for (const key of ['row','dialog','role','attribute']) if (key in context) c[key]=key==='row'?['甲']:'甲';
    const proof=await nativeResults(options);
    assert.equal(proof.results[0].status,'unreadable');
    assert.equal(proof.results[0].reason,reason);
    assert.deepEqual(calls,['Query']);
    assert.equal(proof.native_trace[0].request_id,'test-1');
    assert.equal(proof.results[0].evidence,undefined);
    assert.doesNotMatch(JSON.stringify(proof),/untrusted/);
  }
});

test('a malformed read hint or an implicit identity cannot trigger a query',async t=>{
  for(const patch of [{read_hint:''},{read_hint:'  '},{read_hint:null},{read_hint:['私有']},{area:undefined},{target:undefined}]) {
    const {options,calls}=scenario(t);
    Object.assign(options.spec.result_checks[0],{read_hint:'排除相邻控件'},patch);
    const proof=await nativeResults(options);
    assert.deepEqual(calls,[]);
    assert.equal(proof.results[0].status,'not-run');
    assert.doesNotMatch(JSON.stringify(proof),/私有/);
  }
});

test('missing SDK tasks, empty query outputs and unreadable values remain separate gaps',async t=>{
  for (const [fault,reason] of [['stale','缺少本次有效 SDK 观察'],['null','原生观察未返回目标对象'],['not-ready','当前状态不可确认']]) {
    const {options,calls}=scenario(t,{stale:fault==='stale',value:null});
    if (fault==='null') {
      const {agent}=options,query=agent.aiQuery;
      agent.aiQuery=async demand=>{
        await query(demand);
        agent.dump.executions.at(-1).tasks[0].output=null;
        return null;
      };
    }
    const proof=await nativeResults(options);
    assert.equal(proof.results[0].reason,reason);
    assert.equal(proof.status,'blocked');
    assert.deepEqual(calls,['Query']);
  }
});

test('a hinted read preserves exact observed characters and genuine mismatches',async t=>{
  for(const [value,pass,status] of [['记录甲 02',false,'mismatch'],['记录甲 02',true,'unreadable'],
      ['记录甲 01\n',false,'mismatch'],['记录甲 01',true,'passed']]) {
    const {options,calls}=scenario(t,{value,pass});
    Object.assign(options.spec.result_checks[0],{read_hint:'只读标题输入框全文，保留空格和末位数字。',expected:'记录甲 01'});
    const proof=await nativeResults(options);
    assert.deepEqual(calls,['Query','Assert']);
    assert.equal(proof.results[0].status,status);
    assert.equal(proof.results[0].actual,status==='unreadable'?undefined:value);
  }
});

test('changing the read hint cannot reuse a baseline for another field',async t=>{
  const {options,calls,dispatch}=change(t);
  const field=options.spec.result_checks[0];
  field.read_hint='只读第一列';
  const baseline=await require('../scripts/native_results.cjs').nativeBefore(options);
  const action=dispatch();
  field.read_hint='只读第二列';
  const proof=await nativeResults({...options,baseline,action});
  assert.equal(proof.status,'blocked');
  assert.deepEqual(calls,['Query','Tap']);
});

test('a single SDK assertion must bind the real short label, reading and verdict',async t=>{
  for (const mode of ['pass','mismatch','boolean','other','modified','truncated','conflict']) {
    const {options,calls,root}=scenario(t);
    const {spec,agent}=options;
    const c=spec.result_checks[0];
    Object.assign(c,{source:'midscene-assert',read_hint:'完整标题，保留末位数字，排除相邻计数',expected:'记录甲 01'});
    const actual=mode==='mismatch'?'记录甲 02':'记录甲 01';
    agent.aiAssert=async prompt=>{
      assert.ok(prompt.includes(c.read_hint));
      const pass=!['mismatch','conflict'].includes(mode);
      const data={area:'首行',label:mode==='other'?'正文':'标题',controls:1,ready:true,
        value:mode==='truncated'?null:actual};
      const thought=mode==='boolean'?undefined:JSON.stringify(data);
      calls.push('Assert');
      agent.dump.executions.push({id:'x',tasks:[{taskId:'y',type:'Insight',subType:'Assert',status:'finished',
        param:{dataDemand:prompt},output:pass,thought:mode==='modified'?'{}':thought}]});
      return {pass,thought};
    };
    const row=await nativeResults(options);
    assert.deepEqual(calls,['Assert']);
    assert.equal(row.native_trace.length,1);
    const r=row.results[0];
    assert.equal(r.status,mode==='pass'?'passed':mode==='mismatch'?'mismatch':mode==='truncated'?'not-ready':'unreadable',mode);
    if (r.evidence) {
      const [fact]=JSON.parse(fs.readFileSync(path.join(root,r.evidence.file)));
      assert.equal(r.actual,actual);
      assert.equal(fact.value,actual);
      assert.equal(fact.assertion.request_id,'test-1');
      assert.ok(!('thought' in fact.assertion));
      assert.ok(!('query' in fact));
    } else assert.equal(r.actual,undefined);
  }
});

test('SDK 1.17.7 false assertion and missing sibling retain both outcomes without inventing a value',async t=>{
  for(const mode of ['pass','failed','transport']){
    const {options}=scenario(t);
    const {agent,spec}=options;
    spec.result_checks=['first','second','last'].map(id=>({id,area:'Form',target:id,
      source:'midscene-assert',expected:'Yes'}));
    agent.aiAssert=async prompt=>{
      const key=spec.result_checks[agent.dump.executions.length].id;
      const negative=key==='second' && mode!=='pass';
      const thought=JSON.stringify({area:'Form',label:key,controls:1,ready:true,
        value:key==='last'?null:negative?'No':'Yes'});
      agent.dump.executions.push({id:key,tasks:[{taskId:key,type:'Insight',subType:'Assert',
        param:{dataDemand:prompt},thought,...(negative?{status:'failed',errorMessage:mode==='failed'?
          'Assertion failed: '+thought:'network timeout'}:{status:'finished',output:true})}]});
      return {pass:!negative,thought};
    };
    options.model.insight=async(s,method,text,fn)=>({value:await fn(),request_id:'r'+agent.dump.executions.length});
    const row=await nativeResults(options);
    assert.equal(row.status,mode==='failed'?'failed':'blocked');
    assert.deepEqual(row.results.map(r=>r.status),['passed',mode==='failed'?'mismatch':
      mode==='transport'?'unreadable':'passed','not-ready']);
    assert.equal(row.results[2].actual,undefined);
  }
});
