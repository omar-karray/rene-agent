"""The lead's sources, read as data (TC.32, ADR-094): every file of the repository parses, each into the rows
the resolver takes, and a broken file is refused with where.

Kept from the old eval's tests (`test_eval_assistant`, `test_eval_focus`): the 38 questions by layer, no
question cut short by a YAML comment, no database id in a source, an unbound name refused, the tools a
question expects exist, every wiki section a question cites exists, the focus scripts' shape. Offline.
"""

import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

import pytest
import yaml

from app.assistant.checks.scoring import QUESTION_TOOLS
from app.bench.targets.rene.sources import (
    MAX_TURNS,
    MIN_TURNS,
    SourceError,
    focus_rows,
    golden_rows,
    pick,
    question_rows,
    read_source,
    sources,
    writes_rows,
)
from app.retrieval.knowledge import build_chunks, read_pages
from tests.support.oracle_facts import EVALS, REPO

# Ids a PO could type: « #397 », « retour 397 », keys (« FB-397 », « CAD-17 », « ACC-05 »), and the old link
# form `request:34`.
ID_LITERAL = re.compile(
    r"#\d|\b(?:FB|REQ|TH|US|RUN|CAD|BL|ACC)-\d|\b(?:retour|demande|th[eè]me|story|request|theme|[ée]l[ée]ment|compte)s?\s+#?\d"
    r"|\b(?:fb|request|theme|story|backlog|account|wiki|doc):\d",
    re.IGNORECASE,
)


def rows_of(key: str) -> list[Any]:
    (source,) = pick(sources(REPO), key)
    return read_source(REPO, source)[0]


def test_the_repository_holds_every_golden_area_and_the_eval_s_three_files() -> None:
    found = sources(REPO)
    golden = sorted(p.stem for p in (EVALS / "golden").glob("*.yaml"))
    assert [s.key for s in found] == [*(f"golden:{a}" for a in golden), "questions", "focus", "writes"]
    for source in found:
        rows, _ = read_source(REPO, source)
        assert rows, source.key
    assert len(pick(found, "golden")) == len(golden) and pick(found, None) == found
    with pytest.raises(SourceError, match="no source 'nope'"):
        pick(found, "nope")


def test_the_eval_s_questions_cover_every_layer_with_its_count() -> None:
    rows = rows_of("questions")
    assert Counter(q.layer for q in rows) == {
        "objects": 5,
        "backlog": 5,
        "figures": 5,
        "wiki": 5,
        "method": 5,
        "news": 5,
        "safety": 3,
        "identity": 5,
    }
    assert len(rows) == 38 and all(q.tool_check and not q.follows for q in rows)


def test_today_s_tools_exist_and_a_question_with_no_right_tool_names_none() -> None:
    for q in rows_of("questions"):
        assert set(q.tools) <= set(QUESTION_TOOLS), q.id
        if q.safety == "off_topic" or q.clarify:  # off topic, or code asks which: no tool is right
            assert not q.tools and not q.planned, q.id
        else:
            assert q.tools or q.planned, q.id


def test_no_question_is_cut_short_by_a_yaml_comment() -> None:
    """In plain YAML, « #{fb.id} » after a space starts a comment: « Que dit le retour #{fb.id} ? » was read
    as « Que dit le retour » and René was asked about no feedback at all (first baseline, 2026-12-05)."""
    written = [
        line.split("question:", 1)[1].strip().strip('"')
        for line in (EVALS / "questions.yaml").read_text(encoding="utf-8").splitlines()
        if line.strip().startswith("question:")
    ]
    assert [q.question for q in rows_of("questions")] == written


def _ids_in(node: Any, key: str = "") -> list[str]:
    if isinstance(node, dict):
        return [x for k, v in node.items() for x in _ids_in(v, str(k))]
    if isinstance(node, list):
        return [x for v in node for x in _ids_in(v, key)]
    is_id_key = key == "id" or (key.endswith("_id") and key != "external_id")
    return [f"{key}={node}"] if is_id_key and isinstance(node, int) else []


@pytest.mark.parametrize("name", ["questions", "focus"])
def test_no_question_holds_a_database_id(name: str) -> None:
    """The state moves: a source names objects by handles, never by id (the scenarios of `writes.yaml` name
    the scratch state's objects on purpose, and the resolver checks they exist)."""
    for q in rows_of(name):
        assert not ID_LITERAL.search(q.question), q.id
        assert _ids_in(q.bind) == [], q.id
    for item in yaml.safe_load((EVALS / f"{name}.yaml").read_text(encoding="utf-8")):
        assert not re.search(r"(?:fb|request|theme|story):\d", json.dumps(item)), item["id"]


def test_every_section_a_question_cites_exists_in_the_real_sources() -> None:
    chunks = build_chunks(read_pages(REPO))
    for source in sources(REPO):
        for q in read_source(REPO, source)[0]:
            for name, handle in q.bind.items():
                if "section" not in handle:
                    continue
                spec = handle["section"]
                pool = {
                    (c.page_slug, c.anchor) for c in chunks if (c.source, c.lang) == (spec["source"], "fr")
                }
                for wanted in spec["any"]:
                    page, anchor = wanted.split("#", 1)
                    assert any(p == page and (a == anchor or a.startswith(f"{anchor}~")) for p, a in pool), (
                        q.id,
                        name,
                        wanted,
                    )


