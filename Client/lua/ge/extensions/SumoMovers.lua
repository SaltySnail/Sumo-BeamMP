-- The moving parts of an arena (Data/arenas/<arena>/moving.json on the server): keeps the shared clock, and spawns and removes
-- the parts together with the obstacles. Every client has its own copies, lua/vehicle/extensions/sumoMover.lua puts them where
-- they belong at the server's time. BeamMP must not know about them, or they would become a player's cars.
-- Decor parts ("decor": true) are no vehicles: a shape without collision that this file moves every frame. No physics, no jbeam.
-- Called by spawnSumoObstacles and removeSumoObstacles in Sumo.lua. Tests: tests/movers_test.lua
local M = {}
package.loaded["sumoMoverPath"] = nil -- the game keeps the old one when the server sends a new version of the mod
local path = require("sumoMoverPath")
local socket = require("socket")

local logTag = "SumoMovers"
local PING_FAST, PING_SLOW, FAST_TIME = 0.5, 5, 10 -- s between pings, and how long the fast ones last
local SAMPLES = 20
local MODELS = {arm = "sumo_arm", lift = "sumo_lift"} -- of parts without their own "model"
local FLOOR_DISTANCE = 4 -- m, how far above a floor a car can still be reset onto it
local CLEARANCE, REPEAT_TIME = 0.15, 0.5 -- m between a car that is reset and the floor, s in which a second request is the same reset
local IN_PLACE = 1 -- m, the game putting a car this close to where it is, is a reset on the spot
local HEARD = 70 -- m, how far away the sounds of a part can be heard
local BITE_EARLY, BITE_LATE = 0.25, 0.3 -- s around the moment a crusher has closed in which a car between it is crushed
local BITE_DEEP = 0.2 -- m the teeth have to be inside a car, it is less wide at its bumpers than in the middle
local SEARCH = {1.5, 2.5, 3.5, 5, 6.5, 8} -- m, how far away a reset looks for a free place when the car is stuck in something
local SEARCH_STEPS = 12 -- directions at each distance
local OTHER_CAR = 0.4 -- m between two cars
local SAME_LEVEL = 1.5 -- m, a floor that is further up or down is another level
local MAX_STEP = 0.7 -- m, a bigger difference in height under the car is an edge
local SOON = {0.5, 1} -- s, a moving part shouldn't hit the car this soon after the reset
local CAR_ROOM = 3 -- m between the arm and the middle of a car before the arm becomes solid

local spawned = {} -- vehicle id -> part
local boxes = {} -- vehicle id -> {low, high}, the size of its moving nodes seen from the model. Not of an arm
local recoveredAt = {} -- vehicle id -> when a player reset their car
local start = nil -- server time at which the parts start moving, nil while they stand still
local offset, samples = nil, {} -- server time minus ours
local pingTimer, shownFor = 0, 0
local stages, crushed = {}, {} -- vehicle id of a part -> what it was doing, own vehicle id -> crushed in this round
local hiding, hiddenID = false, nil -- while one of our parts spawns
local decor = {} -- {part, id, state, placed} of every decor part: a TSStatic without collision
local DECOR_NAME, MOST_DECOR = "sumoDecor", 64 -- its scene object names, and how many to look for when clearing up
local shown, blind = nil, false -- the parts we show, and whether they were spawned before we knew the server's time
local replayTime = nil -- while a replay plays: function that says how long the parts had been moving in the recording
local conjugate = nil -- whether the game turns a TSStatic the other way for a quaternion, found out with the first decor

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

-- The game's own reset looks for the ground with a ray that goes through vehicles, so through our parts: a car on a platform ended
-- up below it. In a round Sumo.lua asks M.recover, but every other reset (outside a round, a rewind, recoverInPlace) comes by here.
local function catchResets()
	if not spawn or spawn.sumoMoversWrapped then return end
	local safeTeleport, safeReset = spawn.safeTeleport, spawn.safeReset
	spawn.safeTeleport = function(veh, pos, rot, ...)
		if SumoMovers and SumoMovers.catchTeleport(veh, pos, rot) then return end
		return safeTeleport(veh, pos, rot, ...)
	end
	if safeReset then
		spawn.safeReset = function(veh, ...)
			if SumoMovers and SumoMovers.catchTeleport(veh, veh:getOriginalPosition(), quat(0, 0, 1, 0) * veh:getOriginalRotation()) then return end
			return safeReset(veh, ...)
		end
	end
	spawn.sumoMoversWrapped = true
