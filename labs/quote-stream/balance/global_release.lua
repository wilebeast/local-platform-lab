-- WebSocket request ends on disconnect or failed handshake. No cosockets in log phase.
return function(conf, ctx)
    if not ctx.lab_ticket then return end
    local ok, err = ngx.timer.at(0, function(stopping, id)
        if stopping then return end
        for attempt = 1, 3 do
            local http = require("resty.http").new()
            http:set_timeout(1000)
            local res = http:request_uri("__COORD__/release?id=" .. id,
                                         {method = "POST", keepalive = false})
            if res and res.status == 200 then return end
            ngx.sleep(0.05 * attempt)
        end
        ngx.log(ngx.ERR, "could not return slot")
    end, ctx.lab_ticket)
    if not ok then ngx.log(ngx.ERR, "release timer failed: ", err) end
end
