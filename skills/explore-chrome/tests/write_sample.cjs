const assert = require('node:assert/strict');

const {EventEmitter} = require('node:events');
const {observeStep} = require('../../explore/scripts/step_observation.cjs');
const {bindChromePage} = require('../scripts/chrome_page.cjs');
const {runChromeStep} = require('../scripts/chrome_step.cjs');

const origin = 'http://127.0.0.1:8442';
const accepted = {id:'T-02',accepted:true};
const refused = {id:'T-02',accepted:false};

// Exercise reply semantics even when local reservation and image I/O are slow.
// Short deadline behavior is covered separately in observation_deadline.test.cjs.
async function submit({identity,responseTimeout=1500, body=accepted, feedback, before='', ready=true, calls=1,
                       level='accepted', allow=true, tool, http=200, repeats=1, expected, later, prior=false, signal, checks, transport, duplicate, delay}={}) {
  const page = new EventEmitter();
  const context = {pages:()=>[page],newCDPSession:async()=>({
    send:async()=>({targetInfo:{type:'page',url:origin+'/',targetId:'actual'}}),detach:async()=>{},
  })};
  let text=before;
  const field = {count:async()=>1,isVisible:async()=>ready,and:()=>field,innerText:async()=>{
    const reading=text;
    if (actions && later!==undefined) text=later;
    if (reading===null) throw new Error('last read timed out');
    return reading;
  }};
  Object.assign(page,{url:()=>origin+'/',context:()=>context,isClosed:()=>false,getByRole:()=>({}),
    evaluate:async()=>({url:page.url(),timeOrigin:10}),mainFrame:()=>page,locator:()=>field});
  const bound = await bindChromePage({contexts:()=>[context]}, {pageId:3,url:page.url(),timeOrigin:10},observeStep);
  const step = {step_id:'A12',action:'click',intent:'提交申请',expected_result:'核对本次申请',
    target:{selector:'#submit',name:'提交申请',role:'button',strategy:'snapshot'},
    verify:{write:{level,allow_receipt_only:allow},
      response:{origin,method:'POST',pathname:'/api/accept',object:{source:'json',key:'id',value:'T-02'},
        business:{key:'accepted',value:level!=='rejected'},timeoutMs:responseTimeout}}};
  if (checks) step.verify.write.required=checks;
  if (feedback !== undefined) {
    step.verify.visible = {selector:'#feedback',text:expected ?? (level==='feedback'?'操作成功':'T-02 已受理'),require_change:true,timeoutMs:responseTimeout};
    step.verify.write.rejected_text='T-02 已拒绝';
  }
  if (prior) {
    const arm=bound.begin.bind(bound);
    bound.begin=async spec=>{
      const observation=await arm(spec);
      // A previous UI action emits the same object's request during final checks.
      const req={frame:()=>page,method:()=>'POST',url:()=>origin+'/api/accept',
        redirectedFrom:()=>null,postData:()=>'{"id":"T-02"}'};
      page.emit('request',req);
      page.emit('response',{request:()=>req,status:()=>200,ok:()=>true,json:async()=>accepted});
      return observation;
    };
  }
  let actions=0;
  const call = async (action,args) => {
    if (action==='take_snapshot') return {ref:'snapshot',text:'uid=4_8 button "提交申请"'};
    assert.equal(action,'click');
    assert.deepEqual(args,{pageId:3,uid:'4_8'});
    actions++;
    if (tool==='blocked') return {ref:'tool',outcome:'not-dispatched'};
    text=feedback;
    signal?.(page,step);
    function natural() {
    for(let i=0;i<repeats;i++) {
      const req = {frame:()=>page,method:()=>'POST',url:()=>origin+'/api/accept',
        redirectedFrom:()=>null,postData:()=>'{"id":"T-02"}'};
      page.emit('request',req);
      if (transport) {
        req.failure=()=>({errorText:transport});
        page.emit('requestfailed',req);
        continue;
      }
      const actual=i && duplicate ? duplicate : body;
      if (body) page.emit('response',{request:()=>req,status:()=>http,ok:()=>http===200,json:async()=>actual});
      if (body) page.emit('requestfinished',req);
    }
    }
    if (delay) setTimeout(natural,delay);
    else natural();
    if (tool==='timeout') throw new Error('no MCP reply');
    return {ref:'click'};
  };
  const fs=require('node:fs/promises'),path=require('node:path');
  const root=await fs.mkdtemp(path.join(require('node:os').tmpdir(),'write-'));
  const output=path.join(root,'run');
  const plan={run_id:identity?.run_id??'write-check',case_id:identity?.case_id??'case',
    branch_id:identity?.branch_id??'main',attempt_ref:'1',
    approval_ref:'controlled',target_url:bound.binding.url,steps:[step]};
  const raw=JSON.stringify(plan);
  const plan_sha256=require('node:crypto').createHash('sha256').update(raw).digest('hex');
  let row;
  try {
    await fs.mkdir(output);
    await fs.writeFile(path.join(output,'chrome-plan.json'),raw);
    await fs.writeFile(path.join(output,'.chrome-plan-approval.json'),
      JSON.stringify({run_id:plan.run_id,approval_ref:plan.approval_ref,plan_sha256}));
    const {capturePage,reviewPage}=require('./page_sample.cjs');
    bound.capturePage=capturePage;
    row=await runChromeStep({bound,step,call,output,plan_sha256,reviewPage,tools:['take_snapshot','click']});
  } finally { await fs.rm(root,{recursive:true,force:true}); }
  assert.deepEqual(page.eventNames(),[]);
  assert.equal(actions,calls);
  return {row,step,binding:bound.binding};
}


module.exports = {submit,accepted,refused};
if (require.main===module) {
  const samples={hostRefused:{tool:'blocked'},replyLost:{tool:'timeout'},
    accepted:{},prior:{prior:true,repeats:0},refused:{level:'rejected',body:refused},denied:{body:refused},
    lostRefusal:{before:'待提交',feedback:'T-02 已拒绝',later:null},
    lostStrict:{before:'待提交',feedback:'T-02 已拒绝',later:null,allow:false},
    priorRefusal:{before:'T-02 已拒绝',feedback:'T-02 已拒绝',later:'T-02 已受理',allow:false},
    stringFlag:{body:{id:'T-02',accepted:'true'}},numericFlag:{body:{id:'T-02',accepted:1}},
    nullFlag:{body:{id:'T-02',accepted:null}},
    contradiction:{feedback:'T-02 已拒绝'},missing:{body:null},blocked:{ready:false,calls:0},
    feedback:{level:'feedback',feedback:'操作成功',body:{}}};
  const mode = process.argv[2];
  submit(samples[mode]).then(data=>{
    const {row}=data;
    console.log(process.argv[3]==='summary' ? [row.status,row.dispatch_count,
      row.readback?.write_result?.acceptance ?? 'none'].join('/') : JSON.stringify(data));
  });
}
