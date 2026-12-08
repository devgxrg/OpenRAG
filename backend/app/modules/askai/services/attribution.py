# Citations are placed here, never by the LLM; any markers it writes are thrown away.
# Each sentence goes to its closest passage (plain argmax, no threshold) that also holds every number it states.
# No passage has them all: [?].
import re
from typing import Dict, List, Tuple

import numpy as np

from app.core.services import get_vector_store

UNSUPPORTED = "?"
_NUM = re.compile(r"\d+(?:[.,]\d+)*")
_MARK = re.compile(r"[ \t]*\[(?:\d+|\?)\]")
_ITEM = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+\S")
_PREFIX = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+|^\s*")
_SENT = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"“(*])")
_END = re.compile(r"[.!?:;]*\**$")  # marker goes before the full stop and closing bold


def _numbers(text: str) -> set:
    return {n.replace(",", "") for n in _NUM.findall(text)}


def _plan(lines: List[str]) -> List[Tuple]:
    # a table, or a run of list items too short to cite one by one ("- Govern"), gets one marker after it
    units, table, items = [], [], []

    def flush(rows):
        if rows:
            units.append(("block", rows[-1], None, "\n".join(lines[j] for j in rows)))
        rows.clear()

    for i, line in enumerate(lines + [""]):
        if line.lstrip().startswith("|"):
            flush(items)
            table.append(i)
            continue
        flush(table)
        body = line[_PREFIX.match(line).end():]
        if _ITEM.match(line) and len(body.split()) < 3:
            items.append(i)
            continue
        flush(items)
        if i < len(lines) and not line.lstrip().startswith("#") and len(body.split()) >= 3:
            units += [("sent", i, n, s) for n, s in enumerate(_SENT.split(body))]
    return units


def _source_for(text: str, vec, sources: List[Dict], pvecs) -> str:
    nums = _numbers(text)
    for i in np.argsort(-(pvecs @ vec)):
        if nums <= _numbers(sources[i]["full_content"]):
            return str(sources[i]["id"])
    return UNSUPPORTED


def _with_marker(text: str, c: str) -> str:
    end = _END.search(text).group(0)
    return f"{text[:len(text) - len(end)]} [{c}]{end}"


def attribute(answer: str, sources: List[Dict]) -> Tuple[str, int]:
    lines = _MARK.sub("", answer).splitlines()
    units = _plan(lines)
    if not units or not sources:
        return "\n".join(lines), 0
    model = get_vector_store().embedding_model
    vecs = model.encode([u[3] for u in units], normalize_embeddings=True)
    pvecs = model.encode([s["full_content"] for s in sources], normalize_embeddings=True)
    cites = [_source_for(u[3], v, sources, pvecs) for u, v in zip(units, vecs)]

    sentences, after = {}, {}
    for (kind, i, _, text), c in zip(units, cites):
        if kind == "block":
            after[i] = f"[{c}]"
        else:
            sentences.setdefault(i, []).append(_with_marker(text, c))
    out = []
    for i, line in enumerate(lines):
        out.append(line[:_PREFIX.match(line).end()] + " ".join(sentences[i]) if i in sentences else line)
        if i in after:
            out += ["", after[i]]
    return "\n".join(out), cites.count(UNSUPPORTED)


if __name__ == "__main__":
    plan = _plan("## Result\nThe encoder has 6 layers. It uses attention.\n- Item one has 3 parts\nok\n| a | b |\n|---|---|".splitlines())
    assert [(k, i, n) for k, i, n, _ in plan] == [("sent", 1, 0), ("sent", 1, 1), ("sent", 2, 0), ("block", 5, None)], plan
    plan = _plan("The six functions:\n- **Govern**\n- Identify\n- Protect\nThat is all of them.".splitlines())
    assert [(k, i) for k, i, _, _ in plan] == [("sent", 0), ("block", 3), ("sent", 4)], plan
    assert _numbers("53.1% and 1,110 in 2024") == {"53.1", "1110", "2024"}
    assert _MARK.sub("", "Six layers [1][2]. Unknown [?].") == "Six layers. Unknown."
    src = [{"id": 1, "full_content": "The encoder is a stack of N = 6 identical layers."},
           {"id": 2, "full_content": "Training took 3.5 days on 8 GPUs."}]
    text, bad = attribute("The encoder has 6 layers [2]. Training ran on 8 GPUs. It cost 900 dollars.", src)
    assert text == "The encoder has 6 layers [1]. Training ran on 8 GPUs [2]. It cost 900 dollars [?].", text
    assert bad == 1
    print("ok")
