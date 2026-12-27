-- The Meme Pack boosts (docs/superpowers/specs/2026-12-27-meme-pack-design.md) and the Superhero Pack powers
-- (docs/superpowers/specs/2026-12-27-superhero-pack-design.md). A car's controller/sumoMemeBoost.lua
-- calls onFired when its boost starts. For our own car this moves it (one velocity change of the whole car, no forces,
-- so nothing breaks), shows a label, plays the sound and sends the boost to the server (Server/Sumo/SumoMemeBoost.lua),
-- which passes it to the other players. A shockwave (honk, or the landing of a slam) shoves the cars around it, and
-- every client only shoves its own cars: in BeamMP each car is moved by its owner. A hero's shockwave can reach only
-- the cars in front of its nose (cone), pull them in instead of pushing them away (pull) and throw them up (lift).
-- Without multiplayer (freeroam) every car is ours. Tests: tests/memeBoost_test.lua
local M = {}

M.LIMITS = {push = 14, hop = 12, slam = 16, shove = 12, radius = 14, pull = 12, lift = 8, cone = 180} -- m/s, m and degrees,
-- whatever a jbeam or a message says
M.MIN_GAP = 0.75 -- s between two meme boosts of one car
M.SHOVE_LIFT = 1.5 -- m/s up for a shoved car, so it slides instead of digging in
M.MASS_REF, M.MASS_FACTOR_MIN, M.MASS_FACTOR_MAX = 1500, 0.45, 1.6 -- kg: heavier cars are shoved less
M.KINDS = {sneeze = true, boing = true, honk = true, slam = true, dash = true, pound = true, coil = true, grapple = true, updraft = true}
-- What everyone sees and hears: a boost, or the two halves of a slam ("hop", "slam") or a ground pound ("leap", "pound")
M.LABELS = {
	sneeze = "ACHOO!", boing = "BOING!", honk = "HONK!", hop = "HUP!", slam = "CHONK!",
	dash = "ZOOM!", leap = "HEAVE!", pound = "KA-THOOM!", coil = "ZZZAP!", grapple = "GOTCHA!", updraft = "WHOOSH!",
}
local SOUNDS = {
	sneeze = "file:>art>sound>meme>sneeze.wav",
	boing = "file:>art>sound>meme>boing.wav",
	honk = "file:>art>sound>meme>honk.wav",
	hop = "file:>art>sound>meme>hup.wav",
	slam = "file:>art>sound>meme>chonk.wav",
	dash = "file:>art>sound>hero>dash.wav",
	leap = "file:>art>sound>hero>leap.wav",
	pound = "file:>art>sound>hero>pound.wav",
	coil = "file:>art>sound>hero>coil.wav",
	grapple = "file:>art>sound>hero>grapple.wav",
	updraft = "file:>art>sound>hero>updraft.wav",
}
local COLORS = {
	sneeze = {0.55, 1, 0.35}, boing = {1, 0.45, 0.85}, honk = {1, 0.85, 0.15}, hop = {0.6, 0.8, 1}, slam = {1, 0.5, 0.15},
	dash = {1, 0.8, 0.1}, leap = {0.75, 0.8, 0.85}, pound = {1, 0.5, 0.1}, coil = {0.2, 0.95, 0.9}, grapple = {0.95, 0.9, 0.5},
	updraft = {0.7, 0.5, 1},
}
-- The two halves of the kinds that go up and come down: the label going up and the label of the landing
local DROPS = {slam = {"hop", "slam"}, pound = {"leap", "pound"}}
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

-- The way a shockwave faces ({x, y}, length 1), or nil when it can't be told (straight up or nonsense)
function M.facing(x, y)
	if not finite(x) or not finite(y) then return nil end
	local flat = math.sqrt(x * x + y * y)
	if flat < 0.1 then return nil end
	return {x = x / flat, y = y / flat}
end

