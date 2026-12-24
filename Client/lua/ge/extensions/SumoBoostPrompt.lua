-- Asks players with a controller or wheel to pick a button for the boost of the holiday cars (controller/ab3.lua).
-- It only has a default key on the keyboard. The popup is Client/ui/modules/sumoBoostPrompt/sumoBoostPrompt.js, this
-- file decides when it shows and what it shows. Tests: tests/boostPrompt_test.lua
local M = {}

local ACTION = "togglePABoost" -- core/input/actions/PAafterburner.json
local BOOST_CONTROLLER = "ab3"
local SCRIPT = "/ui/modules/sumoBoostPrompt/sumoBoostPrompt.js"
local SETTINGS = "settings/sumoBoostPrompt.json" -- {ignored = {[vendor/product id] = true}}
local CHECK_INTERVAL = 1 -- s
local LISTEN_TIME = 10 -- s
local RESULT_TIME = 4 -- s, how long "Boost is on X" stays

local state = "hidden" -- hidden, ask, listening, taken, done or failed
local device -- the devname the popup is about, like xinput0
local control -- the picked button, while it is taken or done
local dismissed = false -- "Not now", until the player rejoins
local checkTimer, stateTimer = 0, nil
local listening = false
local scriptVersion

-- The game's normal controls are off while listening, so the picked button doesn't also shift or open a menu
local function setListening(on)
	if listening == on then return end
	listening = on
	ActionMap.enableBindingCapturing(on)
	Input.setForwardRawEvents(on)
	setCEFTyping(on)
end

local function getDevice(devname)
	for _, entry in ipairs(core_input_bindings and core_input_bindings.bindings or {}) do
		if entry.devname == devname then return entry.contents end
	end
end

local function hasBoostButton(contents)
	for _, binding in ipairs(contents.bindings) do
		if binding.action == ACTION then return true end
	end
	return false
end

-- What the button already does while driving. Actions with an action map of their own only work in menus, photo mode
-- and so on; "Normal" and "First" always work.
local function getOtherUses(contents, button)
	local actions, titles = core_input_actions.getActiveActions(), {}
	for _, binding in ipairs(contents.bindings) do
		local action = binding.control == button and not binding.unused and binding.action ~= ACTION and actions[binding.action]
		if action and (not action.actionMap or action.actionMap == "Normal" or action.actionMap == "First") then
			table.insert(titles, _tr and _tr(action.title) or action.title)
		end
	end
	return titles
end

local function isBoostCarOnServer()
	for _, veh in ipairs(getAllVehicles()) do
		local data = extensions.core_vehicle_manager.getVehicleData(veh:getID())
		for _, controller in pairs(data and data.vdata and data.vdata.controller or {}) do
			if type(controller) == "table" and controller.fileName == BOOST_CONTROLLER then return true end
		end
	end
	return false
end

local function readIgnored()
	local data = jsonReadFile(SETTINGS)
	return type(data) == "table" and type(data.ignored) == "table" and data.ignored or {}
end

-- The device the player is using, when it is a controller without a boost button
local function findDeviceToAsk()
	local recent = core_input_bindings and core_input_bindings.getRecentDevices()
	local devname = type(recent) == "table" and recent[1]
	if not devname or devname:find("^keyboard") or devname:find("^mouse") then return end
	local contents = getDevice(devname)
	if not contents or hasBoostButton(contents) or readIgnored()[contents.vidpid] then return end
	return devname
end

