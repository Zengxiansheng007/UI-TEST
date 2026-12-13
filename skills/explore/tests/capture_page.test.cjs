'use strict';
const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'),os=require('node:os'),path=require('node:path');
const {runExplorationStage}=require('../scripts/exploration_stage.cjs');

test('approved model view remains separate from full pages, failed evidence never replaces a read',async t=>{
  const outputRoot=fs.mkdtempSync(path.join(os.tmpdir(),'page-'));
  t.after(()=>fs.rmSync(outputRoot,{recursive:true,force:true}));
  const captures=[];
  const page={context:()=>({}),frames:()=>[],screenshot:async options=>{
    captures.push(options.fullPage);
    return Buffer.alloc(0);
  },locator:()=>({count:async()=>1,isVisible:async()=>true,innerText:async()=> 'A7'})};
  class Adapter {
    constructor(p,options){assert.equal(options.screenshotShrinkFactor,1);assert.equal(p,page);}
    async aiQuery(){return 'A7';}
  }
  const read={step_id:'check',action:'Read ticket',target:'Ticket number',phase:'control',
    operation:'aiQuery',expect:{selector:'#ticket',text:'A7'}};
  const d=await runExplorationStage({outputRoot,runId:'full-page',page,PlaywrightAgent:Adapter,
    cases:[{id:'ticket',usesStagePage:true,steps:[read]}]});
  const [step]=JSON.parse(fs.readFileSync(d.observations)).cases[0].steps;
  assert.equal(step.readback.actual,'A7');
  assert.equal(step.images[0].full_page,true);
  assert.ok(captures.includes(true));
  assert.equal(step.images[0].object_ref,'Ticket number');
  assert.ok(step.images[0].requested_at);
  assert.ok(step.images[0].missing_reason);
  assert.ok(fs.readFileSync(d.report_html,'utf8').includes('整页待补'));
});
