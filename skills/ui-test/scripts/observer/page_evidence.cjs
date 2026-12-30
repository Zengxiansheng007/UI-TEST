'use strict';
// Local page evidence. This module has no browser action or model adapter.
const fs=require('node:fs');
const path=require('node:path');
const {randomUUID,createHash}=require('node:crypto');
const {inflateSync}=require('node:zlib');
const standardMask='input[type=password], [data-ui-sensitive], [autocomplete=cc-number], [autocomplete=one-time-code]';

// A browser PNG is non-interlaced RGB(A). Reject blank frames as well as
// cropped or broken images. Pixel variation alone is never a visual verdict.
function problem(bytes,image,extent) {
  const {width,height}=image;
  if (!width || !height || bytes.length<33 || bytes.subarray(0,8).toString('hex')!=='89504e470d0a1a0a' ||
      bytes.toString('ascii',12,16)!=='IHDR') return '无有效 PNG 画面';
  if (!image.full_page) return;
  if (Math.min(width,height)<40) return '整页过窄，无法核对';
  if (!Number.isFinite(extent?.width) || !Number.isFinite(extent.height) || width+2<extent.width || height+2<extent.height) return '未覆盖当前文档，可能只有视口或控件';
  const channels=({2:3,6:4})[bytes[25]];
  if (!channels || bytes[24]!==8 || bytes[28]) return '无法检查页面像素';
  const chunks=[];
  for (let i=8;i+12<=bytes.length;) {
    const n=bytes.readUInt32BE(i);
    if (i+12+n>bytes.length) return '截图数据不完整';
    if (bytes.toString('ascii',i+4,i+8)==='IDAT') chunks.push(bytes.subarray(i+8,i+8+n));
    i+=12+n;
  }
  const stride=width*channels+1;
  const rows=inflateSync(Buffer.concat(chunks),{maxOutputLength:Math.min(stride*height,256*1024*1024)});
  if (rows.length!==stride*height) return '页面像素不完整';
  // Compare each filtered byte against a uniform frame of its first pixel.
  for (let y=0;y<rows.length;y+=stride) {
    const filter=rows[y];
    if (filter>4) return '截图编码异常';
    for (let x=0;x<stride-1;x++) {
      const color=rows[1+x%channels],left=x>=channels?color:0,up=y?color:0;
      const predictor=filter===0?0:filter===1?left:filter===2?up:filter===3?(left+up)>>1:left||up;
      if (rows[y+1+x]!==((color-predictor)&255)) return;
    }
  }
  return '整页无可辨内容';
}

// A full-page capture must cover growth on either axis. Only a measured
// vertical gutter can explain a smaller content width in the same viewport.
function coverage(before,after) {
  if (before?.width===after?.width && before?.height===after?.height) return before;
  if (![before?.width,before?.height,after?.width,after?.height].every(n=>Number.isFinite(n) && n>0))
    return null;
  const gutter=Number.isFinite(before.origin) && Number.isFinite(before.dpr) && before.dpr>0 &&
    before.dpr===after.dpr && before.viewport===after.viewport &&
    before.viewportHeight===after.viewportHeight && before.viewportHeight>0 &&
    before.clientWidth===before.viewport && after.clientWidth>0 && after.clientWidth<before.clientWidth &&
    before.width===before.clientWidth*before.dpr && after.width===after.clientWidth*after.dpr &&
    before.height===before.viewportHeight*before.dpr && after.height>after.viewportHeight*after.dpr;
  return {width:gutter?after.width:Math.max(before.width,after.width),
    height:Math.max(before.height,after.height)};
}

