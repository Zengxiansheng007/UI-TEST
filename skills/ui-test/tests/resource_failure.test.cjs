'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
const {EventEmitter}=require('node:events');
const {beginSignals}=require('../scripts/observer/technical.cjs');

function sample(overrides={}) {
  const page=new EventEmitter();
  const frame={};
  page.frames=()=>overrides.multiframe?[frame,{}]:[frame];
  page.mainFrame=()=>frame;
  const url='https://example.invalid/row?example=hidden';
  const request=()=>({frame:()=>frame,url:()=>url,failure:()=>({errorText:'net::ERR_EMPTY_RESPONSE'})});
  const req=request();
  const msg={type:()=> 'error',args:()=>[],location:()=>({url,line:0,column:0}),
    text:()=> 'Failed to load resource: net::ERR_EMPTY_RESPONSE',...overrides.msg};
  const requestIndex=overrides.requestIndex??(r=>r===req?7:undefined);
  const end=beginSignals(page,page,overrides.legacy?{}:{requestIndex});
  if(overrides.transient)page.emit('frameattached',{});
  page.emit('request',req);
  if(overrides.foreign)page.emit('request',{...request(),frame:()=>({})});
  if(overrides.other)page.emit('request',request());
  if(overrides.early)page.emit('console',msg);
  page.emit('requestfailed',req);
  if(!overrides.early)page.emit('console',msg);
  if(overrides.twice)page.emit('console',msg);
  if(overrides.script)page.emit('console',{...msg,args:()=>[{}]});
  if(overrides.transient)page.emit('framedetached',{});
  if(overrides.detach)page.frames=()=>[frame];
  const result=end();
  assert.doesNotMatch(JSON.stringify(result),/hidden|example|ERR_EMPTY_RESPONSE/);
  assert.equal(page.listenerCount('console'),0);
  assert.equal(page.listenerCount('frameattached'),0);
  assert.equal(page.listenerCount('framedetached'),0);
  return result.signals.map(s=>s.resource_request_index);
}

test('Only the exact browser resource error pairs with its failed Request, without exposing its URL',()=>{
  assert.deepEqual(sample({script:true}),[7,7,undefined]);
  assert.deepEqual(sample({early:true}),[7,7]);
});
test('A detached frame or a foreign request cannot restore unambiguous ownership',()=>{
  for(const options of [{multiframe:true,detach:true},{transient:true},{foreign:true}])
    assert.deepEqual(sample(options),[undefined,undefined]);
});
test('Ambiguity, script errors, dissimilar failures and legacy listeners remain independent',()=>{
  for(const options of [{legacy:true},{multiframe:true},{twice:true},{other:true},
    {requestIndex:()=>0},{requestIndex:()=>{throw Error('unavailable');}},
    {msg:{location:()=>({url:'https://example.invalid/other',line:0,column:0})}},
    {msg:{text:()=> 'Failed to load resource: net::ERR_CONNECTION_RESET'}},
    {msg:{args:()=>[{}]}},{msg:{args:()=>{throw Error('gone');}}}]){
    assert.ok(sample(options).every(n=>n===undefined));
  }
});
