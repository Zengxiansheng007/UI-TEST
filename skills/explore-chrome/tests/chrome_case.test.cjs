const {test} = require('node:test');
const assert = require('node:assert/strict');
const {sample} = require('./read_fixture.cjs');

test('a verified display mismatch keeps the failure and reads the authorized detail',async () => {
  const {receipt,actions} = await sample('middle');
  assert.deepEqual(actions,['#title','#format','#details']);
  assert.deepEqual(receipt.steps.map(row=>row.status),['passed','failed','passed']);
  assert.ok(receipt.steps[1].image_missing_reason);
  assert.equal(receipt.steps[2].readback.page_result.actual,'Expected details');
});

for (const scenario of ['lost','stop']) {
  test('no dispatch after '+scenario,async () => {
    const {receipt,actions} = await sample(scenario);
    assert.deepEqual(actions,['#title','#format']);
    assert.match(receipt.reason,/details/);
  });
}

test('a first object mismatch leaves a verified candidate without a business dispatch',async () => {
  const {receipt,actions} = await sample('wrong');
  assert.deepEqual(actions,[]);
  assert.equal(receipt.steps[0].guard_before.actual,'T-01');
  assert.equal(receipt.steps[0].status,'blocked');
  assert.ok(receipt.steps[0].image_missing_reason);
  assert.equal(receipt.steps[0].action_tool,undefined);
});

test('a stop before the first check leaves no attempted step or page binding',async () => {
  const {receipt,actions} = await sample('early');
  assert.deepEqual(actions,[]);
  assert.deepEqual(receipt.steps,[]);
  assert.equal(receipt.binding,undefined);
});

test('only zero alpha makes text transparent, never a zero blue channel',t=>{
  const {inspectPresentation}=require('../scripts/presentation.cjs');
  const node={innerText:'X',checkVisibility:()=>true};
  const rect={x:1,y:1,left:1,top:1,right:5,bottom:5,width:4,height:4};
  let color, hit=node;
  const doc={querySelectorAll:()=>[node],elementFromPoint:()=>hit,
    createRange:()=>({setStart(){},setEnd(){},getClientRects:()=>[rect]}),
    createTreeWalker:()=>{
      const parts=[{data:'X',parentElement:node}];
      return {nextNode:()=>parts.shift()};
    }};
  const globals={document:doc,NodeFilter:{SHOW_TEXT:4},innerWidth:30,innerHeight:30,
    getComputedStyle:()=>({color,opacity:'1',backgroundColor:'rgb(0, 0, 0)',overflowX:'visible',overflowY:'visible'})};
  for (const [key,value] of Object.entries(globals)){
    const previous=Object.getOwnPropertyDescriptor(globalThis,key);
    globalThis[key]=value;
    t.after(()=>{if(previous)Object.defineProperty(globalThis,key,previous);else delete globalThis[key];});
  }
  const inspect=()=>inspectPresentation({visible:{selector:'#value'},request:{readable:true}});
  for(const [css,transparent] of [['rgb(0, 0, 0)',0],['rgb(255, 120, 0)',0],
    ['rgba(0, 0, 0, 0.5)',0],['rgba(100, 120, 140, 0)',1],['color(srgb 1 0 0 / 0)',1]]){
    color=css;
    assert.equal(inspect().transparent,transparent,css);
  }
  color='rgb(0, 0, 0)';
  hit={contains:()=>false};
  assert.equal(inspect().obscured,1);
});
