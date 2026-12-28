'use strict';
const assert = require('node:assert/strict');
const test = require('node:test');
const {createInteractiveActor} = require('../scripts/interactive.cjs');

const task = {id:'choose',kind:'click',intent:'Open the unique review row',write:true};
function host(changes={}) {
  const events=[];
  const identity={url:'https://example.invalid/list',timeOrigin:1234};
  const snapshot='uid=1_0 RootWebArea "Review"\n  uid=1_1 row "Group B"\n    uid=1_2 button "Open"';
  const settings={
    page:{evaluate:async()=>({...identity}),isClosed:()=>false},pageId:10,
    tools:['evaluate_script','take_snapshot','click','hover','press_key','fill'],
    runId:'round-C',output:'unused',
    async chooseTarget(context) {
      events.push('choose');
      assert.equal(context.pageId,10);
      assert.equal(context.snapshot.text,snapshot);
      context.action.kind='fill';
      return {uid:'1_2',basis:'unique review row'};
    },
    async beforeDispatch(action) {events.push('guard');assert.deepEqual(action,task);},
    ...changes
  };
  settings.call=async(name,args)=>{
    assert.equal(args.pageId,10);
    events.push(name);
    if(changes.call) {
      const result=await changes.call(name,args,events);
      if(result!==undefined) return result;
    }
    if(name==='evaluate_script')return {ref:'check-'+events.length,text:'~~~json\n'+JSON.stringify(identity)+'\n~~~'};
    if(name==='take_snapshot')return {ref:'snap-'+events.length,text:snapshot};
    assert.deepEqual(args,{pageId:10,uid:'1_2'});
    return {ref:'action-1',text:'DO NOT RECORD THIS TEXT'};
  };
  return {actor:createInteractiveActor(settings),events,identity};
}

test('reserved Chrome interaction selects on this page and returns only official action evidence',async()=>{
  const {actor,events}=host();
  assert.equal(actor.executor,'explore-chrome');
  await actor.ready();
  const result=await actor.act(task);
  assert.deepEqual(events.filter(e=>!['evaluate_script','take_snapshot'].includes(e)),['choose','guard','click']);
  assert.equal(result.actor,'chrome-devtools-mcp');
  assert.equal(result.tool,'click');
  assert.equal(result.pageId,10);
  assert.equal(result.uid,'1_2');
  assert.equal(result.basis,'unique review row');
  assert.equal(result.receipt.ref,'action-1');
  assert.ok(Date.parse(result.started_at)<=Date.parse(result.ended_at));
  assert.doesNotMatch(JSON.stringify(result),/DO NOT|example\.invalid|Group B/);
  await actor.close();
});


test('P0 entry exposes the same guarded actor without replacing the reserved runner',()=>{
  const p0=require('../scripts/chrome_step.cjs');
  assert.equal(p0.createInteractiveActor,createInteractiveActor);
  assert.equal(typeof p0.runChromeCase,'function');
});

test('an explicit unknown receipt cannot pass, and keeps only the actual reference',async()=>{
  const {actor}=host({call(name){
    if(name==='click')return {ref:'ack-5',outcome:'unknown',text:'host-only outcome details'};
  }});
  await actor.ready();
  await assert.rejects(actor.act(task),error=>{
    assert.equal(error.message,'E_CHROME_INTERACTIVE_UNKNOWN');
    assert.deepEqual(error.receipt,{ref:'ack-5'});
    assert.equal(error.action.uid,'1_2');
    assert.doesNotMatch(JSON.stringify(error),/host-only/);
    return true;
  });
});

test('two indistinguishable rows stop before authorization even if a single UID was nominated',async()=>{
  const {actor,events}=host({
    chooseTarget(){return {uid:'1_2',basis:'button'};},
    call(name){
      if(name==='take_snapshot')return {ref:'snap',text:
        'uid=1_0 table "Review"\n  uid=1_1 row "Same"\n    uid=1_2 button "Open"'+
        '\n  uid=1_3 row "Same"\n    uid=1_4 button "Open"'};
    }
  });
  await actor.ready();
  await assert.rejects(actor.act(task),/E_CHROME_INTERACTIVE_TARGET/);
  assert.ok(!events.includes('guard') && !events.includes('click'));
});

