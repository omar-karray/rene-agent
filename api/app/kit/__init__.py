"""The kit: the console's parts another agentic project takes as they are (ADR-121, the template boundary).

`kit/llm/` holds the provider platform (the catalog of providers and models, their encrypted keys, the
verification probe and the needs a graph declares); `kit/console/` the routes the console's provider, model
and assignment pages call. Nothing here imports René: a project plugs its own graphs in through one call
(`kit.llm.needs.declare`) and its own stores through the ports. `tests/kit/test_boundary.py` follows the
import graph to prove it.
"""
