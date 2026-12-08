"""Themes (lane T, ADR-069): requests → themes (plan §5.3 as amended by §13).

model.py       the shapes crossing the stage: an unthemed request, a theme group, the model's `ThemeName`,
               and the pick of the quotes the namer reads (pure)
group.py       pure: unthemed requests → saved themes and new groups, minimum support; the thresholds
name.py        the `name_themes` model call: label, summary, user problems, checked by code
members.py     pure: the derived `feedback_theme` (needs → requests → themes), as a difference
store.py       what the stage reads and writes (themes, `request.theme_id`, `feedback_theme`, centroids)
evaluation.py  pure: the themes scored against the gold's topics, and the threshold sweep (no model call)
"""
