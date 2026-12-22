'use strict';
// The selected suite owns the route. The previous attempt never chooses this round.
const fs=require('node:fs'), path=require('node:path');
const {createHash}=require('node:crypto');
const {spawnSync}=require('node:child_process');

async function runP1Round({executor,outputRoot,request,approvedSha256,runtime={}}) {
  const bytes=fs.readFileSync(request);
  if (createHash('sha256').update(bytes).digest('hex')!==approvedSha256)
    throw Error('P1 input differs from the reviewed request');
  const options=JSON.parse(bytes);
  const suite=path.dirname(__dirname);
  const python=runtime.python??process.env.UI_TEST_PYTHON??'python';
  const result=spawnSync(python,['-B','-X','utf8','-c',
    'import json,sys; from ui_test_core.routing import select_exploration; from ui_test_core.suite import selected_suite; print(selected_suite().skill_path(select_exploration(json.loads(sys.argv[1]))[0]))',
    JSON.stringify(executor??null)],{cwd:__dirname,windowsHide:true,encoding:'utf8',
      env:{...process.env,UI_TEST_SUITE:suite}});
  if(result.status!==0) throw Error(result.stderr||'P1 route unavailable');
  const entry=require(path.join(result.stdout.trim(),'scripts','p1_exploration.cjs'));
  if(executor==='chrome') return entry.prepare(outputRoot,request,approvedSha256,{suite,python});
  const {draft,p0,run_id,target_url,compare_only,review_only}=options;
  if(!target_url || draft.target_url && draft.target_url!==target_url) throw Error('P1 target URL mismatch');
  // Page, model, project permission and the user answer come from the host.
  // Draft files and prior review decisions cannot authorize a new action.
  return entry.runP1Exploration({...runtime,suite,python,consent:runtime.consent??null,
    outputRoot,runId:run_id,draft:{...draft,target_url},p0,compare_only,review_only});
}
module.exports={runP1Round};
