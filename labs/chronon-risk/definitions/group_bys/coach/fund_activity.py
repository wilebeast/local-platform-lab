"""One definition: source, entity keys, aggregation and the 24-hour window."""
from ai.chronon.api.ttypes import Accuracy, EventSource, Source
from ai.chronon.group_by import Aggregation, GroupBy, Operation, TimeUnit, Window
from ai.chronon.query import Query, select

v1 = GroupBy(
    sources=[Source(events=EventSource(
        table="data.coach_movements",
        query=Query(
            selects=select("subject_id", "currency", "inflow_amt", "outflow_amt"),
            time_column="ts",
        ),
    ))],
    keys=["subject_id", "currency"],
    accuracy=Accuracy.TEMPORAL,
    aggregations=[
        Aggregation(input_column="inflow_amt", operation=Operation.SUM,
                    windows=[Window(length=1, timeUnit=TimeUnit.DAYS)]),
        Aggregation(input_column="outflow_amt", operation=Operation.SUM,
                    windows=[Window(length=1, timeUnit=TimeUnit.DAYS)]),
    ],
    online=True,
)
