-- The scene recorder: plays a scene (lua/common/sumoScene.lua) with cars that drive themselves, and records it when asked with
-- the game's own replay system, for pictures and clips of events. One player spawns all the cars. Only for admins, or without a server.
-- Its window is SumoSceneEditor.lua, which car does what every frame comes from lua/common/sumoSceneDriver.lua, and
-- lua/vehicle/extensions/sumoActor.lua holds the pedals in the car. Does nothing until a scene is played or its replay opened.
-- How to use it: docs/scene-recorder.md. Tests: tests/sumoScenes_test.lua
local M = {}

local scenes = require("sumoScene")
local driving = require("sumoSceneDriver")
local hosts = require("sumoSceneHost")

local logTag = "SumoScenes"
local FOLDER, EXAMPLES = "/settings/sumoScenes/", "/sumoScenes/" -- of the user, and those that come with Sumo
local SIDECAR = ".sumoScene.json" -- next to a replay: what the game's recording doesn't know
local ARENA_TIME, ARENA_REST = 20, 1.5 -- s to wait for an arena, and after it is there
local PARTS_REST = 1 -- s after a replay before the moving parts come back: the game still removes what was spawned for it
local OPEN_REST = 0.3 -- s between the end of a recording and opening it
local SPAWN_PAUSE = 0.3 -- s between cars: BeamMP and the game get time for each
local CONFIRM_TIME = 20 -- s for the server to accept the cars
local SETTLE_TIME = 2.5 -- s that the cars get to stand still after they were placed
local CLEARANCE = 0.05 -- m under a car that is placed

local MARK = "sumoScene" -- a field of our cars, so a new version of this file still knows them

local current = nil -- while a scene plays: {scene, host, phase, time, cars = {game vehicle ids}, drivers, ...}
local pool = {} -- game vehicle id -> {look, model}: cars we spawned, to use again in the next take
local spawning, spawnedID = false, nil
local status = {text = "", kind = "info"}
local lastReplay = nil -- file of the last recording
local originalStart = nil -- {arena, start} of the moving parts before we changed their clock
local intact = nil -- {file, parts}: the last recording, as long as its cars and moving parts are still in the world
local hiddenParts = nil -- the moving parts that come back after a replay of an older take
local watching = nil -- while a replay of ours is loaded: its sidecar
local pending = nil -- {file, time, arena, host}: a replay that opens in a moment, or as soon as its arena is there
local sinceCheck = 0

local function say(text, kind)
	status = {text = text, kind = kind or "info"}
	log(kind == "error" and "E" or "I", logTag, text)
	if kind == "error" or kind == "done" then guihooks.trigger("toastrMsg", {type = kind == "error" and "error" or "success", title = "Scene recorder", msg = text}) end
end

local function carsOf(count) return count == 1 and "1 car" or count .. " cars" end

-- Files -------------------------------------------------------------------------------------------

function M.list() -- {name, file, example} of every scene, those of the user first
	local list = {}
	for i, folder in ipairs({FOLDER, EXAMPLES}) do
		local files = FS:findFiles(folder, "*.json", 0, false, false) or {}
		table.sort(files)
		for _, file in ipairs(files) do table.insert(list, {name = file:match("([^/]+)%.json$"), file = file, example = i == 2}) end
	end
	return list
end

function M.load(file) -- the scene, or nil and what is wrong
	local data = jsonReadFile(file)
	if not data then return nil, "Could not read " .. file .. "." end
	return scenes.clean(data)
end

function M.save(scene) -- returns the file, or nil and what is wrong
	local clean, problem = scenes.clean(scene)
	if not clean then return nil, problem end
	local file = FOLDER .. clean.name .. ".json"
	if not jsonWriteFile(file, clean, true) then return nil, "Could not write " .. file .. "." end
	return file
end

function M.exists(name)
	local file = scenes.fileName(name)
	return file ~= nil and FS:fileExists(FOLDER .. file .. ".json")
end

