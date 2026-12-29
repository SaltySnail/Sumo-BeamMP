-- What a scene of the scene recorder is: an arena, cars with their start places, and what every car does one step after the
-- other. Only data, no game functions, so it can be tested: tests/sumoScene_test.lua. How a car drives a step is in
-- sumoSceneDriver.lua, everything in the game in lua/ge/extensions/SumoScenes.lua.
local M = {}

M.FORMAT = 1
M.MAX_CARS = 30
M.MAX_STEPS = 20
M.MAX_VIEWS = 9

-- Every kind of step with its fields: {name, label, default, lowest, highest}. Speeds in km/h, times in s, distances in m
local SPEED = {"speed", "Speed (km/h)", 80, 5, 300}
M.STEPS = {
	wait = {label = "Stand still", fields = {{"time", "For (s)", 2, 0, 120}}},
	drive = {label = "Drive to a point", point = true, boost = true, fields = {SPEED, {"arrive", "Arrive at (s, 0 = when it gets there)", 0, 0, 120}}},
	goal = {label = "Drive to the goal", boost = true, fields = {SPEED, {"arrive", "Arrive at (s, 0 = when it gets there)", 0, 0, 120}}},
	ram = {label = "Ram another car", car = true, boost = true, fields = {SPEED, {"time", "Give up after (s)", 10, 0.5, 120}}},
	straight = {label = "Full speed ahead", boost = true, fields = {SPEED, {"time", "For (s)", 3, 0.1, 120}}},
	reverse = {label = "Drive backwards", fields = {{"speed", "Speed (km/h)", 30, 5, 100}, {"time", "For (s)", 2, 0.1, 120}}},
	circle = {label = "Drive in circles", fields = {{"speed", "Speed (km/h)", 40, 5, 200}, {"time", "For (s)", 5, 0.1, 120}, {"turn", "Turn (-1 left, 1 right)", 1, -1, 1}}},
	brake = {label = "Brake to a stop", fields = {{"time", "At most (s)", 5, 0.1, 120}}},
}
M.STEP_ORDER = {"wait", "drive", "goal", "ram", "straight", "circle", "reverse", "brake"}

-- When a step with boost fires it. near: this far from the point, the goal or the other car
M.BOOSTS = {none = "No boost", start = "Boost right away", near = "Boost when close"}
M.BOOST_ORDER = {"none", "start", "near"}
M.BOOST_NEAR = {25, 3, 150}
M.BOOST_HOLD = {1.5, 0.2, 60} -- s the button is held. Longer than a tank lasts only helps with unlimited boost

local LIMITS = { -- of the scene: default, lowest, highest
	length = {12, 1, 300}, -- s that are recorded after the start
	leadIn = {1, 0, 10}, -- s that are recorded before the cars start
	partsTime = {0, 0, 3600}, -- s the moving parts have been moving when the cars start: the same in every take
	goal = {0, 0, 200}, -- which goal of the arena is shown, 0 for none
}

local function isNumber(value) return type(value) == "number" and value == value and math.abs(value) < 1e6 end

local function number(value, default, low, high)
	if not isNumber(value) then return default end
	return math.max(low, math.min(high, value))
end

local function vector(value) -- a copy, or nil
	if type(value) ~= "table" or not (isNumber(value[1]) and isNumber(value[2]) and isNumber(value[3])) then return nil end
	return {value[1], value[2], value[3]}
end

local function direction(value, default) -- with a length of 1
	local v = vector(value)
	local length = v and math.sqrt(v[1] ^ 2 + v[2] ^ 2 + v[3] ^ 2) or 0
	if length < 0.01 then return default end
	return {v[1] / length, v[2] / length, v[3] / length}
end

local function copy(value)
	if type(value) ~= "table" then return value end
	local result = {}
	for key, item in pairs(value) do result[key] = copy(item) end
	return result
end
M.copy = copy

local function text(value, longest)
	if type(value) ~= "string" then return "" end
	return (value:gsub("[%c%%]", " "):gsub("^%s+", ""):gsub("%s+$", ""):sub(1, longest))
end

-- The file of a scene, without folder. Nil when nothing usable is left of the name
function M.fileName(name)
	local clean = text(name, 60):gsub("[^%w _%-]", ""):gsub("%s+", " "):gsub("^%s+", ""):gsub("%s+$", "")
	return clean ~= "" and clean or nil
end

function M.newStep(kind)
	local info = M.STEPS[kind]
	if not info then return nil end
	local step = {["do"] = kind}
	for _, field in ipairs(info.fields) do step[field[1]] = field[3] end
	if info.boost then step.boost, step.near, step.hold = "none", M.BOOST_NEAR[1], M.BOOST_HOLD[1] end
	if info.car then step.car = 0 end -- the nearest one
	return step
end

-- A step with only what we know, or nil and what is wrong with it. carCount: how many cars the scene has
local function cleanStep(step, carCount, own)
	local info = type(step) == "table" and M.STEPS[step["do"]]
	if not info then return nil, "does something unknown" end
	local clean = M.newStep(step["do"])
	for _, field in ipairs(info.fields) do clean[field[1]] = number(step[field[1]], field[3], field[4], field[5]) end
	if info.boost then
		clean.boost = M.BOOSTS[step.boost] and step.boost or "none"
		clean.near = number(step.near, M.BOOST_NEAR[1], M.BOOST_NEAR[2], M.BOOST_NEAR[3])
		clean.hold = number(step.hold, M.BOOST_HOLD[1], M.BOOST_HOLD[2], M.BOOST_HOLD[3])
	end
	if info.car then
		clean.car = math.floor(number(step.car, 0, 0, M.MAX_CARS))
		if clean.car > carCount or clean.car == own then return nil, "rams a car that is not there" end
	end
	if info.point then
		clean.to = vector(step.to)
		if not clean.to then return nil, "has no point to drive to" end
	end
	return clean
