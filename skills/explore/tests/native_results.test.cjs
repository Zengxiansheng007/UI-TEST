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
