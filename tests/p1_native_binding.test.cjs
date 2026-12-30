'use strict';
const test=require('node:test'),assert=require('node:assert/strict');
const {sourceCase}=require('../skills/explore/scripts/p1_facts.cjs');
test('the selected native read can be reopened byte-for-field from the standalone attempt',()=>{
  const step={step_id:'site',operation:'read',action:'Inspect initial result',target:'Site',expected_result:'Pending',
    result_checks:[{id:'site',area:'Result',target:'Site',expected:'Pending'}]};
  const original=sourceCase({id:'P1'},[step]);
  assert.deepStrictEqual(original,JSON.parse(JSON.stringify(original)));
  assert.deepStrictEqual(original.steps,[step]);
});

// These classification fixtures supply the selected reader's verdict in memory.
// The Python integration cases exercise the actual reader, files and CLI.
for(const route of ['explore','explore-chrome']){
  const {classify}=require('../skills/'+route+'/scripts/p1_facts.cjs');
  const action='Approve summary',condition='https://example.invalid/summary',business_object='Summary';
  const operation='click',expected_result='Approved',step_id='s',object_id='A-1';
  const target={strategy:'semantic',role:'button',name:business_object};
  const result_checks=[{id:'Status',expected:'Approved',write_level:'effective'}];
  const prior={step_id,action,operation,condition,business_object,expected_result,object_id,result_checks};
  const original={...prior,action:'click',intent:action,target,write_guard:{object:{text:object_id}}};
  const draft={...prior,step_id:'next',source_step_id:'s',...(route==='explore'?
    {operation:'aiTap',target:business_object}:{chrome:{action:'click',target,verify:{native:true}}})};
  const actual={...prior,action_actor:'chrome-devtools-mcp',action_tool:'click',dispatch_count:1,
    action_receipt_ref:'r',native_trace:{pageId:1,action_receipt_ref:'r'},status:'passed',
    write_result:{object_id,acceptance:'unknown'},results:[{result_id:'Status',status:'passed',actual:'Approved'}]};
  function check(overrides={},effective='passed',review={}){
    const row={run_id:'R',case_id:'C',branch_id:'B',attempt_ref:'A',browser_binding:{pageId:1,url:condition},
      original_requirements:{steps:[prior]},steps:[{...actual,...overrides}]};
    const context={row,plan:[original],route:'explore-chrome',review,plan_sha256:'a'.repeat(64),
      qualified:new Map([['s',{ids:['Status'],effective}]])};
    return classify(draft,{steps:[prior]},context);
  }
  test(route+' only the current counterevidence against the requested item prevents reuse',()=>{
    const finding={occurrence_id:'E2',status:'pending'};
    const item={findings:[finding]};
    const answer={selected:['E2'],decision:'confirm_fail',counterevidence:{required_id:'Status',observed_id:'diag'}};
    const classifyWith=(...history)=>check(item,'passed',{history});
    const entry=classifyWith(answer);
    assert.equal(entry.classification,'insufficient-evidence');
    assert.equal(entry.reason,'observed-mismatch');
    assert.equal(entry.unavailable,true);
    assert.equal(entry.prior_ref.scope.native.results[0].actual,'Approved');
    assert.equal(entry.prior_ref.scope.findings[0].history[0].counterevidence.observed_id,'diag');
    for (const next of [classifyWith({...answer,selected:['other']}),
      classifyWith({...answer,counterevidence:{required_id:'Other',observed_id:'diag'}}),
      classifyWith(answer,{selected:['E2'],decision:'reopen'})]) {
      assert.equal(next.classification,'reference');
      assert.equal(next.execution,'not-executed');
    }
  });
  test(route+' retains independent page effect while withholding interface acceptance',()=>{
    const entry=check();
    assert.equal(entry.classification,'reference');
    assert.equal(entry.p0_ref.scope.native.interface,'unknown');
    assert.equal(entry.execution,'not-executed');
    for(const item of [check({},'unknown'),check({},'mismatch'),check({write_state:'write_outcome_unknown'}),
      check({write_state:'unknown'}),check({write_result:{object_id,acceptance:'conflict'}}),
      check({interface_result:{status:'failed'}}),check({write_result:{object_id:'other',acceptance:'unknown'}})]) {
      assert.equal(item.classification,'insufficient-evidence');
      assert.equal(item.unavailable,true);
    }
  });
}

test('P1 replays the two recorded page extents without assuming a scrollbar or document identity',async t=>{
  const fs=require('node:fs'),path=require('node:path'),os=require('node:os');
  const {savePage,verifiedOriginal}=require('../skills/ui-test/scripts/observer/page_evidence.cjs');
  const {synthetic}=require('../skills/explore-chrome/tests/page_sample.cjs');
  const folder=fs.mkdtempSync(path.join(os.tmpdir(),'p1-extent-'));
  t.after(()=>fs.rmSync(folder,{recursive:true,force:true}));
  const before={origin:71,dpr:1,viewport:1600,viewportHeight:893,clientWidth:1600,width:1600,height:893};
  const after={...before,width:1585,clientWidth:1585,height:1050};
  async function capture(width,height,last=after){
    const sizes=[before,last];
    const page={frames:()=>[],evaluate:async()=>sizes.shift(),screenshot:async()=>synthetic(width,height)};
    const image=await savePage(page,folder,{full_page:true,point:'query'});
    return JSON.parse(fs.readFileSync(path.join(folder,'images',image.capture_id+'.json')));
  }
  const image=await capture(1585,1065);
  const verify=record=>verifiedOriginal(record.path,record);
  const saved=structuredClone(image);
  assert.equal(verify(image),true);
  assert.deepEqual(image,saved);
  for(const record of [
    {...image,document_time_origin:undefined},
    {...image,document_extent_after:{...after,origin:undefined}},
    {...image,document_extent:{...image.document_extent,clientWidth:undefined}},
    {...image,document_extent_after:{...after,origin:99}},
    {...image,document_extent:{...image.document_extent,origin:99}},
    await capture(1580,1065),await capture(1585,893),
  ]) assert.equal(verify(record),false);
  const wide=await capture(1600,1065);
  assert.equal(verify({...wide,document_extent_after:{...after,origin:99}}),false);
  const stable=await capture(1600,893,before);
  assert.equal(verify({...stable,document_time_origin:undefined}),true);
});
