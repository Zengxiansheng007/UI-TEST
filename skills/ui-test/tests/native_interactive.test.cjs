'use strict';
const test=require('node:test'),assert=require('node:assert/strict');
const {readNative}=require('../scripts/interactive_native.cjs');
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
