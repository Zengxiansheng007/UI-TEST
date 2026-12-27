'use strict';
const test=require('node:test'),assert=require('node:assert/strict');
const {readNative}=require('../scripts/interactive_native.cjs');
test('one write reads the approved native frame then a live title, keeping either gap',async()=>{
  const {pairedRead}=require('../scripts/interactive_native.cjs');
  for(const mode of ['ok','missing','unreadable','mismatch','no-title','revoked','wrong-document','failed-capture','authority','final-document','other-object','wrong-task','late-revoked','unsafe-title']) {
    const calls=[];
    let frozen=false,active;
    const actor={
      async captureReceipt(s){assert.deepEqual(s.result_checks,[notice]);frozen=true;calls.push('freeze');},
      async discardReceipt(){frozen=false;calls.push('discard');},
      async verify(s){
        assert.deepEqual(s.result_checks,active);
        const [c]=s.result_checks;
        const immediate=c.id==='notice';
        assert.equal(frozen,immediate);
        assert.equal(s.action_receipt_ref,'write-A');
        calls.push(c.id);
        frozen=false;
        if(!immediate && mode==='authority')throw Error('E_MIDSCENE_AUTHORITY');
        const gap=immediate?mode==='unreadable':mode==='no-title';
        const wrong=immediate && mode==='mismatch';
        const actual=wrong?'Rejected':immediate?'Saved':'Current';
        const trace=['aiQuery','aiAssert'].map((tool,i)=>({result_id:c.id,tool,request_id:c.id+i,
          ...(immediate && {receipt_frame:{observed_at:'2026-12-01T00:00:01.000Z'}})}));
        if(mode==='wrong-task' && !immediate)trace[0].result_id='notice';
        return {object_id:mode==='other-object'&&!immediate?'B':'A',verification_actor:'midscene',native_trace:gap?[]:trace,results:[
          {result_id:c.id,expected:c.expected,evidence:{file:c.id+'.json'},status:gap?'unreadable':wrong?'mismatch':'passed',...(!gap&&{actual})}]};
      }
    };
    const notice={id:'notice',source:'midscene-receipt',wait:'receipt',expected:'Saved'};
    const title={id:'actual',wait:'direct',expected:'Current'};
    const step={intent:'Create',operation:'aiTap',checks:['notice','actual'],result_checks:[notice,title]};
    const row={step_id:'S',case_id:'C',branch_id:'main',object_ref:'A',checks:[],actions:[{write:'save',dispatched:true,evidence:{receipt:{ref:'write-A'}}}]};
    const input={actor,step,row,attempt_ref:'a',subject:()=>'A',chrome:false,checkPermission:()=>{
      if(mode==='revoked' && calls.includes('notice') || mode==='late-revoked' && calls.includes('actual'))
        throw Error('E_CONSENT_REVOKED');
    },checkPartial:items=>{
      if(mode==='unsafe-title' && items[1].actual!==null)throw Error('E_INTERACTIVE_SENSITIVE');
    }};
    const pair=pairedRead(step,checks=>{active=checks;},async()=>{
      if(mode==='wrong-document' && calls.includes('notice') || mode==='final-document' && calls.includes('actual'))
        throw Error('E_INTERACTIVE_RECEIPT_DOCUMENT');
    });
    if(mode!=='missing')await pair.capture(input);
    if(['failed-capture','missing'].includes(mode))await pair.missed(actor);
    const read=readNative({...input,pair});
    const stops={revoked:'E_CONSENT_REVOKED','wrong-document':'E_INTERACTIVE_RECEIPT_DOCUMENT',
      authority:'E_MIDSCENE_AUTHORITY','final-document':'E_INTERACTIVE_RECEIPT_DOCUMENT',
      'other-object':'E_INTERACTIVE_NATIVE','wrong-task':'E_INTERACTIVE_NATIVE',
      'late-revoked':'E_CONSENT_REVOKED','unsafe-title':'E_INTERACTIVE_SENSITIVE'};
    if(stops[mode]){
      await assert.rejects(read,{message:stops[mode]});
      assert.equal(calls.includes('actual'),!['revoked','wrong-document'].includes(mode));
      const both=mode==='final-document'||mode==='late-revoked';
      const stored=JSON.parse(JSON.stringify(row));
      assert.deepEqual(stored.checks.map(c=>[c.id,c.actual,c.passed]),[['notice','Saved',true],['actual',both?'Current':null,both]],mode);
      const proof=stored.native_readback;
      assert.equal(proof.action_receipt_ref,'write-A');
      assert.equal(proof.object_id,'A');
      assert.equal(proof.results[0].evidence.file,'notice.json');
      assert.equal(proof.results[1].status,both?'passed':calls.includes('actual')?'unreadable':'not-run');
      assert.deepEqual(proof.native_trace.map(t=>t.result_id),both?['notice','notice','actual','actual']:['notice','notice']);
      assert.equal(row.actions.length,1);
      continue;
    }
    const [first,second]=await read;
    const skipped=['missing','failed-capture'].includes(mode);
    assert.deepEqual(calls.filter(c=>['notice','actual'].includes(c)),skipped?['actual']:['notice','actual']);
    assert.equal(first.actual,skipped||mode==='unreadable'?null:mode==='mismatch'?'Rejected':'Saved');
    assert.equal(first.passed,['ok','no-title'].includes(mode));
    assert.equal(second.actual,mode==='no-title'?null:'Current');
    assert.equal(second.passed,mode!=='no-title');
    assert.equal(row.native_readback.results.length,2);
    assert.ok(row.native_readback.native_trace.every(t=>!!t.receipt_frame===(t.result_id==='notice')));
  }
});
test('a prepared field cannot inherit an old object or a fallback with the same name',()=>{
  const {bindSubject}=require('../scripts/interactive_native.cjs');
  const spec={action_receipt_ref:'click',object_id:'A'};
  for(const [first,next] of [['A','B'],['A',null],[null,'A']]) {
    let current=first;
    const check=bindSubject({case_binding:{object_id:'A'}},()=>current);
    check(spec);
    check(structuredClone(spec));
    current=next;
    assert.throws(()=>check(spec),/NATIVE/);
  }
  assert.throws(()=>bindSubject({},()=>'B')(spec),/NATIVE/);
});
for(const chrome of [true,false]) {
  test('no synthetic second read, zero and absent values stay distinct: '+chrome,async()=>{
    let called=0;
    const actor={async verify(s){
      called++;
      assert.equal(s.attempt_id,'a');
      assert.equal(s.action_receipt_ref,'new');
      assert.equal(s.case_id,'C');
      return {verification_actor:chrome?'codex':'midscene',
        results:[{result_id:'count',expected:0,actual:0,status:'passed'}]};
    }};
    const row={case_id:'C',step_id:'S',branch_id:'main',actions:[
      {dispatched:true,evidence:{receipt:{ref:'new'}}},{dispatched:false}]};
    const step={intent:'View',operation:'click',checks:['count','label'],
      result_checks:[{id:'count',expected:0},{id:'label',expected:'B'}]};
    const input={actor,row,step,attempt_ref:'a',subject:()=>null,chrome};
    await assert.rejects(()=>readNative({...input,checkPermission:()=>{throw Error('no')}}),/no/);
    assert.equal(called,0);
    const [first,missing]=await readNative({...input,checkPermission:()=>true});
    assert.equal(called,1);
    assert.equal(first.actual,0); assert.equal(first.passed,true);
    assert.equal(missing.actual,null);assert.equal(missing.passed,false);
    assert.equal(row.native_readback.results.length,1);
  });
}

