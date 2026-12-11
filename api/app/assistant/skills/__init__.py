"""René's skills: a method for one job, started by the PO or by code, never by the model (René v2.3, ADR-091;
rev 2 L6).

    model.py      a skill as code reads it: its front matter (name, French title, one-line description,
                  version, at most 7 tools; its mode, the actions that load it, the events that end it) and
                  its body, the method in French
    registry.py   the skills of this package, one folder each with its `SKILL.md`, loaded once and checked
    commands.py   a chat command (`/organiser REQ-<n>`, `/point`) read by code from the PO's message
    switch.py     the skill changed by code: the PO's start, the load on a clear action, the end event, the
                  pin that stops both, and René's line
    analyser/     « Analyser les retours »: the guided analysis, driven by code (TC.37)
    organiser/    « Organiser les demandes »: one change proposed at a time, each decided on its card
    point/        « Point du jour »: what changed since their last visit, what needs them; figures from tools

**Progressive disclosure.** The system prompt lists each skill's title and description only. When a skill
starts (a command in the PO's message, a button: `POST /assistant/threads/{id}/skill`, or code on a clear
action, `switch.py`), code puts its name in the focus's `skill` slot (checkpointed: a thread resumes in its
skill, with its pin), loads its body into the system prompt and binds its list with the base proposals.
« Quitter » (`DELETE …/skill`) or the skill's own end event clears it; 📌 (`PATCH …/skill`) pins it. The model
never starts, suggests or leaves a skill: rule 11's safest reading (a customer text cannot start one either:
code reads the router's read of the PO's own message and the objects they named).
"""
