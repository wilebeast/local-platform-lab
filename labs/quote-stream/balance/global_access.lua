-- APISIX serverless-pre-function, access phase. Only a local slot can be selected.
return function(conf, ctx)
    local upstream = require("apisix.upstream")
    local hosts = {__HOSTS__}
    local id = ngx.var.request_id
    ctx.lab_ticket = id
    local http = require("resty.http").new()
    http:set_timeout(1500)
    local res, err = http:request_uri("__COORD__/acquire?id=" .. id,
                                      {method = "POST", keepalive = false})
    if not res or res.status ~= 200 then
        ngx.log(ngx.ERR, "slot unavailable: ", err or res.status)
        return 503
    end
    local body = require("cjson.safe").decode(res.body)
    local slot = body and body.slot
    if type(slot) ~= "number" or not hosts[slot+1] then
        return 503
    end
    local target = {
        type = "roundrobin", scheme = "http", retries = 0, pass_host = "pass",
        nodes = {{host = hosts[slot+1], port = 8080, weight = 1}},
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
