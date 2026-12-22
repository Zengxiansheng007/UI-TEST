const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const http = require('node:http');
const {createRequire} = require('node:module');
const runtime = createRequire(process.env.UI_TEST_MIDSCENE_PACKAGE || 'D:/midscene/package.json');
const {chromium} = runtime('playwright');
const {observeStep} = require('../scripts/step_observation.cjs');
const {runExplorationStage} = require('../scripts/exploration_stage.cjs');

test('same-stage field identity and UI-only verdict use the active form', async t => {
  const browser = await chromium.launch({channel:'msedge', headless:true});
  t.after(() => browser.close());
  const page = await browser.newPage();
  await page.setContent(`<form id="owner"><label for="team">责任部门</label><select id="team" onchange="document.querySelector('#receipt').textContent='已选择'"><option>请选择</option><option>总部</option></select></form><dialog open id="audit"><label for="reviewer">审核人</label><select id="reviewer"><option>请选择</option></select><input id="unknown" placeholder="请选择"></dialog><output id="receipt">待选择</output>`);
  const root = fs.mkdtempSync(path.join(os.tmpdir(),'field-76-'));
  const delivery = await runExplorationStage({runId:'fields',outputRoot:root,page,cases:[{id:'scope',usesStagePage:true,async run(record,stop,capture,active) {
    for (const [id,act] of [['team',() => active.locator('#team').selectOption({label:'总部'})],['reviewer',async()=>{}],['unknown',async()=>{}],['owner',async()=>{}]]) {
      const result = await observeStep(active,{control:{selector:'#'+id},visible:{selector:'#receipt',text:'已选择'}},act);
      record({step_id:id,action:id,...result});
    }
  }}]});
  const [team,reviewer,unknown,container] = JSON.parse(fs.readFileSync(delivery.observations)).cases[0].steps;
  assert.deepEqual([team.control.label,team.control.role,team.control.accessible_name,team.control.container.id,team.control.state.selected],['责任部门','combobox','责任部门','owner',['总部']]);
  assert.deepEqual([reviewer.control.label,reviewer.control.container.id,reviewer.control.state.selected],['审核人','audit',['请选择']]);
  assert.match(container.control.gap,/目标不是控件/);
  assert.equal(unknown.control.label,null);
  assert.match(unknown.control.gap,/关联未核实/);
  assert.deepEqual([team.page_result.status,team.interface_result.status,team.status],['passed','not-required','passed']);
  const html = fs.readFileSync(delivery.report_html,'utf8');
  assert.match(html,/责任部门/);
  assert.match(html,/接口无需核验/);
});

test('normal stage sees only the action response for this page and object', async t => {
  const ledger = [];
  const server = http.createServer(async (req,res) => {
    if (req.method !== 'POST') {
      res.setHeader('Content-Type','text/html; charset=utf-8');
      res.end('<button>选择</button><output>待选择</output><script>document.querySelector("button").onclick=()=>{const mode=location.search.slice(1); const go=()=>fetch("/choose",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({id:mode==="wrong"?"other":"A",mode})}); if(mode!=="silent"){go();if(mode==="duplicate")go()} document.querySelector("output").textContent="已选择"}</script>');
      return;
    }
    let data = '';
    for await (const chunk of req) data+=chunk;
    const {id,mode} = JSON.parse(data);
    ledger.push([mode,id,req.headers.referer]);
    res.writeHead(200,{'Content-Type':'application/json'});
    res.end(JSON.stringify(mode === 'unreadable' ? {unknown:true} : {accepted:mode !== 'denied'}));
  });
  await new Promise(resolve => server.listen(0,'127.0.0.1',resolve));
  t.after(() => server.close());
  const origin = 'http://127.0.0.1:'+server.address().port;
  const browser = await chromium.launch({channel:'msedge',headless:true});
  t.after(() => browser.close());
  const page = await browser.newPage();
  for (const [mode,status] of [['ok','passed'],['denied','failed'],['silent','insufficient'],['wrong','insufficient'],['duplicate','insufficient'],['unreadable','insufficient']]) {
    await page.goto(origin+'/?'+mode);
    const root = fs.mkdtempSync(path.join(os.tmpdir(),'response-76-'));
    const delivery = await runExplorationStage({runId:'check',outputRoot:root,page,cases:[{id:mode,usesStagePage:true,steps:[{
      step_id:'choose',action:'选择',phase:'control',operation:'click',target:'button',
      observe:{visible:{selector:'output',text:'已选择'},response:{origin,pathname:'/choose',method:'POST',
        object:{source:'json',key:'id',value:'A'},business:{key:'accepted',value:true},timeoutMs:400}}
    }]}]});
    const item = JSON.parse(fs.readFileSync(delivery.observations)).cases[0].steps[0];
    assert.equal(item.images.length,1,mode); assert.equal(item.action_actor,'playwright',mode); assert.equal(item.page_result.status,'passed',mode);
    assert.equal(item.interface_result.status,status,mode);
    assert.equal(item.status,status==='insufficient'?'blocked':status,mode);
    const html = fs.readFileSync(delivery.report_html,'utf8');
    assert.match(html,/页面 已选择/);
    assert.match(html,status === 'insufficient' ? /接口证据不足/ : status === 'passed' ? /接口业务结果符合预期/ : /接口业务结果不符/);
  }
  assert.deepEqual(ledger.map(([mode,id])=>[mode,id]),[['ok','A'],['denied','A'],['wrong','other'],['duplicate','A'],['duplicate','A'],['unreadable','A']]);
  assert.ok(ledger.every(([mode,id,ref])=>ref===origin+'/?'+mode));
});

test('unique visible mismatch preserves literal text while absence and ambiguity reveal no other text',async t=>{
  const browser=await chromium.launch({channel:'msedge',headless:true});t.after(()=>browser.close());
  const page=await browser.newPage();await page.setContent('<form><output id="receipt">B</output></form><form><output>PRIVATE</output></form>');
  // 这里验证实值与归属，预留浏览器首次定位耗时。超时单独核验。
  for(const [selector,actual,cause] of [['#receipt','B','mismatch'],['output',undefined,'ambiguous'],['#none',undefined,'absent']]){
    const r=await observeStep(page,{visible:{selector,text:'A',timeoutMs:1500}},async()=>{});
    assert.equal(r.page_result.expected,'A');assert.equal(r.page_result.actual,actual);assert.equal(r.page_result.cause,cause);assert.doesNotMatch(JSON.stringify(r),/PRIVATE/);
  }
});

test('an observation arriving after its deadline cannot supply a business value',async()=>{
  const scope={locator:()=>({
    count:async()=>1,isVisible:async()=>true,
    innerText:async()=>{await new Promise(done=>setTimeout(done,90));return 'A';}
  })};
  const r=await observeStep(scope,{visible:{selector:'#receipt',text:'A',timeoutMs:60}},async()=>{});
  assert.equal(r.page_result.cause,'timeout');
  assert.equal(r.page_result.actual,undefined);
  assert.notEqual(r.status,'passed');
});