test('a second operation cannot enter while an earlier target is being chosen',async()=>{
  let release,entered;
  const waiting=new Promise(resolve=>{release=resolve;});
  const announced=new Promise(resolve=>{entered=resolve;});
  const {actor}=host({async chooseTarget(){entered();await waiting;return {uid:'1_2',basis:'review'};}});
  await actor.ready();
  const first=actor.act(task);
  await announced;
  await assert.rejects(actor.act({...task,id:'other'}),/E_CHROME_INTERACTIVE_INACTIVE/);
  release();
  assert.equal((await first).tool,'click');
});


for(const mode of ['updated','changed-row','other-tab','late-revoke','bad-receipt','secret-error','not-dispatched'])
  test('dispatch rechecks the live page and scoped identity after waiting: '+mode,async()=>{
    let revision=0;
    const {actor,events,identity}=host({
      chooseTarget({snapshot}) {
        const uid=snapshot.text.match(/uid=(\S+) button/)[1];
        return {uid,basis:'current row'};
      },
      beforeDispatch(){
        if(mode==='other-tab')identity.timeOrigin++;
        if(mode==='late-revoke')actor.close();
      },
      call(name,args) {
        if(name==='take_snapshot'){
          revision++;
          const other=mode==='changed-row' && revision>1;
          return {ref:'snapshot-'+revision,text:'uid='+revision+'_1 row "'+(other?'Different':'Original')+
            '"\n  uid='+revision+'_2 button "Open"'};
        }
        if(name==='click'){
          if(mode==='bad-receipt')return {error:true,ref:'official-action'};
          if(mode==='not-dispatched')return {ref:'official-action',outcome:'not-dispatched'};
          if(mode==='secret-error')throw Error('sensitive content');
          return {ref:'official-action'};
        }
      }
    });
    await actor.ready();
    if(mode==='updated'){
      const row=await actor.act(task);
      assert.equal(row.uid,'2_2');
      assert.equal(row.snapshot_ref,'snapshot-2');
      await assert.rejects(actor.act(task),/E_CHROME_INTERACTIVE_/);
    } else if (mode==='not-dispatched') await assert.rejects(actor.act(task),/E_CHROME_INTERACTIVE_NOT_DISPATCHED/);
    else if (['bad-receipt','secret-error'].includes(mode)) await assert.rejects(actor.act(task),/E_CHROME_INTERACTIVE_UNKNOWN/);
    else await assert.rejects(actor.act(task),/E_CHROME_INTERACTIVE_/);
    assert.equal(events.filter(e=>e==='click').length,['changed-row','other-tab','late-revoke'].includes(mode)?0:1);
  });


test('one action at a time, transient fill values, fresh target, keyboard on focused control only',async()=>{
  const literal='first line\nsecond line';
  const actions=[
    {id:'open',kind:'hover',intent:'Show options'},
    {id:'fill',kind:'fill',intent:'Write two lines',value:literal},
    {id:'private',kind:'fill',intent:'Use approved input',value_ref:'local',secret:true},
    {id:'enter',kind:'press_key',intent:'Confirm input',key:'Enter'}
  ];
  const claimed=[],dispatched=[];
  const {actor}=host({
    chooseTarget({action,snapshot}) {
      assert.equal(action.value,undefined);
      assert.equal(action.value_ref,undefined);
      return {uid:snapshot.text.split('=')[1].split(' ')[0],basis:action.secret?'private source':'current field'};
    },
    beforeDispatch(action){claimed.push(action);},
    resolveInput(ref){assert.equal(ref,'local');return 'transient example';},
    call(name,args,events) {
      if(name==='take_snapshot')return {ref:'snap-'+events.length,text:'uid='+events.length+'_1 textbox "Task" focused'};
      if(name==='evaluate_script')return;
      dispatched.push(args);
      return {ref:'act-'+events.length,text:'transient example'};
    }
  });
  await actor.ready();
  const rows=[];
  for (const action of actions) rows.push(await actor.act(action));
  assert.equal(new Set(rows.map(r=>r.uid)).size,4);
  assert.deepEqual(claimed,actions);
  assert.deepEqual(dispatched,[{pageId:10,uid:rows[0].uid},{pageId:10,uid:rows[1].uid,value:literal},
    {pageId:10,uid:rows[2].uid,value:'transient example'},{pageId:10,key:'Enter'}]);
  assert.doesNotMatch(JSON.stringify(rows),/private source|transient example|first line/);
});

