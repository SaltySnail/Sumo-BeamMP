-- Runs in a bot's game (Game Engine Lua) during tools/movertestbed/run-test.ps1. The runner sends this file with the
-- bot's "lua" control command (second-client/autoJoin.lua), then calls the functions of the global moverProbe the same
-- way. Only reads the game, apart from the test cars it parks and the chat lines it sends.
--
--   moverProbe.sample()          what there is now: the arena's parts, every car, the round, see below
--   moverProbe.spawnCars(spots)  parks a car on every spot, hidden from BeamMP like the parts themselves
--   moverProbe.clearCars()       removes them again
--   moverProbe.chat(text)        sends a chat line, e.g. "/sumo start 3"
--   moverProbe.parts             moving.json's parts, set by the runner with jsonDecode
--
-- Reads some locals of SumoMovers.lua and Sumo.lua through debug.getupvalue, so nothing in the mod has to change for
-- the test. Analysed by tools/movertestbed/check.lua.
moverProbe = moverProbe or {}
local P = moverProbe
local path = require("sumoMoverPath")
P.replies = P.replies or {} -- vehicle id -> the part's last answer, see VEHICLE_CODE
P.cars = P.cars or {} -- vehicle id -> the test car's spot
P.hiding = false

local function upvalue(fn, name, depth)
	if type(fn) ~= "function" or not debug or not debug.getupvalue then return nil end
	for i = 1, 250 do
		local n, value = debug.getupvalue(fn, i)
		if not n then break end
		if n == name then return value, true end
	end
	if (depth or 0) > 0 then -- one level further, through the local functions it calls
		for i = 1, 250 do
			local n, value = debug.getupvalue(fn, i)
			if not n then break end
			if type(value) == "function" then
				local found, ok = upvalue(value, name, depth - 1)
				if ok then return found, true end
			end
		end
	end
	return nil
end

local function number(x) return type(x) == "number" and x == x and x or nil end -- no NaN in JSON

-- Answers through queueGameEngineLua: the part's own state and clock (lua/vehicle/extensions/sumoMover.lua) and the
-- middle of its moving nodes, which shows where the physics put it.
local VEHICLE_CODE = [[
if not sumoMover or not sumoMover.getState then return end
local s, g, c = sumoMover.getState()
local p, x, y, z, n = obj:getPosition(), 0, 0, 0, 0
for cid, node in pairs(v.data.nodes) do
	if not node.fixed then
		local q = obj:getNodePosition(node.cid or cid)
		x, y, z, n = x + q.x, y + q.y, z + q.z, n + 1
	end
end
if n == 0 then return end
local function f(a) return type(a) == "number" and a == a and string.format("%.5f", a) or "nil" end
obj:queueGameEngineLua(string.format("if moverProbe then moverProbe.reply(%d, {state = %s, ghost = %s, clock = %s, center = {%.3f, %.3f, %.3f}}) end",
	obj:getID(), f(s), tostring(g == true), f(c), p.x + x / n, p.y + y / n, p.z + z / n))
]]

function P.reply(id, data) P.replies[id] = data end

local function vec(v) return v and {number(v.x), number(v.y), number(v.z)} or nil end

local function mpVehicles() -- what BeamMP knows: id -> {owner, jbeam}
	local list = {}
	local mp = extensions.MPVehicleGE
	if mp and mp.getVehicles then
		for _, v in pairs(mp.getVehicles() or {}) do
			if v.gameVehicleID then table.insert(list, {id = v.gameVehicleID, owner = tostring(v.ownerName or ""), jbeam = v.jbeam and tostring(v.jbeam) or nil, isLocal = v.isLocal == true}) end
		end
	end
	return list
end

local function partIndex(part, parts) -- the number of a SumoMovers part in moving.json
	for i, p in ipairs(parts or {}) do
		local a, b = p.position, part.position
		if p.type == part.type and a and b and math.abs(a[1] - b[1]) < 0.01 and math.abs(a[2] - b[2]) < 0.01 and math.abs(a[3] - b[3]) < 0.01 then return i end
	end
end