test('only the first actual Midscene action collects a change baseline',async()=>{
  const {startNative}=require('../scripts/interactive_native.cjs');
  const calls=[],baselineHandle={};
  const actor={async baseline(spec){
    assert.equal(spec.action_receipt_ref,null);
    assert.equal(spec.object_id,'row-2');
    calls.push('before');
    return baselineHandle;
  },async verify(spec,before){
    assert.equal(before,baselineHandle);
    assert.equal(spec.object_id,'row-2');
    assert.equal(spec.action_receipt_ref,'receipt');
    calls.push('after');
    return {verification_actor:'midscene',results:[{result_id:'qty',expected:2,actual:2,status:'passed'}]};
  }};
  const input={actor,step:{intent:'Increase',operation:'aiTap',checks:['qty'],
      result_checks:[{id:'qty',expected:2,area:'cart',target:'count'}]},
    row:{step_id:'q',case_id:'c',branch_id:'main',actions:[{dispatched:false,disposition:'skipped'}]},
    attempt_ref:'1',subject:()=>'row-2',checkPermission:()=>true,chrome:false};
  assert.equal(await startNative(input),undefined);
  input.step.result_checks[0].require_change=true;
  assert.equal(await startNative({...input,chrome:true}),undefined);
  await assert.rejects(startNative({...input,checkPermission:()=>{throw Error('revoked');}}),/revoked/);
  const baseline=await startNative(input);
  input.row.actions.push({dispatched:true,evidence:{receipt:{ref:'receipt'}}});
  assert.equal(await startNative(input),undefined);
  await readNative({...input,baseline});
  assert.deepEqual(calls,['before','after']);
});


