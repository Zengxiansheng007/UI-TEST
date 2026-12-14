'use strict';
// A frozen project adapter resolves business references to expected display values
// and same-page locators. It cannot supply a precomputed result.
const {isDeepStrictEqual:equal}=require('node:util');
const text=v=>typeof v==='string' && !!v.trim();
const effectOf=id=>({insert:'create',update:'edit'})[id]??id;
const requireFact=(ok,reason='SCOPE')=>{if(!ok) throw Error('E_INTERACTIVE_EFFECT_'+reason);};

function verifyScope({decision,action,environment,url,step}) {
  const scope=decision?.scope;
  requireFact(decision?.allowed===true && decision.step_id===step.step_id && scope?.count===1 &&
    scope.environment===environment && environment==='test' && text(scope.object) && text(scope.account) &&
    scope.effect===effectOf(action.write) && new URL(scope.entry).origin===new URL(url).origin &&
    step.permission && Object.keys(scope).every(k=>step.permission[k]===scope[k]));
  return scope;
}

function effectGuard({handoff,host,page,readChecks,poc,validate,plan}) {
  const {model_decision,scope:{environment,writes}}=handoff;
  const linked=!!plan.linked_call;
  let saved;
  const used=new Set();
  async function verify(row,step,action,phase) {
    const actual=step.actions.find(a=>a.write);
    const index=writes.indexOf(actual.write);
    const decision=model_decision.decisions.find(d=>d.step_id===step.step_id);
    const scope=verifyScope({decision,action:actual,environment,url:page.url(),step});
    const subject=host.subject();
    const after=phase==='after';
    const held=used.has(actual.write);
    requireFact(index>=0 && text(subject) && subject===row.object_ref &&
      (!linked || text(scope.recipients)) && typeof host.effectFields==='function' &&
      (after || held ? used.size===index+1 : used.size===index),'BINDING');
    const snapshot={phase,action:action.id,write:actual.write,step_id:step.step_id,
      remaining:writes.slice(used.size),at:new Date().toISOString(),fields:{}};
    (row.effect_checks??=[]).push(snapshot);
    if (linked) {
      requireFact(index===0 ? ['create','publish','submit'].includes(scope.effect) :
        index===1 ? scope.effect==='approve' : index===2 && scope.effect==='send','ORDER');
      if (index>0) requireFact(saved && saved.subject===subject &&
        ['project','object','account','recipients','environment'].every(k=>saved.scope[k]===scope[k]),'SUBJECT');
    }
    const fields=await host.effectFields({step_id:step.step_id,action:structuredClone(action),phase,
      subject,scope:structuredClone(scope)});
    const names=after ? ['object','identity'] : ['object','account','state'];
    if (!after && linked && index) names.push('identity');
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
      if (id==='object') requireFact(field.expected===subject,'SUBJECT');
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
      saved={scope,step_id:step.step_id,subject,identity:fields.identity.expected,...row.effect_binding};
      if (names.includes('recipient_version')) saved.recipient_version=fields.recipient_version.expected;
    }
    snapshot.verified=true;
    return snapshot;
  }
  return {verify,claim(id){requireFact(!used.has(id),'REPEATED');used.add(id);}};
}
module.exports={effectGuard};
if (require.main===module && process.argv[2]==='--check') {
  try {
    const scope=verifyScope(JSON.parse(require('node:fs').readFileSync(process.argv[3],'utf8')));
    console.log(scope.effect);
  } catch { console.log('blocked'); }
}
