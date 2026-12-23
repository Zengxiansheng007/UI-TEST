'use strict';
const assert=require('node:assert/strict');
const test=require('node:test');
const {samePeers,validPeers}=require('../scripts/original_peers.cjs');
const target={title:'Old',type:'A',source:'N',published:'Before',region:'East'};
const original={title:'Old',complete:true,ids:['2','3'],rows:[{...target,type:'B'},{...target,source:'S'}]};
const expected={...target};
test('compare every peer by stable id, without relying on order',()=>{
 assert.ok(validPeers(original,'1','Old',expected));
 assert.ok(samePeers(original,{...original,ids:['3','2'],rows:[...original.rows].reverse()}));
 for(const patch of [{ids:['3','2']},{ids:['3','3']},{ids:['1','2']},{ids:['7','2']},
   {rows:[target,original.rows[1]]},{rows:[{...original.rows[0],published:'Changed'},original.rows[1]]}]){
   assert.equal(samePeers(original,{...original,...patch}),false);
 }
});
test('old title must exclude the subject and indistinguishable records',()=>{
 for(const patch of [{ids:['2','1']},{ids:['2','2']},{title:'Other'},{complete:false},
    {rows:[target,original.rows[1]]},{rows:[{...target,published:'Changed'},original.rows[1]]}])
   assert.equal(validPeers({...original,...patch},'1','Old',expected),false);
});

test('same-run Chrome observation binds full visible subject even with a dynamic title',()=>{
 const {track,selected}=require('../scripts/visible_identity.cjs');
 const common={run_id:'run',stage:'explore-chrome',plan_sha256:'plan',request_sha256:'packet',
   binding:{pageId:9,targetId:'current'},object_ref:'Old'};
 const prior=track(null,{...common,sequence:1},{effect:'create'},'1','Old',
   {queries:[{title:'Old',ids:['1'],rows:[target]}]});
 const query={...common,step_id:'find',sequence:2,native_readback:{verification_actor:'codex'},
    checks:[{actor:'codex',kind:'native',phase:'after',passed:true,actual:'Old',expected:'Ol'}],
    actions:[{dispatched:true,evidence:{actor:'chrome-devtools-mcp',receipt:{ref:'find-click'}}}]};
 const selection={run_id:'run',step_id:'find',operation_ref:'find-click',complete:true,ids:['1'],rows:[target]};
 const verify=q=>selected(prior,{...common,sequence:3},q,{object:{actual:'Old'},identity:{actual:'Before',selection}},'1');
 assert.ok(verify(query));
 for(const change of [{run_id:'other'},{sequence:4},{actions:[]},{binding:{pageId:8}},
    {checks:[{...query.checks[0],actual:'Another'}]},{native_readback:{verification_actor:'midscene'}}])
   assert.equal(verify({...query,...change}),false);
});