test('a fully skipped approved selection reads a fresh Chrome snapshot without reusing a prior receipt',async t=>{
  const {createInteractiveActor}=require('../../explore-chrome/scripts/interactive.cjs');
  const fs=require('node:fs'),path=require('node:path');
  const project=fs.mkdtempSync(path.join(require('node:os').tmpdir(),'conditional-'));
  t.after(()=>fs.rmSync(project,{recursive:true,force:true}));
  const state={url:'https://example.invalid/list',timeOrigin:9};
  const calls=[];
  const actor=createInteractiveActor({pageId:2,runId:'r',output:project,project,
    tools:['click','take_snapshot','evaluate_script'],host:{source:'chrome-devtools-mcp',version:'fixture'},
    page:{evaluate:async()=>({...state}),isClosed:()=>false},beforeVerify:async()=>true,
    beforeDispatch:async()=>true,chooseTarget:async()=>({uid:'1_2',basis:'Only filter button'}),
    reviewSnapshot:async({snapshot,step})=>({snapshot:snapshot.ref,pageId:2,step,id:'selected',
      uids:['1_2'],basis:'Current setting',observed:'Filter',verdict:'confirmed'}),
    async call(name,args){
      calls.push(name);
      const ref='event-'+calls.length;
      if(name==='evaluate_script')return {ref,text:JSON.stringify({...state,...(args.args&&{clear:true})})};
      if(name==='take_snapshot')return {ref,text:'uid=1_2 button "Filter"'};
      return {ref,outcome:'dispatched',pageId:2,uid:'1_2'};
    }});
  await actor.ready();
  const result_checks=[{id:'selected',target:'Filter',area:'Form',expected:'Filter',source:'codex-snapshot',wait:'direct'}];
  const prior=await actor.act({id:'filter',kind:'click',step_id:'before',intent:'Filter'});
  const previous=await actor.verify({step_id:'before',case_id:'C',branch_id:'main',attempt_id:'a',
    action_receipt_ref:prior.receipt.ref,operation:'click',result_checks});
  const actions=['a','b'].map(id=>({id,kind:'click',optional:true,intent:'Select if needed'}));
  const step={step_id:'A08',intent:'Review selected',operation:'query',observe_if_skipped:true,
    checks:['selected'],actions,result_checks};
  const source={step_id:'A08',operation:'query',action:step.intent,observe_if_skipped:true,result_checks};
  const row={case_id:'C',branch_id:'main',step_id:'A08',checks:[],write:null,
    actions:actions.map(a=>({...a,step_id:'A08',evidence:null,dispatched:false,disposition:'skipped',reason:'already selected'}))};
  const input={actor,step,source,row,subject:()=>null,attempt_ref:'a',chrome:true,checkPermission(){}};
  const checks=await readNative(input);
  assert.equal(checks[0].passed,true);
  assert.equal(row.native_readback.action_receipt_ref,null);
  assert.notEqual(row.native_readback.native_trace.execution_ref,previous.native_trace.execution_ref);
  assert.equal(calls.filter(x=>x==='click').length,1);
  const count=calls.length;
  for(const fault of ['source','mandatory','probe','write','partial','change','stale']){
    const bad=structuredClone({step,source,row});
    if(fault==='source')delete bad.source.observe_if_skipped;
    if(fault==='mandatory')delete bad.step.actions[1].optional;
    if(fault==='probe')bad.step.negative_probe='a';
    if(fault==='write')bad.step.actions[0].write='save';
    if(fault==='partial')bad.row.actions.pop();
    if(fault==='change')bad.step.result_checks[0].require_change=true;
    if(fault==='stale')bad.row.actions[0].evidence=prior;
    await assert.rejects(readNative({...input,...bad}),/E_INTERACTIVE_NATIVE|E_CHROME_INTERACTIVE_ASSERTION/);
  }
  assert.equal(calls.length,count);
  await actor.close();
});
