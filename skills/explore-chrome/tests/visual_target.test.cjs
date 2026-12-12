'use strict';
const assert = require('node:assert/strict');
const test = require('node:test');
const {join} = require('node:path');
const {tmpdir} = require('node:os');
const {mkdtemp,rm} = require('node:fs/promises');
const {runChromeStep} = require('../scripts/chrome_step.cjs');

const png = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aoloAAAAASUVORK5CYII=','base64');
const snapshot = 'uid=1_1 region "Drafts"\n  uid=1_2 button\nuid=1_3 region "Inbox"\n  uid=1_4 button';
const host = {source:'chrome-devtools-mcp',version:'fixture'};
const verify = {visible:{selector:'output',before_text:'Idle',text:'Updated'}};
const icon = {step_id:'open',action:'click',target:{strategy:'icon',scope:'Inbox',name:'Refresh'},
  capture_viewport:true,verify};
const match = {scope:'Inbox',name:'Refresh',count:1,x:0.5,y:0.5};

async function exercise(t,{step=icon,point=match,snap=snapshot,tools=['take_screenshot','take_snapshot','click'],
                            drift=Infinity,hit=true,owner=host,missingRead=false}={}) {
  const output = await mkdtemp(join(tmpdir(),'chrome-visual-'));
  t.after(()=>rm(output,{recursive:true,force:true}));
  let checks=0;
  const calls=[];
  const bound = {binding:{pageId:5},assertCurrent:async()=>{},
    assertBefore:async()=>missingRead?undefined:({actual:'Idle',selector:'output',verification_actor:'playwright'}),
    viewport:async()=>({width:1,height:1,dpr:1,scale:1,scrollX:0,scrollY:++checks>=drift?2:0,offsetTop:0,offsetLeft:0}),
    visualTarget:async()=>({scope:'Inbox',count:1,hit,bounds:[0,0,1,1]}),
    begin:async()=>({cancel(){},finish:async()=>({status:'passed',verification_actor:'playwright'})})};
  const call = async (tool,args)=>{
    calls.push({tool,args});
    return {ref:'local-'+calls.length,text:snap,image:png};
  };
  const row = await runChromeStep({bound,step,tools,call,output,host:owner,locateViewport:async()=>point});
  return {row,actions:calls.filter(x=>['click','click_at'].includes(x.tool))};
}

test('the scoped unnamed icon takes the current snapshot UID after visual confirmation',async t=>{
  const {row,actions}=await exercise(t);
  assert.equal(row.status,'passed');
  assert.deepEqual(actions,[{tool:'click',args:{pageId:5,uid:'1_4'}}]);
  assert.equal(row.locator.snapshot_receipt_ref,'local-2');
  assert.equal(row.visual_evidence.before.image,'open-before.png');
  assert.deepEqual(row.visual_evidence.host.tools,['take_screenshot','take_snapshot','click']);
});

test('only the closest business region owns a button in a nested snapshot',async t=>{
  const nested='  uid=1_3 region "Drafts"\n    uid=1_4 generic\n      uid=1_5 button';
  const parent='uid=1_1 region "Inbox"\n';
  // A child image's alt text can name the Inbox button in the snapshot.
  const named=parent+'  uid=1_2 button "Refresh"\n    uid=1_6 image "Refresh"\n'+nested;
  const blocked=await exercise(t,{snap:named});
  assert.deepEqual(blocked.actions,[]);
  assert.equal(blocked.row.status,'blocked');
  assert.match(blocked.row.reason,/快照/);
  for (const child of [nested,nested.replace(' "Drafts"','')]) {
    const missing=await exercise(t,{snap:parent+child});
    assert.deepEqual(missing.actions,[]);
    assert.equal(missing.row.status,'blocked');
  }
  const direct=await exercise(t,{snap:parent+nested+'\n  uid=1_7 generic\n    uid=1_8 button'});
  assert.equal(direct.row.status,'passed');
  assert.deepEqual(direct.actions,[{tool:'click',args:{pageId:5,uid:'1_8'}}]);
  assert.doesNotMatch(direct.row.locator.snapshot_excerpt,/Drafts|1_5/);
});

const viewport={...icon,target:{...icon.target,strategy:'viewport'},allow_click_at:true};

test('unresolved object, missing permission, missing original, missing tool and stale viewport all stop independently',async t=>{
  for(const [options,reason] of [
    [{step:{...viewport,allow_click_at:false}},/授权/],
    [{step:{...viewport,capture_viewport:false}},/原图/],
    [{step:viewport,point:{...match,scope:'Drafts'}},/归属/],
    [{step:viewport,point:{...match,count:2}},/归属/],
    [{step:viewport,point:{...match,x:4}},/坐标/],
    [{step:viewport,drift:2},/视口/],
    [{step:viewport},/click_at/],
    [{step:viewport,owner:{}},/来源/],
    [{step:icon,missingRead:true},/核验/],
    [{step:icon,hit:false},/遮挡/],
    [{step:icon,snap:snapshot+'\n  uid=1_5 button'},/快照/],
    [{step:icon,snap:'uid=1_1 region "Drafts"\n  uid=1_2 button'},/快照/],
    [{step:icon,drift:2},/视口/],
  ]) {
    const {row,actions}=await exercise(t,options);
    assert.deepEqual(actions,[]);
    assert.equal(row.status,'blocked');
    assert.match(row.reason,reason);
    assert.equal(row.action_tool,undefined);
    assert.ok(row.image || row.image_missing_reason);
  }
});
