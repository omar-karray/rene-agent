"""A skill that holds its subject (owner, 2026-12-12): in « Analyser les retours » and « Rédiger les stories »
the subject is the skill's work, so `PUT …/focus` refuses to change it (409) while the skill runs; the
working set still changes, and leaving the skill frees the subject. Every other skill leaves it to the PO.
Offline, on fakes."""

from app.assistant.skills.registry import SKILLS
from tests.assistant.support.api import connect, thread_of
from tests.assistant.support.chat import Chat


def test_analyse_and_story_hold_their_subject_and_the_other_skills_do_not() -> None:
    assert {name for name, skill in SKILLS.items() if skill.holds_subject} == {"analyser", "story"}


def test_a_held_subject_cannot_be_cleared_or_replaced_until_the_skill_is_left() -> None:
    for client in connect(Chat()):
        thread = thread_of(client)
        skill = f"/assistant/threads/{thread}/skill"
        focus = f"/assistant/threads/{thread}/focus"
        started = client.post(skill, json={"name": "story", "target": "REQ-11"})
        assert started.status_code == 200
        assert started.json()["skill"]["holds_subject"] is True
        assert started.json()["primary"]["ref"] == "REQ-11"

        cleared = client.put(focus, json={"primary": None})
        assert cleared.status_code == 409 and "story" in cleared.json()["detail"]
        replaced = client.put(focus, json={"primary": {"type": "theme", "id": 1}})
        assert replaced.status_code == 409
        same = {"primary": {"type": "request", "id": 11}, "working_set": [{"type": "theme", "id": 1}]}
        kept = client.put(focus, json=same)
        assert kept.status_code == 200 and [i["id"] for i in kept.json()["working_set"]] == [1]
        assert client.get(focus).json()["primary"]["ref"] == "REQ-11"

        client.delete(skill)
        freed = client.put(focus, json={"primary": None})
        assert freed.status_code == 200 and freed.json()["primary"] is None


def test_a_skill_that_does_not_hold_its_subject_leaves_it_to_the_po() -> None:
    for client in connect(Chat()):
        thread = thread_of(client)
        url = f"/assistant/threads/{thread}/skill"
        started = client.post(url, json={"name": "organiser", "target": "REQ-11"})
        assert started.json()["skill"]["holds_subject"] is False
        cleared = client.put(f"/assistant/threads/{thread}/focus", json={"primary": None})
        assert cleared.status_code == 200 and cleared.json()["primary"] is None
