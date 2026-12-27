-- SumoClientReload.isThisPC: which players the server tells to rejoin by themselves after a local deploy
MP = MP or {}
dofile("Server/Sumo/SumoClientReload.lua")
local isThisPC = SumoClientReload.isThisPC
local hosts = {"192.168.2.9", "fe80::334e:54c1:974b:d84f"}
local function check(ip, want)
	assert(isThisPC(ip, hosts) == want, tostring(ip) .. " should be " .. tostring(want))
end
check("127.0.0.1", true)
check("::1", true)
check("::ffff:127.0.0.1", true)
check("192.168.2.9", true)
check("::ffff:192.168.2.9", true)
check("[FE80::334E:54C1:974B:D84F]", true)
check("192.168.2.10", false)
check("84.21.3.4", false)
check(nil, false)
assert(isThisPC("10.0.0.5", nil) == false)
print("clientReload: all tests passed")