for(const mode of ['denied','stale','ambiguous','inactive','unsupported','unfocused','changed','no-guard','disabled','no-basis','bad-secret'])
  test('no dispatch for '+mode,async()=>{
    const {actor,events,identity}=host({
      beforeDispatch:mode==='no-guard'?undefined:()=>mode!=='denied',
      chooseTarget(){
        if(mode==='changed')identity.timeOrigin++;
        return {uid:mode==='stale'?'9_1':'1_2',basis:mode==='no-basis'?' ':'approved field'};
      },
      call(name) {
        if(name==='take_snapshot' && mode==='ambiguous')return {ref:'snap',text:'uid=1_2 button "X"\nuid=1_2 button "Y"'};
        if(name==='take_snapshot' && mode==='disabled')return {ref:'snap',text:'uid=1_2 button "X" disabled'};
      }
    });
    const action=mode==='unfocused'?{...task,kind:'press_key',key:'Enter'}:
      mode==='unsupported'?{...task,kind:'navigate_page'}:
      mode==='bad-secret'?{...task,kind:'fill',secret:true,value:'do not accept inline'}:task;
    await assert.rejects(async()=>{
      if(mode!=='inactive')await actor.ready();
      await actor.act(action);
    },/E_CHROME_INTERACTIVE_/);
    assert.ok(events.every(e=>['take_snapshot','evaluate_script'].includes(e)),events.join());
  });

test('a lost action reply consumes the attempt, exposes no host text and prevents repeat',async()=>{
  const {actor,events}=host({call(name){if(name==='click')throw Error('private host text');}});
  await actor.ready();
  await assert.rejects(actor.act(task),/^Error: E_CHROME_INTERACTIVE_UNKNOWN$/);
  await assert.rejects(actor.act(task),/E_CHROME_INTERACTIVE_/);
  assert.equal(events.filter(e=>e==='click').length,1);
});

const append={id:'second',kind:'type_text',intent:'Append the second line',value_ref:'body:second'};

function editor(mode='normal') {
  const calls=[];
  let view=0;
  const {actor}=host({
    tools:['take_snapshot','evaluate_script','fill','press_key','type_text'],
    chooseTarget({snapshot,action}){
      assert.ok(!Object.hasOwn(action,'value_ref'));
      return {uid:snapshot.text.match(/uid=(\S+) textbox/)[1],basis:'current body field'};
    },
    beforeDispatch(action){calls.push(['guard',action.id]);},
    resolveInput(ref){
      calls.push(['resolve',ref]);
      return ref==='body:first'?'One':'Two';
    },
    call(tool,args) {
      if(tool==='evaluate_script')return;
      if(tool==='take_snapshot'){
        view++;
        const focus=mode!=='none' && !(mode==='lost' && view>1);
        const name=mode==='changed' && view>1?'Other field':'Body';
        return {ref:'view-'+view,text:'uid='+view+'_1 textbox "'+name+'" multiline'+
          (focus?' focused':' value="not focused here"')+
          (mode==='two'?'\nuid=9_3 textbox "Other" focused':'')};
      }
      calls.push([tool,args]);
      if(mode==='unknown')throw Error('unlogged input');
      return {ref:'receipt-'+view,text:'Echo of '+args.text};
    }
  });
  return {actor,calls};
}

