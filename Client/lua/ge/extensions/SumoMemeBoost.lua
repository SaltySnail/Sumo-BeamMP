-- The Meme Pack boosts (docs/superpowers/specs/2026-12-27-meme-pack-design.md). A car's controller/sumoMemeBoost.lua
-- calls onFired when its boost starts. For our own car this moves it (one velocity change of the whole car, no forces,
-- so nothing breaks), shows a label, plays the sound and sends the boost to the server (Server/Sumo/SumoMemeBoost.lua),
-- which passes it to the other players. A shockwave (honk, or the landing of a slam) shoves the cars around it, and
-- every client only shoves its own cars: in BeamMP each car is moved by its owner.
-- Without multiplayer (freeroam) every car is ours. Tests: tests/memeBoost_test.lua
local M = {}

M.LIMITS = {push = 14, hop = 12, slam = 16, shove = 12, radius = 14} -- m/s and m, whatever a jbeam or a message says
M.MIN_GAP = 0.75 -- s between two meme boosts of one car
M.SHOVE_LIFT = 1.5 -- m/s up for a shoved car, so it slides instead of digging in
M.MASS_REF, M.MASS_FACTOR_MIN, M.MASS_FACTOR_MAX = 1500, 0.45, 1.6 -- kg: heavier cars are shoved less
M.KINDS = {sneeze = true, boing = true, honk = true, slam = true}
-- What everyone sees and hears: a boost, or "hop" and "slam" for the two halves of a slam
M.LABELS = {sneeze = "ACHOO!", boing = "BOING!", honk = "HONK!", hop = "HUP!", slam = "CHONK!"}
local SOUNDS = {
	sneeze = "file:>art>sound>meme>sneeze.wav",
	boing = "file:>art>sound>meme>boing.wav",
	honk = "file:>art>sound>meme>honk.wav",
	hop = "file:>art>sound>meme>hup.wav",
	slam = "file:>art>sound>meme>chonk.wav",
}
local COLORS = {
	sneeze = {0.55, 1, 0.35}, boing = {1, 0.45, 0.85}, honk = {1, 0.85, 0.15}, hop = {0.6, 0.8, 1}, slam = {1, 0.5, 0.15},
}
local SOUND_VOLUME = 2
local LABEL_TIME = 1.6 -- s
local RING_TIME = 0.5 -- s for a shockwave ring to reach its radius
local SLAM_TIMEOUT = 3 -- s, a slam that hasn't landed by then (fell off the arena) shoves nothing
local LANDED_SPEED = -1.5 -- m/s, a falling car slower than this has landed
local FALL_WAIT = 0.3 -- s after the slam: a car that still isn't falling by then came down on something right away
local MASS_WAIT = 1 -- s to wait for a car's mass before the shove is dropped
local NET_EVENT = "sumoMemeBoost"

local clock = 0
local lastFired = {} -- [vehID] = clock
local slams = {} -- [vehID] = {phase = "up"/"down", time, slam, shove, radius, downAt, fell}
local masses = {} -- [vehID] = kg
local pending = {} -- [vehID] = list of {from, shove, radius, since}, shoves waiting for the mass
local labels = {} -- {key, vehID, pos, time}
local rings = {} -- {pos, radius, key, time}

local function clamp(value, low, high) return math.min(math.max(value, low), high) end
local function finite(value) return type(value) == "number" and value == value and value > -math.huge and value < math.huge end

-- The settings of a fired boost within the limits, nil when it isn't one
function M.clean(message)
	if type(message) ~= "table" or not M.KINDS[message.kind] then return nil end
	local clean = {kind = message.kind, reverse = message.reverse == true}
	for field, limit in pairs(M.LIMITS) do
		local value = tonumber(message[field])
		clean[field] = finite(value) and clamp(value, 0, limit) or 0
	end
	return clean
end

-- How hard a car of this mass (kg) at this distance (m) is shoved, in m/s
function M.shoveSpeed(distance, shove, radius, mass)
	if not finite(distance) or not finite(shove) or not finite(radius) or radius <= 0 or distance >= radius then return 0 end
	local factor = 1
	if finite(mass) and mass > 0 then factor = clamp(M.MASS_REF / mass, M.MASS_FACTOR_MIN, M.MASS_FACTOR_MAX) end
	return clamp(shove, 0, M.LIMITS.shove) * (1 - math.max(distance, 0) / radius) * factor
end

-- The velocity to add to a car at `to` for a shockwave at `from` ({x, y, z}), or nil when it is out of reach
function M.shoveVelocity(from, to, shove, radius, mass)
	radius = math.min(radius or 0, M.LIMITS.radius)
	local dx, dy, dz = to.x - from.x, to.y - from.y, to.z - from.z
	local speed = M.shoveSpeed(math.sqrt(dx * dx + dy * dy + dz * dz), shove, radius, mass)
	if speed <= 0 then return nil end
	local flat = math.sqrt(dx * dx + dy * dy)
	if flat < 0.1 then dx, dy, flat = 1, 0, 1 end -- right on top: any way out will do
	return dx / flat * speed, dy / flat * speed, M.SHOVE_LIFT
