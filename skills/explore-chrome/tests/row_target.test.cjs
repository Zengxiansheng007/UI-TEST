'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const {runChromeStep} = require('../scripts/chrome_step.cjs');

const unique = {strategy:'unique',role:'button',name:'Remove'};
const step = {step_id:'remove',action:'click',target:unique,verify:{visible:{selector:'output',text:'Removed'}}};

async function observe(target, views, snapshots, outcome={ref:'clicked'}, verify=step.verify) {
  const calls = [];
  const bound = {
    binding:{pageId:31},
    async assertCurrent(){},
    async actionCandidates(){
      return views.length > 1 ? views.shift() : views[0];
    },
    async begin(){return {cancel(){},finish(){return {status:'passed'};}};},
  };
  const call = async (tool,args) => {
    calls.push({tool,args});
    if (tool === 'take_snapshot') return {ref:'snap-'+calls.length,text:snapshots.shift()};
    if (tool === 'click') return outcome;
    throw Error('unexpected tool');
  };
  const row = await runChromeStep({bound,step:{...step,target,verify},call,tools:['click','take_snapshot']});
  return {row,clicks:calls.filter(c=>c.tool==='click').map(c=>c.args),calls};
}

test('an unlabelled object with exactly one visible action needs no technical selector',async()=>{
  const view = {candidates:[{name:'Remove',hit:true}]};
  const {row,clicks} = await observe(unique,[view],['uid=4_5 button "Remove"']);
  assert.deepEqual(clicks,[{pageId:31,uid:'4_5'}]);
  assert.equal(row.status,'passed');
  assert.equal(row.target_evidence.attempts.length,1);
});

const rowTarget = {strategy:'row',name:'Send',role:'button',source:'New record',scope:'Ready',
  fields:[{column:'Code',optional:true},{column:'Full name'},{column:'Status',expected:'Ready'}]};
const source = ['Q-2','Report B','Ready'];
const first = ['Q-1','Report A','Ready'];
function table(rows=[first,source]) {
  return {source,scope:'Ready',rows,candidates:rows.map((values,index)=>({
    name:'Send',owner:index,association:'aria-labelledby+data-row-key',hit:true,
    ownerName:values.join(' ')}))};
}
function snap(rows=[first,source],prefix=1) {
  return rows.map((values,index)=> 'uid='+prefix+'_'+index+'r row "'+values.join(' ')+'"\n  uid='+prefix+'_'+index+' button "Send"').join('\n');
}
test('same-name fixed column actions use a single verified full identity after a reorder',async()=>{
  const reversed = [source,first];
  const {row,clicks} = await observe(rowTarget,[table(),table(reversed),table(reversed)],[snap(),snap(reversed,2)]);
  assert.deepEqual(clicks,[{pageId:31,uid:'2_0'}]);
  assert.equal(row.status,'passed');
  assert.deepEqual(row.locator.identity,source);
  assert.equal(row.target_evidence.attempts.length,2);
  assert.match(row.target_evidence.attempts[0].reason,/变化/);
});


test('unrelated, overlapping, covered and indistinguishable actions stay unclicked',async()=>{
  for (const edit of [
    v=>{v.candidates[1].hit=false;},
    v=>{delete v.candidates[1].owner;},
    v=>{v.rows=[source,source];},
    v=>{v.rows=[first,['Q-2','Report A','Ready']];},
    v=>{v.source=['Q-2','Report B','Draft'];},
    v=>{v.rows=[['—','Report B','Ready'],['—','Report B','Ready']];},
    v=>{v.candidates.push(v.candidates[1]);},
    v=>{v.candidates[1].ownerName='Unrelated';},
  ]){
    const view=table();
    edit(view);
    const {row,clicks}=await observe(rowTarget,[view],[snap(),snap()]);
    assert.equal(row.status,'blocked');
    assert.equal(clicks.length,0);
    assert.ok(row.image_missing_reason);
    assert.ok(row.target_evidence.attempts.length);
  }
  const {row,clicks}=await observe(unique,[{candidates:[{name:'Remove',hit:true},{name:'Remove',hit:true}]}],
    ['uid=1_1 button "Remove"\nuid=1_2 button "Remove"']);
  assert.equal(clicks.length,0);
  assert.equal(row.target_evidence.attempts[0].candidates.length,2);
});

