-- New client mod after a deploy on the local test server: deploy.ps1 writes Data/clientReload.json when client zips
-- changed. This file sees that the file changed and tells the clients (lua/ge/extensions/SumoClientReload.lua):
-- players connecting from this PC or the home network rejoin by themselves, the others see a message.
-- BeamMP loads every top-level .lua file of the plugin into one state.

SumoClientReload = {}

local FILE = "clientReload.json"
local lastContents

local function read()
	local file = io.open((SUMO_SERVER_DATA_PATH or "Resources/Server/Sumo/Data/") .. FILE, "r")
	if not file then return nil end
	local contents = file:read("*a")
	file:close()
	return contents
end

lastContents = read() -- what was there when the plugin (re)loaded is old news

function sumoClientReloadCheck()
	local contents = read()
	if not contents or contents == lastContents then return end
	lastContents = contents
	local request = Util.JsonDecode(contents) or {}
	print("clientReload.json changed, telling the clients to reload Sumo")
	for playerID, name in pairs(MP.GetPlayers() or {}) do
		local ip = (MP.GetPlayerIdentifiers(playerID) or {}).ip
		request.rejoin = SumoClientReload.isThisPC(ip, request.hosts)
		print("  " .. tostring(name) .. " (" .. tostring(ip) .. ")" .. (request.rejoin and ": rejoins" or ": asked to rejoin"))
		MP.TriggerClientEvent(playerID, "sumoReloadClient", Util.JsonEncode(request))
	end
end

-- A player who connects from the server's own PC or the home network: loopback, a private address, or one of the PC's
-- addresses that deploy.ps1 listed
function SumoClientReload.isThisPC(ip, hosts)
	if type(ip) ~= "string" then return false end
	ip = ip:lower():gsub("^::ffff:", ""):gsub("^%[(.*)%]$", "%1")
	if ip == "127.0.0.1" or ip == "::1" or ip:match("^127%.") then return true end
	-- the home network: those games are the user's own too (10/8, 172.16/12, 192.168/16, IPv6 link-local and unique local)
	local a, b = ip:match("^(%d+)%.(%d+)%.%d+%.%d+$")
	a, b = tonumber(a), tonumber(b)
	if a == 10 or (a == 192 and b == 168) or (a == 172 and b and b >= 16 and b <= 31) then return true end
	if ip:match("^fe[89ab]%x:") or ip:match("^f[cd]%x%x:") then return true end
	for _, host in ipairs(type(hosts) == "table" and hosts or {}) do
		if tostring(host):lower() == ip then return true end
	end
	return false
end

-- a client has reloaded Sumo and lost what joining gave it
function sumoClientReloaded(playerID)
	print("sumo: " .. tostring(MP.GetPlayerName(playerID)) .. " reloaded the Sumo client")
	if onPlayerJoin then onPlayerJoin(playerID) end
end

if MP.RegisterEvent and MP.CreateEventTimer then -- not in the tests' stand-in for MP
	MP.RegisterEvent("sumoClientReloadCheck", "sumoClientReloadCheck")
	MP.RegisterEvent("sumoClientReloaded", "sumoClientReloaded")
	MP.CancelEventTimer("sumoClientReloadCheck")
	MP.CreateEventTimer("sumoClientReloadCheck", 1000)
end
