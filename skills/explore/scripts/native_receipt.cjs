'use strict';
// One actual post-action SDK viewport. Only the destination owns the bytes.
// No frame from a plan, an earlier step or a report can seed this handle.
const {createHash}=require('node:crypto');
const {isDeepStrictEqual:equal}=require('node:util');
function requireFrame(ok) { if (!ok) throw Error('E_MIDSCENE_RECEIPT_FRAME'); }
function isReceipt(spec) {
  return spec.result_checks?.some(c=>c.source==='midscene-receipt');
}
function receiptFrame(page) {
  let saved;
  function matches(agent,spec) {
    return !!saved && saved.agent===agent && saved.context===agent.frozenUIContext && saved.context._isFrozen===true &&
      agent.interface?.underlyingPage===page && !page.isClosed() && page.url()===saved.url &&
      equal(spec,saved.spec);
  }
  async function capture(agent,spec,owner) {
    const checks=spec.result_checks;
    requireFrame(!saved && !owner.image && isReceipt(spec) && checks.length===1 &&
      checks[0].wait==='receipt' && !checks[0].require_change &&
      (checks[0].kind??'business')==='business' && spec.action_receipt_ref &&
      agent.interface?.underlyingPage===page && !page.isClosed() && !agent.frozenUIContext);
    for (const name of ['freezePageContext','unfreezePageContext'])
      requireFrame(typeof agent[name]==='function' && agent[name]===agent.constructor.prototype[name]);
    const url=page.url();
    try {
      await agent.freezePageContext();
      const {image,document}=owner;
      requireFrame(agent.frozenUIContext?._isFrozen===true && typeof image==='string' &&
        image.startsWith('data:image/jpeg;base64,') && Number.isFinite(document) &&
        agent.interface.underlyingPage===page && page.url()===url && !page.isClosed());
      const meta={observed_at:new Date().toISOString(),
        image_sha256:createHash('sha256').update(Buffer.from(image.split(',')[1],'base64')).digest('hex')};
      saved={agent,context:agent.frozenUIContext,spec:structuredClone(spec),image,document,url,meta,index:0};
    } catch (error) {
      await agent.unfreezePageContext();
      throw error;
    }
  }
  function attach(spec,method,owner) {
    if (!saved && !isReceipt(spec)) return;
    requireFrame(saved && matches(saved.agent,spec) && !owner.image && owner.document===saved.document &&
      method===['aiQuery','aiAssert'][saved.index]);
    owner.image=saved.image;
    owner.receipt=saved.url;
    saved.index++;
    return {...saved.meta};
  }
  async function release() {
    const last=saved;
    saved=undefined;
    if (last) {
      await last.agent.unfreezePageContext();
      requireFrame(!last.agent.frozenUIContext);
    }
  }
  return {capture,matches,attach,release};
}
module.exports={receiptFrame,isReceipt};
