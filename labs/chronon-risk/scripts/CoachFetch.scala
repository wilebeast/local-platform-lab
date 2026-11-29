// A tiny executable around the REAL Chronon SDK. The old tutorial CLI has no
// atMillis flag; this makes the experiment's query time explicit and repeatable.
import ai.chronon.online.Fetcher.Request
import ai.chronon.quickstart.online.ChrononMongoOnlineImpl
import scala.concurrent.Await
import scala.concurrent.duration._
import scala.collection.JavaConverters._
import com.fasterxml.jackson.databind.ObjectMapper

object CoachFetch {
  def main(args: Array[String]): Unit = {
    require(args.length == 2, "usage: CoachFetch subject_id as_of_millis")
    val api = new ChrononMongoOnlineImpl(Map(
      "user" -> "coach", "password" -> "coach-local-only",
      "host" -> "mongodb", "port" -> "27017", "database" -> "admin"
    ))
    val fetcher = api.buildFetcher(false)
    val keys: Map[String, AnyRef] = Map("subject_id" -> args(0), "currency" -> "USD")
    val request = Request("coach.fund_activity.v1", keys, Some(args(1).toLong))
    val result = Await.result(fetcher.fetchGroupBys(Seq(request)), 30.seconds).head.values.get
    println("COACH_FEATURE_JSON=" + new ObjectMapper().writeValueAsString(result.asJava))
    System.exit(0)
  }
}
