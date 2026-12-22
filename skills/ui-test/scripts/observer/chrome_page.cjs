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

module.exports={documentIdentity,childDocument};
