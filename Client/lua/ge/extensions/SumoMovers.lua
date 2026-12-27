-- The moving parts of an arena (Data/arenas/<arena>/moving.json on the server): keeps the shared clock, and spawns and removes
-- the parts together with the obstacles. Every client has its own copies, lua/vehicle/extensions/sumoMover.lua puts them where
-- they belong at the server's time. BeamMP must not know about them, or they would become a player's cars.
-- Called by spawnSumoObstacles and removeSumoObstacles in Sumo.lua. Tests: tests/movers_test.lua
local M = {}
package.loaded["sumoMoverPath"] = nil -- the game keeps the old one when the server sends a new version of the mod
local path = require("sumoMoverPath")
local socket = require("socket")

local logTag = "SumoMovers"
local PING_FAST, PING_SLOW, FAST_TIME = 0.5, 5, 10 -- s between pings, and how long the fast ones last
local SAMPLES = 20
local MODELS = {arm = "sumo_arm", lift = "sumo_lift"} -- of parts without their own "model"
local CAR_ROOM = 3 -- m between the arm and the middle of a car before the arm becomes solid

local spawned = {} -- vehicle id -> part
local start = nil -- server time at which the parts start moving, nil while they stand still
local offset, samples = nil, {} -- server time minus ours
local pingTimer, shownFor = 0, 0
local hiding, hiddenID = false, nil -- while one of our parts spawns

-- BeamMP announces every new vehicle with an "Os" packet. Only the one of our own part is dropped.
local function hideFromBeamMP()
	if not MPGameNetwork or MPGameNetwork.sumoMoversWrapped then return end
	local send = MPGameNetwork.send
	MPGameNetwork.send = function(data, ...)
		if SumoMovers and SumoMovers.isHiding() and tostring(data):sub(1, 2) == "Os" then return end
		return send(data, ...)
	end
	MPGameNetwork.sumoMoversWrapped = true
end

function M.isHiding() return hiding end
function M.partOf(id) return spawned[id] end -- for tests
function M.isPart(gameVehicleID) return spawned[gameVehicleID] ~= nil end

local function serverTime() return offset and socket.gettime() + offset end

local function tell(id, code)
	local veh = getObjectByID(id)
	if veh then veh:queueLuaCommand("if sumoMover then " .. code .. " end") end
end

local function tellAll()
	for id in pairs(spawned) do
		if offset then tell(id, string.format("sumoMover.setClock(%.6f)", offset)) end
		tell(id, start and string.format("sumoMover.setStart(%.6f)", start) or "sumoMover.setStart()")
	end
end

function M.clear()
	for _, veh in ipairs(getAllVehicles()) do -- by model, so nothing stays behind when this extension was reloaded
		if veh:getJBeamFilename():find("^sumo_") then veh:delete() end
	end
	spawned, start = {}, nil
end

local function spawnPart(part)
	local now = serverTime()
	local state = path.at(part, now and start and now - start)
	local position, heading = vec3(part.position[1], part.position[2], part.position[3]), math.rad(part.heading or 0)
	local angle = heading -- of the model's +x axis
	if path.TURNS[part.type] then angle = state
	elseif part.type == "lift" then position.z = position.z + state
	elseif part.type == "slide" then position.x, position.y = position.x + state * math.cos(heading), position.y + state * math.sin(heading) end
	angle = math.pi - angle -- spawned with angle a, the game puts the model's +x at 180 degrees - a
	local model = part.model or MODELS[part.type]
	local setGameCamera = commands.setGameCamera
	hiding, hiddenID = true, nil
	commands.setGameCamera = function() end -- BeamMP leaves the free camera for every new vehicle
	local ok, err = pcall(core_vehicles.spawnNewVehicle, model, {config = "vehicles/" .. model .. "/base.pc", pos = position,
		rot = quat(0, 0, math.sin(angle / 2), math.cos(angle / 2)), cling = false, autoEnterVehicle = false})
	commands.setGameCamera = setGameCamera
	hiding = false
	local veh = hiddenID and getObjectByID(hiddenID) -- BeamMP's version of spawnNewVehicle returns nothing
	if not ok or not veh then
		log("E", logTag, "Could not spawn " .. model .. ": " .. tostring(err))
		return
	end
	spawned[hiddenID] = part
	veh.playerUsable = false
	veh:queueLuaCommand("extensions.load('sumoMover') sumoMover.setup(" .. serialize(part) .. ")")
