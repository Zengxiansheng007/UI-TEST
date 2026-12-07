// Exercise the actual Midscene browser adapter without sending fixture data to a model.
const path = require('node:path');
const fs = require('node:fs');
const { createRequire } = require('node:module');
const runtime = createRequire(process.env.UI_TEST_MIDSCENE_PACKAGE);
const { chromium } = runtime('playwright');
const { PlaywrightWebPage } = runtime('@midscene/web/playwright');
const { runExplorationStage } = require(path.join(process.env.UI_TEST_SUITE, '../explore/scripts/exploration_stage.cjs'));

async function main() {
  const browser = await chromium.launch({channel: 'msedge', headless: true});
  try {
    const page = await browser.newPage();
    const delivery = await runExplorationStage({
      runId: 'menu-observation', outputRoot: __dirname, python: process.env.TEST_PYTHON, page,
      cases: [{id: 'menu', planSource: __filename, usesStagePage: true, async run(record, stop, capture, active) {
        await active.goto(process.argv[2] || process.env.MENU_FIXTURE_URL);
        const button = active.getByRole('button', {name:'Open menu'});
        const rect = await button.boundingBox();
        const device = new PlaywrightWebPage(active);
        const [response] = await Promise.all([
          active.waitForResponse(r => r.request().isNavigationRequest() && r.request().method() === 'POST'),
          device.mouse.click(rect.x + rect.width / 2, rect.y + rect.height / 2)
        ]);
        if (response.status() === 403) {
          await active.getByText('Menu unavailable', {exact:true}).waitFor();
          fs.writeFileSync('observed-menu.txt', response.status() + '\n' + await active.locator('body').innerText());
          record({step_id:'menu', action:'Open menu', actual_result:'Menu unavailable (403)', status:'failed'});
          stop('Server declined menu');
        }
        await active.getByText('Menu from server', {exact:true}).waitFor();
        await active.getByText('Push arrived', {exact:true}).waitFor();
        fs.writeFileSync('observed-menu.txt', [response.status(), await active.locator('h1').innerText(), await active.locator('#push').innerText()].join('\n'));
        record({step_id:'menu', action:'Open menu', actual_result:'Menu from server / Push arrived'});
      }}]
    });
    const {cases} = JSON.parse(fs.readFileSync(delivery.observations, 'utf8'));
    console.log(JSON.stringify({status:cases[0].status, actual:cases[0].steps[0].actual_result, report:delivery.report_url}));
  } finally { await browser.close(); }
}
main().catch(error => {console.error(error); process.exitCode = 1;});
