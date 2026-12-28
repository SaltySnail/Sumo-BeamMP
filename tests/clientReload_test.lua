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
check("192.168.2.16", true) -- another PC at home
check("10.1.2.3", true)
check("172.20.0.5", true)
check("172.32.0.5", false)
check("fd12:3456::1", true)
check("2620:9b::191d:4a5c", false)
check("84.21.3.4", false)
check(nil, false)
assert(isThisPC("10.0.0.5", nil) == true)
assert(isThisPC("8.8.8.8", nil) == false)
print("clientReload: all tests passed")
