'use strict';
const test=require('node:test'),assert=require('node:assert/strict');
const {sourceCase}=require('../skills/explore/scripts/p1_facts.cjs');
test('the selected native read can be reopened byte-for-field from the standalone attempt',()=>{
  const step={step_id:'site',operation:'read',action:'Inspect initial result',target:'Site',expected_result:'Pending',
    result_checks:[{id:'site',area:'Result',target:'Site',expected:'Pending'}]};
  const original=sourceCase({id:'P1'},[step]);
  assert.deepStrictEqual(original,JSON.parse(JSON.stringify(original)));
  assert.deepStrictEqual(original.steps,[step]);
});

// These classification fixtures supply the selected reader's verdict in memory.
// The Python integration cases exercise the actual reader, files and CLI.
for(const route of ['explore','explore-chrome']){
  const {classify}=require('../skills/'+route+'/scripts/p1_facts.cjs');
  const action='Approve summary',condition='https://example.invalid/summary',business_object='Summary';
  const operation='click',expected_result='Approved',step_id='s',object_id='A-1';
  const target={strategy:'semantic',role:'button',name:business_object};
  const result_checks=[{id:'Status',expected:'Approved',write_level:'effective'}];
  const prior={step_id,action,operation,condition,business_object,expected_result,object_id,result_checks};
  const original={...prior,action:'click',intent:action,target,write_guard:{object:{text:object_id}}};
  const draft={...prior,step_id:'next',source_step_id:'s',...(route==='explore'?
    {operation:'aiTap',target:business_object}:{chrome:{action:'click',target,verify:{native:true}}})};
  const actual={...prior,action_actor:'chrome-devtools-mcp',action_tool:'click',dispatch_count:1,
    action_receipt_ref:'r',native_trace:{pageId:1,action_receipt_ref:'r'},status:'passed',
    write_result:{object_id,acceptance:'unknown'},results:[{result_id:'Status',status:'passed',actual:'Approved'}]};
  function check(overrides={},effective='passed'){
    const row={run_id:'R',case_id:'C',branch_id:'B',attempt_ref:'A',browser_binding:{pageId:1,url:condition},
      original_requirements:{steps:[prior]},steps:[{...actual,...overrides}]};
    const context={row,plan:[original],route:'explore-chrome',review:{},plan_sha256:'a'.repeat(64),
      qualified:new Map([['s',{ids:['Status'],effective}]])};
    return classify(draft,{steps:[prior]},context);
  }
  test(route+' retains independent page effect while withholding interface acceptance',()=>{
    const entry=check();
    assert.equal(entry.classification,'reference');
    assert.equal(entry.p0_ref.scope.native.interface,'unknown');
    assert.equal(entry.execution,'not-executed');
    for(const item of [check({},'unknown'),check({},'mismatch'),check({write_state:'write_outcome_unknown'}),
      check({write_state:'unknown'}),check({write_result:{object_id,acceptance:'conflict'}}),
      check({interface_result:{status:'failed'}}),check({write_result:{object_id:'other',acceptance:'unknown'}})]) {
      assert.equal(item.classification,'insufficient-evidence');
      assert.equal(item.unavailable,true);
    }
  });
}
