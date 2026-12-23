-- Tests for Server/Sumo/SumoReferee.lua. Run from the repository root with any Lua interpreter:
--   lua tests/referee_test.lua   (or: nvim -l tests/referee_test.lua)
dofile("Server/Sumo/SumoReferee.lua")
local R = SumoReferee

local function at(x, y, z, tim) return {x = x, y = y, z = z, tim = tim} end

-- zone: inside, edge, outside, and it shrinks with the scale
do
	local zone = R.zone({x = 100, y = 200, z = 400}, 1)
	assert(R.zoneStatus(zone, at(100, 200, 400.5)) == "inside", "middle")
	assert(R.zoneStatus(zone, at(105.8, 200, 400.5)) == "inside", "just inside")
	assert(R.zoneStatus(zone, at(107, 200, 400.5)) == "edge", "half a car over the line")
	assert(R.zoneStatus(zone, at(110, 200, 400.5)) == "outside", "well outside")
	assert(R.zoneStatus(zone, at(100, 200, 380)) == "outside", "fell off below the zone")
	local small = R.zone({x = 100, y = 200, z = 400}, 0.343)
	assert(R.zoneStatus(small, at(105.8, 200, 400.5)) == "outside", "shrunk zone")
	-- the dome and the old box have different corners, tops and bottoms: never a verdict where only one of them applies
	assert(R.zoneStatus(zone, at(105.7, 205.7, 400.5)) == "edge", "corner of the box, outside the dome")
	assert(R.zoneStatus(zone, at(106.4, 200, 400.5)) == "edge", "in the dome, just outside the box")
	assert(R.zoneStatus(zone, at(100, 200, 411)) == "edge", "above the dome, in the box")
	assert(R.zoneStatus(zone, at(100, 200, 395)) == "edge", "under the goal, in the dome")
	assert(R.zoneStatus(small, at(100, 200, 402.4)) == "inside", "a small dome keeps its minimum height")
	assert(R.zone(nil, 1) == nil, "no goal")
end

