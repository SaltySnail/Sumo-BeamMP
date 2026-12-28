-- Resets cars in reverse gravity zones, where the ceiling is the floor. The game's own reset (recovery.recoverInPlace and
-- spawn.safeTeleport) always puts a car with its wheels down on whatever is below it: on top of the ceiling it was
-- hanging from, or right under it with its roof against it. So Sumo.lua lets this file place the car instead, in one go:
-- BeamMP ignores a second reset within 0.2 s, other players would keep seeing the first one.
-- Tests: tests/upsideDownReset_test.lua
local M = {}

local SEARCH_BELOW = 6 -- m below the car where the search for the ceiling starts. More than any ceiling is thick, so a car inside or on top of one is put back under it
local SEARCH_DISTANCE = 40 -- m
local CLEARANCE = 0.15 -- m between the car and the ceiling
local MAX_STEP = 2 -- m, a bigger difference in height under the car is an edge, not a slope
local MAX_SLOPE = 0.7 -- how far up a surface has to face, 1 is flat. Steeper ones are walls
local OTHER_CAR = 2.5 -- m, closer to another car isn't free
local SETTLE_TIME = 0.15 -- s without resets before a car that the game reset is checked
local REPEAT_TIME = 0.5 -- s, a second request within this time is still the same reset
local ENTER_TIME = 1 -- s, a car that enters a zone this soon after a reset was put there by it
local MAX_TRIES = 3 -- in a row, in case something keeps turning a car back

local DOWN = vec3(0, 0, -1)
local now = 0 -- s
local cars = {} -- by vehicle id, the player's cars that are in a reverse gravity zone: {placedAt, tries}
local resetAt = {} -- by vehicle id, when the player's cars were last reset
local checks = {} -- by vehicle id, when to check whether that car is the right way up

local function flat(direction) -- its horizontal part, nil when it points straight up or down
	local x, y = direction.x, direction.y
	local length = math.sqrt(x * x + y * y)
	if length > 0.1 then return vec3(x / length, y / length, 0) end
end

local function measure(vehicle) -- half the size of the car, and where its reference node is from the middle of its box
	local box = vehicle.initialCollidableNodePosBB
	local size = box:getExtents()
	local ref = vec3(vehicle:getInitialNodePosition(vehicle:getRefNodeId())) - vec3(box:getCenter())
	if not (size.x > 0.1 and size.x < 100 and size.y > 0.1 and size.y < 100 and size.z > 0.1 and size.z < 100) then
		return vec3(1, 2.3, 0.8), vec3(0, 0, 0)
	end
	return vec3(size.x / 2, size.y / 2, size.z / 2), ref
end

local function refOffset(ref, forward, up) -- from the middle of the car to its reference node. A car's own y axis points backwards
	return up:cross(forward) * ref.x - forward * ref.y + up * ref.z
end

local function ceilingAbove(x, y, z)
	local distance = castRayStatic(vec3(x, y, z - SEARCH_BELOW), vec3(0, 0, 1), SEARCH_DISTANCE)
	if distance < SEARCH_DISTANCE then return vec3(x, y, z - SEARCH_BELOW + distance) end
end

-- Where the middle of the car goes to hang from the ceiling at x, y, and its forward and up direction. The last result
-- says whether all four sides of the car have ceiling above them.
local function hang(x, y, z, heading, half)
	local base = ceilingAbove(x, y, z)
	if not base then return end
	local side = heading:cross(DOWN)
	local function near(offset)
		local hit = ceilingAbove(x + offset.x, y + offset.y, z)
		return hit and math.abs(hit.z - base.z) < MAX_STEP and hit or nil
	end
	local front, back = near(heading * half.y), near(heading * -half.y)
	local right, left = near(side * half.x), near(side * -half.x)
	local forward = front and back and (front - back):normalized() or heading
	local across = right and left and (right - left):normalized() or side
	local up = across:cross(forward):normalized()
	if up.z > 0 then up = -up end
	if -up.z < MAX_SLOPE then forward, up = heading, DOWN end
	local height = 0 -- of the lowest hanging bit
	for _, hit in pairs({front = front, back = back, right = right, left = left}) do height = math.max(height, (hit - base):dot(up)) end
	return base + up * (height + half.z + CLEARANCE), forward, up, (front and back and right and left) ~= nil
end

local function isClear(from, offset)
	local distance = offset:length()
	return distance < 0.01 or castRayStatic(from, offset * (1 / distance), distance) >= distance
