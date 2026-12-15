'use strict';
// Controlled DOM and MCP boundaries only. No browser or network.
const assert=require('node:assert/strict');
const test=require('node:test');
const {bindChromePage}=require('../scripts/chrome_page.cjs');
const {runChromeStep}=require('../scripts/chrome_step.cjs');
const {observeStep}=require('../../explore/scripts/step_observation.cjs');

const longMessage='预览通过 · '+'每条记录都需核实'.repeat(80)+'原文结尾 037';
const poc={project_group:'demo',product:'sample',system:'review',environment:'test',source:'confirmed-test-data'};
async function sample(variant='observe',output,plan_sha256){
  const selected={pageId:7,timeOrigin:123,url:'http://127.0.0.1:8890/'};
  const watchers=new Set(),nodes=[];
  const change=()=>watchers.forEach(w=>w());
  let done=false;
  function message(text,visible,source='origin'){
    const node={innerText:text,visible,checkVisibility(){return this.visible;},
      getAttribute:key=>key==='data-action-id'?source:null,closest:()=>null,
      getClientRects(){return this.visible?[{}]:[];},isConnected:true};
    nodes.push(node);return node;
  }
  const old=message('old',true);
  message('private hidden',false);
  const success=variant.startsWith('success');
  const result=success ? message('waiting',true,null) : null;
  const notices=success ? [result] : [];
  if(result){
    nodes.pop(); // The status node has no toast class.
    result.getAttribute=k=>k==='role'?'status':null;
  }
  const doc={querySelectorAll:s=>s==='.toast'?nodes:s==='#result'&&success?[result]:
      s.includes('[role="status"]')?notices:[],addEventListener(){},removeEventListener(){}};
  const page={
    frames:()=>[{evaluate:async()=>['T-02 completed']}],
    url:()=>selected.url,isClosed:()=>false,context:()=>({newCDPSession:async()=>({
      send:async()=>({targetInfo:{url:selected.url,type:'page',targetId:'one'}}),async detach(){}})}),
    evaluate:async()=>({url:selected.url,timeOrigin:123}),
    async evaluateHandle(fn,arg){
      const handle=fn(arg);
      return {evaluate:async(f,param)=>f(handle,param),async dispose(){}};
    },
    getByRole(){return this.locator();},locator(){return {and(){return this;},or(){return this;},getByRole(){return this;},count:async()=>1,
      isVisible:async()=>true,innerText:async()=>done?'T-02 completed':'waiting'};}
  };
  if(variant!=='withoutListeners') Object.setPrototypeOf(page,new (require('node:events').EventEmitter)());
  const step={step_id:'check',action:'click',intent:'check',expected_result:'T-02 completed',
    target:{strategy:'snapshot',selector:'#go',name:'check',role:'button'},
    feedback:{expectation:variant==='strict'?'no-error':'observe',source:'origin',
      channels:[{selector:'.toast',kind:'toast',severity:'error'}]},
    verify:{visible:{selector:'#result',text:'T-02 completed',before_text:'waiting',timeoutMs:500}}};
  const bound=await bindChromePage({contexts:()=>[{pages:()=>[page]}]},selected,observeStep);
  if(variant==='timeout')step.verify.visible.timeoutMs=20;
  if(success || variant==='ordinary')delete step.feedback;
  const interactive=variant==='interactive';
  if (interactive) {
    delete step.target.name;
    step.target.name_prefix='check ';
  }
  let number=0;
  const chooseTarget=({candidates})=>({uid:candidates[0].uid,basis:'Current task T-02'});
  const call=async (name,args)=>{
    if(name==='take_snapshot'){
      if(interactive) return {ref:'snap'+(++number),text:'uid=1_'+number+' button "check T-02"'};
      return {ref:'snap',text:'uid=1_2 button "check"'};
    }
    if(interactive) assert.deepEqual(args,{uid:'1_2',pageId:7});
    assert.equal(name,'click');
    if(success){
      if(variant==='success-other'){
        const other=message('T-02 completed',true,null);nodes.pop();notices.push(other);
        other.getAttribute=k=>k==='role'?'status':null;
      }
      if(variant==='success-flash'){result.innerText='unexpected failure';change();}
      result.innerText='T-02 completed';change();
      done=true;
      return {ref:'once'};
    }
    old.innerText=variant==='long'?longMessage:'flash';change();change();
    if(variant!=='persistent'){old.isConnected=false;nodes.shift();change();}
    if(variant==='cancel')return {ref:'cancelled',error:true};
    if(variant==='exception')throw new Error('transport lost');
    done=variant!=='timeout';
    return {ref:'once'};
  };
  global.document=doc;
  global.MutationObserver=class{
    constructor(fn){this.fn=fn;}
    observe(){watchers.add(this.fn);}
    disconnect(){watchers.delete(this.fn);}
  };
  try{
    const currentPoc=()=>({poc,surface:variant==='recovery'?'credentials':'business'});
    const row=await runChromeStep({bound,step,call,currentPoc,credentialFree:()=>true,output,plan_sha256,chooseTarget,tools:['click','take_snapshot']});
    assert.equal(watchers.size,0);
    return {row,step,binding:bound.binding};
  }finally{delete global.document;delete global.MutationObserver;}
}

