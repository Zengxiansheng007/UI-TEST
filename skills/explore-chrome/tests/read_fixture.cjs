// Controlled adapter fixture. No browser, page or network access.
const {runChromeCase} = require('../scripts/chrome_step.cjs');

async function sample(scenario,output,caseIndex) {
  const binding = {pageId:7,targetId:'one',url:'http://127.0.0.1:8021/',timeOrigin:100};
  if (caseIndex===2) Object.assign(binding,{pageId:8,targetId:'two'});
  const plan = {
    case_id:'check',branch_id:'main',attempt_ref:'1',target_url:binding.url,
    read_guard:{selector:'#id',text:'T-02'},
    steps:['title','format','details'].map((id,i) => ({
      step_id:id,action:'read',intent:'Read '+id,expected_result:'Expected '+id,display_only:i===1,
      target:{strategy:'snapshot',selector:'#'+id,role:'button',name:id},
      verify:{visible:{selector:'#'+id,text:'Expected '+id}}
    }))
  };
  if (scenario === 'early') plan.stopped_before = 'title';
  if (scenario === 'stop' || scenario === 'stop-pass') plan.stopped_before = 'details';
  if (scenario.startsWith('view-')) {
    plan.steps[1].presentation={readable:true,stored:{selector:'#original',value:'Expected format'},
      selection:{selector:'#channel',label:'Inbox',value:'station'}};
  }
  const actions = [];
  let checks = 0;
  const bound = {
    binding,async assertCurrent(){},async assertTarget(){return true;},
    async assertBefore({selector,before_text}) {
      if (scenario==='wrong') throw Object.assign(new Error('E_CHROME_PRECONDITION'),{actual:'T-01'});
      if (scenario==='lost' && ++checks===5) throw new Error('E_CHROME_PRECONDITION');
      return {selector,actual:before_text,verification_actor:'playwright'};
    },
    async presentation(visible,request) {
      const mode=scenario.slice(5);
      return {selector:visible.selector,text:'Expected format',at_ms:11,rectangles:2,
        obscured:+(mode==='cover'),transparent:+(mode==='transparent'),clipped:+(mode==='clip'),
        stored:{selector:'#original',value:mode==='storage'?'other':'Expected format'},
        selection:{selector:'#channel',label:'Inbox',value:mode==='code'?'broadcast':'station'}};
    },
    async begin({visible:{selector,text}}) {
      return {
        async cancel(){},async finish() {
          const fail = scenario==='end' ? selector==='#details' : !scenario.startsWith('view-') && !['pass','stop-pass'].includes(scenario) && selector==='#format';
          const actual = fail ? 'Actual '+selector : text;
          const status = fail ? 'failed' : 'passed';
          const page_result = {selector,status,actual,...(fail && {cause:'mismatch',expected:text})};
          return {status,page_result,actual_result:actual,binding,verification_actor:'playwright',
            interface_result:{status:'not-required'}};
        }
      };
    }
  };
  async function call(name,{selector}) {
    if (name!=='take_snapshot') throw new Error('Unexpected action');
    actions.push(selector);
    return {ref:(caseIndex===2?'later-':'snap-')+actions.length,text:'uid=1_'+actions.length+' button "'+selector.slice(1)+'"'};
  }
  const tools = [{name:'take_snapshot',inputSchema:{properties:{selector:{}}}}];
  if (output) {
    // Inject channel stimuli only. The real adapter must perform every read.
    const {readFileSync}=require('node:fs'),{join}=require('node:path');
    const raw=readFileSync(join(output,'chrome-plan.json'));
    const approved=JSON.parse(raw);
    const signals=JSON.parse(readFileSync(0,'utf8'));
    bound.watchFeedback=async step=>{
      const data=signals[step.step_id]?.feedback;
      if (data) return {mark:async()=>{},close:async()=>data};
    };
    bound.beginSignals=step=>{
      const data=signals[step.step_id]?.technical;
      if(data) return ()=>data;
    };
    const plan_sha256=require('node:crypto').createHash('sha256').update(raw).digest('hex');
    return runChromeCase({plan:approved,output,plan_sha256,bound,call,tools,caseIndex});
  }
  return {plan,receipt:await runChromeCase({plan,bound,call,tools}),actions};
}

if (require.main===module) {
  sample(process.argv[2],process.argv[3],process.argv[4] && Number(process.argv[4])).then(result=>console.log(JSON.stringify(result)));
}
module.exports = {sample};
