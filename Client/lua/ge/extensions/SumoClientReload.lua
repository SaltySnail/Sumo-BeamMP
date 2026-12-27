-- Gets the new client mod after a deploy on the local test server without anyone clicking anything: deploy.ps1
-- writes Data/clientReload.json when client zips changed, and the server sends "sumoReloadClient"
-- (Server/Sumo/SumoClientReload.lua). A game connected to a server on this PC then rejoins by itself, which is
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
local step, wait, server -- "leave" or "join", seconds left, the server to come back to

local function say(text, kind)
	log(kind or 'I', SELF, text)
	if ui_message then ui_message("Sumo: " .. text, 6, "sumoReload") end
end

function M.isLocalServer(info)
	return type(info) == "table" and LOCAL_HOSTS[tostring(info.ip):lower()] == true
end

function M.sumoReloadClient(data) -- JSON from the server: {"zips": [...], "build": "..."}
	local current = MPCoreNetwork and MPCoreNetwork.getCurrentServer and MPCoreNetwork.getCurrentServer()
	if not M.isLocalServer(current) then
		say("a new version is on the server: rejoin to get it")
		return
	end
	if step then return end
	say("new version on the server, rejoining to get it")
	server = {ip = current.ip, port = current.port, name = current.name}
	step, wait = "leave", LEAVE_DELAY
end

function M.onUpdate(dtReal)
	if not step then return end
	wait = wait - (dtReal or 0)
	if wait > 0 then return end
	if step == "leave" then
		log('I', SELF, "leaving to rejoin " .. tostring(server.ip) .. ":" .. tostring(server.port))
		MPCoreNetwork.leaveServer(false) -- keeps the map loaded
		-- a bot (second-client's autoJoin) notices the session ended and rejoins by itself
		if extensions.isExtensionLoaded("autoJoin") then step = nil return end
		step, wait = "join", JOIN_DELAY
	else
		step = nil
		log('I', SELF, "rejoining")
		MPCoreNetwork.connectToServer(server.ip, server.port, server.name, true)
	end
end

if AddEventHandler then AddEventHandler("sumoReloadClient", M.sumoReloadClient) end

return M
