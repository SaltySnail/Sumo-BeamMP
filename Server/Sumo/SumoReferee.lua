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
SumoReferee.DEATH_CHECKS = 8 -- checks after a client reported its death in which the server should see it out of bounds (2 s)

-- The client tests the box of the whole car, the server only knows its center of gravity.
-- A car within this distance of the zone may be touching it: the "edge", which counts as safe.
SumoReferee.EDGE_MARGIN = 2.5 -- m, about half a car
SumoReferee.EDGE_MARGIN_UP = 1.5 -- m

-- Size of the safezone in spawnSumoGoal (Client/lua/ge/extensions/Sumo.lua), keep these the same.
-- The client passes a quaternion to a field that expects an axis and degrees, which rotates the zone 1 degree at most,
-- so it is not rotated here.
-- Dome: an ellipsoid around the goal, SAFEZONE_RADIUS and SAFEZONE_MIN_HEIGHT.
local DOME_RADIUS, DOME_MIN_HEIGHT = 6.6, 2.5
-- Box, from before the dome: safezone_marker.dae (3 x 5.6 x 2.4 m, middle 1 m above its origin) scaled by 3.9, 2.1 and
-- 5.3, times goalVecX/Y/Z. goalScale only shrinks x and y.
local BOX_HALF_X, BOX_HALF_Y, BOX_HALF_Z = 3.9 * 1.5, 2.1 * 2.8, 5.3 * 1.2
local BOX_CENTER_UP = 5.3

function SumoReferee.zone(goal, scale)
	if type(goal) ~= "table" or not (goal.x and goal.y and goal.z) then return nil end
	return {x = goal.x, y = goal.y, z = goal.z, scale = scale or 1}
end

local function domeStatus(zone, dx, dy, dz)
	local radius = DOME_RADIUS * zone.scale
	local height = math.max(radius, DOME_MIN_HEIGHT)
	local function within(margin, marginUp)
		return (dx * dx + dy * dy) / (radius + margin) ^ 2 + dz * dz / (height + marginUp) ^ 2 <= 1
	end
	if within(0, 0) then return "inside" end
	return within(SumoReferee.EDGE_MARGIN, SumoReferee.EDGE_MARGIN_UP) and "edge" or "outside"
end

local function boxStatus(zone, dx, dy, dz)
	dz = dz - BOX_CENTER_UP
	local function within(margin, marginUp)
		return math.abs(dx) <= BOX_HALF_X * zone.scale + margin and math.abs(dy) <= BOX_HALF_Y * zone.scale + margin
			and math.abs(dz) <= BOX_HALF_Z + marginUp
	end
	if within(0, 0) then return "inside" end
	return within(SumoReferee.EDGE_MARGIN, SumoReferee.EDGE_MARGIN_UP) and "edge" or "outside"
end

-- "inside", "edge" (might touch the zone) or "outside". The server can't tell which shape the clients have,
-- so where the dome and the box disagree the answer is "edge". Drop boxStatus once every client has the dome.
function SumoReferee.zoneStatus(zone, pos)
	local dx, dy, dz = pos.x - zone.x, pos.y - zone.y, pos.z - zone.z
	local dome, box = domeStatus(zone, dx, dy, dz), boxStatus(zone, dx, dy, dz)
	return dome == box and dome or "edge"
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

-- MP.GetPositionRaw's table as {x, y, z, tim, vx, vy, vz}, nil when a client sent something that isn't a position
function SumoReferee.readPosition(raw)
	if type(raw) ~= "table" or type(raw.pos) ~= "table" then return nil end
	local x, y, z = tonumber(raw.pos[1]), tonumber(raw.pos[2]), tonumber(raw.pos[3])
	if not x or not y or not z then return nil end
	if x ~= x or y ~= y or z ~= z then return nil end -- NaN
	return SumoReferee.readVelocity(raw, {x = x, y = y, z = z, tim = tonumber(raw.tim)})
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

-- After check() for a player whose client reported the death itself. The client notices the out of bounds box the moment
-- the car touches it, the server only at a later check, so this gives the falling car time to get there.
-- Returns "seen" once it is out of bounds, "unseen" when that didn't happen in time, nil while waiting.
function SumoReferee.confirmDeath(state)
	if (state.outOfBounds or 0) > 0 then return "seen" end
	state.deathChecks = (state.deathChecks or 0) + 1
	return state.deathChecks >= SumoReferee.DEATH_CHECKS and "unseen" or nil
