'use strict';

// One read in the already bound document. Sample text runs rather than the
// container centre (a mask or a clipping ancestor can hide just one line).
function inspectPresentation({visible:{selector},request}) {
  const unique=selector=>{
    const matches=document.querySelectorAll(selector);
    return matches.length===1 ? matches[0] : null;
  };
  const field=selector=>{
    const el=unique(selector);
    return el?.checkVisibility({opacityProperty:true,visibilityProperty:true}) ? el : null;
  };
  const node=unique(selector);
  if (!node) return null;
  const data={selector,text:node.innerText,at_ms:performance.now(),
    rectangles:0,transparent:0,obscured:0,clipped:0};
  if (request.stored) {
    const {selector}=request.stored, el=field(selector);
    data.stored={selector,value:el?.matches('textarea,input[type=text],input:not([type])') ? el.value : null};
  }
  if (request.selection) {
    const {selector}=request.selection, el=field(selector);
    const selected=el?.selectedOptions?.length===1 ? el.selectedOptions[0] : null;
    data.selection={selector,label:selected?.label??null,value:selected?.value??null};
  }
  const walker=document.createTreeWalker(node,NodeFilter.SHOW_TEXT);
  const range=document.createRange();
  for (let part;part=walker.nextNode();) {
    const el=part.parentElement, style=getComputedStyle(el);
    const transparent=!el.checkVisibility({opacityProperty:true,visibilityProperty:true}) ||
      /^(?:rgba\([^,]+,[^,]+,[^,]+,|[^()]+\([^()]*\/)\s*0(?:\.0+)?%?\s*\)$/i.test(style.webkitTextFillColor || style.color);
    const ancestors=[];
    for (let p=el;p;p=p.parentElement) {
      const css=getComputedStyle(p);
      if (css.overflowX!=='visible'||css.overflowY!=='visible')
        ancestors.push({box:p.getBoundingClientRect(),x:css.overflowX!=='visible',y:css.overflowY!=='visible'});
    }
    for (const match of part.data.matchAll(/\S/gu)) {
      range.setStart(part,match.index);
      range.setEnd(part,match.index+match[0].length);
      for (const r of range.getClientRects()) {
        if (!r.width || !r.height) continue;
        data.rectangles++;
        if (transparent) {data.transparent++; continue;}
        if (r.left<0 || r.top<0 || r.right>innerWidth || r.bottom>innerHeight ||
            ancestors.some(({box,x,y})=>x&&(r.left<box.left-0.5||r.right>box.right+0.5) ||
                                         y&&(r.top<box.top-0.5||r.bottom>box.bottom+0.5))) {
          data.clipped++; continue;
        }
        const hit=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);
        if (hit!==el && hit && !hit.contains(el)) {
          const style=getComputedStyle(hit);
          if (style.opacity==='1' && style.backgroundColor.startsWith('rgb(')) data.obscured++;
          else if (!el.contains(hit)) data.uncertain=true;
        }
      }
    }
  }
  return data;
}

function assessPresentation(step,data,read) {
  const {stored,selection}=step.presentation;
  read.presentation=data;
  const failures=[];
  if (!data?.rectangles || data.uncertain || stored && data.stored.value===null ||
      selection && data.selection.value===null) {
    read.status='blocked';
    read.actual_result+='。可读性或原值证据不足，停止依赖动作';
    return;
  }
  if (stored && stored.value!==data.stored.value) failures.push('保存内容错误');
  if (selection && selection.value!==data.selection.value) failures.push('下拉编码错误');
  if (selection && selection.label!==data.selection.label) failures.push('下拉文案错误');
  read.source_valid=!failures.length;
  if (data.transparent) failures.push('文字透明');
  if (data.clipped) failures.push('文字截断');
  if (data.obscured) failures.push('文字被遮挡');
  if (data.text!==step.verify.visible.text) failures.push('展示文字或格式不符');
  if (failures.length) {
    read.status='failed';
    read.actual_result+='。'+failures.join('、');
  }
}

module.exports={inspectPresentation,assessPresentation};
