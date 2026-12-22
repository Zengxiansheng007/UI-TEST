'use strict';
// Scripted boundary double. No browser, model, application, credentials or transport.
const fs=require('node:fs'), path=require('node:path'), {EventEmitter}=require('node:events');
const {runInteractive}=require('../scripts/interactive.cjs');
const {png}=require('../../explore-chrome/tests/page_sample.cjs');
const [dir,fault]=process.argv.slice(2);
const handoff=JSON.parse(fs.readFileSync(path.join(dir,'interactive-reservation.json')));
const url='https://example.invalid/', page=new EventEmitter(), name='林沐 · 试验任务 007 · 张**';
const secret=require('node:crypto').randomUUID();
let invalid=false,prepared=0,timeouts=0;
function withdraw(){
  const {checkConsent}=require('../../explore/scripts/first_consent.cjs');
  const {task_id,decisions}=handoff.model_decision;
  checkConsent({outputRoot:handoff.project,consent:{task_id,instruction:{
    mode:'change',action:'revoke',id:decisions[0].project_ref,ref:'changed',source:'user',text:'Stop this read'}}});
}
if (fault==='withdrawn') withdraw();
let current={...handoff.scope.poc},surface='business',captures=0,reviewed=0,read=0,actions=0;
const frame={page:()=>page,evaluate:()=>({width:120,height:120,origin:1})};
Object.assign(page,{frames:()=>[],mainFrame:()=>frame,isClosed:()=>false,url:()=>url,
  screenshot:()=>{
    captures++;
    if(fault==='unreviewed-disk') throw Object.assign(Error('disk'),{code:'ENOSPC'});
    return png;
  }});
const locator={page:()=>page,count:()=>1,isVisible:()=>true,innerText:()=>fault==='read-secret'?secret:name};
runInteractive({handoff,runner:handoff.runner,approvedSha256:handoff.request_sha256,page,
  validatePage:()=>{if (!invalid) return true; invalid=false;return false;},guard:()=>true,read:()=>{read++;return [{id:'seen',kind:'text',label:'审核人',
    locator,expected:name,private:true}];},
  reviewPage:fault.startsWith('unreviewed')?undefined:({image})=>{reviewed++;return {...image,readable:true,context:'Synthetic'};},
  prepareStep:()=>{
    prepared++;
    if (fault==='during-prepare') withdraw();
    if (fault==='transient') invalid=true;
    if (fault==='production') current.environment='production';
    if (fault==='other') current.system='other';
    if (fault==='unknown') current.source='unknown';
    if (fault==='non-poc') current=null;
    if (fault==='recovery') surface='credentials';
  },
  currentPoc:()=>{
    if (prepared && ['slow-once','slow-twice','withdraw-slow','leave-slow'].includes(fault)) {
      if (!timeouts || fault==='slow-twice') {
        timeouts++;
        if (fault==='withdraw-slow') withdraw();
        if (fault==='leave-slow') page.url=()=>'https://wrong.invalid/';
        throw Object.assign(new Error(secret),{name:'TimeoutError'});
      }
    }
    return {poc:current,surface};
  },
  credentialFree:value=>!JSON.stringify(value).includes(secret),
  prepareAction:()=>{actions++;},
}).then(end=>{
  const raw=fs.readFileSync(path.join(dir,'interactive-01.json'),'utf8'), row=JSON.parse(raw);
  console.log(JSON.stringify({captures,reviewed,read,actions,prepared,timeouts,stop:end.stop,unsafe:raw.includes(secret),
    original:row.checks[0]?.actual===name,missing:!!row.images[0]?.missing_reason}));
});
