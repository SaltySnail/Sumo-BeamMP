-- New client mod after a deploy on the local test server: deploy.ps1 writes Data/clientReload.json when client zips
-- changed. This file sees that the file changed and tells the clients (lua/ge/extensions/SumoClientReload.lua):
-- games connected through this PC rejoin by themselves, the others show a message.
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
	print("clientReload.json changed, telling the clients to reload Sumo")
	MP.TriggerClientEvent(-1, "sumoReloadClient", contents)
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
