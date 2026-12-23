-- Server-side referee: judges safezones, out of bounds and missing cars from the positions the BeamMP server receives,
-- so the outcome of a round doesn't depend on what a client says about itself.
-- Pure Lua (no BeamMP APIs) so it can be tested standalone, see tests/referee_test.lua.
-- BeamMP loads every top-level .lua file of the plugin into one state, so Sumo.lua uses the global below.
--
-- Positions still come from the clients (BeamMP has no server physics), but a faked position is where everyone sees the car.

SumoReferee = {}

SumoReferee.CHECK_INTERVAL = 0.25 -- seconds between checks
SumoReferee.OUT_OF_BOUNDS_CHECKS = 2 -- checks in a row before a car counts as out of bounds
SumoReferee.NO_CAR_CHECKS = 8 -- checks in a row without the car (2 s)
SumoReferee.FROZEN_CHECKS = 32 -- checks in a row without a new position (8 s), a short lag spike must not kill anyone
SumoReferee.JUMP_SPEED = 120 -- m/s, moving faster than this between two checks is logged as a jump
SumoReferee.DRIVING_SPEED = 5 -- m/s, an exploded car can roll, but not keep this up
SumoReferee.DEAD_GRACE_CHECKS = 32 -- checks after dying in which the car may still move (8 s)
SumoReferee.DEAD_DRIVING_CHECKS = 8 -- checks in a row a dead car has to drive after that

-- The client tests the box of the whole car, the server only knows its center of gravity.
-- A car within this distance of the zone may be touching it: the "edge", which counts as safe.
SumoReferee.EDGE_MARGIN = 2.5 -- m, about half a car
SumoReferee.EDGE_MARGIN_UP = 1.5 -- m

-- Size of the zone in spawnSumoGoal (Client/lua/ge/extensions/Sumo.lua), keep these the same:
-- safezone_marker.dae (3 x 5.6 x 2.4 m, middle 1 m above its origin) scaled by 3.9, 2.1 and 5.3, times goalVecX/Y/Z.
-- goalScale only shrinks x and y. The client passes a quaternion to a field that expects an axis and degrees,
-- which rotates the marker 1 degree at most, so the zone is not rotated here.
local ZONE_HALF_X, ZONE_HALF_Y, ZONE_HALF_Z = 3.9 * 1.5, 2.1 * 2.8, 5.3 * 1.2
local ZONE_CENTER_UP = 5.3

function SumoReferee.zone(goal, scale)
	if type(goal) ~= "table" or not (goal.x and goal.y and goal.z) then return nil end
	scale = scale or 1
	return {
		x = goal.x, y = goal.y, z = goal.z + ZONE_CENTER_UP,
		halfX = ZONE_HALF_X * scale, halfY = ZONE_HALF_Y * scale, halfZ = ZONE_HALF_Z,
	}
end

-- "inside", "edge" (might touch the zone) or "outside"
function SumoReferee.zoneStatus(zone, pos)
	local dx, dy, dz = math.abs(pos.x - zone.x), math.abs(pos.y - zone.y), math.abs(pos.z - zone.z)
	if dx <= zone.halfX and dy <= zone.halfY and dz <= zone.halfZ then return "inside" end
	local margin, marginUp = SumoReferee.EDGE_MARGIN, SumoReferee.EDGE_MARGIN_UP
	if dx <= zone.halfX + margin and dy <= zone.halfY + margin and dz <= zone.halfZ + marginUp then return "edge" end
	return "outside"
end

-- The out of bounds boxes of an arena. objects: decoded lines of its obstacles.prefab.json, goals: its goals.
-- A box below the goals also covers everything under it and a box above them everything over it,
-- so a fast car can't pass through a thin box between two checks.
function SumoReferee.bounds(objects, goals)
	local lowest, highest = math.huge, -math.huge
	for _, goal in ipairs(goals or {}) do
		lowest, highest = math.min(lowest, goal.z), math.max(highest, goal.z)
	end
	local boxes = {}
	for _, object in ipairs(objects or {}) do
		local p = object.position
		if type(object.name) == "string" and object.name:find("outOfBoundTrigger", 1, true) and type(p) == "table" and p[3] then
			local s = type(object.scale) == "table" and object.scale or {1, 1, 1}
			local box = {
				x = p[1], y = p[2], halfX = s[1] / 2, halfY = s[2] / 2,
				bottom = p[3] - s[3] / 2, top = p[3] + s[3] / 2,
			}
			local m = object.rotationMatrix
			if type(m) == "table" and m[5] then -- only the heading, these boxes lie flat
				local length = math.sqrt(m[1] ^ 2 + m[2] ^ 2)
				if length > 0.001 then box.cos, box.sin = m[1] / length, m[2] / length end
			end
			if box.top < lowest then box.bottom = -math.huge elseif box.bottom > highest then box.top = math.huge end
			table.insert(boxes, box)
		end
	end
	return boxes
