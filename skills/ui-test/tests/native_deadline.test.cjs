'use strict';
const assert=require('node:assert/strict');
const {EventEmitter}=require('node:events');
const {test}=require('node:test');
const {setTimeout:delay}=require('node:timers/promises');
const {beginSignals}=require('../scripts/observer/technical.cjs');

function fixture() {
  const page=new EventEmitter(),pending=new WeakMap();
  page.mainFrame=()=>page;
  const document={url:'https://example.invalid/',timeOrigin:1};
  const spec={native:true,write:{level:'accepted'},response:{method:'POST',origin:new URL(document.url).origin,
    pathname:'/save',timeoutMs:100,object:{source:'json',key:'task',value:'T2'},
    business:{key:'accepted',value:true}}};
  const stop=beginSignals(page,page,spec,pending,document);
  function request(){
    const req={url:()=>document.url+'save',method:()=>'POST',frame:()=>page,
      redirectedFrom:()=>null,postData:()=>JSON.stringify({task:'T2'})};
    page.emit('request',req);
    return req;
  }
  function reply(req){
    page.emit('response',{request:()=>req,status:()=>200,ok:()=>true,json:async()=>({task:'T2',accepted:true})});
    page.emit('requestfinished',req);
  }
  return {page,pending,stop,request,reply};
}

test('native response deadline starts at dispatch even after a longer approval check',async()=>{
  const {page,stop,request,reply}=fixture();
  const background=request();
  await delay(140);
  stop.markDispatched();
  reply(background);
  reply(request());
  const {interface_result:receipt,timing}=await stop.nativeResponse('save');
  const technical=stop();
  assert.equal(receipt.status,'passed');
  assert.equal(receipt.matches,1);
  assert.ok(timing.dispatch_ms<=timing.request_ms && timing.response_ms<100);
  assert.ok(technical.elapsed_ms>=200);
  assert.deepEqual(page.eventNames(),[]);
});

test('a repeated dispatch mark cannot renew an expired native response window',async()=>{
  const {page,pending,stop,request,reply}=fixture();
  stop.markDispatched();
  const req=request();
  await delay(140);
  stop.markDispatched();
  reply(req);
  reply(request());
  const {interface_result:receipt}=await stop.nativeResponse('save');
  stop();
  assert.equal(receipt.status,'insufficient');
  assert.equal(receipt.matches,1);
  assert.equal(receipt.events[0].transport,'pending');
  assert.equal(pending.get(req).source_step_id,'save');
  assert.deepEqual(page.eventNames(),[]);
});

test('ending an undispatched native call does not start a timer or retain listeners',async()=>{
  const {page,stop,request,reply}=fixture();
  reply(request());
  const {interface_result:receipt}=await stop.nativeResponse('save');
  stop();
  assert.equal(receipt.matches,0);
  assert.equal(receipt.status,'insufficient');
  assert.deepEqual(page.eventNames(),[]);
});
