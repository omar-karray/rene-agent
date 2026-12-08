"""René's skills: a method for one job, started by the PO, never by the model (René v2.3, ADR-091).

    model.py      a skill as code reads it: its front matter (name, French title, one-line description,
                  version, at most 7 tools) and its body, the method in French
    registry.py   the skills of this package, one folder each with its `SKILL.md`, loaded once and checked
    commands.py   a chat command (`/organiser REQ-<n>`, `/point`) read by code from the PO's message
    organiser/    « Organiser les demandes »: one change proposed at a time, each decided on its card
    point/        « Point du jour »: what changed since her last visit, what needs her; figures from tools

**Progressive disclosure.** The system prompt lists each skill's title and description only. When the PO
starts one (a command in her message, or a button: `POST /assistant/threads/{id}/skill`), code puts its name
in the focus's `skill` slot (checkpointed: a thread resumes in its skill), loads its body into the system
prompt and narrows the bound tools to its list. « Quitter » (`DELETE …/skill`) clears it. The model never
starts, suggests or leaves a skill: rule 11's safest reading (a customer text cannot start one either).
"""
