'use strict';
// A frozen project adapter resolves business references to expected display values
// and same-page locators. It cannot supply a precomputed result.
const {isDeepStrictEqual:equal}=require('node:util');
const {join}=require('node:path');
const text=v=>typeof v==='string' && !!v.trim();
const effectOf=id=>({insert:'create',update:'edit'})[id]??id;
const requireFact=(ok,reason='SCOPE')=>{if(!ok) throw Error('E_INTERACTIVE_EFFECT_'+reason);};

function verifyScope({decision,action,environment,url,step,target}) {
  const scope=decision?.scope;
  requireFact(decision?.allowed===true && decision.step_id===step.step_id && scope?.count===1 &&
    scope.environment===environment && environment==='test' && text(scope.object) && text(scope.account) &&
    (target ? scope.effect===target.effect && scope.object===target.object : scope.effect===effectOf(action.write)) &&
    new URL(scope.entry).origin===new URL(url).origin &&
    step.permission && Object.keys(scope).every(k=>step.permission[k]===scope[k]));
  return scope;
}

// Re-open the original before each write. Never treat a runner's copy of
// the resume fields as evidence, or turn a prior receipt into a new claim.
function verifiedResume(h,plan=h.attempt) {
  const {scope,attempt}=h;
  if (Object.hasOwn(scope,'resume_prefix'))
    requireFact(scope.resume_create && !scope.chrome_continuation && h.stage==='midscene','RESUME');
  if (Object.hasOwn(scope,'chrome_continuation')) return require('./chrome_continuation.cjs').verified(h);
  if (![scope,attempt?.scope].some(v=>v && ['resume_create','resume_second','resume_cancelled']
    .some(k=>Object.hasOwn(v,k)))) return;
  requireFact(h.stage==='midscene' && scope.poc && scope.environment==='test' &&
    plan?.serial_batch===true && !plan.linked_call &&
    (scope.writes.length || scope.resume_prefix?.at(-1)?.pending===true) && scope.write_targets &&
    attempt?.executor==='midscene' && attempt.mode==='interactive' && attempt.serial_batch===true &&
    !attempt.linked_call && attempt.run_id===h.run_id && attempt.task_id===h.model_decision?.task_id &&
    equal(attempt.scope,scope),'RESUME');
  const verified={};
  const original=require(join(h.child_skill,'scripts','attempt_binding.cjs'))
    .verifyResumeCreate(h.project,attempt,verified);
  requireFact(original && equal(original,scope.resume_create) &&
    [original.object,original.subject,original.identity,original.account].every(text) &&
    !scope.writes.includes(original.write) && !Object.values(scope.write_targets).some(
      t=>t.object===original.object && t.effect==='create'),'RESUME');
  requireFact(!!verified.pending===!!scope.resume_prefix?.some(row=>row.pending),'RESUME');
  if (scope.resume_prefix) {
    requireFact(text(verified.candidate) && text(h.task_binding?.candidate) &&
      (!scope.writes.length || verified.candidate===h.task_binding.candidate),'RESUME');
    return {...original,pending:verified.pending,sources:verified.sources};
  }
  return original;
}