end

-- When the safezone timer runs out: "inside", "edge" or "outside". Without a position the player gets the benefit
-- of the doubt, check() handles cars that stay frozen or missing.
function SumoReferee.zoneVerdict(state, zone)
	if not zone or not state or not state.pos then return "edge" end
	return SumoReferee.zoneStatus(zone, state.pos)
end

-- Cheats -------------------------------------------------------------------------------------------------------------
-- What a client changes on its own end (bigger car, unlimited boost, collisions off) is invisible to the server, except
-- through the config it sends, the positions and velocities it sends, and what the other clients see of its car.
-- Everything below only logs, apart from config differences (see configDiff).

SumoReferee.HARD_ACCEL = 5 -- m/s², horizontal speed gained per second that counts as accelerating hard
SumoReferee.HARD_ACCEL_GAP = 0.5 -- s, a hard acceleration streak survives a weaker moment this long (a gear shift)
-- The longest boost of the car packs (controller/ab3.lua and the boostfx jbeams): a tank lasts useTime (1.2 s space,
-- 1.5 s holiday, 5 s for ab3's defaults) and the haunted cars' motorstorm boost useTime + critTime (3 + 1.5 s),
-- plus delayTime and minUseTime. On top of that a car accelerates hard on its own for a few seconds from standstill.
SumoReferee.BOOST_SECONDS = 9 -- s of hard acceleration in a row before it is "endless boost", until enough is learned
SumoReferee.MIN_BOOST_SECONDS = 6 -- s, a learned limit is never lower
SumoReferee.TOP_SPEED = 60 -- m/s (216 km/h), above the holiday boost's peak, until enough is learned
SumoReferee.MIN_TOP_SPEED = 30 -- m/s, a learned limit is never lower
-- Classes whose boosts go beyond the normal limits, never lower than these, also once learned. The Meme Pack's boosts
-- (SumoMemeBoost.lua) add up to 14 m/s at once: a sneeze on top of top speed, a shockwave hitting a light car (the
-- server only lets a class shove with its own boosts, so only cars of that class get shoved in a round), and three sneezes in a row look
-- like one long hard acceleration to a check every second.
SumoReferee.CLASS_LIMITS = {
	["Meme Pack"] = {topSpeed = 75, boostSeconds = 12},
	-- The Superhero Pack's powers (same file) are about as strong: a 7.5 m/s dash on top of top speed, a pull or shove
	-- of up to 6.2 m/s, an updraft that throws a car up 3.5 m/s.
	["Superhero Pack"] = {topSpeed = 75, boostSeconds = 12},
}
SumoReferee.LEARN_SAMPLES = 30 -- player rounds of a class before its own limits are used
SumoReferee.LEARN_KEEP = 300 -- player rounds kept per class, the oldest go first
SumoReferee.LEARN_MARGIN = 1.25 -- the limit is the 95th percentile of what was seen, times this

SumoReferee.THROUGH_DISTANCE = 1.5 -- m between the centres of two cars, closer than two cars can get side by side
SumoReferee.THROUGH_HEIGHT = 1 -- m, more height difference than this is one car on top of the other
SumoReferee.THROUGH_SPEED = 5 -- m/s, closing speed of the two cars
SumoReferee.THROUGH_UNCHANGED = 2 -- m/s, a velocity that changed less than this over a crash didn't feel it

SumoReferee.WITNESSES = 2 -- other players that have to report the same thing about a car
SumoReferee.BIG_FACTOR = 1.4 -- reported box volume against the normal one for "big car"
SumoReferee.SIZE_CARS = 3 -- cars of a class this round needed to compare against when nothing was learned

local function flattenTree(node, parts) -- newer configs have a partsTree instead of parts
	for slot, child in pairs(type(node) == "table" and type(node.children) == "table" and node.children or {}) do
		if type(child) == "table" then
			parts[slot] = child.chosenPartName or ""
			flattenTree(child, parts)
		end
	end
	return parts
end

local function partsOf(config)
	if type(config) ~= "table" then return nil end
	if type(config.parts) == "table" and next(config.parts) then return config.parts end
	if type(config.partsTree) == "table" then
		local parts = flattenTree(config.partsTree, {})
		if next(parts) then return parts end
	end
	return nil
end

local function isScaleVar(name) -- vars that make a car bigger without a part
	name = tostring(name):lower()
	for _, word in ipairs({"scale", "size", "width", "length", "height", "wheelbase", "track", "wide"}) do
		if name:find(word, 1, true) then return true end
	end
	return false
end

local function sortedKeys(t)
	local keys = {}
	for k in pairs(t) do table.insert(keys, k) end
	table.sort(keys, function(a, b) return tostring(a) < tostring(b) end)
	return keys
end

-- Compares the config a player spawned or edited (the decoded spawn data {jbm, vcf}) with the one they were given.
-- Returns a list of differences, or nil when there is nothing to compare, and whether the model or a var differs.
-- The game fills empty slots and adds defaults, so only slots and vars of the given config count, and a var it didn't
-- have only when it looks like a size var. Parts can also be renamed by a game update, vars and the model are not.
function SumoReferee.configDiff(expected, spawned)
	if type(expected) ~= "table" or type(spawned) ~= "table" then return nil end
	local diffs, certain = {}, false
	local wantModel = expected.model or expected.mainPartName
	local model = spawned.jbm or (type(spawned.vcf) == "table" and (spawned.vcf.model or spawned.vcf.mainPartName))
	if wantModel and model and model ~= wantModel then
		table.insert(diffs, "a " .. tostring(model) .. " instead of their " .. tostring(wantModel))
		return diffs, true
	end
	local vcf = spawned.vcf
	if type(vcf) ~= "table" then return nil end
	local compared = false
	local want, have = partsOf(expected), partsOf(vcf)
	if want and have then
		compared = true
		for _, slot in ipairs(sortedKeys(want)) do
			local part = have[slot]
			if part ~= nil and part ~= want[slot] then
				table.insert(diffs, string.format("part %s: %s (should be %s)", slot, part == "" and "none" or part,
					want[slot] == "" and "none" or want[slot]))
			end
		end
	end
	local wantVars = type(expected.vars) == "table" and expected.vars or {}
	if type(vcf.vars) == "table" then
		compared = true
		for _, name in ipairs(sortedKeys(vcf.vars)) do
			local value, should = tonumber(vcf.vars[name]), tonumber(wantVars[name])
			if value and should and math.abs(value - should) > 1e-4 * math.max(1, math.abs(should)) then
				table.insert(diffs, string.format("var %s: %g (should be %g)", name, value, should))
				certain = true
			elseif value and should == nil and isScaleVar(name) then
				table.insert(diffs, string.format("var %s: %g (not in their config)", name, value))
				certain = true
			end
		end
	end
	if not compared then return nil end
	return diffs, certain
end

-- MP.GetPositionRaw's velocity, adds vx, vy, vz to a position from readPosition
local function readVelocity(raw, pos)
	if not pos or type(raw) ~= "table" or type(raw.vel) ~= "table" then return pos end
	local x, y, z = tonumber(raw.vel[1]), tonumber(raw.vel[2]), tonumber(raw.vel[3])
	if x and y and z and x == x and y == y and z == z then pos.vx, pos.vy, pos.vz = x, y, z end
	return pos
end
SumoReferee.readVelocity = readVelocity

local function percentile(list, p)
	local sorted = {}
	for i, v in ipairs(list) do sorted[i] = v end
	table.sort(sorted)
	return sorted[math.max(1, math.ceil(#sorted * p))]
end

-- The limits for a class: learned from stats ({[class] = {topSpeeds = {}, boostSeconds = {}}}) once there are enough
-- player rounds, before that the fixed ones.
function SumoReferee.limits(stats, class)
	local learned = type(stats) == "table" and type(stats[class]) == "table" and stats[class] or {}
	local limits = {topSpeed = SumoReferee.TOP_SPEED, boostSeconds = SumoReferee.BOOST_SECONDS}
	if type(learned.topSpeeds) == "table" and #learned.topSpeeds >= SumoReferee.LEARN_SAMPLES then
		limits.topSpeed = math.max(SumoReferee.MIN_TOP_SPEED, percentile(learned.topSpeeds, 0.95) * SumoReferee.LEARN_MARGIN)
		limits.learned = true
	end
	if type(learned.boostSeconds) == "table" and #learned.boostSeconds >= SumoReferee.LEARN_SAMPLES then
		limits.boostSeconds = math.max(SumoReferee.MIN_BOOST_SECONDS,
			percentile(learned.boostSeconds, 0.95) * SumoReferee.LEARN_MARGIN)
		limits.learned = true
	end
	local floor = SumoReferee.CLASS_LIMITS[class]
	if floor then
		limits.topSpeed = math.max(limits.topSpeed, floor.topSpeed or 0)
		limits.boostSeconds = math.max(limits.boostSeconds, floor.boostSeconds or 0)
	end
	return limits
end

-- Adds one player round of a class: its top speed and longest hard acceleration. Only for players nothing was logged about.
function SumoReferee.learn(stats, class, topSpeed, boostSeconds)
	stats = type(stats) == "table" and stats or {}
	if not class or not topSpeed then return stats end
	stats[class] = type(stats[class]) == "table" and stats[class] or {}
	local entry = stats[class]
	for key, value in pairs({topSpeeds = topSpeed, boostSeconds = boostSeconds or 0}) do
		entry[key] = type(entry[key]) == "table" and entry[key] or {}
		table.insert(entry[key], math.floor(value * 10 + 0.5) / 10)
		while #entry[key] > SumoReferee.LEARN_KEEP do table.remove(entry[key], 1) end
	end
	return stats
end

-- After check() with a new position, dt seconds after the last one. Keeps state.topSpeed and state.longestBoost.
-- Returns the speed when it is above limits.topSpeed, and the seconds of hard acceleration when above limits.boostSeconds.
function SumoReferee.motion(state, pos, dt, limits)
	if not pos or not dt or dt <= 0 then return nil end
	local speed
	if pos.vx then
		speed = math.sqrt(pos.vx * pos.vx + pos.vy * pos.vy)
	elseif state.motionPos then
		local dx, dy = pos.x - state.motionPos.x, pos.y - state.motionPos.y
		speed = math.sqrt(dx * dx + dy * dy) / dt
	end
	state.motionPos = pos
	if not speed then return nil end
	if state.hSpeed then
		local accel = (speed - state.hSpeed) / dt
		if accel >= SumoReferee.HARD_ACCEL then
			state.boost, state.boostGap = (state.boost or 0) + dt, 0
		elseif (state.boost or 0) > 0 then
			state.boostGap = (state.boostGap or 0) + dt
			if state.boostGap > SumoReferee.HARD_ACCEL_GAP then state.boost = 0 end
		end
		state.longestBoost = math.max(state.longestBoost or 0, state.boost or 0)
	end
	state.hSpeed = speed
	state.topSpeed = math.max(state.topSpeed or 0, speed)
	limits = limits or SumoReferee.limits(nil, nil)
	return speed > limits.topSpeed and speed or nil, (state.boost or 0) > limits.boostSeconds and state.boost or nil
end

local function closestApproach(a1, a2, b1, b2) -- two cars moving in a straight line from a1 to a2 and b1 to b2
	local rx, ry, rz = a1.x - b1.x, a1.y - b1.y, a1.z - b1.z
	local mx, my, mz = (a2.x - b2.x) - rx, (a2.y - b2.y) - ry, (a2.z - b2.z) - rz
	local t = 0
	local m2 = mx * mx + my * my
	if m2 > 1e-9 then t = math.max(0, math.min(1, -(rx * mx + ry * my) / m2)) end
	local x, y, z = rx + mx * t, ry + my * t, rz + mz * t
	return math.sqrt(x * x + y * y), math.abs(z)
end

local function velocity(pos) return pos.vx and {pos.vx, pos.vy, pos.vz} or nil end
local function length(x, y, z) return math.sqrt(x * x + y * y + (z or 0) ^ 2) end

-- Two cars that pass through each other: one of them has collisions off. Call once per check with every living car:
-- cars = {[name] = {prev = position, pos = position}} (positions with velocities). round: a table kept for the round.
-- An overlap found now is judged at the next call: the car whose velocity didn't change over the crash drove through.
-- Returns a list of {suspect, other, speed}.
function SumoReferee.driveThroughs(round, cars)
	local found = {}
	for _, pending in ipairs(round.pending or {}) do
		local car = cars[pending.name]
		local after = car and car.pos and velocity(car.pos)
		if after then
			local b = pending.before
			if length(after[1] - b[1], after[2] - b[2], after[3] - b[3]) < SumoReferee.THROUGH_UNCHANGED then
				table.insert(found, {suspect = pending.name, other = pending.other, speed = pending.speed})
			end
		end
	end
	round.pending = {}
	local names = sortedKeys(cars)
	for i = 1, #names do
		for j = i + 1, #names do
			local a, b = cars[names[i]], cars[names[j]]
			local va, vb = a.prev and velocity(a.prev), b.prev and velocity(b.prev)
			if va and vb and a.pos and b.pos then
				local closing = length(va[1] - vb[1], va[2] - vb[2])
				local distance, height = closestApproach(a.prev, a.pos, b.prev, b.pos)
				if closing >= SumoReferee.THROUGH_SPEED and distance < SumoReferee.THROUGH_DISTANCE
					and height < SumoReferee.THROUGH_HEIGHT then
					table.insert(round.pending, {name = names[i], other = names[j], before = va, speed = length(va[1], va[2], va[3])})
					table.insert(round.pending, {name = names[j], other = names[i], before = vb, speed = length(vb[1], vb[2], vb[3])})
				end
			end
		end
	end
	return found
end

-- A client's report about another player's car. kind: "ghost" (I hit it and it didn't move) or "size" (its box,
-- value {x, y, z} in m). Reports about yourself don't count. Returns how many other players reported this kind about target.
function SumoReferee.witness(round, kind, reporter, target, value)
	if not reporter or not target or reporter == target then return 0 end
	round.witness = round.witness or {}
	round.witness[kind] = round.witness[kind] or {}
	local reports = round.witness[kind][target] or {}
	round.witness[kind][target] = reports
	reports[reporter] = value == nil and true or value
	local count = 0
	for _ in pairs(reports) do count = count + 1 end
	return count
end

local function volume(size)
	if type(size) ~= "table" then return nil end
	local x, y, z = tonumber(size[1] or size.x), tonumber(size[2] or size.y), tonumber(size[3] or size.z)
	if not x or not y or not z or x <= 0 or y <= 0 or z <= 0 or x > 100 or y > 100 or z > 100 then return nil end
	return x * y * z
end
SumoReferee.volume = volume

local function median(list)
	if #list == 0 then return nil end
	table.sort(list)
	local middle = (#list + 1) / 2
	return (list[math.floor(middle)] + list[math.ceil(middle)]) / 2
end

-- The box volume other players see of target's car (median of their reports), nil without reports
function SumoReferee.reportedVolume(round, target)
	local reports = round.witness and round.witness.size and round.witness.size[target]
	local volumes = {}
	for _, size in pairs(reports or {}) do
		local v = volume(size)
		if v then table.insert(volumes, v) end
	end
	return median(volumes)
end

-- The normal box volume of a car: what was learned for its config, else the median of the class this round
-- (others: names of the players in the same class), nil when there isn't enough to compare against.
function SumoReferee.normalVolume(round, learnedVolume, others)
	if tonumber(learnedVolume) then return tonumber(learnedVolume) end
	local volumes = {}
	for _, name in ipairs(others or {}) do
		local v = SumoReferee.reportedVolume(round, name)
		if v then table.insert(volumes, v) end
	end
	if #volumes < SumoReferee.SIZE_CARS then return nil end
	return median(volumes)
end

-- How many times bigger the car of target looks to at least WITNESSES other players than normal, nil when it doesn't
function SumoReferee.bigCar(round, target, normal)
	local reports = round.witness and round.witness.size and round.witness.size[target]
	if not reports or not normal or normal <= 0 then return nil end
	local big, volumes = 0, {}
	for _, size in pairs(reports) do
		local v = volume(size)
		if v and v > normal * SumoReferee.BIG_FACTOR then
			big = big + 1
			table.insert(volumes, v)
		end
	end
	if big < SumoReferee.WITNESSES then return nil end
	return median(volumes) / normal
end
