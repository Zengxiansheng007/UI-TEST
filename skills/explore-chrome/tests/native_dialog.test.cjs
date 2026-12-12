'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
const {EventEmitter}=require('node:events');
const {bindChromePage}=require('../scripts/chrome_page.cjs');
const {runChromeStep,runChromeCase}=require('../scripts/chrome_step.cjs');
const {mkdtemp,mkdir,writeFile,rm}=require('node:fs/promises');
const {join}=require('node:path');
const {tmpdir}=require('node:os');
const {createHash}=require('node:crypto');

const url='http://127.0.0.1:9000/task',message='Review T-02';
async function fixture(t,{choice='observe',auto=false,mismatch=false,delay=false,passiveOnly=false,format}={}) {
  const root=await mkdtemp(join(tmpdir(),'dialog-review-'));
  t.after(()=>rm(root,{force:true,recursive:true}));
  const output=join(root,'run');
  await mkdir(output);
  const step={step_id:'inspect',action:'click',intent:'Review',expected_result:'T-02 done',
    native_dialog:{type:'confirm',message,choice,object:'T-02'},max_actions:1,
    target:{strategy:'snapshot',name:'Review T-02',role:'button',selector:'#go'},
    verify:{visible:{selector:'#status',before_text:'T-02 ready',text:'T-02 done',require_change:true}}};
  const plan={steps:[step],run_id:'native',target_url:url,approval_ref:'test'};
  const raw=JSON.stringify(plan);
  const plan_sha256=createHash('sha256').update(raw).digest('hex');
  await writeFile(join(output,'chrome-plan.json'),raw);
  await writeFile(join(output,'.chrome-plan-approval.json'),JSON.stringify({...plan,plan_sha256}));
  const history=[];
  let modal=false;
  const page=new EventEmitter(),cdp=new EventEmitter();
  cdp.detach=async()=>{if(modal && passiveOnly)await new Promise(()=>{});};
  cdp.send=async method=>{
    if(method==='Target.getTargetInfo')return {targetInfo:{targetId:'id',type:'page',url}};
    if(method==='Page.getFrameTree')return {frameTree:{frame:{id:'frame',url}}};
    assert.equal(method,'Page.enable');
  };
  const context={pages:()=>[page],newCDPSession:async()=>cdp};
  const locator={and:()=>locator,count:async()=>1,isVisible:async()=>true,innerText:async()=>'T-02 ready'};
  const identity={url,timeOrigin:4};
  Object.assign(page,{url:()=>url,context:()=>context,isClosed:()=>false,locator:()=>locator,getByRole:()=>locator,
    evaluate:async()=>{if(modal)throw Error('blocked document');return identity;}});
  const bound=await bindChromePage({contexts:()=>[context]},{pageId:2,...identity},async(_,spec,go)=>{
    await go();history.push('read');return {status:'passed',verification_actor:'playwright',actual_result:'T-02 done'};
  });
  const call=async(tool,args)=>{
    history.push(tool);
    if(tool==='take_snapshot')return {text:'uid=1 button "Review T-02"',ref:'snapshot'};
    if(tool==='click'){
      const open=()=>{
        modal=true;
        if(passiveOnly){page.emit('dialog',{type:()=> 'confirm'});return;}
        cdp.emit('Page.javascriptDialogOpening',{message:mismatch?'T-01':message,type:'confirm',url,frameId:'frame'});
        if(!page.listenerCount('dialog')||auto){
          modal=false;cdp.emit('Page.javascriptDialogClosed',{result:false,frameId:'frame'});
        }
      };
      if(delay)setImmediate(open);else open();
      const dialog={type:'confirm',message};
      if (format==='withdrawn')await writeFile(join(output,'.chrome-plan-approval.json'),'{}');
      if (format==='mcp') return {ref:'trigger',structuredContent:{dialog},isError:false};
      if (format==='plain') return {ref:'trigger',text:'Open dialog'};
      if (format==='conflict') return {ref:'trigger',dialog,structuredContent:{dialog:{...dialog,message:'T-99'}}};
      return {ref:'trigger',dialog};
    }
    assert.equal(tool,'handle_dialog');
    assert.deepEqual(args,{pageId:2,action:'accept'});
    modal=false;cdp.emit('Page.javascriptDialogClosed',{result:true,frameId:'frame'});
    return {ref:'handle'};
  };
  const options={bound,output,plan_sha256,tools:['click','take_snapshot','handle_dialog'],call};
  const rebind=()=>bindChromePage({contexts:()=>[context]},{pageId:2,...identity},async()=>{});
  return {page,rebind,run:async()=>(await runChromeCase(options)).steps[0],single:()=>runChromeStep({...options,step}),history};
}

test('unauthorized confirmation stops on the original step with no page read or dialog action',async t=>{
  const f=await fixture(t);
  const row=await f.run();
  assert.equal(row.status,'blocked');
  assert.deepEqual(f.history,['take_snapshot','click']);
  assert.equal(row.native_dialog.type,'confirm');
  assert.equal(row.native_dialog.handler,null);
  assert.equal(row.native_dialog.trigger.sequence,1);
  assert.equal(row.native_dialog.trigger.receipt,'trigger');
  assert.equal(row.native_dialog.closed_at,undefined);
  assert.match(row.image_missing_reason,/原生/);
  for(const channel of ['popup','framedetached','framenavigated']) assert.equal(f.page.listenerCount(channel),0);
  await assert.rejects(f.rebind,/E_CHROME_DIALOG_PENDING/);
  await f.run();
  assert.equal(f.history.filter(x=>x==='click').length,1);
});

test('reserved choice requires matched MCP ownership and independent readback',async t=>{
  const f=await fixture(t,{choice:'accept'});
  const row=await f.run();
  assert.equal(row.status,'passed');
  assert.deepEqual(f.history,['take_snapshot','click','handle_dialog','read']);
  assert.equal(row.native_dialog.handler,'chrome-devtools-mcp');
  assert.equal(row.native_dialog.result,'accept');
  assert.equal(row.native_dialog.count,1);
  assert.equal(row.native_dialog.receipt,'handle');
  assert.ok(row.native_dialog.opened_at<=row.native_dialog.closed_at);
});

test('do not authorize the step helper, unmatched objects, or unowned closures',async t=>{
  const direct=await fixture(t,{choice:'accept'});
  assert.equal((await direct.single()).status,'blocked');
  assert.deepEqual(direct.history,['take_snapshot']);
  for(const flags of [{auto:true},{mismatch:true}]){
    const f=await fixture(t,{choice:'accept',...flags});
    const row=await f.run();
    assert.equal(row.status,'unknown');
    assert.deepEqual(f.history,['take_snapshot','click']);
    assert.equal(row.native_dialog.handler,flags.auto?'unknown':null);
    assert.equal(row.native_dialog.count,0);
  }
});

test('a missing CDP opening cannot strand the stop or grant a choice', {timeout:4000},async t=>{
  const f=await fixture(t,{choice:'accept',passiveOnly:true});
  const row=await f.run();
  assert.equal(row.status,'unknown');
  assert.equal(row.native_dialog.type,'confirm');
  assert.equal(row.native_dialog.matched,false);
  assert.deepEqual(f.history,['take_snapshot','click']);
});

test('the official structured MCP result works directly and missing or contradictory evidence cannot authorize',async t=>{
  for(const format of ['mcp','plain','conflict','withdrawn']){
    const f=await fixture(t,{choice:'accept',format});
    const row=await f.run();
    assert.equal(row.status,format==='mcp'?'passed':'blocked');
    assert.equal(row.native_dialog.count,format==='mcp'?1:0);
  }
});
