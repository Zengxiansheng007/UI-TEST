const assert = require('node:assert/strict');
const test = require('node:test');
const {join} = require('node:path');
const {tmpdir} = require('node:os');
const {mkdtemp,rm} = require('node:fs/promises');
const {runChromeStep} = require('../scripts/chrome_step.cjs');
const png = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aoloAAAAASUVORK5CYII=','base64');

test('fresh scoped snapshots select the exact named control after a redraw', async () => {
  const calls = [];
  const binding = {pageId:7,url:'http://127.0.0.1:8442/',timeOrigin:42,targetId:'tab-7'};
  const bound = {
    binding,
    assertCurrent: async () => {},
    assertTarget: async () => true,
    begin: async () => ({finish:async () => ({binding, status:'passed', verification_actor:'playwright'}),cancel:async () => {}}),
  };
  const step = {step_id:'method',action:'fill',value:'pickup',
    target:{strategy:'snapshot',selector:'#method',role:'combobox',name:'Delivery method'},
    verify:{control:{selector:'#method',label:'Delivery method',value:'pickup'}}};
  let uid = '1_15';
  const call = async (name,args) => {
    calls.push({name,args});
    return {ref:`tool/${calls.length}`,text:`uid=1_10 combobox "Delivery range" value="Choose one"\nuid=${uid} combobox "Delivery method" value="Choose one"`};
  };
  const tools = [{name:'take_snapshot',inputSchema:{properties:{selector:{}}}},'fill'];
  const first = await runChromeStep({bound,step,call,tools});
  uid = '2_23';
  const second = await runChromeStep({bound,step,call,tools});
  assert.deepEqual(calls, [
    {name:'take_snapshot',args:{pageId:7,selector:'#method'}},
    {name:'fill',args:{pageId:7,uid:'1_15',value:'pickup'}},
    {name:'take_snapshot',args:{pageId:7,selector:'#method'}},
    {name:'fill',args:{pageId:7,uid:'2_23',value:'pickup'}},
  ]);
  assert.equal(first.locator.snapshot_excerpt,'uid=1_15 combobox "Delivery method"');
  assert.equal(second.locator.snapshot_receipt_ref,'tool/3');
  assert.equal(second.action_receipt_ref,'tool/4');
});

test('a wrong coordinate is a failed page assertion with original before and failure screenshots', async t => {
  const output = await mkdtemp(join(tmpdir(),'chrome-viewport-'));
  t.after(() => rm(output,{recursive:true,force:true}));
  const calls = [];
  const binding = {pageId:7,url:'http://127.0.0.1:8442/',timeOrigin:42,targetId:'tab-7'};
  const readback = {binding,status:'failed',verification_actor:'playwright',actual_result:'Red square selected',
    page_result:{status:'failed',actual:'Red square selected'},interface_result:{status:'not-required'}};
  const bound = {binding,assertCurrent:async () => {},assertBefore:async () => ({actual:'No icon selected',selector:'#visual-result',verification_actor:'playwright'}),
    visualTarget:async()=>({scope:'Palette',count:1,hit:true,bounds:[0,0,0.5,0.5]}),
    viewport:async () => ({width:0.5,height:0.5,dpr:2,scale:1,scrollX:0,scrollY:0}),
    begin:async () => ({finish:async () => readback,cancel:async () => {}})};
  const call = async (name,args) => {
    calls.push({name,args});
    return {ref:`tool/${calls.length}`,image:name === 'take_screenshot' ? png : undefined};
  };
  const step = {step_id:'wrong-icon',action:'click',target:{strategy:'viewport',name:'Green check',scope:'Palette'},allow_click_at:true,capture_viewport:true,
    verify:{visible:{selector:'#visual-result',before_text:'No icon selected',text:'Green check selected'}}};
  const row = await runChromeStep({bound,step,call,tools:['take_screenshot','click_at'],output,
    host:{source:'chrome-devtools-mcp',version:'fixture'},
    locateViewport:async () => ({x:0.5,y:0.5,scope:'Palette',name:'Green check',count:1})});
  assert.equal(row.status,'failed');
  assert.equal(row.locator.viewport_image,'wrong-icon-before.png');
  assert.equal(row.locator.viewport_receipt_ref,'tool/1');
  assert.equal(row.action_receipt_ref,'tool/2');
  assert.equal(row.image,'wrong-icon-failure.png');
  assert.equal(row.image_receipt_ref,'tool/3');
  assert.deepEqual(calls[1],{name:'click_at',args:{pageId:7,x:0.25,y:0.25}});
  assert.equal(row.readback.page_result.actual,'Red square selected');
});

test('missing coordinate capability stays blocked with a concrete missing-image reason', async () => {
  const step = {step_id:'icon',action:'click',capture_viewport:true,allow_click_at:true,
    target:{strategy:'viewport',scope:'Palette',name:'Green check'},
    verify:{visible:{selector:'output',before_text:'Idle',text:'Green'}}};
  const bound = {binding:{pageId:7},assertBefore:async()=>({actual:'Idle',verification_actor:'playwright',selector:'output'})};
  const row = await runChromeStep({bound,step,tools:[],host:{source:'chrome-devtools-mcp',version:'fixture'},
    call:async () => assert.fail('unavailable MCP was called')});
  assert.equal(row.status,'blocked');
  assert.equal(row.image_missing_reason,'宿主未提供 take_screenshot');
  assert.equal(row.action_tool,undefined);
  assert.match(row.reason,/click_at/);
  assert.deepEqual(row.visual_evidence.host.tools,[]);
  assert.equal(row.missing_capability,'click_at');
});

