'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'),os=require('node:os'),path=require('node:path');
const {assertions}=require('../scripts/semantic.cjs');
const project=fs.mkdtempSync(path.join(os.tmpdir(),'codex-native-'));
const trial=async(verdict,overrides={},rule={})=>assertions({
  project,output:project,identity:{run_id:'sample',case_id:'one',attempt_id:'first',branch_id:'main'},
  step:{step_id:'verify',operation:'click',result_checks:[{id:'state',area:'Current detail',
    target:'Name after save',source:'codex-snapshot',expected:'Example',...rule}]},
  after:{ref:'current',text:'uid=1_2 textbox "Name" value="Example A"'},
  before:{ref:'prev',text:'uid=1_1 textbox "Name" value="Old"'},
  binding:{pageId:3},actionRef:'click-ref',host:{source:'chrome-devtools-mcp',version:'sample'},
  reviewSnapshot:async ({snapshot})=>({snapshot:snapshot.ref,pageId:3,step:'verify',id:'state',uids:['1_2'],
    basis:'explicit detail',observed:'Example A',verdict,...overrides})
});
test('approved snapshot review retains real excerpts for mismatch, pass and missing observation',async()=>{
  const [failure]= (await trial('mismatch')).results;
  assert.equal(failure.status,'mismatch');
  assert.equal(failure.actual,'Example A');
  assert.ok(failure.assertion.excerpt[0].includes('Example A'));
  const [ok]=(await trial('confirmed',{}, {compare:'contains'})).results;
  assert.equal(ok.status,'passed');
  assert.equal(ok.assertion.basis,'explicit detail');
  const [gap]=(await trial('insufficient',{uids:[]})).results;
  assert.equal(gap.status,'unreadable');
});
test('host cannot swap snapshots, invent values, choose foreign candidates or override comparison',async()=>{
  for(const item of [{snapshot:'prev'},{pageId:1},{id:'x'},{uids:['2_3']},{observed:'Example'},{verdict:'confirmed'}])
    await assert.rejects(trial('mismatch',item));
});

test('snapshot review cannot certify a Midscene read_hint', async()=>{
  await assert.rejects(trial('confirmed',{}, {compare:'contains',read_hint:'Only the selected item.'}),/read_hint/);
});
