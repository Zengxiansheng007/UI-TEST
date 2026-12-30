const assert = require('node:assert/strict');
const {test} = require('node:test');

test('the Chrome package owns a callable P1 entry', () => {
  const entry = require('../scripts/p1_exploration.cjs');
  assert.equal(typeof entry.prepare, 'function');
  assert.equal(typeof entry.finish, 'function');
});

const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const {createHash} = require('node:crypto');
const {spawnSync} = require('node:child_process');
const entry = path.join(__dirname, '../scripts/p1_exploration.cjs');
const sha = filename => createHash('sha256').update(fs.readFileSync(filename)).digest('hex');
const read = filename => JSON.parse(fs.readFileSync(filename, 'utf8'));
const write = (filename, value) => fs.writeFileSync(filename, JSON.stringify(value));
const business = (step_id, condition = 'Pickup enabled') =>
  ({step_id, condition, action: 'Set the pickup location', expected_result: 'The pickup value is visible'});
const step = (id, condition, scope = '#pickup', value = 'Locker 17') => ({
  ...business(id, condition), business_object: scope,
  chrome: {action: 'fill', value, verify: {control: {selector: scope, label: 'Pickup location', value}}},
});

function fixture(t, steps, {withPage = true, approved_step_ids} = {}) {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'chrome-p1-'));
  t.after(() => fs.rmSync(root, {recursive: true, force: true}));
  const from = path.join(root, '运行', 'original');
  fs.mkdirSync(from, {recursive: true});
  fs.mkdirSync(path.join(root, '版本'));
  const selected = path.join(root, 'source.json');
  const source = {...business('source'), operation: 'aiInput', phase: 'test', business_object: '#pickup',
    value: 'Locker 17', target: 'Pickup location', observe: step('source').chrome.verify};
  write(selected, {page_steps: [source]});
  const sha256 = sha(selected);
  const originalPlan = '版本/' + sha256.slice(0, 32) + '.json';
  fs.renameSync(selected, path.join(root, originalPlan));
  const observations = path.join(from, 'observations.json');
  const identity = {run_id: 'old', case_id: 'P0', branch_id: 'main', attempt_ref: '2'};
  const target_url = 'http://127.0.0.1:8000/';
  const dependencies = [];
  if (withPage) {
    const scope = path.join(root, 'confirmed-scope.json');
    write(scope, {url: target_url});
    const digest = sha(scope);
    const entry = '版本/' + digest.slice(0, 32) + '.json';
    fs.renameSync(scope, path.join(root, entry));
    dependencies.push({source: 'confirmed-scope.json', entry, sha256: digest});
  }
  write(observations, {stage: 'midscene', run_id: 'old', cases: [{
    ...identity, node_id: 'node',
    binding: {node_id: 'node', source: 'selected-plan.json', entry: originalPlan, sha256, dependencies},
    steps: [{...business('source'), operation: 'aiInput', action_actor: 'midscene', verification_actor: 'playwright',
      status: 'passed', control: {selector: '#pickup', label: 'Pickup location'},
      control_result: {status: 'passed', actual: source.observe.control}}],
  }]});
  const request = path.join(root, 'request.json');
  write(request, {run_id: 'ROUND', branch_id: 'P1', attempt_ref: '1', target_url,
    approval_ref: 'controlled-sample', approved_step_ids, draft: {id: 'CASE', status: 'complete', version: '1', steps},
    p0: {...identity, id: 'P0', observations, observations_sha256: sha(observations),
      steps: [business('source'), business('unobserved', 'Pickup paused')]}});
  const call = (...args) => spawnSync(process.execPath, [entry, '--project', root, ...args], {encoding: 'utf8'});
  const prepare = () => call('prepare', request, '--approved-sha256', sha(request));
  return {root, observations, request, prepare, call};
}

function ok(result) {
  assert.equal(result.status, 0, result.stderr);
  return JSON.parse(result.stdout);
}

