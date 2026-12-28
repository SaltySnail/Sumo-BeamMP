-- core_vehicles.removeAll as Sumo replaces it: only your own cars in a session, every car left from the previous session
-- while joining. BeamMP forgets all cars when leaving, and calls removeAll when joining again on the same map.
-- Run from the repository root: nvim -l tests/removeAllCars_test.lua
local file = assert(io.open("Client/lua/ge/extensions/Sumo.lua", "rb"))
local source = file:read("*a"):gsub("\r\n", "\n")
file:close()
local code = assert(source:match("\n(core_vehicles%.removeAll = function%(%).-\nend\n)"), "removeAll not found")

local function remaining(connected, own)
	local cars = {}
	local function find(id) for i, car in ipairs(cars) do if car.id == id then return i, car end end end
	for _, id in ipairs({1, 2, 3, 4}) do
		cars[#cars + 1] = {id = id, delete = function(self) table.remove(cars, (find(self.id))) end}
	end
	local env = setmetatable({
		core_vehicles = {},
		commands = {setFreeCamera = function() end},
		getPlayerVehicle = function() return cars[1] end,
		MPGameNetwork = {launcherConnected = function() return connected end},
		MPVehicleGE = {getOwnMap = function() return own end},
		be = {
			getObjectByID = function(_, id) return select(2, find(id)) end,
			getObjectCount = function() return #cars end,
			getObject = function(_, i) return cars[i + 1] end,
		},
	}, {__index = _G})
	local chunk = assert(loadstring(code))
	setfenv(chunk, env)()
	env.core_vehicles.removeAll()
	local ids = {}
	for _, car in ipairs(cars) do ids[#ids + 1] = car.id end
	return table.concat(ids, " ")
end

assert(remaining(true, {[2] = {}}) == "1 3 4", "in a session only your own car goes")
assert(remaining(false, {}) == "", "while joining every old car goes, left: " .. remaining(false, {}))
print("removeAllCars: all tests passed")
