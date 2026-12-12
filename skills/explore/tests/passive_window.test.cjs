const assert = require('node:assert/strict');
const {EventEmitter} = require('node:events');
const test = require('node:test');
const {setTimeout: wait} = require('node:timers/promises');
const {observeStep} = require('../scripts/step_observation.cjs');

const response = {origin:'http://127.0.0.1:8442',method:'POST',pathname:'/query',
  object:{source:'json',key:'id',value:'T-02'},business:{key:'accepted',value:true},timeoutMs:100};

function traffic() {
  const page = new EventEmitter();
  const frame = {};
  page.mainFrame = () => frame;
  function send(id='T-02',owner=frame) {
    const req = {frame:() => owner,method:() => 'POST',url:() => response.origin+'/query',
      redirectedFrom:() => null,postData:() => JSON.stringify({id})};
    page.emit('request',req);
    return () => page.emit('response',{request:() => req,status:() => 200,ok:() => true,
      json:async () => ({accepted:true})});
  }
  return {page,send};
}

test('observeStep sees one natural request starting after the action returns',async () => {
  const {page,send} = traffic();
  const stale = send();
  let actions = 0;
  const result = await observeStep(page,{response},async () => {
    actions++;
    stale();
    send('T-01')();
    send('T-02',{})();
    setTimeout(() => send()(),12);
  });
  assert.equal(result.status,'passed');
  assert.equal(result.interface_result.matches,1);
  assert.ok(result.timing.request_ms > result.timing.action_return_ms);
  assert.equal(actions,1);
  assert.deepEqual(page.eventNames(),[]);
});

test('a late duplicate invalidates the first success and cross-step responses stay excluded',async () => {
  const {page,send} = traffic();
  let late;
  const one = await observeStep(page,{response},async () => {
    send()();
    setTimeout(() => { late=send(); },10);
  });
  assert.equal(one.interface_result.status,'insufficient');
  assert.equal(one.interface_result.matches,2);
  const two = await observeStep(page,{response},async () => late());
  assert.equal(two.interface_result.matches,0);
  assert.equal(two.status,'blocked');
  assert.deepEqual(page.eventNames(),[]);
});

test('timeout and thrown action release the listeners, without retry',async () => {
  const {page,send} = traffic();
  await assert.rejects(observeStep(page,{response},async () => { throw new Error('lost'); }),/lost/);
  assert.deepEqual(page.eventNames(),[]);
  const result = await observeStep(page,{response:{...response,timeoutMs:20}},async () => {
    const late = send();
    await wait(50);
    assert.deepEqual(page.eventNames(),[]);
    late();
  });
  assert.equal(result.interface_result.status,'insufficient');
});

test('an unchanged success message never proves an action and ambiguous baseline stops before dispatch',async () => {
  const {page} = traffic();
  const visible = {selector:'#result',text:'Success',require_change:true,timeoutMs:40};
  let count = 1;
  page.locator = () => ({count:async()=>count,isVisible:async()=>true,innerText:async()=>'Success'});
  const stale = await observeStep(page,{visible},async () => {});
  assert.equal(stale.page_result.cause,'unchanged');
  count++;
  await assert.rejects(observeStep(page,{visible},async () => assert.fail('unexpected dispatch')),/PRECONDITION/);
});

test('ordinary UI and negative business assertions remain independent',async () => {
  const {page,send} = traffic();
  let ready = false;
  page.locator = () => ({count:async()=>ready?1:0,isVisible:async()=>true,innerText:async()=>'Next'});
  const result = await observeStep(page,{visible:{selector:'#next',text:'Next',timeoutMs:200},
    response:{...response,business:{key:'accepted',value:false}}},async () => {
    send()();
    setTimeout(()=>{ ready=true; },10);
  });
  assert.equal(result.status,'failed');
  assert.equal(result.page_result.status,'passed');
  assert.equal(result.interface_result.status,'failed');
});

test('query condition still matches when the delayed result appears',async () => {
  const {page} = traffic();
  const control = {selector:'#id',value:'T-02',timeoutMs:100};
  const visible = {selector:'#result',text:'T-02',require_change:true,timeoutMs:100};
  let ready = false;
  const field = {and:()=>field,count:async()=>1,isVisible:async()=>true,
    evaluate:async()=>({label:'Task ID'}),ariaSnapshot:async()=>'- textbox "Task ID"',
    inputValue:async()=>ready?'T-01':'T-02',innerText:async()=>ready?'T-02':'T-01'};
  page.locator = () => field;
  const result = await observeStep(page,{control,visible},async () => {
    setTimeout(()=>{ready=true;},12);
  });
  assert.equal(result.page_result.status,'passed');
  assert.equal(result.control_result.actual.value,'T-01');
  assert.equal(result.status,'failed');
});
