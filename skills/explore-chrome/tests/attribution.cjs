'use strict';
const {EventEmitter}=require('node:events');
const {createHash}=require('node:crypto');
const fs=require('node:fs/promises');
const {join}=require('node:path');
const {runChromeCase}=require('../scripts/chrome_step.cjs');
const {bindChromePage}=require('../scripts/chrome_page.cjs');
const {observeStep}=require('../../explore/scripts/step_observation.cjs');

async function sample(output,mode) {
  const origin='http://127.0.0.1:8410', url=origin+'/';
  const page=new EventEmitter(), actions=[];
  const context={pages:()=>[page],newCDPSession:async()=>({
    send:async()=>({targetInfo:{type:'page',url,targetId:'chosen'}}),detach:async()=>{}
  })};
  let text='ready', req;
  const target={count:async()=>1,isVisible:async()=>true,and:()=>target,or:()=>target,
    getByRole:()=>target,innerText:async()=>text};
  Object.assign(page,{url:()=>url,context:()=>context,isClosed:()=>false,mainFrame:()=>page,
    evaluate:async()=>({url,timeOrigin:8}),getByRole:()=>target,locator:()=>target});
  const selected={pageId:3,url,timeOrigin:8};
  const bound=await bindChromePage({contexts:()=>[context]},selected,observeStep);
  const step=(step_id,action,before_text,expected)=>({step_id,action,intent:step_id,expected_result:expected,
    target:{strategy:'snapshot',selector:'#'+step_id,role:'button',name:step_id},
    verify:{visible:{selector:'#state',text:expected,before_text,timeoutMs:1000}}});
  const approve=step('approve','click','ready','T-02 accepted');
  approve.verify.visible.require_change=true;
  approve.verify.write={level:'accepted',allow_receipt_only:true};
  approve.verify.response={origin,method:'POST',pathname:'/approve',object:{source:'json',key:'id',value:'T-02'},
    business:{key:'accepted',value:true},timeoutMs:900};
  const read=step('read','read',undefined,'T-02 revoked');
  if(mode==='interactive') {
    delete read.target.name;
    read.target.name_prefix='read ';
  }
  const send=step('send','click','T-02 accepted','T-02 sent');
  const negative=mode.startsWith('reject');
  let changed;
  if (negative) {
    const visible=()=>text==='T-02 rejected';
    const node={checkVisibility:visible,getClientRects:()=>[{}],closest:()=>null,
      get innerText(){return text;},getAttribute:k=>k==='role'?'alert':null};
    const other=Object.create(node);
    global.document={querySelectorAll:s=>s==='#state'?[node]:
      s==='.toast' && visible() ? mode==='reject-other'?[node,other]:[node]:[],
      addEventListener(){},removeEventListener(){}};
    global.MutationObserver=class {constructor(fn){changed=fn;} observe(){} disconnect(){}};
    page.evaluateHandle=async(fn,arg)=>{
      const handle=fn(arg);
      return {evaluate:async(f,p)=>f(handle,p),dispose:async()=>{}};
    };
    approve.verify.visible.text=approve.expected_result='T-02 rejected';
    approve.verify.write={level:'rejected',allow_receipt_only:true,required:['unchanged']};
    approve.verify.response.business.value=false;
    approve.feedback={channels:[{kind:'toast',severity:'error',selector:'.toast'}]};
  }
  const plan={run_id:'late',approval_ref:'controlled-'+mode,target_url:url,case_id:'C',branch_id:'main',
    attempt_ref:'one',steps:negative?[approve]:[approve,read,send]};
  const linked=mode==='linked'||mode==='linked-no-capture';
  if(linked){
    if(mode==='linked-no-capture') approve.evidence_required='original-page';
    // Same observer and original live request. The stale success field remains
    // visible while the other case observes the late rejection.
    const field=(selector,text)=>({selector,text});
    const meta={target_url:url,approval_ref:plan.approval_ref,case_version:'v1',depends_on:[],
      branch_id:'main',attempt_ref:'one',session_guard:field('#user','tester')};
    const guard=(from,after,permission,records)=>({
      object:field('#id','T-02'),state:{...field('#status',from),after},content:field('#body','body'),
      audience:field('#who','team'),permission:field('#perm',permission),records:field(records,'none')});
    Object.assign(approve,{write_guard:guard('ready','pending','create','#created'),max_actions:1,risk_level:'r2-ui-write-test'});
    Object.assign(send,{write_guard:guard('pending','approved','review','#reviewed'),max_actions:1,risk_level:'r2-ui-write-test'});
    send.verify.write=approve.verify.write;
    send.verify.response={...approve.verify.response,pathname:'/review'};
    send.verify.visible.require_change=true;
    send.verify.visible.before_text='T-02 revoked';
    read.step_id='approve';
    const resume=step('resume','read',undefined,'T-02 sent');
    const linked_call={packet_id:'pb',resume_step:'resume',object:field('#id','T-02'),
      state:{...field('#status','pending'),after:'approved'},permission:{...field('#perm','review'),after:'done'}};
    plan.cases=[{...meta,case_id:'A',packet_id:'pa',linked_call,steps:[approve,resume]},
      {...meta,case_id:'B',packet_id:'pb',steps:[read,send]}];
    for(const key of ['case_id','branch_id','attempt_ref','steps'])delete plan[key];
    bound.writeSnapshot=async selectors=>{
      const values={'#user':'tester','#id':'T-02','#status':req?'pending':'ready','#body':'body','#who':'team',
        '#perm':req?'review':'create','#created':req?'T-02':'none','#reviewed':'none'};
      return Object.fromEntries(Object.entries(selectors).map(([k,key])=>[k,values[key]]));
    };
  }
  const raw=JSON.stringify(plan);
  const plan_sha256=createHash('sha256').update(raw).digest('hex');
  await fs.writeFile(join(output,'chrome-plan.json'),raw);
  await fs.writeFile(join(output,'.chrome-plan-approval.json'),JSON.stringify({
    run_id:'late',approval_ref:plan.approval_ref,plan_sha256}));
  let snapshots=0;
  async function call(tool,{uid}) {
    if(tool==='take_snapshot'){
      const n=++snapshots;
      if(n===(mode==='interactive'?3:2)) {
        actions.push('read');
        page.emit('response',{request:()=>req,status:()=>200,ok:()=>true,
          json:async()=>({id:'T-02',accepted:false,extra:'confidential'})});
        page.emit('requestfinished',req);
        text='T-02 revoked';
      }
      return {ref:'snap'+n,text:'uid=1 button "approve"\nuid=2 button "read'+
        (mode==='interactive'?' T-02':'')+'"\nuid=3 button "send"'};
    }
    if(linked && uid!=='1')actions.push('unexpected');
    if(uid!=='1') throw Error('Unexpected dependent action');
    actions.push('approve');
    text='T-02 accepted';
    req={frame:()=>page,method:()=>'POST',url:()=>origin+'/approve',
      redirectedFrom:()=>null,postData:()=>'{"id":"T-02"}'};
    page.emit('request',req);
    if(negative) {
      text='T-02 rejected';
      changed();
      page.emit('response',{request:()=>req,status:()=>400,ok:()=>false,
        json:async()=>({id:'T-02',accepted:false,unchanged:mode!=='reject-changed'})});
      page.emit('requestfinished',req);
    }
    return {ref:'once'};
  }
  const {capturePage,reviewPage}=require('./page_sample.cjs');
  if (mode!=='linked-no-capture') bound.capturePage=capturePage;
  const receipt=await runChromeCase({output,plan_sha256,bound,call,reviewPage,...(linked&&{caseIndex:1}),tools:['take_snapshot','click'],
    chooseTarget:({candidates})=>({uid:candidates[0].uid,basis:'T-02'})});
  if(page.eventNames().length)throw Error('Listener retained');
  return {plan,receipt,actions};
}

sample(process.argv[2],process.argv[3]).then(value=>console.log(JSON.stringify(value)));
