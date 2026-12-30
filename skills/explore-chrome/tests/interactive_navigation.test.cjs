'use strict';
const assert=require('node:assert/strict');
const test=require('node:test');
const {createInteractiveActor}=require('../scripts/interactive.cjs');

function scenario(change={}) {
  const pageId=2, events=[];
  const project=require('node:fs').mkdtempSync(require('node:path').join(require('node:os').tmpdir(),'navigation-'));
  const pageState={url:'https://example.invalid/app/#/menu',timeOrigin:940};
  const settings={
    pageId,runId:'fixture',project,output:project,
    host:{source:'chrome-devtools-mcp',version:'fixture'},
    page:{evaluate:async()=>({...pageState}),isClosed:()=>false},
    tools:['click','take_snapshot','evaluate_script'],
    beforeDispatch:async()=>true,beforeVerify:async()=>true,
    chooseTarget:async()=>({uid:'1_2',basis:'Unique reports item in navigation'}),
    navigationHash:({actionId,stepId,fromHash})=>actionId==='open'&&stepId==='nav'&&fromHash==='#/menu'?'#/reports':undefined,
    reviewSnapshot:async({snapshot})=>({snapshot:snapshot.ref,pageId,step:'nav',id:'list',
      uids:['2_2'],basis:'Current reports heading',observed:'Reports',verdict:'confirmed'}),
    async call(name,args) {
      assert.equal(args.pageId,pageId);
      events.push(name);
      const ref='event-'+events.length;
      if(name==='evaluate_script'&&events.includes('click')&&change.wrongPage)return {ref,pageId:99,text:JSON.stringify(pageState)};
      if(name==='evaluate_script')return {ref,text:JSON.stringify({...pageState,...(args.args&&{clear:true})})};
      if(name==='take_snapshot')return {ref,text:events.includes('click')?'uid=2_2 heading "Reports"':'uid=1_2 button "Reports"'};
      if(name==='click'){
        pageState.url='https://example.invalid/app/#/reports';
        return {ref,outcome:'dispatched',pageId,uid:'1_2'};
      }
    },
    ...change
  };
  const actor=createInteractiveActor(settings);
  const go=async(action={})=>{
    await actor.ready();
    const evidence=await actor.act({id:'open',step_id:'nav',kind:'click',intent:'Open reports',...action});
    return {step_id:'nav',case_id:'case',branch_id:'main',attempt_id:'one',operation:'click',
      action_receipt_ref:evidence.receipt.ref,
      result_checks:[{id:'list',area:'Reports',target:'Heading',expected:'Reports',source:'codex-snapshot',wait:'direct'}]};
  };
  return {actor,events,pageState,go};
}
test('an approved in-document navigation reads the destination via the same page after its click',async()=>{
  const {actor,events,go}=scenario();
  const result=await actor.verify(await go());
  assert.equal(result.results[0].status,'passed');
  assert.equal(events.filter(n=>n==='click').length,1);
});
for(const mode of ['unchanged','replaced-document','mcp-drift','wrong-path','wrong-destination','other-origin','search-change','missing-authorization','before-click','review-drift','revoked','wrong-page-id','wrong-step','wrong-receipt']){
  test('document guard for navigation: '+mode,async()=>{
    const setup={wrongPage:mode==='wrong-page-id'};
    if(mode==='missing-authorization'||mode==='unchanged')setup.navigationHash=undefined;
    if(mode==='before-click')setup.beforeDispatch=()=>{pageState.url='https://example.invalid/app/#/reports';};
    if(mode==='mcp-drift')setup.page={evaluate:async()=>({...pageState,...(events.includes('click')&&{url:'https://example.invalid/app/#/other'})}),isClosed:()=>false};
    if(mode==='revoked')setup.beforeVerify=()=>false;
    if(mode==='review-drift')setup.reviewSnapshot=()=>{pageState.url='https://example.invalid/app/#/other';return {};};
    const {actor,events,go,pageState}=scenario(setup);
    if(mode==='before-click'){
      await assert.rejects(go(),{message:'E_CHROME_INTERACTIVE_PAGE'});
      assert.equal(events.includes('click'),false);return;
    }
    const spec=await go();
    if(mode==='unchanged')pageState.url='https://example.invalid/app/#/menu';
    if(mode==='replaced-document')pageState.timeOrigin++;
    if(mode==='wrong-path')pageState.url='https://example.invalid/other/#/reports';
    if(mode==='wrong-destination')pageState.url='https://example.invalid/app/#/other';
    if(mode==='other-origin')pageState.url='https://other.invalid/app/#/reports';
    if(mode==='search-change')pageState.url='https://example.invalid/app/?switch=1#/reports';
    if(mode==='wrong-step')spec.step_id='other';
    if(mode==='wrong-receipt')spec.action_receipt_ref='other';
    if(mode==='unchanged')assert.equal((await actor.verify(spec)).results[0].status,'passed');
    else {
      const message=mode==='revoked'?'E_CHROME_INTERACTIVE_DENIED':
        mode==='wrong-receipt'?'E_CHROME_INTERACTIVE_ASSERTION':'E_CHROME_INTERACTIVE_PAGE';
      await assert.rejects(actor.verify(spec),{message});
    }
    assert.equal(events.filter(n=>n==='click').length,1);
  });
}

