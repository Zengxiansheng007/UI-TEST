"""Replay the same-row lookup without interpreting a displayed time as a stable ID."""


def _context(row):
    return {k: row.get(k) for k in ('run_id', 'request_sha256', 'plan_sha256', 'binding', 'stage', 'object_ref')}


def _text(item):
    return isinstance(item, str) and bool(item.strip())


def _signature(row):
    return {key: row.get(key) for key in ('title', 'type', 'source', 'published', 'region')}


def track(previous, row, target, stable, title, queries):
    context = _context(row)
    if (not all(_text(x) for x in (stable, title, context['run_id'], context['request_sha256'],
                                   context['plan_sha256'], context['object_ref']))
            or not context['binding'] or context['stage'] not in ('midscene', 'explore-chrome') or type(row.get('sequence')) is not int):
        return None
    hits = [q for q in queries if q['title'] == title]
    if not hits or any(q['ids'] != [stable] or len(q['rows']) != 1 for q in hits):
        return None
    record = _signature(hits[0]['rows'][0])
    if (not all(map(_text, record.values())) or record['title'] != title
            or any(_signature(q['rows'][0]) != record for q in hits)):
        return None
    if target['effect'] == 'create':
        if previous or title != context['object_ref']:
            return None
    else:
        if (target['effect'] != 'edit' or not previous or previous['id'] != stable or previous['scope'] != context
                or previous['sequence'] >= row['sequence'] or dict(previous['record'], title=title) != record):
            return None
        change = target.get('rename')
        old = previous['record']['title']
        if change and (not _text(change.get('from')) or not _text(change.get('to')) or old.count(change['from']) != 1):
            return None
        if title != (old.replace(change['from'], change['to']) if change else old):
            return None
    return dict(id=stable, scope=context, record=record, sequence=row['sequence'])


def linked(prior, current, query, proof, stable):
    chrome = current['stage'] == 'explore-chrome'
    actor = 'codex' if chrome else 'midscene'
    operation = 'chrome-devtools-mcp' if chrome else 'midscene'
    if (not prior or not query or not isinstance(proof, dict) or prior['id'] != stable
            or not prior['scope'] == _context(current) == _context(query)
            or not prior['sequence'] < query['sequence'] < current['sequence'] or query.get('stop') or query.get('write')
            or not _text(proof.get('step_id')) or proof['step_id'] != query['step_id']
            or query.get('native_readback', {}).get('verification_actor') != actor
            or not _text(proof.get('operation_ref'))):
        return False
    title = prior['record']['title']
    if not any(a.get('dispatched') is True and a['evidence']['actor'] == operation
               and a['evidence']['receipt']['ref'] == proof['operation_ref'] for a in query['actions']):
        return False
    if not any(c['phase'] == 'after' and c['actor'] == actor and c['passed'] is True
               and c['actual'] == title and (c.get('kind') == 'native' if chrome else c['expected'] == title) for c in query['checks']):
        return False
    return True


def selected(prior, current, query, fields, stable):
    identity = fields.get('identity') or {}
    proof = identity.get('selection')
    if not linked(prior, current, query, proof, stable) or proof.get('run_id') != current['run_id']:
        return False
    title = prior['record']['title']
    ids, rows = proof.get('ids'), proof.get('rows')
    if (fields['object']['actual'] != title or not _text(identity.get('actual'))
            or ' '.join(identity['actual'].split()) != prior['record']['published']
            or proof.get('complete') is not True or not isinstance(ids, list) or not isinstance(rows, list)
            or not all(map(_text, ids)) or len(set(ids)) != len(ids) or len(ids) != len(rows)):
        return False
    return rows.count(prior['record']) == 1 and ids[rows.index(prior['record'])] == stable
