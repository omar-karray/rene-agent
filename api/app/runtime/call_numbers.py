"""The number of each model call of one run (`seq`), shared by every handler that names calls (TC.10).

The call log (`calls.py`) stores each call under its `seq`; the live trace (`trace.py`) publishes the same
`seq` in its `llm_call` event, so the console opens a log line's prompt and answer by that number. Neither
handler knows the other: both ask one `CallNumbers`, created by the run next to them. The first to see a call
start numbers it, the other reads the same number, whatever order LangChain calls them in. Two counters that
merely happen to agree would break silently the day one handler is attached to fewer calls than the other.
"""

from uuid import UUID


class CallNumbers:
    """1, 2, 3… in the order a run's model calls start, keyed by LangChain's id for the call."""

    def __init__(self) -> None:
        self._last = 0
        self._seq: dict[UUID, int] = {}

    def of(self, call: UUID) -> int:
        """The call's number, given the first time it is asked for."""
        if (seq := self._seq.get(call)) is None:
            self._last += 1
            seq = self._seq[call] = self._last
        return seq
