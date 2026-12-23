'use strict';
// A displayed publication time alone never identifies a record. Bind the entire
// row to a verified, ordered create/edit history and a fresh native lookup.
const {isDeepStrictEqual:equal}=require('node:util');
const text=v=>typeof v==='string'&&!!v.trim();
const signature=({title,type,source,published,region})=>({title,type,source,published,region});
const context=({run_id,request_sha256,plan_sha256,binding,stage,object_ref})=>
  ({run_id,request_sha256,plan_sha256,binding,stage,object_ref});
function track(previous,row,target,id,title,facts){
  const scope=context(row);
  if(![id,title,scope.run_id,scope.request_sha256,scope.plan_sha256,scope.object_ref].every(text)||
      !scope.binding || !['midscene','explore-chrome'].includes(scope.stage) || !Number.isSafeInteger(row.sequence))return null;
  const matches=facts.queries.filter(q=>q.title===title);
  if(!matches.length||!matches.every(q=>equal(q.ids,[id])&&q.rows.length===1))return null;
  const record=signature(matches[0].rows[0]);
  if(!Object.values(record).every(text)||record.title!==title||
     !matches.every(q=>equal(signature(q.rows[0]),record)))return null;
  if(target.effect==='create'){
    if(previous || title!==scope.object_ref)return null;
  }else{
    if(target.effect!=='edit'||!previous||previous.id!==id||previous.sequence>=row.sequence||
       !equal(previous.scope,scope)||!equal({...previous.record,title},record))return null;
    const change=target.rename;
    if(change&&(!text(change.from)||!text(change.to)||previous.record.title.split(change.from).length!==2))return null;
    if(title!==(change?previous.record.title.replace(change.from,()=>change.to):previous.record.title))return null;
  }
  return structuredClone({id,scope,record,sequence:row.sequence});
}

function linked(prior,current,query,proof,id){
  const chrome=current.stage==='explore-chrome',actor=chrome?'codex':'midscene';
  const operation=chrome?'chrome-devtools-mcp':'midscene';
  if(!prior||!query||!proof||prior.id!==id||
     !equal(prior.scope,context(current))||!equal(prior.scope,context(query))||
     !Number.isSafeInteger(current.sequence)||!Number.isSafeInteger(query.sequence)||
     !(prior.sequence<query.sequence&&query.sequence<current.sequence)||
     query.stop||query.write||!text(proof.step_id)||proof.step_id!==query.step_id||
     query.native_readback?.verification_actor!==actor||!text(proof.operation_ref)||
     !query.actions.some(a=>a.dispatched&&a.evidence?.actor===operation&&a.evidence.receipt?.ref===proof.operation_ref)||
     !query.checks.some(c=>c.phase==='after'&&c.actor===actor&&c.passed&&
       c.actual===prior.record.title&&(chrome?c.kind==='native':c.expected===prior.record.title)))return false;
  return true;
}
function selected(prior,current,query,fields,id){
  const proof=fields.identity?.selection;
  if(!linked(prior,current,query,proof,id)||proof.run_id!==current.run_id||
     fields.object?.actual!==prior.record.title||!text(fields.identity.actual)||
     fields.identity.actual.replace(/\s+/g,' ')!==prior.record.published||
     proof.complete!==true||!Array.isArray(proof.ids)||!Array.isArray(proof.rows)||
     !proof.ids.every(text)||proof.ids.length!==proof.rows.length||new Set(proof.ids).size!==proof.ids.length)return false;
  const hits=proof.rows.map((r,i)=>equal(r,prior.record)?i:-1).filter(i=>i>=0);
  return hits.length===1&&proof.ids[hits[0]]===id;
}
module.exports={track,selected,linked};
