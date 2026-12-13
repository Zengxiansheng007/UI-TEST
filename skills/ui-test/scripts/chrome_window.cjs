'use strict';
const {join} = require('node:path');

// Host control is limited to an empty window and read-only target inspection.
// Only MCP navigates; a page ordinal or URL alone never selects the blank page.
async function openCase({browser,call,handoff},url,protectedScene,proof,rebind) {
  const {bindChromePage}=require(join(handoff.child_skill,'scripts/chrome_page.cjs'));
  const {observeStep}=require(join(handoff.observation_skill,'scripts/step_observation.cjs'));
  const {openContinuationWindow}=require(join(handoff.observation_skill,'scripts/continuation_window.cjs'));
  const invoke=async(name,args)=>{
    const response=await call(name,args);
    if (!response?.ref || response.error) throw Error('E_CHROME_MCP_TARGET');
    return response.text;
  };
  async function bind(pageId,expected) {
    const text=await invoke('evaluate_script',{pageId,
      function:'() => ({url: location.href, timeOrigin: performance.timeOrigin})'});
    const identity=JSON.parse(text.match(/\{[^{}]*\}/)?.[0]);
    if (identity.url!==expected) throw Error('E_CHROME_PAGE_IDENTITY');
    return bindChromePage(browser,{pageId,...identity},observeStep);
  }
  const pages=async()=> (await invoke('list_pages',{})).split('\n')
    .map(line=>/^\s*(\d+):\s+(\S+)(.*)$/.exec(line)).filter(Boolean);
  const one=rows=>{
    if (rows.length!==1) throw Error('E_CHROME_MCP_TARGET');
    return Number(rows[0][1]);
  };
  let pageId, target;
  if (rebind) {
    pageId=rebind.pageId;
    target=rebind.targetId;
  } else if (protectedScene) {
    proof.original=await inspect(browser,protectedScene);
    const before=new Set((await pages()).map(row=>row[1]));
    const opened=await openContinuationWindow(protectedScene.page);
    proof.opened=opened.evidence;
    pageId=one((await pages()).filter(row=>(row[2]==='about:blank' || row[0].includes('(about:blank)')) && !before.has(row[1])));
    const blank=await bind(pageId,'about:blank');
    target=blank.binding.targetId;
    const blankScene={page:opened.page,bound:blank,windowId:opened.evidence.window_id};
    proof.blank=await inspect(browser,blankScene);
    if (proof.original.windowId===proof.blank.windowId || proof.original.targetId===target ||
        proof.original.windowId!==opened.evidence.original_window_id)
      throw Error('E_CHROME_WINDOW_UNCONFIRMED');
    await invoke('navigate_page',{pageId,type:'url',url});
  } else {
    await invoke('new_page',{url});
    pageId=one((await pages()).filter(row=>(row[2]===url || row[0].includes('('+url+')')) && row[3].includes('[selected]')));
  }
  const bound=await bind(pageId,url);
  if (target && target!==bound.binding.targetId) throw Error('E_CHROME_PAGE_CHANGED');
  const matches=[];
  for (const ctx of browser.contexts()) {
    for (const page of ctx.pages()) {
      if (!page.isClosed() && page.url()===url && await targetId(page)===bound.binding.targetId) matches.push(page);
    }
  }
  if (matches.length!==1) throw Error('E_CHROME_PAGE_IDENTITY');
  const scene={page:matches[0],bound,windowId:proof.blank?.windowId};
  proof.current=await inspect(browser,scene);
  if (rebind && !require('node:util').isDeepStrictEqual(proof.current,rebind))
    throw Error('E_CHROME_RESUME_TARGET');
  scene.windowId=proof.current.windowId;
  if (protectedScene) proof.retained=await inspect(browser,protectedScene);
  return scene;
}

async function targetId(page) {
  const session=await page.context().newCDPSession(page);
  try {return (await session.send('Target.getTargetInfo')).targetInfo.targetId;}
  finally {await session.detach();}
}

async function inspect(browser,scene,{nativePrompt=false}={}) {
  const {page,bound}=scene;
  if (!nativePrompt) {
    await bound.assertCurrent();
    if (await targetId(page)!==bound.binding.targetId) throw Error('E_CHROME_TARGET_CHANGED');
  }
  const session=await browser.newBrowserCDPSession();
  try {
    if (nativePrompt) {
      const {targetInfo:target}=await session.send('Target.getTargetInfo',{targetId:bound.binding.targetId});
      if (page.isClosed() || target.type!=='page' || target.targetId!==bound.binding.targetId ||
          target.url!==bound.binding.url) throw Error('E_CHROME_TARGET_CHANGED');
    }
    const {windowId}=await session.send('Browser.getWindowForTarget',{targetId:bound.binding.targetId});
    if (!Number.isInteger(windowId) || scene.windowId!==undefined && scene.windowId!==windowId)
      throw Error('E_CHROME_WINDOW_UNCONFIRMED');
    return {...bound.binding,windowId};
  } finally {await session.detach();}
}

module.exports={openCase,inspect};
