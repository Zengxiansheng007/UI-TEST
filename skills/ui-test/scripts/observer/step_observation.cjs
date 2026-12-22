/** Same-page, read-only observations around a single caller-owned business action. */
const noAssertion = () => ({status:'not-required'});
const textValue = value => typeof value === 'string' && value.trim().length > 0;
const bound = spec => spec.timeoutMs ?? 3000;

async function readControl(page, {selector}, authorize) {
  authorize?.();
  const scoped = page.locator(selector);
  const gap = '字段关联未核实';
  if (await scoped.count() !== 1) return {selector,label:null,gap:gap+'（目标缺失或不唯一）'};
  const roles = ['button','link','checkbox','radio','switch','textbox','searchbox','combobox','listbox','option','spinbutton','slider','tab','menuitem','menuitemcheckbox','menuitemradio','treeitem'];
  const controls = ['input','select','textarea','button','a[href]','[contenteditable=true]',...roles.map(role => '[role="'+role+'"]')];
  authorize?.();
  const target = scoped.and(page.locator(controls.join(','))); // Never snapshot an entire form or dialog.
  if (await target.count() !== 1) return {selector,label:null,gap:gap+'（目标不是控件）'};
  authorize?.();
  if (!await target.isVisible()) return {selector,label:null,gap:gap+'（目标不可见）'};
  try {
    authorize?.();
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
    authorize?.();
    const line = (await target.ariaSnapshot({timeout:1500})).split('\n')[0];
    const match = /^\s*- ([\w-]+)(?: "((?:[^"\\]|\\.)*)")?/.exec(line);
    const accessible_name = match?.[2]?.replace(/\\(["\\])/g,'$1') || null;
    return {selector,...data,role:match?.[1] || null,accessible_name,...(!data.label && {gap})};
  } catch { return {selector,label:null,gap:gap+'（无法读取当前目标）'}; }
}

async function verifyControl(page, spec, authorize) {
  const control = await readControl(page, spec, authorize);
  if (!Object.hasOwn(spec, 'value') && !Object.hasOwn(spec, 'label')) return {control};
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
      authorize?.();
      try { actual.value = await page.locator(spec.selector).inputValue({timeout:bound(spec)}); }
      catch { /* A missing or unreadable control cannot pass the value check. */ }
    }
  }
  const status = Object.keys(expected).every(key => actual[key] === expected[key]) ? 'passed' : 'failed';
  return {control,control_result:{status,expected,actual}};
}

async function visibleState(scope, spec, timeout, beforeAction, authorize) {
  authorize?.();
  const target = scope.locator(spec.selector);
  const failure = (cause,reason) => ({status:'failed',selector:spec.selector,expected:spec.text,cause,reason});
  try {
    const count = await target.count();
    if (count > 1) return failure('ambiguous','目标不唯一');
    if (!count) return failure('absent','未找到目标');
    authorize?.();
    if (!await target.isVisible()) return failure('hidden','目标不可见');
    authorize?.();
    const actual = (await target.innerText({timeout})).trim();
    return actual === spec.text ? {status:'passed',selector:spec.selector,actual} :
      {...failure('mismatch','可见文字与预期不符'),actual};
  } catch (error) {
    // A failed host call does not establish a business precondition mismatch.
    authorize?.();
    if (beforeAction) throw error;
    return failure('unavailable','当前目标无法读取');
  }
}

async function beforeChange(scope, spec, authorize) {
  if (!spec?.require_change && spec?.before_text === undefined) return;
  const state = await visibleState(scope,spec,bound(spec),true,authorize);
  if (state.cause==='ambiguous' ||
      spec.before_text !== undefined && state.actual !== spec.before_text)
    throw new Error('E_CHROME_PRECONDITION');
  return state.actual === undefined ? {state:state.cause} : {state:'visible',actual:state.actual};
}

async function waitForCheck(spec, elapsed, inspect, ready) {
  const remaining = () => Math.max(0,bound(spec)-elapsed());
  let last;
  while (remaining() > 0) {
    const result = await inspect(Math.max(1,Math.ceil(remaining())));
    if (remaining() <= 0) break;
    if (ready(result)) return result;
    last = result;
    // Re-read only the named UI element. No request is ever made by the verifier.
    await new Promise(done => setTimeout(done,Math.min(25,remaining())));
  }
  return last;
}

function timedOut(spec) {
  return {status:'failed',selector:spec.selector,cause:'timeout',reason:'未在本步时限内完成回读'};
}

async function readVisible(scope, spec, baseline, elapsed, rejectedText, authorize) {
  if (!spec) return noAssertion();
  return await waitForCheck(spec,elapsed,async timeout => {
    const result = await visibleState(scope,spec,timeout,false,authorize);
    if (!baseline) return result;
    if (result.status === 'passed' && result.actual === baseline.actual)
      return {...result,status:'failed',cause:'unchanged',reason:'仍为动作前的结果，未核实本次变化',baseline};
    return {...result,baseline};
  // A fresh refusal is conclusive page evidence even when it contradicts the
  // expected text. The passive response window still checks for duplicate events.
  },result => result.status === 'passed' || (baseline && textValue(rejectedText) &&
    result.actual === rejectedText && result.actual !== baseline.actual)) ?? {...timedOut(spec),expected:spec.text,baseline};
}

