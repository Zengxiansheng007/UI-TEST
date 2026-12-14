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

function projectConsent(outputRoot) {
  const root = fs.realpathSync.native(outputRoot);
  const subject = localSubject(root);
  const file = path.join(root,'.midscene-local.jsonl');
  if (fs.existsSync(file)) {
    const stat = fs.lstatSync(file);
    if (!stat.isFile() || stat.nlink !== 1) throw Error('E_PROJECT_CONSENT_PATH');
  }
  const rows = fs.existsSync(file) ? fs.readFileSync(file,'utf8').trim().split('\n')
    .map(line => JSON.parse(line)).filter(row => row.subject === subject) : [];
  function find(scope) {
    return rows.find(row => isDeepStrictEqual(row.scope,scope));
  }
  function grant(decision, task_id, run_id) {
    const {scope,sources,step_id} = decision;
    const prior = find(scope);
    if (prior) return prior;
    const id = digest(JSON.stringify([subject,task_id,step_id,scope,sources]));
    const row = {id,subject,scope,sources,task_id,run_id,step_id,at:new Date().toISOString(),expires_at:null};
    fs.appendFileSync(file,JSON.stringify(row)+'\n',{mode:0o600});
    rows.push(row);
    return row;
  }
  return {find, grant, rows};
}

module.exports = {projectConsent};
