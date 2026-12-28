-- Tests for when a game reports that it has loaded the cars of the round (Client/lua/ge/extensions/Sumo.lua).
-- Run from the repository root with LuaJIT (what the game uses), for example with Neovim:
--   nvim -l tests/roundLoad_test.lua
local anything = {} -- stands in for everything of the game this test doesn't look at
setmetatable(anything, {
	__index = function() return anything end, __newindex = function() end, __call = function() return anything end,
	__add = function() return anything end, __sub = function() return anything end, __mul = function() return anything end,
	__unm = function() return anything end, __concat = function() return "" end,
})
package.loaded.socket = {gettime = function() return 1000 end}

local vehicles, objects, held, reports, orbits = {}, {}, {}, 0, 0
MPVehicleGE = setmetatable({
	getVehicles = function() return vehicles end,
	getOwnMap = function()
		local own = {}
		for _, v in pairs(vehicles) do if v.ownerName == "Me" and v.gameVehicleID ~= -1 then own[v.gameVehicleID] = v end end
		return own
	end,
	applyQueuedEvents = function() for _, show in ipairs(held) do show() end held = {} end,
}, {__index = function() return anything end})
be = setmetatable({getObjectByID = function(_, id) return objects[id] end, getPlayerVehicle = function() end},
	{__index = function() return function() end end})
core_camera = setmetatable({setVehicleCameraByNameWithId = function() orbits = orbits + 1 end}, {__index = function() return anything end})
MPConfig = {getNickname = function() return "Me" end}
TriggerServerEvent = function(name) if name == "sumoRoundReady" then reports = reports + 1 end end
jsonDecode = function(data) return data end
jsonEncode = function() return "" end
dump = function() return "" end
extensions = setmetatable({getLoadedExtensionsNames = function() return {} end}, {__index = function() return anything end})
setmetatable(_G, {__index = function(_, name)
	if name == "MPGameNetwork" or name == "editor" then return nil end
	return anything
end})
local realPrint = print
print = function() end
dofile("Client/lua/ge/extensions/Sumo.lua")
spawnSumoRandomVehicle = function() end -- the test puts the cars there itself

local function equal(actual, expected, what)
	if actual ~= expected then error(what .. ": expected " .. tostring(expected) .. ", got " .. tostring(actual), 2) end
end
local function car(slot, owner, id) vehicles[slot], objects[id] = {ownerName = owner, gameVehicleID = id, isSpawned = true}, true end
local function message(fields) return setmetatable(fields, {__concat = function() return "" end}) end
local now
local function second() now = now + 1 updateSumoGameState(message({time = now})) end
local function round(players) -- up to the moment the server goes on because every car was reported to it
	vehicles, objects, held, reports, orbits = {}, {}, {}, 0, 0
	car("0-0", "Me", 1)
	car("1-0", "Friend", 2)
	local inRound = {}
	for _, name in ipairs(players or {"Me", "Friend"}) do inRound[name] = {} end
	now = -44
	receiveSumoGameState(message({time = now, gameRunning = true, gameEnding = false, randomVehicles = true, randomVehicleStartWaitTime = -45,
		roundLength = 300, safezoneLength = 45, safezoneEndTime = 45, players = inRound, endtime = -1}))
	second() second()
end

round()
for _ = 1, 5 do second() end
equal(reports, 0, "reports while only the cars of the last round are there")
car("0-0", "Me", 3)
for _ = 1, 3 do second() end
equal(reports, 0, "reports while the friend's old car is there")
car("1-0", "Friend", 4)
second()
equal(reports, 0, "a second to settle")
second()
equal(reports, 1, "reports with both cars")
assert(orbits > 0, "the camera")
for _ = 1, 40 do second() end
equal(reports, 1, "reports once")

round()
car("0-0", "Me", 3)
vehicles["1-0"] = {ownerName = "Friend", gameVehicleID = -1, isSpawned = false} -- BeamMP holds it back
held = {function() car("1-0", "Friend", 4) end}
second() second()
equal(reports, 1, "a car that BeamMP held back is let in")

round()
car("0-0", "Me", 3)
car("1-0", "Friend", 4)
objects[4] = nil
for _ = 1, 5 do second() end
equal(reports, 0, "a car that is listed but not in the game")

round()
car("0-0", "Me", 3)
updateSumoGameState(message({time = now + 1, players = {Friend = "remove"}})) -- took too long
now = now + 1
second()
equal(reports, 1, "nobody waits for a player who is out")

round({"Friend"})
car("1-0", "Friend", 4)
for _ = 1, 40 do second() end
equal(reports, 0, "a spectator doesn't report")

round()
for _ = 1, 38 do second() end
car("0-0", "Me", 3)
car("1-0", "Friend", 4)
for _ = 1, 10 do second() end
equal(reports, 0, "too late to be of use")

realPrint("roundLoad_test: all passed")
