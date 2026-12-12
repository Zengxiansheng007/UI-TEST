/** Playwright verifies the already-open document chosen by the official MCP. */
async function documentIdentity(page) {
  return page.evaluate(() => ({url:location.href,timeOrigin:performance.timeOrigin}));
}

async function bindChromePage(browser, selected, observeStep) {
  if (!Number.isInteger(selected.pageId) || selected.pageId < 0 ||
      !Number.isFinite(selected.timeOrigin) || typeof selected.url !== 'string' || typeof observeStep !== 'function')
    throw new Error('E_CHROME_PAGE_IDENTITY');
  const matches = [];
  for (const context of browser.contexts()) {
    for (const page of context.pages()) {
      if (page.url() !== selected.url || page.isClosed()) continue;
      const identity = await documentIdentity(page);
      if (identity.url === selected.url && identity.timeOrigin === selected.timeOrigin)
        matches.push(page);
    }
  }
  if (matches.length !== 1) throw new Error('E_CHROME_PAGE_UNBOUND_OR_AMBIGUOUS');
  const [page] = matches;
  async function targetInfo() {
    if (page.isClosed()) throw new Error('E_CHROME_PAGE_CHANGED');
    const session = await page.context().newCDPSession(page);
    try {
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
  const assertCurrent = async ({afterAction=false}={}) => {
    const target = await targetInfo();
    if (target?.type !== 'page' || target.targetId !== targetId) throw new Error('E_CHROME_PAGE_CHANGED');
    const current = await documentIdentity(page);
    if (new URL(current.url).origin !== approvedOrigin || !Number.isFinite(current.timeOrigin) ||
        (!afterAction && (current.url !== document.url || current.timeOrigin !== document.timeOrigin)))
      throw new Error('E_CHROME_PAGE_CHANGED');
    document = current;
  };
  await assertCurrent();
  return {
    binding,
    assertCurrent,
    async assertTarget({selector,role,name},candidates) {
      await assertCurrent();
      const scoped = page.locator(selector).and(page.getByRole(role,{name,exact:true}));
      const count = await scoped.count();
      if (count === 1 && await scoped.isVisible()) return true;
      // Only the approved locator and visible match ordinals, never unrelated page text.
      if (candidates) {
        for (let index = 0; index < count; index++) {
          if (await scoped.nth(index).isVisible()) candidates.push([selector,role,name,index + 1].join(' · '));
        }
        await assertCurrent();
      }
      return false;
    },
    async assertBefore({selector,before_text}) {
      await assertCurrent();
      const target = page.locator(selector);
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
      await assertCurrent();
      let finishAction, cancelAction;
      const action = new Promise((resolve,reject) => {
        finishAction = resolve;
        cancelAction = reject;
      });
      let observation;
      await new Promise((armed, failed) => {
        observation = observeStep(page,spec,() => {
          armed();
          return action;
        });
        observation.then(() => failed(new Error('E_CHROME_OBSERVATION_NOT_ARMED')),failed);
      });
      return {
        async finish() {
          try {
            await assertCurrent({afterAction:allowNavigation});
          } catch (error) {
            cancelAction(error);
            await observation.catch(() => {});
            throw error;
          }
          finishAction();
          const result = await observation;
          await assertCurrent();
          return {...result,binding};
        },
        async cancel() {
          cancelAction(new Error('E_CHROME_ACTION_UNCONFIRMED'));
          await observation.catch(() => {});
        },
      };
    },
  };
}

module.exports = {bindChromePage};
