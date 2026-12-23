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