end

function M.canFire(vehID, now)
	return not lastFired[vehID] or now - lastFired[vehID] >= M.MIN_GAP
end

-- A message from the server: {k = label key, v = server vehicle id, x, y, z = where, s = shove, r = radius}
function M.decode(data)
	local ok, event = pcall(jsonDecode, data)
	if not ok or type(event) ~= "table" or not M.LABELS[event.k] then return nil end
	if not finite(event.x) or not finite(event.y) or not finite(event.z) then return nil end
	local shove, radius = tonumber(event.s), tonumber(event.r)
	return {
		k = event.k, v = type(event.v) == "string" and event.v or nil, x = event.x, y = event.y, z = event.z,
		s = finite(shove) and clamp(shove, 0, M.LIMITS.shove) or 0, r = finite(radius) and clamp(radius, 0, M.LIMITS.radius) or 0,
	}
end

local function isMP() return MPCoreNetwork ~= nil and MPCoreNetwork.isMPSession() end
local function isOurs(vehID) return not isMP() or (MPVehicleGE ~= nil and MPVehicleGE.isOwn(vehID)) end

local function addVelocity(veh, x, y, z)
	veh:applyClusterVelocityScaleAdd(veh:getRefNodeId(), 1, x, y, z)
end

local function requestMass(veh)
	veh:queueLuaCommand(string.format(
		'obj:queueGameEngineLua("if SumoMemeBoost then SumoMemeBoost.onMass(%d, " .. string.format("%%.1f", obj:calcBeamStats().total_weight) .. ") end")',
		veh:getID()))
end

local function applyShove(veh, shove)
	local pos = veh:getPosition()
	local x, y, z = M.shoveVelocity(shove.from, pos, shove.shove, shove.radius, masses[veh:getID()])
	if x then addVelocity(veh, x, y, z) end
end

local function canBeShoved(veh)
	if not veh:getActive() then return false end -- hidden, or out of the round
	return not tostring(veh:getJBeamFilename()):find("^sumo_") -- moving arena parts (SumoMovers.lua)
end

local function shoveAround(from, shove, radius, boosterID)
	if shove <= 0 or radius <= 0 then return end
	for i = 0, be:getObjectCount() - 1 do
		local veh = be:getObject(i)
		local id = veh and veh:getID()
		if id and id ~= boosterID and isOurs(id) and canBeShoved(veh) and veh:getPosition():distance(from) < radius then
			local entry = {from = {x = from.x, y = from.y, z = from.z}, shove = shove, radius = radius, since = clock}
			if masses[id] then
				applyShove(veh, entry)
			else
				pending[id] = pending[id] or {}
				table.insert(pending[id], entry)
				requestMass(veh)
			end
		end
	end
end

local function playSound(vehID, key)
	local veh = vehID and be:getObjectByID(vehID)
	if not veh or not SOUNDS[key] then return end
	veh:queueLuaCommand(string.format(
		"if sounds and v.data.refNodes and v.data.refNodes[0] then sounds.playSoundOnceFollowNode(%q, v.data.refNodes[0].ref, %g) end",
		SOUNDS[key], SOUND_VOLUME))
end

-- What every client does for a boost: the label, the sound and the shockwave
local function effect(key, vehID, pos, shove, radius)
	table.insert(labels, {key = key, vehID = vehID, pos = pos, time = 0})
	playSound(vehID, key)
	if shove > 0 and radius > 0 then
		table.insert(rings, {pos = pos, radius = radius, key = key, time = 0})
		shoveAround(pos, shove, radius, vehID)
	end
end

local function announce(key, vehID, pos, shove, radius)
	effect(key, vehID, pos, shove or 0, radius or 0)
	if not isMP() or not TriggerServerEvent then return end
	local serverID = MPVehicleGE and MPVehicleGE.getServerVehicleID(vehID)
	TriggerServerEvent(NET_EVENT, jsonEncode({k = key, v = serverID, x = pos.x, y = pos.y, z = pos.z, s = shove or 0, r = radius or 0}))
end

local function fired(vehID, data)
	local veh = be:getObjectByID(vehID)
	if not veh or not isOurs(vehID) then return end -- another player's copy: their own client sends it
	local boost = M.clean(jsonDecode(data))
	if not boost or not M.canFire(vehID, clock) then return end
	lastFired[vehID] = clock
	local pos = veh:getPosition()
	if boost.kind == "sneeze" then
		local dir = veh:getDirectionVector()
		local flat = math.sqrt(dir.x * dir.x + dir.y * dir.y)
		if flat > 0.1 then
			local push = boost.push * (boost.reverse and -1 or 1) / flat
			addVelocity(veh, dir.x * push, dir.y * push, 0)
		end
		announce("sneeze", vehID, pos)
	elseif boost.kind == "boing" then
		addVelocity(veh, 0, 0, boost.hop)
		announce("boing", vehID, pos)
	elseif boost.kind == "honk" then
		announce("honk", vehID, pos, boost.shove, boost.radius)
	elseif boost.kind == "slam" then
		addVelocity(veh, 0, 0, boost.hop)
		slams[vehID] = {phase = "up", time = 0, slam = boost.slam, shove = boost.shove, radius = boost.radius}
		announce("hop", vehID, pos)
	end