end

function SumoReferee.isOutOfBounds(boxes, pos)
	for _, box in ipairs(boxes) do
		local dx, dy = pos.x - box.x, pos.y - box.y
		if box.cos then dx, dy = dx * box.cos + dy * box.sin, dy * box.cos - dx * box.sin end
		if math.abs(dx) <= box.halfX and math.abs(dy) <= box.halfY and pos.z >= box.bottom and pos.z <= box.top then
			return true
		end
	end
	return false
end

-- MP.GetPositionRaw's table as {x, y, z, tim}, nil when a client sent something that isn't a position
function SumoReferee.readPosition(raw)
	if type(raw) ~= "table" or type(raw.pos) ~= "table" then return nil end
	local x, y, z = tonumber(raw.pos[1]), tonumber(raw.pos[2]), tonumber(raw.pos[3])
	if not x or not y or not z then return nil end
	if x ~= x or y ~= y or z ~= z then return nil end -- NaN
	return {x = x, y = y, z = z, tim = tonumber(raw.tim)}
end

-- One check of one player. state: a table kept for this player during the round (starts empty).
-- hasCar: whether the player still has the car of this round, pos: from readPosition or nil.
-- Returns why the player should be out ("no car", "frozen", "out of bounds") or nil, and the speed of a jump or nil.
function SumoReferee.check(state, hasCar, pos, boxes)
	if not hasCar then
		state.noCar = (state.noCar or 0) + 1
		return state.noCar >= SumoReferee.NO_CAR_CHECKS and "no car" or nil
	end
	state.noCar = 0

	local isNew = pos and (not state.pos or pos.tim ~= state.pos.tim)
	if not isNew then
		state.frozen = (state.frozen or 0) + 1
		return state.frozen >= SumoReferee.FROZEN_CHECKS and "frozen" or nil
	end

	local jump
	state.speed = 0
	if state.pos then
		local dx, dy, dz = pos.x - state.pos.x, pos.y - state.pos.y, pos.z - state.pos.z
		state.speed = math.sqrt(dx * dx + dy * dy + dz * dz) / (((state.frozen or 0) + 1) * SumoReferee.CHECK_INTERVAL)
		if state.speed > SumoReferee.JUMP_SPEED then jump = state.speed end
	end
	state.frozen = 0
	state.pos = pos

	state.outOfBounds = SumoReferee.isOutOfBounds(boxes, pos) and (state.outOfBounds or 0) + 1 or 0
	return state.outOfBounds >= SumoReferee.OUT_OF_BOUNDS_CHECKS and "out of bounds" or nil, jump
end

-- After check() for a player that is dead: true once the car keeps driving, so the client ignored its explosion.
function SumoReferee.isDrivingWhileDead(state)
	state.deadChecks = (state.deadChecks or 0) + 1
	local driving = state.deadChecks > SumoReferee.DEAD_GRACE_CHECKS and state.noCar == 0
		and state.outOfBounds == 0 and (state.speed or 0) > SumoReferee.DRIVING_SPEED
	state.deadDriving = driving and (state.deadDriving or 0) + 1 or 0
	return state.deadDriving >= SumoReferee.DEAD_DRIVING_CHECKS
end

-- When the safezone timer runs out: "inside", "edge" or "outside". Without a position the player gets the benefit
-- of the doubt, check() handles cars that stay frozen or missing.
function SumoReferee.zoneVerdict(state, zone)
	if not zone or not state or not state.pos then return "edge" end
	return SumoReferee.zoneStatus(zone, state.pos)
end
