'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
const {effectGuard}=require('../scripts/effect_guard.cjs');
const {readChecks}=require('../scripts/interactive.cjs');

test('independent linked object read preserves a single complete name/ID cell',async()=>{
  const subject='Task 007',page={url:()=> 'https://example.invalid/'};
  const scope={entry:page.url(),effect:'submit',count:1,environment:'test',object:'current',account:'creator',recipients:'personal'};
  const action={id:'submit',write:'submit'},step={step_id:'A',actions:[action],effect_guard:{state:'ready'},permission:scope};
  const handoff={model_decision:{decisions:[{step_id:'A',allowed:true,scope}]},scope:{environment:'test',writes:['submit']}};
  async function verify(actual,{count=1,identifier='017',delimiter='/',name=subject}={}){
    const field=(key,expected,raw=expected,n=1)=>({kind:'text',expected,ref:scope[key],source:'visible sample',
      locator:{page:()=>page,count:async()=>n,isVisible:async()=>true,innerText:async()=>raw}});
    const host={subject:()=>subject,effectFields:async({phase})=>phase==='before'?{
      object:field('object',subject),account:field('account','Creator'),state:field('state','ready'),
      recipients:field('recipients','Group')}:{
        object:{...field('object',name,actual,count),name_id:{delimiter,identifier}},
        identity:field('identity','10:05')}};
    const row={object_ref:subject};
    const guard=effectGuard({handoff,host,page,plan:{linked_call:{}},readChecks,validate:async()=>{}});
    await guard.verify(row,step,action,'before');guard.claim('submit');
    return guard.verify(row,step,action,'after');
  }
  const proof=await verify('Task 007/017');
  assert.equal(proof.fields.object.actual,'Task 007/017');
  assert.equal(proof.fields.object.expected,'Task 007/017');
  assert.deepEqual(proof.fields.object.name_id,{name:subject,delimiter:'/',identifier:'017'});
  assert.equal(proof.fields.object.actor,'playwright');
  for(const text of ['Other Task 007/017','Task 0078/017','Task 007/17','Task 007/0170','Task 007/017/018',
    '/017','Task 007/017\n',' Task 007/017','Task 007/','Task 007','Task 007\n/017','Task 007/017\nTask 007/017'])
    await assert.rejects(verify(text),/E_INTERACTIVE_EFFECT_/);
  for(const opts of [{name:''},{identifier:''},{identifier:'A'},{identifier:'017\n'},{count:2},{count:0},{delimiter:'-'}])
    await assert.rejects(verify('Task 007/017',opts),/E_INTERACTIVE_EFFECT_/);
  await assert.rejects(verify('Task 007',{identifier:'bad'}),/E_INTERACTIVE_EFFECT_/);
});
