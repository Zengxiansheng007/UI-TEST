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
