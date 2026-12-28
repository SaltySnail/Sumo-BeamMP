-- Tests for the safezone countdown in Client/lua/ge/extensions/Sumo.lua: the circle and the alarm follow the server's clock
-- for any safezone length. Run from the repository root with LuaJIT (what the game uses), for example with Neovim:
--   nvim -l tests/safezoneTimer_test.lua
local function near(actual, expected, what)
	if type(actual) ~= "number" or math.abs(actual - expected) > 0.001 then
		error(what .. ": expected " .. tostring(expected) .. ", got " .. tostring(actual), 2)
	end
end

local now = 1000
package.loaded.socket = {gettime = function() return now end}

-- stands in for everything of the game this test doesn't look at
local anything = {}
setmetatable(anything, {
	__index = function() return anything end, __newindex = function() end, __call = function() return anything end,
	__add = function() return anything end, __sub = function() return anything end, __mul = function() return anything end,
	__unm = function() return anything end, __concat = function() return "" end,
})
local circle, pulses, removed = nil, {}, 0
local layouts, menuHides = {}, 0
local message
guihooks = {
	trigger = function(name, data)
		if name == "sumoSyncTimer" then circle = data end
		if name == "sumoAnimateCircleSize" then table.insert(pulses, message.time - 1) end
		if name == "MenuHide" then menuHides = menuHides + 1 end
		if name == "sumoRemoveTimer" then removed = removed + 1 end
	end,
	message = function() end,
}
MPVehicleGE = setmetatable({getOwnMap = function() return {} end}, {__index = function() return anything end})
be = setmetatable({getPlayerVehicle = function() return nil end}, {__index = function() return function() end end})
core_gamestate = {setGameState = function(_, layout) table.insert(layouts, layout or "other") end}
MPConfig = {getNickname = function() return "Me" end}
jsonDecode = function(data) return data end
jsonEncode = function() return "" end
dump = function() return "" end
extensions = setmetatable({getLoadedExtensionsNames = function() return {} end}, {__index = function() return anything end})
setmetatable(_G, {__index = function(_, name)
	if name == "MPGameNetwork" or name == "TriggerServerEvent" or name == "editor" then return nil end
	return anything
end})
local realPrint = print
print = function() end
local S = dofile("Client/lua/ge/extensions/Sumo.lua")
-- the circle is drawn by the status bar (claude/sumo-status-bar): read what Sumo.lua sends it
local barState
callSumoStatusBar = function(method, data) if method == "state" then barState = data end end
-- the alarm in the last seconds of a safezone is a sound now, the status bar pulses the circle itself
Engine = {Audio = {playOnce = function(_, sound) if tostring(sound):find("timerTick") then table.insert(pulses, message.time - 1) end end}}
local openMenu -- the ctrl+s menu is an overlay, not a layout
S.showSumoOverlay = function(name, open) openMenu = open and name or nil end
S.setSumoArenasData({Star = {goals = {}, spawnLocations = {}}})
S.setSumoCurrentArena("Star")

-- what the server sends every second, sentTime is the game time that passed
local function tick(fields)
	fields.time = fields.time + 1 -- the server counts up before it sends
	message = setmetatable(fields, {__concat = function() return "" end})
	S.updateSumoGameState(message)
end
local function frame()
	barState = nil
	S.onPreRender(0.016)
	pushSumoStatusBar()
	if not barState or not barState.zoneLength then return nil end
	return barState.zoneElapsed / barState.zoneLength
end

tick({time = 0, gameRunning = true, gameEnding = false, roundLength = 300, safezoneLength = 45, safezoneEndTime = 45, players = {}, endtime = -1, safezoneEndAlarm = true})
near(frame(), 0, "circle at the start")
now = now + 0.5
near(frame(), 0.5 / 45, "it moves between the server's messages")
now = now - 0.5

pulses = {}
for second = 1, 44 do
	now = now + 1
	tick({time = second})
	near(frame(), second / 45, "circle at " .. second)
end
assert(table.concat(pulses, " ") == "39 40 41 42 43 44", "the alarm pulses in the last 6 seconds, got " .. table.concat(pulses, " "))

now = now + 1
tick({time = 45, safezoneEndTime = 90})
near(frame(), 0, "a new safezone starts a new circle")

now = now + 60 -- the server hangs
near(frame(), 1, "the circle stays full until the server closes the safezone")
tick({time = 60})
near(frame(), 15 / 45, "and goes back to the server's time")

-- a safezone with another length halfway a round
now = now + 1
tick({time = 90, safezoneLength = 10, safezoneEndTime = 100})
pulses = {}
for second = 91, 99 do
	now = now + 1
	tick({time = second})
	near(frame(), (second - 90) / 10, "short circle at " .. second)
end
assert(table.concat(pulses, " ") == "94 95 96 97 98 99", "the alarm fits the short safezone, got " .. table.concat(pulses, " "))

