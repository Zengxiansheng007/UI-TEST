const {submit,accepted,refused}=require('./write_sample.cjs');
const cases={
 noise:{signal:page=>page.emit('console',{type:()=>'warning',text:()=>'unrelated'})},
 pending:{signal:page=>page.emit('pageerror',new Error('T-02 sidebar'))},
 negative:{level:'rejected',checks:['unchanged'],body:{...refused,unchanged:true}},
 denied:{body:refused},
 missing:{body:null,feedback:'T-02 保存失败'},
 conflict:{repeats:2,duplicate:refused,feedback:'T-02 已受理'},
 partial:{checks:['attachments','audience'],body:{...accepted,attachments:false,audience:true}},
 server:{http:500,body:{}},
};
// Attribution samples include the durable local reservation before dispatch.
// Dedicated timing fixtures keep their original window.
submit({...cases[process.argv[2]],identity:{run_id:'technical',case_id:'SAVE',branch_id:'primary'},
  responseTimeout:1500}).then(sample=>console.log(JSON.stringify(sample)));
