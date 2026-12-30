'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'),os=require('node:os'),path=require('node:path');
const {synthetic}=require('./page_sample.cjs');
const {savePage}=require('../scripts/page_evidence.cjs');

test('a tiny strip, control, viewport or blank original cannot count as document evidence',async t=>{
  const output=fs.mkdtempSync(path.join(os.tmpdir(),'pages-'));
  t.after(()=>fs.rmSync(output,{recursive:true,force:true}));
  for(const [bytes,expected] of [[synthetic(2,39),/过窄/],[synthetic(200,60),/未覆盖/],
    [synthetic(640,400),/未覆盖/],[Buffer.alloc(0),/无有效/],[synthetic(640,900,true),/无可辨/],
    [synthetic(640,900),null]]) {
    const page={frames:()=>[{locator:s=>s}],evaluate:async()=>({width:640,height:900,origin:123}),
      screenshot:async options=>{
        assert.equal(options.fullPage,true);
        assert.ok(options.mask.includes('#extra'));
        assert.match(options.mask[0],/data-ui-sensitive/);
        return bytes;
      }};
    const image=await savePage(page,output,{full_page:true},{masks:['#extra']});
    if(expected)assert.match(image.missing_reason,expected);
    else assert.equal(image.missing_reason,undefined);
    assert.ok(image.requested_at<=image.captured_at && image.captured_at<=image.completed_at);
    if(image.path)assert.deepEqual(fs.readFileSync(image.path),bytes);
  }
});
