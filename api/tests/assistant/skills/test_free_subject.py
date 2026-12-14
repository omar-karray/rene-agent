"""No lock (ADR-127 (2), René logic 2): a skill never holds the subject, and there is no pin. The subject is
what the PO opens in the panel: `PUT …/focus` replaces or clears it in any skill; a skill started on a target
makes it the subject without keeping it. Offline, on fakes."""

from tests.assistant.support.api import connect, thread_of
from tests.assistant.support.chat import Chat


def test_inside_any_skill_the_subject_follows_the_po_and_the_pin_is_gone() -> None:
    for client in connect(Chat()):
        thread = thread_of(client)
        skill = f"/assistant/threads/{thread}/skill"
        focus = f"/assistant/threads/{thread}/focus"
        started = client.post(skill, json={"name": "story", "target": "REQ-11"})
        assert started.status_code == 200
        assert started.json()["primary"]["ref"] == "REQ-11"
        assert set(started.json()) == {"primary", "working_set", "skill"}  # no `pinned`
        assert "holds_subject" not in started.json()["skill"] and "mode" not in started.json()["skill"]

        # the PO opens another object: it is the subject, the skill goes on
        replaced = client.put(focus, json={"primary": {"type": "theme", "id": 1}})
        assert replaced.status_code == 200 and replaced.json()["primary"]["ref"] == "TH-1"
        assert replaced.json()["skill"]["name"] == "story"
        # the PO's ✕: no subject, the skill still goes on
        cleared = client.put(focus, json={"primary": None})
        assert cleared.status_code == 200 and cleared.json()["primary"] is None
        assert cleared.json()["skill"]["name"] == "story"

        assert client.patch(skill, json={"pinned": True}).status_code == 405  # no pin route
        assert (
            client.post(skill, json={"name": "story", "pinned": True}).status_code == 200
        )  # an old field: ignored
