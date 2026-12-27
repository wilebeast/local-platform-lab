//! One gRPC subscription per gateway, one task per WebSocket.
//! Only the local anonymous price lab is implemented.
use axum::{
    Json, Router,
    extract::{
        State,
        ws::{CloseFrame, Message, Utf8Bytes, WebSocket, WebSocketUpgrade},
    },
    http::{HeaderMap, StatusCode},
    response::{Html, IntoResponse, Response},
    routing::{get, post},
};
use serde_json::{Value, json};
use std::{
    sync::{
        Arc,
        atomic::{AtomicUsize, Ordering::Relaxed},
    },
    time::{SystemTime, UNIX_EPOCH},
};
use tokio::{
    sync::watch,
    time::{Duration, Instant, MissedTickBehavior, interval_at, sleep, timeout},
};

mod quote {
    tonic::include_proto!("market.quote.review.v1");
}
use quote::{PriceSnapshot, PriceStatus, SubscribePricesRequest, quote_client::QuoteClient};

const PROTOCOL: &str = "market.v1";
const UPSTREAM: &str = "http://quote:50051";
const FRESH: Duration = Duration::from_millis(2500);

fn now() -> i64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .unwrap()
        .as_millis() as i64
}

#[derive(Clone)]
struct Batch {
    text: Utf8Bytes,
    sampled: i64,
    earliest_expiry: i64,
    observed: Instant,
}
impl Batch {
    fn usable(&self) -> bool {
        let t = now();
        self.observed.elapsed() < FRESH
            && (0..2500).contains(&(t - self.sampled))
            && t < self.earliest_expiry
    }
}

// Build one public full frame, dropping private IDs. Empty prices is a real update.
fn project(s: &PriceSnapshot) -> Option<Batch> {
    let t = now();
    if s.boot_id.is_empty()
        || s.seq == 0
        || s.snapshot_id.is_empty()
        || s.config_version != "review-p1"
        || !(0..2500).contains(&(t - s.sampled_at))
        || s.prices.len() > 1
    {
        return None;
    }
    let mut prices = Vec::new();
    let mut earliest_expiry = i64::MAX;
    for p in &s.prices {
        let status = match p.status() {
            PriceStatus::Live => "live",
            PriceStatus::LastKnown => "last_known",
            _ => return None,
        };
        // This fixture permits only one USD-quoted asset and one exact decimal value.
        if p.symbol != "USDT"
            || p.price != "0.99995"
            || !(1..=100).contains(&p.quality)
            || p.basis_at <= 0
            || p.basis_at > p.quoted_at
            || p.quoted_at > s.sampled_at
            || p.valid_until != p.basis_at + 10_000
            || p.valid_until <= t
        {
            return None;
        }
        earliest_expiry = p.valid_until;
        prices.push(
            json!({"symbol":p.symbol,"price":p.price,"status":status,"quality":p.quality,
            "basis_at":p.basis_at,"quoted_at":p.quoted_at,"valid_until":p.valid_until}),
        );
    }
    let text = json!({"op":"push","topic":"price","event_at":t,
        "data":{"sampled_at":s.sampled_at,"prices":prices}})
    .to_string()
    .into();
    Some(Batch {
        text,
        sampled: s.sampled_at,
        earliest_expiry,
        observed: Instant::now(),
    })
}

async fn pump(tx: watch::Sender<Option<Batch>>) {
    let mut high = 0;
    loop {
        let open = async {
            let mut client = QuoteClient::connect(UPSTREAM).await.ok()?;
            Some(
                client
                    .subscribe_prices(SubscribePricesRequest {})
                    .await
                    .ok()?
                    .into_inner(),
            )
        };
        if let Ok(Some(mut stream)) = timeout(FRESH, open).await {
            eprintln!("Quote.SubscribePrices connected");
            while let Ok(Ok(Some(s))) = timeout(FRESH, stream.message()).await {
                if s.sampled_at <= high {
                    continue;
                }
                if let Some(batch) = project(&s) {
                    high = batch.sampled;
                    tx.send_replace(Some(batch));
                }
            }
        }
        tx.send_replace(None);
        eprintln!("Quote unavailable, waiting to resubscribe");
        sleep(Duration::from_millis(800)).await;
    }
}

struct Lab {
    http: reqwest::Client,
    latest: watch::Receiver<Option<Batch>>,
    serial: AtomicUsize,
    connections: AtomicUsize,
    subscribers: AtomicUsize,
    draining: watch::Sender<bool>,
}
type Shared = Arc<Lab>;

