'use strict';
// Offline guard boundary. No browser action or model call is possible here.
const fs=require('node:fs'),path=require('node:path'),os=require('node:os');
const test=require('node:test'),assert=require('node:assert/strict');
const {claimWrite}=require('../scripts/interactive.cjs');

test('same task and original object cannot repeat after a title, entry, approval or executor change',t=>{
  const project=fs.mkdtempSync(path.join(os.tmpdir(),'t57-'));
  t.after(()=>fs.rmSync(project,{recursive:true,force:true}));
  const scope={environment:'test',approval_ref:'one',writes:['save'],task_id:'same',
    write_targets:{save:{object:'generated.A',effect:'create'}}};
  const action={id:'one',step_id:'A',write:'save'};
  const proof={action:'one',step_id:'A',verified:true,phase:'before',remaining:['save'],write:'save'};
  for(const [run_id,stage,title] of [['one','explore-chrome','Old'],['two','midscene','New']]){
    const output=path.join(project,run_id);
    fs.mkdirSync(output);
    const run=()=>claimWrite({stage,project,output,run_id,scope:{...scope,approval_ref:run_id},
      task_binding:{task_id:'same'}},action,title,proof);
    if(run_id==='one') run();
    else {
      assert.throws(run,/EFFECT_SPENT/);
      assert.deepEqual(fs.readdirSync(output),[]);
    }
  }
});
