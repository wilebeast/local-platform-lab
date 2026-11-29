"""The left side specifies WHO needs features and AT WHAT historical time."""
from ai.chronon.api.ttypes import EventSource, Source
from ai.chronon.join import Join, JoinPart
from ai.chronon.query import Query, select
from group_bys.coach.fund_activity import v1 as fund_activity

v1 = Join(
    left=Source(events=EventSource(
        table="data.coach_withdrawals",
        query=Query(selects=select("subject_id", "currency"), time_column="ts"),
    )),
    right_parts=[JoinPart(group_by=fund_activity)],
    online=True,
)