test('fill, Enter and append are distinct actions on the focused body',async()=>{
  const {actor,calls}=editor();
  await actor.ready();
  await actor.act({id:'first',kind:'fill',intent:'Enter first line',value_ref:'body:first'});
  await actor.act({id:'newline',kind:'press_key',intent:'Enter once',key:'Enter'});
  const result=await actor.act(append);
  assert.deepEqual(calls.filter(([name])=>!['guard','resolve'].includes(name)),[
    ['fill',{pageId:10,uid:'2_1',value:'One'}],
    ['press_key',{pageId:10,key:'Enter'}],
    ['type_text',{pageId:10,text:'Two'}]
  ]);
  assert.equal(result.uid,'6_1');
  assert.equal(result.receipt.ref,'receipt-6');
  assert.equal(result.snapshot_ref,'view-6');
  assert.doesNotMatch(JSON.stringify(result),/Two|Echo|body:second/);
  await assert.rejects(actor.act(append),/E_CHROME_INTERACTIVE_ACTION/);
});

for(const mode of ['none','two','lost','changed'])
  test('no typing when the original focused field cannot be proven: '+mode,async()=>{
    const {actor,calls}=editor(mode);
    await actor.ready();
    await assert.rejects(actor.act(append),/E_CHROME_INTERACTIVE_TARGET/);
    assert.ok(!calls.some(([name])=>name==='type_text'));
  });

test('only non-credential input references may reach type_text',async()=>{
  const {actor,calls}=editor();
  await actor.ready();
  for(const override of [{value:'inline'},{text:'inline'},{key:'Enter'},{submitKey:'Enter'},
      {secret:true},{secret:false},{write:'test'},{value_ref:'credential:field'},
      {value_ref:'Credential:field'},{value_ref:''},{value_ref:undefined}])
    await assert.rejects(actor.act({...append,...override}),/E_CHROME_INTERACTIVE_ACTION/);
  assert.deepEqual(calls,[]);
});

test('unknown append result stops the actor without replay or raw input',async()=>{
  const {actor,calls}=editor('unknown');
  await actor.ready();
  await assert.rejects(actor.act(append),/E_CHROME_INTERACTIVE_UNKNOWN/);
  await assert.rejects(actor.act(append),/E_CHROME_INTERACTIVE_INACTIVE/);
  assert.equal(calls.filter(([name])=>name==='type_text').length,1);
});

const {snapshotNode}=require('../scripts/snapshot_node.cjs');
test('quoted snapshot leaves keep the original UID and text without acquiring a control role',()=>{
  const line='    uid=3_2 "Application center"';
  assert.deepEqual(snapshotNode(line),{uid:'3_2',depth:4,role:'text',name:'Application center',line:line.trim()});
  assert.equal(snapshotNode('uid=3_2 "A \\"label\\" \\\\ end"').name,'A "label" \\ end');
  assert.equal(snapshotNode('uid=3_2 button "Application center"').role,'button');
  for(const malformed of ['uid=3_2 "unterminated','uid=3_2 ""','uid=3_2 "Name" extra',
      'uid=3_2 "Name" "alias"','uid= "Name"','uid=3_2 "A\nB"','uid=3_2 "bad\\"'])
    assert.equal(snapshotNode(malformed),null,malformed);
});

async function chooseLeaf(mode='quoted',kind='click') {
  let revision=0;
  const commands=[];
  const {actor}=host({
    chooseTarget(){return {uid:revision+(mode==='parent'?'_1':'_2'),basis:'Application center in the navigation area'};},
    beforeDispatch(){},
    call(tool,args) {
      if (tool==='evaluate_script') return;
      if (tool!=='take_snapshot') {
        commands.push([tool,args]);
        return {ref:'chosen'};
      }
      const i=++revision;
      const parent=mode==='parent'?'button "Application center"':
        mode==='disabled'?'button "Application center" disabled':'paragraph';
      const scope=mode==='moved' && i>1?'Other':'Navigation';
      const name=mode==='changed' && i>1?'Changed':'Application center';
      const duplicate=mode==='ambiguous'?'\n    uid='+i+'_3 paragraph\n      uid='+i+'_4 "Application center"':'';
      return {ref:'view-'+i,text:'uid='+i+'_0 region "'+scope+'"\n    uid='+i+'_1 '+parent+
        '\n      uid='+i+'_2 "'+name+'"'+duplicate};
    }
  });
  await actor.ready();
  const action={id:'choose',kind,intent:'Application center',...(kind==='fill' && {value:'blocked'})};
  const result=await actor.act(action).catch(error=>error);
  return {commands,result};
}

