'use strict';
// Executor only. The host supplies one currently authorized, read-only view.
// No model, form operation, navigation fallback or write-retry capability.
const fs=require('node:fs');
const path=require('node:path');
const {spawnSync}=require('node:child_process');
const {randomUUID,createHash}=require('node:crypto');
const {savePage}=require('./page_evidence.cjs');
const {inspect}=require('./onsite.cjs');
const sha=bytes=>createHash('sha256').update(bytes).digest('hex');
const now=()=>new Date().toISOString();

async function revisitStable(stage,{output,grant,openReadOnly,reviewPage,currentPoc,credentialFree,repair,python='python'}) {
  grant=structuredClone(grant);
  if (grant?.stage!==stage || grant.role!=='executor' || !/^[0-9a-f-]{36}$/.test(grant.request_id) ||
      typeof repair!=='string' || !repair.trim() || repair.length>512 ||
      typeof openReadOnly!=='function' || typeof reviewPage!=='function') throw Error('E_REVISIT_DENIED');
  const root=fs.realpathSync(output);
  const marker=path.join(root,'revisit-'+grant.request_id+'.json');
  if (fs.existsSync(marker)) throw Error('E_REVISIT_ALREADY_CAPTURED');
  const response=spawnSync(python,['-B','-X','utf8',path.join(__dirname,'revisit_source.py'),root,grant.request_id],
    {windowsHide:true,encoding:'utf8',timeout:30000});
  if (response.status!==0) throw Error('E_REVISIT_SOURCE');
  const {original,owner,source_sha256}=JSON.parse(response.stdout);
  const proof=original.onsite.proof;
  if (Object.keys(owner).some(k=>owner[k]!==grant[k]) || grant.permission_ref!==proof.permission_ref ||
      !/^https?:\/\//.test(grant.url) || sha(grant.url)!==proof.url_sha256) throw Error('E_REVISIT_DENIED');

  const repaired_at=now();
  const page=await openReadOnly(Object.freeze({...owner,url:grant.url,permission_ref:proof.permission_ref}));
  const poc=original.poc && require('../../ui-test/scripts/poc_boundary.cjs')
    .pocBoundary({currentPoc,credentialFree},page,original.poc);
  const origin=async()=> (await page.evaluate(()=>({origin:performance.timeOrigin}))).origin;
  const document=await origin();
  if (!Number.isFinite(document) || document===original.document_time_origin) throw Error('E_REVISIT_DOCUMENT');
  const check=async()=>{
    if (poc) await poc.inspect();
    if (page.url()!==grant.url || await origin()!==document) throw Error('E_REVISIT_DOCUMENT');
  };
  async function verify() {
    await check();
    const values=await page.evaluate(require('./write_chain.cjs').inspectFields,proof.selectors);
    if (poc) await poc.clean(values);
    if (values.object!==proof.object_ref || values.version!==proof.version || values.result!==proof.result)
      throw Error('E_REVISIT_CHANGED');
    await check();
    return {...values,checked_at:now()};
  }
  const before=await verify();
  const {object_ref,version,result,permission_ref,url_sha256}=proof;
  const revisit={source_sha256,permission_ref,url_sha256,repair,repaired_at,object_ref,version,result,
    verification_actor:'playwright',before};
  const image={...owner,request_id:randomUUID(),revisit_of:original.request_id,revisit,
    point:original.point,moment_ref:original.moment_ref,object_ref,full_page:true,support:'direct',
    role:'key',observation:result,caption:'只读补拍 · '+object_ref+' · '+version+' · '+result};
  await savePage(page,root,image,{check,originalBusiness:!!poc,reveal:proof.reveal,masks:proof.masks,requireReview:true,
    review:async(record,bytes)=>{
      record.revisit.after=await verify();
      return inspect(reviewPage,record,bytes,{before,after:record.revisit.after});
    }});
  if (image.missing_reason || !image.visual_review || image.document_time_origin!==document ||
      sha(fs.readFileSync(path.join(root,'observations.json')))!==source_sha256) throw Error('E_REVISIT_CAPTURE');
  const receipt=fs.readFileSync(path.join(root,'images',image.capture_id+'.json'));
  fs.writeFileSync(marker,JSON.stringify({capture_id:image.capture_id,receipt_sha256:sha(receipt)}),{flag:'wx'});
  return image;
}
module.exports={revisitStable};