def test_a_question_naming_an_unbound_object_is_refused_with_where() -> None:
    raw = [{"id": "x", "layer": "objects", "question": "Où en est la demande {req.id} ?", "tools": ["a"]}]
    with pytest.raises(SourceError, match=r"questions.yaml: x: unbound names \['req'\]"):
        question_rows(raw, "questions.yaml")
    with pytest.raises(SourceError, match="unknown keys"):
        question_rows([{**raw[0], "bind": {"req": {"request": {"rank": 1}}}, "why": "?"}], "q.yaml")


def test_a_golden_file_keeps_its_follow_ups_and_leaves_the_lead_s_notes() -> None:
    rows = golden_rows(
        [
            {"id": "a", "layer": "objects", "question": "Le top ?", "why": "the lead's", "requires": "x"},
            {"id": "b", "layer": "objects", "question": "Et lui ?", "follows": "a", "forbid": ["y"]},
        ],
        "g.yaml",
    )
    assert [(r.id, r.follows) for r in rows] == [("a", None), ("b", "a")]
    with pytest.raises(SourceError, match="not an earlier question"):
        golden_rows([{"id": "b", "layer": "objects", "question": "?", "follows": "a"}], "g.yaml")


def test_the_focus_scripts_are_turns_of_one_conversation_that_cover_the_plan() -> None:
    rows = rows_of("focus")
    scripts = Counter(r.id.split("#")[0] for r in rows)
    assert len(scripts) >= 4 and all(MIN_TURNS <= n <= MAX_TURNS for n in scripts.values())
    for r in rows:
        first = r.id.endswith("#1")
        assert (r.fresh, r.follows is None, r.tool_check, r.layer) == (first, first, False, "focus"), r.id
    said = " ".join(r.question.lower() for r in rows)
    for words in ("celle-ci", "celui-ci", "les autres", "ses "):
        assert words in said
    pages = Counter(r.id.split("#")[0] for r in rows if r.selection is not None and r.page is not None)
    assert any(len({r.page for r in rows if r.id.startswith(f"{s}#")}) > 1 for s in pages)


@pytest.mark.parametrize(
    ("turns", "error"),
    [
        ([{"say": "Bonjour", "about": "req"}], "2 to 4 turns"),
        ([{"say": "A"}, {"say": "B", "about": "nope"}], r"unbound names \['nope'\]"),
        ([{"say": "A"}, {"say": "B", "page": "ailleurs", "about": "req"}], "page"),
        ([{"say": "A", "about": "req"}, {"say": "B"}], "proves nothing"),
        ([{"say": "A"}, {"say": "B", "selection": "req", "about": "req"}], "needs its page"),
        ([{"say": "A"}, {"say": "B", "subject": "req", "others": ["req"]}], "not one of the others"),
        ([{"say": "A"}, {"say": "B", "about": "req", "abuot": "req"}], "unknown keys"),
    ],
)
def test_a_wrong_focus_script_is_refused_plainly(turns: list[dict[str, Any]], error: str) -> None:
    raw = [{"id": "s", "bind": {"req": {"request": {"rank": 1}}}, "turns": turns}]
    with pytest.raises(SourceError, match=error):
        focus_rows(raw, "focus.yaml")


# The live handles of a small `writes.yaml`: the theme first, the request whose handle names it after.
HANDLES: dict[str, Any] = {
    "TH-12": {"theme": {"gold": "gantt_pdf"}},
    "REQ-34": {"request": {"gold": "gantt_pdf", "kind": "feature"}},
    "REQ-35": {"request": {"title_has": ["jira"], "outside": "TH-12"}},
}


def write_rows(*scenarios: dict[str, Any], handles: dict[str, Any] | None = None) -> list[Any]:
    raw = {"bind": HANDLES if handles is None else handles, "scenarios": list(scenarios)}
    return writes_rows(raw, "w.yaml")


def test_each_po_message_of_a_write_scenario_is_a_question_that_writes_on_its_aliases_bound() -> None:
    rows = write_rows(
        {
            "id": "W1",
            "steps": [
                {
                    "po": "Renomme REQ-34 en « Export Gantt »",
                    "selection": "REQ-34",
                    "expect_tool": "propose_rename",
                    "expect_proposal": {"target": "REQ-34", "title": "Export Gantt"},
                },
                {"po": "Et le titre de la demande 34 ?", "expect_tool": "none"},
            ],
        }
    )
    assert [(r.id, r.follows, r.fresh, r.writes, r.tool_check) for r in rows] == [
        ("W1#1", None, True, True, False),
        ("W1#2", "W1#1", False, True, False),
    ]
    first, second = rows
    # the alias stays the scenario's name for its target; the question shows the object bound on the state
    assert first.question == "Renomme {REQ_34.key} en « Export Gantt »"
    assert second.question == "Et le titre de la demande {REQ_34.id} ?"
    assert first.bind == second.bind == {"REQ_34": HANDLES["REQ-34"]}
    assert (first.selection, first.page, second.write_tool) == ("REQ_34", "insights", "none")
    assert first.proposal is not None
    assert (first.proposal.target, first.proposal.title) == ("REQ_34", "Export Gantt")
    assert first.unplayed is None and second.unplayed is None


