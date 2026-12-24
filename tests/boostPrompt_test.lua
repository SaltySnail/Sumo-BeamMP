-- Tests for Client/lua/ge/extensions/SumoBoostPrompt.lua. Run from the repository root with LuaJIT, for example:
--   nvim -l tests/boostPrompt_test.lua
local P, shown, saved, file, capturing, inRound, recent, cars, saveWorks

local function device(name, pidvid, bindings)
	return { devname = name, contents = { name = name .. " pad", vidpid = pidvid, devicetype = "xinput", bindings = bindings } }
end

function deepcopy(t)
	if type(t) ~= "table" then return t end
	local copy = {}
	for k, v in pairs(t) do copy[k] = deepcopy(v) end
	return copy
end
_tr = function(key) return ({ up = "Shift up", menu = "Menu" })[key] or key end
jsonEncode = function(data) shown = deepcopy(data) return "{}" end
jsonReadFile = function() return deepcopy(file) end
jsonWriteFile = function(_, data) file = deepcopy(data) return true end
FS = { hashFile = function() return "hash" end }
log = function() end
setCEFTyping = function() end
Input = { setForwardRawEvents = function() end }
ActionMap = { enableBindingCapturing = function(on) capturing = on end }
be = { queueJS = function() end }
getAllVehicles = function()
	local list = {}
	for i in ipairs(cars) do list[i] = { getID = function() return i end } end
	return list
end
extensions = { core_vehicle_manager = { getVehicleData = function(id) return cars[id] and { vdata = { controller = cars[id] } } end } }
core_input_actions = { getActiveActions = function()
	return {
		shiftUp = { title = "up" }, toggleMenues = { title = "menu", actionMap = "First" },
		accept = { title = "accept", actionMap = "MissionUI" }, togglePABoost = { title = "boost" }
	}
end }
core_input_bindings = {
	getRecentDevices = function() return recent end,
	saveBindingsToDisk = function(contents)
		saved = contents
		if not saveWorks then return end
		for _, d in ipairs(core_input_bindings.bindings) do
			if d.contents.vidpid == contents.vidpid then d.contents = contents end
		end
	end
}
Sumo = { isSumoPlayerInRound = function() return inRound end }

local BOOST_CAR, NORMAL_CAR = { { fileName = "ab3" } }, { { fileName = "esc" } }
local function start()
	shown, saved, capturing, inRound, saveWorks = nil, nil, false, false, true
	recent, cars = { "xinput0", "mouse0", "keyboard0" }, { NORMAL_CAR, BOOST_CAR }
	core_input_bindings.bindings = {
		device("keyboard0", "kb", { { control = "b", action = "togglePABoost" } }),
		device("xinput0", "028e045e", { { control = "btn_a", action = "shiftUp" }, { control = "btn_a", action = "accept" },
			{ control = "btn_b", action = "accept" }, { control = "btn_start", action = "toggleMenues" } })
	}
	P = dofile("Client/lua/ge/extensions/SumoBoostPrompt.lua")
end
local function tick(seconds) for _ = 1, (seconds or 2) * 2 do P.onUpdate(0.5) end end
local function state() return shown and shown.state end
local function expect(value, wanted, what)
	if value ~= wanted then error(what .. ": expected " .. tostring(wanted) .. ", got " .. tostring(value), 2) end
end

-- who gets asked
file = nil
start() tick() expect(state(), "ask", "controller without a boost button")
expect(shown.deviceName, "xinput0 pad", "device name")
start() cars = { NORMAL_CAR } tick() expect(state(), nil, "no boost cars")
start() cars = {} tick() expect(state(), nil, "no cars")
start() recent = { "keyboard0", "xinput0" } tick() expect(state(), nil, "keyboard player with a pad plugged in")
start() recent = nil tick() expect(state(), nil, "no recent devices known")
start() table.insert(core_input_bindings.bindings[2].contents.bindings, { control = "btn_b", action = "togglePABoost" })
tick() expect(state(), nil, "already bound")
start() inRound = true tick() expect(state(), nil, "alive in a round")
inRound = false tick() expect(state(), "ask", "asked after the round")

-- using the mouse to click the popup must not close it, unplugging the controller must
start() tick() recent = { "mouse0", "xinput0" } tick() expect(state(), "ask", "mouse moved")
table.remove(core_input_bindings.bindings, 2) tick() expect(state(), "hidden", "unplugged")
start() tick() cars = {} tick() expect(state(), "hidden", "last boost car left")

-- a free button is saved right away, next to the existing bindings
start() tick() P.answer("pick") expect(state(), "listening", "listening") expect(capturing, true, "controls off")
expect(shown.device, "xinput0", "device to listen to")
P.captured("btn_b") expect(state(), "done", "bound") expect(capturing, false, "controls back on")
expect(#saved.bindings, 5, "other bindings kept") expect(saved.bindings[5].control, "btn_b", "control")
expect(saved.bindings[5].action, "togglePABoost", "action")
tick(6) expect(state(), "hidden", "closes itself") tick(6) expect(state(), "hidden", "does not come back")

-- a button in use asks first, menu-only actions don't count
start() tick() P.answer("pick") P.captured("btn_a") expect(state(), "taken", "taken") expect(saved, nil, "nothing saved yet")
expect(table.concat(shown.takenBy, ","), "Shift up", "what it does now") expect(capturing, false, "controls on while asking")
P.answer("pick") expect(state(), "listening", "pick another") P.captured("btn_start")
expect(table.concat(shown.takenBy, ","), "Menu", "the menu button is in use")
P.answer("use") expect(state(), "done", "use anyway") expect(saved.bindings[5].control, "btn_start", "the last button")

-- saving failed
start() saveWorks = false tick() P.answer("pick") P.captured("btn_b") expect(state(), "failed", "save failed")

-- listening always ends with the controls back on
local endings = {
	cancel = function() P.answer("cancel") expect(state(), "ask", "cancel") end,
	timeout = function() tick(11) expect(state(), "ask", "timeout") end,
	round = function() inRound = true tick() expect(state(), "hidden", "round") end,
	unplugged = function() table.remove(core_input_bindings.bindings, 2) tick() end,
	reload = function() P.onUiReady() expect(state(), "ask", "UI reload") end,
	leave = function() P.onClientEndMission() end,
	unload = function() P.onExtensionUnloaded() end
}
for name, finish in pairs(endings) do
	start() tick() P.answer("pick") expect(capturing, true, name) finish() expect(capturing, false, "controls after " .. name)
end

-- late or odd messages from the UI are ignored
start() tick() P.captured("btn_b") P.answer("use") expect(saved, nil, "not listening") expect(state(), "ask", "still asking")
P.answer("pick") P.captured(nil) P.captured("") P.captured("a'b") expect(saved, nil, "odd control") expect(state(), "listening", "still listening")

-- not now: until the player rejoins
start() tick() P.answer("later") expect(state(), "hidden", "later") tick(5) expect(state(), "hidden", "stays away")
P.onClientEndMission() tick() expect(state(), "ask", "asked again after rejoining") expect(file, nil, "nothing remembered")

-- don't ask again: remembered for this controller only
P.answer("never") expect(state(), "hidden", "never")
start() tick() expect(state(), nil, "remembered")
table.insert(core_input_bindings.bindings, device("wheel0", "c24f046d", {})) recent = { "wheel0" }
tick() expect(state(), "ask", "another device")

print("boostPrompt tests passed")
