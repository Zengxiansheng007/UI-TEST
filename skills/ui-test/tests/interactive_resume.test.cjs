'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
const {mkdtempSync,mkdirSync,readdirSync}=require('node:fs');
const {join}=require('node:path');
const {tmpdir}=require('node:os');
const {effectGuard}=require('../scripts/effect_guard.cjs');
const {readChecks,claimWrite,finishWrite}=require('../scripts/interactive.cjs');
const binding=require('../../explore/scripts/attempt_binding.cjs');

function fixture(t) {
  const project=mkdtempSync(join(tmpdir(),'resume-create-'));
  const output=join(project,'运行','current');
  mkdirSync(output,{recursive:true});
  const original={run_id:'previous',dispatch_ref:'prior-dispatch',step_id:'A11',write:'create-A',
    object:'generated.A',subject:'Old A',account:'Tester',identity:'First\nA'};
  const writes=['create-B','edit-A','delete-A','delete-B'];
  const write_targets=Object.fromEntries(writes.map(write=>[write,{
    object:'generated.'+write.at(-1),effect:write.split('-')[0],
    ...(write==='edit-A'?{rename:{from:'Old',to:'New'}}:{})}]));
  const page={url:()=>'https://example.invalid/app'};
  const scope={environment:'test',writes,write_targets,poc:{project:'sample'},resume_create:structuredClone(original)};
  const decisions=writes.map(write=>({step_id:write,allowed:true,scope:{project:'sample',entry:page.url(),
    account:'operator',environment:'test',count:1,effect:write_targets[write].effect,object:write_targets[write].object}}));
  const attempt={task_id:'task',run_id:'current',executor:'midscene',mode:'interactive',serial_batch:true,
    scope:structuredClone(scope),decisions};
  const handoff={scope,stage:'midscene',project,output,run_id:attempt.run_id,
    child_skill:join(__dirname,'../../explore'),attempt,model_decision:{task_id:'task',decisions}};
  let available=true,verified=0,claims=0;
  const saved=binding.verifyResumeCreate;
  binding.verifyResumeCreate=(root,current,context)=>{
    if(context) context.candidate='same';
    assert.equal(root,project);
    assert.deepEqual(current,attempt);
    if (!available) throw Error('E_RESUME_ORIGINAL');
    verified++;
    return structuredClone(original);
  };
  t.after(()=>{if (saved) binding.verifyResumeCreate=saved;else delete binding.verifyResumeCreate;});
  t.mock.method(binding,'claimEffect',(current,key,subject)=>{
    assert.equal(current,attempt);
    assert.equal(key,writes[claims]);
    assert.equal(subject,'Old '+key.at(-1));
    claims++;
  });
  const data={};
  const field=(expected,ref,value=expected)=>({expected,ref,source:'fixture',kind:'value',locator:{
    page:()=>page,isVisible:async()=>true,count:async()=>1,inputValue:async()=>value}});
  const host={subject:()=>data.subject,effectFields:async({scope})=>({
    object:field(data.display,scope.object),account:field(data.account,scope.account,data.shown),
    identity:field(data.identity),state:field(data.state)})};
  const init=()=>effectGuard({handoff,host,page,readChecks,poc:{clean:async()=>{}},
    plan:{serial_batch:true},validate:async()=>{}});
  function next(write) {
    const id=write.at(-1),action={id:'click-'+write,write,step_id:write};
    const permission=decisions.find(d=>d.step_id===write).scope;
    const step={step_id:write,permission,actions:[action],effect_guard:{state:'ready'}};
    Object.assign(data,{subject:'Old '+id,display:id==='A'?'New A':'Old B',account:'Tester',shown:undefined,
      identity:'First\n'+id,state:'ready'});
    const verify=(guard,phase='before')=>guard.verify({object_ref:data.subject},step,action,phase);
    const row={object_ref:data.subject};
    async function execute(guard) {
      const proof=await guard.verify(row,step,action,'before');
      claimWrite(handoff,action,row.object_ref,proof);
      guard.claim(write);
      if (permission.effect==='create') await guard.verify(row,step,action,'after');
      finishWrite(handoff,action,row.object_ref,'accepted');
    }
    return {action,step,verify,execute};
  }
  return {init,next,handoff,data,remove:()=>{available=false;},counts:()=>[verified,claims]};
}

test('resume a verified creation without claiming it in this run',async t=>{
  const f=fixture(t),guard=f.init();
  assert.deepEqual(f.counts(),[1,0]);
  for (const write of f.handoff.scope.writes) await f.next(write).execute(guard);
  assert.deepEqual(f.counts(),[5,4]);
  assert.equal(readdirSync(f.handoff.output).length,8);
});

