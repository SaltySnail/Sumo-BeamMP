-- Tells the server's referee what this client sees of the other players' cars, during a round (setSumoWitness "on").
-- A player who turns collisions off or makes their car bigger on their own end can't be seen by the server, but the other
-- players' clients can see it. The server only counts a report once several different players sent it, and never a
-- report about yourself (Server/Sumo/Sumo.lua sumoWitness, SumoReferee.witness).
--   {"kind": "ghost", "target": name}: my car hit theirs hard, mine bounced off, theirs kept its velocity
--   {"kind": "size", "target": name, "size": [x, y, z]}: the box of their car, in m
local M = {}

local SIZE_INTERVAL = 2 -- s between looks at the other cars' sizes
local GHOST_SPEED = 5 -- m/s, closing speed of a hit that counts
local GHOST_WAIT = 0.5 -- s after the hit before both velocities are compared
local GHOST_UNCHANGED = 1.5 -- m/s, their velocity changed less than this: they didn't feel the hit
local GHOST_JOLT = 2 -- m/s, my velocity changed at least this: I really hit something
local GHOST_COOLDOWN = 3 -- s before the same car can be judged again

local active = false
local sizeTimer = 0
local sizesSent = {} -- owner name -> the size that was sent last
local contacts = {} -- other game vehicle id -> {time, myId, myVel, otherVel, judged}
local reported = {} -- owner name -> true, once per round

local function send(report)
	if TriggerServerEvent then TriggerServerEvent("sumoWitness", jsonEncode(report)) end
end

local function ownerOf(gameVehicleID)
	local vehicle = MPVehicleGE and MPVehicleGE.getVehicleByGameID(gameVehicleID)
	return vehicle and vehicle.ownerName
end

local function isOther(gameVehicleID)
	return MPVehicleGE and not MPVehicleGE.isOwn(gameVehicleID)
end

local function boxOf(veh)
	local ok, extents = pcall(function() return veh:getSpawnWorldOOBB():getHalfExtents() end)
	if ok and extents then return {extents.x * 2, extents.y * 2, extents.z * 2} end
	local okLength, length = pcall(function() return veh:getInitialLength() end)
	local okWidth, width = pcall(function() return veh:getInitialWidth() end)
	local okHeight, height = pcall(function() return veh:getInitialHeight() end)
	if okLength and okWidth and okHeight and length and width and height then return {length, width, height} end
end

local function reportSizes()
	for _, veh in ipairs(getAllVehicles()) do
		local id = veh:getID()
		local name = isOther(id) and veh:getJBeamFilename() ~= "unicycle" and ownerOf(id)
		local box = name and boxOf(veh)
		if box then
			local key = string.format("%.1f %.1f %.1f", box[1], box[2], box[3])
			if sizesSent[name] ~= key then
				sizesSent[name] = key
				send({kind = "size", target = name, size = box})
			end
		end
	end
end

-- A moving arena part shoves cars around, so what it touches says nothing about the cars' own collisions
local function touchesPart(object)
	if SumoMovers and object and type(object.objectCollisions) == "table" then
		for id in pairs(object.objectCollisions) do
			if SumoMovers.isPart(id) then return true end
		end
	end
	return false
end

-- map.objects has every car's velocity and the cars it touches (objectCollisions)
local function checkGhosts(dt)
	local objects = map and map.objects
	if type(objects) ~= "table" or not MPVehicleGE then return end
	for myId in pairs(MPVehicleGE.getOwnMap() or {}) do
		local me = objects[myId]
		if me and me.vel and type(me.objectCollisions) == "table" then
			for otherId in pairs(me.objectCollisions) do
				local other = objects[otherId]
				if other and other.vel and not contacts[otherId] and isOther(otherId) and (me.vel - other.vel):length() >= GHOST_SPEED then
					contacts[otherId] = {time = 0, myId = myId, myVel = vec3(me.vel), otherVel = vec3(other.vel)}
				end
			end
		end
	end
	for otherId, contact in pairs(contacts) do
		contact.time = contact.time + dt
		if touchesPart(objects[contact.myId]) or touchesPart(objects[otherId]) then contact.judged = true end
		if not contact.judged and contact.time >= GHOST_WAIT then
			contact.judged = true
			local me, other = objects[contact.myId], objects[otherId]
			local name = ownerOf(otherId)
			if me and other and name and not reported[name] and (other.vel - contact.otherVel):length() < GHOST_UNCHANGED
				and (me.vel - contact.myVel):length() >= GHOST_JOLT then
				reported[name] = true
				send({kind = "ghost", target = name})
			end
		end
		if contact.time >= GHOST_COOLDOWN then contacts[otherId] = nil end
	end
end

local function setSumoWitness(state)
	active = state == "on"
	sizeTimer, sizesSent, contacts, reported = 0, {}, {}, {}
end

function M.onUpdate(dt)
	if not active then return end
	local ok, err = pcall(checkGhosts, dt)
	if not ok then
		log("E", "SumoWitness", tostring(err))
		active = false -- an API this game version doesn't have: stop instead of erroring every frame
		return
	end
	sizeTimer = sizeTimer + dt
	if sizeTimer >= SIZE_INTERVAL then
		sizeTimer = 0
		pcall(reportSizes)
	end
end

M.setSumoWitness = setSumoWitness
if MPGameNetwork then AddEventHandler("setSumoWitness", setSumoWitness) end

return M
