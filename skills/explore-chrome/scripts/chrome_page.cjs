/** Playwright verifies the already-open document chosen by the official MCP. */
const {watchDialogs,pending} = require('./native_dialog.cjs');
const {beginSignals} = require('./technical.cjs');
const {inspectPresentation} = require('./presentation.cjs');
const {watchFeedback} = require('./feedback.cjs');
const {inspectVisual} = require('./visual_target.cjs');
const {inspectActions} = require('./row_target.cjs');
const {inspectFields} = require('./write_chain.cjs');
const {inspectQuery} = require('./step_actions.cjs');
const {inspectSelections} = require('./native_selection.cjs');

async function documentIdentity(page) {
  return page.evaluate(() => ({url:location.href,timeOrigin:performance.timeOrigin}));
}

async function childDocument(page, spec) {
  if (!spec?.selector || !spec.title || !spec.url) throw new Error('E_CHROME_FRAME_IDENTITY');
  const owner = page.locator(spec.selector);
  if (await owner.count() !== 1 || !await owner.isVisible() ||
      await owner.getAttribute('title',{timeout:1500}) !== spec.title)
    throw new Error('E_CHROME_FRAME_IDENTITY');
  const handle = await owner.elementHandle({timeout:1500});
  try {
    const scope = await handle.contentFrame();
    if (!scope) throw new Error('E_CHROME_FRAME_IDENTITY');
    // The snapshot can omit a hidden peer. Require the bound document to be
    // the only child with this URL even when the snapshot shows a single match.
    const peers = page.frames().filter(item => item !== page.mainFrame() && item.url() === spec.url);
    if (peers.length !== 1 || peers[0] !== scope) throw new Error('E_CHROME_FRAME_IDENTITY');
    const identity = await documentIdentity(scope);
    if (identity.url !== spec.url || !Number.isFinite(identity.timeOrigin) ||
        spec.timeOrigin !== undefined && spec.timeOrigin !== identity.timeOrigin)
      throw new Error('E_CHROME_FRAME_IDENTITY');
    return {scope,frame:{selector:spec.selector,title:spec.title,...identity}};
  } finally { await handle.dispose(); }
}

