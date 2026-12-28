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
    __dirname],{input:JSON.stringify(h),encoding:'utf8',timeout:h.scope?.chrome_continuation?.retry_after?240000:120000,windowsHide:true});
  check(child.status===0);
  return JSON.parse(child.stdout);
}

function resume(h,host,page,poc,readChecks,validate,binding,prior){
  const {subject,object_id,identity,record}=prior;
  const [next]=h.scope.writes;
  check(next ? h.scope.write_targets[next] : prior.pending && !Object.keys(h.scope.write_targets).length);
  const rename=next && h.scope.write_targets[next].rename;
  const initialTitle=prior.edited||subject, settled=!!prior.edited && !prior.pending;
  const renamed=rename?subject.replace(rename.from,()=>rename.to):initialTitle;
  check(poc && typeof host.continuationFields==='function' && record.title===(settled?initialTitle:subject));
  const selected=[];
  let changed=settled,opening,arrival,formUrl;
  function checkBefore(row,step){
    const deleting=step.permission.effect==='delete';
    check(row.object_ref===subject && changed===deleting &&
      equal(selected,settled?['list']:deleting?['list','form','list']:['list','form']));
    if (!deleting) check(formUrl===page.url() && trusted(page.url()));
  }
  function trusted(value){
    check(text(value));
    const url=new URL(value,page.url());
    check(url.origin===new URL(prior.scope.entry).origin && ['https:','http:'].includes(url.protocol) &&
      !url.username && !url.password);
    const ids=url.searchParams.getAll('id');
    const split=url.hash.indexOf('?');
    if (split>=0) ids.push(...new URLSearchParams(url.hash.slice(split+1)).getAll('id'));
    check(ids.length===1 && ids[0]===object_id);
    return url.href;
  }
  // The reviewed host locates one row. Re-open its fields and the actual
  // chosen MCP node after any wait, before the click leaves this page.
  async function editNavigation(action,original,snapshot,uid){
    if (!opening || changed || selected.length!==1) return;
    check(!action.write && action.kind==='click' && page.url()===original.url);
    const {snapshotNode}=require('../../explore-chrome/scripts/snapshot_node.cjs');
    const nodes=snapshot.text.split('\n').map(snapshotNode).filter(Boolean);
    const stack=[],matches=[];
    for(const node of nodes){
      while(stack.length && stack.at(-1).depth>=node.depth) stack.pop();
      if(node.role==='row') node.cells=[];
      stack.push(node);
      const row=stack.findLast(n=>n.role==='row');
      if(row && ['cell','gridcell','rowheader','text','StaticText'].includes(node.role)) row.cells.push(node.name);
      if(node.uid===uid){
        const target=/\surl=("(?:[^"\\]|\\.)*")/.exec(node.line.replace(/^uid=\S+ \S+ "(?:[^"\\]|\\.)*"/,''));
        check(row && node.role==='link' && target && trusted(JSON.parse(target[1]))===opening.href);
        matches.push(row);
      }
    }
    check(matches.length===1 && matches[0].cells.includes(initialTitle) && matches[0].cells.includes(identity));
    await validate();
    check(await inspect(opening.fields,false,initialTitle,{fields:{}})===opening.href);
    await validate();
    const route=href=>{
      const url=new URL(href);
      return url.hash.startsWith('#/')?url.hash.slice(1).split('?')[0]:url.pathname;
    };
    return actual=>{
      check(page.url()===actual.url && route(trusted(actual.url))===route(opening.href));
      arrival={url:actual.url,step_id:action.step_id,action:action.id,snapshot_ref:snapshot.ref,uid};
    };
  }
  async function inspect(fields,form,title,proof){
    const area=fields.area;
    check(area?.page()===page && await area.count()===1 && await area.isVisible());
    const within=async loc=>check(loc?.page()===page && await area.locator('*').and(loc).count()===1);
    const required={object:title,account:prior.account,...(!form && {identity})};
    for(const [key,expected] of Object.entries(required)){
      const field=fields[key];
      check(text(field?.source) && field.expected===expected && ['value','text'].includes(field.kind));
      if(key!=='account') await within(field.locator);
      const [result]=await readChecks(page,[{...field,id:key,label:key,private:false}]);
      check(result.passed);
      proof.fields[key]={...result,source:field.source};
    }
    const link=fields.object_id;
    check(text(link?.source) && link.expected===object_id);
    if(form) return trusted(page.url());
    const loc=link.locator;
    check(link.kind==='attribute' && link.attribute==='href' && loc?.page()===page &&
      await loc.count()===1 && await loc.isVisible());
    await within(loc);
    return trusted(await loc.getAttribute('href',{timeout:3000}));
  }
  async function observe(row,step){
    if (step.credential_entry || step.actions.some(a=>a.write)) return;
    const expected=prior.pending?.source.write.pending_readback.expected;
    const fields=await host.continuationFields({step_id:row.step_id});
    if (expected && !changed) {
      const role=row.step_id===expected.query_steps[0]?'list':row.step_id===expected.form_step?'form':null;
      check(role ? !!fields && (role==='form')===['page-hash','page-url'].includes(fields.object_id?.kind) : !fields);
    }
    if (!fields) return;
    await validate();
    const form=['page-hash','page-url'].includes(fields.object_id?.kind);
    const kind=form?'form':'list', title=changed?renamed:initialTitle;
    check(row.object_ref===subject && (form ? !changed && selected.length===1 :
      selected.length===(changed && !settled?2:0)) && row.actions.some(a=>a.dispatched));
    const proof={kind,object_id,at:new Date().toISOString(),fields:{}};
    const href=await inspect(fields,form,title,proof);
    if(form){
      const last=row.actions.at(-1);
      check(arrival && arrival.url===href && row.step_id===arrival.step_id && last.dispatched &&
        last.id===arrival.action && last.evidence?.uid===arrival.uid && last.evidence.snapshot_ref===arrival.snapshot_ref);
      proof.entry={action:arrival.action,uid:arrival.uid,snapshot_ref:arrival.snapshot_ref};
      formUrl=href;
    } else if (!changed) opening={href,fields};
    await validate();
    await poc.clean(proof);
    selected.push(kind);
    row.continuation_check=proof;
  }
  return {prior,observe,checkBefore,editNavigation,edited(){changed=true;},
    seed:{id:object_id,record,sequence:0,scope:{run_id:h.run_id,stage:h.stage,request_sha256:h.request_sha256,
      plan_sha256:h.plan_sha256,binding,object_ref:subject}}};
}
module.exports={verified,resume};