-- parts: moving.json's list (default moverProbe.parts), so every part is named by its number in it
function P.sample(parts)
	parts = parts or P.parts
	local movers, sumo = rawget(_G, "SumoMovers") or extensions.SumoMovers, rawget(_G, "Sumo") or extensions.Sumo
	local out = {time = number(os.clock()), parts = {}, cars = {}, mp = mpVehicles()}
	out.serverTime = movers and movers.getServerTime and number(movers.getServerTime())
	out.start = number(movers and upvalue(movers.sumoMoversStart, "start"))
	local spawned = movers and upvalue(movers.isPart, "spawned") or {}
	local own = extensions.MPVehicleGE and extensions.MPVehicleGE.getOwnMap and extensions.MPVehicleGE.getOwnMap() or {}
	out.me = MPConfig and MPConfig.getNickname and MPConfig.getNickname() or nil
	for _, veh in ipairs(getAllVehicles()) do
		local id, model = veh:getID(), veh:getJBeamFilename()
		if model:find("^sumo_") then
			local part = spawned[id]
			local r = P.replies[id]
			table.insert(out.parts, {id = id, model = model, known = part ~= nil, index = part and partIndex(part, parts) or nil,
				state = r and r.state, ghost = r and r.ghost, clock = r and r.clock, center = r and r.center,
				serverID = extensions.MPVehicleGE and extensions.MPVehicleGE.getServerVehicleID and extensions.MPVehicleGE.getServerVehicleID(id) or nil})
			P.replies[id] = nil -- every answer is used once
			veh:queueLuaCommand(VEHICLE_CODE)
		else
			local dir, up = veh:getDirectionVector(), veh:getDirectionVectorUp()
			table.insert(out.cars, {id = id, model = model, pos = vec(veh:getPosition()), dir = vec(dir), up = vec(up),
				spot = P.cars[id] and P.cars[id].name or nil, own = own[id] ~= nil})
		end
	end
	-- Sumo's round as this client sees it: who plays, who is alive (the spectate list) and the arena
	if sumo then
		local state = upvalue(sumo.updateAlivePlayers, "gamestate") or rawget(_G, "gamestate")
		if type(state) == "table" then
			out.gameRunning, out.gameEnding, out.roundTime = state.gameRunning == true, state.gameEnding == true, number(state.time)
			out.players = {}
			for name in pairs(type(state.players) == "table" and state.players or {}) do table.insert(out.players, tostring(name)) end
			table.sort(out.players)
		end
		if sumo.updateAlivePlayers then
			pcall(sumo.updateAlivePlayers)
			local alive = upvalue(sumo.updateAlivePlayers, "alivePlayers")
			if type(alive) == "table" then out.spectate = {} for _, name in ipairs(alive) do table.insert(out.spectate, tostring(name)) end end
		end
		out.arena = upvalue(sumo.getSumoMenuState, "currentArena", 2)
		if type(out.arena) ~= "string" then out.arena = nil end
	end
	return out
end

-- BeamMP announces every new vehicle with an "Os" packet, which is dropped while a test car spawns
local function wrapSend()
	local game = extensions.MPGameNetwork or rawget(_G, "MPGameNetwork")
	if not game or game.moverProbeWrapped then return end
	local send = game.send
	game.send = function(data, ...)
		if moverProbe and moverProbe.hiding and tostring(data):sub(1, 2) == "Os" then return end
		return send(data, ...)
	end
	game.moverProbeWrapped = true
end

-- Where a spot is now: it was measured with the parts at their start, a lift or slide may have moved since
local function spotNow(spot, part, t)
	local x, y, z = spot.position[1], spot.position[2], spot.position[3]
	if not part or not path[part.type] then return x, y, z end
	local from, to = path.at(part, nil), path.at(part, t)
	local d = to - from
	if part.type == "lift" then z = z + d
	elseif part.type == "slide" then
		local h = math.rad(part.heading or 0)
		x, y = x + d * math.cos(h), y + d * math.sin(h)
	elseif path.TURNS[part.type] then
		local cx, cy = part.position[1], part.position[2]
		local c, s = math.cos(d), math.sin(d)
		x, y = cx + (x - cx) * c - (y - cy) * s, cy + (x - cx) * s + (y - cy) * c
	end
	return x, y, z
end

-- spots: {{name, part (number), position, heading, model, config}}, parts: moving.json's list
function P.spawnCars(spots, parts)
	parts = parts or P.parts
	wrapSend()
	local movers = rawget(_G, "SumoMovers") or extensions.SumoMovers
	local now, start = movers and movers.getServerTime and movers.getServerTime(), movers and upvalue(movers.sumoMoversStart, "start")
	local t = now and start and now - start or nil
	local out = {}
	for _, spot in ipairs(spots) do
		local x, y, z = spotNow(spot, parts and parts[spot.part], t)
		local before = {}
		for _, veh in ipairs(getAllVehicles()) do before[veh:getID()] = true end
		local angle = math.rad(90 - (spot.heading or 0)) -- spawned with angle a, the game points a car's front (-y) at 90 degrees - a
		local setGameCamera = commands.setGameCamera
		commands.setGameCamera = function() end
		P.hiding = true
		-- no safe spawn: that looks for a place free of other vehicles, so it would move the car off its part
		local ok, err = pcall(core_vehicles.spawnNewVehicle, spot.model or "etk800", {pos = vec3(x, y, z),
			rot = quat(0, 0, math.sin(angle / 2), math.cos(angle / 2)), cling = false, safeSpawn = false, autoEnterVehicle = false, config = spot.config})
		P.hiding = false
		commands.setGameCamera = setGameCamera
		local id
		for _, veh in ipairs(getAllVehicles()) do
			if not before[veh:getID()] then id = veh:getID() end
		end
		if ok and id then
			local veh = getObjectByID(id)
			veh.playerUsable = false
			veh:queueLuaCommand("if input and input.event then input.event('parkingbrake', 1, 2) end")
			P.cars[id] = spot
			table.insert(out, {name = spot.name, id = id, position = {x, y, z}})
		else
			table.insert(out, {name = spot.name, error = tostring(err or "no vehicle appeared")})
		end
	end
	return out
end

function P.clearCars()
	local count = 0
	for id in pairs(P.cars) do
		local veh = getObjectByID(id)
		if veh then veh:delete() count = count + 1 end
	end
	P.cars = {}
	return count
end

function P.chat(text)
	local ui = rawget(_G, "UI") or extensions.UI
	if not ui or type(ui.chatSend) ~= "function" then return false end
	return (pcall(ui.chatSend, text))
end

return "probe ready"
