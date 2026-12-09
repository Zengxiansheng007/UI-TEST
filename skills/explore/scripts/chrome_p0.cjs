/** Read the immutable Chrome P0 plan and prove semantic parity from its own observations. */
const fs = require('node:fs');
const path = require('node:path');
const {createHash} = require('node:crypto');

const digest = bytes => createHash('sha256').update(bytes).digest('hex');
const text = value => typeof value === 'string' && value.trim().length > 0;
const operations = {aiInput: 'fill', aiTap: 'click', click: 'click', aiQuery: 'read'};
const assertedFields = (spec, fields) => fields.filter(key => Object.hasOwn(spec, key));

function readChromePlan(observations, archive, row) {
  if (archive.execution_method !== 'explore-chrome' || !/^[a-f0-9]{64}$/.test(archive.plan_sha256)) return [];
  try {
    const runDirectory = fs.realpathSync(path.dirname(observations));
    const source = fs.realpathSync(path.join(runDirectory, 'chrome-plan.json'));
    if (path.dirname(source) !== runDirectory) return []; // Keep the selected plan inside its own run.
    const bytes = fs.readFileSync(source);
    if (digest(bytes) !== archive.plan_sha256) return [];
    const plan = JSON.parse(bytes);
    if (!['run_id', 'case_id', 'branch_id', 'attempt_ref'].every(key => plan[key] === row[key])) return [];
    const binding = row.browser_binding;
    if (!binding || !Number.isInteger(binding.pageId) || binding.pageId < 0 || !Number.isFinite(binding.timeOrigin)
        || !text(binding.targetId) || !text(binding.url) || binding.url !== plan.target_url) return [];
    return Array.isArray(plan.steps) ? plan.steps : [];
  } catch {
    return []; // Missing or changed provenance cannot support a cross-route reference.
  }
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
  return observed.page_result?.status === 'passed' && observed.page_result.selector === spec.selector
    && observed.page_result.actual === spec.text && selected.verify?.visible?.selector === spec.selector
    && selected.verify.visible.text === spec.text;
}

function verifiedResponse(spec, selected, observed) {
  if (!spec) return true;
  const original = selected.verify?.response;
  const result = observed.interface_result;
  return Boolean(original?.business && spec.business) && result?.status === 'passed'
    && ['method', 'pathname', 'object'].every(key => result[key] === spec[key] && original[key] === spec[key])
    && result.field === spec.business.key && result.actual === spec.business.value
    && original.business.key === spec.business.key && original.business.value === spec.business.value;
}

function sourceImage(observations, row, step) {
  const directory = fs.realpathSync(path.dirname(observations));
  return Array.isArray(step.images) && step.images.some(image => {
    if (!image || image.stage !== 'explore-chrome' || image.step_id !== step.step_id || !path.isAbsolute(image.path || '')
        || !['run_id', 'case_id', 'branch_id', 'attempt_ref'].every(key => image[key] === row[key])) return false;
    try {
      const filename = fs.realpathSync(image.path);
      const relative = path.relative(directory, filename);
      return Boolean(relative) && !path.isAbsolute(relative) && relative !== '..' && !relative.startsWith('..' + path.sep)
        && digest(fs.readFileSync(filename)) === image.sha256;
    } catch {
      return false;
    }
  });
}

function provenChrome(p1, selected, observed, row, observations, sameIntent) {
  if (!selected || !observed || observed.status !== 'passed' || !text(observed.actual_result)
      || observed.action_actor !== 'chrome-devtools-mcp' || observed.verification_actor !== 'playwright'
      || !text(observed.action_receipt_ref) || observed.locator?.pageId !== row.browser_binding.pageId
      || !text(observed.locator.uid) || !text(observed.locator.snapshot_excerpt)
      || !observed.locator.snapshot_excerpt.split(/\s+/).includes('uid=' + observed.locator.uid)) return false;
  if (!text(p1.business_object) || p1.business_object !== selected.business_object
      || !sameIntent(p1, {...selected, action: selected.intent})
      || observed.action !== selected.intent || observed.expected_result !== selected.expected_result
      || operations[p1.operation] !== selected.action || observed.operation !== selected.action
      || observed.action_tool !== (selected.action === 'read' ? 'take_snapshot' : selected.action)) return false;
  if (selected.action === 'fill' && (p1.value !== selected.value
      || !verifiedControl({selector: p1.business_object, value: p1.value}, selected, observed))) return false;
  if (selected.action === 'click' && observed.locator.selector !== p1.business_object) return false;
  if (selected.action === 'read' && observed.control_result?.actual?.selector !== p1.business_object
      && observed.page_result?.selector !== p1.business_object) return false;
  if (!verifiedControl(p1.observe?.control, selected, observed) || !verifiedVisible(p1.observe?.visible, selected, observed)
      || !verifiedResponse(p1.observe?.response, selected, observed)) return false;
  const expect = p1.expect;
  if (expect && (
    Object.hasOwn(expect, 'value') && !verifiedControl({selector: expect.selector, value: expect.value}, selected, observed)
    || Object.hasOwn(expect, 'text') && !verifiedVisible({selector: expect.selector, text: expect.text}, selected, observed)
    || Object.hasOwn(expect, 'visible') && (expect.visible !== true
        || !verifiedControl({selector: expect.selector}, selected, observed))
  )) return false;
  return sourceImage(observations, row, observed);
}

module.exports = {readChromePlan, provenChrome};
