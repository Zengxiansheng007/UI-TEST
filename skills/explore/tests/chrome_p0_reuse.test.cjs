const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {createHash} = require('node:crypto');
const test = require('node:test');
const {classifyP1, runP1Exploration} = require('../scripts/p1_exploration.cjs');

const digest = bytes => createHash('sha256').update(bytes).digest('hex');
function inputs(t) {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'web84-chrome-p0-'));
  t.after(() => {
    const resolved = fs.realpathSync(root);
    assert.equal(path.dirname(resolved), fs.realpathSync(os.tmpdir()));
    assert.ok(path.basename(resolved).startsWith('web84-chrome-p0-'));
    fs.rmSync(resolved, {recursive: true});
  });
  const run = fs.mkdtempSync(path.join(root, 'chrome-run-'));
  const observations = path.join(run, 'observations.json');
  const original = path.join(run, 'chrome-plan.json');
  const url = 'http://127.0.0.1:18484/';
  const common = {
    step_id: 'fill-reference', condition: 'Reference is blank on the initial form', business_object: '#reference',
    expected_result: 'Reference = WEB84-P0',
  };
  const step = {...common, action: 'Set Reference', phase: 'test', operation: 'aiInput', target: 'Reference',
    value: 'WEB84-P0', expect: {selector: '#reference', value: 'WEB84-P0'},
    observe: {control: {selector: '#reference', label: 'Reference', value: 'WEB84-P0'}}};
  const verify = {control: {selector: '#reference', label: 'Reference', value: 'WEB84-P0'}};
  const plan = {run_id: 'p0-live-shape', case_id: 'CASE-STAGES', branch_id: 'main', attempt_ref: '1', target_url: url,
    steps: [{...common, intent: step.action, action: 'fill', value: 'WEB84-P0', verify}]};
  const raw = Buffer.from(JSON.stringify(plan));
  fs.writeFileSync(original, raw);
  const ref = path.join(run, 'control.png');
  const image = Buffer.from('controlled image bytes');
  fs.writeFileSync(ref, image);
  const identities = {run_id: plan.run_id, case_id: plan.case_id, branch_id: plan.branch_id, attempt_ref: plan.attempt_ref};
  const archive = {stage: 'explore-chrome', execution_method: 'explore-chrome', run_id: plan.run_id, plan_sha256: digest(raw), cases: [{
    ...identities, browser_binding: {pageId: 2, url, timeOrigin: 100, targetId: 'fixture-target'},
    steps: [{step_id: step.step_id, action: step.action, expected_result: step.expected_result, operation: 'fill',
      status: 'passed', action_actor: 'chrome-devtools-mcp', action_tool: 'fill', action_receipt_ref: 'mcp-tool-call-8',
      locator: {pageId: 2, uid: 'test_1', snapshot_excerpt: 'uid=test_1 textbox "Reference"'},
      verification_actor: 'playwright', actual_result: 'Verified Reference independently',
      control_result: {status: 'passed', actual: verify.control}, images: [{...identities, step_id: step.step_id,
        stage: 'explore-chrome', path: ref, sha256: digest(image)}]}],
  }]};
  const write = () => fs.writeFileSync(observations, JSON.stringify(archive));
  write();
  return {root, original, archive, write, p0: {id: plan.case_id, ...identities, observations, steps: [step]},
    draft: {id: plan.case_id, version: 'P1', status: 'complete', steps: [structuredClone(step)]}};
}

test('Chrome fill is reusable for Midscene aiInput after exact object, value and independent readback', async (t) => {
  const {root, p0, draft} = inputs(t);
  const [entry] = classifyP1(p0, draft);
  assert.equal(entry.classification, 'reference');
  assert.equal(entry.p0_ref.step_id, 'fill-reference');
  assert.equal(entry.p0_ref.attempt_ref, '1');
  const delivery = await runP1Exploration({outputRoot: root, runId: 'p1-web84', p0, draft});
  assert.equal(delivery.report_html, undefined);
  assert.equal(fs.existsSync(path.join(root, '运行')), false);
  assert.equal(JSON.parse(fs.readFileSync(delivery.p1_handoff, 'utf8')).entries[0].execution, 'not-executed');
});

