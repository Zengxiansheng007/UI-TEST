'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'),os=require('node:os'),path=require('node:path');
const {crc32,deflateSync}=require('node:zlib');
const {savePage}=require('../scripts/page_evidence.cjs');

function synthetic(width,height,blank=false) {
  const part=(type,payload)=>{
    const data=Buffer.concat([Buffer.from(type),payload]);
    const size=Buffer.alloc(4),crc=Buffer.alloc(4);
    size.writeUInt32BE(payload.length);crc.writeUInt32BE(crc32(data));
    return Buffer.concat([size,data,crc]);
  };
  const header=Buffer.alloc(13);
  header.writeUInt32BE(width);header.writeUInt32BE(height,4);header[8]=8;header[9]=2;
  const rows=Buffer.alloc((3*width+1)*height);
  if (!blank) rows[rows.length-1]=127;
  return Buffer.concat([Buffer.from('89504e470d0a1a0a','hex'),part('IHDR',header),
    part('IDAT',deflateSync(rows)),part('IEND',Buffer.alloc(0))]);
}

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