end

local function cleanCar(car, index, carCount)
	if type(car) ~= "table" then return nil, "is not a car" end
	if type(car.model) ~= "string" or not car.model:match("^[%w_%-]+$") then return nil, "has no valid model" end
	local position = vector(car.position)
	if not position then return nil, "has no place" end
	local clean = {
		name = text(car.name, 40), model = car.model, position = position,
		forward = direction(car.forward, {0, 1, 0}), up = direction(car.up, {0, 0, 1}), steps = {},
	}
	if clean.name == "" then clean.name = car.model end
	if type(car.config) == "string" and car.config:match("^vehicles/[%w_%-]+/[^/\\]+%.pc$") then clean.config = car.config
	elseif type(car.config) == "table" then clean.config = copy(car.config) end
	if type(car.paint) == "table" and isNumber(car.paint[1]) and isNumber(car.paint[2]) and isNumber(car.paint[3]) then
		clean.paint = {}
		for i = 1, 3 do clean.paint[i] = number(car.paint[i], 1, 0, 1) end
	end
	local steps = type(car.steps) == "table" and car.steps or {}
	if #steps > M.MAX_STEPS then return nil, "has more than " .. M.MAX_STEPS .. " steps" end
	for i, step in ipairs(steps) do
		local done, problem = cleanStep(step, carCount, index)
		if not done then return nil, "step " .. i .. " " .. problem end
		clean.steps[i] = done
	end
	return clean
end

-- A scene with only what we know in it, or nil and what is wrong with it, for a person to read. Scenes are files people edit
function M.clean(scene)
	if type(scene) ~= "table" then return nil, "This is not a scene." end
	if isNumber(scene.format) and scene.format > M.FORMAT then return nil, "This scene is from a newer version of Sumo." end
	local name = M.fileName(scene.name)
	if not name then return nil, "The scene has no name." end
	local clean = {format = M.FORMAT, name = name, about = text(scene.about, 300), cars = {}}
	clean.arena = type(scene.arena) == "string" and scene.arena:match("^[%w_%-]+$") or "" -- none: the level as it is
	for field, limits in pairs(LIMITS) do clean[field] = number(scene[field], limits[1], limits[2], limits[3]) end
	clean.goal = math.floor(clean.goal)
	clean.openReplay = scene.openReplay ~= false
	clean.unlimitedBoost = scene.unlimitedBoost ~= false -- of its own cars, until the scene ends
	clean.startView = scene.startView ~= false -- the camera goes to the first view when the scene starts
	clean.views = {} -- places for the camera
	for _, view in ipairs(type(scene.views) == "table" and scene.views or {}) do
		local position = type(view) == "table" and vector(view.position)
		if position and #clean.views < M.MAX_VIEWS then
			table.insert(clean.views, {position = position, forward = direction(view.forward, {0, 1, 0}), fov = number(view.fov, 60, 10, 120)})
		end
	end
	local cars = type(scene.cars) == "table" and scene.cars or {}
	if #cars > M.MAX_CARS then return nil, "The scene has more than " .. M.MAX_CARS .. " cars." end
	for i, car in ipairs(cars) do
		local done, problem = cleanCar(car, i, #cars)
		if not done then return nil, "Car " .. i .. " " .. problem .. "." end
		clean.cars[i] = done
	end
	return clean
end

function M.new(name, arena) return assert(M.clean({name = name or "New scene", arena = arena})) end

-- Why this scene can't be played, or nil
function M.problem(scene)
	if #scene.cars == 0 then return "Add a car first." end
	for i, car in ipairs(scene.cars) do
		for _, step in ipairs(car.steps) do
			if step["do"] == "goal" and scene.goal == 0 then return "Car " .. i .. " drives to the goal, but the scene has no goal." end
			if step["do"] == "ram" and #scene.cars < 2 then return "Car " .. i .. " has no other car to ram." end
		end
	end
end

-- Removes a car. Steps that ram a later car keep their car, those that ram this one take the nearest
function M.removeCar(scene, index)
	table.remove(scene.cars, index)
	for _, car in ipairs(scene.cars) do
		for _, step in ipairs(car.steps) do
			if step.car == index then step.car = 0 elseif step.car and step.car > index then step.car = step.car - 1 end
		end
	end
end

-- A copy of a car at the end of the list. It rams the same car, a car that it would ram itself becomes the nearest
function M.copyCar(scene, index)
	if #scene.cars >= M.MAX_CARS then return end
	local car = copy(scene.cars[index])
	table.insert(scene.cars, car)
	return car
end

-- Whether a car that is there can be used again, or has to be spawned anew: another model, other parts or another paint
function M.look(car)
	local function write(value)
		if type(value) ~= "table" then return tostring(value) end
		local keys, parts = {}, {}
		for key in pairs(value) do table.insert(keys, key) end
		table.sort(keys, function(a, b) return tostring(a) < tostring(b) end)
		for _, key in ipairs(keys) do table.insert(parts, tostring(key) .. "=" .. write(value[key])) end
		return "{" .. table.concat(parts, ",") .. "}"
	end
	return write({car.model, car.config or "", car.paint or ""})
end

return M
