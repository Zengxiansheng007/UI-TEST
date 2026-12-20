'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
const path=require('node:path'),fs=require('node:fs'),os=require('node:os');
const {synthetic,reviewPage}=require('./page_sample.cjs');
const {savePage}=require('../scripts/page_evidence.cjs');
const {collect}=require('../scripts/onsite.cjs');
const before={origin:71,dpr:1,viewport:1600,viewportHeight:893,clientWidth:1600,width:1600,height:893};
const after={...before,clientWidth:1585,width:1585,height:1050};
async function run(t,{first=before,last=after,width=1585,height=1065,blank=false,review=reviewPage}={}) {
  const dir=fs.mkdtempSync(path.join(os.tmpdir(),'scrollbar-'));
  t.after(()=>fs.rmSync(dir,{recursive:true,force:true}));
  const png=synthetic(width,height,blank);
  let taken=0,reviewed=0;
  const page={frames:()=>[],evaluate:async()=>taken?last:first,screenshot:async options=>{
    assert.equal(options.fullPage,true);
    ++taken;
    return png;
  }};
  const image=await collect({image:{point:'receipt',step_id:'step',object_ref:'controlled',full_page:true},
    images:[],readback:[],protect:true,reviewPage:input=>{++reviewed;return review(input);},
    take:(item,inspect)=>savePage(page,dir,item,{review:inspect,requireReview:true})});
  assert.equal(taken,1);
  if (first.origin===last.origin) assert.deepEqual(fs.readFileSync(image.path),png);
  return {image,reviewed};
}
test('a new vertical scrollbar in the same document still requires onsite review of the original',async t=>{
  const {image,reviewed}=await run(t);
  assert.equal(image.onsite.decision,'verified',image.missing_reason);
  assert.equal(reviewed,1);
  assert.equal(image.document_extent.width,1600);
  assert.equal(image.document_extent_after.width,1585);
  assert.equal(image.document_extent_after.clientWidth,1585);
  assert.equal(image.document_extent_after.height,1050);
  assert.equal(image.document_extent_after.viewport,1600);
});

test('a crop, blank frame, navigation or unproven width reduction never substitutes for a receipt',async t=>{
  for (const scenario of [
    {height:893},{width:1580},{blank:true},
    {last:{...after,origin:91}},{last:{...after,viewport:1585}},
    {last:{...after,viewportHeight:900}},{last:{...after,dpr:1.25}},
    {last:{...after,clientWidth:1570}},{last:{...after,clientWidth:undefined}},
    {last:{...after,height:893}},{first:{...before,width:1610}},
    {first:{...before,height:1200}},{last:before},
    {width:1600,height:893}
  ]) {
    const {image,reviewed}=await run(t,scenario);
    assert.equal(image.onsite.decision,'pause',JSON.stringify(scenario));
    assert.equal(reviewed,0);
  }
});
test('a reflow does not bypass visual review',async t=>{
  const {image,reviewed}=await run(t,{review:async()=>null});
  assert.equal(reviewed,1);
  assert.equal(image.onsite.decision,'pause');
  assert.match(image.missing_reason,/未核实/);
});


test('scaled client measurements are taken on the page and persisted in the same capture receipt',async t=>{
  const dir=fs.mkdtempSync(path.join(os.tmpdir(),'scaled-gutter-'));
  t.after(()=>fs.rmSync(dir,{recursive:true,force:true}));
  const png=synthetic(980,708);
  const vm=require('node:vm');
  let taken=false,reviewCount=0;
  const page={frames:()=>[],screenshot:async()=>{taken=true;return png;},evaluate:async fn=>{
    const clientWidth=taken?490:500;
    const document={scrollingElement:{scrollWidth:clientWidth,scrollHeight:taken?354:300},
      documentElement:{clientWidth,clientHeight:300}};
    return vm.runInNewContext('('+fn.toString()+')()',
      {document,innerWidth:500,innerHeight:300,devicePixelRatio:2,performance:{timeOrigin:22}});
  }};
  const image=await savePage(page,dir,{full_page:true,point:'receipt'},{
    requireReview:true,review:async(receipt,bytes)=>{
      ++reviewCount;
      assert.deepEqual(bytes,png);
      assert.equal(receipt.document_extent_after.width,980);
    }});
  assert.equal(image.missing_reason,undefined);
  assert.equal(reviewCount,1);
  const receipt=JSON.parse(fs.readFileSync(path.join(dir,'images',image.capture_id+'.json'),'utf8'));
  assert.deepEqual(receipt.document_extent_after,image.document_extent_after);
  assert.equal(receipt.document_extent.width,1000);
  assert.equal(receipt.document_extent.clientWidth,500);
  assert.equal(receipt.document_extent_after.clientWidth,490);
  assert.equal(receipt.document_extent_after.height,708);
  assert.equal(receipt.document_extent_after.origin,receipt.document_time_origin);
  assert.equal(receipt.sha256,require('node:crypto').createHash('sha256').update(png).digest('hex'));
});
test('an unchanged layout keeps the existing evidence shape',async t=>{
  const {image,reviewed}=await run(t,{first:after});
  assert.equal(image.onsite.decision,'verified');
  assert.equal(reviewed,1);
  assert.equal(Object.hasOwn(image,'document_extent_after'),false);
});

for (const [name,first,last] of [
  ['same width, taller document',before,{...before,height:1050}],
  ['existing scrollbar, more rows',after,{...after,height:1220}],
  ['horizontal overflow',before,{...before,width:1730}],
  ['both axes grow behind a new scrollbar',before,{...after,width:1730}]
]) {
  test('full-page coverage across reflow: '+name,async t=>{
    const old=await run(t,{first,last,width:first.width,height:first.height});
    assert.equal(old.image.onsite.decision,'pause');
    assert.match(old.image.missing_reason,/未覆盖当前文档/);
    assert.equal(old.reviewed,0);
    assert.deepEqual(old.image.document_extent_after,last);

    const full=await run(t,{first,last,width:last.width,height:last.height});
    assert.equal(full.image.onsite.decision,'verified');
    assert.equal(full.reviewed,1);
    assert.equal(full.image.document_extent.width,first.width);
    assert.equal(full.image.document_extent.height,first.height);
    assert.deepEqual(full.image.document_extent_after,last);
  });
}

test('growth on one axis does not waive prior coverage of the other axis',async t=>{
  const first={...before,width:1750};
  const last={...before,height:1050};
  for (const [width,height,decision] of [[1600,1050,'pause'],[1750,893,'pause'],[1750,1050,'verified']]) {
    const {image}=await run(t,{first,last,width,height});
    assert.equal(image.onsite.decision,decision);
    assert.equal(image.document_extent.width,1750);
    assert.deepEqual(image.document_extent_after,last);
  }
});
