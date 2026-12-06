/** Offline fixture. Arguments are the installed Playwright module and a new evidence directory. */
const fs=require('node:fs'), assert=require('node:assert/strict');
const {runExplorationStage}=require('../scripts/exploration_stage.cjs');
(async()=>{
  const [modulePath,outputRoot]=process.argv.slice(2);
  const browser=await require(modulePath).chromium.launch({headless:true});
  try {
    const page=await browser.newPage();
    await page.setContent('<button id="options" type="button" role="combobox" aria-controls="panel" aria-expanded="false" onclick="this.setAttribute(\'aria-expanded\',\'true\');panel.hidden=false">Options</button><section id="panel" hidden>Available options</section>');
    class BlockedAgent { async aiTap(){ throw Error('Controlled obstruction'); } }
    const step={step_id:'open',action:'Expand options',operation:'aiTap',phase:'test',target:'Options',
      expect:{selector:'#panel',visible:true},takeover:{permitted:true,step_id:'open',kind:'expand_control',
        risk:'low',selector:'#options',no_effect:{selector:'#panel',visible:false}}};
    const delivery=await runExplorationStage({page,PlaywrightAgent:BlockedAgent,runId:'ac007',outputRoot,
      cases:[{id:'disclosure',usesStagePage:true,steps:[step]}]});
    const [s]=JSON.parse(fs.readFileSync(delivery.observations)).cases[0].steps;
    assert.equal(s.first_attempt.status,'blocked'); assert.equal(s.status,'passed');
    assert.equal(s.takeover.action_actor,'playwright'); assert.equal(s.readback.actual,true);
    assert.deepEqual(s.images.map(i=>i.point),['blocked','final']);
    for(const i of s.images) assert.ok(fs.existsSync(i.path));
    const report=fs.readFileSync(delivery.report_html,'utf8');
    for(const label of ['首次受阻','接手动作','接手后回读']) assert.ok(report.includes(label));
    console.log('AC007 offline ARIA combobox passed');
  } finally { await browser.close(); }
})().catch(error=>{console.error(error);process.exitCode=1;});
