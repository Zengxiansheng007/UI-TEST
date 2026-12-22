'use strict';
// Controlled public adapter boundary. The fixture never opens a browser.
const {runChromeCase,runChromeStep}=require('../scripts/chrome_step.cjs');
const path=require('node:path'), fs=require('node:fs/promises'), os=require('node:os');
const {createHash}=require('node:crypto');
const binding={url:'http://127.0.0.1:8123/',timeOrigin:100,pageId:1,targetId:'one-tab'};
const id='T-02';
const names=['送审','审核','发送'];
const stages=['草稿','待审核','已审核','已发送'];
const field=(key,text)=>({selector:'#'+key,text});
function step(name,i){
  return {step_id:'w'+i,action:'click',intent:name,expected_result:stages[i+1],max_actions:1,
    risk_level:'r2-ui-write-test',target:{strategy:'snapshot',role:'button',name,selector:'#button'+i},
    write_guard:{object:field('id',id),content:field('body','A\nB'),audience:field('who','甲'),
      permission:field('allowed','允许'),state:{...field('state',stages[i]),after:stages[i+1]},
      records:field('records'+i,'无'),...(!i && {display:field('preview','A\nB')})},
    verify:{write:{level:'accepted',allow_receipt_only:true},
      response:{origin:binding.url.slice(0,-1),method:'POST',pathname:'/write/'+i,timeoutMs:500,
        object:{source:'json',key:'id',value:id},business:{key:'accepted',value:true}}}};
}
async function sample(mode='valid',reserved,exercise){
  const root=await fs.mkdtemp(path.join(os.tmpdir(),'chain-'));
  const output=reserved??path.join(root,'run');
  try {
    if (!reserved) await fs.mkdir(output);
    const steps=names.map(step);
    if(mode==='link-visual') steps[0].evidence_required='original-page';
    if(mode.startsWith('single-')){
      steps.length=1;
      delete steps[0].write_guard;
    }
    const plan={run_id:'run',case_id:'case',branch_id:'primary',attempt_ref:'1',approval_ref:'current',
      target_url:binding.url,steps,...(mode==='stop'&&{stopped_before:'w1'})};
    if (['mixed','ordinary','unsafeRead','unguardedWrite'].includes(mode)) {
      const read=(step_id,text,display_only=false)=>({step_id,action:'read',intent:'核对状态',expected_result:text,
        target:{strategy:'snapshot',role:'heading',selector:'#heading',name:'详情'},display_only,
        verify:{visible:{selector:'#preview',text}}});
      delete steps[0].write_guard.display;
      if(mode==='unguardedWrite')delete steps[2].write_guard;
      steps.unshift(read('start','AB'));
      if(mode!=='ordinary'){
        plan.read_guard={selector:'#id',text:id};
        steps.splice(2,0,read('preview','A B',mode!=='unsafeRead'));
      }
      steps.push(read('end','AB'));
    }
    if(mode.startsWith('row')){
      steps[2].target={strategy:'row',role:'button',name:'发送',source:'本次审核',scope:'已审核',
        fields:[{column:'编号',expected:mode==='row-other'?'T-01':id},{column:'主题'},{column:'状态',expected:'已审核'}]};
    }
    if(mode.startsWith('single-batch')){
      const prior={...plan,packet_id:'before',case_id:'first',depends_on:[],steps:[{step_id:'check',action:'read'}]};
      const later={...plan,packet_id:'later',depends_on:['before']};
      plan.cases=[prior,later];
      delete plan.steps;
    }
    if (mode==='link-pending') steps[0].verify.visible={selector:'#state',text:id+' 已送审',require_change:true};
    if(mode.startsWith('link')){
      const meta={attempt_ref:'1',branch_id:'main',approval_ref:'current',target_url:binding.url,case_version:'1',
        session_guard:field('signed','创建人'),depends_on:[]};
      const linked_call={packet_id:'pb',resume_step:'w2',object:field('id',id),
        state:{...field('state','待审核'),after:'已审核'},permission:{...field('allowed','允许'),after:'允许'}};
      plan.cases=[{...meta,packet_id:'pa',case_id:'A',steps:[steps[0],steps[2]],linked_call},
        {...meta,packet_id:'pb',case_id:'B',steps:[steps[1]]}];
      for(const k of ['case_id','branch_id','attempt_ref','steps'])delete plan[k];
    }
    const raw=reserved?await fs.readFile(path.join(output,'chrome-plan.json')):JSON.stringify(plan);
    const plan_sha256=createHash('sha256').update(raw).digest('hex');
    const approval=path.join(output,'.chrome-plan-approval.json');
    if (!reserved) await fs.writeFile(path.join(output,'chrome-plan.json'),raw);
    if (!reserved) await fs.writeFile(approval,JSON.stringify({run_id:'run',approval_ref:'current',plan_sha256}));
    const clicks=[];
    let index=0;
    const values={'#signed':'创建人','#id':id,'#body':'A\nB','#who':'甲','#allowed':'允许','#state':'草稿',
      '#records0':'无','#records1':'无','#records2':'无','#preview':'AB'};
    const bound={binding,capturePage:require('./page_sample.cjs').capturePage,
      async assertBefore({selector,before_text}){
        return {selector,actual:before_text,verification_actor:'playwright'};
      },async assertCurrent(){},async assertTarget(){return true;},
      async actionCandidates(){
        const source=[id,'会议','已审核'];
        const rows=[['T-01','会议','已审核'],source];
        if(mode==='row-shift' && snapshot>2 && this.checked)rows.reverse();
        const result={scope:'已审核',source,rows,candidates:rows.map((v,owner)=>({
          name:'发送',hit:true,owner,association:'same-row',ownerName:v.join(' ')+' 发送'}))};
        return result;
      },
      async writeSnapshot(fields){this.checked=!!fields.prior_1;return Object.fromEntries(Object.entries(fields).map(([k,sel])=>[k,values[sel]]));},
      async watchFeedback(){
        if(mode==='late' && clicks.length===1)values['#allowed']='禁止';
      },
      beginSignals(step){return ()=>({signals:[],coverage:{script:'page',network:step.verify.response?'object':'status-only'},elapsed_ms:12});},
      async begin({response,visible}){
        if(mode==='link-pending' && visible) return {async cancel(){},async finish(){
          const doc={url:binding.url,timeOrigin:binding.timeOrigin};
          return {binding,document:{before:doc,after:doc},verification_actor:'playwright',actual_result:visible.text,
            page_result:{status:'passed',selector:visible.selector,actual:visible.text,baseline:{state:'visible',actual:id+' 草稿'}},
            interface_result:{...response,status:'insufficient',events:[{transport:'pending',start_ms:2}]}};
        }};
        if(visible) return {async cancel(){},async finish(){
          const status=visible.text==='AB'?'passed':'failed';
          return {binding,verification_actor:'playwright',actual_result:'AB',status,
            page_result:{selector:visible.selector,status,actual:'AB',expected:visible.text,
              ...(status==='failed'&&{cause:'mismatch'})},interface_result:{status:'not-required'}};
        }};
        return {async cancel(){},async finish(){
          const event={start_ms:1,response_ms:2,end_ms:3,http_status:200,transport:'finished',accepted:true};
          const doc={url:binding.url,timeOrigin:binding.timeOrigin};
          return {binding,document:{before:doc,after:doc},verification_actor:'playwright',actual_result:'已受理',
            page_result:{status:'not-required'},timing:{dispatch_ms:0,action_return_ms:4},
            interface_result:{...response,status:'passed',actual:true,field:'accepted',response_object:id,
              matches:1,http_status:200,events:[event]}};
        }};
      }};
    let snapshot=0;
    async function call(tool,args){
      if(tool==='take_snapshot'){
        index=clicks.length;
        if(index===1){
          if(mode==='audience')values['#who']='乙';
          if(mode==='rollback')values['#state']='草稿';
          if(mode==='expired')await fs.writeFile(approval,'{}');
          if(mode==='revoked')values['#allowed']='禁止';
          if(mode==='lost')values['#records0']='无';
        }
        if(mode.startsWith('row')&&index===2)return {ref:'snap'+(++snapshot),text:
          'uid=11 row "T-01 会议 已审核 发送"\n  uid=12 button "发送"\nuid=13 row "T-02 会议 已审核 发送"\n  uid=14 button "发送"'};
        return {ref:'snap'+(++snapshot),text:'uid=17 heading "详情"\nuid='+index+' button "'+names[index]+'"'};
      }
      clicks.push(names[index]);
      if(mode==='link-user'&&index===0)values['#signed']='另一人';
      if(mode==='link-revoke'&&index===1)values['#allowed']='禁止';
      values['#state']=mode==='cached'?'草稿':stages[index+1];
      values['#records'+index]=mode==='double'?id+'\n'+id:mode==='other'?'T-03':id;
      if(mode.startsWith('single-'))throw Error('lost');
      return {ref:'act'+index};
    }
    const options={reviewPage:require('./page_sample.cjs').reviewPage,output,plan_sha256,bound,plan,tools:['click','take_snapshot'],call};
    if(mode.startsWith('single-batch')){
      options.caseIndex=2;
      if(mode.endsWith('-ready')){
        const {case_id,attempt_ref,branch_id,packet_id}=plan.cases[0];
        const identity={case_id,attempt_ref,branch_id};
        await fs.writeFile(path.join(output,'.batch-start.json'),JSON.stringify({run_id:plan.run_id,plan_sha256}));
        const at='2026-12-13T10:00:00Z';
        const proof={...identity,packet_id,login_verified:true,login_retained:true,current:{...binding,windowId:1},
          started_at:at,ended_at:at,actions_started_at:at,actions_ended_at:at};
        const result={...identity,binding,steps:[{step_id:'check',status:'passed',action_receipt_ref:'snap',
          readback:{binding,verification_actor:'playwright'}}]};
        await fs.writeFile(path.join(output,'transfer-1.json'),JSON.stringify({proof,result}));
      }
      try {
        if(mode.startsWith('single-batch-step'))await runChromeStep({...options,step:steps[0]});
        else await runChromeCase(options);
      } catch(error) {return {clicks,reason:error.message};}
      return {clicks};
    }
    if(mode.startsWith('link')){
      options.caseIndex=mode==='link-direct'?2:1;
      if (exercise) return await exercise({plan,options,values,clicks,approval,root});
      return {plan,result:await runChromeCase(options),clicks};
    }
    if(mode==='single-unbound')
      return {clicks,result:await runChromeStep({bound,step:steps[0],call,tools:options.tools})};
    const result=mode==='standalone'?await runChromeStep({...options,step:steps[0]}):await runChromeCase(options);
    if(mode.startsWith('single-')){
      clicks.length=0;
      const again=mode==='single-step'?await runChromeStep({...options,step:steps[0]}):
        (await runChromeCase(options)).steps[0];
      return {result,again,clicks};
    }
    if(mode==='reuse'){
      Object.assign(values,{'#state':'草稿','#records0':'无'});
      clicks.length=0;
      return {plan,result:await runChromeCase(options),clicks};
    }
    return {plan,result,clicks};
  } finally {await fs.rm(root,{recursive:true,force:true});}
}
module.exports={sample};
if(require.main===module)sample(process.argv[2],process.argv[3]).then(x=>console.log(JSON.stringify(x)));
