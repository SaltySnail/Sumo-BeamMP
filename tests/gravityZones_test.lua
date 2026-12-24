-- Tests for the gravity zones in Client/lua/ge/extensions/Sumo.lua: cars get a zone's gravity while they are in it and
-- their normal gravity back afterwards, also when the arena disappears around them.
-- Run from the repository root with LuaJIT (what the game uses), for example with Neovim:
--   nvim -l tests/gravityZones_test.lua
local anything = {} -- stands in for everything of the game this test doesn't look at
setmetatable(anything, {
	__index = function() return anything end, __newindex = function() end, __call = function() return anything end,
	__add = function() return anything end, __sub = function() return anything end, __mul = function() return anything end,
	__unm = function() return anything end, __concat = function() return "" end,
})

local gravity, pushes, guides = {}, {}, {}
local function car(id, velocity, facing)
	return {
		queueLuaCommand = function(_, command)
			local value = command:match("^obj:setGravity%((.-)%)$")
			if value then gravity[id] = tonumber(value) end
			guides[id] = command:match("SumoFloat%.setGuide%((.-)%)") or guides[id]
		end,
		getVelocity = function() return velocity end,
		getDirectionVector = function() return facing end,
		getRefNodeId = function() return 0 end,
		applyClusterVelocityScaleAdd = function(_, _, scale, x, y, z) table.insert(pushes, {id = id, scale = scale, x = x, y = y, z = z}) end,
	}
end
local cars = {
	[1] = car(1, {x = 0, y = 12, z = 3}, {x = 1, y = 0, z = 0}), -- mine, driving north
	[2] = car(2, {x = 9, y = 0, z = 0}, {x = 1, y = 0, z = 0}), -- someone else's
	[3] = car(3, {x = 0.1, y = 0, z = 0}, {x = 0, y = -1, z = 0}), -- mine, standing still, facing south
}
getObjectByID = function(id) return cars[id] end
be = setmetatable({
	getObjectByID = function(_, id) return cars[id] end,
	queueAllObjectLua = function(_, command) for _, c in pairs(cars) do c:queueLuaCommand(command) end end,
}, {__index = function() return function() end end})
MPVehicleGE = setmetatable({
	isOwn = function(id) return id ~= 2 end, getOwnMap = function() return {} end,
}, {__index = function() return anything end})
MPConfig = {getNickname = function() return "Me" end}
jsonDecode = function(data) return data end
jsonEncode = function() return "" end
writeFile = function() return true end
dump = function() return "" end
extensions = setmetatable({getLoadedExtensionsNames = function() return {} end}, {__index = function() return anything end})
package.loaded.socket = {gettime = function() return 1000 end}
setmetatable(_G, {__index = function(_, name)
	if name == "MPGameNetwork" or name == "TriggerServerEvent" or name == "editor" then return nil end
	return anything
end})
local realPrint = print
print = function() end
local S = dofile("Client/lua/ge/extensions/Sumo.lua")

local function trigger(event, carID, zone, strength, push, guide)
	S.onSumoGravityTrigger({event = event, subjectID = carID, triggerID = zone}, strength, push, guide)
end
local function expect(carID, value, what)
	if gravity[carID] ~= value then error(what .. ": expected " .. value .. ", got " .. tostring(gravity[carID]), 2) end
end

trigger("enter", 1, 100, -3.5)
expect(1, -3.5, "low gravity in the zone")
assert(#pushes == 0, "no push unless the zone asks for one")
trigger("exit", 1, 100, -3.5)
expect(1, -9.81, "normal gravity after leaving")

trigger("enter", 1, 100, 0)
trigger("enter", 1, 101, -3.5)
expect(1, 0, "the lightest of two overlapping zones wins")
trigger("exit", 1, 100, 0)
expect(1, -3.5, "still in the other zone")
trigger("exit", 1, 101, -3.5)
expect(1, -9.81, "out of both zones")

trigger("enter", 1, 100, 0, 6)
assert(#pushes == 1 and pushes[1].scale == 1 and pushes[1].x == 0 and math.abs(pushes[1].y - 6) < 1e-6, "pushed the way it drives")
trigger("tick", 1, 100, 0, 6)
assert(#pushes == 1, "pushed only when entering")
trigger("enter", 2, 100, 0, 6)
expect(2, 0, "other players' cars float too")
assert(#pushes == 1, "but their own game pushes them")
trigger("enter", 3, 100, 0, 6)
assert(#pushes == 2 and math.abs(pushes[2].y + 6) < 1e-6, "a car standing still is pushed the way it faces")

local east, north = {0, 0, 45, 0, 435}, {0, 0, 0, 45, 435}
trigger("exit", 1, 100, 0)
trigger("enter", 1, 200, 0, 6, east)
assert(guides[1] == "0,0,45,0,435", "my car is guided across")
trigger("enter", 1, 201, 0, 6, north)
assert(guides[1] == "0,0,45,0,435", "the first of two overlapping zones keeps guiding")
trigger("exit", 1, 200, 0, 6, east)
assert(guides[1] == "0,0,0,45,435", "then the other one takes over")
guides = {}
S.onVehicleResetted(1)
assert(guides[1] == "0,0,0,45,435", "a reset car is still guided")
trigger("exit", 1, 201, 0, 6, north)
assert(guides[1] == "", "no guide after leaving")
trigger("enter", 2, 200, 0, 6, east)
assert(guides[2] == nil, "other players' cars are guided by their own game")
trigger("exit", 2, 200, 0, 6, east)
trigger("enter", 1, 200, 0, 6, east)

gravity = {}
S.onVehicleResetted(1)
expect(1, 0, "a reset car keeps the zone's gravity")
S.onVehicleDestroyed(3)
cars[3] = car(3, {x = 0, y = 0, z = 0}, {x = 1, y = 0, z = 0})
trigger("enter", 3, 101, -3.5)
expect(3, -3.5, "a new car with an old id starts without zones")

S.spawnSumoObstacles({arena = "Star", prefab = "{}"})
for id = 1, 3 do expect(id, -9.81, "normal gravity for car " .. id .. " once the arena is gone") end
assert(guides[1] == "", "no guide once the arena is gone")
trigger("exit", 1, 200, 0)
expect(1, -9.81, "a late exit changes nothing")
realPrint("gravityZones_test: ok")
