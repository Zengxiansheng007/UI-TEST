'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const {recordBusinessData}=require('../scripts/interactive.cjs');
const poc={stopped:()=>false},host={credentialFree:()=>true};
const step={step_id:'write-title'};
const fill={id:'name',kind:'fill',value_ref:'item.name',disposition:'dispatched',
  dispatched:true,evidence:{receipt:{ref:'fixture.json'}}};

async function sample(data,{action={},scope=poc,adapter=host,spec=step,input='Sample'}={}) {
  const row={...fill,...action};
  await recordBusinessData(scope,adapter,spec,row,input,{business_data:data});
  return row.business_data;
}

test('use only the visible value confirmed after dispatch, preserving original text',async()=>{
  for (const input of ['', '  test\nnext  ', '****', 'Sample']) {
    assert.deepEqual(await sample({标题:input},{input}),{标题:input});
    assert.deepEqual(await sample({内容:input},{input,action:{kind:'type_text'}}),{内容:input});
  }
  for (const value of [0,false,1.25,'']) {
    assert.deepEqual(await sample({选项:value},{action:{kind:'click'}}),{选项:value});
  }
  assert.deepEqual(await sample({},{action:{kind:'press_key'}}),{});
  for (const data of [undefined,{},null,[],{标题:'unused'},{标题:'Sample',补充:'unused'},{标题:['Sample']},
                      {密码:'Sample'},{'':'Sample'}]) assert.equal(await sample(data),undefined);
});

test('ignore unapproved, hidden, uncertain or unverified data without exposing it',async()=>{
  const data={标题:'Sample'};
  for (const options of [{scope:null},{scope:{stopped:()=>true}},{spec:{credential_entry:true}},
    {spec:{step_id:'AUTH'}},{action:{secret:true}},{action:{value_ref:'Credential:first'}},
    {action:{value_ref:'item.secret'}},{action:{disposition:'unknown'}},{action:{dispatched:false}},
    {action:{evidence:null}},{action:{kind:'hover'}},{input:null},{adapter:{credentialFree:()=>false}},
    {adapter:{credentialFree:()=>{throw Error('local inspection unavailable');}}}])
    assert.equal(await sample(data,options),undefined);
  for (const value of [Infinity,NaN,null,{},[]])
    assert.equal(await sample({选项:value},{action:{kind:'click'}}),undefined);
});

test('credential labels stay out of action originals even with a permissive adapter',async()=>{
  for (const label of ['登录账号','帐号','用户名','登录名','令牌','密钥','恢复码','备份码','登录口令','认证代码',
    'API Key','api_key','recovery_code','recoveryCode','backup-code','auth.code','one_time_code',
    'session id','user_name','account','Cookie','passcode','OTP','otpCode','smsOtp','TOTPCode','PIN']) {
    assert.equal(await sample({[label]:'Sample'}),undefined,label);
    assert.equal(await sample({[label]:false},{action:{kind:'click'}}),undefined,label);
    assert.equal(await sample({标题:'Sample'},{action:{value_ref:'item.'+label}}),undefined,label);
  }
  const input='  显示名称 **\n恢复码说明  ';
  for (const label of ['测试人员显示名称','业务编号','登录提示文案','恢复时间','hotpot','author']) {
    assert.deepEqual(await sample({[label]:input},{input}),{[label]:input});
  }
});
