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
  const session = await page.context().newCDPSession(page);
  let targetId;
  try {
    const {targetInfo} = await session.send('Target.getTargetInfo');
    if (targetInfo?.type !== 'page' || targetInfo.url !== selected.url || !targetInfo.targetId)
      throw new Error('E_CHROME_PAGE_IDENTITY');
    targetId = targetInfo.targetId;
  } finally {
    await session.detach();
  }
  const binding = {...selected,targetId};
  const assertCurrent = async () => {
    const current = await documentIdentity(page);
    if (current.url !== binding.url || current.timeOrigin !== binding.timeOrigin)
      throw new Error('E_CHROME_PAGE_CHANGED');
  };
  await assertCurrent();
  return {
    binding,
    assertCurrent,
    async assertTarget({selector,role,name}) {
      await assertCurrent();
      const scoped = page.locator(selector).and(page.getByRole(role,{name,exact:true}));
      return await scoped.count() === 1 && await scoped.isVisible();
    },
    async assertBefore({selector,before_text}) {
      await assertCurrent();
      const target = page.locator(selector);
      if (await target.count() !== 1 || !await target.isVisible() ||
          (await target.innerText({timeout:1500})).trim() !== before_text) {
        throw new Error('E_CHROME_PRECONDITION');
      }
      return {selector,actual:before_text,verification_actor:'playwright'};
    },
    async viewport() {
      await assertCurrent();
      return page.evaluate(() => ({width:innerWidth,height:innerHeight,dpr:devicePixelRatio,
        scale:visualViewport.scale,offsetLeft:visualViewport.offsetLeft,offsetTop:visualViewport.offsetTop,scrollX,scrollY}));
    },
    async begin(spec) {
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
