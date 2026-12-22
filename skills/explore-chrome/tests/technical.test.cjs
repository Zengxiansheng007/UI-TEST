const assert=require('node:assert/strict');
const test=require('node:test');
const {submit:submitSample,accepted,refused}=require('./write_sample.cjs');
// The monitored interval includes local reservation I/O. These cases check
// attribution, while observation_deadline.test.cjs exercises short deadlines.
const submit = options => submitSample({...options,responseTimeout:1500});

test('natural POST after return is attributed, contradictory replies never pass from first receipt or page',async()=>{
  const {row}=await submit({feedback:'T-02 已受理',repeats:2,duplicate:refused,delay:35});
  assert.equal(row.status,'unknown');
  assert.equal(row.readback.write_result.acceptance,'conflict');
  const events=row.readback.interface_result.events;
  assert.deepEqual(events.map(e=>e.accepted),[true,false]);
  assert.ok(events.every(e=>e.start_ms>row.readback.timing.action_return_ms && e.transport==='finished'));
});

test('separate HTTP, transport, cancellation and required fields without retaining private traffic',async()=>{
  for(const [transport,expected] of [['net::ERR_ABORTED','cancelled'],['net::ERR_FAILED','failed']]) {
    const {row}=await submit({transport});
    assert.equal(row.status,'unknown');
    assert.equal(row.readback.interface_result.events[0].transport,expected);
    assert.ok(!JSON.stringify(row).includes('net::'));
  }
  const {row}=await submit({checks:['attachments','audience'],body:{...accepted,attachments:false,audience:true,other:'hidden'}});
  assert.equal(row.readback.write_result.acceptance,'accepted');
  assert.equal(row.status,'failed');
  assert.deepEqual(row.readback.write_result.required,{attachments:'failed',audience:'passed'});
  assert.ok(!JSON.stringify(row).includes('hidden'));
  const absent=await submit({checks:['attachments']});
  assert.equal(absent.row.status,'unknown');
  const denied=await submit({checks:['unchanged'],body:refused,level:'rejected'});
  assert.equal(denied.row.status,'unknown');
  const invalid=await submit({checks:['content'],calls:0});
  assert.equal(invalid.row.status,'blocked');
});
test('console duplication retains channels and repeated occurrences but no raw text',async()=>{
  const {row}=await submit({signal:page=>{
    page.emit('console',{type:()=>'warning',text:()=>'sensitive string'});
    for (const id of [1,2]){
      const message='T-02 [event:'+id+'] sensitive exception';
      page.emit('console',{type:()=>'error',text:()=>message});
      page.emit('pageerror',new Error(message));
    }
  }});
  assert.equal(row.status,'passed');
  assert.ok(!JSON.stringify(row).includes('sensitive'));
  assert.equal(row.technical.signals.length,3);
  assert.deepEqual(row.technical.signals.map(e=>e.channels),[['warning'],['error','pageerror'],['error','pageerror']]);
});

test('page-wide console text cannot identify the source frame on a multi-frame page',async()=>{
  const {row}=await submit({signal:page=>{
    page.frames=()=>[page,{}];
    page.emit('console',{type:()=>'error',text:()=>'T-02'});
  }});
  assert.equal(row.technical.signals[0].linked,false);
  assert.equal(row.status,'passed');
});

test('late native responses require the same top document and live frame document',async()=>{
  const {EventEmitter}=require('node:events');
  const {beginSignals}=require('../scripts/technical.cjs');
  const doc={url:'https://example.invalid/',timeOrigin:1};
  const frame={selector:'#panel',title:'Panel',url:doc.url+'panel',timeOrigin:2};
  const spec={native:true,write:{level:'accepted'},frame,response:{method:'POST',
    origin:new URL(doc.url).origin,pathname:'/save',timeoutMs:30,
    object:{source:'json',key:'task',value:'T2'},business:{key:'accepted',value:true}}};
  for (const mode of ['same','new-page','new-document','new-frame','new-frame-document']) {
    const page=new EventEmitter(),scope={},pending=new WeakMap();
    const stop=beginSignals(page,scope,spec,pending,doc,frame);
    stop.markDispatched();
    const req={url:()=>doc.url+'save',frame:()=>scope,method:()=>'POST',redirectedFrom:()=>null,
      postData:()=>JSON.stringify({task:'T2'})};
    page.emit('request',req);
    const source_ref={packet_id:'A',action_receipt_ref:'save-1'};
    const result=await stop.nativeResponse('save',source_ref);
    stop();
    assert.equal(result.interface_result.events[0].transport,'pending');
    const nextPage=mode==='new-page'?new EventEmitter():page;
    const nextScope=mode==='new-frame'||mode==='new-page'?{}:scope;
    const next=beginSignals(nextPage,nextScope,{native:true},pending,
      mode==='new-document'?{...doc,timeOrigin:3}:doc,mode==='new-frame-document'?{...frame,timeOrigin:4}:frame);
    nextPage.emit('response',{request:()=>req,status:()=>409,json:async()=>({task:'T2',accepted:false})});
    await Promise.resolve();
    const {late_responses:events}=next();
    if (mode==='same') {
      assert.equal(events.length,1);
      assert.equal(events[0].accepted,false);
      assert.deepEqual(events[0].source_ref,source_ref);
    } else assert.equal(events,undefined,mode);
    assert.equal(page.listenerCount('request')+page.listenerCount('response')+nextPage.listenerCount('response'),0);
  }
});