function M.remove(file) -- only scenes of the user
	if file:sub(1, #FOLDER) == FOLDER then FS:removeFile(file) end
end

-- Cars --------------------------------------------------------------------------------------------

local function measure(vehicle) -- half the size of the car, and where its reference node is from the middle of its box
	local box = vehicle.initialCollidableNodePosBB
	local size = box:getExtents()
	if not (size.x > 0.1 and size.x < 100 and size.y > 0.1 and size.y < 100 and size.z > 0.1 and size.z < 100) then
		return vec3(1, 2.3, 0.8), vec3(0, 0, 0)
	end
	return vec3(size.x / 2, size.y / 2, size.z / 2), vec3(vehicle:getInitialNodePosition(vehicle:getRefNodeId())) - vec3(box:getCenter())
end

local function refOffset(ref, forward, up) -- from the middle of the car to its reference node. A car's own y axis points backwards
	return up:cross(forward) * ref.x - forward * ref.y + up * ref.z
end

local function toList(v) return {v.x, v.y, v.z} end
local function toVector(list) return vec3(list[1], list[2], list[3]) end

function M.placeOf(vehicle) -- where a car stands, as in a scene: the middle of its underside, forward, up
	local half, ref = measure(vehicle)
	local forward, up = vec3(vehicle:getDirectionVector()), vec3(vehicle:getDirectionVectorUp())
	local center = vec3(vehicle:getPosition()) - refOffset(ref, forward, up)
	return toList(center - up * half.z), toList(forward), toList(up)
end

local function place(id, car) -- puts a car on its start place, which also repairs it
	local vehicle = getObjectByID(id)
	local half, ref = measure(vehicle)
	local forward, up = toVector(car.forward), toVector(car.up)
	forward = (forward - up * forward:dot(up)):normalized()
	local pos = toVector(car.position) + up * (half.z + CLEARANCE) + refOffset(ref, forward, up)
	local rot = quatFromDir(-forward, up)
	vehicle:setPositionRotation(pos.x, pos.y, pos.z, rot.x, rot.y, rot.z, rot.w)
	vehicle:resetBrokenFlexMesh() -- the only thing that isn't repaired by it
	be.nodeGrabber:clearVehicleFixedNodes(id)
	return half.y
end

local function spawnCar(car) -- the game vehicle id, or nil and why not
	if not FS:directoryExists("/vehicles/" .. car.model) then return nil, "the car '" .. car.model .. "' is not in this game" end
	if type(car.config) == "string" and not FS:fileExists("/" .. car.config) then return nil, "the file " .. car.config .. " is not in this game" end
	local options = {config = scenes.copy(car.config), pos = toVector(car.position) + vec3(0, 0, 1), rot = quatFromDir(-toVector(car.forward), toVector(car.up)),
		cling = false, safeSpawn = false, autoEnterVehicle = false}
	if car.paint then
		local paint = createVehiclePaint({x = car.paint[1], y = car.paint[2], z = car.paint[3], w = 1})
		options.paint = paint
		if type(options.config) == "table" then options.config.paints = {paint, scenes.copy(paint), scenes.copy(paint)} end -- those of the configuration would win
	end
	local setGameCamera = commands.setGameCamera
	commands.setGameCamera = function() end -- BeamMP leaves the free camera for every new vehicle
	spawning, spawnedID = true, nil
	local ok, result = pcall(core_vehicles.spawnNewVehicle, car.model, options)
	spawning = false
	commands.setGameCamera = setGameCamera
	if not ok then return nil, tostring(result) end
	if not spawnedID then return nil, "the game did not spawn it. The server may not allow more cars, or this car" end
	pool[spawnedID] = {look = scenes.look(car)}
	local vehicle = getObjectByID(spawnedID)
	if vehicle then vehicle:setDynDataFieldbyName(MARK, 0, "1") end -- can be refused already
	return spawnedID
end

local function removeCar(id)
	pool[id], intact = nil, nil
	local vehicle = getObjectByID(id)
	if vehicle then vehicle:delete() end
end

local function tell(id, command)
	local vehicle = getObjectByID(id)
	if vehicle then vehicle:queueLuaCommand(command) end
end

-- Replays -----------------------------------------------------------------------------------------

local function replayState() return core_replay and core_replay.getState() or "inactive" end

-- The game spawns what is in a replay and no longer in the world, and removes it after it. To BeamMP those are new cars of
-- this player: it would announce them to the server with an "Os" packet, and everyone would see them
local function hideFromBeamMP()
	if not MPGameNetwork or MPGameNetwork.sumoScenesWrapped then return end
	local send = MPGameNetwork.send
	MPGameNetwork.send = function(data, ...)
		if SumoScenes and SumoScenes.watchedScene() and tostring(data):sub(1, 2) == "Os" then return end
		return send(data, ...)
	end
	MPGameNetwork.sumoScenesWrapped = true
end

local function partsTimeInReplay() -- how long the moving parts had been moving in the recording that plays now
	if not watching or not watching.partsAt then return nil end
	local state = core_replay.state
	return watching.partsAt + (state.framePositionSeconds or state.positionSeconds or 0)
end

local function watch(file) -- a replay was loaded, or none is any more
	local data = file and FS:fileExists(file .. SIDECAR) and jsonReadFile(file .. SIDECAR) or nil
	if not data and not watching then return end
	watching = data
	if data then hideFromBeamMP() end
	local host = hosts.get()
	if not host then return end
	host.setReplayTime(data and data.partsAt and partsTimeInReplay or nil)
	if data then return end
	status = {text = "", kind = "info"}
	if hiddenParts then hiddenParts.rest = PARTS_REST end
end

local function bringPartsBack()
	local host, parts = hosts.get(), hiddenParts
	hiddenParts = nil
	local shown = host and host.parts()
	if shown and shown.parts == parts.decor then host.showParts({parts = parts.parts, start = parts.start}) end -- not when another arena is shown by now
end

-- What is in the world and not in a replay stays visible while it plays: other cars of ours, and the moving parts next to
-- those of the recording. Nothing has to go when it is the take that was just recorded
local function tidyFor(file, host)
	local parts = host and host.parts()
	if intact and intact.file == file and intact.parts == (parts and parts.parts) then return end
	for id in pairs(scenes.copy(pool)) do removeCar(id) end
	if not parts then return end
	if hiddenParts and hiddenParts.decor == parts.parts then -- straight from one old replay to another
		hiddenParts.rest = nil
		return
	end
	hiddenParts = {parts = parts.parts, start = originalStart and originalStart.parts == parts.parts and originalStart.start or parts.start}
	local decor = {} -- not in a recording
	for _, part in ipairs(parts.parts) do if part.decor then table.insert(decor, part) end end
	hiddenParts.decor = decor
	host.showParts({parts = decor, start = parts.start})
	originalStart = nil
end

function M.recordings() -- {file, scene, arena, time} of the replays we made on this level, the newest first
	local list, level = {}, getCurrentLevelIdentifier()
	for _, sidecar in ipairs(FS:findFiles("/replays/", "*" .. SIDECAR, 0, false, false) or {}) do
		local file, data = sidecar:sub(1, -#SIDECAR - 1):gsub("^/+", ""), jsonReadFile(sidecar) -- as the game writes it
		if data and data.level == level and FS:fileExists(file) then table.insert(list, {file = file, scene = data.scene, arena = data.arena, name = file:match("([^/]+)%.rpl$")}) end
	end
	table.sort(list, function(a, b) return a.file > b.file end)
	return list
end

local function open(file, data) -- data: its sidecar, for a replay that isn't of the scene that was just played
	local host = hosts.get()
	tidyFor(file, host)
	if data and host and host.shownArena() == data.arena then host.showGoal(data.arena, data.goal or 0) end -- not in the recording
	local result = core_replay.loadFile(file, true)
	if type(result) == "table" and result.success == false then
		if hiddenParts then hiddenParts.rest = 0 end
		say("The replay did not open: " .. tostring(result.message), "error")
		return
	end
	if data then M.showView(data.view) end
	say("The replay is open. Move the camera anywhere, the timeline is at the bottom of the screen.")
end

function M.openReplay(file)
	if current then M.stop() end
	local data = jsonReadFile(file .. SIDECAR)
	local host = hosts.get()
	if replayState() == "playback" then core_replay.stop() end
	if data and host and (data.arena or "") ~= "" and host.shownArena() ~= data.arena and host.isAdmin() and not host.isRoundActive() then
		host.showArena(data.arena)
		pending = {file = file, data = data, arena = data.arena, time = 0, host = host}
		say("Loading the arena " .. data.arena .. " of the replay...")
		return
	end
	open(file, data)
end

function M.lastReplay() return lastReplay end
function M.watchedScene() return watching and watching.scene end -- of the replay that is open, nil when it isn't one of ours

function M.showView(view) -- puts the free camera there
	if not view then return end
	if not commands.isFreeCamera() then commands.setFreeCamera() end
	local rot = quatFromDir(toVector(view.forward), vec3(0, 0, 1))
	core_camera.setPosRot(0, view.position[1], view.position[2], view.position[3], rot.x, rot.y, rot.z, rot.w)
	core_camera.setFOV(0, view.fov)
end

-- Playing a scene ---------------------------------------------------------------------------------

local PHASES = {}

local function enter(name) current.phase, current.time = name, 0 end

local function stopActors()
	local unlimited = tostring(current.host.unlimitedBoost())
	for _, id in ipairs(current.cars) do tell(id, "if sumoActor then sumoActor.stop(" .. unlimited .. ") end") end
end

local function finish(text, kind) -- the end of a take, whether it worked or not
	local take = current
	stopActors()
	current = nil
	if take.recording and replayState() == "recording" then
		local result = core_replay.stopRecording() -- not with autoplayAfterStopping: that goes on recording until the UI is ready
		if result.success == false then say("The recording did not stop well: " .. tostring(result.message), "error") return end
		if kind == "done" and take.scene.openReplay then pending = {file = take.recording, time = 0} end
	end
	say(text, kind)
end

local function fail(text) finish(text, "error") end

function PHASES.replay() -- the last replay closes first
	if replayState() == "inactive" or not current.record and replayState() == "recording" then enter("arena") -- a recording the player started goes on
	elseif current.time > 5 then fail("Close the replay that is open first.") end
end

function PHASES.arena()
	if hiddenParts then -- onUpdate brings them back first
		hiddenParts.rest = hiddenParts.rest or 0
		return
	end
	local scene, host = current.scene, current.host
	if scene.arena ~= "" and host.shownArena() ~= scene.arena then
		if not current.asked then
			current.asked = true
			host.showArena(scene.arena)
			say("Loading the arena " .. scene.arena .. "...")
		elseif current.time > ARENA_TIME then fail("The arena " .. scene.arena .. " did not load. Does this server have it?") end
		return
	end
	if current.asked and not current.arenaAt then current.arenaAt = current.time end
	if current.arenaAt and current.time - current.arenaAt < ARENA_REST then return end
	if scene.arena ~= "" then
		local arena = host.arenas()[scene.arena] or {}
		local goal = scene.goal > 0 and (arena.goals or {})[scene.goal]
		if scene.goal > 0 and not goal then return fail("The arena " .. scene.arena .. " has no goal " .. scene.goal .. ".") end
		current.goal = goal and {goal.x, goal.y, goal.z} or nil
		host.showGoal(scene.arena, scene.goal)
	elseif scene.goal > 0 then return fail("A scene without an arena has no goal.") end
	enter("spawn")
end

function PHASES.spawn()
	local scene = current.scene
	if not current.free then -- the cars of the last take that can be used again
		current.free = {}
		for id, car in pairs(pool) do
			if not getObjectByID(id) then pool[id] = nil
			else table.insert(current.free, {id = id, look = car.look}) end
		end
		table.sort(current.free, function(a, b) return a.id < b.id end)
		for i, car in ipairs(scene.cars) do
			local look = scenes.look(car)
			for k, free in ipairs(current.free) do
				if free.look == look then
					current.cars[i] = free.id
					table.remove(current.free, k)
					break
				end
			end
		end
		for _, free in ipairs(current.free) do removeCar(free.id) end
		current.nextSpawn = 0
	end
	if current.time < current.nextSpawn then return end
	for i, car in ipairs(scene.cars) do
		if not current.cars[i] then
			say("Spawning car " .. i .. " of " .. #scene.cars .. "...")
			local id, problem = spawnCar(car)
			if not id then return fail("Car " .. i .. " (" .. car.name .. ") did not spawn: " .. problem .. ".") end
			current.cars[i] = id
			current.nextSpawn = current.time + SPAWN_PAUSE
			return
		end
	end
	enter("confirm")
end

local function tooFew(accepted) -- the server removed cars
	return "The server only let " .. accepted .. " of the " .. carsOf(#current.scene.cars) .. " stay. It allows too few cars per player: raise MaxCars in its ServerConfig.toml to at least " ..
		(#current.scene.cars + 1) .. ", or remove your other cars. A server can also refuse a model."
end

function PHASES.confirm()
	local accepted, waiting = 0, 0
	for _, id in pairs(current.cars) do
		if getObjectByID(id) and pool[id] then
			local vehicle = MPVehicleGE and MPVehicleGE.getVehicleByGameID(id)
			if not hosts.isMultiplayer() or vehicle and vehicle.serverVehicleString then accepted = accepted + 1 else waiting = waiting + 1 end
		end
	end
	if accepted == #current.scene.cars then return enter("place") end
	if waiting == 0 then return fail(tooFew(accepted)) end
	if current.time > CONFIRM_TIME then return fail("The server did not answer for " .. carsOf(waiting) .. ". Try again, or check the server's MaxCars.") end
	status = {text = "Waiting for the server to accept the cars...", kind = "info"}
end

local function setPartsClock() -- the moving parts are at the same point of their path in every take
	local host, scene = current.host, current.scene
	local parts, now = host.parts(), host.serverTime()
	if not parts then return end
	if not now then return fail("The clock of the moving parts is not there yet. Try again in a moment.") end
	if not originalStart or originalStart.parts ~= parts.parts then originalStart = {parts = parts.parts, start = parts.start} end
	parts.start = now + SETTLE_TIME + scene.leadIn - scene.partsTime
	host.showParts(parts)
end

local function startCommand() return "sumoActor.start(" .. tostring(current.scene.unlimitedBoost) .. ")" end

function PHASES.place()
	setPartsClock()
	if not current then return end
	if current.scene.startView then M.showView(current.scene.views[1]) end
	for i, id in ipairs(current.cars) do
		current.halves[i] = place(id, current.scene.cars[i])
		tell(id, "extensions.load('sumoActor')")
		tell(id, startCommand())
		current.drivers[i] = driving.new(current.scene.cars[i].steps, current.goal)
	end
	say("Get ready...")
	enter("settle")
end

function PHASES.settle()
	if not current.held and current.time > 0.5 then -- the placing resets the pedals, this comes after it
		current.held = true
		for _, id in ipairs(current.cars) do tell(id, startCommand()) end
	end
	if current.time < SETTLE_TIME then return end
	if not current.record then
		enter("leadIn") -- as long as in a recording, so everything happens at the same moment
		say("Playing, nothing is recorded")
		return
	end
	local result = core_replay.startRecording()
	if not result.success then return fail("The recording did not start: " .. tostring(result.message)) end
	current.recording = result.filename
	local parts, now = current.host.parts(), current.host.serverTime()
	jsonWriteFile(result.filename .. SIDECAR, {
		scene = current.scene.name, arena = current.scene.arena, goal = current.scene.goal, level = getCurrentLevelIdentifier(),
		partsAt = parts and parts.start and now and now - parts.start or nil, leadIn = current.scene.leadIn, view = current.scene.views[1],
	}, true)
	lastReplay = result.filename
	intact = {file = result.filename, parts = parts and parts.parts}
	enter("leadIn")
	say("Recording")
end

function PHASES.leadIn()
	if current.time >= current.scene.leadIn then enter("run") end
end

local function look(index, id) -- where a car is, for the drivers
	local vehicle = getObjectByID(id)
	if not vehicle then return nil end
	local position, forward, velocity = vehicle:getPosition(), vehicle:getDirectionVector(), vehicle:getVelocity()
	return {x = position.x, y = position.y, fx = forward.x, fy = forward.y, vx = velocity.x, vy = velocity.y, half = current.halves[index]}
end

function PHASES.run(dt)
	if current.time >= current.scene.length then
		if not current.record then return finish("Played '" .. current.scene.name .. "'. Nothing was recorded.") end
		return finish("Recorded '" .. current.scene.name .. "'." .. (current.scene.openReplay and " The replay opens now." or ""), "done")
	end
	local seen = {}
	for i, id in ipairs(current.cars) do seen[i] = look(i, id) end
	for i, id in ipairs(current.cars) do
		if seen[i] then
			local out = driving.update(current.drivers[i], dt, current.time, seen, i)
			tell(id, string.format("sumoActor.drive(%.3f,%.3f,%.3f,%d,%s)", out.throttle, out.brake, out.steer, out.park, tostring(out.boost)))
		end
	end
end

-- Why nothing can be played now, or nil
function M.blocked()
	local host = hosts.get()
	if not host then return "This server has no Sumo, or Sumo is still loading." end
	if not host.isAdmin() then return "Only Sumo admins can record scenes on a server." end
	if host.isRoundActive() then return "A round is being played. Scenes can be recorded after it." end
end

function M.play(scene, record) -- plays a new take, and records it with record. Returns whether it started
	if current then M.stop() end
	pending = nil
	local clean, problem = scenes.clean(scene)
	problem = M.blocked() or problem or clean and scenes.problem(clean)
	if not problem and record and replayState() == "recording" then problem = "The game is recording a replay already. Stop that one first." end
	if problem then say(problem, "error") return false end
	if replayState() == "playback" then core_replay.stop() end
	intact = nil
	current = {scene = clean, record = record == true, host = hosts.get(), phase = "replay", time = 0, cars = {}, drivers = {}, halves = {}}
	return true
end

function M.stop() -- ends the take, what is recorded until now stays
	if not current then return end
	finish(current.recording and "Stopped. The recording until now is kept." or "Stopped.")
end

function M.clear() -- removes our cars and gives the moving parts back to the server's clock
	M.stop()
	for id in pairs(scenes.copy(pool)) do removeCar(id) end
	local host = hosts.get()
	if host then host.showGoal("", 0) end
	local parts = host and host.parts()
	if parts and originalStart and originalStart.parts == parts.parts then
		parts.start = originalStart.start
		host.showParts(parts)
	end
	originalStart = nil
end

function M.isPlaying() return current ~= nil end
function M.isRecording() return current ~= nil and current.record end
function M.isOurCar(id) return pool[id] ~= nil end
function M.carCount() return tableSize(pool) end
function M.getStatus() -- {text, kind, progress (0 to 1, nil when unknown), phase}
	local progress, phase = nil, current and current.phase
	if phase == "run" then progress = current.time / current.scene.length end
	return {text = status.text, kind = status.kind, progress = progress, phase = phase}
end
M.host = hosts.get

-- Hooks -------------------------------------------------------------------------------------------

function M.onUpdate(dtReal, dtSim)
	if hiddenParts and hiddenParts.rest then
		hiddenParts.rest = hiddenParts.rest - dtReal
		if hiddenParts.rest <= 0 then bringPartsBack() end
	end
	if pending then
		pending.time = pending.time + dtReal
		if pending.arena and pending.host.shownArena() == pending.arena then pending.rest = (pending.rest or 0) + dtReal end
		if not pending.arena and pending.time > OPEN_REST or (pending.rest or 0) > ARENA_REST or pending.time > ARENA_TIME then
			local file, data = pending.file, pending.data
			pending = nil
			open(file, data)
		end
	end
	if not current then
		if next(pool) == nil then return end
		sinceCheck = sinceCheck + dtReal
		if sinceCheck < 1 then return end
		sinceCheck = 0
		local host = hosts.get()
		if host and host.isRoundActive() then M.clear() end -- they would be in the way of the players
		return
	end
	if current.host.isRoundActive() then
		M.clear()
		say("Stopped: a round starts.", "error")
		return
	end
	-- from the moment the cars are placed everything goes by the time in the game, so slow motion and a slow computer change nothing
	local physical = current.phase == "settle" or current.phase == "leadIn" or current.phase == "run"
	local dt = physical and dtSim or dtReal
	current.time = current.time + dt
	PHASES[current.phase](dt)
end

function M.onVehicleSpawned(id)
	if spawning and not spawnedID then spawnedID = id end
end

function M.onVehicleDestroyed(id)
	if not pool[id] then return end
	pool[id], intact = nil, nil
	if not current then return end
	for _, own in pairs(current.cars) do -- a car that the server refuses shows up in PHASES.confirm
		if own == id and current.phase ~= "spawn" and current.phase ~= "confirm" then return fail("One of the cars was removed.") end
	end
end

function M.onReplayStateChanged(state)
	if type(state) ~= "table" then return end
	local file = state.state == "playback" and state.loadedFile ~= "" and state.loadedFile or nil
	if file == M.watchedFile then return end
	M.watchedFile = file
	watch(file)
end

function M.onClientEndMission()
	current, pool, watching, pending, originalStart, M.watchedFile = nil, {}, nil, nil, nil, nil
	intact, hiddenParts = nil, nil
end

function M.onExtensionUnloaded()
	if current then M.stop() end
	if watching then
		local host = hosts.get()
		if host then host.setReplayTime(nil) end
	end
end

function M.onExtensionLoaded()
	for _, vehicle in ipairs(getAllVehicles()) do -- our cars from before this file was loaded again. They are spawned anew for the next take
		if vehicle:getDynDataFieldbyName(MARK, 0) == "1" then pool[vehicle:getID()] = {look = ""} end
	end
end

return M
