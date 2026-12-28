-- Tests for the cheat checks of Server/Sumo/SumoReferee.lua. Run from the repository root:
--   lua tests/refereeCheats_test.lua   (or: nvim -l tests/refereeCheats_test.lua)
dofile("Server/Sumo/SumoReferee.lua")
local R = SumoReferee

local function has(list, text)
	for _, line in ipairs(list or {}) do if line:find(text, 1, true) then return true end end
	return false
end

-- readPosition keeps the velocity
do
	local p = R.readPosition({pos = {1, 2, 3}, vel = {4, 5, 6}, tim = 7})
	assert(p.vx == 4 and p.vy == 5 and p.vz == 6 and p.tim == 7)
	p = R.readPosition({pos = {1, 2, 3}, vel = {0 / 0, 5, 6}})
	assert(p and p.vx == nil, "NaN velocity is dropped, the position stays")
	assert(R.readPosition({pos = {1, 2, 3}}).vx == nil)
end

-- configDiff: model, parts and vars against the config they were given
do
	local given = {model = "covet", parts = {covet_body = "covet_body", covet_spoiler = ""}, vars = {["$fuel"] = 50}}
	local same = {jbm = "covet", vcf = {parts = {covet_body = "covet_body", covet_spoiler = "", covet_extra = "x"},
		vars = {["$fuel"] = 50, ["$springs"] = 2}}}
	local diffs, certain = R.configDiff(given, same)
	assert(diffs and #diffs == 0 and not certain, "filled in defaults and extra slots are fine")

	diffs, certain = R.configDiff(given, {jbm = "pickup", vcf = {}})
	assert(has(diffs, "a pickup instead of their covet") and certain, "other model")

	diffs, certain = R.configDiff(given, {jbm = "covet", vcf = {parts = {covet_body = "covet_body_wide", covet_spoiler = "covet_wing"}}})
	assert(has(diffs, "part covet_body: covet_body_wide (should be covet_body)"), "changed part")
	assert(has(diffs, "part covet_spoiler: covet_wing (should be none)"), "added part")
	assert(not certain, "parts alone could be a game update")

	diffs, certain = R.configDiff(given, {jbm = "covet", vcf = {parts = {covet_body = "covet_body"}, vars = {["$fuel"] = 80, ["$body_scale"] = 1.6}}})
	assert(has(diffs, "var $fuel: 80 (should be 50)") and has(diffs, "var $body_scale: 1.6 (not in their config)"), "vars")
	assert(certain, "vars are certain")

	diffs = R.configDiff(given, {jbm = "covet", vcf = {partsTree = {chosenPartName = "covet", children = {
		covet_body = {chosenPartName = "covet_body_big", children = {}}}}}})
	assert(has(diffs, "part covet_body: covet_body_big"), "partsTree")

	assert(R.configDiff(given, {jbm = "covet"}) == nil, "nothing to compare")
	assert(R.configDiff(nil, same) == nil)
end

-- limits: fixed until enough is learned, then the 95th percentile with a margin
do
	local limits = R.limits({}, "small")
	assert(limits.topSpeed == R.TOP_SPEED and limits.boostSeconds == R.BOOST_SECONDS and not limits.learned)
	local stats = {}
	for i = 1, R.LEARN_SAMPLES do stats = R.learn(stats, "small", 30 + i % 10, 3) end
	limits = R.limits(stats, "small")
	assert(limits.learned and math.abs(limits.topSpeed - 39 * R.LEARN_MARGIN) < 0.01, limits.topSpeed)
	assert(limits.boostSeconds == R.MIN_BOOST_SECONDS, "never below the minimum")
	for _ = 1, R.LEARN_KEEP + 10 do R.learn(stats, "small", 20, 1) end
	assert(#stats.small.topSpeeds == R.LEARN_KEEP, "old rounds go")
	assert(R.limits(stats, "small").topSpeed == R.MIN_TOP_SPEED)
	assert(not R.limits(stats, "big").learned, "per class")
end

-- motion: too fast and endless boost
do
	local limits = {topSpeed = 40, boostSeconds = 6}
	local state = {}
	local fast
	for i = 0, 20 do fast = R.motion(state, {x = i, y = 0, z = 0, vx = 30 + i, vy = 0, vz = -50}, 0.25, limits) end
	assert(fast == 50 and state.topSpeed == 50, "horizontal speed only")

	-- a car that boosts for 1.5 s, coasts, boosts again: never endless
	state = {}
	local speed, boost = 10, nil
	for second = 0, 30, 0.25 do
		local phase = second % 4
		speed = speed + (phase < 1.5 and 10 or -2) * 0.25
		local _, b = R.motion(state, {x = 0, y = 0, z = 0, vx = speed, vy = 0, vz = 0}, 0.25, limits)
		boost = boost or b
	end
	assert(not boost and state.longestBoost <= 1.75, "normal boosts")

	-- unlimited boost: keeps accelerating, a short gap (gear shift) doesn't end it
	state, speed, boost = {}, 0, nil
	for i = 1, 40 do
		speed = speed + (i % 8 == 0 and 0 or 8 * 0.25)
		local _, b = R.motion(state, {x = 0, y = 0, z = 0, vx = 0, vy = speed, vz = 0}, 0.25, {topSpeed = 1000, boostSeconds = 6})
		boost = boost or b
	end
	assert(boost and boost > 6, "endless boost")

	-- without velocities it uses the positions
	state = {}
	R.motion(state, {x = 0, y = 0, z = 0}, 0.25, limits)
	local f = R.motion(state, {x = 15, y = 0, z = 0}, 0.25, limits)
	assert(f == 60)
end

-- driveThroughs: an overlap is judged at the next check by whose velocity didn't change
do
	local function car(x, y, vx, vy) return {x = x, y = y, z = 0, vx = vx, vy = vy, vz = 0} end
	-- ghost drives east through honest, who drives west and bounces back
	local round = {}
	local found = R.driveThroughs(round, {
		ghost = {prev = car(-4, 0, 32, 0), pos = car(4, 0.5, 32, 0)},
		honest = {prev = car(4, 0, -8, 0), pos = car(2, 0.5, -8, 0)},
	})
	assert(#found == 0 and #round.pending == 2, "judged next time")
	found = R.driveThroughs(round, {
		ghost = {prev = car(4, 0.5, 32, 0), pos = car(12, 0.5, 32, 0.5)},
		honest = {prev = car(2, 0.5, -8, 0), pos = car(3, 0.5, 6, 1)},
	})
	assert(#found == 1 and found[1].suspect == "ghost" and found[1].other == "honest" and found[1].speed == 32)

	-- a normal crash: they never get that close, and both velocities change
	round = {}
	R.driveThroughs(round, {
		a = {prev = car(-4, 0, 10, 0), pos = car(-1.2, 0, 10, 0)},
		b = {prev = car(4, 0, -10, 0), pos = car(1.2, 0, -10, 0)},
	})
	assert(#round.pending == 0, "2.4 m apart is a crash, not an overlap")

	-- side by side, same speed: no closing speed
	round = {}
	R.driveThroughs(round, {
		a = {prev = car(0, 0, 10, 0), pos = car(2.5, 0, 10, 0)},
		b = {prev = car(0, 1, 10, 0), pos = car(2.5, 1, 10, 0)},
	})
	assert(#round.pending == 0)

	-- one car flying over the other
	round = {}
	local high = {prev = {x = -4, y = 0, z = 3, vx = 16, vy = 0, vz = 0}, pos = {x = 0, y = 0, z = 3, vx = 16, vy = 0, vz = 0}}
	R.driveThroughs(round, {high = high, low = {prev = car(4, 0, -8, 0), pos = car(2, 0, -8, 0)}})
	assert(#round.pending == 0, "on top of each other")
end

-- witnesses: only other players count, once each
do
	local round = {}
	assert(R.witness(round, "ghost", "cheat", "cheat") == 0, "not about yourself")
	assert(R.witness(round, "ghost", "a", "cheat") == 1)
	assert(R.witness(round, "ghost", "a", "cheat") == 1, "same reporter twice")
	assert(R.witness(round, "ghost", "b", "cheat") == 2)
	assert(R.witness(round, "ghost", nil, "cheat") == 0)
end

-- big car: several players see a box much bigger than normal
do
	local round = {}
	local normal = {4, 1.8, 1.4}
	local big = {6, 2.7, 2.1}
	for _, target in ipairs({"a", "b", "c", "giant"}) do
		for _, reporter in ipairs({"a", "b", "c", "giant"}) do
			R.witness(round, "size", reporter, target, target == "giant" and big or normal)
		end
	end
	R.witness(round, "size", "giant", "a", {40, 40, 40}) -- the cheater lies about others: the median stays
	local volume = R.normalVolume(round, nil, {"a", "b", "c", "giant"})
	assert(math.abs(volume - 4 * 1.8 * 1.4) < 0.01, volume)
	assert(R.bigCar(round, "a", volume) == nil, "honest")
	local factor = R.bigCar(round, "giant", volume)
	assert(factor and math.abs(factor - 3.375) < 0.01, factor)
	assert(R.normalVolume({}, nil, {"a"}) == nil, "not enough cars")
	assert(R.normalVolume(round, 12, {}) == 12, "learned")

	local lonely = {}
	R.witness(lonely, "size", "a", "giant", big)
	assert(R.bigCar(lonely, "giant", 10) == nil, "one witness isn't enough")
	assert(R.volume({1, 2, 0}) == nil and R.volume({500, 1, 1}) == nil, "nonsense boxes")
end

print("all referee cheat tests passed")