end

function M.isHiding() return hiding end
function M.partOf(id) return spawned[id] end -- for tests
function M.decor() return decor end -- for tests
function M.isPart(gameVehicleID) -- also right after this extension was reloaded
	if spawned[gameVehicleID] then return true end
	local veh = getObjectByID(gameVehicleID)
	return veh ~= nil and veh:getJBeamFilename():find("^sumo_") ~= nil
end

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
	for i = 1, MOST_DECOR do -- by name, also after this extension was reloaded
		local obj = scenetree.findObject(DECOR_NAME .. i)
		if obj then obj:delete() end
	end
	spawned, boxes, start, stages, crushed, decor = {}, {}, nil, {}, {}, {}
end

local function quaternion(yaw, tilt) -- turned by yaw around z, after tilt around x
	local cz, sz, cx, sx = math.cos(yaw / 2), math.sin(yaw / 2), math.cos(tilt / 2), math.sin(tilt / 2)
	local x, y, z, w = cz * sx, sz * sx, cx * sz, cz * cx
	if conjugate then return -x, -y, -z, w end
	return x, y, z, w
end

-- Puts the shape of a decor part where its state says. The first time it is turned clearly, it finds out which way the game
-- turns a TSStatic for a quaternion: from the direction its own y axis ends up in
local function placeDecor(d)
	local obj = scenetree.findObjectById(d.id)
	if not obj then return end
	d.placed = d.state
	local x, y, z, yaw, tilt = path.pose(d.part, d.state)
	local transform = QuatF(quaternion(yaw, tilt)):getMatrix()
	transform:setPosition(vec3(x, y, z))
	obj:setTransform(transform)
	if conjugate ~= nil or (math.abs(math.sin(yaw)) < 0.2 and math.abs(math.sin(tilt)) < 0.2) then return end
	local ok, axis = pcall(function() return obj:getTransform():getColumn(1) end)
	if not ok or not axis then return end
	local cy, sy, ct, st = math.cos(yaw), math.sin(yaw), math.cos(tilt), math.sin(tilt)
	local function off(ax, ay, az) return (axis.x - ax) ^ 2 + (axis.y - ay) ^ 2 + (axis.z - az) ^ 2 end
	local wrong = off(-sy * ct, cy * ct, st) > off(sy, cy * ct, -cy * st) -- column 1 of the turn, or of the turn back
	conjugate = wrong
	if wrong then
		log("I", logTag, "TSStatics turn the other way, decor uses the conjugate")
		placeDecor(d)
	end
end

