-- Test fixture only. A single APISIX worker owns these counters.
local hosts = __HOSTS__
local upstream = require("apisix.upstream")
local cjson = require("cjson.safe")
local active = {0, 0}
local received, released, refused = 0, 0, 0
local snapshot, last_pick
local M = {}

local function read(slot)
    local client = require("resty.http").new()
    client:set_timeout(1000)
    local res = client:request_uri("http://" .. hosts[slot] .. ":8080/lab/load",
                                   {method="GET", keepalive=false})
    if not res or res.status ~= 200 then return nil end
    local s = cjson.decode(res.body)
    if not s or s.node ~= (slot == 1 and "A" or "B") then return nil end
    return s
end

local function pressure(a, b)
    if not a or not b or a.cpu_us < 0 or a.tx_bytes < 0 then return nil end
    local dt = (b.at_ms - a.at_ms) / 1000
    if dt <= 0 then return nil end
    local fps = (b.frames - a.frames) / dt
    local kib = (b.bytes - a.bytes) / dt / 1024
    local tx = (b.tx_bytes - a.tx_bytes) / dt / 1024
    local cpu = (b.cpu_us - a.cpu_us) / dt / 1000
    local lost = b.dropped - a.dropped
    if math.min(fps,kib,tx,cpu,lost) < 0 then return nil end

    -- Lab reference levels only. A topic emits 10 frames/s of 512 bytes.
    -- Use the highest normalized dimension, avoiding triple-counting the same work.
    local score = math.max(b.topics/60, fps/600, kib/300, tx/600, cpu/300)
    local reason = "ok"
    if b.queued >= 32 or lost > 0 then reason = "backlog"
    elseif cpu >= 240 then reason = "cpu"
    elseif tx >= 480 then reason = "bandwidth" end
    return {topics=b.topics, fps=fps, payload_kib=kib, tx_kib=tx, cpu_m=cpu,
            queued=b.queued, dropped=lost, score=score, reason=reason}
end

-- Trigger a refresh on the separate control port between batches.
-- No client can supply a score or target. No network I/O in the pick itself.
function M.refresh()
    local start = {read(1),read(2)}
    ngx.sleep(1)
    local a, b = pressure(start[1],read(1)), pressure(start[2],read(2))
    if not a or not b then return false end
    snapshot = {observed=ngx.now(), loads={a,b}, pending={0,0}}
    return true
end

local function cost(slot)
    local report = snapshot.loads[slot]
    if report.reason ~= "ok" then return math.huge end
    -- Subscriptions arrive AFTER the upgrade. Estimate four topics per new socket.
    return report.score + snapshot.pending[slot] * 4/60
end

function M.access(conf, ctx)
    local slot
    if not snapshot then
        slot = active[1] <= active[2] and 1 or 2
    else
        local a,b = cost(1),cost(2)
        if ngx.now() - snapshot.observed > 5 or math.min(a,b) == math.huge then
            refused = refused + 1
            return 503
        end
        slot = a <= b and 1 or 2
        snapshot.pending[slot] = snapshot.pending[slot] + 1
        ctx.load_generation = snapshot
    end
    active[slot] = active[slot] + 1
    received = received + 1
    last_pick = slot
    ctx.lab_slot = slot

    local target = {
        type = "roundrobin", scheme = "http", retries = 0, pass_host = "pass",
        nodes = {{host = hosts[slot], port = 8080, weight = 1}},
        timeout = {connect = 2, send = 60, read = 60}
    }
    local ok, why = upstream.check_schema(target)
    if not ok then
        ngx.log(ngx.ERR, "invalid target: ", why)
        return 503
    end
    target.parent = ctx.matched_route
    upstream.set(ctx, "load-stream-" .. slot, ctx.conf_version, target)
end

function M.log(conf, ctx)
    local slot = ctx.lab_slot
    if not slot then return end
    if snapshot and ctx.load_generation == snapshot then
        snapshot.pending[slot] = snapshot.pending[slot] - 1
    end
    active[slot] = active[slot] - 1
    ctx.lab_slot = nil
    released = released + 1
end

function M.stats()
    return {active=active, received=received, released=released, refused=refused,
            last_pick=last_pick, snapshot=snapshot}
end
return M
