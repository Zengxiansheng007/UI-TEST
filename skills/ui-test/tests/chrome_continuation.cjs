'use strict';
const assert=require('node:assert/strict');
const {resume,verified}=require('../scripts/chrome_continuation.cjs');
const {readChecks,claimWrite}=require('../scripts/interactive.cjs');
const {effectGuard}=require('../scripts/effect_guard.cjs');
const fs=require('node:fs');
const h=JSON.parse(fs.readFileSync(process.argv[2]));
const plan=JSON.parse(fs.readFileSync(h.plan));
const step=plan.cases[1].steps[0];
const action={...step.actions.at(-1),step_id:step.step_id};
const code=/CHROME_CONTINUATION/;
async function test(){
  const prior=verified(h);
  assert.equal(prior.identity,'10');
  assert.equal(prior.object_id,'025');
  const page={url:()=>url,isClosed:()=>false};
  let url='https://example.invalid/#/list',href='#/edit?id=0250',form=false;
  let account='Tester',title='Object 025',bound=true;
  const area={page:()=>page,count:()=>1,isVisible:()=>true,locator:()=>({and:()=>({count:()=>bound?1:0})})};
  const field=expected=>({source:'synthetic row',kind:'text',expected,
    locator:{page:()=>page,count:()=>1,isVisible:()=>true,innerText:()=>expected,getAttribute:()=>href}});
  const host={subject:()=>prior.subject,continuationFields:()=>({
    area,account:field(account),object:field(title),identity:field('10'),
    object_id:{...field('025'),kind:form?'page-hash':'attribute',attribute:'href'}}),
    effectFields:()=>({object:{...field('Object 025'),ref:prior.object},
      account:{...field('Tester'),ref:'operator'},state:field('Ready')})};
  const poc={clean:async()=>{}},validate=async()=>{};
  const gate=resume(h,host,page,poc,readChecks,validate,{},prior);
  const row={object_ref:'Object 025',actions:[{dispatched:true}],step_id:'lookup'};
  assert.throws(()=>gate.checkBefore(row,step),code);
  await assert.rejects(gate.observe(row,{actions:[]}),code);
  href='https://other.invalid/#/edit?id=025';
  await assert.rejects(gate.observe(row,{actions:[]}),code);
  href='/edit?id=025';
  bound=false;
  await assert.rejects(gate.observe(row,{actions:[]}),code);
  bound=true;
  account='Other';
  await assert.rejects(gate.observe(row,{actions:[]}),code);
  account='Tester';
  await gate.observe(row,{actions:[]});
  const open={kind:'click',step_id:'enter',id:'edit'};
  const state={url,timeOrigin:2};
  const choose=(id='025',name='Object 025')=>gate.editNavigation(open,state,{
    ref:'view',text:'uid=1_0 row "Item"\n  uid=1_1 cell "'+name+'"\n  uid=1_2 cell "10"\n  uid=1_3 link "Edit" url="https://example.invalid/edit?id='+id+'"'
  },'1_3');
  await assert.rejects(choose('0250'),code);
  await assert.rejects(choose('025','Other'),code);
  const arrival=await choose();
  assert.throws(()=>arrival({url:'https://example.invalid/edit?id=2',timeOrigin:3}),code);
  form=true;
  url='https://example.invalid/#/edit?id=025&id=42';
  await assert.rejects(gate.observe(row,{actions:[]}),code);
  url='https://example.invalid/#/edit?type=edit&id=025';
  arrival({url,timeOrigin:3});
  row.step_id='enter';
  row.actions=[{id:'edit',dispatched:true,evidence:{snapshot_ref:'view',uid:'1_3'}}];
  title='Other';
  await assert.rejects(gate.observe(row,{actions:[]}),code);
  title='Object 025';
  await gate.observe(row,{actions:[]});
  gate.checkBefore(row,step);
  const guard=effectGuard({handoff:h,host,page,readChecks,poc,validate,plan});
  const proof=await guard.verify(row,step,action,'before');
  assert.throws(()=>claimWrite(h,action,'Other',proof),/WRITE_PRECONDITION/);
  claimWrite(h,action,prior.subject,proof);
  assert.throws(()=>claimWrite(h,action,prior.subject,proof),/EFFECT_SPENT/);
}
test().catch(err=>{console.error(err);process.exitCode=1;});
