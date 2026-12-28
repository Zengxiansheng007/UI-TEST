'use strict';
// Only the selected suite can derive the prerequisite. Never import a host receipt.
const {spawnSync}=require('node:child_process');
const {isDeepStrictEqual:equal}=require('node:util');
const check=value=>{if(!value) throw Error('E_INTERACTIVE_CHROME_CONTINUATION');};
const text=value=>typeof value==='string'&&value.trim();

function verified(h){
  check(h.stage==='explore-chrome' && !h.attempt && !h.model_decision);
  const child=spawnSync(process.env.UI_TEST_PYTHON||'python',['-I','-B','-X','utf8','-c',
    'import json,sys; sys.path.insert(0,sys.argv[1]); from ui_test_core.chrome_continuation import runtime; print(json.dumps(runtime(json.load(sys.stdin))))',
    __dirname],{input:JSON.stringify(h),encoding:'utf8',timeout:30000,windowsHide:true});
  check(child.status===0);
  return JSON.parse(child.stdout);
}

function resume(h,host,page,poc,readChecks,validate,binding,prior){
  const {subject,object_id,identity,record}=prior;
  const edit=h.scope.write_targets[h.scope.writes[0]];
  const renamed=edit.rename?subject.replace(edit.rename.from,()=>edit.rename.to):subject;
  check(poc && typeof host.continuationFields==='function' && record.title===subject);
  const selected=[];
  let changed=false;
  function checkBefore(row,step){
    const deleting=step.permission.effect==='delete';
    check(row.object_ref===subject && changed===deleting &&
      equal(selected,deleting?['list','form','list']:['list','form']));
    if (!deleting) check(readId(page.url())===object_id);
  }
  function readId(url){
    check(text(url));
    const {hash,origin}=new URL(url,page.url());
    check(origin===new URL(prior.scope.entry).origin);
    const ids=new URLSearchParams(hash.slice(hash.indexOf('?')+1)).getAll('id');
    check(hash.includes('?') && ids.length===1 && text(ids[0]));
    return ids[0];
  }
  async function observe(row,step){
    if (step.credential_entry || step.actions.some(a=>a.write)) return;
    const fields=await host.continuationFields({step_id:row.step_id});
    if (!fields) return;
    await validate();
    const form=fields.object_id?.kind==='page-hash';
    const kind=form?'form':'list', title=changed?renamed:subject;
    check(row.object_ref===subject && (form ? !changed && selected.length===1 :
      selected.length===(changed?2:0)) && row.actions.some(a=>a.dispatched));
    const proof={kind,object_id,at:new Date().toISOString(),fields:{}};
    for(const [key,expected] of Object.entries(form?{object:title}:{object:title,identity})){
      const field=fields[key];
      check(text(field?.source) && field.expected===expected && ['value','text'].includes(field.kind));
      const [result]=await readChecks(page,[{...field,id:key,label:key,private:false}]);
      check(result.passed);
      proof.fields[key]={...result,source:field.source};
    }
    const link=fields.object_id;
    check(text(link.source) && link.expected===object_id);
    if (form) check(readId(page.url())===object_id);
    else {
      const loc=link.locator;
      check(link.kind==='attribute' && link.attribute==='href' && loc?.page()===page &&
        await loc.count()===1 && await loc.isVisible() &&
        readId(await loc.getAttribute('href',{timeout:3000}))===object_id && loc.page()===page);
    }
    await validate();
    await poc.clean(proof);
    selected.push(kind);
    row.continuation_check=proof;
  }
  return {prior,observe,checkBefore,edited(){changed=true;},
    seed:{id:object_id,record,sequence:0,scope:{run_id:h.run_id,stage:h.stage,request_sha256:h.request_sha256,
      plan_sha256:h.plan_sha256,binding,object_ref:subject}}};
}
module.exports={verified,resume};