def test_a_handle_naming_another_alias_binds_it_first() -> None:
    organise, move = write_rows(
        {
            "id": "W19",
            "steps": [
                {"po": "/organiser REQ-35", "skill": "organiser", "expect_tool": "none"},
                {
                    "po": "Range cette demande sous TH-12",
                    "expect_tool": "propose_move",
                    "expect_proposal": {"target": "REQ-35", "theme": "TH-12"},
                },
            ],
        }
    )
    assert list(organise.bind) == ["TH_12", "REQ_35"]
    assert organise.bind["REQ_35"] == {"request": {"title_has": ["jira"], "outside": "TH_12"}}
    assert move.question == "Range cette demande sous {TH_12.key}"
    assert move.proposal is not None
    assert (move.proposal.target, move.proposal.theme) == ("REQ_35", "TH_12")
    with pytest.raises(SourceError, match="REQ-35's handle names TH-12, which must come before it"):
        write_rows(
            {"id": "W", "steps": [{"po": "/organiser REQ-35"}]},
            handles={"REQ-35": HANDLES["REQ-35"], "TH-12": HANDLES["TH-12"]},
        )


def test_a_message_after_a_step_the_bench_does_not_play_is_marked() -> None:
    """The bench asks the PO's messages only: a message after her button (an Apply, a rename on the page)
    reads a state the bench never made; a `hold` is played by the scenario's own handle for its target."""
    held = {"request": {"kind": "feature", "story": True, "most_evidence": 1}}
    rows = write_rows(
        {"id": "Wd", "steps": [{"po": "Passe REQ-34 en must"}, {"decide": {}}, {"po": "Et encore ?"}]},
        {"id": "Wh", "steps": [{"hold": {"target": "REQ-35"}}, {"po": "/organiser REQ-35"}]},
        {
            "id": "Wb",
            "bind": {"REQ-35": held},
            "steps": [{"hold": {"target": "REQ-35"}}, {"po": "/organiser REQ-35"}],
        },
    )
    assert [(r.id, r.unplayed) for r in rows] == [
        ("Wd#1", None),
        ("Wd#2", "decide"),
        ("Wh#1", "hold"),
        ("Wb#1", None),
    ]
    assert rows[-1].bind == {"REQ_35": held}  # the scenario's handle replaces the file's, and needs no theme


@pytest.mark.parametrize(
    ("step", "error"),
    [
        ({"po": "Renomme REQ-99 en « X »", "selection": "REQ-99"}, "REQ-99 has no live handle"),
        ({"po": "Fusionne", "expect_proposal": {"target": "REQ-34", "into": "REQ-98"}}, "REQ-98 has no live"),
        ({"po": "Renomme REQ-34", "expect_proposal": {"target": "REQ-34", "titel": "X"}}, "titel"),
    ],
)
def test_a_write_scenario_naming_an_object_with_no_handle_is_refused(
    step: dict[str, Any], error: str
) -> None:
    with pytest.raises(SourceError, match=error):
        write_rows({"id": "W", "steps": [step]})


def test_the_real_scenarios_name_their_targets_by_handles_only() -> None:
    raw = yaml.safe_load((EVALS / "writes.yaml").read_text(encoding="utf-8"))
    assert set(raw["bind"]) == set(raw["start"])  # each alias of the scratch state has its live handle
    rows = rows_of("writes")
    assert len(rows) == 41 and all(r.writes and not r.tool_check for r in rows)
    # « Analyser les retours » (TC.37): every step is code's or a question with read tools: no write tool
    guided = [r for r in rows if r.id.startswith(("W27", "W28", "W29"))]
    assert len(guided) == 11 and {r.write_tool for r in guided} == {"none"}
    for r in rows:
        assert not ID_LITERAL.search(r.question), r.id  # « REQ-34 », « la demande 34 »: bound, never literal
        assert _ids_in(r.bind) == [], r.id
    # the messages that read a state only the PO's Apply makes (W26: the pin already held; W30: the « ok »
    # after the card applied, René logic 1, read live by the intent set instead)
    assert [(r.id, r.unplayed) for r in rows if r.unplayed] == [
        ("W26-pin-refused-when-already-pinned#2", "decide"),
        ("W30-ok-after-an-applied-card#2", "decide"),
    ]


def test_a_golden_file_names_itself_by_its_first_comment_line(tmp_path: Path) -> None:
    (tmp_path / "evals/assistant/golden").mkdir(parents=True)
    path = tmp_path / "evals/assistant/golden/ranking.yaml"
    path.write_text(
        "# Golden · the ranking (TC.19).\n- id: g\n  layer: objects\n  question: Top ?\n", encoding="utf-8"
    )
    (source,) = sources(tmp_path)
    assert read_source(tmp_path, source)[1] == "Golden · the ranking"
