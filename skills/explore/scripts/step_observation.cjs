/** Same-page, read-only observations around a single caller-owned business action. */
const noAssertion = () => ({status:'not-required'});
const textValue = value => typeof value === 'string' && value.trim().length > 0;
const bound = spec => spec.timeoutMs ?? 3000;

async function readControl(page, {selector}) {
  const scoped = page.locator(selector);
  const gap = '字段关联未核实';
  if (await scoped.count() !== 1) return {selector,label:null,gap:gap+'（目标缺失或不唯一）'};
  const roles = ['button','link','checkbox','radio','switch','textbox','searchbox','combobox','listbox','option','spinbutton','slider','tab','menuitem','menuitemcheckbox','menuitemradio','treeitem'];
  const controls = ['input','select','textarea','button','a[href]','[contenteditable=true]',...roles.map(role => '[role="'+role+'"]')];
  const target = scoped.and(page.locator(controls.join(','))); // Never snapshot an entire form or dialog.
  if (await target.count() !== 1) return {selector,label:null,gap:gap+'（目标不是控件）'};
  if (!await target.isVisible()) return {selector,label:null,gap:gap+'（目标不可见）'};
  try {
    const data = await target.evaluate(el => {
      const text = node => node?.textContent.trim();
      const ref = el.getAttribute('aria-labelledby')?.trim().split(/\s+/) || [];
      const names = ref.map(id => text(el.getRootNode().getElementById(id)));
      const native = Array.from(el.labels || [], label => {
        const copy = label.cloneNode(true);
        copy.querySelectorAll('select,textarea,input,button').forEach(control => control.remove());
        return text(copy);
      }).filter(Boolean).join(' ');
      const label = ref.length && names.every(Boolean) ? names.join(' ') :
        el.getAttribute('aria-label') || native || null;
      const owner = el.closest('dialog,[role=dialog],form,[role=form]') || el.form;
      const state = {};
      if (el.tagName === 'SELECT') state.selected = Array.from(el.selectedOptions, o => o.label);
      if (['radio','checkbox'].includes(el.type)) state.checked = el.checked;
      for (const key of ['selected','checked','expanded','disabled','pressed']) {
        if (el.hasAttribute('aria-'+key)) state['aria-'+key] = el.getAttribute('aria-'+key);
      }
      if ('disabled' in el) state.disabled = el.matches(':disabled');
      return {label,id:el.id || null,test_id:el.getAttribute('data-testid'),name:el.getAttribute('name'),
        container:owner ? {type:owner.getAttribute('role') || owner.localName,id:owner.id || null,
          name:owner.getAttribute('aria-label') || owner.getAttribute('name')} : null,state};
    },undefined,{timeout:1500});
    const line = (await target.ariaSnapshot({timeout:1500})).split('\n')[0];
    const match = /^\s*- ([\w-]+)(?: "((?:[^"\\]|\\.)*)")?/.exec(line);
    const accessible_name = match?.[2]?.replace(/\\(["\\])/g,'$1') || null;
    return {selector,...data,role:match?.[1] || null,accessible_name,...(!data.label && {gap})};
  } catch { return {selector,label:null,gap:gap+'（无法读取当前目标）'}; }
}

async function verifyControl(page, spec) {
  if (!spec || !Object.hasOwn(spec, 'value') && !Object.hasOwn(spec, 'label')) return {};
  const control = await readControl(page, spec);
  const expected = {};
  const actual = {selector:spec.selector};
  if (Object.hasOwn(spec, 'label')) {
    expected.label = spec.label;
    actual.label = control.label || control.accessible_name || null;
  }
  if (Object.hasOwn(spec, 'value')) {
    expected.value = spec.value;
    actual.value = null;
    if (!control.gap || control.role) {
      try { actual.value = await page.locator(spec.selector).inputValue({timeout:bound(spec)}); }
      catch { /* A missing or unreadable control cannot pass the value check. */ }
    }
  }
  const status = Object.keys(expected).every(key => actual[key] === expected[key]) ? 'passed' : 'failed';
  return {control,control_result:{status,expected,actual}};
}

async function readVisible(page, spec) {
  if (!spec) return noAssertion();
  const target = page.locator(spec.selector);
  try {
    const regex = new RegExp('^'+spec.text.replace(/[.*+?^${}()|[\]\\]/g,'\\$&')+'$');
    await target.filter({hasText:regex}).waitFor({state:'visible',timeout:bound(spec)});
  } catch { /* The requested result may not appear. Inspect the currently scoped result once. */ }
  const failure = (cause,reason) => ({status:'failed',selector:spec.selector,expected:spec.text,cause,reason});
  try {
    const count = await target.count();
    if (count > 1) return failure('ambiguous','目标不唯一');
    if (!count) return failure('absent','未找到目标');
    if (!await target.isVisible()) return failure('hidden','目标不可见');
    const actual = await target.innerText({timeout:bound(spec)});
    return actual.trim() === spec.text ? {status:'passed',selector:spec.selector,actual} :
      {...failure('mismatch','可见文字与预期不符'),actual};
  } catch { return failure('unavailable','当前目标无法读取'); }
}

function watchResponse(page, spec) {
  const scalar = v => typeof v === 'boolean' || typeof v === 'string' || Number.isFinite(v) || v === null;
  if (!textValue(spec.origin) || new URL(spec.origin).origin !== spec.origin || !spec.pathname?.startsWith('/') ||
      !/^[A-Z]+$/.test(spec.method) || !['query','json'].includes(spec.object?.source) ||
      ![spec.object?.key,spec.business?.key].every(textValue) ||
      ![spec.object?.value,spec.business?.value].every(scalar) ||
      (spec.object.source === 'query' && typeof spec.object.value !== 'string') ||
      !Number.isInteger(bound(spec)) || bound(spec)<1 || bound(spec)>60000)
    throw new TypeError('Invalid passive response expectation');
  const pending = new Set();
  let resolve;
  const first = new Promise(done => { resolve = done; });
  const insufficient = reason => ({status:'insufficient',reason:'接口证据不足（'+reason+'）'});
  const request = req => {
    try {
      const url = new URL(req.url());
      if (req.frame() !== page.mainFrame() || req.redirectedFrom() || req.method() !== spec.method ||
          url.origin !== spec.origin || url.pathname !== spec.pathname) return;
      const {source,key,value} = spec.object;
      const body = source === 'json' ? JSON.parse(req.postData()) : undefined;
      const match = source === 'query' ? url.searchParams.getAll(key).length === 1 && url.searchParams.get(key) === value :
        body && Object.hasOwn(body,key) && body[key] === value;
      if (match) pending.add(req);
    } catch { /* Traffic with no attributable frame or object stays outside this assertion. */ }
  };
  const response = async res => {
    if (!pending.has(res.request())) return;
    const http_status = res.status();
    try {
      if (!res.ok()) return resolve({status:'failed',http_status,reason:'接口返回非成功 HTTP 状态'});
      const body = await res.json();
      const {key,value} = spec.business;
      if (!body || !Object.hasOwn(body,key) || !scalar(body[key])) return resolve(insufficient('缺少可核验的业务字段'));
      const actual = body[key];
      resolve({status:actual === value ? 'passed':'failed',http_status,field:key,expected:value,actual,
        reason:actual === value ? '接口业务结果符合预期':'接口业务结果不符'});
    } catch { resolve(insufficient('响应业务字段不可读')); }
  };
  page.on('request',request);
  page.on('response',response);
  return {
    async finish() {
      // Stop admitting requests at the end of the action/UI observation. Only await already observed requests.
      page.off('request',request);
      if (pending.size !== 1) return insufficient(pending.size ? '有多个同对象请求，归属不唯一':'本步未观察到该对象的请求');
      let timer;
      try {
        return await Promise.race([first,new Promise(done => { timer = setTimeout(() => done(insufficient('未收到可读响应')),bound(spec)); })]);
      } finally { clearTimeout(timer); }
    },
    close() { page.off('request',request); page.off('response',response); }
  };
}


async function observeStep(page, spec, action) {
  if (typeof action !== 'function' || !spec || ![spec.control,spec.visible,spec.response].some(Boolean))
    throw new TypeError('Expected a business action and scoped observations');
  if (spec.control && !textValue(spec.control.selector) || spec.visible &&
      (!textValue(spec.visible.selector) || !textValue(spec.visible.text) || !Number.isInteger(bound(spec.visible)) || bound(spec.visible)<1))
    throw new TypeError('Invalid scoped UI observation');
  const watch = spec.response && watchResponse(page,spec.response);
  try {
    await action();
    const {control:checkedControl,control_result} = await verifyControl(page,spec.control);
    const control = checkedControl || spec.control && await readControl(page,spec.control);
    const page_result = await readVisible(page,spec.visible);
    const interface_result = watch ? await watch.finish() : noAssertion();
    if (watch) Object.assign(interface_result,{origin:spec.response.origin,method:spec.response.method,
      pathname:spec.response.pathname,object:spec.response.object});
    const status = [page_result.status,interface_result.status,control_result?.status].includes('failed') ? 'failed' :
      interface_result.status === 'insufficient' || (control?.gap && !spec.visible && !watch) ? 'blocked' : 'passed';
    const actual_result = [control && ('字段 '+JSON.stringify(control)),
      control_result && ('字段回读 '+JSON.stringify(control_result.actual)),
      '页面 '+(page_result.actual ?? page_result.reason ?? '无需核验'),
      interface_result.reason || '接口无需核验'].filter(Boolean).join('。');
    return {...(control && {control}),...(control_result && {control_result}),
      page_result,interface_result,status,actual_result,verification_actor:'playwright'};
  } finally { watch?.close(); }
}
module.exports = {observeStep};