end

function M.onFired(vehID, data)
	local ok, err = pcall(fired, vehID, data)
	if not ok then log("E", "SumoMemeBoost", "onFired: " .. tostring(err)) end
end

function M.onMass(vehID, mass)
	mass = tonumber(mass)
	if not finite(mass) or mass <= 0 then return end
	masses[vehID] = mass
	local veh = be:getObjectByID(vehID)
	for _, shove in ipairs(veh and pending[vehID] or {}) do applyShove(veh, shove) end
	pending[vehID] = nil
end

local function received(data)
	local event = M.decode(data)
	if not event then return end
	local vehID = event.v and MPVehicleGE and MPVehicleGE.getGameVehicleID(event.v)
	if vehID == -1 then vehID = nil end
	effect(event.k, vehID, vec3(event.x, event.y, event.z), event.s, event.r)
end

local function updateSlams(dt)
	for vehID, slam in pairs(slams) do
		local veh = be:getObjectByID(vehID)
		slam.time = slam.time + dt
		if not veh or slam.time > SLAM_TIMEOUT then
			slams[vehID] = nil
		else
			local vz = veh:getVelocity().z
			if slam.phase == "up" and vz < 0 and slam.time > 0.1 then
				addVelocity(veh, 0, 0, -slam.slam)
				slam.phase, slam.downAt = "down", slam.time
			elseif slam.phase == "down" and vz <= LANDED_SPEED then
				slam.fell = true -- the speed can lag a frame behind the slam, that isn't a landing yet
			elseif slam.phase == "down" and (slam.fell or slam.time - slam.downAt > FALL_WAIT) then
				slams[vehID] = nil
				announce("slam", vehID, veh:getPosition(), slam.shove, slam.radius)
			end
		end
	end
end

local function color(key, alpha)
	local c = COLORS[key] or {1, 1, 1}
	return ColorF(c[1], c[2], c[3], alpha)
end

local function draw(dt)
	for i = #labels, 1, -1 do
		local label = labels[i]
		label.time = label.time + dt
		local veh = label.vehID and be:getObjectByID(label.vehID)
		if veh then label.pos = veh:getPosition() end
		if label.time > LABEL_TIME then
			table.remove(labels, i)
		else
			local alpha = 1 - math.max(label.time - LABEL_TIME * 0.6, 0) / (LABEL_TIME * 0.4)
			debugDrawer:drawTextAdvanced(label.pos + vec3(0, 0, 2.5 + label.time), String(M.LABELS[label.key]), color(label.key, alpha),
				true, false, ColorI(0, 0, 0, math.floor(160 * alpha)))
		end
	end
	for i = #rings, 1, -1 do
		local ring = rings[i]
		ring.time = ring.time + dt
		if ring.time > RING_TIME * 2 then
			table.remove(rings, i)
		else
			local r = ring.radius * math.min(ring.time / RING_TIME, 1)
			local col = color(ring.key, 1 - ring.time / (RING_TIME * 2))
			local center, steps = ring.pos + vec3(0, 0, 0.4), 32
			for s = 0, steps - 1 do
				local a, b = s / steps * 2 * math.pi, (s + 1) / steps * 2 * math.pi
				debugDrawer:drawLine(center + vec3(math.cos(a) * r, math.sin(a) * r, 0), center + vec3(math.cos(b) * r, math.sin(b) * r, 0), col)
			end
		end
	end
end

local function update(dt)
	clock = clock + dt
	updateSlams(dt)
	for vehID, list in pairs(pending) do
		for i = #list, 1, -1 do
			if clock - list[i].since > MASS_WAIT then table.remove(list, i) end
		end
		if not list[1] then pending[vehID] = nil end
	end
	draw(dt)
end

function M.onUpdate(dtReal)
	local ok, err = pcall(update, dtReal)
	if not ok then
		log("E", "SumoMemeBoost", "onUpdate: " .. tostring(err))
		slams, labels, rings, pending = {}, {}, {}, {}
	end
end

function M.onVehicleSpawned(vehID) masses[vehID] = nil end -- also a new config of the same car

function M.onVehicleDestroyed(vehID)
	lastFired[vehID], slams[vehID], masses[vehID], pending[vehID] = nil, nil, nil, nil
end

function M.onReceived(data) -- for the network handler and tests
	local ok, err = pcall(received, data)
	if not ok then log("E", "SumoMemeBoost", "received: " .. tostring(err)) end
end

if AddEventHandler then AddEventHandler(NET_EVENT, M.onReceived) end

return M