for(const [mode,kind,uid] of [['quoted','click','2_2'],['quoted','hover','2_2'],['parent','click','2_1']])
  test('keeps the selected '+mode+' UID on '+kind+' without promoting text to a button',async()=>{
    const {commands,result}=await chooseLeaf(mode,kind);
    assert.deepEqual(commands,[[kind,{pageId:10,uid}]]);
    assert.equal(result.snapshot_ref,'view-2');
  });

for(const mode of ['changed','moved','disabled','ambiguous','fill'])
  test('no quoted-text action on '+mode,async()=>{
    const {commands,result}=await chooseLeaf(mode,mode==='fill'?'fill':'click');
    assert.deepEqual(commands,[]);
    assert.match(result.message,/E_CHROME_INTERACTIVE_TARGET/);
  });

test('capture one short-lived receipt on the same action and verify it even after it disappears',async()=>{
  const fs=require('node:fs'),os=require('node:os'),path=require('node:path');
  const project=fs.mkdtempSync(path.join(os.tmpdir(),'receipt-'));
  let visible=false;
  const {actor,events}=host({project,output:project,host:{source:'chrome-devtools-mcp',version:'fixture'},
    beforeVerify:async()=>true,
    async call(tool,args){
      if(tool==='evaluate_script'&&args.args)return {ref:'hit',text:JSON.stringify({url:'https://example.invalid/list',timeOrigin:1234,clear:true})};
      if(tool==='take_snapshot'&&visible)return {ref:'receipt-snapshot',text:'uid=2_1 status "Removed"'};
    },
    reviewSnapshot:async({snapshot})=>({snapshot:snapshot.ref,pageId:10,step:'s',id:'notice',uids:['2_1'],
      basis:'unique status for this action',observed:'Removed',verdict:'confirmed'})});
  await actor.ready();
  const action=await actor.act(task);
  const spec={action_receipt_ref:action.receipt.ref,case_id:'c',step_id:'s',attempt_id:'once',branch_id:'main',
    operation:'delete',result_checks:[{id:'notice',area:'Result',target:'Status',wait:'receipt',source:'codex-snapshot',expected:'Removed'}]};
  visible=true;
  await actor.captureReceipt(spec);
  visible=false;
  const read=await actor.verify(spec);
  assert.equal(read.results[0].actual,'Removed');
  assert.equal(read.native_trace.execution_ref,'receipt-snapshot');
  assert.equal(events.filter(e=>e==='click').length,1);
});

test('an action carrying read_hint cannot dispatch before native verification',async()=>{
  const {actor,events}=host();
  await actor.ready();
  const previous=events.slice();
  await assert.rejects(actor.act({...task,result_checks:[{id:'row',read_hint:'Only first'}]}),/read_hint/);
  assert.deepEqual(events,previous);
  await actor.close();
});

test('a rebuilt neutral wrapper does not retarget the same uniquely identified row',async()=>{
  let revision=0;
  const {actor,events}=host({
    chooseTarget(){return {uid:'1_2',basis:'Review item in Group B'};},
    call(name){
      if(name!=='take_snapshot')return;
      const wrap=++revision>1;
      return {ref:'s'+revision,text:'uid=1_0 table "Review"\n  uid=1_1 row "Group B"'+
        (wrap?'\n    uid=1_4 generic':'')+'\n      uid=1_2 button "Open"'};
    }
  });
  await actor.ready();
  await actor.act(task);
  assert.equal(events.filter(e=>e==='click').length,1);
});
