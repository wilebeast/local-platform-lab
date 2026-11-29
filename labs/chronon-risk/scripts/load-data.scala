import org.apache.spark.sql.types._
spark.sql("CREATE DATABASE IF NOT EXISTS data")
Seq("coach_movements", "coach_withdrawals").foreach { name =>
  val path = if (name == "coach_movements") sys.env.getOrElse("COACH_MOVEMENTS_CSV", s"/lab/data/$name.csv") else s"/lab/data/$name.csv"
  val columns = spark.read.option("header", "true").csv(path).columns
  val schema = StructType(columns.map { name =>
    StructField(name, if (name == "ts" || name.endsWith("_amt")) LongType else StringType, true)
  })
  val frame = spark.read.schema(schema).option("header", "true").csv(path)
  frame.orderBy("ts").show(false)
  frame.write.partitionBy("ds").mode("overwrite").saveAsTable(s"data.$name")
}
System.exit(0)