test('direct P1 returns the source case, run, branch, attempt and proof with zero new runs or reports', t => {
  const {root, observations, prepare} = fixture(t, [step('covered')]);
  const before = sha(observations);
  const output = ok(prepare());
  assert.equal(output.next_action, 'review');
  assert.equal(output.chrome_plan, undefined);
  assert.equal(output.observations, undefined);
  const [{classification, execution, p0_ref, current_ref}] = read(output.p1_handoff).entries;
  assert.deepEqual([classification, execution, current_ref], ['reference', 'not-executed', null]);
  assert.deepEqual([p0_ref.case_id, p0_ref.run_id, p0_ref.branch_id, p0_ref.attempt_ref, p0_ref.step_id],
    ['P0', 'old', 'main', '2', 'source']);
  assert.equal(p0_ref.observations, fs.realpathSync(observations));
  assert.equal(sha(observations), before);
  assert.deepEqual(fs.readdirSync(path.join(root, '运行')), ['original']);
  assert.deepEqual(fs.readdirSync(path.dirname(output.p1_handoff)), ['p1-handoff.json']);
});

function chromeArchive({observations, request}) {
  const input = read(request);
  const {run_id, branch_id, attempt_ref, id: case_id} = input.p0;
  const identity = {run_id, branch_id, attempt_ref, case_id};
  const target_url = input.target_url;
  const original = path.join(path.dirname(observations), 'chrome-plan.json');
  const draft = input.draft.steps[0];
  const planned = {...draft.chrome, step_id:'source', intent:draft.action, condition:draft.condition,
    expected_result:draft.expected_result, business_object:draft.business_object};
  write(original, {...identity, target_url, steps:[planned]});
  write(observations, {stage:'explore-chrome', execution_method:'explore-chrome', run_id, plan_sha256:sha(original), cases:[{
    ...identity, browser_binding:{pageId:7, timeOrigin:42, targetId:'tab', url:target_url},
    steps:[{step_id:'source', action:planned.intent, expected_result:planned.expected_result, operation:'fill',
      status:'passed', action_actor:'chrome-devtools-mcp', verification_actor:'playwright', action_tool:'fill',
      action_receipt_ref:'mcp-call-7', actual_result:'Locker 17',
      locator:{pageId:7, uid:'7_1', snapshot_excerpt:'uid=7_1 textbox "Pickup location"'},
      control_result:{status:'passed', actual:planned.verify.control}}],
  }]});
  input.p0.observations_sha256 = sha(observations);
  write(request, input);
}

test('direct Chrome P1 can reference a proven step from Chrome P0', t => {
  const sample = fixture(t, [step('covered')]);
  const {root, request, prepare} = sample;
  chromeArchive(sample);
  const input = read(request);
  write(request, {...input, target_url: input.target_url.slice(0, -1)});
  const delivery = ok(prepare());
  assert.equal(delivery.next_action, 'review');
  assert.equal(read(delivery.p1_handoff).entries[0].classification, 'reference');
  assert.deepEqual(fs.readdirSync(path.join(root, '运行')), ['original']);
});

for (const route of ['Midscene', 'Chrome']) {
  for (const target_url of ['http://127.0.0.1:8000/elsewhere', 'http://127.0.0.1:8000/#different-route',
    'http://127.0.0.1:8000/?view=other', 'http://127.0.0.1:8765/', 'https://elsewhere.example/']) {
    test(`Chrome P1 cannot reference ${route} P0 from a different business page (${target_url})`, t => {
      const sample = fixture(t, [step('covered')], {approved_step_ids:['covered']});
      if (route === 'Chrome') chromeArchive(sample);
      write(sample.request, {...read(sample.request), target_url});
      const output = ok(sample.prepare());
      assert.equal(output.next_action, 'explore');
      assert.deepEqual(output.entries.map(({classification, p0_ref}) => [classification, p0_ref]),
        [['insufficient-evidence', null]]);
      assert.deepEqual(output.actions, [{step_id:'covered', execution:'gap'}]);
    });
  }
}

test('Chrome P1 can plan a gap when older Midscene proof cannot identify the page', t => {
  const {prepare} = fixture(t, [step('covered')], {withPage: false, approved_step_ids:['covered']});
  assert.equal(ok(prepare()).entries[0].classification, 'insufficient-evidence');
});

test('partial P1 returns only gaps and prerequisites ordered as in the draft', t => {
  const {root, prepare} = fixture(t, [step('reuse'), step('arrival'),
    {...step('new', 'Pickup disabled'), requires: ['arrival']}, step('wrong-field', undefined, '#delivery'),
    step('changed-data', undefined, '#pickup', 'Locker 99'), step('missing', 'Pickup paused')], {approved_step_ids:['arrival','new','wrong-field','changed-data','missing']});
  const output = ok(prepare());
  assert.deepEqual(output.entries.map(item => item.classification),
    ['reference', 'reference', 'new-branch', 'insufficient-evidence', 'insufficient-evidence', 'insufficient-evidence']);
  assert.deepEqual(output.actions.map(item => [item.step_id, item.execution]),
    [['arrival', 'arrival'], ['new', 'gap'], ['wrong-field', 'gap'], ['changed-data', 'gap'], ['missing', 'gap']]);
  assert.deepEqual(read(output.chrome_plan).steps.map(item => item.step_id), output.actions.map(item => item.step_id));
  assert.equal(output.plan_sha256, sha(output.chrome_plan));
  assert.deepEqual(fs.readdirSync(path.join(root, '运行')), ['original']);
});

