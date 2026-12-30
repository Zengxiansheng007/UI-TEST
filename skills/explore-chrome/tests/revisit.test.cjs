'use strict';
const test=require('node:test'),assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),os=require('node:os');
const {execFileSync}=require('node:child_process');
const {synthetic}=require('./page_sample.cjs');
const {collect}=require('../scripts/onsite.cjs');
const {savePage}=require('../scripts/page_evidence.cjs');
const url='https://sample.invalid/detail';
const python=process.env.PYTHON || 'python';

for(const stage of ['midscene','explore-chrome']) test(stage+' executor supplements one registered observation',async t=>{
  const {revisitStable}=stage==='midscene'?require('../../explore/scripts/exploration_stage.cjs'):require('../scripts/chrome_step.cjs');
  const root=fs.mkdtempSync(path.join(os.tmpdir(),'revisit-'));
  t.after(()=>fs.rmSync(root,{recursive:true,force:true}));
  const output=path.join(root,'r');
  fs.mkdirSync(output);
  const owner={stage,run_id:'r',case_id:'c',branch_id:'b',attempt_ref:'a',step_id:'read'};
  const images=[],fields={object:'A1',version:'v3',result:'ready'};
  const image={...owner,point:'query',moment_ref:'query',object_ref:'A1',full_page:true,support:'direct'};
  const rule={permission_ref:'read-detail',...Object.fromEntries(Object.entries(fields).map(([k,text])=>[k,{selector:'#'+k,text}]))};
  const page={url:()=>url,frames:()=>[],evaluate:async()=>({origin:3,width:400,height:600}),
    screenshot:async()=>Buffer.alloc(0)};
  await collect({image,images,rule,url,readFields:()=>fields,take:i=>savePage(page,output,i)});
  assert.equal(image.onsite.decision,'revisit');
  const source=path.join(output,'observations.json');
  const step={step_id:'read',status:'passed',action:'read',images,monitoring:{source:'standard',kind:'read',feedback:{status:'clear',events:0,reason:''},technical:{status:'clear',events:0,reason:''}}};
  const batch={stage,run_id:'r',cases:[{run_id:'r',case_id:'c',branch_id:'b',attempt_ref:'a',status:'observed',steps:[step]}]};
  const original=JSON.stringify(batch);
  fs.writeFileSync(source,original);
  // Controlled projection fixture, with the same seal as the publication adapter.
  const stamp=path.join(output,stage==='midscene'?'.midscene-projection.sha256':'.chrome-projection.sha256');
  fs.writeFileSync(stamp,execFileSync(python,['-X','utf8','-c','import sys,json,hashlib;print(hashlib.sha256(json.dumps(json.load(sys.stdin),sort_keys=True).encode()).hexdigest(),end="")'],{input:original,encoding:'utf8'}).trim());
  let opens=0;
  page.evaluate=async(_,selectors)=>selectors?{...fields}:{origin:7,width:400,height:600};
  page.screenshot=async()=>synthetic(400,600);
  const grant={...owner,request_id:image.request_id,permission_ref:rule.permission_ref,url,role:'executor'};
  const options={output,grant,python,repair:'restored full page output',
    openReadOnly:async()=>{opens++;return page},
    reviewPage:({image})=>({...image,readable:true,context:'A1 v3 ready'})};
  for(const [key,value] of Object.entries({...owner,request_id:'neighbor',permission_ref:'other',role:'reviewer',url:'https://sample.invalid/write'})){
    await assert.rejects(()=>revisitStable({...options,grant:{...grant,[key]:value+'x'}}));
  }
  assert.equal(opens,0);
  for(const key of ['object','version','result']){
    const before=fields[key];
    fields[key]=key==='result'?'changed':'';
    await assert.rejects(()=>revisitStable(options));
    fields[key]=before;
  }
  const result=await revisitStable(options);
  assert.equal(result.revisit_of,image.request_id);
  assert.equal(result.revisit.result,'ready');
  assert.equal(result.revisit.version,'v3');
  assert.ok(result.captured_at>=image.onsite.at);
  assert.equal(fs.readFileSync(source,'utf8'),original);
  await assert.rejects(()=>revisitStable(options));
  assert.equal(opens,4);
  if (stage==='midscene') {
    const launcher=path.resolve(__dirname,'../../ui-test/scripts/ui_test_suite.py');
    const destination=path.join(root,'rebuilt');
    const read=`import runpy,sys
suite=runpy.run_path(sys.argv[1])["activate"]()
from ui_test_core.suite import selected_suite
from pathlib import Path
owner=selected_suite(suite).load_package("execution-report")
delivery=owner.rebuild(sys.argv[2],None,sys.argv[3])
assert "只读补拍" in Path(delivery["report_html"]).read_text("utf8")`;
    execFileSync(python,['-B','-X','utf8','-c',read,launcher,source,destination],{windowsHide:true});
    assert.equal(JSON.parse(fs.readFileSync(path.join(destination,'execution-summary.json'))).page_quality.missing_cases,0);
  }
});

test('a vanished receipt, a required original or an unknown version has no revisit grant',async()=>{
  const field=(selector,text)=>({selector,text});
  const base={permission_ref:'scope',object:field('#id','A'),version:field('#rev','v1'),result:field('#state','ready')};
  for (const [point,rule] of [['receipt',base],['pre_submit',base],['query',{...base,transient:true}],
      ['final',{...base,original_moment:true}],['query',{...base,version:field('#rev','')}]]){
    const image={point,object_ref:'A',full_page:true};
    await collect({image,images:[],rule,url,protect:true,
      readFields:()=>({object:'A',version:'v1',result:'ready'}),
      take:i=>Object.assign(i,{document_time_origin:3,missing_reason:'missing'})});
    assert.equal(image.onsite.decision,'pause');
    assert.equal(image.onsite.proof,undefined);
  }
});
