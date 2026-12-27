-- Reloads Sumo without leaving the server, for the local test server: deploy.ps1 has already copied each new client
-- zip next to the old one in this game's mods/multiplayer folder as <name>.zip.new (only games on the server's own
-- PC), and the server sends "sumoReloadClient" with the names of those zips (Server/Sumo/SumoClientReload.lua).
--
-- BeamMP itself only hands out mods while joining, and its Lua reload on join is what normally brings new code.
-- Here, step by step over a few frames:
--   1. unload Sumo's own GE extensions (not this one), so loading them again reads the new files;
--   2. for each changed zip: deactivateMod unmounts it, the .new file takes its place, and activateMod mounts it
--      and runs its modScript, which loads the extensions again;
--   3. reload the UI (Sumo's apps come from the zip too), then ask the server for what joining gives a player.
-- Cars that are already spawned keep their vehicle Lua until they respawn.

local M = {}

local SELF = "SumoClientReload"
local steps -- remaining steps, each run on its own frame
local waitFrames = 0

local function say(text, kind)
	log(kind or 'I', SELF, text)
	if ui_message then ui_message("Sumo: " .. text, 5, "sumoReload") end
end

local function modName(zip) -- how the game's mod manager calls a zip in mods/multiplayer
	return "multiplayer" .. string.lower((zip:gsub("%.zip$", "")))
end

local function sumoExtensions()
	local names = {}
	for _, name in ipairs(extensions.getLoadedExtensionsNames(true) or {}) do
		if name:sub(1, 4) == "Sumo" and name ~= SELF then names[#names + 1] = name end
	end
	return names
end

local function start(zips)
	if steps then say("a reload is still running", 'W') return end
	steps = {
		function()
			local names = sumoExtensions()
			for _, name in ipairs(names) do extensions.unload(name) end
			log('I', SELF, "unloaded " .. table.concat(names, ", "))
		end,
		function()
			for _, zip in ipairs(zips) do
				local name = modName(zip)
				if core_modmanager.getModDB and not core_modmanager.getModDB(name) then
					log('W', SELF, "not a mod here: " .. name)
				else
					-- the deploy put the new zip next to the mounted one; swap it in only while it is unmounted,
					-- so the game never reads a zip that changed under it
					local path = "/mods/multiplayer/" .. zip
					core_modmanager.deactivateMod(name, true)
					local swapped = FS:fileExists(path .. ".new")
					if swapped then
						FS:removeFile(path)
						FS:renameFile(path .. ".new", path)
					end
					core_modmanager.activateMod(name)
					log('I', SELF, (swapped and "replaced and remounted " or "remounted ") .. name)
				end
			end
		end,
		function()
			-- a modScript that didn't run (e.g. only asset packs changed) leaves Sumo unloaded: load what was there
			if not extensions.isExtensionLoaded("Sumo") then
				local file = readFile and readFile("/scripts/Sumo/modScript.lua")
				for name in (file or ""):gmatch("load%('([%w_]+)'%)") do
					if not extensions.isExtensionLoaded(name) then
						extensions.load(name)
						setExtensionUnloadMode(name, "manual")
					end
				end
			end
		end,
		function()
			if reloadUI then reloadUI() end
		end,
		function()
			if TriggerServerEvent then TriggerServerEvent("sumoClientReloaded", "") end
			say("reloaded to the new version, " .. #sumoExtensions() .. " extensions")
		end,
	}
	waitFrames = 2
end

function M.sumoReloadClient(data) -- JSON from the server: {"zips": ["SumoGamemode.zip", ...], "build": "..."}
	local ok, request = pcall(jsonDecode, data or "")
	local zips = ok and type(request) == "table" and request.zips or {}
	if #zips == 0 then return end
	say("new version " .. tostring(request.build or "") .. ", reloading")
	start(zips)
end

function M.onUpdate()
	if not steps then return end
	if waitFrames > 0 then waitFrames = waitFrames - 1 return end
	local step = table.remove(steps, 1)
	local ok, err = pcall(step)
	if not ok then
		log('E', SELF, "reload failed: " .. tostring(err))
		say("reload failed, rejoin to get the new version", 'E')
		steps = nil
		return
	end
	if #steps == 0 then steps = nil end
	waitFrames = 5
end

if AddEventHandler then AddEventHandler("sumoReloadClient", M.sumoReloadClient) end

return M