test('a native select keeps the exact MCP option name and the separate Playwright control value', t => {
  const gap = {...business('range', 'The delivery range is blank'), business_object: '#range',
    chrome: {action: 'fill', value: 'Local', verify: {control: {selector: '#range', label: 'Delivery range', value: 'local'}}}};
  const {prepare} = fixture(t, [gap], {approved_step_ids:['range']});
  const result = ok(prepare());
  const [selected] = read(result.chrome_plan).steps;
  assert.equal(result.entries[0].classification, 'new-branch');
  assert.equal(selected.value, 'Local');
  assert.equal(selected.verify.control.value, 'local');
  assert.equal(selected.verify.control.selector, '#range');
});

test('stale originals fail and a passing tool reply with a different actual value is a gap', t => {
  const {observations, request, prepare} = fixture(t, [step('point')], {approved_step_ids:['point']});
  const original = read(observations);
  original.cases[0].steps[0].control_result.actual.value = 'Wrong location';
  write(observations, original);
  const stale = prepare();
  assert.equal(stale.status, 2);
  assert.match(stale.stderr, /observations changed/);
  const input = read(request);
  input.p0.observations_sha256 = sha(observations);
  write(request, input);
  assert.equal(ok(prepare()).entries[0].classification, 'insufficient-evidence');
});

test('finish accepts only a matching archived Chrome attempt and keeps arrival and gap separate', t => {
  const {root, prepare, call} = fixture(t, [step('arrival'), {...step('gap', 'Pickup paused'), requires: ['arrival']},
    step('waiting', 'Pickup disabled')], {approved_step_ids:['arrival','gap','waiting']});
  const start = ok(prepare());
  const run = path.join(root, '运行', 'chrome');
  fs.mkdirSync(run);
  const observations = path.join(run, 'observations.json');
  const original = {stage: 'explore-chrome', run_id: 'ROUND', cases: [{
    case_id: 'CASE', run_id: 'ROUND', branch_id: 'P1', attempt_ref: '1',
    steps: [{step_id: 'arrival', status: 'passed', action_actor: 'chrome-devtools-mcp'},
      {step_id: 'gap', status: 'failed', action_actor: 'chrome-devtools-mcp'}],
  }]};
  write(observations, {...original, plan_sha256: 'wrong'});
  const delivery = path.join(root, 'delivery.json');
  const paths = {observations};
  for (const [name, filename] of Object.entries({step_evidence: 'step-evidence.json', stage_record: 'stage.json', report_html: 'report.html'})) {
    paths[name] = path.join(run, filename);
    fs.writeFileSync(paths[name], '');
  }
  write(delivery, paths);
  const mismatched = call('finish', 'ROUND', delivery);
  assert.equal(mismatched.status, 2);
  assert.match(mismatched.stderr, /matching|match/);
  write(observations, {...original, plan_sha256: start.plan_sha256});
  const result = ok(call('finish', 'ROUND', delivery));
  assert.equal(result.next_action, 'review');
  assert.equal(result.report_html, paths.report_html);
  const [arrival, gap, waiting] = read(result.p1_handoff).entries;
  assert.deepEqual([arrival.execution, arrival.p0_ref.step_id, arrival.current_ref.step_id], ['arrival', 'source', 'arrival']);
  assert.deepEqual([gap.execution, gap.p0_ref, gap.current_ref.step_id, gap.status], ['gap', null, 'gap', 'failed']);
  assert.deepEqual([waiting.execution, waiting.current_ref], ['not-executed', null]);
  assert.deepEqual(ok(call('finish', 'ROUND', delivery)), result);
});

