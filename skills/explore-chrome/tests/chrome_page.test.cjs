const assert = require('node:assert/strict');
const {EventEmitter,once} = require('node:events');
const {mkdtemp,readdir,rm} = require('node:fs/promises');
const {tmpdir} = require('node:os');
const {join} = require('node:path');
const test = require('node:test');
const {observeStep} = require('../../explore/scripts/step_observation.cjs');
const {bindChromePage} = require('../scripts/chrome_page.cjs');
const {runChromeStep} = require('../scripts/chrome_step.cjs');

const url = 'http://127.0.0.1:8442/';
const selected = {pageId:7,url,timeOrigin:42};

function browser(...documents) {
  const context = {
    pages() {
      return documents.map(document => ({
        ...document.page,
        context: () => context,
        isClosed: () => Boolean(document.closed),
        url: () => document.url ?? url,
        evaluate: async () => ({url:document.url ?? url,timeOrigin:document.timeOrigin}),
        get targetId() { return document.targetId; },
      }));
    },
    async newCDPSession(page) {
      return {
        async send(method) {
          assert.equal(method,'Target.getTargetInfo');
          return {targetInfo:{type:'page',url:page.url(),targetId:page.targetId}};
        },
        async detach() {},
      };
    },
  };
  return {contexts:() => [context]};
}

test('a native case binds its page without a second assertion provider',async()=>{
  const bound=await bindChromePage(browser({timeOrigin:42,targetId:'confirmed'}),selected);
  await bound.assertCurrent();
  await assert.rejects(bound.begin({}),/SECONDARY_UNAVAILABLE/);
});

async function verify(page, spec, action) {
  await action();
  return {actual_result:page.targetId,verification_actor:'playwright'};
}

test('independent readback binds the selected document when two tabs share a URL', async () => {
  const bound = await bindChromePage(browser({timeOrigin:33,targetId:'other'},
    {timeOrigin:42,targetId:'confirmed'}),selected,verify);
  const active = await bound.begin({});
  const observation = await active.finish();
  assert.equal(observation.actual_result,'confirmed');
  assert.deepEqual(observation.binding,{...selected,targetId:'confirmed'});
});

test('ambiguous or replaced documents stop before reading a different tab', async () => {
  await assert.rejects(bindChromePage(browser({timeOrigin:42},{timeOrigin:42}),selected,verify),
    /E_CHROME_PAGE_UNBOUND_OR_AMBIGUOUS/);
  const document = {timeOrigin:42,targetId:'confirmed'};
  const bound = await bindChromePage(browser(document),selected,verify);
  document.timeOrigin = 43;
  await assert.rejects(bound.begin({}),/E_CHROME_PAGE_CHANGED/);
});

test('setup errors are reported before the caller can dispatch a browser action', async () => {
  const bound = await bindChromePage(browser({timeOrigin:42,targetId:'confirmed'}),selected,
    async () => { throw new Error('bad response expectation'); });
  await assert.rejects(bound.begin({}),/bad response expectation/);
});

test('navigation after dispatch still verifies the same CDP target', async () => {
  const document = {timeOrigin:42,targetId:'confirmed'};
  const other = {timeOrigin:34,targetId:'other',url:url + 'result'};
  const bound = await bindChromePage(browser(document,other),selected,verify);
  const active = await bound.begin({});
  Object.assign(document,{url:url + 'result',timeOrigin:43});
  const result = await active.finish();
  assert.equal(result.actual_result,'confirmed');
  await bound.assertCurrent();
  document.targetId = 'other';
  await assert.rejects(bound.assertCurrent(),/E_CHROME_PAGE_CHANGED/);
});

for (const secondNavigation of [false,true]) {
  test(secondNavigation ? 'the step rejects a new document while waiting for the passive response'
    : 'the step verifies and captures the first document reached by the approved action', {timeout:7000}, async t => {
    const output = await mkdtemp(join(tmpdir(),'chrome-passive-page-'));
    t.after(() => rm(output,{recursive:true,force:true}));
    const png = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aoloAAAAASUVORK5CYII=','base64');
    const events = new EventEmitter();
    const frame = {};
    const responseWaiting = once(events,'waiting-for-response');
    const origin = new URL(url).origin;
    const arrived = url + 'result';
    const document = {timeOrigin:42,targetId:'confirmed'};
    let visibleReadUrl;
    const locator = {
      and:() => locator,
      filter:() => locator,
      waitFor:async () => {},
      count:async () => 1,
      isVisible:async () => true,
      async innerText() {
        visibleReadUrl = document.url;
        events.emit('waiting-for-response');
        return 'Fixture saved';
      },
    };
    document.page = {
      locator:() => locator,
      getByRole:() => ({}),
      mainFrame:() => frame,
      on:events.on.bind(events),
      off:events.off.bind(events),
    };
    const request = {frame:() => frame,redirectedFrom:() => null,method:() => 'GET',
      url:() => url + 'state?id=fixture'};
    const addressedPages = [];
    const call = async (name,{pageId}) => {
      assert.equal(pageId,selected.pageId);
      if (name === 'take_snapshot') return {ref:'snapshot',text:'uid=1_1 button "Open"'};
      if (name === 'click') {
        Object.assign(document,{url:arrived,timeOrigin:43});
        events.emit('request',request);
        return {ref:'click'};
      }
      addressedPages.push(document.url);
      return {ref:'image',image:png};
    };
    const bound = await bindChromePage(browser(document),selected,observeStep);
    const step = {step_id:'open',action:'click',capture_viewport:true,
      target:{strategy:'snapshot',selector:'#open',role:'button',name:'Open'},
      verify:{visible:{selector:'#result',text:'Fixture saved'},
        response:{origin,method:'GET',timeoutMs:200,pathname:'/state',object:{source:'query',key:'id',value:'fixture'},
          business:{key:'saved',value:true}}}};
    const running = runChromeStep({bound,step,call,tools:['take_snapshot','click','take_screenshot'],output});
    await responseWaiting;
    assert.equal(visibleReadUrl,arrived);
    if (secondNavigation) Object.assign(document,{url:url + 'next',timeOrigin:44});
    events.emit('response',{request:() => request,status:() => 200,ok:() => true,json:async () => ({saved:true})});
    const row = await running;
    assert.equal(row.action_receipt_ref,'click');
    if (secondNavigation) {
      assert.equal(row.status,'unknown');
      assert.match(row.reason,/独立回读.*页面/);
      assert.equal(row.readback,undefined);
      assert.equal(row.image,undefined);
      assert.equal(row.image_missing_reason,'原业务标签页或授权页面已无法确认');
      assert.deepEqual(addressedPages,[]);
      assert.deepEqual(await readdir(output),[]);
    } else {
      assert.equal(row.status,'passed');
      assert.equal(row.readback.page_result.actual,'Fixture saved');
      assert.equal(row.readback.interface_result.actual,true);
      assert.equal(row.image,'open-after.png');
      assert.deepEqual(addressedPages,[arrived]);
      assert.deepEqual(await readdir(output),['open-after.png']);
    }
  });
}

test('a passive read cannot silently switch to a replacement document',async () => {
  const document = {timeOrigin:42,targetId:'confirmed'};
  const bound = await bindChromePage(browser(document),selected,verify);
  const active = await bound.begin({},{allowNavigation:false});
  document.timeOrigin = 43;
  await assert.rejects(active.finish(),/E_CHROME_PAGE_CHANGED/);
});
