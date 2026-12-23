const test=require('node:test');
const assert=require('node:assert/strict');
const {track,selected}=require('../scripts/visible_identity.cjs');
function fixture(){
  const page={run_id:'now',request_sha256:'packet',plan_sha256:'plan',binding:{site:'same'},stage:'midscene',object_ref:'first'};
  const t={object:'item',effect:'create'};
  const head={...page,step_id:'create',sequence:1};
  const data={title:'first',type:'type',region:'region',source:'src',published:'10:02'};
  const proof=(title)=>({queries:[{title,ids:['123'],rows:[{...data,title}]}]});
  const old=track(null,head,t,'123','first',proof('first'));
  const latest=track(old,{...head,sequence:3,step_id:'edit'},{...t,effect:'edit',rename:{from:'first',to:'changed'}},'123','changed',proof('changed'));
  const current={...page,sequence:7,step_id:'delete'};
  const q={...page,sequence:5,step_id:'lookup',native_readback:{verification_actor:'midscene'},
      checks:[{phase:'after',actor:'midscene',passed:true,actual:'changed',expected:'changed'}],
      actions:[{dispatched:true,evidence:{actor:'midscene',receipt:{ref:'actual-query'}}}]};
  const link={step_id:'lookup',operation_ref:'actual-query',run_id:'now',ids:['123'],complete:true,rows:[{...data,title:'changed'}]};
  const fields={object:{actual:'changed'},identity:{actual:'10:02',selection:link}};
  const args=[latest,current,q,fields,'123'];
  return {args,old,latest,current,q,link,fields};
}
test('current same-page lookup links a renamed row to its own creation ID',()=>{
  assert.equal(selected(...fixture().args),true);
});
for(const fault of ['project','old-run','same-minute-peer','wrong-id','crossed-rename','missing-create','missing-action','ambiguous','not-native','missing-lookup','wrong-visible']){
  test('reject deletion with '+fault,()=>{
    const {args,current,link,q,fields}=fixture();
    if(fault==='project')current.binding={site:'other'};
    if(fault==='old-run')q.run_id='other';
    if(fault==='same-minute-peer')link.rows[0].source='other';
    if(fault==='wrong-id')link.ids[0]='321';
    if(fault==='crossed-rename')fields.object.actual='other';
    if(fault==='missing-create')args[0]=null;
    if(fault==='missing-action')q.actions=[];
    if(fault==='ambiguous'){link.rows.push({...link.rows[0]});link.ids.push('456');}
    if(fault==='not-native')q.native_readback.verification_actor='playwright';
    if(fault==='missing-lookup')args[2]=null;
    if(fault==='wrong-visible')fields.identity.actual='10:03';
    assert.equal(selected(...args),false);
  });
}