for (const standard of [true,false]) test('the selected gap uses the publisher and P1 review with '+
    (standard?'adapter evidence':'a manual receipt'), async t => {
  const gap=step('gap', 'Pickup paused');
  gap.chrome.target={strategy:'snapshot',selector:'#pickup',role:'textbox',name:'Pickup location'};
  const {root, prepare, call} = fixture(t, [step('reference'), gap], {approved_step_ids:['gap']});
  const start = ok(prepare());
  const chrome = path.resolve(__dirname, '..');
  const suite = path.join(chrome, '..', 'ui-test');
  const publisher = (...args) => spawnSync(process.env.UI_TEST_PYTHON || 'python',
    ['-B', path.join(chrome, 'scripts/publish.py'), '--project', root, '--suite', suite, ...args],
    {encoding: 'utf8', timeout: 45000});
  const ready=ok(publisher('prepare', start.chrome_plan, '--approved-sha256', start.plan_sha256));
  const binding={pageId:1,targetId:'controlled-tab',timeOrigin:1000,url:'http://127.0.0.1:8000/'};
  const receipt=path.join(root,'receipt.json');
  let evidence;
  if (standard) {
    // Real plan, adapter and publisher. Only the field and MCP boundary are simulated.
    const {runChromeCase}=require('../scripts/chrome_step.cjs');
    const {observeStep}=require('../../explore/scripts/step_observation.cjs');
    let value;
    const field={count:()=>1,isVisible:()=>true,and:()=>field,inputValue:()=>value,
      evaluate:()=>({label:'Pickup location'}),ariaSnapshot:()=>'- textbox "Pickup location"'};
    const bound={binding,assertCurrent:async()=>{},assertTarget:async target=>target.selector==='#pickup',
      begin:async spec=>({cancel:async()=>{},finish:async()=>({
        ...await observeStep({locator:()=>field},spec,async()=>{}),binding
      })})};
    const invoke=async(tool,args)=>{
      if(tool==='take_snapshot')return {ref:'snapshot',text:'uid=1_2 textbox "Pickup location"'};
      assert.equal(tool,'fill');
      assert.deepEqual(args,{pageId:1,uid:'1_2',value:'Locker 17'});
      value=args.value;
      return {ref:'fill'};
    };
    evidence=await runChromeCase({bound,output:ready.output,plan_sha256:start.plan_sha256,
      call:invoke,tools:['take_snapshot','fill']});
    assert.equal(evidence.steps[0].status,'passed',evidence.steps[0].reason);
  } else {
    evidence={binding,steps:[{step_id:'gap',status:'passed',action_tool:'fill',action_receipt_ref:'fill',
      locator:{pageId:1,uid:'1_2',selector:'#pickup',snapshot_receipt_ref:'snapshot',
        snapshot_excerpt:'uid=1_2 textbox "Pickup location"'},
      readback:{binding,status:'passed',verification_actor:'playwright',actual_result:'Pickup location: Locker 17',
        control_result:{status:'passed',actual:{selector:'#pickup',label:'Pickup location',value:'Locker 17'}}}}]};
  }
  write(receipt,{run_id:'ROUND',plan_sha256:start.plan_sha256,...evidence,
    started_at:'2026-12-09T12:00:00+00:00',ended_at:'2026-12-09T12:00:01+00:00'});
  const originals = ok(publisher('publish', receipt));
  const delivery = path.join(root, 'delivery.json');
  write(delivery, originals);
  const final = ok(call('finish', 'ROUND', delivery));
  assert.equal(final.report_html, originals.report_html);
  assert.equal(read(final.stage_record).stage_type, 'explore-chrome');
  const {reviewP1} = require('../../review/scripts/p1_review.cjs');
  const review = await reviewP1({p1_handoff: final.p1_handoff});
  assert.equal(review.next_action, standard?'deliver':'ask-user');
  const current=read(originals.observations).cases[0].steps[0];
  assert.equal(current.monitoring.source,standard?'standard':'external');
  if (!standard) assert.ok(review.unresolved.some(item=>item.step_id==='gap' && item.current_anomaly));
  assert.deepEqual(review.entries.map(item => [item.step_id, item.classification, item.execution]),
    [['reference', 'reference', 'not-executed'], ['gap', 'insufficient-evidence', 'gap']]);
});

function nativeRead(id, hint=false) {
  const check={id:'site',target:'Site',area:'Filter',expected:'B',source:'codex-snapshot'};
  if (hint) check.read_hint='Only selected';
  return {...business(id,'Site list open'),business_object:'Pickup',result_checks:[check],
    chrome:{action:'read',risk_level:'r0-read-only',verify:{native:true},
      target:{strategy:'semantic',role:'textbox',name:'Site'}}};
}

