const assert = require('node:assert/strict');
const test = require('node:test');
const {join} = require('node:path');
const {tmpdir} = require('node:os');
const {mkdtemp,rm} = require('node:fs/promises');
const {runChromeStep} = require('../scripts/chrome_step.cjs');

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
  const png = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aoloAAAAASUVORK5CYII=','base64');
  const binding = {pageId:7,url:'http://127.0.0.1:8442/',timeOrigin:42,targetId:'tab-7'};
  const readback = {binding,status:'failed',verification_actor:'playwright',actual_result:'Red square selected',
    page_result:{status:'failed',actual:'Red square selected'},interface_result:{status:'not-required'}};
  const bound = {binding,assertCurrent:async () => {},assertBefore:async () => ({actual:'No icon selected'}),
    viewport:async () => ({width:0.5,height:0.5,dpr:2,scale:1,scrollX:0,scrollY:0}),
    begin:async () => ({finish:async () => readback,cancel:async () => {}})};
  const call = async (name,args) => {
    calls.push({name,args});
    return {ref:`tool/${calls.length}`,image:name === 'take_screenshot' ? png : undefined};
  };
  const step = {step_id:'wrong-icon',action:'click',target:{strategy:'viewport'},capture_viewport:true,
    verify:{visible:{selector:'#visual-result',before_text:'No icon selected',text:'Green check selected'}}};
  const row = await runChromeStep({bound,step,call,tools:['take_screenshot','click_at'],output,
    locateViewport:async () => ({x:0.5,y:0.5})});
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
  const step = {step_id:'icon',action:'click',capture_viewport:true,target:{strategy:'viewport'}};
  const row = await runChromeStep({bound:{binding:{pageId:7}},step,tools:[],
    call:async () => assert.fail('unavailable MCP was called')});
  assert.deepEqual(row,{step_id:'icon',status:'blocked',reason:'宿主未提供 click_at',
    image_missing_reason:'宿主未提供 take_screenshot'});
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
