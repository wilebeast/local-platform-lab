import java.nio.charset.StandardCharsets
import java.nio.file.{Files, Paths}
val result = spark.table("default.coach_withdrawal_v1").orderBy("ts")
result.show(false)
val rows = result.collect()
val outflow = if (sys.env.getOrElse("COACH_VARIANT", "baseline") == "low") 50000L else 95000L
assert(rows.length == 2, s"expected two historical query points; got ${rows.length}")
assert(rows(0).getAs[Long]("ts") == 1795867200000L)
assert(rows(0).getAs[Long]("coach_fund_activity_v1_inflow_amt_sum_1d") == 300000L)
assert(rows(0).getAs[Long]("coach_fund_activity_v1_outflow_amt_sum_1d") == outflow)
assert(rows(1).getAs[Long]("ts") == 1795910400000L)
assert(rows(1).getAs[Long]("coach_fund_activity_v1_inflow_amt_sum_1d") == 100000L)
assert(rows(1).getAs[Long]("coach_fund_activity_v1_outflow_amt_sum_1d") == outflow)
Files.write(Paths.get("/evidence/backfill.json"), (result.toJSON.collect().mkString("[", ",", "]") + "\n").getBytes(StandardCharsets.UTF_8))
println("COACH_BACKFILL_VERIFIED")
System.exit(0)