if(require.main===module&&!process.env.NODE_TEST_CONTEXT)sample(...process.argv.slice(2)).then(x=>console.log(JSON.stringify(x)));
else {
test('a changed and removed notice survives the successful readback without logging hidden text',async()=>{
  const {row}=await sample();
  assert.equal(row.status,'passed');
  assert.equal(row.feedback.baseline.length,2);
  assert.ok(!JSON.stringify(row).includes('private hidden'));
  assert.deepEqual(row.feedback.events.map(e=>e.change),['changed','removed']);
  assert.equal(row.feedback.events[0].text,'flash');
});

for (const [variant,status,termination] of [
  ['ordinary','passed','complete'], ['persistent','passed','complete'],
  ['exception','unknown','cancelled'], ['cancel','unknown','cancelled'], ['timeout','failed','timeout']
]) test('the window closes without cross-step loss: '+variant,async()=>{
  const {row}=await sample(variant);
  assert.equal(row.status,status);
  assert.equal(row.feedback.events[0].text,'flash');
  assert.equal(row.feedback.coverage.termination,termination);
  assert.ok(row.feedback.coverage.ended_ms>=row.feedback.events.at(-1).at_ms);
  assert.equal(row.feedback.events.length,variant==='persistent'?1:2);
});
}

if(process.env.NODE_TEST_CONTEXT)test('missing auxiliary listeners cannot suppress the approved click or DOM observations',async()=>{
  const {row}=await sample('withoutListeners');
  assert.equal(row.status,'passed');
  assert.equal(row.action_receipt_ref,'once');
  assert.equal(row.feedback.events[0].text,'flash');
  assert.deepEqual(row.technical.coverage,{script:'unavailable',network:'unavailable'});
});

if(process.env.NODE_TEST_CONTEXT)test('confirmed POC retains feedback beyond the summary in its original time window',async t=>{
  const fs=require('node:fs'),path=require('node:path');
  const output=fs.mkdtempSync(path.join(require('node:os').tmpdir(),'notice-'));
  t.after(()=>fs.rmSync(output,{recursive:true,force:true}));
  const {step,binding}=await sample();
  const approval_ref='local',run_id='local';
  const plan={approval_ref,run_id,target_url:binding.url,case_id:'one',attempt_ref:'a',branch_id:'b',steps:[step]};
  const bytes=JSON.stringify(plan),digest=require('node:crypto').createHash('sha256').update(bytes).digest('hex');
  fs.writeFileSync(path.join(output,'chrome-plan.json'),bytes);
  fs.writeFileSync(path.join(output,'.chrome-plan-approval.json'),JSON.stringify({approval_ref,run_id,plan_sha256:digest,poc}));
  const {row}=await sample('long',output,digest);
  assert.equal(row.feedback.events[0].text,longMessage);
  assert.equal(row.feedback.events[1].change,'removed');
});