-- a client that hears about the round halfway a safezone
S.onSumoGameEnd()
assert(frame() == nil, "no circle after the round")
tick({time = 120, safezoneLength = 40, safezoneEndTime = 140})
near(frame(), 0.5, "halfway a safezone")

-- a new round doesn't show the circle of the last one
S.onSumoGameEnd()
tick({time = -9, safezoneLength = 30, safezoneEndTime = 30})
assert(frame() == nil, "no circle during the countdown")

-- a player who joins halfway a round only gets the countdown: no round rules, no closed menus
S.onSumoGameEnd()
S.receiveSumoGameState({players = {}, settings = {}, gameEnding = true, endtime = 90}) -- reconnected after an earlier round
layouts, menuHides = {}, 0
S.watchSumoRound({time = 101, safezoneLength = 40, safezoneEndTime = 120}) -- server time 100
near(frame(), 0.5, "joiner's circle")
tick({time = 101})
assert(#layouts == 0, "the welcome screen comes first")
S.onScenarioUIReady("play") -- closes the welcome screen
S.onPreRender(2)
assert(openMenu == nil, "no ctrl+s menu with the join prompt")
S.onToggleSumoMenu()
tick({time = 102})
assert(openMenu == "sumomenu" and #layouts == 0, "a menu they open themselves stays open")
S.onToggleSumoMenu()
tick({time = 103})
assert(openMenu == nil and layouts[#layouts] == "sumo", "then the screen with the circle and the spectator bar, got " .. tostring(layouts[#layouts]))
local count = #layouts
tick({time = 104})
assert(#layouts == count, "the layout is only switched once")
now = now + 4
near(frame(), 0.7, "it keeps running")
assert(menuHides == 0, "a joiner's menus are not closed")
now = now + 12
tick({time = 120, safezoneEndTime = 160})
near(frame(), 0, "next safezone")
S.onSumoGameEnd()
assert(frame() == nil, "no circle after the round")
count = #layouts
tick({time = 5})
assert(frame() == nil and #layouts == count, "nothing is watched after the round")

-- a player who joins halfway a round without a car spectates it
HeliCam = false -- the plain camera, the helicopter has its own test
local focused, own, spectator, cars = {}, {}, nil, {Anna = 5, Bob = 6, Zoe = 7}
rawset(MPVehicleGE, "focusCameraOnPlayer", function(name) table.insert(focused, name) end)
rawset(MPVehicleGE, "getOwnMap", function() return own end)
rawset(MPVehicleGE, "getPlayerByName", function(name) return {vehicles = {{gameVehicleID = cars[name] or -1}}} end)
local trigger = guihooks.trigger
guihooks.trigger = function(name, data) if name == "sumoStageState" then spectator = data.spectator end trigger(name, data) end
local second
local function join()
	focused, own, second = {}, {}, 200
	S.watchSumoRound({time = 200, safezoneLength = 40, safezoneEndTime = 900, players = {Anna = {dead = true}, Bob = {dead = false}, Zoe = {dead = false}}})
end
local function seconds(n, fields)
	for i = 1, n do
		second = second + 1
		local message = i == 1 and fields or {}
		message.time = second
		tick(message)
	end
end
join()
cars.Bob, cars.Zoe = nil, nil
seconds(3)
assert(#focused == 0, "nobody's car is here yet")
cars.Bob, cars.Zoe = 6, 7
seconds(5)
assert(table.concat(focused, " ") == "Bob", "the first one alive, once, got " .. table.concat(focused, " "))
assert(spectator.active and spectator.target == "Bob" and spectator.aliveCount == 2 and spectator.total == 3 and not spectator.inRound, "with the spectator bar")
S.spectatePlayer("Zoe")
seconds(5)
assert(focused[#focused] == "Zoe" and #focused == 2, "they can pick someone else")
seconds(2, {players = {Zoe = {dead = true}}})
assert(#focused == 2, "looks at how Zoe went out")
seconds(2)
assert(focused[#focused] == "Bob", "then at who is left")
S.sumoStopSpectating()
local seen = #focused
seconds(5)
assert(#focused == seen, "stopping it is respected")
S.onSumoGameEnd()
S.setSumoStage({name = "idle"})
assert(not spectator.active, "no bar after the round")

join()
seconds(2)
assert(focused[1] == "Bob", "the next time they join too")
own = {[9] = {}}
seconds(3)
assert(focused[#focused] == "Me" and #focused == 2, "spawning a car gives them their own view")
S.onSumoGameEnd()
join()
own = {[9] = {}}
seconds(5)
assert(#focused == 0, "not with a car of their own")
S.onSumoGameEnd()
join()
S.setAutoSpectate(false)
seconds(5)
assert(#focused == 0, "not when they turned automatic spectating off")
S.setAutoSpectate(true)
S.onSumoGameEnd()

realPrint("all safezone timer tests passed")