test('number omitted for the entire list permits exact name, status and area only',async()=>{
  const rows = [['—','Report A','Ready'],['—','Report B','Ready']];
  const {row,clicks}=await observe(rowTarget,[table(rows)],[snap(rows)]);
  assert.deepEqual(clicks,[{pageId:31,uid:'1_1'}]);
  assert.deepEqual(row.locator.actual,rows[1]);
  assert.match(row.target_evidence.attempts[0].basis,/Full name/);
});

test('the original record remains pinned and no uncertain dispatch is repeated',async()=>{
  const other = {...table(),source:first};
  const drift = await observe(rowTarget,[table(),other,other],[snap(),snap()]);
  assert.equal(drift.row.status,'blocked');
  assert.equal(drift.clicks.length,0);
  const uncertain = await observe(rowTarget,[table()],[snap()],{error:true});
  assert.equal(uncertain.row.status,'unknown');
  assert.deepEqual(uncertain.clicks,[{pageId:31,uid:'1_1'}]);
});

test('when the document keeps changing old UIDs are discarded',async()=>{
  const views = [0,1,2,3].map(scroll=>({...table(),viewport:[800,600,0,scroll]}));
  const {row,clicks}=await observe(rowTarget,views,[snap(),snap()]);
  assert.equal(row.status,'blocked');
  assert.deepEqual(clicks,[]);
  assert.equal(row.target_evidence.attempts.length,2);
});

test('write expectation for a different row stops before the click',async()=>{
  const verify={write:{level:'accepted',allow_receipt_only:true},response:{
    origin:'http://127.0.0.1:8442',pathname:'/accept',method:'POST',
    object:{source:'json',key:'id',value:'Q-1'},business:{key:'accepted',value:true}}};
  const {row,clicks}=await observe(rowTarget,[table()],[snap()],undefined,verify);
  assert.deepEqual(clicks,[]);
  assert.equal(row.dispatch_count,0);
  assert.equal(row.status,'blocked');
});

test('verbose MCP rows keep complete cell identity through reorder and refuse ambiguity',async()=>{
  function complete(rows) {
    const view=table(rows);
    for(const action of view.candidates){
      action.association='same-row';
      action.ownerName+=' Send';
    }
    return view;
  }
  function verbose(rows,prefix) {
    return 'uid=1 region "Ready"\n  uid=2 table\n'+rows.map((values,i)=>{
      const id=prefix+'_'+i;
      return '    uid='+id+'r row\n'+[...values,'Send'].map((v,j)=>
        '      uid='+id+'c'+j+' cell "'+v+'"').join('\n')+
        '\n        uid='+id+' button "Send"';
    }).join('\n');
  }
  const before=[first,source],after=[source,first];
  const text=verbose(after,2);
  const pass=await observe(rowTarget,[complete(before),complete(after),complete(after)],[verbose(before,1),text]);
  assert.deepEqual(pass.clicks,[{pageId:31,uid:'2_0'}]);
  assert.match(pass.row.locator.snapshot_excerpt,/cell "Q-2"/);
  for(const invalid of [text.replace('"Ready"','"Other"'),text.replace('cell "Q-2"','cell "Q-3"'),
      text.replace('cell "Report B"','cell "Report A"'),text.replace('        uid=2_0 button','    uid=2_0 button'),
      text.replace('cell "Send"','cell "Other"'),verbose([source,source],3),
      text.replace('button "Send"','button "Send"\n        uid=4 button "Send"')]){
    const blocked=await observe(rowTarget,[complete(after)],[invalid,invalid]);
    assert.deepEqual(blocked.clicks,[]);
    assert.equal(blocked.row.status,'blocked');
  }
});
