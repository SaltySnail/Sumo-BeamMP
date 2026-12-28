-- Tests that a player who (re)joins gets rid of the arena of a round that ended while they were gone. Run from the repository root:
--   nvim -l tests/joinLeftovers_test.lua
local anything = {}
setmetatable(anything, {
	__index = function() return anything end, __newindex = function() end, __call = function() return anything end,
	__concat = function() return "" end,
})
local objects = {}
scenetree = setmetatable({
	getAllObjects = function() local names = {} for name in pairs(objects) do table.insert(names, name) end return names end,
	findObject = function(name) return objects[name] and {delete = function() objects[name] = nil end} end,
}, {__index = function() return anything end})
be = setmetatable({}, {__index = function() return function() end end})
MPVehicleGE = setmetatable({getOwnMap = function() return {} end}, {__index = function() return function() end end})
MPConfig = {getNickname = function() return "Me" end}
jsonDecode = function(data) return data end
local restored, partsCleared, state = 0, 0, nil
guihooks = {trigger = function(name, data) if name == "sumoStageState" then state = data end end, message = function() end}
SumoEnvironment = setmetatable({restore = function() restored = restored + 1 end}, {__index = function() return function() end end})
SumoMovers = setmetatable({clear = function() partsCleared = partsCleared + 1 end}, {__index = function() return function() end end})
extensions = setmetatable({getLoadedExtensionsNames = function() return {} end}, {__index = function() return anything end})
package.loaded.socket = {gettime = function() return 1000 end}
setmetatable(_G, {__index = function(_, name)
	if name == "MPGameNetwork" or name == "TriggerServerEvent" or name == "editor" or name == "HeliCam" or name:match("^sumoAdminOn") then return nil end
	return anything
end})
local realPrint = print
print = function() end
local S = dofile("Client/lua/ge/extensions/Sumo.lua")

-- the arenas of two rounds from before the scripts were loaded, it doesn't know about them
objects = {sumoObstacles_Clockwork = true, sumoObstacles_EventHorizon = true, goal1 = true, goal1TSStatic = true, goalpost = true, ground = true}
S.receiveSumoGameState({gameRunning = true, players = {Bob = {dead = false}}})
S.clearSumoLeftovers()
assert(objects.goalpost and objects.ground, "the level itself stays")
objects.goalpost, objects.ground = nil, nil
assert(next(objects) == nil, "still there: " .. tostring(next(objects)))
assert(restored == 1 and partsCleared == 1, "the level's weather is back and the moving parts are gone")
assert(state and not state.spectator.active, "no round to spectate")

restored = 0
S.clearSumoLeftovers()
assert(restored == 0, "nothing to do when there is nothing left")

objects = {SumoObstacles = true, sumoObstacles_Grid = true}
S.clearSumoLeftovers()
assert(objects.SumoObstacles and objects.sumoObstacles_Grid, "an arena that is being edited stays")
realPrint("joinLeftovers: ok")
