-- The script that moves the arena parts, with the real props. Run from the repository root with Neovim:
-- nvim -l tests/moverDrive_test.lua
package.path = "Client/lua/common/?.lua;" .. package.path
local now = 1000
package.loaded.socket = {gettime = function() return now end}
local path = require("sumoMoverPath")
local function near(a, b, margin) assert(math.abs(a - b) <= (margin or 1e-6), a .. " should be " .. b) end

local function read(model) -- the jbeam as the game would give it to the vehicle
	local file = assert(io.open("Client/vehicles/" .. model .. "/" .. model .. ".jbeam"))
	local raw = vim.json.decode(file:read("*a"))[model]
	file:close()
	local nodes, byName, options = {}, {}, {}
	for i, row in ipairs(raw.nodes) do
		if #row == 0 then for k, value in pairs(row) do options[k] = value end
		elseif i > 1 then
			local cid = #nodes + 1
			nodes[cid] = {pos = {x = row[2], y = row[3], z = row[4]}, fixed = options.fixed, name = row[1]}
			byName[row[1]] = cid
		end
	end
	local beams = {}
	for i, row in ipairs(raw.beams) do
		if #row == 2 and i > 1 then table.insert(beams, {cid = #beams + 1, id1 = byName[row[1]], id2 = byName[row[2]], mover = true}) end
	end
	return {nodes = nodes, beams = beams, refNodes = {[0] = {ref = byName.ref, back = byName.back}}}
end

