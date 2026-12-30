/** Read the immutable Chrome P0 plan and prove semantic parity from its own observations. */
const fs = require('node:fs');
const path = require('node:path');
const {createHash} = require('node:crypto');
const {isDeepStrictEqual: equal} = require('node:util');

const digest = bytes => createHash('sha256').update(bytes).digest('hex');
const text = value => typeof value === 'string' && value.trim().length > 0;
const operations = {read:'read', aiInput: 'fill', aiTap: 'click', click: 'click', aiQuery: 'read'};
const assertedFields = (spec, fields) => fields.filter(key => Object.hasOwn(spec, key));

function readChromeCase(observations, archive, row) {
  if (archive.execution_method !== 'explore-chrome' || !/^[a-f0-9]{64}$/.test(archive.plan_sha256)) return null;
  try {
    const runDirectory = fs.realpathSync(path.dirname(observations));
    const source = fs.realpathSync(path.join(runDirectory, 'chrome-plan.json'));
    if (path.dirname(source) !== runDirectory) return null; // Keep the selected plan inside its own run.
    const bytes = fs.readFileSync(source);
    if (digest(bytes) !== archive.plan_sha256) return null;
    const plan = JSON.parse(bytes);
    const matches = (plan.cases ?? [plan]).filter(item => ['case_id', 'branch_id', 'attempt_ref']
      .every(key => item[key] === row[key]));
    if (plan.run_id !== row.run_id || matches.length !== 1) return null;
    const [selected] = matches;
    const binding = row.browser_binding;
    if (!binding || !Number.isInteger(binding.pageId) || binding.pageId < 0 || !Number.isFinite(binding.timeOrigin)
        || !text(binding.targetId) || !text(binding.url) || binding.url !== (selected.target_url ?? plan.target_url)) return null;
    if (Array.isArray(selected.steps)) return selected;
  } catch {
    return null; // Missing or changed provenance cannot support a cross-route reference.
  }
}

function readChromePlan(observations, archive, row) {
  return readChromeCase(observations,archive,row)?.steps ?? [];
}

function verifiedControl(spec, selected, observed) {
  if (!spec) return true;
  if (!text(spec.selector)) return false;
  const actual = observed.control_result;
  const fields = assertedFields(spec, ['selector', 'label', 'value']);
  return actual?.status === 'passed' && fields.every(key =>
    actual.actual?.[key] === spec[key] && selected.verify?.control?.[key] === spec[key]);
}

function verifiedVisible(spec, selected, observed) {
  if (!spec) return true;
  const original = selected.verify?.visible;
  const before = observed.before_readback;
  return observed.page_result?.status === 'passed' && observed.page_result.selector === spec.selector
    && observed.page_result.actual === spec.text && original?.selector === spec.selector && original.text === spec.text
    && (!Object.hasOwn(spec, 'before_text') || original.before_text === spec.before_text && before?.selector === spec.selector
        && before.actual === spec.before_text && before.verification_actor === 'playwright');
}

function verifiedResponse(spec, selected, observed) {
  if (!spec) return true;
  const original = selected.verify?.response;
  const result = observed.interface_result;
  return Boolean(original?.business && spec.business) && result?.status === 'passed'
    && ['origin', 'method', 'pathname', 'object'].every(key => equal(result[key], spec[key]) && equal(original[key], spec[key]))
    && result.field === spec.business.key && equal(result.actual, spec.business.value)
    && equal(original.business, spec.business);
}

function sourceImage(observations, row, step, matches = () => true) {
  const directory = fs.realpathSync(path.dirname(observations));
  return Array.isArray(step.images) && step.images.some(image => {
    if (!image || image.stage !== 'explore-chrome' || image.step_id !== step.step_id || !path.isAbsolute(image.path || '')
        || !['run_id', 'case_id', 'branch_id', 'attempt_ref'].every(key => image[key] === row[key])) return false;
    try {
      const filename = fs.realpathSync(image.path);
      const relative = path.relative(directory, filename);
      if (!relative || path.isAbsolute(relative) || relative === '..' || relative.startsWith('..' + path.sep)
          || !/^[a-f0-9]{64}$/.test(image.sha256)) return false;
      const bytes = fs.readFileSync(filename);
      return digest(bytes) === image.sha256 && matches(image, relative, bytes);
    } catch {
      return false;
    }
  });
}