local function spawnDecor(part)
	local obj = createObject("TSStatic")
	obj:setField("shapeName", 0, part.shape)
	obj:setField("collisionType", 0, "None")
	obj:setField("decalType", 0, "None")
	obj.canSave = false
	obj.dynamic = true -- moved every frame: kept out of the static shape manager, like the crowns in Sumo.lua
	obj:registerObject(DECOR_NAME .. (#decor + 1))
	scenetree.MissionGroup:addObject(obj)
	local now = serverTime()
	local d = {part = part, id = obj:getID(), state = (path.at(part, now and start and now - start))}
	table.insert(decor, d)
	placeDecor(d)
end

local function partsTime() -- how long the parts have been moving, nil while they stand still
	if replayTime then return replayTime() end
	local now = serverTime()
	return now and start and now - start
end

local function moveDecor(dt)
	local time = partsTime()
	for _, d in ipairs(decor) do
		local target, speed = path.at(d.part, time)
		d.state = replayTime and target or path.follow(d.part, d.state, target, speed, dt) -- a replay jumps through time
		if d.state ~= d.placed then placeDecor(d) end
	end
end

local function spawnPart(part)
	local now = serverTime()
	local state = path.at(part, now and start and now - start)
	local position, heading = vec3(part.position[1], part.position[2], part.position[3]), math.rad(part.heading or 0)
	local angle = heading -- of the model's +x axis
	if path.TURNS[part.type] then angle = state
	elseif part.type == "lift" then position.z = position.z + state
	elseif path.SHIFTS[part.type] then
		local x, y, z = path.direction(part)
		position.x, position.y, position.z = position.x + state * x, position.y + state * y, position.z + state * z
	end
	angle = math.pi - angle -- spawned with angle a, the game puts the model's +x at 180 degrees - a
	local model = part.model or MODELS[part.type]
	local setGameCamera = commands.setGameCamera
	hiding, hiddenID = true, nil
	commands.setGameCamera = function() end -- BeamMP leaves the free camera for every new vehicle
	local ok, err = pcall(core_vehicles.spawnNewVehicle, model, {config = "vehicles/" .. model .. "/base.pc", pos = position,
		rot = quat(0, 0, math.sin(angle / 2), math.cos(angle / 2)), cling = false, safeSpawn = false, autoEnterVehicle = false})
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
	shown, blind = nil, false
	if type(movers) ~= "table" or type(movers.parts) ~= "table" then return end
	hideFromBeamMP()
	catchResets()
	start = tonumber(movers.start)
	shown, blind = movers, start ~= nil and not offset -- they would stand at their start and need ages to catch up
	for _, part in ipairs(movers.parts) do
		if not path[part.type] then -- a type from a newer server
		elseif part.decor then
			if part.shape and #decor < MOST_DECOR then spawnDecor(part) end
		elseif part.model or MODELS[part.type] then spawnPart(part) end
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
	if blind then -- just joined: put them where they are now, every other player sees them there
		M.show(shown)
		return
	end
	tellAll()
end

-- A place in the world, relative to the part's position, seen from the part. Without the tilt of a swing, snap or roll
local function toModel(part, state, x, y, z)
	local angle = path.TURNS[part.type] and state or math.rad(part.heading or 0)
	x, y = x * math.cos(angle) + y * math.sin(angle), y * math.cos(angle) - x * math.sin(angle)
	if path.SHIFTS[part.type] then
		local pitch = math.rad(part.pitch or 0)
		x, z = x - state * math.cos(pitch), z - state * math.sin(pitch)
	elseif part.type == "lift" then z = z - state end
	return x, y, z
end

-- Whether the middle of a car is inside a platform, ram or hammer, not on top of it. low, high: its size seen from the model
-- room, under, over: how far around, below and above it still counts
local function isInside(part, state, low, high, x, y, z, room, under, over)
	room = room or 1
	x, y, z = toModel(part, state, x, y, z)
	if path.TILTS[part.type] then y, z = y * math.cos(state) + z * math.sin(state), z * math.cos(state) - y * math.sin(state) end
	return x > low[1] - room and x < high[1] + room and y > low[2] - room and y < high[2] + room and z > low[3] - (under or 1.5) and z < high[3] + (over or 0.15)
end

local function isInArm(part, state, x, y, z) -- the middle of a car, relative to the part's position
	local radius = math.sqrt(x * x + y * y)
	if math.abs(z) >= CAR_ROOM + 1 or radius >= path.ARM_TO + CAR_ROOM then return false end
	local bend = path.bend(math.max(path.ARM_FROM, math.min(path.ARM_TO, radius)))
	return math.abs(path.turn(state + bend, math.atan2(y, x))) * radius < CAR_ROOM
end

-- A part wants its collision (back): after spawning, and an arm that is in its place again.
-- Not while a car is in it, that would launch the car. state: angle or height, low and high only come from other parts than arms
function M.wantsSolid(id, state, low, high)
	local part = spawned[id]
	if not part then return end
	if low then boxes[id] = {low, high} end
	for _, veh in ipairs(getAllVehicles()) do
		if not M.isPart(veh:getID()) then
			local p = veh:getPosition()
			local x, y, z = p.x - part.position[1], p.y - part.position[2], p.z - part.position[3]
			if part.type == "arm" then
				if isInArm(part, state, x, y, z) then return end
			elseif isInside(part, state, low, high, x, y, z) then return end
		end
	end
	tell(id, "sumoMover.setSolid()")
end

local function isFloor(part, high) -- one can drive on it: its origin is on its floor
	return math.abs(high[3]) < 0.05 or part.deck or part.type == "roll"
end

-- The floor of a platform that moves under this place: its height, which way is up, the part and its state, nil when there is none
local function platformUnder(p)
	local height, normal, floorPart, floorState
	local now = serverTime()
	for id, box in pairs(boxes) do
		local part, low, high = spawned[id], box[1], box[2]
		if part and isFloor(part, high) then
			local state = path.at(part, now and start and now - start)
			local x, y, z = toModel(part, state, p.x - part.position[1], p.y - part.position[2], p.z - part.position[3])
			local on = x > low[1] and x < high[1] and y > low[2] and y < high[2]
			if part.type == "turntable" then on = x * x + y * y < high[1] ^ 2 end
			local tilt = (part.type == "swing" or part.type == "snap") and state or 0
			local above = z - y * math.tan(tilt)
			if part.type == "roll" then above = z - math.sqrt(math.max(0, high[3] ^ 2 - y * y)) end -- on top of a drum
			if on and above > -1.5 and above < FLOOR_DISTANCE and (not height or p.z - above > height) then
				local heading = math.rad(part.heading or 0)
				floorPart, floorState = part, state
				height, normal = p.z - above, vec3(math.sin(tilt) * math.sin(heading), -math.sin(tilt) * math.cos(heading), math.cos(tilt))
			end
		end
	end
	return height, normal, floorPart, floorState
end

-- Things that stand on a turntable, "things": {{x, y, radius}, ...} seen from the model. A car that lies on top of one is put beside
-- it, not into it. Returns the place, and the direction along the thing when the car had to move
local function besideThings(p, part, state, room)
	local along
	if part.type ~= "turntable" then return p end
	for _, thing in ipairs(part.things or {}) do
		local x = part.position[1] + thing[1] * math.cos(state) - thing[2] * math.sin(state)
		local y = part.position[2] + thing[1] * math.sin(state) + thing[2] * math.cos(state)
		local dx, dy, clear = p.x - x, p.y - y, thing[3] + room
		local distance = math.sqrt(dx * dx + dy * dy)
		if distance < clear then
			if distance < 0.01 then dx, dy, distance = 1, 0, 1 end
			dx, dy = dx / distance, dy / distance
			p, along = vec3(x + dx * clear, y + dy * clear, p.z), vec3(-dy, dx, 0)
		end
	end
	return p, along
end

local function staticFloorUnder(p)
	local distance = castRayStatic(vec3(p.x, p.y, p.z + 1), vec3(0, 0, -1), FLOOR_DISTANCE + 1)
	if distance < FLOOR_DISTANCE + 1 then return p.z + 1 - distance end
end

-- How a car stands upright on the floor under this place: its middle, forward and up, the height of the floor and the part it is
-- on. Nil when there is no floor
local function standAt(center, half, forward)
	local height, normal, part, state = platformUnder(center)
	local static = staticFloorUnder(center)
	if static and (not height or static > height) then
		height, normal, part = static, vec3(0, 0, 1), nil
		for _, side in ipairs({half.y, -half.y}) do -- on a slope or a step
			local floor = staticFloorUnder(center + forward * side)
			if floor and floor > height and floor - static < 1 then height = floor end
		end
	end
	if not height then return end
	if part then
		local along
		center, along = besideThings(center, part, state, half.x + CLEARANCE)
		if along then forward = forward:dot(along) < 0 and along * -1 or along end
	end
	forward = (forward - normal * forward:dot(normal)):normalized()
	return {center = vec3(center.x, center.y, height) + normal * (half.z + CLEARANCE), forward = forward, up = normal, height = height, part = part}
end

local function sideOf(stand) -- to the right of a car
	return vec3(stand.forward.y, -stand.forward.x, 0):normalized()
end

local function isWallBetween(a, b)
	local way = b - a
	local distance = math.sqrt(way:dot(way))
	return distance > 0.01 and castRayStatic(a, way * (1 / distance), distance) < distance - 0.01
end

local function touchesCar(vehID, stand, half) -- two boxes seen from above
	local forward, side = stand.forward, sideOf(stand)
	for _, other in ipairs(getAllVehicles()) do
		if other:getID() ~= vehID and not M.isPart(other:getID()) then
			local center, otherHalf = SumoUpsideDown.centerOf(other)
			local gap = center - stand.center
			local ahead = vec3(other:getDirectionVector())
			local length = math.sqrt(ahead.x ^ 2 + ahead.y ^ 2)
			ahead = length > 0.1 and vec3(ahead.x / length, ahead.y / length, 0) or vec3(0, 1, 0)
			local beside = vec3(ahead.y, -ahead.x, 0)
			local apart = math.abs(gap.z) > half.z + otherHalf.z + OTHER_CAR
			for _, axis in ipairs({forward, side, ahead, beside}) do
				apart = apart or math.abs(gap.x * axis.x + gap.y * axis.y) > OTHER_CAR
					+ half.y * math.abs(forward.x * axis.x + forward.y * axis.y) + half.x * math.abs(side.x * axis.x + side.y * axis.y)
					+ otherHalf.y * math.abs(ahead.x * axis.x + ahead.y * axis.y) + otherHalf.x * math.abs(beside.x * axis.x + beside.y * axis.y)
			end
			if not apart then return true end
		end
	end
	return false
end

local function footprint(stand, half) -- its corners and the middle of its sides
	local points, side = {}, sideOf(stand)
	for x = -1, 1 do
		for y = -1, 1 do
			if x ~= 0 or y ~= 0 then table.insert(points, stand.center + side * (x * half.x) + stand.forward * (y * half.y)) end
		end
	end
	return points
end

local function touchesWall(stand, half) -- lines along and across the car, both ways: a ray that starts inside a wall doesn't see it
	local across, along = sideOf(stand) * half.x, stand.forward * half.y
	for i = -1, 1, 0.5 do
		local a, b = stand.center + across * i, stand.center + along * i
		if isWallBetween(a - along, a + along) or isWallBetween(a + along, a - along)
			or isWallBetween(b - across, b + across) or isWallBetween(b + across, b - across) then return true end
	end
	return false
end

local function touchesPart(stand, half, later) -- where the parts are now, or some seconds later
	local now = serverTime()
	local time = now and start and now - start + later or nil
	local points = footprint(stand, half)
	table.insert(points, stand.center)
	for id, part in pairs(spawned) do
		if part ~= stand.part then
			local state, at = path.at(part, time), part.position
			if part.type == "arm" then
				if isInArm(part, state, stand.center.x - at[1], stand.center.y - at[2], stand.center.z - at[3]) then return true end
			elseif boxes[id] then
				local low, high = boxes[id][1], boxes[id][2]
				if part.type ~= "roll" and isFloor(part, high) then high = {high[1], high[2], 0} end -- what stands on it is in "things"
				for _, p in ipairs(points) do
					local x, y, z = p.x - at[1], p.y - at[2], p.z - at[3]
					local isBeside = part.type == "turntable" and x * x + y * y > high[1] ^ 2
					if not isBeside and isInside(part, state, low, high, x, y, z, 0.2, half.z, half.z - 0.1) then return true end
				end
			end
		end
	end
	return false
end

local function isOnFloor(stand, half) -- all around, not over an edge
	for _, point in ipairs(footprint(stand, half)) do
		local height, static = platformUnder(point), staticFloorUnder(point)
		if not height or static and static > height then height = static end
		if not height or math.abs(height - (point.z - half.z - CLEARANCE)) > MAX_STEP then return false end
	end
	return true
end

-- The closest free place around a car that is stuck in another car, a wall or a part (only with isByPlayer), on the same level.
-- When there is none: one that a part comes by soon, then one behind a wall, and else where it is.
local function freeStand(vehID, center, half, forward, isByPlayer)
	local here = standAt(center, half, forward)
	if not here then return end
	local best, bestRank = here, 4
	local function rank(stand) -- 1 is the best, nil isn't free
		if touchesCar(vehID, stand, half) or touchesWall(stand, half) then return end
		if not isByPlayer then return 1 end
		if touchesPart(stand, half, 0) then return end
		for _, later in ipairs(SOON) do if touchesPart(stand, half, later) then return 2 end end
		return 1
	end
	local function try(stand, isHere)
		local found = rank(stand)
		if not found then return end
		if not isHere and (not isOnFloor(stand, half) or math.abs(stand.height - here.height) > SAME_LEVEL) then return end
		if not isHere and isWallBetween(here.center, stand.center) then found = 3 end
		if found < bestRank then best, bestRank = stand, found end
		return bestRank == 1
	end
	if try(here, true) or bestRank == 2 then return best end -- it isn't stuck, then it stays where it is
	for _, distance in ipairs(SEARCH) do
		for step = 0, SEARCH_STEPS - 1 do
			local angle = step * 2 * math.pi / SEARCH_STEPS
			local place = vec3(center.x + math.cos(angle) * distance, center.y + math.sin(angle) * distance, here.height + 1)
			local stand = standAt(place, half, forward)
			if stand and try(stand) then return best end
		end
	end
	return best
end

local function put(vehID, stand)
	recoveredAt[vehID] = socket.gettime()
	SumoUpsideDown.put(vehID, stand.center, stand.forward, stand.up)
	return true
end

-- The player resets a car in an arena with moving parts. The game would look for a place free of other vehicles, and a part is a
-- vehicle: it moves the car metres away, often over an edge. So put it upright where it is, or right beside what it is stuck in.
-- isByPlayer: they held the reset button, so also get out of the moving parts. False when there is no floor under it.
function M.recover(vehID, isByPlayer)
	local vehicle = getObjectByID(vehID)
	if not next(spawned) or not vehicle then return false end
	if recoveredAt[vehID] and socket.gettime() - recoveredAt[vehID] < REPEAT_TIME then return true end
	local center, half = SumoUpsideDown.centerOf(vehicle)
	local forward = vec3(vehicle:getDirectionVector())
	if forward.x ^ 2 + forward.y ^ 2 < 0.01 then forward = vec3(vehicle:getDirectionVectorUp()) end -- it stands on its nose or tail
	local stand = freeStand(vehID, center, half, vec3(forward.x, forward.y, 0):normalized(), isByPlayer)
	return stand ~= nil and put(vehID, stand)
end

-- The game is about to put a car somewhere (see catchResets). True when we did it: a reset on the spot, or a place on a moving platform
function M.catchTeleport(vehicle, pos, rot)
	if not next(spawned) or not vehicle or not pos or M.isPart(vehicle:getID()) then return false end
	local vehID, at = vehicle:getID(), vehicle:getPosition()
	if (at.x - pos.x) ^ 2 + (at.y - pos.y) ^ 2 + (at.z - pos.z) ^ 2 < IN_PLACE ^ 2 then return M.recover(vehID) end
	local place = vec3(pos.x, pos.y, pos.z)
	local height, static = platformUnder(place), staticFloorUnder(place)
	if not height or static and static > height then return false end -- on a fixed floor the game does it well
	local _, half = SumoUpsideDown.centerOf(vehicle)
	local forward = rot and rot * vec3(0, 1, 0) or vec3(vehicle:getDirectionVector())
	if forward.x ^ 2 + forward.y ^ 2 < 0.01 then forward = vec3(0, 1, 0) end
	local stand = standAt(place, half, vec3(forward.x, forward.y, 0):normalized())
	return stand ~= nil and put(vehID, stand)
end

local function play(sound, p) -- louder when it is close to the camera
	if not sound then return end
	local camera = getCameraPosition()
	local distance = math.sqrt((camera.x - p[1]) ^ 2 + (camera.y - p[2]) ^ 2 + (camera.z - p[3]) ^ 2)
	if distance < HEARD then Engine.Audio.playOnce("AudioGui", "/art/sound/movers/" .. sound .. ".wav", {volume = 1.5 * (1 - distance / HEARD) ^ 1.5}) end
end

-- Whether the teeth of a jaw come down through a car, not beside it. row: the line {{x, y}, ...} in the middle of the teeth. A car that
-- stands against closed teeth does not reach that line, for it they are a wall
local function isBitten(vehicle, row)
	local center, half = SumoUpsideDown.centerOf(vehicle)
	local forward = vehicle:getDirectionVector()
	local length = math.sqrt(forward.x ^ 2 + forward.y ^ 2)
	local fx, fy = 0, 1
	if length > 0.1 then fx, fy = forward.x / length, forward.y / length end
	for i = 1, #row - 1 do
		local a, b = row[i], row[i + 1]
		local steps = math.max(1, math.ceil(math.sqrt((b[1] - a[1]) ^ 2 + (b[2] - a[2]) ^ 2) / 0.2))
		for k = 0, steps do
			local x, y = a[1] + (b[1] - a[1]) * k / steps - center.x, a[2] + (b[2] - a[2]) * k / steps - center.y
			if math.abs(x * fx + y * fy) < half.y - BITE_DEEP and math.abs(x * fy - y * fx) < half.x - BITE_DEEP then return true end
		end
	end
	return false
end

local function crush(box) -- everyone does this for their own car, like falling off
	for vehID in pairs(MPVehicleGE.getOwnMap()) do
		local vehicle = not crushed[vehID] and not M.isPart(vehID) and getObjectByID(vehID)
		if vehicle then
			local p = SumoUpsideDown.centerOf(vehicle)
			if p.x > box.from[1] and p.x < box.to[1] and p.y > box.from[2] and p.y < box.to[2] and p.z > box.from[3] and p.z < box.to[3]
				and (not box.row or isBitten(vehicle, box.row)) then
				crushed[vehID] = true
				Sumo.onSumoTrigger({triggerName = "outOfBoundTrigger", event = "enter", subjectID = vehID})
			end
		end
	end
end

local function beats() -- the sounds of punches and snaps, and the cars between them
	local time = partsTime()
	if not time or time < 0 then return end
	local all = {}
	for id, part in pairs(spawned) do all[id] = part end
	for _, d in ipairs(decor) do all[d.id] = d.part end
	for id, part in pairs(all) do
		if part.out then
			local stage, since, length = path.stage(part, time)
			if stage ~= stages[id] then
				if stages[id] then play(stage == "warn" and part.warnSound or stage == "out" and part.hitSound or nil, part.position) end
				stages[id] = stage
			end
			if part.crush and not replayTime and (stage == "out" and length - since < BITE_EARLY or stage == "hold" and since < BITE_LATE) then crush(part.crush) end
		end
	end
end

function M.onUpdate(dt)
	if not next(spawned) and not decor[1] then return end
	moveDecor(dt)
	beats()
	shownFor, pingTimer = shownFor + dt, pingTimer + dt
	if pingTimer < (shownFor < FAST_TIME and PING_FAST or PING_SLOW) then return end
	pingTimer = 0
	if TriggerServerEvent then TriggerServerEvent("sumoMoverPing", string.format("%.6f", socket.gettime())) end
end

function M.onVehicleSpawned(id) if hiding then hiddenID = id end end

function M.onVehicleDestroyed(id) spawned[id], boxes[id], recoveredAt[id], stages[id], crushed[id] = nil, nil, nil, nil, nil end

function M.onClientEndMission() -- left the server, the next one has another clock
	spawned, start, offset, samples, decor = {}, nil, nil, {}, {}
end

if AddEventHandler then
	AddEventHandler("sumoMoversStart", sumoMoversStart)
	AddEventHandler("sumoMoverPong", sumoMoverPong)
end

-- From the arena editor: when the parts of an arena move, "always", "round" or "off" (see Server/Sumo/SumoMovers.lua)
function M.saveMotion(arena, motion)
	if type(arena) ~= "string" or not arena:match("^[%w_%-]+$") then return end
	if TriggerServerEvent then TriggerServerEvent("sumoSaveArenaMotion", jsonEncode({arena = arena, motion = motion})) end
end

M.getServerTime = serverTime -- nil until the server answered
M.getTime = partsTime -- nil while the parts stand still
function M.getShown() return shown end -- what M.show was given last, nil when there are no parts
-- For the scene recorder: a replay has the parts that are vehicles in it, but not the decor. nil: back to the server's time
function M.setReplayTime(getTime) replayTime = getTime end
M.sumoMoversStart = sumoMoversStart
M.sumoMoverPong = sumoMoverPong

return M
