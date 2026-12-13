const assert = require('node:assert/strict');
const {EventEmitter} = require('node:events');
const test = require('node:test');
const {observeStep} = require('../../explore/scripts/step_observation.cjs');
const {bindChromePage} = require('../scripts/chrome_page.cjs');
const {runChromeStep} = require('../scripts/chrome_step.cjs');

const origin = 'http://127.0.0.1:8442';
const framePlan = {selector:'#frame',title:'Task panel',url:origin+'/panel'};
const snapshot = [
  'uid=1_0 RootWebArea "Home" url="'+origin+'/"',
  '  uid=1_1 button "Run task query"',
  '  uid=1_2 Iframe "Task panel"',
  '    uid=1_3 RootWebArea "Task checks" url="'+framePlan.url+'"',
  '      uid=1_4 button "Run task query"',
].join('\n');

async function exercise({initial='T-01',tree=snapshot,replace=false,hiddenPeer=false}={}) {
  const page = new EventEmitter();
  const clicks = [];
  const frame = {url:()=>framePlan.url,evaluate:async () => ({url:framePlan.url,timeOrigin:born}),
    getByRole:() => ({}),locator:() => field};
  let born=20, value=initial;
  const field = {count:async () => 1,isVisible:async () => true,and:() => field,
    innerText:async () => value,filter:() => field,waitFor:async () => {}};
  const owner = {count:async () => 1,isVisible:async () => true,getAttribute:async () => framePlan.title,
    elementHandle:async () => ({contentFrame:async () => frame,dispose:async () => {}})};
  const context = {pages:() => [page],newCDPSession:async () => ({
    send:async () => ({targetInfo:{type:'page',url:origin+'/',targetId:'confirmed'}}),detach:async () => {},
  })};
  Object.assign(page,{url:() => origin+'/',context:() => context,isClosed:() => false,
    evaluate:async () => ({url:page.url(),timeOrigin:10}),mainFrame:() => page,frames:() => hiddenPeer ? [page,frame,{url:frame.url}] : [page,frame],
    locator:selector => selector==='#frame' ? owner : assert.fail('wrong document')});
  const bound = await bindChromePage({contexts:() => [context]},
    {pageId:3,url:page.url(),timeOrigin:10},observeStep);
  const step = {step_id:'query',action:'click',target:{selector:'#query',name:'Run task query',role:'button',strategy:'snapshot'},
    verify:{frame:framePlan,visible:{selector:'#result',text:'T-02',require_change:true,timeoutMs:100},
      response:{origin,method:'POST',pathname:'/query',object:{source:'json',key:'id',value:'T-02'},
        business:{key:'accepted',value:true},timeoutMs:100}}};
  const call = async (action,args) => {
    if (action==='take_snapshot') {
      if (replace) born++;
      return {ref:'snapshot',text:tree};
    }
    clicks.push(args);
    setTimeout(() => {
      for (const scope of [page,frame]) {
        const req = {frame:() => scope,method:() => 'POST',url:() => origin+'/query',
          redirectedFrom:() => null,postData:() => '{"id":"T-02"}'};
        page.emit('request',req);
        page.emit('response',{request:() => req,status:() => 200,ok:() => true,
          json:async () => ({accepted:scope===frame})});
      }
      value='T-02';
    },15);
    return {ref:'click'};
  };
  const row = await runChromeStep({bound,step,call,tools:['take_snapshot','click']});
  assert.deepEqual(page.eventNames(),[]);
  return {row,clicks};
}

test('same-name controls and passive requests are confined to the bound child document',async () => {
  const {row,clicks} = await exercise();
  assert.deepEqual(clicks,[{pageId:3,uid:'1_4'}]);
  assert.equal(row.status,'passed');
  assert.equal(row.readback.page_result.baseline.actual,'T-01');
  assert.equal(row.readback.frame.timeOrigin,20);
  assert.deepEqual(row.locator.frame,row.readback.frame);
  assert.equal(row.readback.interface_result.matches,1);
  assert.ok(row.readback.timing.ui_checked_ms > row.readback.timing.action_return_ms);
});

test('a stale result cannot prove a fresh query, even with a correct response',async () => {
  const {row,clicks} = await exercise({initial:'T-02'});
  assert.equal(clicks.length,1);
  assert.equal(row.readback.page_result.cause,'unchanged');
  assert.notEqual(row.status,'passed');
});

test('a replaced frame, wrong frame and ambiguous frame do not authorize a click',async () => {
  for (const variant of [{replace:true},{tree:snapshot.replace('Task panel','Other')},{tree:snapshot+'\n'+snapshot}]) {
    const {row,clicks} = await exercise(variant);
    assert.deepEqual(clicks,[]);
    assert.equal(row.status,'blocked');
  }
});

for (const variant of ['alias', 'same', 'collision', 'no-root', 'wrong-url', 'extra-root', 'hidden-peer']) {
  test('an unproven frame must not dispatch: '+variant, async () => {
    const peer = [
      '  uid=1_5 Iframe "Task panel"',
      '    uid=1_6 RootWebArea "Other" url="'+(variant === 'same' ? framePlan.url : origin+'/other')+'"',
      '      uid=1_7 button "Run task query"',
    ].join('\n');
    let tree = snapshot;
    if (variant === 'alias' || variant === 'same') tree = tree.replace('Task panel','Authorized task');
    if (['alias','same','collision'].includes(variant)) tree += '\n'+peer;
    if (variant === 'no-root') tree = tree.split('\n').filter(line => !line.includes('Task checks')).join('\n');
    if (variant === 'wrong-url') tree = tree.replace(framePlan.url,origin+'/other');
    if (variant === 'extra-root') tree += '\n    uid=1_8 RootWebArea "Other" url="'+origin+'/other"';
    const {row,clicks} = await exercise({tree,hiddenPeer:variant==='hidden-peer'});
    assert.deepEqual(clicks,[]);
    assert.equal(row.status,'blocked');
    assert.equal(row.locator,undefined);
  });
}
