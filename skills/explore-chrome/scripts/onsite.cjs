'use strict';
const {randomUUID}=require('node:crypto');
const text=v=>typeof v==='string' && !!v.trim();
const now=()=>new Date().toISOString();

// The host inspects the actual, masked original. Never merge a business
// response into event metadata (e.g. a returned "name", "status" or "point").
function event(image,readback) {
  const {observation,...metadata}=image;
  return structuredClone({metadata,business:{observation,readback}});
}

async function inspect(reviewPage,image,original,readback) {
  let review;
  try { review=await reviewPage({...event(image,readback),image:structuredClone(image),original:Buffer.from(original)}); }
  catch { return '现场画面核查失败'; }
  if (!review || !['capture_id','sha256','point','step_id','object_ref'].every(k=>review[k]===image[k]) ||
      review.readable!==true || !text(review.context) || review.context.length>512) return '整页对象、步骤、时点或可读性未核实';
  image.visual_review={at:now(),context:review.context};
}

// Only an already-authorized, stable read with independently verified fields
// can defer a missing result. A dialog, transient receipt or submission cannot.
async function revisit(rule,image,readFields,url,masks,reveal) {
  if (!rule || rule.original_moment || rule.transient || !['query','ordinary','final'].includes(image.point) || !text(rule.permission_ref) ||
      !text(image.object_ref) || rule.object?.text!==image.object_ref) return;
  const keys=['object','version','result'];
  if (!keys.every(k=>text(rule[k]?.selector) && text(rule[k].text)) ||
      new Set(keys.map(k=>rule[k].selector)).size!==3) return;
  const selectors=Object.fromEntries(keys.map(k=>[k,rule[k].selector]));
  const values=await readFields(selectors);
  if (keys.every(k=>values?.[k]===rule[k].text))
    return {permission_ref:rule.permission_ref,object_ref:values.object,version:values.version,
      result:values.result,selectors,masks,reveal,
      url_sha256:url && require('node:crypto').createHash('sha256').update(url).digest('hex'),checked_at:now(),verification_actor:'playwright'};
}

async function collect({image,images,take,reviewPage,repairPage,readback,rule,readFields,protect,url,masks=[],reveal}) {
  const base=structuredClone(image);
  async function capture(item) {
    images.push(item);
    item.request_id=randomUUID();
    item.requested_at=now();
    const review=reviewPage ? (record,bytes)=>inspect(reviewPage,record,bytes,readback) : undefined;
    try { await take(item,review); }
    catch { item.missing_reason='无法保存本步同页原图'; }
    if (!item.full_page) return;
    if (!item.missing_reason && (!item.path || !item.capture_id)) item.missing_reason='无当步整页原件';
    if (!item.missing_reason)
      item.onsite={decision:item.visual_review?'verified':'pending',at:now()};
  }
  await capture(image);
  if (!image.full_page || !image.missing_reason) return image;
  let current=image;
  const fault={at:now(),reason:image.missing_reason};
  // The callback has no business action, no write allowance and no page
  // handle. It may fix local collection, never replay a disappearing receipt.
  if (repairPage && reviewPage && ['ordinary','query','pre_submit','final'].includes(image.point)
      && Number.isFinite(image.document_time_origin)) {
    let response;
    try { response=await repairPage(event(image,readback)); }
    catch { fault.repair_error='采集修复未完成'; }
    if (text(response?.repair) && response.repair.length<=512) {
      image.onsite={...fault,decision:'retake',repair:response.repair,repaired_at:now()};
      current={...base,repair_of:image.request_id,original_origin:image.document_time_origin};
      await capture(current);
      if (!current.missing_reason) return current;
    }
  }
  let proof;
  try { if (current.document_time_origin===image.document_time_origin && Number.isFinite(image.document_time_origin))
      proof=await revisit(rule,current,readFields,url,masks,reveal); } catch { /* No verified revisit. */ }
  current.onsite={...fault,reason:current.missing_reason,at:now(),
    decision:proof?'revisit':protect?'pause':'missing',...(proof && {proof})};
  return current;
}

module.exports={collect,inspect};
