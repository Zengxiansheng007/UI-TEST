'use strict';

// Playwright dismisses unobserved dialogs by default. Keep a passive listener
// for this action and rely on browser events, never the blocked renderer.
const pending=new WeakSet();

async function watchDialogs(page,binding,step) {
  if (pending.has(page)) throw Error('E_CHROME_DIALOG_PENDING');
  const passive=()=>{};
  page.on('dialog',passive);
  let session,frameId,trigger,record;
  let interrupt,closed;
  const completed=new Promise(resolve=>{closed=resolve;});
  async function received(signal) {
    let timer;
    try {
      return await Promise.race([signal.then(()=>true),new Promise(resolve=>{
        timer=setTimeout(()=>resolve(false),1000);
      })]);
    } finally { clearTimeout(timer); }
  }
  const interrupted=new Promise(resolve=>{interrupt=resolve;});
  function opening(event) {
    pending.add(page);
    if (record) {
      record.additional=true;
      interrupt();
      return;
    }
    const spec=step.native_dialog;
    const matches=!!spec && event.type===spec.type && event.message===spec.message &&
      event.url===binding.url && !!frameId && frameId===event.frameId;
    record={type:event.type,frame_id:event.frameId??null,binding,trigger,
      opened_at:new Date().toISOString(),matched:matches,handler:null,count:0,
      image_missing_reason:'原生弹框位于浏览器界面，网页视口图不能证明其内容'};
    interrupt();
  }
  function closing(event) {
    pending.delete(page);
    closed();
    if (!record || record.closed_at) return;
    record.closed_at=new Date().toISOString();
    record.result=event.result?'accept':'dismiss';
    if (!record.count) record.handler='unknown';
    if (event.frameId!==record.frame_id) record.frame_mismatch=true;
  }
  async function close() {
    page.off('dialog',passive);
    await session?.detach().catch(()=>{});
  }
  try {
    session=await page.context().newCDPSession(page);
    session.on('Page.javascriptDialogOpening',opening);
    session.on('Page.javascriptDialogClosed',closing);
    await session.send('Page.enable');
    frameId=(await session.send('Page.getFrameTree')).frameTree.frame.id;
  } catch {
    await close();
    throw Error('E_CHROME_DIALOG_MONITOR');
  }
  return {
    get record(){return record;},
    interrupted,
    mark(tool,sequence) {
      trigger={step_id:step.step_id,sequence,tool};
    },
    async check(result,call,tools) {
      if (trigger && result?.ref) trigger.receipt=result.ref;
      const spec=step.native_dialog;
      if (!record && (spec || result?.dialog)) await received(interrupted);
      if (!record) return !spec && !result?.dialog;
      const capable=tools.some(tool=>(tool.name??tool)==='handle_dialog');
      if (!record.matched || !capable || !trigger.receipt || result.error || record.additional ||
          record.closed_at || result.dialog?.type!==spec.type || result.dialog.message!==spec.message ||
          !['accept','dismiss'].includes(spec.choice)) return false;
      const args={pageId:binding.pageId,action:spec.choice};
      if (spec.type==='prompt' && spec.choice==='accept') args.promptText=spec.prompt_text;
      record.count=1;
      record.choice=spec.choice;
      record.handler='unknown';
      record.requested_at=new Date().toISOString();
      const answer=await call('handle_dialog',args).catch(()=>null);
      if (answer?.ref) record.receipt=answer.ref;
      if (!record.receipt || answer.error || !await received(completed) ||
          record.result!==spec.choice || record.additional || record.frame_mismatch) return false;
      record.handler='chrome-devtools-mcp';
      return true;
    },
    close
  };
}

module.exports={watchDialogs,pending};