end

local function isFree(vehID, center, forward, up, half)
	local side = up:cross(forward)
	for x = -1, 1 do
		for y = -1, 1 do
			if not isClear(center, side * (x * half.x) + forward * (y * half.y)) then return false end
		end
	end
	for _, other in ipairs(getAllVehicles()) do
		if other:getId() ~= vehID and (vec3(other:getPosition()) - center):length() < OTHER_CAR then return false end
	end
	return true
end

-- The closest free spot around the car. When nothing is free, straight above it, and without a ceiling where it is.
local function findSpot(vehID, center, heading, half)
	local fallback
	for _, distance in ipairs({0, 1.5, 3, 5, 8}) do
		for step = 0, distance == 0 and 0 or 7 do
			local angle = step * math.pi / 4
			local x, y = center.x + math.cos(angle) * distance, center.y + math.sin(angle) * distance
			local spot, forward, up, whole = hang(x, y, center.z, heading, half)
			if spot then
				local start = fallback and fallback[1]
				fallback = fallback or {spot, forward, up}
				-- the way there has to be free too, or the car would go through a wall
				if whole and isFree(vehID, spot, forward, up, half) and (not start or isClear(start, spot - start)) then return spot, forward, up end
			end
		end
	end
	if fallback then return fallback[1], fallback[2], fallback[3] end
	return center, heading, DOWN
end

function M.centerOf(vehicle) -- the middle of the car, half its size
	local half, ref = measure(vehicle)
	return vec3(vehicle:getPosition()) - refOffset(ref, vec3(vehicle:getDirectionVector()), vec3(vehicle:getDirectionVectorUp())), half
end

function M.put(vehID, center, forward, up) -- places and repairs a car, also used by SumoMovers.lua
	local vehicle = getObjectByID(vehID)
	local _, ref = measure(vehicle)
	local pos, rot = center + refOffset(ref, forward, up), quatFromDir(-forward, up)
	vehicle:setPositionRotation(pos.x, pos.y, pos.z, rot.x, rot.y, rot.z, rot.w) -- also repairs it, except for its broken meshes
	vehicle:resetBrokenFlexMesh()
	be.nodeGrabber:clearVehicleFixedNodes(vehID)
end

local function place(vehID)
	local vehicle = getObjectByID(vehID)
	if not vehicle then return end
	local center, half = M.centerOf(vehicle)
	local forward, up = vec3(vehicle:getDirectionVector()), vec3(vehicle:getDirectionVectorUp())
	local heading = flat(forward) or flat(up) or vec3(0, 1, 0)
	center, forward, up = findSpot(vehID, center, heading, half)
	M.put(vehID, center, forward, up)
	vehicle:queueLuaCommand("obj:setGravity(9.81)")
	cars[vehID].placedAt = now
end

function M.enter(vehID) -- one of the player's cars is in a reverse gravity zone
	cars[vehID] = cars[vehID] or {tries = 0}
	if resetAt[vehID] and now - resetAt[vehID] < ENTER_TIME then checks[vehID] = now + SETTLE_TIME end
end

function M.leave(vehID)
	cars[vehID], checks[vehID] = nil, nil
end

function M.clear() -- the arena is gone
	cars, checks, resetAt = {}, {}, {}
end

function M.reset(vehID) -- returns false when the car isn't in a reverse gravity zone, then the game can reset it
	local car = cars[vehID]
	if not car then return false end
	if not car.placedAt or now - car.placedAt > REPEAT_TIME then place(vehID) end
	return true
end

function M.onReset(vehID) -- one of the player's cars was reset, by this file or by the game
	resetAt[vehID] = now
	if cars[vehID] then checks[vehID] = now + SETTLE_TIME end -- the game is still moving it, and may reset it more than once
end

function M.onUpdate(dt)
	now = now + dt
	local due = {}
	for vehID, time in pairs(checks) do
		if now >= time then table.insert(due, vehID) end
	end
	for _, vehID in ipairs(due) do
		checks[vehID] = nil
		local car, vehicle = cars[vehID], getObjectByID(vehID)
		if car and vehicle then
			if vehicle:getDirectionVectorUp().z < -0.5 then
				car.tries = 0
			elseif car.tries < MAX_TRIES then
				car.tries = car.tries + 1
				place(vehID)
			end
		end
	end
end

return M