test('Chrome P1 cannot prepare a gap plan with read_hint',t=>{
  const {root,request}=fixture(t,[nativeRead('probe',true)],{approved_step_ids:['probe']});
  assert.throws(()=>require(entry).prepare(root,request,sha(request)),/read_hint/);
  assert.equal(fs.existsSync(path.join(root,'P1评审','ROUND')),false);
  const input=read(request);
  input.draft.steps[0]=nativeRead('probe');
  write(request,input);
  assert.equal(require(entry).prepare(root,request,sha(request)).next_action,'explore');
});

test('Chrome P1 keeps a hinted but unavailable prior intent out of the approved plan',t=>{
  const draft={...nativeRead('probe',true),...business('probe')};
  const {root,request}=fixture(t,[draft],{approved_step_ids:['probe']});
  const result=require(entry).prepare(root,request,sha(request));
  assert.equal(result.next_action,'review');
  const handoff=read(result.p1_handoff);
  assert.equal(handoff.entries[0].unavailable,true);
  assert.equal(handoff.entries[0].execution,'not-executed');
  assert.deepEqual(handoff.approval.step_ids,[]);
  assert.deepEqual(handoff.draft.steps,[draft]);
  assert.deepEqual(fs.readdirSync(path.dirname(result.p1_handoff)),['p1-handoff.json']);
});

for (const mode of ['compare_only','review_only','unapproved']) {
  test('Chrome P1 keeps a hinted draft for '+mode+' without a new plan',t=>{
    const probe=nativeRead('probe',true);
    const {root,request}=fixture(t,[probe],{approved_step_ids:[]});
    const input=read(request);
    input.p0={id:'P0',steps:[business('source',probe.condition)],observations:null};
    if (mode!=='unapproved') input[mode]=true;
    write(request,input);
    const prepare=()=>require(entry).prepare(root,request,sha(request));
    const result=prepare();
    const dir=path.join(root,'P1评审','ROUND');
    if (mode==='compare_only') {
      assert.equal(result.next_action,'compare');
      assert.equal(result.entries[0].classification,'insufficient-evidence');
      assert.equal(fs.existsSync(dir),false);
      return;
    }
    assert.equal(result.next_action,'review');
    const handoff=read(result.p1_handoff);
    assert.deepEqual(handoff.draft,input.draft);
    assert.equal(handoff.entries[0].classification,'insufficient-evidence');
    assert.equal(handoff.entries[0].execution,'not-executed');
    const digest=sha(result.p1_handoff);
    assert.deepEqual(prepare(),result);
    assert.equal(sha(result.p1_handoff),digest);
    assert.deepEqual(fs.readdirSync(dir),['p1-handoff.json']);
    assert.deepEqual(fs.readdirSync(path.join(root,'运行')),['original']);
    assert.equal(fs.existsSync(path.join(root,'report')),false);
  });
}

test('Chrome P1 selects only approved checks, including any necessary arrival',t=>{
  const arrive=nativeRead('arrive',true), gap=nativeRead('gap');
  const {root,request}=fixture(t,[arrive,{...gap,requires:['arrive']}],{approved_step_ids:['arrive','gap']});
  const input=read(request), dir=path.join(root,'P1评审','ROUND');
  for (const cases of [[],[{steps:[gap]}]]) {
    input.draft.cases=cases;
    write(request,input);
    assert.throws(()=>require(entry).prepare(root,request,sha(request)),/read_hint/);
    assert.equal(fs.existsSync(dir),false);
  }
  input.approved_step_ids=['gap'];
  input.draft.steps[1]=gap;
  write(request,input);
  const result=require(entry).prepare(root,request,sha(request));
  assert.equal(result.next_action,'explore');
  const plan=read(result.chrome_plan);
  for (const owner of [plan,plan.original_case]) {
    assert.deepEqual(owner.steps.map(s=>s.step_id),['gap']);
    assert.deepEqual(owner.steps[0].result_checks,gap.result_checks);
  }
  assert.deepEqual(read(path.join(dir,'p1-selection.json')).draft,input.draft);
});

test('Chrome P1 checks the final nested Chrome action before reserving a run',t=>{
  const nested=step('extra','New site');
  nested.chrome.result_checks=nativeRead('extra',true).result_checks;
  const {root,request}=fixture(t,[nested],{approved_step_ids:['extra']});
  assert.throws(()=>require(entry).prepare(root,request,sha(request)),/read_hint/);
  assert.equal(fs.existsSync(path.join(root,'P1评审','ROUND')),false);
});