fn local_origin(headers: &HeaderMap) -> bool {
    let Some(origin) = headers.get("origin") else {
        return true;
    }; // command-line client
    origin == "http://127.0.0.1:18765" || origin == "http://localhost:18765"
}
async fn upgrade(ws: WebSocketUpgrade, headers: HeaderMap, State(lab): State<Shared>) -> Response {
    if *lab.draining.borrow() {
        return StatusCode::SERVICE_UNAVAILABLE.into_response();
    }
    if !local_origin(&headers) {
        return StatusCode::FORBIDDEN.into_response();
    }
    let ws = ws.protocols([PROTOCOL]);
    if ws.selected_protocol().is_none() {
        return StatusCode::BAD_REQUEST.into_response();
    }
    ws.max_message_size(8192)
        .max_frame_size(8192)
        .on_upgrade(move |socket| connection(socket, lab))
}

async fn write(ws: &mut WebSocket, msg: Message) -> Result<(), ()> {
    timeout(Duration::from_secs(5), ws.send(msg))
        .await
        .map_err(|_| ())?
        .map_err(|_| ())
}
async fn reply(ws: &mut WebSocket, v: Value) -> Result<(), ()> {
    write(ws, Message::Text(v.to_string().into())).await
}

async fn connection(mut socket: WebSocket, lab: Shared) {
    let no = lab.serial.fetch_add(1, Relaxed);
    lab.connections.fetch_add(1, Relaxed);
    let mut active = false;
    let _ = session(&mut socket, &lab, no, &mut active).await;
    if active {
        lab.subscribers.fetch_sub(1, Relaxed);
    }
    lab.connections.fetch_sub(1, Relaxed);
}

// One owner serializes commands and writes. No queued sender survives unsubscribe.
async fn command(
    ws: &mut WebSocket,
    lab: &Lab,
    latest: &mut watch::Receiver<Option<Batch>>,
    active: &mut bool,
    raw: &str,
) -> Result<(), ()> {
    let v: Value = serde_json::from_str(raw).unwrap_or(Value::Null);
    let op = v["op"]
        .as_str()
        .filter(|x| !x.is_empty())
        .unwrap_or("error");
    let mut ack = json!({"op":op});
    let invalid_id = match v.get("id") {
        None => false,
        Some(Value::String(id)) if (1..=64).contains(&id.len()) => {
            ack["id"] = json!(id);
            false
        }
        _ => true,
    };
    let topics = v["topics"].as_array().map(Vec::as_slice).unwrap_or(&[]);
    let want = op == "subscribe";
    let error = if invalid_id
        || (!want && op != "unsubscribe")
        || topics.is_empty()
        || topics.iter().any(|t| !t.is_string())
    {
        Some((400, "invalid_command"))
    } else if topics.iter().any(|t| t != "price") {
        Some((404, "unknown_topic"))
    } else if want && !*active && !latest.borrow().as_ref().is_some_and(Batch::usable) {
        Some((503, "feed_not_ready"))
    } else {
        None
    };
    if let Some((code, message)) = error {
        ack["code"] = json!(code);
        ack["message"] = json!(message);
        return reply(ws, ack).await;
    }
    ack["code"] = json!(200);
    ack["data"] = json!({"topics":["price"]});
    if want != *active {
        if want {
            lab.subscribers.fetch_add(1, Relaxed);
            latest.mark_changed(); // The select loop cannot send before the ACK below.
        } else {
            lab.subscribers.fetch_sub(1, Relaxed);
        }
        *active = want;
    }
    reply(ws, ack).await
}

