-- Tests for Client/lua/ge/extensions/SumoBoostBar.lua. Run from the repository root:
--   texlua tests/boostBar_test.lua
local js = {}
local playerVehicle, own = 7, {[7] = true}
FS = {hashFile = function() return "abc" end}
be = {queueJS = function(_, code) table.insert(js, code) end, getPlayerVehicleID = function() return playerVehicle end,
	getObjectByID = function() return {color = {x = 1, y = 0.5, z = 0, w = 1}, colorPalette0 = {x = 0, y = 0, z = 1, w = 1}} end}
MPVehicleGE = {isOwn = function(id) return own[id] == true end}
local online = true
MPCoreNetwork = {isMPSession = function() return online end}
local decoded -- stands in for the JSON, the tests only look at the button
function jsonDecode() decoded = {kind = decoded and decoded.kind or "tank", flame = decoded and decoded.flame} return decoded end
function jsonEncode(state) return "STATE:" .. tostring(state.key) .. ":" .. tostring(state.keyboard) end
local recent = {"keyboard0", "xinput0"}
local function binding(action, control) return {action = action, control = control} end
core_input_bindings = {
	bindings = {
		{devname = "keyboard0", contents = {bindings = {binding("horn", "h"), binding("togglePABoost", "b"), binding("toggleNitrousOxide", "n")}}},
		{devname = "xinput0", contents = {bindings = {binding("togglePABoost", "btn_x")}}}
	},
	getRecentDevices = function() return recent end
}

local bar = dofile("Client/lua/ge/extensions/SumoBoostBar.lua")
local function last() return js[#js] end
local function shows(text) return last():find("w.sumoBoostBarData = " .. text .. ";", 1, true) ~= nil end

bar.onState(7, "{}")
assert(shows("STATE:b:true"), last())
assert(last():find("/ui/modules/sumoBoostBar/sumoBoostBar.js?v=abc", 1, true))

-- the button of the device used last, or else any
recent = {"xinput0", "keyboard0"}
bar.onUpdate(1.1)
bar.onState(7, "{}")
assert(shows("STATE:btn_x:false"))
decoded = {kind = "nitrous"}
bar.onState(7, "{}")
assert(shows("STATE:n:true"), "nitrous has its own button, only on the keyboard here")
decoded = nil
core_input_bindings.bindings[2].contents.bindings[1].unused = true
bar.onUpdate(1.1)
bar.onState(7, "{}")
assert(shows("STATE:b:true"))

-- flames in the paint of the car
for flame, paint in pairs({slot1 = "1 0.5 0", slot2 = "0 0 1", cyan = ""}) do
	decoded = {flame = flame}
	bar.onState(7, "{}")
	assert(table.concat(decoded.paint or {}, " ") == paint, flame)
end
decoded = nil

-- a config without boost hides it, once
bar.onState(7, "null")
assert(shows("null"))
local count = #js
bar.onState(7, "null")
assert(#js == count)

-- not for the cars of others: they aren't the player's vehicle, or the player spectates them
bar.onState(7, "{}")
count = #js
bar.onState(8, "{}")
assert(#js == count)
playerVehicle = 8
bar.onVehicleSwitched(7, 8)
assert(shows("null"))
count = #js
bar.onState(8, "{}")
assert(#js == count)
online = false -- singleplayer has no owners
bar.onState(8, "{}")
assert(shows("STATE:b:true"))

-- the car is deleted
bar.onVehicleDestroyed(7)
assert(shows("STATE:b:true"))
bar.onVehicleDestroyed(8)
assert(shows("null"))

core_input_bindings = nil -- not loaded yet
bar.onUpdate(1.1)
bar.onState(8, "{}")
assert(shows("STATE:nil:nil"))
bar.onExtensionUnloaded()
assert(last():find("sumoBoostBar.remove()", 1, true))

print("boostBar.lua: all tests passed")
