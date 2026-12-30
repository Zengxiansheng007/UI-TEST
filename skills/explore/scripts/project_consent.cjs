'use strict';
// A local decision is separate from a task journal, copied reports and the rebuildable catalog.
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {createHash} = require('node:crypto');
const {isDeepStrictEqual} = require('node:util');
const digest = data => createHash('sha256').update(data).digest('hex');

function physicalId(directory) {
  const stat = fs.statSync(directory,{bigint:true});
  if (!stat.isDirectory() || !stat.ino) throw Error('E_PROJECT_IDENTITY');
  return [fs.realpathSync.native(directory), String(stat.dev), String(stat.ino), String(stat.birthtimeNs)];
}

function localSubject(root) {
  const user = os.userInfo();
  const config = path.join(root,'ui-test.project.yaml');
  if (!fs.lstatSync(config).isFile()) throw Error('E_PROJECT_IDENTITY');
  // No raw OS identifiers or profile paths are written to the project.
  return digest(JSON.stringify(['midscene-v1', os.hostname(), os.platform(),
    user.uid, user.username, physicalId(user.homedir), physicalId(root), digest(fs.readFileSync(config))]));
}

function projectConsent(outputRoot, task) {
  const root = fs.realpathSync.native(outputRoot);
  const subject = localSubject(root);
  const file = path.join(root,'.midscene-local.jsonl');
  if (fs.existsSync(file)) {
    const stat = fs.lstatSync(file);
    if (!stat.isFile() || stat.nlink !== 1) throw Error('E_PROJECT_CONSENT_PATH');
  }
  const history = fs.existsSync(file) ? fs.readFileSync(file,'utf8').trim().split('\n')
    .map(line => JSON.parse(line)).filter(row => row.subject === subject) : [];
  const changes=history.filter(entry=>entry.before);
  const active=new Map();
  for (const row of history) {
    if (row.duration==='task' && row.task_id!==task) continue;
    if (row.before) {
      // Replaying a task overlay must never recreate a withdrawn decision.
      if (!active.has(row.before.id)) continue;
      active.delete(row.before.id);
      if (row.after) active.set(row.after.id,row.after);
    } else active.set(row.id,row);
  }
  const rows=[...active.values()];
  function append(...entries) {
    fs.appendFileSync(file,entries.map(row=>JSON.stringify(row)+'\n').join(''),{mode:0o600,flush:true});
  }
  // A temporary override belongs to this task and this combination. Never
  // persist it while revising the account or deriving a second combination.
  function permanent(row) {
    if (row?.limit_duration!=='task') return row;
    // A task-only grant can also have a baseline cap. Replaying without
    // this task would discard the grant along with its temporary changes.
    const original=history.findLast(item=>item.id===row.id ||
      item.duration==='project' && item.after?.id===row.id);
    return original?.after ?? original;
  }
  // A replacement and a newly approved combination have the same rule:
  // keep a stricter task limit as a separate overlay, never a temporary raise.
  function saveCombination(entry,row,base,task_id) {
    const original=permanent(base);
    const limit=base?.model_calls < (original?.model_calls ?? Infinity) ? base : original;
    const entries=entry ? [entry] : [];
    if (limit?.model_calls < (row.model_calls ?? Infinity)) {
      const after={...row,model_calls:limit.model_calls,limit_duration:'task',limit_ref:limit.limit_ref};
      append(...entries,{subject,ref:limit.limit_ref,action:'limit',at:entry?.at ?? new Date().toISOString(),
        before:row,after,duration:'task',task_id});
      return after;
    }
    if (entry) append(entry);
    return row;
  }
  function change(instruction) {
    const {id,ref,action}=instruction;
    const before=active.get(id);
    const invalid=()=>{throw Error('E_PROJECT_CONSENT_CHANGE');};
    if (!before || changes.some(row=>row.ref===ref && row.before.id===id)) invalid();
    const at=new Date().toISOString();
    const duration=instruction.duration ?? 'project';
    if (before.duration==='task' && action==='replace') invalid();
    let after=null;
    if (action==='limit') {
      const {model_calls}=instruction;
      if (!Number.isSafeInteger(model_calls) || model_calls<0 || !before.scope.model ||
          !['project','task'].includes(duration) || duration==='task' && !task) invalid();
      after={...before,model_calls,limit_ref:ref,limit_duration:duration};
    } else if (action==='replace') {
      const fields=Object.entries(instruction.replace??{});
      if (duration!=='project' || !fields.length) invalid();
      after=structuredClone(permanent(before));
      for (const [key,value] of fields) {
        if (!Object.hasOwn(before.scope,key) || ['project','environment','entry','module','effect','count'].includes(key) ||
            typeof value!=='string' || !value.trim()) invalid();
        after.scope[key]=value;
        after.sources[key]=ref;
      }
      if (find(after.scope)) invalid();
      after.id=digest(JSON.stringify([subject,id,ref,after.scope]));
      after.at=at;
    } else if (action!=='revoke' || duration!=='project') invalid();
    const entry={subject,ref,action,at,before,after,duration,task_id:task};
    if (action==='replace') saveCombination(entry,after,before,task);
    else append(entry);
  }
  function withdrawn(scope) {
    if (find(scope)) return;
    return changes.findLast(row=>row.action!=='limit' && isDeepStrictEqual(row.before.scope,scope));
  }
  // Prefer an existing approval for this effect. A different effect can
  // supply context only for the same account, role and business object.
  function baseline(scope,offered) {
    const context=['project','environment','entry','module','object'];
    const keys=Object.keys(scope);
    const score=row=>keys.filter(k=>row.scope[k]!==scope[k]).length;
    const candidates=rows.filter(row=>(!offered || row.id===offered.base_ref) &&
      context.every(k=>row.scope[k]===scope[k]) &&
      // requirements() supplies the current field set. A new field has
      // no prior source. Never discard an existing restriction in reverse.
      Object.keys(row.scope).every(k=>Object.hasOwn(scope,k)))
      .sort((a,b)=>score(a)-score(b));
    return candidates.find(row=>row.scope.effect===scope.effect) ??
      candidates.find(row=>row.scope.account===scope.account && row.scope.role===scope.role);
  }
  function find(scope) {
    return rows.find(row => isDeepStrictEqual(row.scope,scope));
  }
  function grant(decision, task_id, run_id, duration, base) {
    const {scope,sources,step_id} = decision;
    const prior = find(scope);
    if (prior && (prior.duration!=='task' || duration==='task')) {
      // An exact grant created while the question was open stays intact
      // for other tasks. Apply the pinned cap only to this approved step.
      if (!decision.allowed || !base || prior.id===base.id) return prior;
      const saved=saveCombination(null,prior,base,task_id);
      rows[rows.indexOf(prior)]=saved;
      return saved;
    }
    const id = digest(JSON.stringify([subject,task_id,step_id,scope,sources,duration]));
    const row = {id,subject,scope,sources,task_id,run_id,step_id,duration,at:new Date().toISOString(),expires_at:null};
    const inherited=permanent(base);
    if (inherited?.model_calls!==undefined)
      Object.assign(row,{model_calls:inherited.model_calls,limit_ref:inherited.limit_ref,limit_duration:inherited.limit_duration});
    const saved=saveCombination(row,row,base,task_id);
    rows.push(saved);
    return saved;
  }
  // Apply per-field answers to a single approved combination. A refusal
  // leaves the original field intact. A task projection never becomes a
  // persistent grant. Do not split coupled identity or destination changes.
  function record(decision, task_id, run_id, duration, temporary, base) {
    const taskOnly=duration==='task' || base?.duration==='task';
    // Never project partial or mixed-term answers onto the old action.
    // Only a complete decision can establish the new action and budget.
    if (base && base.scope.effect===decision.scope.effect) {
      function projectFields(blocked,term) {
        const held=new Set(blocked);
        for (const keys of [['account','role'],['model','provider','proxy','destination','reasoning_effort','service_tier']])
          if (keys.some(key=>held.has(key))) keys.forEach(key=>held.add(key));
        // Recipients are independent. Newly required model fields (including
        // service settings) must form a complete group at the chosen term.
        const fields=Object.keys(decision.scope);
        const additions=fields.filter(key=>key!=='recipients' && !Object.hasOwn(base.scope,key));
        if (additions.some(key=>held.has(key))) additions.forEach(key=>held.add(key));
        const scope={...base.scope}, sources={...base.sources};
        for (const key of fields) if (!held.has(key) && decision.sources[key]) {
          scope[key]=decision.scope[key];
          sources[key]=decision.sources[key];
        }
        if (!withdrawn(scope)) grant({...decision,scope,sources},task_id,run_id,term,base);
      }
      if (!taskOnly && (decision.missing.length || temporary.size))
        projectFields([...decision.missing,...temporary],'project');
      if ((taskOnly || temporary.size) && decision.missing.length)
        projectFields(decision.missing,'task');
    }
    if (decision.allowed)
      decision.project_ref=grant(decision,task_id,run_id,taskOnly||temporary.size?'task':'project',base).id;
  }
  return {find, baseline, record, rows, changes, change, withdrawn};
}

module.exports = {projectConsent};
