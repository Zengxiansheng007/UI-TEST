'use strict';
const test=require('node:test'),assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path');
const {resolveTarget,assertions}=require('../scripts/semantic.cjs');
const frame={title:'Approved',url:'https://example.invalid/outer'};
const top='uid=0_0 RootWebArea "Top"\n  uid=0_1 Iframe "Approved"\n    uid=1_0 RootWebArea "Frame" url="https://example.invalid/outer"';
const inner='\n      uid=1_2 Iframe "Child"\n        uid=2_0 RootWebArea "Other" url="https://example.invalid/other"';
const foreign=inner+'\n          uid=2_1 region "List"\n            uid=2_2 button "Search"\n            uid=2_3 textbox "State" value="done"';
const plan={step_id:'one',action:'click',intent:'search',target:{area:'List',role:'button',name:'Search'},verify:{frame},
  result_checks:[{id:'state',area:'List',target:'State',expected:'done'}]};
test('the chosen iframe cannot borrow a child document button',async()=>{
  const row={};
  await assert.rejects(resolveTarget({row,step:plan,pageId:1,snapshot:{ref:'a',text:top+foreign}}),/E_CHROME_NATIVE/);
  assert.deepEqual(row.candidates,[]);
});
async function read(t,text,extra={}) {
  const dir=fs.mkdtempSync(path.join(require('node:os').tmpdir(),'own-'));
  t.after(()=>fs.rmSync(dir,{recursive:true,force:true}));
  const step={...plan,result_checks:[{...plan.result_checks[0],...extra}]};
  const proof=await assertions({step,after:{ref:'new',text:top+text},binding:{pageId:1},
    identity:{run_id:'case'},actionRef:'click',host:{source:'chrome-devtools-mcp',version:'test'},project:dir,output:dir});
  const ref=proof.results[0].evidence;
  return {proof,fact:ref&&JSON.parse(fs.readFileSync(path.resolve(dir,ref.file)))[0]};
}
test('child document is excluded from matching and from descendant values',async t=>{
  assert.equal((await read(t,foreign)).proof.status,'blocked');
  const field='\n      uid=1_3 region "List"\n        uid=1_4 textbox "State"';
  const nested='\n          uid=1_5 Iframe "Inner"\n            uid=2_0 RootWebArea "Other"\n              uid=2_1 StaticText "done"';
  assert.equal((await read(t,field+nested)).proof.status,'blocked');
  assert.equal((await read(t,field+' value="done"'+foreign)).proof.status,'passed');
});
test('the observation preserves actual row cells, dialog, and role',async t=>{
  const html='\n      uid=1_4 dialog "Details"\n        uid=1_5 table "List"\n          uid=1_6 row "item"\n            uid=1_7 cell "T2"\n            uid=1_8 textbox "State" value="done"';
  const {proof,fact}=await read(t,html,{row:['T2'],dialog:'Details',role:'textbox'});
  assert.equal(proof.status,'passed');
  assert.deepEqual(fact.row,['T2']);assert.equal(fact.dialog,'Details');
  assert.equal(fact.role,'textbox');
  assert.ok(fact.excerpt.some(l=>l.includes('cell "T2"')));
  assert.equal((await read(t,html,{row:['T1']})).proof.status,'blocked');
});

test('identity comes from the approved response only if no explicit identity was provided',()=>{
  const {nativeObject}=require('../scripts/semantic.cjs');
  const step={verify:{response:{object:{value:'T2'}}}};
  assert.equal(nativeObject(step),'T2');
  assert.equal(nativeObject({...step,object_id:'T1'}),'T1');
  assert.equal(nativeObject({...step,case_binding:{object_id:'T3'}}),'T3');
});
