'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
const {mkdir,mkdtemp}=require('node:fs/promises');
const {join}=require('node:path');
const {tmpdir}=require('node:os');
const {reserveEffect}=require('../scripts/observer/linked_recovery.cjs');

test('a changed approval ID cannot renew an interrupted linked action',async()=>{
  const project=await mkdtemp(join(tmpdir(),'linked-effect-'));
  const step={write_guard:{state:{text:'pending',after:'approved'}},
    verify:{response:{object:{value:'Task-A'}}}};
  for (const id of ['run-A','run-B']) await mkdir(join(project,id));
  await reserveEffect(join(project,'run-A'),'approval-1',step,{run_id:'A'},'first');
  await assert.rejects(reserveEffect(join(project,'run-B'),'approval-2',step,{run_id:'B'},'other'),
    {code:'EEXIST'});
  const fresh=structuredClone(step);
  fresh.verify.response.object.value='Task-B';
  await reserveEffect(join(project,'run-B'),'approval-2',fresh,{run_id:'B'},'fresh');
});
