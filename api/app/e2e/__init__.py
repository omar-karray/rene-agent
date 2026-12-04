"""The e2e run of the whole chain from zero (G1, T9.2): `make e2e STAGE=prepare|run|check|restore`.

`labels.py` and `checks.py` are pure (tested offline); `stack.py` does the I/O inside copilot-api; the host
script `scripts/e2e.py` sequences the stages around the demo reset.
"""
