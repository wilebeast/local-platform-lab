-- Only for the short-lived lab Pod. One worker per APISIX, four equal healthy peers.
-- The harness supplies candidate pairs in advance, never a client-supplied backend.
local hosts = __HOSTS__
local schedule = require("cjson").decode([=[__SCHEDULE__]=])
local upstream = require("apisix.upstream")
local active = {0, 0, 0, 0}
local received, released = 0, 0
local recent = {}
local M = {}

function M.access(conf, ctx)
    local step = schedule[received + 1]
    if not step then return 503 end

    -- Count from 1 inside the Lua array; use Stream-0..3 everywhere else.
    -- No yielding operation between reading local load and reserving the slot.
    local a, b = step[2] + 1, step[3] + 1
    local slot = a
    if step[1] == "p2c" and active[b] < active[a] then
        slot = b
    end
    local trace = {mode = step[1], a = a-1, b = b-1, pick = slot-1,
                   left = active[a], right = active[b]}
    active[slot] = active[slot] + 1
    ctx.lab_slot = slot
    received = received + 1
    if #recent >= 10 then table.remove(recent, 1) end
    recent[#recent+1] = trace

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
    upstream.set(ctx, "lab-stream-" .. slot, ctx.conf_version, target)
end

function M.log(conf, ctx)
    local slot = ctx.lab_slot
    if not slot then return end
    active[slot] = active[slot] - 1
    ctx.lab_slot = nil
    released = released + 1
end

function M.stats()
    return {active = active, received = received, released = released, recent = recent}
end
return M
