'use strict';
const test=require('node:test'),assert=require('node:assert/strict');
const {readNative}=require('../scripts/interactive_native.cjs');
test('one write reads the approved native frame then a live title, keeping either gap',async()=>{
  const {pairedRead}=require('../scripts/interactive_native.cjs');
  for(const mode of ['ok','missing','unreadable','mismatch','no-title','revoked','wrong-document','failed-capture']) {
    const calls=[];
    let frozen=false,active;
    const actor={
      async captureReceipt(s){assert.deepEqual(s.result_checks,[notice]);frozen=true;calls.push('freeze');},
      async discardReceipt(){frozen=false;calls.push('discard');},
      async verify(s){
        assert.deepEqual(s.result_checks,active);
        const [c]=s.result_checks;
        const immediate=c.id==='notice';
        assert.equal(frozen,immediate);
        assert.equal(s.action_receipt_ref,'write-A');
        calls.push(c.id);
        frozen=false;
        const gap=immediate?mode==='unreadable':mode==='no-title';
        const wrong=immediate && mode==='mismatch';
        const actual=wrong?'Rejected':immediate?'Saved':'Current';
        const trace=['aiQuery','aiAssert'].map((tool,i)=>({result_id:c.id,tool,request_id:c.id+i,
          ...(immediate && {receipt_frame:{observed_at:'2026-12-01T00:00:01.000Z'}})}));
        return {object_id:'A',verification_actor:'midscene',native_trace:gap?[]:trace,results:[
          {result_id:c.id,expected:c.expected,status:gap?'unreadable':wrong?'mismatch':'passed',...(!gap&&{actual})}]};
      }
    };
    const notice={id:'notice',source:'midscene-receipt',wait:'receipt',expected:'Saved'};
    const title={id:'actual',wait:'direct',expected:'Current'};
    const step={intent:'Create',operation:'aiTap',checks:['notice','actual'],result_checks:[notice,title]};
    const row={step_id:'S',case_id:'C',branch_id:'main',object_ref:'A',actions:[{write:'save',dispatched:true,evidence:{receipt:{ref:'write-A'}}}]};
    const input={actor,step,row,attempt_ref:'a',subject:()=>'A',chrome:false,checkPermission:()=>{
      if(mode==='revoked' && calls.includes('notice'))throw Error('E_CONSENT_REVOKED');
    }};
    const pair=pairedRead(step,checks=>{active=checks;},async()=>{
      if(mode==='wrong-document' && calls.includes('notice'))throw Error('page changed');
    });
    if(mode!=='missing')await pair.capture(input);
    if(['failed-capture','missing'].includes(mode))await pair.missed(actor);
    const read=readNative({...input,pair});
    if(['revoked','wrong-document'].includes(mode)){
      await assert.rejects(read,/REVOKED|page changed/);
      assert.ok(!calls.includes('actual'));
      continue;
    }
    const [first,second]=await read;
    const skipped=['missing','failed-capture'].includes(mode);
    assert.deepEqual(calls.filter(c=>['notice','actual'].includes(c)),skipped?['actual']:['notice','actual']);
    assert.equal(first.actual,skipped||mode==='unreadable'?null:mode==='mismatch'?'Rejected':'Saved');
    assert.equal(first.passed,['ok','no-title'].includes(mode));
    assert.equal(second.actual,mode==='no-title'?null:'Current');
    assert.equal(second.passed,mode!=='no-title');
    assert.equal(row.native_readback.results.length,2);
    assert.ok(row.native_readback.native_trace.every(t=>!!t.receipt_frame===(t.result_id==='notice')));
  }
});
test('a prepared field cannot inherit an old object or a fallback with the same name',()=>{
  const {bindSubject}=require('../scripts/interactive_native.cjs');
  const spec={action_receipt_ref:'click',object_id:'A'};
  for(const [first,next] of [['A','B'],['A',null],[null,'A']]) {
    let current=first;
    const check=bindSubject({case_binding:{object_id:'A'}},()=>current);
    check(spec);
    check(structuredClone(spec));
    current=next;
    assert.throws(()=>check(spec),/NATIVE/);
  }
  assert.throws(()=>bindSubject({},()=>'B')(spec),/NATIVE/);
});
for(const chrome of [true,false]) {
  test('no synthetic second read, zero and absent values stay distinct: '+chrome,async()=>{
    let called=0;
    const actor={async verify(s){
      called++;
      assert.equal(s.attempt_id,'a');
      assert.equal(s.action_receipt_ref,'new');
      assert.equal(s.case_id,'C');
      return {verification_actor:chrome?'codex':'midscene',
        results:[{result_id:'count',expected:0,actual:0,status:'passed'}]};
    }};
    const row={case_id:'C',step_id:'S',branch_id:'main',actions:[
      {dispatched:true,evidence:{receipt:{ref:'new'}}},{dispatched:false}]};
    const step={intent:'View',operation:'click',checks:['count','label'],
      result_checks:[{id:'count',expected:0},{id:'label',expected:'B'}]};
    const input={actor,row,step,attempt_ref:'a',subject:()=>null,chrome};
    await assert.rejects(()=>readNative({...input,checkPermission:()=>{throw Error('no')}}),/no/);
    assert.equal(called,0);
    const [first,missing]=await readNative({...input,checkPermission:()=>true});
    assert.equal(called,1);
    assert.equal(first.actual,0); assert.equal(first.passed,true);
    assert.equal(missing.actual,null);assert.equal(missing.passed,false);
    assert.equal(row.native_readback.results.length,1);
  });
}

test('only the first actual Midscene action collects a change baseline',async()=>{
  const {startNative}=require('../scripts/interactive_native.cjs');
  const calls=[],baselineHandle={};
  const actor={async baseline(spec){
    assert.equal(spec.action_receipt_ref,null);
    assert.equal(spec.object_id,'row-2');
    calls.push('before');
    return baselineHandle;
  },async verify(spec,before){
    assert.equal(before,baselineHandle);
    assert.equal(spec.object_id,'row-2');
    assert.equal(spec.action_receipt_ref,'receipt');
    calls.push('after');
    return {verification_actor:'midscene',results:[{result_id:'qty',expected:2,actual:2,status:'passed'}]};
  }};
  const input={actor,step:{intent:'Increase',operation:'aiTap',checks:['qty'],
      result_checks:[{id:'qty',expected:2,area:'cart',target:'count'}]},
    row:{step_id:'q',case_id:'c',branch_id:'main',actions:[{dispatched:false,disposition:'skipped'}]},
    attempt_ref:'1',subject:()=>'row-2',checkPermission:()=>true,chrome:false};
  assert.equal(await startNative(input),undefined);
  input.step.result_checks[0].require_change=true;
  assert.equal(await startNative({...input,chrome:true}),undefined);
  await assert.rejects(startNative({...input,checkPermission:()=>{throw Error('revoked');}}),/revoked/);
  const baseline=await startNative(input);
  input.row.actions.push({dispatched:true,evidence:{receipt:{ref:'receipt'}}});
  assert.equal(await startNative(input),undefined);
  await readNative({...input,baseline});
  assert.deepEqual(calls,['before','after']);
});