local function spawn(model, part, turn, at) -- turn: how the prop stands in the world
	local lengths, calls, log = {}, {n = 0}, {ghost = nil, asked = 0}
	v = {data = read(model)}
	obj = {
		getPosition = function() return at end, getID = function() return 7 end,
		getNodePosition = function(_, cid)
			local p = v.data.nodes[cid].pos
			return {x = p.x * math.cos(turn) - p.y * math.sin(turn), y = p.x * math.sin(turn) + p.y * math.cos(turn), z = p.z}
		end,
		setBeamLength = function(_, cid, length) lengths[cid] = length calls.n = calls.n + 1 end,
		setGhostEnabled = function(_, on) log.ghost = on end,
		queueGameEngineLua = function() log.asked = log.asked + 1 end,
	}
	enablePhysicsStepHook = function() end
	local mover = dofile("Client/lua/vehicle/extensions/sumoMover.lua")
	mover.setup(part)
	local function run(seconds)
		for i = 1, math.floor(seconds * 200 + 0.5) do
			now = now + 0.005
			mover.onPhysicsStep(0.005)
			if i % 4 == 0 then mover.updateGFX(0.02) end
		end
	end
	local function check(angle, position) -- every beam is as long as the distance between its anchor and the node in the world
		assert(#v.data.beams == #lengths and #lengths > 100)
		for _, beam in ipairs(v.data.beams) do
			local a, n = v.data.nodes[beam.id1].pos, v.data.nodes[beam.id2].pos
			local ax, ay, az = at.x + a.x * math.cos(turn) - a.y * math.sin(turn), at.y + a.x * math.sin(turn) + a.y * math.cos(turn), at.z + a.z
			local nx, ny, nz = position[1] + n.x * math.cos(angle) - n.y * math.sin(angle), position[2] + n.x * math.sin(angle) + n.y * math.cos(angle), position[3] + n.z
			near(lengths[beam.cid], math.sqrt((ax - nx) ^ 2 + (ay - ny) ^ 2 + (az - nz) ^ 2), 0.02)
		end
	end
	return mover, run, check, calls, log
end

local arm = {type = "arm", position = {10, 20, 30}, startAngle = -90, speedStart = 0.3, speedEnd = 0.55, speedUpTime = 240}
local mover, run, check, calls, log = spawn("sumo_arm", arm, math.pi, {x = 10.02, y = 19.99, z = 30.01})
assert(log.ghost == true, "the arm must not hit anyone before it is in place")
run(3)
check(-math.pi / 2, arm.position)
assert(log.asked > 0, "in place: it asks whether it can become solid")
mover.setSolid()
assert(log.ghost == false)
local before = calls.n
run(1)
assert(calls.n == before, "standing still costs nothing")
mover.setClock(500)
mover.setStart(now + 500 + 1)
run(1)
near(mover.getState() % (2 * math.pi), 1.5 * math.pi, 0.02)
run(30)
local target = path.arm(arm, 30)
check(target, arm.position)
near(path.turn(mover.getState(), target), 0, 0.01)
assert(log.ghost == false, "it stays solid while it keeps up")
now = now + 4 -- the PC froze: 1.3 rad behind at this speed, less than a quarter turn
run(0.1)
assert(log.ghost == false)
now = now + 5 -- and now more
run(0.1)
assert(log.ghost == true, "far behind: no collision")
run(4)
near(path.turn(mover.getState(), path.arm(arm, 43.2)), 0, 0.05)
assert(log.ghost == true, "nobody said it is free")
mover.setSolid()
assert(log.ghost == false)
mover.onReset()
assert(log.ghost == true)

local lift = {type = "lift", position = {-5, 6, 435}, travel = 4, wait = 3, move = 4, phase = 7}
mover, run, check, calls, log = spawn("sumo_lift", lift, math.pi, {x = -5, y = 6, z = 439})
run(1)
check(math.pi, {-5, 6, 439})
mover.setClock(500)
mover.setStart(now + 500)
run(9)
check(math.pi, {-5, 6, 435})
now = now + 7 -- froze for half a cycle
run(3.5)
near(mover.getState(), (path.lift(lift, 19.5)), 0.1)
assert(log.ghost == false, "a lift becomes solid by itself and stays it, there can be cars on it")

-- the other types, with the lift's model: every node is where the motion says, whichever way the prop stands
local function world(part, turn, at, seconds, where)
	mover, run, check, calls, log = spawn("sumo_lift", part, turn, at)
	mover.setClock(500)
	mover.setStart(now + 500)
	run(seconds)
	where(check)
	assert(log.ghost == (seconds <= 5), "solid after 5 s, whoever is in it")
end
world({type = "slide", heading = 90, position = {3, 4, 435}, travel = 12, wait = 2, move = 5, phase = 0}, 0.7, {x = 3, y = 4, z = 435}, 7.5, function(check) check(math.pi / 2, {3, 16, 435}) end)
world({type = "turntable", startAngle = 0, speedStart = -0.3, speedEnd = -0.3, speedUpTime = 1, position = {3, 4, 435}}, 0, {x = 3, y = 4, z = 435}, 5, function(check) check(-1.5, {3, 4, 435}) end)
local swing = {type = "swing", heading = 30, angle = 20, period = 8, phase = 0, position = {3, 4, 435}}
world(swing, math.rad(30), {x = 3, y = 4, z = 435}, 2, function() near(mover.getState(), math.rad(20), 0.01) end)

-- a punch goes 6 m up at 30 degrees, a snap and a roll tilt
local up = {type = "punch", heading = 90, pitch = 30, travel = 12, windup = 0.2, wait = 1, warn = 1, out = 0.5, hold = 9, back = 3, phase = 0, position = {3, 4, 435}}
world(up, 0.7, {x = 3, y = 4, z = 435}, 5, function(check) check(math.pi / 2, {3, 4 + 12 * math.cos(math.rad(30)), 441}) end)
world({type = "snap", heading = 30, from = 40, to = 0, windup = 5, wait = 1, warn = 1, out = 0.4, hold = 9, back = 3, phase = 0, position = {3, 4, 435}}, 0.3, {x = 3, y = 4, z = 435}, 5,
	function(check) check(math.rad(30), {3, 4, 435}) end)
world({type = "roll", heading = 30, startAngle = 0, speedStart = 2, speedEnd = 2, speedUpTime = 1, position = {3, 4, 435}}, 0.3, {x = 3, y = 4, z = 435}, 5,
	function() near(path.turn(mover.getState(), 10), 0, 0.03) end)

-- the generator and the scripts have to agree about the arm's shape
local generator = io.open("tools/carousel/build_parts.py"):read("*a")
assert(generator:find(string.format("ARM_FROM, ARM_TO, ARM_SWEEP = %.1f, %.1f, %.1f", path.ARM_FROM, path.ARM_TO, path.ARM_SWEEP), 1, true))
print("moverDrive_test: ok")
