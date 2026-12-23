"""Replay stable row identity without treating changed display order as a mutation."""


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _paired(query):
    return (isinstance(query, dict) and isinstance(query.get("ids"), list)
            and isinstance(query.get("rows"), list) and all(map(_text, query["ids"]))
            and len(set(query["ids"])) == len(query["ids"]) == len(query["rows"]))


def valid_peers(query, stable, prior, expected):
    return (_text(stable) and _text(prior) and _paired(query) and query.get("complete") is True
            and query.get("title") == prior and stable not in query["ids"]
            and all(isinstance(row, dict) and row.get("title") == prior
                    and all(_text(row.get(key)) for key in ("source", "type", "region", "published"))
                    and any(_text(expected.get(k)) and row[k] != expected[k] for k in ("source", "type", "region"))
                    for row in query["rows"]))


def same_peers(before, after):
    if not _paired(before) or not _paired(after):
        return False
    return dict(zip(before["ids"], before["rows"])) == dict(zip(after["ids"], after["rows"]))
