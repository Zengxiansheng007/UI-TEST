'use strict';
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

const png=synthetic(120,120);
const dimensions={width:120,height:120,origin:7};
const surface={frames:()=>[],screenshot:async()=>png,evaluate:async()=>dimensions};
const reviewPage=async({image})=>({...image,context:'Controlled test chart',readable:true});
const capturePage=(root,image,options)=>savePage(surface,root,image,options);
module.exports={capturePage,reviewPage,synthetic,png,dimensions};