-- bounds: floor boxes reach down, ceiling boxes reach up, other objects are ignored
do
	local goals = {{x = 0, y = 0, z = 390}, {x = 0, y = 0, z = 410}}
	local boxes = R.bounds({
		{name = "outOfBoundTrigger", position = {0, 0, 368}, scale = {800, 800, 20}},
		{name = "outOfBoundTrigger2", position = {0, 0, 458}, scale = {800, 800, 50}},
		{name = "gravityTrigger", position = {0, 0, 400}, scale = {10, 10, 10}},
	}, goals)
	assert(#boxes == 2, "two boxes")
	assert(not R.isOutOfBounds(boxes, at(0, 0, 390)), "on the arena")
	assert(R.isOutOfBounds(boxes, at(0, 0, 370)), "in the floor box")
	assert(R.isOutOfBounds(boxes, at(0, 0, 300)), "fell through the floor box")
	assert(R.isOutOfBounds(boxes, at(0, 0, 600)), "above the ceiling")
	assert(not R.isOutOfBounds(boxes, at(500, 0, 370)), "next to the box")
	assert(not R.isOutOfBounds(R.bounds({}, goals), at(0, 0, 0)), "arena without a trigger")
end

-- a rotated box
do
	local c = math.sqrt(0.5)
	local boxes = R.bounds({{name = "outOfBoundTrigger", position = {0, 0, 0}, scale = {100, 100, 10},
		rotationMatrix = {c, -c, 0, c, c, 0, 0, 0, 1}}}, {{z = 50}})
	assert(R.isOutOfBounds(boxes, at(65, 0, 0)), "corner of the rotated box")
	assert(not R.isOutOfBounds(boxes, at(49, 49, 0)), "corner of the box before rotating")
end

-- readPosition refuses anything that isn't a position
do
	assert(R.readPosition({pos = {1, 2, 3}, tim = 4}).z == 3)
	assert(R.readPosition(nil) == nil)
	assert(R.readPosition({pos = {1, 2}}) == nil)
	assert(R.readPosition({pos = {0 / 0, 2, 3}}) == nil)
	assert(R.readPosition({pos = {"a", {}, 3}}) == nil)
end

local FLOOR = R.bounds({{name = "outOfBoundTrigger", position = {0, 0, 0}, scale = {100, 100, 10}}}, {{z = 50}})

-- out of bounds takes two checks in a row
do
	local s = {}
	assert(R.check(s, true, at(0, 0, 50, 1), FLOOR) == nil)
	assert(R.check(s, true, at(0, 0, 4, 2), FLOOR) == nil, "first check")
	assert(R.check(s, true, at(0, 0, 50, 3), FLOOR) == nil, "back up")
	assert(R.check(s, true, at(0, 0, 4, 4), FLOOR) == nil)
	assert(R.check(s, true, at(0, 0, 3, 5), FLOOR) == "out of bounds")
end

-- a deleted car, a frozen position, and no position at all
do
	local s, verdict = {}, nil
	R.check(s, true, at(0, 0, 50, 1), FLOOR)
	for i = 1, R.NO_CAR_CHECKS do verdict = R.check(s, false, nil, FLOOR) assert((verdict ~= nil) == (i == R.NO_CAR_CHECKS)) end
	assert(verdict == "no car")

	s = {}
	R.check(s, true, at(0, 0, 50, 1), FLOOR)
	for i = 1, R.FROZEN_CHECKS do verdict = R.check(s, true, at(0, 0, 50, 1), FLOOR) end
	assert(verdict == "frozen")
	assert(R.check(s, true, at(0, 0, 50, 2), FLOOR) == nil, "recovers when positions arrive again")

	s = {}
	for i = 1, R.FROZEN_CHECKS do verdict = R.check(s, true, nil, FLOOR) end
	assert(verdict == "frozen", "never sent a position")

	s = {}
	for i = 1, 200 do assert(R.check(s, true, at(0, 0, 50, i), FLOOR) == nil, "standing still is fine") end
end

-- jumps, and no jump after a lag spike at normal speed
do
	local s = {}
	R.check(s, true, at(0, 0, 50, 1), FLOOR)
	local _, jump = R.check(s, true, at(20, 0, 50, 2), FLOOR)
	assert(jump == nil, "80 m/s")
	_, jump = R.check(s, true, at(200, 0, 50, 3), FLOOR)
	assert(jump, "teleport")
	for _ = 1, 9 do R.check(s, true, at(200, 0, 50, 3), FLOOR) end
	_, jump = R.check(s, true, at(300, 0, 50, 4), FLOOR)
	assert(jump == nil, "100 m in 2.5 s")
end

-- a dead car may roll for a while, but not keep driving
do
	local function drive(perCheck, checks)
		local s, caught = {}, false
		for i = 1, checks do
			R.check(s, true, at(i * perCheck, 0, 50, i), FLOOR)
			caught = R.isDrivingWhileDead(s) or caught
		end
		return caught
	end
	assert(not drive(3, R.DEAD_GRACE_CHECKS), "rolls right after exploding")
	assert(not drive(0.1, 200), "wreck being pushed slowly")
	assert(drive(3, R.DEAD_GRACE_CHECKS + R.DEAD_DRIVING_CHECKS), "kept driving")
end

-- zone verdict without data is never a reason to die
do
	local zone = R.zone({x = 0, y = 0, z = 0}, 1)
	assert(R.zoneVerdict(nil, zone) == "edge")
	assert(R.zoneVerdict({}, zone) == "edge")
	assert(R.zoneVerdict({pos = at(0, 0, 0)}, nil) == "edge")
	assert(R.zoneVerdict({pos = at(50, 0, 0)}, zone) == "outside")
end

print("all referee tests passed")