local function pushUi(note)
	local contents = device and getDevice(device)
	local data = jsonEncode({
		state = state,
		device = device,
		deviceName = contents and contents.name,
		control = control,
		takenBy = state == "taken" and contents and getOtherUses(contents, control) or nil,
		seconds = LISTEN_TIME,
		note = note
	})
	if state == "hidden" then
		be:queueJS("delete window.sumoBoostPromptData; if (window.sumoBoostPrompt) window.sumoBoostPrompt.show(" .. data .. ")")
		return
	end
	scriptVersion = scriptVersion or tostring(FS:hashFile(SCRIPT)) -- a new version of the mod must not use the cached script
	be:queueJS(string.format([[(function() {
		var w = window, src = "%s?v=%s";
		w.sumoBoostPromptData = %s;
		if (w.sumoBoostPrompt && w.sumoBoostPromptSrc === src) { w.sumoBoostPrompt.show(w.sumoBoostPromptData); return; }
		if (w.sumoBoostPromptSrc === src) return; // still loading, shows the latest data when it is done
		w.sumoBoostPromptSrc = src;
		var script = document.createElement("script");
		script.src = src;
		script.onerror = function() { delete w.sumoBoostPromptSrc; };
		document.head.appendChild(script);
	})()]], SCRIPT, scriptVersion, data))
end

local function setState(newState, note)
	state = newState
	setListening(state == "listening")
	stateTimer = state == "listening" and LISTEN_TIME or (state == "done" or state == "failed") and RESULT_TIME or nil
	if state == "hidden" then device, control = nil, nil end
	pushUi(note)
end

local function hide()
	if state ~= "hidden" then setState("hidden") end
end

local function bind()
	local contents = deepcopy(getDevice(device))
	table.insert(contents.bindings, { control = control, action = ACTION })
	core_input_bindings.saveBindingsToDisk(contents) -- the same as the Controls menu, also reloads the bindings
	local saved = getDevice(device)
	setState(saved and hasBoostButton(saved) and "done" or "failed")
end

function M.answer(choice) -- the buttons of the popup
	if state == "hidden" then return end
	if choice == "pick" and state ~= "listening" and getDevice(device) then
		control = nil
		setState("listening")
	elseif choice == "use" and state == "taken" and getDevice(device) then
		bind()
	elseif choice == "cancel" and state == "listening" then
		setState("ask")
	elseif choice == "later" then
		dismissed = true
		hide()
	elseif choice == "never" then
		local contents = getDevice(device)
		if contents then
			local ignored = readIgnored()
			ignored[contents.vidpid] = true
			jsonWriteFile(SETTINGS, { ignored = ignored }, true)
		end
		hide()
	end
end

function M.captured(button) -- the player pressed a button while listening
	if state ~= "listening" or type(button) ~= "string" or not button:find("^[%w_]+$") then return end
	local contents = getDevice(device)
	if not contents then return hide() end
	control = button
	if #getOtherUses(contents, button) > 0 then setState("taken") else bind() end
end

local function check()
	local playing = Sumo and Sumo.isSumoPlayerInRound and Sumo.isSumoPlayerInRound()
	if state == "hidden" then
		if dismissed or playing then return end
		local devname = findDeviceToAsk()
		if devname and isBoostCarOnServer() then
			device = devname
			setState("ask")
		end
	elseif state ~= "done" and state ~= "failed" then -- moving the mouse to click the popup doesn't change the device
		local contents = getDevice(device)
		if playing or not contents or hasBoostButton(contents) or not isBoostCarOnServer() then hide() end
	end
end

function M.onUpdate(dt)
	if stateTimer then
		stateTimer = stateTimer - dt
		if stateTimer <= 0 then
			if state == "listening" then
				setState("ask", "No button pressed.")
			else
				if state == "failed" then dismissed = true end -- don't keep asking for something that doesn't work
				hide()
			end
		end
	end
	checkTimer = checkTimer - dt
	if checkTimer > 0 then return end
	checkTimer = CHECK_INTERVAL
	check()
end

function M.onUiReady() -- the UI was reloaded, which removed the popup
	if state == "hidden" then return end
	if state == "listening" then setState("ask") else pushUi() end
end

function M.onClientEndMission() -- left the server
	dismissed = false
	hide()
end

function M.onExtensionUnloaded()
	hide()
end

return M
