const assert = require('node:assert/strict');
const test = require('node:test');
const {runChromeStep} = require('../scripts/chrome_step.cjs');

const step = {step_id:'choose',action:'select',risk_level:'r0-read-only',target:{heading:'Dropdown'},
  value:'Option 2',verify:{control:{value:'2'}}};
const heading = '  uid=1_1 heading "Dropdown" level="2"\n';
const combo = '  uid=1_2 combobox expandable haspopup="menu" value="Option 1"\n';
const option = '    uid=1_4 option "Option 2" value="Option 2"\n';
const candidate = {selector:'section > select',enabled:true,options:1};

async function selection({text=heading+combo+option,candidates=[candidate],label,selected='Option 2',value='2'}={}) {
  const calls = [];
  const bound = {
    binding:{pageId:7},
    async assertCurrent() {},
    async selectionCandidates() { return candidates; },
    async begin(spec) {
      assert.equal(spec.control.selector,candidate.selector);
      return {
        async cancel() {},
        async finish() {
          return {binding:this.binding,verification_actor:'playwright',status:'blocked',
            actual_result:'字段关联未核实',control:{selector:candidate.selector,role:'combobox',label:null,
              state:{selected:[selected]},gap:'字段关联未核实'},
            control_result:{status:value==='2'?'passed':'failed',actual:{selector:candidate.selector,value}}};
        },
      };
    },
  };
  const call = async (name,args) => {
    calls.push({name,args});
    return {ref:'call-'+calls.length,text};
  };
  const verify = {control:{value:'2',...(label && {label})}};
  const row = await runChromeStep({step:{...step,verify},bound,call,tools:['take_snapshot','fill']});
  return {row,calls};
}

test('one native selection uses the latest UID, preserves the label gap and checks both text and value', async () => {
  const {row,calls} = await selection();
  assert.equal(row.status,'passed',row.reason);
  assert.deepEqual(calls,[{name:'take_snapshot',args:{pageId:7}},
    {name:'fill',args:{pageId:7,uid:'1_2',value:'Option 2'}}]);
  assert.equal(row.readback.selection_result.status,'passed');
  assert.equal(row.readback.label_result.status,'missing');
  assert.match(row.readback.actual_result,/Option 2.*2.*缺/);
});

test('the required associated label is judged separately even when value selection passed', async () => {
  const {row} = await selection({label:'Dropdown'});
  assert.equal(row.status,'failed');
  assert.equal(row.readback.selection_result.status,'passed');
  assert.equal(row.readback.label_result.status,'failed');
  assert.match(row.reason,/必验/);
});

test('a different selected text or actual value cannot satisfy the approved result', async () => {
  for (const outcome of [{selected:'Option 1'},{value:'1'}]) {
    const {row} = await selection(outcome);
    assert.equal(row.status,'failed');
    assert.equal(row.readback.selection_result.status,'failed');
  }
});

test('ambiguous controls and an option outside the intended menu produce zero selections', async () => {
  for (const options of [{text:heading+combo+option+combo.replace('1_2','1_6')+option,
                         candidates:[candidate,{...candidate,selector:'aside > select'}]},
                        {text:heading+combo+'  uid=1_5 button "Other"\n'+option},
                        {text:heading+combo+'  uid=1_6 heading "Other"\n'+option},
                        {candidates:[candidate,candidate]},
                        {candidates:[{...candidate,enabled:false}]},
                        {candidates:[{...candidate,options:0}]}]) {
    const {row,calls} = await selection(options);
    assert.equal(row.status,'blocked');
    assert.equal(row.selection_evidence.heading,'Dropdown');
    assert.deepEqual(calls.map(c => c.name),['take_snapshot']);
  }
});
