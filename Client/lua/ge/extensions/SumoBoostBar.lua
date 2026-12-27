-- Shows the boost of the player's own car at the bottom of the screen. The car sends its state (vehicle/extensions/auto/
-- SumoBoostState.lua), Client/ui/modules/sumoBoostBar/sumoBoostBar.js draws it. Tests: tests/boostBar_test.lua
local M = {}

local SCRIPT = "/ui/modules/sumoBoostBar/sumoBoostBar.js"
local BOOST_ACTION = "togglePABoost" -- core/input/actions/PAafterburner.json
local NITROUS_ACTION = "toggleNitrousOxide"
local PAINTS = {slot1 = "color", slot2 = "colorPalette0", slot3 = "colorPalette1"} -- flames with the paint of the car
local KEY_INTERVAL = 1 -- s

local shownVehicle -- the id of the car the bar is about
local scriptVersion
local keys = {} -- [action] = {control, isKeyboard}, looked up once in a while
local keyTimer = 0

local function show(data) -- JSON, "null" hides the bar
	scriptVersion = scriptVersion or tostring(FS:hashFile(SCRIPT)) -- a new version of the mod must not use the cached script
	be:queueJS(string.format([[(function() {
		var w = window, src = "%s?v=%s";
		w.sumoBoostBarData = %s;
		if (w.sumoBoostBarSrc === src) { if (w.sumoBoostBar) w.sumoBoostBar.show(w.sumoBoostBarData); return; }
		w.sumoBoostBarSrc = src;
		if (w.sumoBoostBar) w.sumoBoostBar.remove();
		var script = document.createElement("script");
		script.src = src;
		script.onerror = function() { delete w.sumoBoostBarSrc; };
		document.head.appendChild(script);
	})()]], SCRIPT, scriptVersion, data))
end

local function hide()
	if not shownVehicle then return end
	shownVehicle = nil
	show("null")
end

-- The button for an action, on the device the player used last if it has one there
local function findKey(action)
	local rank = {}
	local recent = core_input_bindings and core_input_bindings.getRecentDevices and core_input_bindings.getRecentDevices()
	for i, devname in ipairs(type(recent) == "table" and recent or {}) do rank[devname] = i end
	local best, bestRank
	for _, device in ipairs(core_input_bindings and core_input_bindings.bindings or {}) do
		for _, binding in ipairs(device.contents.bindings) do
			local deviceRank = rank[device.devname] or 100
			if binding.action == action and not binding.unused and (not best or deviceRank < bestRank) then
				best, bestRank = {binding.control, device.devname:find("^keyboard") ~= nil}, deviceRank
			end
		end
	end
	return best
end

local function getKey(action)
	if keys[action] == nil then keys[action] = findKey(action) or false end
	return keys[action]
end

function M.onState(vehID, data)
	if vehID ~= be:getPlayerVehicleID(0) then return end
	if MPVehicleGE and MPCoreNetwork and MPCoreNetwork.isMPSession() and not MPVehicleGE.isOwn(vehID) then return hide() end -- spectating
	local state = data ~= "null" and jsonDecode(data)
	if type(state) ~= "table" then return hide() end
	local key = getKey(state.kind == "nitrous" and NITROUS_ACTION or BOOST_ACTION)
	if key then state.key, state.keyboard = key[1], key[2] end
	local vehicle = PAINTS[state.flame] and be:getObjectByID(vehID)
	if vehicle then
		local paint = vehicle[PAINTS[state.flame]]
		state.paint = {paint.x, paint.y, paint.z} -- linear, like the emissive colors of the materials
	end
	shownVehicle = vehID
	show(jsonEncode(state))
end

function M.onUpdate(dt)
	keyTimer = keyTimer + dt
	if keyTimer < KEY_INTERVAL then return end
	keyTimer, keys = 0, {}
end

function M.onVehicleSwitched(_, vehID)
	if vehID ~= shownVehicle then hide() end
end

function M.onVehicleDestroyed(vehID)
	if vehID == shownVehicle then hide() end
end

function M.onExtensionUnloaded()
	be:queueJS("delete window.sumoBoostBarData; delete window.sumoBoostBarSrc; if (window.sumoBoostBar) window.sumoBoostBar.remove()")
end

return M