-- The velocity to add to a car at `to` for a shockwave at `from` ({x, y, z}), or nil when it is out of reach.
-- wave (optional): {cone = degrees to each side of dir, dir = {x, y}, pull = m/s towards `from`, lift = m/s up}
function M.shoveVelocity(from, to, shove, radius, mass, wave)
	wave = wave or {}
	radius = math.min(radius or 0, M.LIMITS.radius)
	local pull = finite(wave.pull) and clamp(wave.pull, 0, M.LIMITS.pull) or 0
	local dx, dy, dz = to.x - from.x, to.y - from.y, to.z - from.z
	local strength = pull > 0 and math.min(pull, M.LIMITS.shove) or shove
	local speed = M.shoveSpeed(math.sqrt(dx * dx + dy * dy + dz * dz), strength, radius, mass)
	if speed <= 0 then return nil end
	local flat = math.sqrt(dx * dx + dy * dy)
	local cone = finite(wave.cone) and clamp(wave.cone, 0, M.LIMITS.cone) or 0
	if cone > 0 and cone < 180 then
		local dir = wave.dir and M.facing(wave.dir.x, wave.dir.y)
		if not dir then return nil end
		if flat < 0.1 then
			if pull > 0 then return nil end -- already there
			dx, dy, flat = dir.x, dir.y, 1 -- right on the nose: straight ahead
		end
		local cos = (dx * dir.x + dy * dir.y) / flat
		if cos < math.cos(math.rad(cone)) then return nil end -- beside or behind the nose
	elseif flat < 0.1 then
		if pull > 0 then return nil end
		dx, dy, flat = 1, 0, 1 -- right on top: any way out will do
	end
	local lift = finite(wave.lift) and clamp(wave.lift, 0, M.LIMITS.lift) or 0
	local sign = pull > 0 and -1 or 1
	return sign * dx / flat * speed, sign * dy / flat * speed, math.max(lift, M.SHOVE_LIFT)
end

function M.canFire(vehID, now)
	return not lastFired[vehID] or now - lastFired[vehID] >= M.MIN_GAP
end

local function limited(value, limit)
	value = tonumber(value)
	return finite(value) and clamp(value, 0, limit) or 0
end