function verifiedViewport(selected, observed, row, observations) {
  const locator = observed.locator;
  const visible = selected.verify?.visible;
  const before = observed.before_readback;
  if (observed.operation !== 'click' || observed.action_tool !== 'click_at' || locator.strategy !== 'viewport'
      || !text(visible?.before_text) || !text(visible.text) || visible.before_text === visible.text
      || before?.selector !== visible.selector || before.actual !== visible.before_text
      || before.verification_actor !== 'playwright' || !verifiedVisible(visible, selected, observed)
      || !text(locator.viewport_image) || !text(locator.viewport_receipt_ref)) return false;
  const {x, y, image_x, image_y, device_pixel_ratio: ratio} = locator;
  return [x, y, image_x, image_y, ratio].every(value => Number.isFinite(value) && value >= 0) && ratio > 0
    && Math.abs(x * ratio - image_x) <= 1e-6 && Math.abs(y * ratio - image_y) <= 1e-6
    && sourceImage(observations, row, observed, (image, relative, bytes) => image.point === 'before'
      && image.source_ref === locator.viewport_receipt_ref && relative === path.normalize(locator.viewport_image)
      && bytes.length >= 24 && bytes.subarray(0, 8).toString('hex') === '89504e470d0a1a0a'
      && bytes.toString('ascii', 12, 16) === 'IHDR'
      && image_x < bytes.readUInt32BE(16) && image_y < bytes.readUInt32BE(20));
}

const {verifiedResult} = require('./p1_facts.cjs');

function provenChrome(p1, selected, observed, row, observations, sameIntent) {
  if (!selected || !observed || !verifiedResult(p1,observed) || !text(observed.actual_result)
      || observed.action_actor !== 'chrome-devtools-mcp' || observed.verification_actor !== 'playwright'
      || !text(observed.action_receipt_ref) || observed.locator?.pageId !== row.browser_binding.pageId) return false;
  const viewport = selected.target?.strategy === 'viewport';
  if (!text(p1.business_object) || p1.business_object !== selected.business_object
      || !sameIntent(p1, {...selected, action: selected.intent})
      || !equal(p1.data, selected.data)
      || observed.action !== selected.intent || observed.expected_result !== selected.expected_result
      || operations[p1.operation] !== selected.action || observed.operation !== selected.action
      || observed.action_tool !== (viewport ? 'click_at' : selected.action === 'read' ? 'take_snapshot' : selected.action)) return false;
  if (!viewport && (!text(observed.locator.uid) || !text(observed.locator.snapshot_excerpt)
      || !observed.locator.snapshot_excerpt.split(/\s+/).includes('uid=' + observed.locator.uid))) return false;
  if (selected.action === 'fill') {
    const expectedValue = p1.observe?.control?.value ?? p1.expect?.value ?? p1.value;
    if (p1.value !== selected.value
        || !verifiedControl({selector: p1.business_object, value: expectedValue}, selected, observed)) return false;
  }
  if (!viewport && selected.action === 'click' && observed.locator.selector !== p1.business_object) return false;
  if (selected.action === 'read' && observed.control_result?.actual?.selector !== p1.business_object
      && observed.page_result?.selector !== p1.business_object) return false;
  if (!verifiedControl(p1.observe?.control, selected, observed) || !verifiedVisible(p1.observe?.visible, selected, observed)
      || !verifiedResponse(p1.observe?.response, selected, observed)) return false;
  const expect = p1.expect;
  if (expect && (
    Object.hasOwn(expect, 'value') && !verifiedControl({selector: expect.selector, value: expect.value}, selected, observed)
    || Object.hasOwn(expect, 'text') && !verifiedVisible({selector: expect.selector, text: expect.text}, selected, observed)
    || Object.hasOwn(expect, 'visible') && (expect.visible !== true ||
        !(verifiedControl({selector: expect.selector}, selected, observed) ||
          text(selected.verify?.visible?.text) &&
          verifiedVisible({selector: expect.selector, text: selected.verify.visible.text}, selected, observed)))
  )) return false;
  return !viewport || verifiedViewport(selected, observed, row, observations);
}

module.exports = {readChromeCase, readChromePlan, provenChrome};