async fn session(ws: &mut WebSocket, lab: &Lab, no: usize, active: &mut bool) -> Result<(), ()> {
    let mut shutdown = lab.draining.subscribe();
    let retire = async move {
        let _ = shutdown.wait_for(|value| *value).await;
        // Spread handoffs over 50 time slots. Keep serving until our slot.
        sleep(Duration::from_millis((no % 50) as u64 * 100)).await;
    };
    tokio::pin!(retire);
    let mut latest = lab.latest.clone();
    reply(ws,json!({"op":"connected","code":200,"data":{"connection_id":format!("c{no}"),"server_at":now(),"heartbeat_ms":20000}})).await?;
    let mut hb = interval_at(
        Instant::now() + Duration::from_secs(20),
        Duration::from_secs(20),
    );
    hb.set_missed_tick_behavior(MissedTickBehavior::Skip);
    let mut awaiting = None;
    let mut missed = 0;
    loop {
        tokio::select! {
            _=&mut retire=>{
                write(ws,Message::Close(Some(CloseFrame{code:1001,reason:"draining".into()}))).await?;
                break;
            }
            incoming=ws.recv()=>{
                match incoming {
                    Some(Ok(Message::Text(raw)))=>{
                        command(ws, lab, &mut latest, active, raw.as_str()).await?;
                    }
                    Some(Ok(Message::Pong(bytes)))=>{
                        if awaiting.as_ref().is_some_and(|a:&[u8;8]|a.as_slice()==bytes.as_ref()){
                            awaiting=None;missed=0;
                        }
                    }
                    Some(Ok(Message::Ping(_)))=>{} // tungstenite responds automatically
                    Some(Ok(Message::Binary(_)))=>reply(ws,json!({"op":"error","code":400,"message":"text_only"})).await?,
                    _=>break,
                }
            },
            change=latest.changed(),if *active=>{
                change.map_err(|_|())?;
                let current=latest.borrow_and_update().clone();
                if let Some(b)=current.filter(Batch::usable){write(ws,Message::Text(b.text)).await?;}
            },
            _=hb.tick()=>{
                if awaiting.is_some(){missed+=1;}
                if missed==3{
                    write(ws,Message::Close(Some(CloseFrame{code:4408,reason:"heartbeat".into()}))).await?;
                    break
                }
                let token=now().to_be_bytes();
                write(ws,Message::Ping(token.to_vec().into())).await?;
                awaiting=Some(token);
            }
        }
    }
    Ok(())
}
// The lab controls have no equivalent in the external gateway contract.
// Use a fixed upstream path, with redirects and ambient proxies disabled.
async fn control(
    State(lab): State<Shared>,
    headers: HeaderMap,
    uri: axum::http::Uri,
) -> Result<Json<Value>, StatusCode> {
    if !local_origin(&headers) {
        return Err(StatusCode::FORBIDDEN);
    }
    let get = uri.path() == "/lab/status";
    let req = if get {
        lab.http.get("http://quote:8081/lab/status")
    } else {
        if headers.get("x-lab").is_none_or(|v| v != "stream") {
            return Err(StatusCode::FORBIDDEN);
        }
        let url = match uri.path() {
            "/lab/pause" => "http://quote:8081/lab/pause",
            "/lab/resume" => "http://quote:8081/lab/resume",
            _ => return Err(StatusCode::NOT_FOUND),
        };
        lab.http.post(url).header("x-lab", "stream")
    };
    let unavailable = StatusCode::SERVICE_UNAVAILABLE;
    let mut body: Value = req
        .send()
        .await
        .map_err(|_| unavailable)?
        .error_for_status()
        .map_err(|_| unavailable)?
        .json()
        .await
        .map_err(|_| unavailable)?;
    if get {
        body["connections"] = json!(lab.connections.load(Relaxed));
        body["subscribers"] = json!(lab.subscribers.load(Relaxed));
    }
    Ok(Json(body))
}

// Only enabled inside the separate balance lab. The edge exposes /v3/stream only.
async fn drain(State(lab): State<Shared>) -> StatusCode {
    lab.draining.send_replace(true);
    StatusCode::ACCEPTED
}

#[tokio::main(flavor = "multi_thread", worker_threads = 2)]
async fn main() {
    let (tx, latest) = watch::channel(None);
    tokio::spawn(pump(tx));
    let lab = Arc::new(Lab {
        http: reqwest::Client::builder()
            .no_proxy()
            .redirect(reqwest::redirect::Policy::none())
            .timeout(Duration::from_secs(2))
            .build()
            .unwrap(),
        latest,
        serial: AtomicUsize::new(1),
        connections: AtomicUsize::new(0),
        subscribers: AtomicUsize::new(0),
        draining: watch::Sender::new(false),
    });
    let app = Router::new()
        .route(
            "/",
            get(|| async { Html(include_str!("../web/index.html")) }),
        )
        .route("/healthz", get(|| async { "ok" }))
        .route(
            "/readyz",
            get(|State(lab): State<Shared>| async move {
                if !*lab.draining.borrow()
                    && lab.latest.borrow().as_ref().is_some_and(Batch::usable)
                {
                    StatusCode::OK
                } else {
                    StatusCode::SERVICE_UNAVAILABLE
                }
            }),
        )
        .route("/v3/stream", get(upgrade))
        .route("/lab/status", get(control))
        .route("/lab/pause", post(control))
        .route("/lab/resume", post(control));
    let app = if std::env::var("LAB_DRAIN").as_deref() == Ok("1") {
        app.route("/lab/drain", post(drain))
    } else {
        app
    }
    .with_state(lab);
    let listener = tokio::net::TcpListener::bind("0.0.0.0:8080").await.unwrap();
    axum::serve(listener, app).await.unwrap();
}

#[cfg(test)]
mod tests {
    use super::*;
    #[tokio::test]
    async fn planned_drain_stops_new_joins_and_signals_existing_sessions() {
        let (_, latest) = watch::channel(None);
        let lab = Arc::new(Lab {
            http: reqwest::Client::new(),
            latest,
            serial: AtomicUsize::new(1),
            connections: AtomicUsize::new(0),
            subscribers: AtomicUsize::new(0),
            draining: watch::Sender::new(false),
        });
        let mut session = lab.draining.subscribe();
        assert_eq!(drain(State(lab.clone())).await, StatusCode::ACCEPTED);
        session.changed().await.unwrap();
        assert!(*session.borrow_and_update());
        assert_eq!(drain(State(lab.clone())).await, StatusCode::ACCEPTED);
        assert!(*lab.draining.borrow());
    }
}