test('a guarded submit still requires its own exact destination and is dispatched only once',async()=>{
  const {actor,events,go}=scenario({navigationHash:({write})=>write==='create'?'#/reports':undefined});
  const spec=await go({write:'create'});
  assert.equal((await actor.verify({...spec,operation:'submit'})).status,'passed');
  await assert.rejects(actor.verify(spec),{message:'E_CHROME_INTERACTIVE_ASSERTION'});
  assert.equal(events.filter(e=>e==='click').length,1);
});
test('receipt collection stays on the original page, even with navigation enabled',async()=>{
  const {actor,go}=scenario();
  const spec=await go({write:'remove'});
  spec.result_checks[0].wait='receipt';
  await assert.rejects(actor.captureReceipt(spec),{message:'E_CHROME_INTERACTIVE_PAGE'});
});
test('a destination change while checking permission cannot receive a snapshot',async()=>{
  const {actor,go,pageState,events}=scenario({beforeVerify:()=>{pageState.url='https://example.invalid/app/#/other';return true;}});
  const spec=await go();
  const count=events.filter(e=>e==='take_snapshot').length;
  await assert.rejects(actor.verify(spec),{message:'E_CHROME_INTERACTIVE_PAGE'});
  assert.equal(events.filter(e=>e==='take_snapshot').length,count);
});
test('navigation cannot advance to another action from a wrong destination',async()=>{
  const {actor,go,pageState,events}=scenario();
  await go();
  pageState.url='https://example.invalid/app/#/other';
  const count=events.length;
  await assert.rejects(actor.act({id:'next',kind:'click',step_id:'nav',intent:'Continue'}),{message:'E_CHROME_INTERACTIVE_PAGE'});
  assert(!events.slice(count).includes('take_snapshot'));
});
for(const hash of [true,'#','/reports','https://example.invalid/app/#/reports','#/reports#ignored','#/reports ']){
  test('invalid navigation declaration stops before a click: '+hash,async()=>{
    const {go,events}=scenario({navigationHash:()=>hash});
    await assert.rejects(go(),{message:'E_CHROME_INTERACTIVE_PAGE'});
    assert(!events.includes('click'));
  });
}
test('a read cannot consume an unfinished navigation without its click receipt',async()=>{
  const {actor,go}=scenario();
  const spec=await go();
  await assert.rejects(actor.verify({...spec,operation:'read',action_receipt_ref:null}),{message:'E_CHROME_INTERACTIVE_PAGE'});
});