function effectGuard({handoff,host,page,readChecks,poc,validate,plan}) {
  const {model_decision,scope:{environment,writes}}=handoff;
  const linked=!!plan.linked_call;
  const subjects=new Map(), serial=plan.serial_batch===true;
  const original=verifiedResume(handoff,plan);
  // The task ledger verified the entire scope, including the second receipt.
  if (original && handoff.stage==='explore-chrome') subjects.set(original.object,original);
  else if (original) {
    const {resume_second:second,write_targets:targets}=handoff.scope;
    const sources=[original,...(handoff.scope.resume_prefix??[]).filter(row=>row.effect==='create')];
    if (Object.hasOwn(handoff.scope,'resume_second')) {
      requireFact(second && !handoff.scope.resume_cancelled && second.account===original.account &&
        [second.object,second.subject,second.identity].every(text) && second.object!==original.object &&
        second.subject!==original.subject && !writes.includes(second.write) &&
        Object.values(targets).every(t=>t.effect!=='create' && [original.object,second.object].includes(t.object)),'RESUME');
      sources.push(second);
    }
    for (const source of sources) {
      const next=handoff.attempt.decisions.find(d=>d.allowed && d.scope.object===source.object &&
        ['edit','delete'].includes(d.scope.effect));
      if (!next && original.pending && !writes.length) continue;
      requireFact(next && !next.scope.recipients,'RESUME');
      // verifyResumeCreate binds the original creation grant to this target.
      subjects.set(source.object,{...source,scope:{...next.scope,entry:handoff.scope.target_ref}});
    }
  }
  let linkedReceipt;
  const used=new Set();
  async function verify(row,step,action,phase) {
    const actual=step.actions.find(a=>a.write);
    const index=writes.indexOf(actual.write);
    const target=serial && handoff.scope.write_targets[actual.write];
    if (serial) requireFact(target && ['create','edit','delete'].includes(target.effect) && !linked);
    const decision=serial && handoff.stage==='explore-chrome'
      ? {allowed:true,step_id:step.step_id,scope:step.permission}
      : model_decision.decisions.find(d=>d.step_id===step.step_id);
    const scope=verifyScope({decision,action:actual,environment,url:page.url(),step,target});
    const saved=serial ? subjects.get(scope.object) : linkedReceipt;
    const subject=host.subject();
    const after=phase==='after';
    const held=used.has(actual.write);
    requireFact(index>=0 && text(subject) && subject===row.object_ref &&
      (!linked || text(scope.recipients)) && typeof host.effectFields==='function' &&
      (after || held ? used.size===index+1 : used.size===index),'BINDING');
    const snapshot={phase,action:action.id,write:actual.write,step_id:step.step_id,
      remaining:writes.slice(used.size),at:new Date().toISOString(),fields:{}};
    (row.effect_checks??=[]).push(snapshot);
    let displayed=handoff.stage==='explore-chrome' && original?.edited || subject;
    if (serial) {
      if (scope.effect==='create') {
        requireFact(!saved && ![...subjects.values()].some(s=>s.subject===subject),'SUBJECT');
      } else {
        requireFact(!after && saved?.subject===subject && (!step.autosave || scope.entry===saved.scope.entry) &&
          ['project','account','environment','recipients']
          .every(k=>scope[k]===saved.scope[k]),'SUBJECT');
        const edit=[...(handoff.scope.resume_prefix??[]),...writes.slice(0,index+1).map(id=>handoff.scope.write_targets[id])]
          .find(t=>t.object===scope.object && t.effect==='edit');
        if (edit?.rename) {
          const {from,to}=edit.rename;
          requireFact(text(from) && text(to) && from!==to && subject.split(from).length===2,'RENAME');
          displayed=subject.replace(from,()=>to);
        }
      }
    }
    if (linked) {
      requireFact(index===0 ? ['create','publish','submit'].includes(scope.effect) :
        index===1 ? scope.effect==='approve' : index===2 && scope.effect==='send','ORDER');
      if (index>0) requireFact(saved && saved.subject===subject &&
        ['project','object','account','recipients','environment'].every(k=>saved.scope[k]===scope[k]),'SUBJECT');
    }
    const fields=await host.effectFields({step_id:step.step_id,action:structuredClone(action),phase,
      subject,scope:structuredClone(scope)});
    const names=after ? ['object','identity'] : ['object','account','state'];
    // 输入或失焦本身会写入，同名记录必须在触发前与创建回执匹配。
    const resumedEdit=original && handoff.stage==='midscene' && scope.effect==='edit' && saved &&
      (original.object===scope.object || handoff.scope.resume_second?.object===scope.object ||
        handoff.scope.resume_prefix?.some(item=>item.effect==='create' && item.object===scope.object));
    if (!after && (linked && index || serial && (scope.effect==='delete' || step.autosave || resumedEdit))) names.push('identity');
    if (scope.recipients) {
      if (!after && index && linked && !fields.recipients) {
        requireFact(saved.recipient_version && fields.recipient_version,'RECIPIENTS');
        names.push('recipient_version');
        snapshot.recipients_from=saved.step_id;
      } else if (!after || fields.recipients) names.push('recipients');
      // A revision first assigned on acceptance needs its own same-page group read.
      if (linked && !index && fields.recipient_version) {
        if (after && !row.effect_binding.recipient_version) requireFact(fields.recipients,'RECIPIENTS');
        names.push('recipient_version');
      }
    }
    for (const id of names) {
      const field=fields[id];
      requireFact(field && text(field.source) && field.locator?.page()===page,'FIELD');
      if (['object','account','recipients'].includes(id)) requireFact(field.ref===scope[id],'REFERENCE');
      if (id==='object') requireFact(field.expected===displayed,'SUBJECT');
      if (id==='state') requireFact(field.expected===step.effect_guard?.state,'STATE');
      if (id==='identity' && saved) requireFact(field.expected===saved.identity,'IDENTITY');
      if (id==='account' && saved) requireFact(field.expected===saved.account,'ACCOUNT');
      const previous=after ? row.effect_binding : saved;
      if (id==='recipients' && previous) requireFact(field.expected===previous.recipients,'RECIPIENTS');
      if (id==='recipient_version') {
        requireFact(field.ref===scope.recipients && field.expected!==subject &&
          field.expected!==fields.identity?.expected && field.expected!==fields.recipients?.expected &&
          (!previous?.recipient_version || field.expected===previous.recipient_version),'RECIPIENT_VERSION');
      }
      requireFact(['text','value'].includes(field.kind) && text(field.expected) ||
        id==='state' && ['enabled','selected','editable','checked'].includes(field.kind) && field.expected===true,'FIELD');
      const count=await field.locator.count();
      const proof={count,source:field.source,ref:field.ref};
      if (id==='identity' && field.selection!==undefined) {
        requireFact(poc && serial && !after && scope.effect==='delete' && ['midscene','explore-chrome'].includes(handoff.stage),'IDENTITY');
        proof.selection=structuredClone(field.selection);
      }
      if (poc) await poc.clean(proof);
      snapshot.fields[id]=proof;
      requireFact(count===1,'AMBIGUOUS');
      const check={...field,id,label:id,private:!poc && field.private===true};
      // Only the first linked receipt may show a single cell containing both
      // the original subject and its newly assigned ID. Compare the entire cell.
      if (field.name_id!==undefined) {
        const {identifier,delimiter}=field.name_id??{};
        requireFact(id==='object' && linked && index===0 && after && field.kind==='text' &&
          delimiter==='/' && !/[\/\r\n\u2028\u2029]/.test(subject) &&
          typeof identifier==='string' && /^[0-9]+$/.test(identifier),'NAME_ID');
        check.kind='raw-text';
        check.expected=subject+delimiter+identifier;
        const parts={name:subject,delimiter,identifier};
        if (poc) await poc.clean(parts);
        if (!check.private) proof.name_id=parts;
      }
      const [value]=await readChecks(page,[check],phase);
      if (poc) await poc.clean(value);
      Object.assign(proof,value);
      requireFact(value.passed,'MISMATCH');
    }
    await validate();
    requireFact(subject===host.subject(),'SUBJECT');
    if (!after) {
      const values={account:fields.account.expected,recipients:fields.recipients?.expected??saved?.recipients};
      if (names.includes('recipient_version')) values.recipient_version=fields.recipient_version.expected;
      if (row.effect_binding) requireFact(equal(values,row.effect_binding),'CHANGED');
      Object.defineProperty(row,'effect_binding',{value:values,configurable:true});
    } else {
      const receipt={scope:{...scope},step_id:step.step_id,subject,identity:fields.identity.expected,...row.effect_binding};
      if (names.includes('recipient_version')) receipt.recipient_version=fields.recipient_version.expected;
      if (serial) subjects.set(scope.object,receipt);
      else linkedReceipt=receipt;
    }
    snapshot.verified=true;
    return snapshot;
  }
  return {verify,original,claim(id){requireFact(!used.has(id),'REPEATED');used.add(id);}};
}
module.exports={effectGuard,verifiedResume};
if (require.main===module && process.argv[2]==='--check') {
  try {
    const scope=verifyScope(JSON.parse(require('node:fs').readFileSync(process.argv[3],'utf8')));
    console.log(scope.effect);
  } catch { console.log('blocked'); }
}
