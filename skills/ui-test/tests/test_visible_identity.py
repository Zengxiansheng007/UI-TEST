import pytest


def test_selection_requires_the_original_object_and_its_current_lookup():
    from ui_test_core.visible_identity import track, selected
    context = dict(run_id='r', request_sha256='packet', plan_sha256='p', binding={'site':'current'},
                   stage='midscene', object_ref='A')
    initial = dict(title='A', type='type', source='src', region='here', published='09:10')
    changed = dict(initial, title='B')
    def queries(record):
        return [dict(rows=[record], ids=['42'], title=record['title'])]
    prior = track(None, dict(context, sequence=1), dict(effect='create'), '42', 'A', queries(initial))
    target = dict(effect='edit', rename={'from':'A','to':'B'})
    assert track(None, dict(context, sequence=3), target, '42', 'B', queries(changed)) is None
    assert track(prior, dict(context, sequence=3), target, '42', 'B', queries(dict(changed,source='other'))) is None
    assert track(prior, dict(context, sequence=3), target, '42', 'C', queries(dict(changed,title='C'))) is None
    latest = track(prior, dict(context, sequence=3), target, '42', 'B', queries(changed))
    q = dict(context, sequence=5, step_id='q', native_readback={'verification_actor':'midscene'},
             actions=[dict(dispatched=True, evidence={'actor':'midscene','receipt':{'ref':'query'}})],
             checks=[dict(phase='after',actor='midscene',passed=True,actual='B',expected='B')])
    selection = dict(step_id='q', operation_ref='query', run_id='r', complete=True, ids=['42'], rows=[changed])
    def verify(record=latest, inquiry=q, link=selection, stable='42', visible='09:10'):
        fields = dict(object={'actual':'B'},identity={'actual':visible,'selection':link})
        return selected(record,dict(context,sequence=7),inquiry,fields,stable)
    assert verify()
    assert not verify(None)
    assert not verify(prior)
    assert not verify(inquiry=None)
    assert not verify(inquiry=dict(q,run_id='old'))
    assert not verify(inquiry=dict(q,binding={'site':'other'}))
    assert not verify(inquiry=dict(q,actions=[]))
    assert not verify(stable='24')
    assert not verify(visible='09:11')
    for change in [dict(ids=['24']),dict(complete=False),dict(operation_ref='wrong'),dict(rows=[dict(changed,type='other')]),
                   dict(rows=[changed,changed],ids=['42','24'])]:
        assert not verify(link=dict(selection,**change))