test('ordinary fields use independent readback without an image, wrong fields and changed plans fail', (t) => {
  const {p0, draft, archive, original, write} = inputs(t);
  const row = archive.cases[0].steps[0];
  const base = structuredClone(row);
  row.control_result.actual.selector = '#range';
  write();
  assert.equal(classifyP1(p0, draft)[0].classification, 'insufficient-evidence');
  Object.assign(row, structuredClone(base));
  row.images = [];
  write();
  assert.equal(classifyP1(p0, draft)[0].classification, 'reference');
  const color = structuredClone(draft);
  color.steps[0].evidence_required = 'color';
  assert.equal(classifyP1(p0, color)[0].classification, 'insufficient-evidence');
  Object.assign(row, structuredClone(base));
  write();
  const revised = structuredClone(draft);
  revised.steps[0].condition = 'Reference is already saved';
  assert.equal(classifyP1(p0, revised)[0].classification, 'new-branch');
  fs.appendFileSync(original, '\n');
  assert.equal(classifyP1(p0, draft)[0].classification, 'insufficient-evidence');
});

test('Chrome P0 reuse binds the actual response origin, request object and business data', t => {
  const {draft, p0, original, archive, write} = inputs(t);
  const plan = JSON.parse(fs.readFileSync(original));
  const response = {origin:'http://127.0.0.1:18484', method:'POST', pathname:'/submit',
    object:{source:'json', key:'reference', value:'WEB84-P0'}, business:{key:'saved', value:true}};
  const data = {reference:'WEB84-P0', mode:'pickup'};
  Object.assign(draft.steps[0], {data, observe:{...draft.steps[0].observe, response}});
  Object.assign(plan.steps[0], {data, verify:{...plan.steps[0].verify, response}});
  const bytes = JSON.stringify(plan);
  fs.writeFileSync(original, bytes);
  archive.plan_sha256 = digest(bytes);
  const row = archive.cases[0].steps[0];
  row.interface_result = {origin:response.origin, method:'POST', pathname:'/submit', object:response.object,
    field:'saved', actual:true, status:'passed'};
  write();
  assert.equal(classifyP1(p0, draft)[0].classification, 'reference');
  const alternate = structuredClone(draft);
  alternate.steps[0].observe.response.origin = 'http://127.0.0.1:18485';
  assert.equal(classifyP1(p0, alternate)[0].classification, 'insufficient-evidence');
  alternate.steps[0].observe.response.origin = response.origin;
  alternate.steps[0].data.mode = 'delivery';
  assert.equal(classifyP1(p0, alternate)[0].classification, 'insufficient-evidence');
  delete row.interface_result.origin;
  write();
  assert.equal(classifyP1(p0, draft)[0].classification, 'insufficient-evidence');
});

test('a verified Chrome viewport click supports a Midscene reference using the bound original image', t => {
  const {draft, p0, original, archive, write} = inputs(t);
  const plan = JSON.parse(fs.readFileSync(original));
  const selected = plan.steps[0];
  const visible = {selector:'#result', before_text:'Unselected', text:'Green'};
  const common = {business_object:'#green-icon', expected_result:'Green', condition:'No icon selected'};
  const step = {...draft.steps[0], ...common, operation:'aiTap', target:'green icon', action:'Click green icon',
    expect:{selector:'#result', text:'Green'}, observe:{visible}};
  delete step.value;
  draft.steps = [step];
  p0.steps = [step];
  Object.assign(selected, common, {intent:step.action, action:'click', target:{strategy:'viewport'}, verify:{visible}});
  delete selected.value;
  const bytes = JSON.stringify(plan);
  fs.writeFileSync(original, bytes);
  archive.plan_sha256 = digest(bytes);
  const row = archive.cases[0].steps[0];
  const image = row.images[0];
  const png = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aoloAAAAASUVORK5CYII=', 'base64');
  fs.writeFileSync(image.path, png);
  Object.assign(image, {sha256:digest(png), point:'before', source_ref:'viewport-receipt'});
  Object.assign(row, {action:step.action, expected_result:'Green', operation:'click', action_tool:'click_at',
    locator:{pageId:2, strategy:'viewport', x:0.5, y:0.5, image_x:0.5, image_y:0.5, device_pixel_ratio:1,
      viewport_image:path.basename(image.path), viewport_receipt_ref:image.source_ref},
    before_readback:{selector:visible.selector, actual:visible.before_text, verification_actor:'playwright'},
    page_result:{selector:visible.selector, actual:visible.text, status:'passed'}});
  write();
  assert.equal(classifyP1(p0, draft)[0].classification, 'reference');
  const differentBefore = structuredClone(draft);
  differentBefore.steps[0].observe.visible.before_text = 'Already selected';
  assert.equal(classifyP1(p0, differentBefore)[0].classification, 'insufficient-evidence');
  const x = row.locator.image_x;
  delete row.locator.image_x;
  write();
  assert.equal(classifyP1(p0, draft)[0].classification, 'insufficient-evidence');
  row.locator.image_x = x;
  delete image.sha256;
  write();
  assert.equal(classifyP1(p0, draft)[0].classification, 'insufficient-evidence');
});
