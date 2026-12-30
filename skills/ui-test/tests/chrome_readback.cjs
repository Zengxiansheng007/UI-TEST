// Offline adapter boundary for the main Chrome handoff smoke test.
const {runChromeCase} = require('../../explore-chrome/scripts/chrome_step.cjs');
const [output,plan_sha256]=process.argv.slice(2);
const binding={pageId:1,targetId:'controlled-tab-id',timeOrigin:1000,url:'http://127.0.0.1:8442/'};
const bound={binding,async assertCurrent(){},async assertTarget(){return true;},
  async begin(){return {async finish(){
    return {binding,verification_actor:'playwright',status:'passed',actual_result:'fixture title',
      page_result:{selector:'#title',actual:'fixture title',status:'passed'}};
  }};}};
const call=async()=>({ref:'snapshot-only',text:'uid=1_1 heading "fixture title"'});
runChromeCase({output,plan_sha256,bound,call,tools:['take_snapshot']})
  .then(row=>console.log(JSON.stringify(row)));
