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