test('a resume needs the same verified source before launch and every write',async t=>{
  const f=fixture(t),h=f.handoff;
  h.stage='explore-chrome';
  assert.throws(f.init,/RESUME/);
  h.stage='midscene';
  h.attempt.mode='standard';
  assert.throws(f.init,/RESUME/);
  h.attempt.mode='interactive';
  h.attempt.serial_batch=false;
  assert.throws(f.init,/RESUME/);
  h.attempt.serial_batch=true;
  const poc=h.scope.poc;
  h.attempt.scope.poc=h.scope.poc=null;
  assert.throws(f.init,/RESUME/);
  h.attempt.scope.poc=h.scope.poc=poc;
  h.scope.resume_create.subject='Other';
  assert.throws(f.init,/RESUME/);
  h.attempt.scope.resume_create.subject='Other';
  assert.throws(f.init,/RESUME/);
  h.attempt.scope.resume_create.subject=h.scope.resume_create.subject='Old A';
  const guard=f.init(),first=f.next('create-B');
  const proof=await first.verify(guard);
  assert.throws(()=>claimWrite(h,first.action,'Old A',proof),/PRECONDITION/);
  assert.throws(()=>claimWrite(h,first.action,'Old B',{...proof,step_id:'A11'}),/EFFECT_PROOF/);
  f.remove();
  assert.throws(f.init,/RESUME/);
  assert.throws(()=>claimWrite(h,first.action,'Old B',proof),/RESUME/);
  assert.equal(f.counts()[1],0);
  assert.deepEqual(readdirSync(h.output),[]);
  assert.deepEqual(readdirSync(h.project),['运行']);
});

test('a resumed object still needs unique subject, live account, state and original identity',async t=>{
  const f=fixture(t),guard=f.init();
  const create=f.next('create-B');
  f.data.subject='Old A';
  await assert.rejects(create.verify(guard),/SUBJECT/);
  await f.next('create-B').execute(guard);
  for (const [key,value,error] of [['subject','Other',/SUBJECT/],['display','Old A',/SUBJECT/],
    ['account','Other',/ACCOUNT/],['shown','Someone else',/MISMATCH/],['state','changed',/STATE/],
    ['identity','Other timestamp',/IDENTITY/]]) {
    const edit=f.next('edit-A');
    f.data[key]=value;
    await assert.rejects(edit.verify(guard),error);
  }
  await f.next('edit-A').execute(guard);
  const remove=f.next('delete-A');
  f.data.identity='First A';
  await assert.rejects(remove.verify(guard),/IDENTITY/);
});

test('resume two accepted creations without granting either create again',async t=>{
  const f=fixture(t),h=f.handoff;
  h.scope.writes.shift();
  delete h.scope.write_targets['create-B'];
  h.attempt.decisions.shift();
  h.scope.resume_second={...h.scope.resume_create,object:'generated.B',subject:'Old B',identity:'First\nB',
    step_id:'D-P05',write:'create-B',run_id:'other',dispatch_ref:'second-dispatch'};
  assert.throws(f.init,/RESUME/);
  h.attempt.scope=structuredClone(h.scope);
  const guard=f.init();
  await f.next('edit-A').execute(guard);
  await f.next('delete-A').execute(guard);
  const remove=f.next('delete-B');
  f.data.identity='First\nA';
  await assert.rejects(remove.verify(guard),/IDENTITY/);
  await f.next('delete-B').execute(guard);
  assert.equal(readdirSync(h.output).length,6);
});


test('resumed autosave uses the original entry, not the next decision as its own proof',async t=>{
  const f=fixture(t),h=f.handoff;
  for (const scope of [h.scope,h.attempt.scope]) {
    scope.target_ref='https://example.invalid/app';
    delete scope.write_targets['edit-A'].rename;
  }
  const grant=h.attempt.decisions.find(d=>d.step_id==='edit-A').scope;
  grant.entry='https://example.invalid/other';
  const guard=f.init();
  await f.next('create-B').execute(guard);
  const edit=f.next('edit-A');
  edit.step.autosave=true;
  edit.action.kind='fill';
  f.data.display='Old A';
  await assert.rejects(edit.verify(guard),/SUBJECT/);
  assert.equal(f.counts()[1],1);
  grant.entry=h.scope.target_ref;
  assert.equal((await edit.verify(guard)).verified,true);
});

test('after an accepted rename, cleanup matches the new name and original identity',async t=>{
  const f=fixture(t),h=f.handoff;
  h.task_binding={candidate:'other'};
  h.scope.writes.splice(0,2);
  h.attempt.decisions.splice(0,2);
  const {subject,account,identity,object}=h.scope.resume_create;
  h.scope.resume_prefix=[
    {...h.scope.write_targets['create-B'],write:'create-B',step_id:'B03',subject:'Old B',identity:'First\nB',account},
    {...h.scope.write_targets['edit-A'],write:'edit-A',step_id:'D04',subject,identity,account,object}];
  delete h.scope.write_targets['create-B'];
  delete h.scope.write_targets['edit-A'];
  h.attempt.scope=structuredClone(h.scope);
  assert.throws(f.init,/RESUME/);
  h.task_binding.candidate='same';
  const guard=f.init();
  const stale=f.next('delete-A');
  f.data.display='Old A';
  await assert.rejects(stale.verify(guard),/SUBJECT/);
  const wrong=f.next('delete-A');
  f.data.identity='other';
  await assert.rejects(wrong.verify(guard),/IDENTITY/);
  await f.next('delete-A').execute(guard);
  await f.next('delete-B').execute(guard);
  assert.equal(f.counts()[1],2);
});