function watchResponse(page, spec, frame, timing, clock, write, {startAtDispatch=false}={}) {
  const scalar = v => typeof v === 'boolean' || typeof v === 'string' || Number.isFinite(v) || v === null;
  if (!textValue(spec.origin) || new URL(spec.origin).origin !== spec.origin || !spec.pathname?.startsWith('/') ||
      !/^[A-Z]+$/.test(spec.method) || !['query','json'].includes(spec.object?.source) ||
      ![spec.object?.key,spec.business?.key].every(textValue) ||
      ![spec.object?.value,spec.business?.value].every(scalar) ||
      (spec.object.source === 'query' && typeof spec.object.value !== 'string') ||
      !Number.isInteger(bound(spec)) || bound(spec)<1 || bound(spec)>60000)
    throw new TypeError('Invalid passive response expectation');
  const pending = new Map();
  // A native call can await approval after the listener is armed. Its response
  // offsets and timer must share one dispatch origin. Legacy steps keep their
  // existing clock, shared with UI checks.
  let started, origin = 0;
  const elapsed = () => clock() - origin;
  let closed = false, result, responses = 0;
  const expired = () => closed || started === undefined || elapsed() >= bound(spec);
  const insufficient = reason => ({status:'insufficient',reason:'接口证据不足（'+reason+'）'});
  const request = req => {
    try {
      const url = new URL(req.url());
      const at = req.timing?.().startTime;
      if (expired() || req.frame() !== frame || (at > 0 && at < started) ||
          req.redirectedFrom() || req.method() !== spec.method ||
          url.origin !== spec.origin || url.pathname !== spec.pathname) return;
      const {source,key,value} = spec.object;
      const body = source === 'json' ? JSON.parse(req.postData()) : undefined;
      const match = source === 'query' ? url.searchParams.getAll(key).length === 1 && url.searchParams.get(key) === value :
        body && Object.hasOwn(body,key) && body[key] === value;
      if (match) {
        pending.set(req,{start_ms:elapsed(),transport:'pending'});
        timing.request_ms ??= elapsed();
      }
    } catch { /* Traffic with no attributable frame or object stays outside this assertion. */ }
  };
  const inspect = async (res,event) => {
    const http_status = res.status();
    try {
      if (!write && !res.ok()) return {status:'failed',http_status,reason:'接口返回非成功 HTTP 状态'};
      const body = await res.json();
      const {key,value} = spec.business;
      const identity = {};
      if (write) {
        const field = spec.object.key;
        if (!body || !Object.hasOwn(body,field) || !scalar(body[field]))
          return {...insufficient('响应缺少对象标识'),http_status};
        identity.response_object = body[field] === spec.object.value ? body[field] : null;
        if (body[field] !== spec.object.value)
          return {...insufficient('响应对象与本步不符'),http_status,...identity};
      }
      if (!body || !Object.hasOwn(body,key) || !scalar(body[key])) return {...insufficient('缺少可核验的业务字段'),...identity};
      const actual = body[key];
      if (write && typeof actual !== 'boolean')
        return {...insufficient('受理字段不是布尔值'),http_status,field:key,expected:value,actual:typeof actual==='string' && !['true','false'].includes(actual)?null:actual,...identity};
      if (write && !res.ok() && actual !== false)
        return {...insufficient('HTTP 状态不能证明业务成功'),http_status,...identity};
      if (write?.required && !expired()) {
        event.required = Object.fromEntries(write.required
          .filter(name=>Object.hasOwn(body,name) && typeof body[name]==='boolean')
          .map(name=>[name,body[name]]));
      }
      return {status:actual === value ? 'passed':'failed',http_status,field:key,expected:value,actual,...identity,
        reason:actual === value ? '接口业务结果符合预期':'接口业务结果不符'};
    } catch { return insufficient('响应业务字段不可读'); }
  };
  const response = async res => {
    const req = res.request();
    if (expired() || !pending.has(req)) return;
    // Some Playwright transports populate timing only when the response arrives.
    const at = req.timing?.().startTime;
    if (at > 0 && at < started) { pending.delete(req); return; }
    const event = pending.get(req);
    event.response_ms = elapsed();
    event.http_status = res.status();
    responses++;
    if (responses !== 1 && !write) return;
    const observed = await inspect(res,event);
    if (!expired()) {
      if (write && ['passed','failed'].includes(observed.status)) event.accepted = observed.actual;
      if (responses === 1) result = observed;
      timing.response_ms ??= elapsed();
    }
  };
  const end = (req,transport) => {
    const event = pending.get(req);
    if (!expired() && event) Object.assign(event,{transport,end_ms:elapsed()});
  };
  const completed = req => end(req,'finished');
  const failed = req => end(req,/ABORTED|CANCELLED|CANCELED/i.test(req.failure()?.errorText) ? 'cancelled' : 'failed');
  let timer, finishWindow;
  const deadline = new Promise(done => { finishWindow = done; });
  function close() {
    if (closed) return;
    closed = true;
    clearTimeout(timer);
    page.off('request',request);
    page.off('response',response);
    if (write) {
      page.off('requestfinished',completed);
      page.off('requestfailed',failed);
    }
    finishWindow();
  }
  try {
    page.on('request',request);
    page.on('response',response);
    if (write) {
      page.on('requestfinished',completed);
      page.on('requestfailed',failed);
    }
    if (!startAtDispatch) timer = setTimeout(close,Math.max(0,bound(spec)-elapsed()));
  } catch (error) { close(); throw error; }
  return {
    markDispatched() {
      if (started !== undefined) return;
      started = Date.now();
      if (startAtDispatch && !closed) {
        origin = clock();
        timer = setTimeout(close,bound(spec));
      }
      timing.dispatch_ms ??= elapsed();
    },
    async finish(onPending) {
      if (startAtDispatch && started === undefined) close();
      // A second matching request can arrive after the first successful response.
      await deadline;
      // Pass only the live identity of an unresolved approved write to
      // this case's passive listener. Never reopen the assertion window.
      if (write && onPending) {
        let index=0;
        for (const [req,event] of pending) {
          if (event.transport==='pending' && event.response_ms===undefined)
            onPending(req,index,started);
          index++;
        }
      }
      const verdict = pending.size > 1 || responses > 1 ? insufficient('有多个同对象事件，归属不唯一') :
        !pending.size ? insufficient('本步未观察到该对象的请求') : result ?? insufficient('未收到可读响应');
      return {...verdict,matches:pending.size,...(write && {events:[...pending.values()]})};
    },
    close,
  };
}