test('a missing visible target never dispatches and an unconfirmed write is attempted once', async () => {
  const binding = {pageId:7};
  const steps = [];
  let cancelled = 0;
  const bound = {binding,assertCurrent:async () => {},assertTarget:async target => target.selector !== '#missing',
    begin:async () => ({finish:async () => assert.fail('no confirmed write'),cancel:async () => { cancelled++; }})};
  const call = async name => {
    steps.push(name);
    if (name === 'fill') throw new Error('Connection closed after dispatch');
    return {ref:'tool/1',text:'uid=1_15 combobox "Delivery method" value="Choose one"'};
  };
  const step = {step_id:'write-method',action:'fill',value:'Pickup',verify:{},
    target:{strategy:'snapshot',selector:'#method',role:'combobox',name:'Delivery method'}};
  const tools = ['take_snapshot','fill'];
  const absent = await runChromeStep({bound,step:{...step,target:{...step.target,selector:'#missing'}},call,tools});
  assert.deepEqual(steps,[]);
  assert.equal(absent.status,'blocked');
  assert.equal(absent.image_missing_reason,'本步视口原图未获授权');
  const unknown = await runChromeStep({bound,step,call,tools});
  assert.equal(unknown.status,'unknown');
  assert.deepEqual(steps,['take_snapshot','fill']);
  assert.equal(cancelled,1);
});

for (const status of ['passed', 'failed']) {
  for (const transition of ['after readback', 'during capture']) {
    test(`a second navigation ${transition} cannot supply the ${status} step image`, async t => {
      const output = await mkdtemp(join(tmpdir(),'chrome-page-change-'));
      t.after(() => rm(output,{recursive:true,force:true}));
      const binding = {pageId:7,url:'http://127.0.0.1:8442/',timeOrigin:42,targetId:'tab-7'};
      let document = binding.url;
      let current = document;
      let screenshotCalls = 0;
      const bound = {binding, assertTarget:async () => true,
        async assertCurrent({afterAction = false} = {}) {
          if (document !== current && !afterAction) throw new Error('E_CHROME_PAGE_CHANGED');
          current = document;
        },
        begin:async () => ({async finish() {
          await bound.assertCurrent({afterAction:true});
          if (transition === 'after readback') document = binding.url + 'other';
          return {binding,status,actual_result:'Independent readback'};
        }, cancel:async () => {}})};
      const step = {step_id:'open',action:'click',capture_viewport:true,
        target:{strategy:'snapshot',selector:'#open',role:'button',name:'Open'},verify:{}};
      const call = async name => {
        if (name === 'take_snapshot') return {ref:'snapshot',text:'uid=1_1 button "Open"'};
        if (name === 'click') {
          document = binding.url + 'details';
          return {ref:'click'};
        }
        screenshotCalls++;
        if (transition === 'during capture') document = binding.url + 'other';
        return {ref:'image', image:png};
      };
      const row = await runChromeStep({bound,step,call,tools:['take_snapshot','click','take_screenshot'],output});
      assert.equal(row.status,status);
      assert.equal(row.action_receipt_ref,'click');
      assert.equal(row.readback.actual_result,'Independent readback');
      assert.equal(row.image,undefined);
      assert.equal(row.image_missing_reason,'原业务标签页或授权页面已无法确认');
      assert.equal(screenshotCalls,transition === 'during capture' ? 1 : 0);
    });
  }
}


test('ambiguity preserves candidate identities without dispatching the business action', async () => {
  const bound = {binding:{pageId:7},assertCurrent:async () => {},assertTarget:async () => true};
  const step = {step_id:'send',action:'click',verify:{},
    target:{strategy:'snapshot',selector:'#queue',role:'button',name:'Send'}};
  const calls = [];
  const call = async name => {
    calls.push(name);
    return {ref:'snapshot-1',text:'uid=1_2 button "Send"\nuid=1_3 button "Send"\nuid=1_4 button "Other"'};
  };
  const row = await runChromeStep({bound,step,call,tools:['take_snapshot','click']});
  assert.deepEqual(calls,['take_snapshot']);
  assert.equal(row.status,'blocked');
  assert.deepEqual(row.candidates,['uid=1_2 button "Send"', 'uid=1_3 button "Send"']);
  assert.equal(row.candidate_receipt_ref,'snapshot-1');
  assert.equal(row.action_tool,undefined);
});

test('the host can confirm zero dispatch without losing the tool receipt', async () => {
  const bound = {binding:{pageId:7},assertCurrent:async () => {},assertTarget:async () => true,
    begin:async () => ({cancel:async () => {}})};
  const step = {step_id:'send',action:'click',verify:{},
    target:{strategy:'snapshot',selector:'#queue',role:'button',name:'Send'}};
  const call = async name => name === 'take_snapshot'
    ? {ref:'snapshot-1',text:'uid=1_2 button "Send"'}
    : {ref:'declined-2',outcome:'not-dispatched'};
  const row = await runChromeStep({bound,step,call,tools:['take_snapshot','click']});
  assert.equal(row.status,'blocked');
  assert.equal(row.action_receipt_ref,'declined-2');
  assert.equal(row.dispatch_outcome,'not-dispatched');
});
