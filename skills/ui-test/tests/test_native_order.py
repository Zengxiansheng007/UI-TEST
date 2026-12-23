import pytest

@pytest.mark.parametrize('stage,actor',[('midscene','midscene'),('explore-chrome','codex')])
def test_native_first_return_preserves_the_observer_and_detects_conflict(stage,actor):
    policy=dict(heading='title',columns=['标题','时间','类型'],match=[2],edit=False,page=1,
                size=3,offset_minutes=480,tolerance_ms=60000,check_notice=False,filters={'state':['']})
    first=['Top','2026-01-01 12:05','Item']
    others=[['Second','2026-01-01 12:03','Item'],['Third','2026-01-01 12:01','Item']]
    facts=dict(before=others,after=[first,*others],page=1,size=3,filters={'state':''})
    check=dict(phase='after',kind='native',id='title',private=False,actor=actor,actual='Top')
    native=dict(verification_actor=actor,results=[dict(result_id='title',actual='Top')])
    row=dict(checks=[check],native_readback=native,stage=stage,object_ref='Top')
    from ui_test_core.display_order import compare, project_order
    result=dict(status='passed',verification_actor=actor,results=native['results'])
    project_order(dict(row,stop=None,display_order=facts),dict(display_order=policy),result)
    assert result['order_comparison']['assertions']['相对行序'] is True
    assert result['order_comparison']['assertions']['时间'] is None
    assert result['status']=='blocked'
    assert 'page_result' not in result
    assert compare(row,policy,facts)['相对行序'] is True
    assert compare(row,policy,dict(facts,after=[first,*reversed(others)]))['相对行序'] is False
    for mismatch in (dict(verification_actor='playwright'),dict(results=[]),dict(results=[dict(result_id='title',actual='Other')])):
        with pytest.raises(ValueError,match='ORDER_FACTS'):
            compare(dict(row,native_readback=dict(native,**mismatch)),policy,facts)
    assert compare(dict(row,checks=[]),policy,facts)['相对行序'] is None


def test_bound_order_keeps_one_required_business_heading_with_separate_technical_fields():
    from ui_test_core.display_order import allowed
    p = dict(heading="title", columns=["标题", "时间"], match=[], edit=False, page=1,
             size=3, offset_minutes=480, tolerance_ms=60000, check_notice=False, filters={})
    step = dict(actions=[], checks=["count", "title"], required_for_next=["title"], display_order=p,
                case_binding={"object_id": "A"}, result_checks=[dict(id="count", kind="technical"), dict(id="title")])
    scope = dict(poc=True)
    assert allowed(step, scope)
    assert not allowed(dict(step, case_binding=None), scope)
    assert not allowed(dict(step, checks=["title"]), scope)
    assert not allowed(dict(step, required_for_next=["count"]), scope)
    for kind in ("technical", "business", "diagnostic"):
        bad = [dict(id="count", kind=kind), dict(id="title", kind="technical" if kind=="technical" else "business")]
        assert not allowed(dict(step, result_checks=bad), scope)