async function observeStep(page, spec, action, {scope=page,onArmed,onPending,authorize}={}) {
  if (typeof action !== 'function' || !spec || ![spec.control,spec.visible,spec.response].some(Boolean))
    throw new TypeError('Expected a business action and scoped observations');
  if ([spec.control,spec.visible].some(part => part && (!textValue(part.selector) ||
      !Number.isInteger(bound(part)) || bound(part)<1 || bound(part)>60000)) ||
      spec.visible && (!textValue(spec.visible.text) || typeof (spec.visible.require_change ?? false) !== 'boolean'))
    throw new TypeError('Invalid scoped UI observation');
  if (spec.frame && scope === page) throw new Error('E_CHROME_FRAME_IDENTITY');
  const baseline = await beforeChange(scope,spec.visible,authorize);
  const timing = {started_at:new Date().toISOString()};
  const start = performance.now();
  const elapsed = () => performance.now() - start;
  const watch = spec.response && watchResponse(page,spec.response,scope === page ? page.mainFrame() : scope,timing,elapsed,spec.write);
  try {
    // The Chrome host may still need to recheck the row and reserve a write.
    // Midscene supplies the actual action here and needs no extra handshake.
    if (onArmed) onArmed(() => watch?.markDispatched());
    else watch?.markDispatched();
    const receipt = await action();
    timing.action_return_ms = (receipt?.returnedAt ?? performance.now()) - start;
    // A filter observed before a delayed redraw may no longer describe the resulting list.
    const page_result = await readVisible(scope,spec.visible,baseline,elapsed,spec.write?.rejected_text,authorize);
    const checked = spec.control && (await waitForCheck(spec.control,elapsed,
      timeoutMs => verifyControl(scope,{...spec.control,timeoutMs},authorize),
      result => result.control_result?.status !== 'failed') ?? {control_result:timedOut(spec.control)});
    const {control,control_result} = checked ?? {};
    timing.ui_checked_ms = elapsed();
    const interface_result = watch ? await watch.finish(onPending) : noAssertion();
    if (watch) Object.assign(interface_result,{origin:spec.response.origin,method:spec.response.method,
      pathname:spec.response.pathname,object:spec.response.object});
    const status = [page_result.status,interface_result.status,control_result?.status].includes('failed') ? 'failed' :
      interface_result.status === 'insufficient' || (control?.gap && !spec.visible && !watch) ? 'blocked' : 'passed';
    const actual_result = [control && ('字段 '+JSON.stringify(control)),
      control_result && ('字段回读 '+(control_result.reason ?? JSON.stringify(control_result.actual))),
      '页面 '+(page_result.actual ?? page_result.reason ?? '无需核验'),page_result.cause === 'unchanged' && page_result.reason,
      interface_result.reason || '接口无需核验'].filter(Boolean).join('。');
    return {...(control && {control}),...(control_result && {control_result}),
      timing,page_result,interface_result,status,actual_result,verification_actor:'playwright'};
  } finally { watch?.close(); }
}
module.exports = {observeStep,watchResponse};
