const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { runExplorationStage } = require('../skills/explore/scripts/exploration_stage.cjs');

for (const point of ['failure', 'blocked', 'timeout', 'closed']) {
  test('bound business viewport at the stop boundary: ' + point, async () => {
    const { chromium } = require(process.env.CHECKPOINT_RUNTIME_PLAYWRIGHT_MODULE || 'D:/midscene/node_modules/playwright');
    const root = fs.mkdtempSync(path.join(process.env.UI_TEST_SCENE_EVIDENCE || os.tmpdir(), 'viewport-'));
    const browser = await chromium.launch({channel:'chrome', headless:true});
    try {
      const page = await browser.newPage({viewport:{width:640,height:360}});
      await page.setContent('<button onclick="document.querySelector(\'dialog\').showModal()">Open</button><dialog>Public options</dialog>');
      const step = {step_id:'inspect', action:'Inspect open dialog'};
      const cases = [{id:'sample', usesStagePage:true, plannedSteps:[step,{step_id:'next',action:'Continue'}],
        async run(record, stop, capture, active) {
          await capture(active, step, {point:'ordinary', object_ref:'sample', observation:'Dialog is closed'});
          if (point === 'closed') await capture(active, step, {point:'blocked', object_ref:'sample', observation:'Earlier dialog state'});
          await active.getByRole('button').click();
          const actual_result = await active.getByRole('dialog').innerText();
          record({...step, actual_result, status:point === 'closed' ? 'blocked' : point === 'failure' ? 'failed' : point});
          if (point === 'closed') await active.close();
          if (['closed','blocked'].includes(point)) stop('Stopped while options are visible','next');
          throw Object.assign(Error('synthetic interruption'), {name:point === 'timeout' ? 'TimeoutError' : 'Error'});
        }}];
      let delivery;
      try {delivery = await runExplorationStage({page, runId:'sample',outputRoot:root,cases});}
      catch (error) {if (!error.delivery) throw error; delivery = error.delivery;}
      const row = JSON.parse(fs.readFileSync(delivery.observations)).cases[0];
      const images = row.steps[0].images;
      const prior = images[0], scene = images.at(-1);
      assert.equal(images.length, point === 'closed' ? 3 : 2);
      assert.ok(scene, 'Capture a new stop scene even after an ordinary capture');
      assert.equal(scene.point, point === 'closed' ? 'blocked' : point);
      assert.equal(scene.role, 'key');
      assert.equal(row.steps[0].actual_result, 'Public options');
      const html = fs.readFileSync(delivery.report_html,'utf8');
      assert.ok(html.includes('未执行'));
      if (point === 'closed') {
        assert.match(scene.missing_reason, /page.*closed/i);
        assert.equal(scene.path, undefined);
        assert.ok(html.includes(scene.missing_reason));
      } else {
        assert.notEqual(prior.sha256,scene.sha256);
        assert.equal(scene.width,640);
        assert.equal(scene.height,360);
        assert.ok(!html.includes('data:image/'));
        const url = new URL('./' + path.relative(path.dirname(delivery.report_html), scene.path).split(path.sep).join('/'), delivery.report_url);
        assert.ok([...html.matchAll(/<img [^>]*src="([^"]+)"/g)].some(([, src]) =>
          src.startsWith('./') && new URL(src, delivery.report_url).href === url.href));
      }
    } finally {await browser.close();}
  });
}

test('the SDK viewport stays identical to the raw business page across local report masking', async () => {
  const modulePath = process.env.CHECKPOINT_RUNTIME_PLAYWRIGHT_MODULE || 'D:/midscene/node_modules/playwright';
  const { chromium } = require(modulePath);
  const { PlaywrightWebPage } = require(require.resolve('@midscene/web/playwright/agent',{paths:[path.dirname(modulePath)]}));
  const browser = await chromium.launch({channel:'chrome',headless:true});
  try {
    const page = await browser.newPage({viewport:{width:480,height:320}});
    await page.setContent('<body style="margin:0"><div data-ui-sensitive style="width:100px;height:100px;background:red">PUBLIC</div><p>Public form</p></body>');
    const sdk = new PlaywrightWebPage(page, {});
    const raw = await page.screenshot({type:'jpeg',quality:90});
    const sdkRaw = async () => Buffer.from((await sdk.screenshotBase64()).split(',')[1],'base64');
    assert.deepEqual(await sdkRaw(),raw);
    const delivery = await runExplorationStage({page,runId:'compare',outputRoot:fs.mkdtempSync(path.join(process.env.UI_TEST_SCENE_EVIDENCE || os.tmpdir(),'raw-view-')),
      cases:[{id:'sample',usesStagePage:true,async run(record,stop,capture,active) {
        await capture(active,{step_id:'sample',action:'Inspect public form'},{point:'query',object_ref:'form',observation:'PUBLIC'});
      }}]});
    const reportImage = JSON.parse(fs.readFileSync(delivery.observations)).cases[0].steps[0].images[0];
    const report = fs.readFileSync(reportImage.path);
    const colors = await page.evaluate(async ([raw,report]) => {
      const read = async uri => {
        const image = new Image(); image.src = uri; await image.decode();
        const c = document.createElement('canvas').getContext('2d');
        c.drawImage(image,0,0);
        return [...c.getImageData(50,50,1,1).data];
      };
      return Promise.all([raw,report].map(read));
    }, ['data:image/jpeg;base64,'+raw.toString('base64'),'data:image/png;base64,'+report.toString('base64')]);
    assert.ok(colors[0][0]>245 && colors[0][1]<10 && colors[0][2]<10);
    assert.deepEqual(colors[1],[0,0,0,255]);
    assert.deepEqual(await sdkRaw(),raw);
  } finally {await browser.close();}
});
