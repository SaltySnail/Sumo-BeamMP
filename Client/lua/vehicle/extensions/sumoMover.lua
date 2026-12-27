-- Moves an arena part (the sumo_ props in Client/vehicles) along a path that only depends on the shared time, so every
-- player's own copy is in the same place without syncing it. Loaded and told what to do by lua/ge/extensions/SumoMovers.lua.
-- The part hangs on fixed anchors: every physics step the beams get the length that belongs to its position.
-- Tests: tests/moverDrive_test.lua
local M = {}
local path = require("sumoMoverPath")
local socket = require("socket")
local sqrt, cos, sin, min, max, abs = math.sqrt, math.cos, math.sin, math.min, math.max, math.abs

local MAX_CLOCK_SLEW = 0.3 -- s per s, how fast the clock is corrected
local CLOCK_JUMP = 0.5 -- s, a bigger error is corrected at once. The part still moves there at its own pace
local GHOST_SPEED = 2 -- rad/s, an arm without collision on its way to its place
local IN_PLACE = 0.05 -- rad
local ASK_INTERVAL = 0.1 -- s
local LONGEST_GHOST = 5 -- s, for everything but an arm: a car inside it has fallen out by then

local part -- {type, position, ...} from moving.json
local beams, count = {}, 0
local spawnAngle, spawnState, shiftX, shiftY, shiftZ -- how the prop was put in the world, seen from the model
local heading -- of every type that has one, in the world, in radians
local goX, goY, goZ = 0, 0, 0 -- direction of a slide or punch, seen from the model
local state, applied -- see lua/common/sumoMoverPath.lua: an angle in the world, or how far it moved from the part's position
local offset, start, clock -- server time minus ours, server time at which the parts start, server time now
local ghost, askTimer, ghostTime = false, 0, 0
local box -- text for SumoMovers: the size of the moving nodes around the model's origin

local function setGhost(enabled)
	ghost, askTimer, ghostTime = enabled, ASK_INTERVAL, 0
	obj:setGhostEnabled(enabled)
end

local function toSpawn() -- where the nodes are after a spawn or reset
	state, applied = spawnState, nil
	setGhost(true) -- there can be a car in the way, SumoMovers decides when it is free
end

function M.setup(newPart)
	part = newPart
	local nodes, ref = v.data.nodes, v.data.refNodes[0]
	beams, count = {}, 0
	local low, high = {1e9, 1e9, 1e9}, {-1e9, -1e9, -1e9}
	for _, beam in pairs(v.data.beams) do
		if beam.mover then
			local anchor, node = nodes[beam.id1], nodes[beam.id2]
			if not anchor.fixed then anchor, node = node, anchor end
			count = count + 1
			beams[count] = {beam.cid, anchor.pos.x, anchor.pos.y, anchor.pos.z, node.pos.x, node.pos.y, node.pos.z}
			for i = 1, 3 do
				low[i], high[i] = min(low[i], beams[count][4 + i]), max(high[i], beams[count][4 + i])
			end
		end
	end
	box = string.format("{%.2f,%.2f,%.2f},{%.2f,%.2f,%.2f}", low[1], low[2], low[3], high[1], high[2], high[3])
	-- the fixed nodes show how it stands in the world, "back" is on +y of the model
	local origin, r, b = obj:getPosition(), obj:getNodePosition(ref.ref), obj:getNodePosition(ref.back)
	spawnAngle = math.atan2(b.y - r.y, b.x - r.x) - math.pi / 2
	local dx, dy = part.position[1] - origin.x - r.x, part.position[2] - origin.y - r.y
	shiftX = dx * cos(spawnAngle) + dy * sin(spawnAngle)
	shiftY = dy * cos(spawnAngle) - dx * sin(spawnAngle)
	shiftZ = part.position[3] - origin.z - r.z
	heading = math.rad(part.heading or 0)
	spawnState = 0
	if path.TURNS[part.type] then spawnState = spawnAngle
	elseif part.type == "lift" then spawnState = -shiftZ
	elseif path.SHIFTS[part.type] then
		local x, y, z = path.direction(part)
		spawnState = -(dx * x + dy * y + shiftZ * z)
		goX, goY, goZ = x * cos(spawnAngle) + y * sin(spawnAngle), y * cos(spawnAngle) - x * sin(spawnAngle), z
	end
	toSpawn()
	enablePhysicsStepHook()
end

function M.setClock(newOffset) offset = newOffset end
function M.setStart(serverTime) start = serverTime end
function M.setSolid() if ghost then setGhost(false) end end

local function apply()
	if state == applied then return end
	applied = state
	-- turns: around z over angle c, s. swing, snap and roll: around the model's x axis over angle k, l. Then moved by tx, ty, tz
	local c, s, k, l, tx, ty, tz = 1, 0, 1, 0, shiftX, shiftY, shiftZ
	if path.TURNS[part.type] then c, s = cos(state - spawnAngle), sin(state - spawnAngle)
	elseif part.type ~= "lift" then c, s = cos(heading - spawnAngle), sin(heading - spawnAngle) end -- its +x points to the heading
	if path.TILTS[part.type] then k, l = cos(state), sin(state)
	elseif part.type == "lift" then tz = tz + state
	elseif path.SHIFTS[part.type] then
		tx, ty, tz = tx + state * goX, ty + state * goY, tz + state * goZ
	end
	for i = 1, count do
		local b = beams[i]
		local py, pz = b[6] * k - b[7] * l, b[6] * l + b[7] * k
		local x, y, z = b[5] * c - py * s + tx - b[2], b[5] * s + py * c + ty - b[3], pz + tz - b[4]
		obj:setBeamLength(b[1], sqrt(x * x + y * y + z * z))
	end
end

function M.onPhysicsStep(dt)
	if not part then return end
	if clock then clock = clock + dt end
	local target, speed = path.at(part, clock and start and clock - start)
	if part.type == "arm" then
		if not ghost and abs(path.turn(state, target)) > path.QUARTER_TURN then setGhost(true) end
		if ghost then speed = GHOST_SPEED end
	end
	state = path.follow(part, state, target, speed, dt)
	apply()
end

function M.updateGFX(dt)
	if not part then return end
	if offset then
		local now = socket.gettime() + offset
		local err = now - (clock or -1e9)
		if abs(err) > CLOCK_JUMP then clock = now else clock = clock + max(-MAX_CLOCK_SLEW * dt, min(MAX_CLOCK_SLEW * dt, err * dt)) end
	end
	if ghost then
		askTimer, ghostTime = askTimer + dt, ghostTime + dt
		if part.type ~= "arm" then
			if ghostTime > LONGEST_GHOST then setGhost(false)
			elseif askTimer >= ASK_INTERVAL then
				askTimer = 0
				obj:queueGameEngineLua(string.format("if SumoMovers then SumoMovers.wantsSolid(%d, %.4f, %s) end", obj:getID(), state, box))
			end
		elseif askTimer >= ASK_INTERVAL and abs(path.turn(state, (path.at(part, clock and start and clock - start)))) < IN_PLACE then
			askTimer = 0
			obj:queueGameEngineLua(string.format("if SumoMovers then SumoMovers.wantsSolid(%d, %.4f) end", obj:getID(), state))
		end
	end
end

function M.onReset() if part then toSpawn() end end

function M.getState() return state, ghost, clock end -- for tests

return M