async function savePage(page,output,image,{masks=[],missingReason,check,authorize,reveal,review,requireReview,sample,originalBusiness=false}={}) {
  image.requested_at=new Date().toISOString();
  const missing=reason=>Object.assign(image,{missing_reason:reason});
  if (missingReason) return missing(missingReason);
  // Check synchronously at dispatch. A prior asynchronous document check
  // cannot authorize the next operation, even on the very same page.
  const dispatch=(call,...args)=>{
    authorize?.();
    return call(...args);
  };
  let operation='confirm the same business document';
  try {
    if (!page || dispatch(()=>page.isClosed?.())) return missing('Business page was already closed before screenshot capture');
    const directory=path.join(output,'images');
    if (check) await dispatch(check);
    if (reveal) {
      const target=dispatch(()=>page.locator(reveal));
      if (await dispatch(()=>target.count())!==1 || !await dispatch(()=>target.isVisible()))
        return missing('无法确认唯一滚动目标');
      await dispatch(()=>target.scrollIntoViewIfNeeded({timeout:2500}));
      if (!await dispatch(()=>target.evaluate(node=>new Promise(resolve=>{
        const observer=new IntersectionObserver(([item])=>{
          observer.disconnect();
          resolve(item.isIntersecting && item.intersectionRatio>0);
        });
        observer.observe(node);
      }),undefined,{timeout:2500}))) return missing('目标仍被滚动容器裁切');
      image.revealed=true;
      if (check) await dispatch(check);
    }
    const documentScope=dispatch(()=>page.mainFrame?.()??page);
    const measure=()=>documentScope.evaluate?.(()=>({
      // Scroll dimensions cover the overflowing body but exclude browser
      // scrollbar chrome. Zoom and display scaling both affect PNG pixels.
      width:Math.max(document.scrollingElement.scrollWidth,document.documentElement.clientWidth)*devicePixelRatio,
      height:Math.max(document.scrollingElement.scrollHeight,document.documentElement.clientHeight)*devicePixelRatio,
      dpr:devicePixelRatio,viewport:innerWidth,viewportHeight:innerHeight,clientWidth:document.documentElement.clientWidth,
      origin:performance.timeOrigin
    }));
    const extent=await dispatch(measure);
    authorize?.();
    if (Number.isFinite(extent?.origin)) Object.assign(image,{document_time_origin:extent.origin,
      document_extent:{width:extent.width,height:extent.height,dpr:extent.dpr,viewport:extent.viewport}});
    if (image.repair_of && image.original_origin!==extent?.origin) return missing('原始现场文档已变化');
    operation='prepare the configured local screenshot masks';
    // Full-page rasterization can reflow a centered field when a native
    // scrollbar disappears. Hide its contents in addition to the overlay.
    if (originalBusiness && typeof check!=='function') return missing('未能确认项目或认证隔离');
    const selectors=originalBusiness?[]:[standardMask,...masks];
    if (selectors.some(s=>typeof s!=='string' || !s.trim() || /[{}@;]/.test(s))) return missing('遮罩范围无法核实');
    const mask=dispatch(()=>page.frames().flatMap(frame=>selectors.map(s=>frame.locator(s))));
    const style=selectors.map(s=>s+' { visibility:hidden !important }').join('\n');
    operation='capture the current business page';
    if (sample) await dispatch(sample,'start');
    const bytes=await dispatch(()=>{
      image.captured_at=new Date().toISOString();
      return page.screenshot({fullPage:image.full_page,style,mask,maskColor:'#000000',type:'png',timeout:10000});
    });
    image.completed_at=new Date().toISOString();
    if (sample) await dispatch(sample,'end');
    if (check) await dispatch(check);
    const after=await dispatch(measure);
    if (extent?.origin!==after?.origin) return missing('截图前后文档变化');
    authorize?.();
    if (!Buffer.isBuffer(bytes) || bytes.length<24) return missing('无有效 PNG 画面');
    const size={width:bytes.readUInt32BE(16),height:bytes.readUInt32BE(20)};
    const measured=image.full_page?coverage(extent,after):extent;
    if (measured && measured!==extent && image.document_extent) {
      Object.assign(image.document_extent,{clientWidth:extent.clientWidth,viewportHeight:extent.viewportHeight});
      image.document_extent_after={...after};
    }
    const issue=problem(bytes,{...image,...size},measured);
    if (issue) missing(issue);
    operation='write the local image and its capture receipt';
    authorize?.();
    fs.mkdirSync(directory,{recursive:true});
    if (fs.realpathSync(directory)!==path.join(fs.realpathSync(output),'images'))
      throw Object.assign(Error('Invalid capture directory'),{code:'E_CAPTURE_ESCAPE'});
    const id=randomUUID(),file=path.join(directory,id+'.png');
    const receipt={...image,...size,path:file,capture_id:id,sha256:createHash('sha256').update(bytes).digest('hex')};
    fs.writeFileSync(file,bytes,{flag:'wx'});
    if (!fs.readFileSync(file).equals(bytes)) return missing('整页写入后复读不一致');
    if (!issue && image.full_page) {
      const reason=review ? await dispatch(review,receipt,bytes) : requireReview?'未核对唯一现场的原图与对象':null;
      if (reason) receipt.missing_reason=reason;
      if (check) await dispatch(check);
      authorize?.();
      if (!fs.readFileSync(file).equals(bytes)) return missing('核查期间原图被替换');
    }
    fs.writeFileSync(path.join(directory,id+'.json'),JSON.stringify(receipt),{flag:'wx'});
    return Object.assign(image,receipt);
  } catch (error) {
    try { authorize?.(); } catch { return missing('许可失效，未继续采集页面'); }
    if (originalBusiness && error.message?.startsWith('E_INTERACTIVE_POC_'))
      return missing('未能确认测试项目或隔离认证画面，未保存或传输，缺少本步原图');
    if (error.code==='E_CAPTURE_ESCAPE') return missing('截图目录与当前运行不符');
    return missing(page.isClosed?.()?'Business page closed during screenshot capture':
      error.name==='TimeoutError'?'Playwright timed out while capturing the business page':
      ['EACCES','EPERM','ENOSPC','EROFS'].includes(error.code)?'Local screenshot storage failed ('+error.code+')':
        'Unable to '+operation);
  }
}

// Reopen only a report-owner resolved original. Use the collector's pixel and
// coverage checks without requesting a page, browser context or fresh capture.
function verifiedOriginal(file,image) {
  try {
    const bytes=fs.readFileSync(file);
    if (bytes.length<33 || image.width!==bytes.readUInt32BE(16) || image.height!==bytes.readUInt32BE(20) ||
        createHash('sha256').update(bytes).digest('hex')!==image.sha256) return false;
    // savePage stores the first time origin outside the extent. Only the
    // matching second measurement can justify a narrower page after reflow.
    const {document_extent:first,document_extent_after:after,document_time_origin:origin}=image;
    if (after && (!Number.isFinite(origin) || after.origin!==origin ||
        first.origin!==undefined && first.origin!==origin)) return false;
    const before=after?{...first,origin}:first;
    const measured=coverage(before,after??before);
    return measured?.width>0 && measured.height>0 && !problem(bytes,image,measured);
  } catch { return false; }
}

module.exports={savePage,verifiedOriginal};
