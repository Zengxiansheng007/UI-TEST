'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
const {readNative}=require('../scripts/interactive_native.cjs');

function input() {
  const facts={before:[['older']],after:[['newer']],page:1};
  const step={operation:'read',actions:[],intent:'list',checks:['heading'],
    display_order:{heading:'heading'},result_checks:[{id:'heading',expected:'newer',target:'title'}]};
  const row={step_id:'list',case_id:'case',branch_id:'main',actions:[]};
  const actor={verify:async()=>({verification_actor:'midscene',results:[
    {result_id:'heading',actual:'newer',expected:'newer',status:'passed'}]})};
  const x={actor,row,step,subject:()=>null,checkPermission:()=>{},attempt_ref:'r1',
    readOrder:async()=>facts,cleanOrder:async()=>{}};
  return {x,facts};
}

test('native heading and auxiliary order facts remain separate, snapshotted and cleaned',async()=>{
  const {x,facts}=input();
  const trace=[];
  x.readOrder=async key=>{trace.push(key);return facts;};
  x.cleanOrder=async f=>{trace.push('clean');assert.deepEqual(f,facts);};
  const [r]=await readNative(x);
  assert.deepEqual(trace,['list','clean']);
  assert.equal(r.kind,'native');
  assert.equal(r.actor,'midscene');
  assert.equal(r.actual,'newer');
  assert.deepEqual(x.row.display_order,facts);
  facts.after[0][0]='late';
  assert.equal(x.row.display_order.after[0][0],'newer');
});

test('order collection cannot replace a failed native check or bypass permission',async()=>{
  const {x}=input();
  x.actor.verify=async()=>({verification_actor:'midscene',results:[]});
  const [missing]=await readNative(x);
  assert.equal(missing.passed,false);
  assert.equal(missing.actual,null);
  const {x:y}=input();
  y.cleanOrder=async()=>{throw Error('unsafe');};
  await assert.rejects(readNative(y),/unsafe/);
  assert.equal(y.row.display_order,undefined);
  const {x:z}=input();
  z.readOrder=async()=>{z.checkPermission=()=>{throw Error('revoked');};return {};};
  await assert.rejects(readNative(z),/revoked/);
});

test('a missing order provider leaves no order proof and an unrelated step never calls it',async()=>{
  const {x}=input();
  delete x.readOrder;
  const [r]=await readNative(x);
  assert.equal(r.passed,true);
  assert.equal(x.row.display_order,null);
  const {x:y}=input();
  delete y.step.display_order;
  y.readOrder=async()=>assert.fail('unexpected');
  await readNative(y);
  assert.equal(y.row.display_order,undefined);
});

test('bound technical reading cannot replace the mandatory list heading',async()=>{
  const {x}=input();
  x.step.case_binding={object_id:'A'};
  x.step.checks.unshift('count');
  x.step.result_checks.unshift({id:'count',kind:'technical',expected:1});
  let reads=0;
  x.readOrder=async()=>{reads++;return {};};
  const checks=await readNative(x);
  assert.deepEqual(checks.map(c=>[c.id,c.passed]),[['count',false],['heading',true]]);
  delete x.step.case_binding;
  await assert.rejects(readNative(x),/INTERACTIVE_NATIVE/);
  x.step.case_binding={object_id:'A'};
  x.step.result_checks[0].kind='business';
  await assert.rejects(readNative(x),/INTERACTIVE_NATIVE/);
  assert.equal(reads,1);
});
