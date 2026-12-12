/** Business conclusions for one approved write. Never issue a second action. */
function identifies(text,id) {
  return text.split(id).length===2 && text.split(id).every((part,index)=>
    !/[A-Za-z0-9_-]/.test(index===0 ? part.slice(-1) : part.slice(0,1)));
}

function validWrite(step) {
  const {write,visible,response,control} = step.verify;
  const id = response?.object?.value;
  const text = s => typeof s==='string' && s.trim().length>0;
  return step.action==='click' && ['row','snapshot','unique'].includes(step.target?.strategy) &&
    step.target.role==='button' && (step.max_actions===undefined || step.max_actions===1) && !control &&
    ['accepted','rejected','sent','delivered','feedback'].includes(write?.level) &&
    Object.keys(write).every(k=>['level','allow_receipt_only','rejected_text'].includes(k)) &&
    typeof write.allow_receipt_only==='boolean' && text(id) &&
    response.business?.key==='accepted' && response.business.value===(write.level!=='rejected') &&
    (visible ? visible.require_change===true && text(visible.text) :
      write.allow_receipt_only && ['accepted','rejected'].includes(write.level)) &&
    (!Object.hasOwn(write,'rejected_text') || visible && text(write.rejected_text) &&
      identifies(write.rejected_text,id) && write.rejected_text!==visible.text);
}

function assessWrite(spec,result) {
  const {level,allow_receipt_only,rejected_text}=spec.write;
  const {page_result:page,interface_result:receipt}=result;
  const id=spec.response.object.value;
  const current = typeof page.actual==='string' && page.baseline && page.actual!==page.baseline.actual;
  const fresh = current && page.status==='passed' && page.actual===spec.visible?.text;
  const scoped = fresh && identifies(page.actual,id) && level!=='feedback';
  const pageAcceptance = current && page.actual===rejected_text ? 'rejected' :
    scoped && ['accepted','rejected'].includes(level) ? level : 'unknown';
  const attributable = receipt.matches===1 && receipt.response_object===id && receipt.field==='accepted' &&
    typeof receipt.actual==='boolean' && ['passed','failed'].includes(receipt.status);
  const natural = attributable ? (receipt.actual?'accepted':'rejected') : 'unknown';
  const replies = new Set(receipt.events?.map(event=>event.accepted).filter(value=>typeof value==='boolean'));
  const conflict = replies.size>1 || natural!=='unknown' && (pageAcceptance!=='unknown' && pageAcceptance!==natural ||
    natural==='rejected' && scoped && ['sent','delivered'].includes(level));
  const acceptance = conflict ? 'conflict' : receipt.matches>1 ? 'unknown' : pageAcceptance!=='unknown' ? pageAcceptance :
    allow_receipt_only ? natural : 'unknown';
  const write_result = {object_id:id,level,acceptance,sent:'unknown',delivered:'unknown',
    feedback:page.actual ?? null,feedback_status:current && page.actual ? 'recorded' : 'unverified'};
  if (!conflict && !(receipt.matches>1) && scoped && ['sent','delivered'].includes(level)) write_result[level]='verified';
  let status='unknown';
  if (['accepted','rejected'].includes(acceptance)) {
    if (level==='feedback') status=write_result.feedback_status==='recorded'?'passed':'unknown';
    else if (level==='rejected' || acceptance==='rejected') status=level===acceptance?'passed':'failed';
    else if (level==='accepted') status='passed';
  }
  if (write_result[level]==='verified') status='passed';
  const detail = {accepted:'已受理',rejected:'明确拒绝',conflict:'同层受理证据冲突',unknown:'受理未知'};
  const actual_result = [result.actual_result,id+' '+detail[acceptance],
    '发送'+(write_result.sent==='verified'?'已核实':'未知'),
    '送达'+(write_result.delivered==='verified'?'已核实':'未知'),
    status==='unknown' && '结果未知，仅只读对账，停止依赖步骤，禁止重提'].filter(Boolean).join('。');
  return {...result,write_result,actual_result,status};
}

module.exports={validWrite,assessWrite};
