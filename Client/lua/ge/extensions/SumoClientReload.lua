-- Gets the new client mod after a deploy on the local test server without anyone clicking anything: deploy.ps1
-- writes Data/clientReload.json when client zips changed, and the server sends "sumoReloadClient"
-- (Server/Sumo/SumoClientReload.lua). A game that connects from the server's PC then rejoins by itself, which is
-- how BeamMP hands out mods: joining downloads the changed zips and reloads Lua.
-- A game connected to a server elsewhere only shows a message.
--
-- Remounting the zips in place was tried first (27 Dec 2026): unmounting a zip that has car files resets the Lua of
-- spawned cars, which removes BeamMP's own car scripts (positionVE, MPInputsVE) and ends the session.

local M = {}

local SELF = "SumoClientReload"
local LOCAL_HOSTS = {["127.0.0.1"] = true, ["localhost"] = true, ["::1"] = true}
local LEAVE_DELAY = 1.5 -- s, so the message can be read
local JOIN_DELAY = 3 -- s between leaving and joining, as the bots do it, so the launcher has closed the session
local rejoining = false

local function say(text, kind)
	log(kind or 'I', SELF, text)
	if ui_message then ui_message("Sumo: " .. text, 6, "sumoReload") end
end

function M.isLocalServer(info)
	return type(info) == "table" and LOCAL_HOSTS[tostring(info.ip):lower()] == true
end

-- Leaving makes BeamMP unload the extensions of the server's mods, this one too, so the rest runs in a job of the game's
-- own job system, which stays loaded.
local function rejoin(job, info, isBot)
	job.sleep(LEAVE_DELAY)
	log('I', SELF, "leaving to rejoin " .. tostring(info.ip) .. ":" .. tostring(info.port))
	MPCoreNetwork.leaveServer(false) -- keeps the map loaded
	if isBot then return end -- a bot (second-client's autoJoin) notices the session ended and rejoins by itself
	job.sleep(JOIN_DELAY)
	log('I', SELF, "rejoining")
	MPCoreNetwork.connectToServer(info.ip, info.port, info.name, true)
end

function M.sumoReloadClient(data) -- JSON from the server: {"zips": [...], "build": "..."}
	log('I', SELF, "reload request from the server: " .. tostring(data))
	local current = MPCoreNetwork and MPCoreNetwork.getCurrentServer and MPCoreNetwork.getCurrentServer()
	local ok, request = pcall(jsonDecode, data or "")
	-- the server knows whether we connect from its own PC, whichever of its addresses we used
	local fromThisPC = ok and type(request) == "table" and request.rejoin == true
	if not current or not (fromThisPC or M.isLocalServer(current)) then
		say("a new version is on the server: rejoin to get it")
		return
	end
	if rejoining then return end
	rejoining = true
	say("new version on the server, rejoining to get it")
	extensions.core_jobsystem.create(rejoin, 1, {ip = current.ip, port = current.port, name = current.name},
		extensions.isExtensionLoaded("autoJoin"))
end

-- Registered when loaded and again after every join, so the handler is there in every session
local function register(why)
	if not AddEventHandler then return end
	AddEventHandler("sumoReloadClient", function(data) M.sumoReloadClient(data) end)
	log('I', SELF, "listening for reload requests (" .. why .. ")")
end
register("loaded")
function M.onBeamMPPostJoin() register("joined") end

return M