-- A message from the server: {k = label key, v = server vehicle id, x, y, z = where, s = shove, r = radius,
-- and for a hero's shockwave p = pull, l = lift, c = cone, dx, dy = the way it faces}
function M.decode(data)
	local ok, event = pcall(jsonDecode, data)
	if not ok or type(event) ~= "table" or not M.LABELS[event.k] then return nil end
	if not finite(event.x) or not finite(event.y) or not finite(event.z) then return nil end
	local decoded = {
		k = event.k, v = type(event.v) == "string" and event.v or nil, x = event.x, y = event.y, z = event.z,
		s = limited(event.s, M.LIMITS.shove), r = limited(event.r, M.LIMITS.radius),
		p = limited(event.p, M.LIMITS.pull), l = limited(event.l, M.LIMITS.lift), c = limited(event.c, M.LIMITS.cone),
	}
	local dir = M.facing(tonumber(event.dx), tonumber(event.dy))
	if dir then decoded.dx, decoded.dy = dir.x, dir.y end
	if decoded.c > 0 and decoded.c < 180 and not dir then decoded.s, decoded.p = 0, 0 end -- a cone that faces nowhere
	return decoded
end

-- The wave part of a decoded message, for shoveVelocity
local function waveOf(event)
	return {pull = event.p, lift = event.l, cone = event.c, dir = event.dx and {x = event.dx, y = event.dy} or nil}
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
	local x, y, z = M.shoveVelocity(shove.from, pos, shove.shove, shove.radius, masses[veh:getID()], shove.wave)
	if x then addVelocity(veh, x, y, z) end
end

local function canBeShoved(veh)
	if not veh:getActive() then return false end -- hidden, or out of the round
	return not tostring(veh:getJBeamFilename()):find("^sumo_") -- moving arena parts (SumoMovers.lua)
end

local function shoveAround(from, shove, radius, boosterID, wave)
	if (shove <= 0 and not (wave and wave.pull and wave.pull > 0)) or radius <= 0 then return end
	for i = 0, be:getObjectCount() - 1 do
		local veh = be:getObject(i)
		local id = veh and veh:getID()
		if id and id ~= boosterID and isOurs(id) and canBeShoved(veh) and veh:getPosition():distance(from) < radius then
			local entry = {from = {x = from.x, y = from.y, z = from.z}, shove = shove, radius = radius, since = clock, wave = wave}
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
local function effect(key, vehID, pos, shove, radius, wave)
	table.insert(labels, {key = key, vehID = vehID, pos = pos, time = 0})
	playSound(vehID, key)
	local pull = wave and wave.pull or 0
	if (shove > 0 or pull > 0) and radius > 0 then
		table.insert(rings, {pos = pos, radius = radius, key = key, time = 0, inwards = pull > 0,
			cone = wave and wave.cone or 0, dir = wave and wave.dir})
		shoveAround(pos, shove, radius, vehID, wave)
	end
end

local function rounded(value) return math.floor(value * 1000 + 0.5) / 1000 end

-- wave (optional): {pull, lift, cone, dir = {x, y}} for a hero's shockwave
local function announce(key, vehID, pos, shove, radius, wave)
	effect(key, vehID, pos, shove or 0, radius or 0, wave)
	if not isMP() or not TriggerServerEvent then return end
	local serverID = MPVehicleGE and MPVehicleGE.getServerVehicleID(vehID)
	local message = {k = key, v = serverID, x = pos.x, y = pos.y, z = pos.z, s = shove or 0, r = radius or 0}
	if wave then
		message.p, message.l, message.c = wave.pull or 0, wave.lift or 0, wave.cone or 0
		if wave.dir then message.dx, message.dy = rounded(wave.dir.x), rounded(wave.dir.y) end
	end
	TriggerServerEvent(NET_EVENT, jsonEncode(message))
end

-- The wave of a fired hero boost, nil when it is a plain shockwave
local function waveFor(veh, boost)
	if boost.pull <= 0 and boost.lift <= 0 and boost.cone <= 0 then return nil end
	local dir = veh:getDirectionVector()
	local facing = M.facing(dir.x, dir.y)
	if boost.reverse and facing then facing = {x = -facing.x, y = -facing.y} end -- in reverse the power goes out the back
	return {pull = boost.pull, lift = boost.lift, cone = boost.cone, dir = facing}
end

local function fired(vehID, data)
	local veh = be:getObjectByID(vehID)
	if not veh or not isOurs(vehID) then return end -- another player's copy: their own client sends it
	local boost = M.clean(jsonDecode(data))
	if not boost or not M.canFire(vehID, clock) then return end
	lastFired[vehID] = clock
	local pos = veh:getPosition()
	if boost.kind == "sneeze" or boost.kind == "dash" then
		local dir = veh:getDirectionVector()
		local flat = math.sqrt(dir.x * dir.x + dir.y * dir.y)
		if flat > 0.1 then
			local push = boost.push * (boost.reverse and -1 or 1) / flat
			addVelocity(veh, dir.x * push, dir.y * push, 0)
		end
		announce(boost.kind, vehID, pos)
	elseif boost.kind == "boing" then
		addVelocity(veh, 0, 0, boost.hop)
		announce("boing", vehID, pos)
	elseif boost.kind == "honk" or boost.kind == "coil" or boost.kind == "grapple" or boost.kind == "updraft" then
		announce(boost.kind, vehID, pos, boost.shove, boost.radius, waveFor(veh, boost))
	elseif DROPS[boost.kind] then
		local up, down = DROPS[boost.kind][1], DROPS[boost.kind][2]
		addVelocity(veh, 0, 0, boost.hop)
		slams[vehID] = {phase = "up", time = 0, slam = boost.slam, shove = boost.shove, radius = boost.radius, label = down,
			wave = waveFor(veh, boost)}
		announce(up, vehID, pos)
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
	effect(event.k, vehID, vec3(event.x, event.y, event.z), event.s, event.r, waveOf(event))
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
				announce(slam.label, vehID, veh:getPosition(), slam.shove, slam.radius, slam.wave)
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
			local grown = math.min(ring.time / RING_TIME, 1)
			local r = ring.radius * (ring.inwards and 1 - grown * 0.9 or grown) -- a pull closes in on the hero
			local col = color(ring.key, 1 - ring.time / (RING_TIME * 2))
			local center, steps = ring.pos + vec3(0, 0, 0.4), 32
			local from, to = 0, 2 * math.pi
			if ring.dir and ring.cone and ring.cone > 0 and ring.cone < 180 then -- only the arc in front of the nose
				local mid, half = math.atan2(ring.dir.y, ring.dir.x), math.rad(ring.cone)
				from, to, steps = mid - half, mid + half, 12
				debugDrawer:drawLine(center, center + vec3(math.cos(from) * r, math.sin(from) * r, 0), col)
				debugDrawer:drawLine(center, center + vec3(math.cos(to) * r, math.sin(to) * r, 0), col)
			end
			for s = 0, steps - 1 do
				local a, b = from + s / steps * (to - from), from + (s + 1) / steps * (to - from)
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
