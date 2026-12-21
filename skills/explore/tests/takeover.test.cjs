const test = require('node:test');
const assert = require('node:assert/strict');
const {runPageSteps} = require('../scripts/page_actions.cjs');

async function attempt(mode) {
  let expanded=false, clicks=0, calls=0;
  const saved=[], points=[], stops=[];
  const handle={
    isVisible:async()=>true,
    evaluate:async(fn,args)=>{
      if(expanded) return null;
      if(args.activate){clicks++; expanded=mode!=='final-failed';}
      return {label:'Options',closed:true,panel:'panel'};
    },
    dispose:async()=>{}
  };
  const page={locator:sel=>({
    count:async()=>sel==='#options' && mode==='ambiguous'?2:1,
    isVisible:async()=>expanded,elementHandle:async()=>handle
  })};
  class Agent { async aiTap() { calls++; if(mode==='unknown') expanded=true; throw Error(mode==='timeout'?'timeout':'blocked'); } }
  const takeover={permitted:true,step_id:'open',kind:'expand_details',risk:'low',selector:'#options',no_effect:{selector:'#panel',visible:false}};
  const first={step_id:'open',phase:'test',operation:'aiTap',action:'Expand Options',target:'Options',
    expect:{selector:'#panel',visible:true},takeover};
  if(mode==='missing') delete first.takeover;
  if(mode==='wrong-step') takeover.step_id='other';
  if(mode==='submit') takeover.kind='submit';
  if(mode==='write-unknown') first.write_state='unknown';
  const later={...first,step_id:'later',takeover:undefined};
  await runPageSteps({page,steps:[first,later],PlaywrightAgent:Agent,record:s=>saved.push(s),
    capture:async(p,s,m)=>{points.push(m.point);}, stop:(r,n)=>stops.push(n)});
  return {saved,points,stops,clicks,calls};
}
test('an authorized disclosure preserves first failure, takeover and independent final read',async()=>{
  const {saved,points,clicks,calls}=await attempt('allowed');
  assert.equal(clicks,1); assert.equal(calls,2);
  assert.deepEqual(points.slice(0,2),['blocked','final']);
  assert.equal(saved[0].first_attempt.action_actor,'midscene-substitute');
  assert.equal(saved[0].first_attempt.status,'blocked');
  assert.equal(saved[0].takeover.action_actor,'playwright');
  assert.equal(saved[0].readback.actual,true); assert.equal(saved[0].status,'passed');
});
for(const mode of ['missing','wrong-step','submit','unknown','write-unknown','ambiguous','timeout'])
  test('denies substitution and stops dependent step for '+mode,async()=>{
    const r=await attempt(mode); assert.equal(r.clicks,0); assert.equal(r.calls,1); assert.deepEqual(r.stops,['later']);
  });
test('failed independent final read never starts the next step',async()=>{
  const r=await attempt('final-failed'); assert.equal(r.clicks,1);
  assert.equal(r.saved[0].status,'failed'); assert.deepEqual(r.stops,['later']);
});
