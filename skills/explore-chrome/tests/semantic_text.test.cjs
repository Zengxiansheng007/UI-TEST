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
  parent.ownerDocument=doc;
  parent.getBoundingClientRect=()=>rect;
  parent.childNodes=duplicate?[leaf,{nodeType:3,textContent:'Second'}]:[leaf];
  return leaf;
}
async function probe(node,anchor){
  const binding={pageId:2,url:'local',timeOrigin:6};
  return checkHit(async(method,args)=>{
    assert.equal(method,'evaluate_script');
    const hit=Function('location','performance','return ('+args.function+')')({href:'local'},{timeOrigin:6});
    return {ref:'receipt',text:JSON.stringify(hit(node))};
  },binding,'4_7',anchor);
}
test('one visible text target uses its own line box',async()=>{
  assert.equal(await probe(textTarget()),'receipt');
});
test('a covered, disabled, detached, ambiguous or invisible text target cannot be dispatched',async()=>{
  for(const mode of [{disabled:true},{covered:true},{visible:false},{fragments:2},{duplicate:true}])
    await assert.rejects(probe(textTarget(mode)));
  await assert.rejects(probe({...textTarget(),isConnected:false}));
});

for(const role of ['text','StaticText']){
  test(role+' can resolve to an element but must still identify exactly one visible text fragment',async()=>{
    const anchor={uid:'4_7',role,name:'Second'};
    const leaf=textTarget();
    assert.equal(await probe(leaf.parentElement,anchor),'receipt');
    assert.equal(await probe(leaf,anchor),'receipt');
    for(const mode of [{fragments:2},{fragments:0},{duplicate:true},{disabled:true},{visible:false},{covered:true}])
      await assert.rejects(probe(textTarget(mode).parentElement,anchor),/E_CHROME_NATIVE/);
    for(const node of [leaf,leaf.parentElement]){
      for(const patch of [{uid:'other'},{name:'Old'},{name:''}])
        await assert.rejects(probe(node,{...anchor,...patch}),/E_CHROME_NATIVE/);
    }
    const mixed=textTarget().parentElement;
    mixed.childNodes.push({nodeType:1,textContent:'',matches:()=>true});
    await assert.rejects(probe(mixed,anchor),/E_CHROME_NATIVE/);
    mixed.childNodes=[{nodeType:1,textContent:'Second'}];
    await assert.rejects(probe(mixed,anchor),/E_CHROME_NATIVE/);
  });
}
test('regular buttons keep element geometry, while quoted names are literal data',async()=>{
  const button=textTarget({fragments:2}).parentElement;
  assert.equal(await probe(button,{uid:'4_7',role:'button',name:'Second'}),'receipt');
  const item=textTarget();
  item.textContent='A "quote" \\ test \u2028 文字';
  assert.equal(await probe(item.parentElement,{uid:'4_7',role:'text',name:item.textContent}),'receipt');
});
test('interactive dispatch checks a quoted element on the latest snapshot, including duplicate scope',async()=>{
  const {createInteractiveActor}=require('../scripts/interactive.cjs');
  for(const mode of ['wrapped','duplicate','unique','stale','button']){
    let revision=0,hits=0,clicks=0;
    const identity={url:'local',timeOrigin:6};
    const actor=createInteractiveActor({page:{evaluate:async()=>identity,isClosed:()=>false},pageId:2,
      runId:'fixture',tools:['evaluate_script','take_snapshot','click'],host:{source:'chrome-devtools-mcp'},
      beforeVerify:()=>true,beforeDispatch:()=>true,chooseTarget:()=>({uid:revision+'_1',basis:'current area'}),
      call:async(tool,args)=>{
        if(tool==='take_snapshot'){
          const i=++revision;
          const role=mode==='button'?'button ':'';
          const duplicate=mode==='duplicate'?'\n  uid='+i+'_2 "Second"':'';
          return {ref:'view-'+i,text:'uid='+i+'_0 region "One"\n  uid='+i+'_1 '+role+'"Second"'+duplicate};
        }
        if(tool==='click'){clicks++;return {ref:'click'};}
        if(!args.args)return {ref:'page',text:JSON.stringify(identity)};
        hits++;
        assert.deepEqual(args.args,['2_1']);
        const leaf=textTarget({fragments:['wrapped','button'].includes(mode)?2:1});
        if(mode==='stale')leaf.textContent='Changed';
        const hit=Function('location','performance','return ('+args.function+')')({href:'local'},{timeOrigin:6});
        return {ref:'test-hit',text:JSON.stringify(hit(leaf.parentElement))};
      }});
    await actor.ready();
    const act=actor.act({id:'test',kind:'click',intent:'Pick current item'});
    const allowed=['unique','button'].includes(mode);
    if(allowed)await act;
    else await assert.rejects(act,mode==='duplicate'?/E_CHROME_INTERACTIVE_TARGET/:/E_CHROME_INTERACTIVE_BLOCKED/);
    assert.equal(hits,mode==='duplicate'?0:1);
    assert.equal(clicks,allowed?1:0);
  }
});
