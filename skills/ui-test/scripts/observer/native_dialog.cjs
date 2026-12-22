'use strict';

// Playwright dismisses unobserved dialogs by default. Keep a passive listener
// for this action and rely on browser events, never the blocked renderer.
const pending=new WeakSet();

async function watchDialogs(page,binding,step) {
  if (pending.has(page)) throw Error('E_CHROME_DIALOG_PENDING');
  let observed;
  const passive=dialog=>{
    if (!record) {
      observed={type:dialog.type()};
      pending.add(page);
    }
  };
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
    const matches=!!trigger && !!spec && event.type===spec.type && event.message===spec.message &&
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
  function close() {
    // CDP detach and DOM cleanup can themselves block behind an open prompt.
    // Keep the passive listener until closure or destruction of this page.
    if (pending.has(page)) {
      void completed.then(dispose);
      return;
    }
    return dispose();
  }
  async function dispose() {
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
    interrupted,completed,
    mark(tool,sequence) {
      trigger={step_id:step.step_id,sequence,tool};
    },
    async check(result,call,tools,authorized) {
      if (trigger && result?.ref) trigger.receipt=result.ref;
      const spec=step.native_dialog;
      const dialog=result?.structuredContent?.dialog ?? result?.dialog;
      if (!record && (observed || spec || dialog)) await received(interrupted);
      if (!record && observed) opening(observed);
      if (!record) return !spec && !dialog;
      if (result?.dialog && (result.dialog.type!==dialog.type || result.dialog.message!==dialog.message))
        return false;
      const capable=tools.some(tool=>(tool.name??tool)==='handle_dialog');
      if (!record.matched || !capable || !trigger.receipt || result.error || result.isError || record.additional ||
          record.closed_at || dialog?.type!==spec.type || dialog.message!==spec.message ||
          !['accept','dismiss'].includes(spec.choice)) return false;
      // Approval may be withdrawn after the click. Never consult the blocked renderer.
      if (!await authorized?.() || record.closed_at || record.additional) return false;
      const args={pageId:binding.pageId,action:spec.choice};
      if (spec.type==='prompt' && spec.choice==='accept') args.promptText=spec.prompt_text;
      record.count=1;
      record.choice=spec.choice;
      record.handler='unknown';
      record.requested_at=new Date().toISOString();
      const answer=await call('handle_dialog',args).catch(()=>null);
      if (answer?.ref) record.receipt=answer.ref;
      if (!record.receipt || answer.error || answer.isError || !await received(completed) ||
          record.result!==spec.choice || record.additional || record.frame_mismatch) return false;
      record.handler='chrome-devtools-mcp';
      return true;
    },
    close
  };
}

module.exports={watchDialogs,pending};
