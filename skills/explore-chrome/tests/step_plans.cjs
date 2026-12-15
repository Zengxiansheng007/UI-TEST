'use strict';
// The CLI must approve these same steps before the controlled adapter runs.
const target = {strategy:'row',role:'button',name:'发布',scope:'待发布',source:'创建回读',
  fields:[{column:'编号'},{column:'名称'},{column:'状态',expected:'可用'}]};
const query = {step_id:'find',intent:'找本次记录',action:'click',risk_level:'r2-ui-write-test',
  target:{strategy:'query',scope:'筛选',field:'名称',name:'检索',result:target},
  allowed_actions:['fill','check','click','wait'],max_actions:1,expected_result:'已刷新',
  verify:{query:{text:'当前 {value}',timeoutMs:100}}};
const open = {step_id:'open',intent:'打开发布',action:'click',risk_level:'r2-ui-write-test',target,
  from_step:'find',allowed_actions:['click','inspect'],max_actions:1,expected_result:'确认前停',
  verify:{dialog:{column:'编号',text:'确认发布 {value}？',timeoutMs:100}}};

const send = {...open,step_id:'send',intent:'立即发布',expected_result:'只核实受理',
  allowed_actions:['click'],verify:{
    write:{level:'accepted',allow_receipt_only:true},
    visible:{selector:'#notice',text:'M-7 已受理',require_change:true},
    response:{origin:'http://127.0.0.1:8442',pathname:'/accept',method:'POST',
      object:{source:'json',key:'id',value:'M-7'},business:{key:'accepted',value:true}}}};
const read = {step_id:'feedback',action:'read',intent:'只读反馈',expected_result:'记录反馈',
  from_step:'send',risk_level:'r0-read-only',target:{strategy:'snapshot',selector:'h1',role:'heading',name:'发布列表'},
  verify:{visible:{selector:'#notice',text:'M-7 已受理'}}};

module.exports={query,open,send,read};
if (require.main===module)
  process.stdout.write(JSON.stringify({query:[query,open],feedback:[query,send,read]}));
