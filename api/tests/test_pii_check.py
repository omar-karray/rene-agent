"""The proof check over the call log (`app/console/privacy.py`, TT.1, ADR-058): offline, on payloads recorded
the way the cloud client sends them (the reading's real prompt, texts of the frozen dataset, every address
`*.test`)."""

import json
from pathlib import Path

from langchain_core.messages import BaseMessage

from app.analysis.reading.read import messages_for, system_prompt
from app.analysis.reading.select import UnreadFeedback
from app.console.privacy import LoggedCall, report, scan
from app.core.checks import passed
from app.core.pii_sources import read_file_names
from app.core.redaction import Lexicon, Pseudonyms
from app.runtime.calls import message_text
from tests.analysis_fakes import MODULES

REPO = Path(__file__).resolve().parents[2]
LEXICON = Lexicon(read_file_names(REPO))


def dataset(limit: int = 60) -> list[str]:
    """The first texts of the frozen dataset, signed with their author's name, address and a phone number."""
    meta = {
        f["id"]: f for f in json.loads((REPO / "seed" / "data" / "feedback.json").read_text(encoding="utf-8"))
    }
    out: list[str] = []
    for path in sorted((REPO / "seed" / "data" / "texts").glob("*.json")):
        for fid, value in json.loads(path.read_text(encoding="utf-8")).items():
            author = meta[fid]["author"]
            text = f"{value.get('subject') or ''}\n\n{value.get('body') or ''}".strip()
            out.append(f"{text}\n\n{author['name']} <{author['email']}>, tél. 06 12 34 56 78")
    return out[:limit]


def recorded(masked: bool) -> list[LoggedCall]:
    """Reading calls as the call log would keep them: redacted when sent to the cloud, raw otherwise."""
    system = system_prompt(MODULES)
    calls = []
    for n, text in enumerate(dataset(), start=1):
        messages: list[BaseMessage] = messages_for(system, UnreadFeedback(id=n, channel="email", text=text))
        pseudonyms = Pseudonyms(LEXICON)
        sent = [pseudonyms.redact(message_text(m)) if masked else message_text(m) for m in messages]
        answer = '{"needs": [{"quotes": ["[PERSONNE_1] a écrit"]}]}' if masked else '{"needs": []}'
        calls.append(LoggedCall(run_id=1, seq=n, node="read_feedback", texts=(*sent, answer)))
    return calls


def test_recorded_masked_payloads_hold_nothing_personal() -> None:
    calls = recorded(masked=True)
    findings, placeholders = scan(calls, LEXICON)

    assert findings == []
    assert placeholders >= 3 * len(calls)  # at least the author's name, e-mail and phone in each
    lines = report(calls, findings, placeholders)
    assert passed(lines)
    names = ["Mistral calls", "people's names", "customer organisations", "e-mail addresses", "phone numbers"]
    assert [line.name for line in lines] == [*names, "URLs"]


def test_the_same_payloads_unmasked_fail_with_where_each_leak_is() -> None:
    calls = recorded(masked=False)
    findings, _ = scan(calls, LEXICON)
    lines = {line.name: line for line in report(calls, findings, 0)}

    assert not passed(lines.values())
    assert (
        not lines["people's names"].ok and not lines["e-mail addresses"].ok and not lines["phone numbers"].ok
    )
    assert "run 1 call 1 (read_feedback)" in lines["e-mail addresses"].detail


def test_no_cloud_call_yet_is_not_a_failure() -> None:
    lines = report([], [], 0)
    assert passed(lines) and "nothing to check" in lines[0].detail