end

-- movers: {parts = {...}, start = server time or nil}, or nil for an arena without moving parts
function M.show(movers)
	M.clear()
	if type(movers) ~= "table" or type(movers.parts) ~= "table" then return end
	hideFromBeamMP()
	start = tonumber(movers.start)
	for _, part in ipairs(movers.parts) do
		if path[part.type] and (part.model or MODELS[part.type]) then spawnPart(part) end
	end
	pingTimer, shownFor = PING_FAST, 0
	tellAll()
end

local function sumoMoversStart(data)
	start = tonumber(data)
	tellAll()
end

local function sumoMoverPong(data)
	local sent, server = tostring(data):match("^([^;]+);([^;]+)$")
	sent, server = tonumber(sent), tonumber(server)
	if not sent or not server then return end
	local now = socket.gettime()
	table.insert(samples, {trip = now - sent, offset = server + (now - sent) / 2 - now})
	if #samples > SAMPLES then table.remove(samples, 1) end
	local best = samples[1] -- the quickest answer says the most about the server's clock
	for _, sample in ipairs(samples) do
		if sample.trip < best.trip then best = sample end
	end
	if offset == best.offset then return end
	offset = best.offset
	tellAll()
end

-- Whether the middle of a car is inside a platform, ram or hammer, not on top of it. low, high: its size seen from the model
local function isInside(part, state, low, high, x, y, z)
	local angle = path.TURNS[part.type] and state or math.rad(part.heading or 0)
	x, y = x * math.cos(angle) + y * math.sin(angle), y * math.cos(angle) - x * math.sin(angle)
	if part.type == "slide" then x = x - state elseif part.type == "lift" then z = z - state end
	return x > low[1] - 1 and x < high[1] + 1 and y > low[2] - 1 and y < high[2] + 1 and z > low[3] - 1.5 and z < high[3] + 0.15
end

-- A part wants its collision (back): after spawning, and an arm that is in its place again.
-- Not while a car is in it, that would launch the car. state: angle or height, low and high only come from other parts than arms
function M.wantsSolid(id, state, low, high)
	local part = spawned[id]
	if not part then return end
	for _, veh in ipairs(getAllVehicles()) do
		if not M.isPart(veh:getID()) then
			local p = veh:getPosition()
			local x, y, z = p.x - part.position[1], p.y - part.position[2], p.z - part.position[3]
			if part.type ~= "arm" then
				if isInside(part, state, low, high, x, y, z) then return end
				x = 1e9
			end
			local radius = math.sqrt(x * x + y * y)
			if math.abs(z) < CAR_ROOM + 1 and radius < path.ARM_TO + CAR_ROOM then
				local bend = path.bend(math.max(path.ARM_FROM, math.min(path.ARM_TO, radius)))
				if math.abs(path.turn(state + bend, math.atan2(y, x))) * radius < CAR_ROOM then return end
			end
		end
	end
	tell(id, "sumoMover.setSolid()")
end

function M.onUpdate(dt)
	if not next(spawned) then return end
	shownFor, pingTimer = shownFor + dt, pingTimer + dt
	if pingTimer < (shownFor < FAST_TIME and PING_FAST or PING_SLOW) then return end
	pingTimer = 0
	if TriggerServerEvent then TriggerServerEvent("sumoMoverPing", string.format("%.6f", socket.gettime())) end
end

function M.onVehicleSpawned(id) if hiding then hiddenID = id end end

function M.onVehicleDestroyed(id) spawned[id] = nil end

function M.onClientEndMission() -- left the server, the next one has another clock
	spawned, start, offset, samples = {}, nil, nil, {}
end

if AddEventHandler then
	AddEventHandler("sumoMoversStart", sumoMoversStart)
	AddEventHandler("sumoMoverPong", sumoMoverPong)
end

M.getServerTime = serverTime -- nil until the server answered
M.sumoMoversStart = sumoMoversStart
M.sumoMoverPong = sumoMoverPong

return M
