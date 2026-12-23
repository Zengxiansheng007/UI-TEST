'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const {checkHit}=require('../scripts/semantic.cjs');

function textTarget({disabled=false,covered=false,visible=true,fragments=1,duplicate=false}={}){
  const rect={left:3,right:15,top:4,bottom:12,width:12,height:8};
  let selected;
  const parent={nodeType:1,isConnected:true,checkVisibility:()=>visible,
    matches:()=>false,closest:()=>disabled?{}:null,contains:n=>n===parent};
  const doc={elementFromPoint:(x,y)=>x===9&&y===8&&!covered?parent:{},
    createRange:()=>({selectNodeContents(n){selected=n;},
      getClientRects(){return Array(fragments).fill(selected===leaf?rect:{});}})};
  const leaf={nodeType:3,parentElement:parent,isConnected:true,ownerDocument:doc,textContent:'Second'};
  parent.childNodes=duplicate?[leaf,{nodeType:3,textContent:'Second'}]:[leaf];
  return leaf;
}
async function probe(node){
  const binding={pageId:2,url:'local',timeOrigin:6};
  return checkHit(async(method,args)=>{
    assert.equal(method,'evaluate_script');
    const hit=Function('location','performance','return ('+args.function+')')({href:'local'},{timeOrigin:6});
    return {ref:'receipt',text:JSON.stringify(hit(node))};
  },binding,'4_7');
}
test('one visible text target uses its own line box',async()=>{
  assert.equal(await probe(textTarget()),'receipt');
});
test('a covered, disabled, detached, ambiguous or invisible text target cannot be dispatched',async()=>{
  for(const mode of [{disabled:true},{covered:true},{visible:false},{fragments:2},{duplicate:true}])
    await assert.rejects(probe(textTarget(mode)));
  await assert.rejects(probe({...textTarget(),isConnected:false}));
});