async function bindChromePage(browser, selected, observeStep) {
  if (!Number.isInteger(selected.pageId) || selected.pageId < 0 ||
      !Number.isFinite(selected.timeOrigin) || typeof selected.url !== 'string' || typeof observeStep !== 'function')
    throw new Error('E_CHROME_PAGE_IDENTITY');
  const matches = [];
  for (const context of browser.contexts()) {
    for (const page of context.pages()) {
      if (page.url() !== selected.url || page.isClosed()) continue;
      if (pending.has(page)) throw Error('E_CHROME_DIALOG_PENDING');
      const identity = await documentIdentity(page);
      if (identity.url === selected.url && identity.timeOrigin === selected.timeOrigin)
        matches.push(page);
    }
  }
  if (matches.length !== 1) throw new Error('E_CHROME_PAGE_UNBOUND_OR_AMBIGUOUS');
  const [page] = matches;
  let supportsEvents;
  async function targetInfo() {
    if (page.isClosed()) throw new Error('E_CHROME_PAGE_CHANGED');
    const session = await page.context().newCDPSession(page);
    try {
      supportsEvents=typeof session.on==='function';
      return (await session.send('Target.getTargetInfo')).targetInfo;
    } finally {
      await session.detach();
    }
  }
  const initial = await targetInfo();
  if (initial?.type !== 'page' || initial.url !== selected.url || !initial.targetId)
    throw new Error('E_CHROME_PAGE_IDENTITY');
  const {targetId} = initial;
  const binding = {...selected,targetId};
  let document = {url:binding.url,timeOrigin:binding.timeOrigin};
  const approvedOrigin = new URL(binding.url).origin;
  const checkPage = async ({afterAction=false}={}) => {
    if (pending.has(page)) throw Error('E_CHROME_DIALOG_PENDING');
    const target = await targetInfo();
    if (target?.type !== 'page' || target.targetId !== targetId) throw new Error('E_CHROME_PAGE_CHANGED');
    const current = await documentIdentity(page);
    if (new URL(current.url).origin !== approvedOrigin || !Number.isFinite(current.timeOrigin) ||
        (!afterAction && (current.url !== document.url || current.timeOrigin !== document.timeOrigin)))
      throw new Error('E_CHROME_PAGE_CHANGED');
    document = current;
  };
  await checkPage();
  async function forFrame(spec) {
    await checkPage();
    return verifier(await childDocument(page,spec));
  }
  return verifier({scope:page});

  function verifier({scope,frame},poc) {
    const assertCurrent = async options => {
      await checkPage(frame ? {} : options);
      if (poc) await poc.inspect();
      if (frame && (await childDocument(page,frame)).scope !== scope) throw new Error('E_CHROME_FRAME_IDENTITY');
    };
    return {
      binding,frame,assertCurrent,poc,
      forFrame:async spec=>poc?verifier(await childDocument(page,spec),poc):forFrame(spec),
      withPoc(host,scopeIdentity) {
        const {pocBoundary}=require('../../ui-test/scripts/poc_boundary.cjs');
        return verifier({scope,frame},pocBoundary(host,page,scopeIdentity));
      },
      capturePage:(output,image,options)=>require('./page_evidence.cjs').savePage(
        page,output,image,{...options,originalBusiness:!!poc,check:assertCurrent}),
      watchDialogs:supportsEvents && page.on
        ? step=>watchDialogs(page,binding,step) : undefined,
      beginSignals:(step,pendingWrites)=>beginSignals(page,scope,step.verify,pendingWrites,document),
      watchFeedback:step=>watchFeedback(scope,binding,document,frame,step,page,!!poc),
      async presentation(visible,request) {
        await assertCurrent();
        const observation=await scope.evaluate(inspectPresentation,{visible,request});
        await assertCurrent();
        return observation;
      },
      async visualTarget(target,point) {
        await assertCurrent();
        return scope.evaluate(inspectVisual,{target,point});
      },
      async actionCandidates(target) {
        await assertCurrent();
        return scope.evaluate(inspectActions,target);
      },
      async writeSnapshot(selectors) {
        await assertCurrent();
        const values=await scope.evaluate(inspectFields,selectors);
        await assertCurrent();
        return values;
      },
      async queryView(target,expected) {
        await assertCurrent();
        const view=await scope.evaluate(inspectQuery,{target,expected});
        await assertCurrent();
        return view;
      },
      async dialogView() {
        await assertCurrent();
        const dialogs=scope.getByRole('dialog');
        const count=await dialogs.count();
        if (!count) return null;
        if (count!==1 || !await dialogs.isVisible()) throw Error('E_CHROME_DIALOG_IDENTITY');
        const title=await dialogs.evaluate(node=>{
          const ids=node.getAttribute('aria-labelledby')?.trim();
          if (!ids) return node.getAttribute('aria-label')?.trim() || '';
          return ids.split(/\s+/).map(id=>{
            const labels=document.querySelectorAll('#'+CSS.escape(id));
            if (labels.length!==1 || !labels[0].checkVisibility({visibilityProperty:true,opacityProperty:true}))
              throw Error('E_CHROME_DIALOG_IDENTITY');
            return labels[0].innerText.trim();
          }).join(' ');
        });
        await assertCurrent();
        return title;
      },
      async selectionCandidates({target,value}) {
        await assertCurrent();
        return scope.evaluate(inspectSelections,{target,value});
      },
      async assertTarget({selector,role,name,name_prefix},candidates) {
        await assertCurrent();
        const area = scope.locator(selector);
        const exact = scope.getByRole(role,{name,exact:true});
        if (name_prefix) {
          // Dynamic names are scoped to one visible approved region or control.
          // A duplicate elsewhere cannot be correlated with an unscoped snapshot UID.
          if (await area.count() !== 1 || !await area.isVisible() || await exact.count() !== 1) return false;
          const inside = area.getByRole(role,{name,exact:true});
          return await area.and(exact).or(inside).count() === 1 && await exact.isVisible();
        }
        const scoped = area.and(exact);
        const count = await scoped.count();
        if (count === 1 && await scoped.isVisible()) return true;
        // Only the approved locator and visible match ordinals, never unrelated page text.
        if (candidates && count > 1) {
          for (let index = 0; index < count; index++) {
            if (await scoped.nth(index).isVisible()) candidates.push([selector,role,name,index + 1].join(' · '));
          }
          await assertCurrent();
        }
        return false;
      },
      async assertBefore({selector,before_text}) {
        await assertCurrent();
        const target = scope.locator(selector);
        if (await target.count() !== 1 || !await target.isVisible()) throw new Error('E_CHROME_PRECONDITION');
        const actual = (await target.innerText({timeout:1500})).trim();
        await assertCurrent();
        if (actual !== before_text) throw Object.assign(new Error('E_CHROME_PRECONDITION'),{actual});
        return {selector,actual:before_text,verification_actor:'playwright'};
      },
      async viewport() {
        await assertCurrent();
        return page.evaluate(() => ({width:innerWidth,height:innerHeight,dpr:devicePixelRatio,
          scale:visualViewport.scale,offsetLeft:visualViewport.offsetLeft,offsetTop:visualViewport.offsetTop,scrollX,scrollY}));
      },
      async begin(spec,{allowNavigation=true}={}) {
        if (spec.frame && !frame) return (await forFrame(spec.frame)).begin(spec,{allowNavigation});
        if (frame && (!spec.frame || Object.keys(spec.frame).some(key => spec.frame[key] !== frame[key])))
          throw new Error('E_CHROME_FRAME_IDENTITY');
        await assertCurrent();
        const before = document;
        let finishAction, cancelAction;
        const action = new Promise((resolve,reject) => {
          finishAction = resolve;
          cancelAction = reject;
        });
        const delayed=[];
        let observation, markDispatched;
        await new Promise((armed, failed) => {
          observation = observeStep(page,spec,() => {
            armed();
            return action;
          },{scope,onArmed:mark => { markDispatched = mark; },
            onPending:(req,request_index,started)=>delayed.push({req,request_index,started})});
          observation.then(() => failed(new Error('E_CHROME_OBSERVATION_NOT_ARMED')),failed);
        });
        return {
          markDispatched,
          async finish(pendingWrites,step_id,source_ref) {
            const returnedAt = performance.now();
            try {
              await assertCurrent({afterAction:allowNavigation});
            } catch (error) {
              cancelAction(error);
              await observation.catch(() => {});
              throw error;
            }
            finishAction({returnedAt});
            const result = await observation;
            await assertCurrent();
            if (pendingWrites && step_id && spec.write) {
              for (const {req,request_index,started} of delayed)
                pendingWrites.set(req,{source_step_id:step_id,request_index,started,...(source_ref && {source_ref}),
                  document:before,object:spec.response.object});
            }
            if (poc) await poc.clean(result);
            return {...result,binding,document:{before,after:document},...(frame && {frame})};
          },
          async cancel() {
            cancelAction(new Error('E_CHROME_ACTION_UNCONFIRMED'));
            await observation.catch(() => {});
          },
        };
      },
    };
  }
}

module.exports = {bindChromePage,documentIdentity,childDocument};
