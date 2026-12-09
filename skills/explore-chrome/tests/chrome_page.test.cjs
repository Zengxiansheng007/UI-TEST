const assert = require('node:assert/strict');
const test = require('node:test');
const {bindChromePage} = require('../scripts/chrome_page.cjs');

const url = 'http://127.0.0.1:8442/';
const selected = {pageId:7,url,timeOrigin:42};

function browser(...documents) {
  const context = {
    pages() {
      return documents.map(document => ({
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
