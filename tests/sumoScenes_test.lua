-- Tests for Client/lua/ge/extensions/SumoScenes.lua (and the example scenes, sumoSceneHost.lua and sumoActor.lua) with a
-- game and a server that are played by this file. Run from the repository root:
--   nvim -l tests/sumoScenes_test.lua
package.path = "Client/lua/common/?.lua;" .. package.path
local scenes, hosts = require("sumoScene"), require("sumoSceneHost")

local V = {}
V.__index = V
function vec3(x, y, z) if type(x) == "table" then return vec3(x.x, x.y, x.z) end return setmetatable({x = x, y = y, z = z}, V) end
V.__add = function(a, b) return vec3(a.x + b.x, a.y + b.y, a.z + b.z) end
V.__sub = function(a, b) return vec3(a.x - b.x, a.y - b.y, a.z - b.z) end
V.__unm = function(a) return vec3(-a.x, -a.y, -a.z) end
V.__mul = function(a, k) return vec3(a.x * k, a.y * k, a.z * k) end
function V:length() return math.sqrt(self.x ^ 2 + self.y ^ 2 + self.z ^ 2) end
function V:normalized() return self * (1 / self:length()) end
function V:dot(b) return self.x * b.x + self.y * b.y + self.z * b.z end
function V:cross(b) return vec3(self.y * b.z - self.z * b.y, self.z * b.x - self.x * b.z, self.x * b.y - self.y * b.x) end

-- the game
local toasts, files, vehicles, nextID, resets = {}, {}, {}, 100, 0
log = function() end
guihooks = {trigger = function(_, data) table.insert(toasts, data.msg) end}
tableSize = function(t) local n = 0 for _ in pairs(t) do n = n + 1 end return n end
FS = {
	findFiles = function(_, folder, pattern) local list = {} for file in pairs(files) do if file:sub(1, #folder) == folder and file:sub(-#pattern + 1) == pattern:sub(2) then table.insert(list, file) end end return list end,
	fileExists = function(_, file) return files[file] ~= nil or files["/" .. file] ~= nil end, directoryExists = function(_, folder) return not folder:find("unknown") end,
	removeFile = function(_, file) files[file] = nil end,
}
jsonReadFile = function(file) return scenes.copy(files[file] or files["/" .. file]) end
jsonWriteFile = function(file, data) files[file:sub(1, 1) == "/" and file or "/" .. file] = scenes.copy(data) return true end
getCurrentLevelIdentifier = function() return "sumo_dojo" end
quatFromDir = function(forward) return {x = forward.x, y = forward.y, z = forward.z, w = 0} end
createVehiclePaint = function(color) return {baseColor = color} end
be = {nodeGrabber = {clearVehicleFixedNodes = function() end}}
local free, cameraAt, cameraFov = false, nil, nil
commands = {setGameCamera = function() end, isFreeCamera = function() return free end, setFreeCamera = function() free = true end}
core_camera = {setPosRot = function(_, x, y, z) cameraAt = {x, y, z} end, setFOV = function(_, fov) cameraFov = fov end}
getObjectByID = function(id) return vehicles[id] end
getAllVehicles = function() local list = {} for _, v in pairs(vehicles) do table.insert(list, v) end return list end
local allowed, spawnOptions = 99, nil -- how many cars the server lets stay
core_vehicles = {spawnNewVehicle = function(model, options)
	nextID, spawnOptions = nextID + 1, options
	local id = nextID
	local v = {id = id, model = model, commands = {}, pos = options.pos, fields = {}}
	function v:getID() return id end
	function v:getPosition() return self.pos end
	function v:getVelocity() return vec3(0, 0, 0) end
	function v:getDirectionVector() return vec3(0, 1, 0) end
	function v:getDirectionVectorUp() return vec3(0, 0, 1) end
	function v:getRefNodeId() return 0 end
	function v:getInitialNodePosition() return vec3(0, -0.5, 0.4) end
	v.initialCollidableNodePosBB = {getExtents = function() return vec3(2, 4, 1.4) end, getCenter = function() return vec3(0, 0, 0.7) end}
	function v:setPositionRotation(x, y, z) self.pos = vec3(x, y, z) resets = resets + 1 end
	function v:resetBrokenFlexMesh() end
	function v:queueLuaCommand(command) table.insert(self.commands, command) end
	function v:setDynDataFieldbyName(name, _, value) self.fields[name] = value end
	function v:getDynDataFieldbyName(name) return self.fields[name] end
	function v:delete() vehicles[id] = nil SumoScenes.onVehicleDestroyed(id) end
	vehicles[id] = v
	SumoScenes.onVehicleSpawned(id)
	return v
end}
local recordings = 0
core_replay = {state = {state = "inactive"}}
local function replay(state, file, position)
	core_replay.state = {state = state, loadedFile = file or "", framePositionSeconds = position or 0}
	SumoScenes.onReplayStateChanged(core_replay.state)
end
core_replay.getState = function() return core_replay.state.state end
core_replay.startRecording = function() recordings = recordings + 1 replay("recording", "replays/" .. recordings .. ".rpl") files["/replays/" .. recordings .. ".rpl"] = {} return {success = true, filename = "replays/" .. recordings .. ".rpl"} end
core_replay.stopRecording = function() replay("inactive") return {success = true} end
core_replay.loadFile = function(file) replay("playback", file) return {success = true} end
core_replay.stop = function() replay("inactive") end

-- a server with the standalone Sumo
local clock, admin, round, shown, parts, asked, goal = 1000, true, false, nil, nil, {}, nil
local sentPackets = {}
MPCoreNetwork = {isMPSession = function() return true end}
MPGameNetwork = {send = function(data) table.insert(sentPackets, data) end}
MPVehicleGE = {getVehicleByGameID = function(id) return vehicles[id] and {serverVehicleString = "0-" .. id} end}
Sumo = {
	getSumoPictureContext = function() return {admin = admin, roundActive = round, obstaclesArena = shown, arenaData = {Yard = {name = "Yard", goals = {{x = 0, y = 50, z = 1}}}}} end,
	sumoAdminCommand = function(command)
		table.insert(asked, command)
		shown, parts = command:match("show arena (.+)"), {parts = {{type = "arm", model = "sumo_x"}, {type = "arm", decor = true}}, start = 900}
	end,
	removeSumoPrefabs = function() goal = nil end, setSumoCurrentArena = function() end, spawnSumoGoal = function(file) goal = file end,
}
local replayTime
SumoMovers = {getShown = function() return parts end, getServerTime = function() return clock end, show = function(data) parts = data end, isPart = function() return false end, setReplayTime = function(f) replayTime = f end}

SumoScenes = dofile("Client/lua/ge/extensions/SumoScenes.lua")
SumoScenes.onExtensionLoaded()

local function run(seconds, stopWhen)
	for _ = 1, seconds * 20 do
		clock = clock + 0.05
		SumoScenes.onUpdate(0.05, 0.05)
		if stopWhen and stopWhen() then return true end
	end
	return stopWhen == nil
end
local function phase(name) return function() return SumoScenes.getStatus().phase == name end end
local function idle() return not SumoScenes.isPlaying() end
local function car(y, steps) return {model = "covet", position = {0, y, 10}, forward = {0, 1, 0}, steps = steps or {{["do"] = "goal", speed = 50, boost = "start"}}} end
local scene = {name = "Test", views = {{position = {5, 6, 7}, forward = {1, 0, 0}, fov = 40}}, arena = "Yard", goal = 1, length = 3, leadIn = 1, partsTime = 2, cars = {car(0), car(10), car(20)}}

-- only for admins, not in a round, not without cars
admin = false
assert(not SumoScenes.play(scene) and toasts[#toasts]:find("Only Sumo admins"))
admin, round = true, true
assert(not SumoScenes.play(scene) and toasts[#toasts]:find("round"))
round = false
assert(not SumoScenes.play({name = "Empty"}) and toasts[#toasts]:find("Add a car"))
assert(tableSize(vehicles) == 0 and #asked == 0, "nothing was done")

-- a whole take: arena, goal, cars, moving parts at the same moment, recording, replay
assert(SumoScenes.play(scene, true))
assert(run(20, phase("settle")), "gets ready")
assert(asked[1] == "show arena Yard" and goal == "art/goal1.prefab.json" and tableSize(vehicles) == 3)
assert(free and cameraAt[1] == 5 and cameraFov == 40, "the camera is at its first view")
assert(spawnOptions.autoEnterVehicle == false and spawnOptions.cling == false)
assert(math.abs(parts.start + 2 - (clock + 2.5 + 1)) < 0.11, "2 s of moving when the cars start")
local first = vehicles[101]
assert(math.abs(first.pos.z - (10 + 0.7 + 0.05 - 0.3)) < 1e-6 and math.abs(first.pos.y - 0.5) < 1e-6, "its underside is on the place")
assert(core_replay.getState() == "inactive")
assert(run(5, phase("leadIn")) and core_replay.getState() == "recording", "records by itself")
assert(run(3, phase("run")))
run(0.2)
assert(first.commands[#first.commands]:find("^sumoActor.drive%(1.000,0.000,.*true%)$"), "full throttle and boost: " .. first.commands[#first.commands])
assert(SumoScenes.getStatus().progress > 0)
assert(run(4, idle) and core_replay.getState() == "inactive", "stops by itself")
assert(first.commands[#first.commands]:find("sumoActor.stop(false)", 1, true))
assert(files["/replays/1.rpl.sumoScene.json"].scene == "Test" and math.abs(files["/replays/1.rpl.sumoScene.json"].partsAt - 1) < 0.1)
run(1)
assert(core_replay.getState() == "playback" and tableSize(vehicles) == 3, "the replay opens, its cars are still there")

-- in the replay the scenery follows the timeline, and nothing it spawns goes to the server
replay("playback", "replays/1.rpl", 1.5)
assert(math.abs(replayTime() - 2.5) < 0.1)
MPGameNetwork.send("Os:0:{}") MPGameNetwork.send("Zp:1")
assert(#sentPackets == 1 and sentPackets[1] == "Zp:1")
replay("inactive")
assert(replayTime == nil)
MPGameNetwork.send("Os:0:{}")
assert(#sentPackets == 2, "after it everything is as before")

-- playing without recording: the same take at the same moments, but no replay and no file, however it ends
local filesBefore, recordingsBefore, toastsBefore = tableSize(files), recordings, #toasts
assert(SumoScenes.play(scene) and not SumoScenes.isRecording())
assert(run(20, phase("settle")) and math.abs(parts.start + 2 - (clock + 2.5 + 1)) < 0.11, "the moving parts are the same as in a recording")
assert(run(5, phase("leadIn")) and core_replay.getState() == "inactive" and run(3, phase("run")))
run(0.2)
assert(first.commands[#first.commands]:find("^sumoActor.drive"))
assert(run(4, idle) and SumoScenes.getStatus().text:find("Nothing was recorded") and #toasts == toastsBefore)
run(1)
assert(core_replay.getState() == "inactive", "no replay opens")
assert(SumoScenes.play(scene) and run(20, phase("run")))
SumoScenes.stop()
assert(SumoScenes.getStatus().text == "Stopped." and tableSize(files) == filesBefore and recordings == recordingsBefore)
core_replay.startRecording() -- by the player, in the game's own menu
assert(not SumoScenes.play(scene, true) and toasts[#toasts]:find("recording a replay already"))
assert(SumoScenes.play(scene) and run(20, phase("run")) and run(4, idle) and core_replay.getState() == "recording", "and that one goes on")
core_replay.stopRecording()
files["/replays/" .. recordings .. ".rpl"] = nil
recordings = recordings - 1

-- the next take uses the same cars. Another look is another car, and one that is not in the scene goes
local before = nextID
assert(SumoScenes.play(scene, true) and run(20, phase("run")))
assert(nextID == before and #asked == 1, "same cars, same arena")
local red = scenes.copy(scene)
table.remove(red.cars)
red.cars[1].paint, red.cars[1].config = {1, 0, 0}, {parts = {}, paints = {1}}
assert(SumoScenes.play(red, true) and run(20, phase("run")))
assert(nextID == before + 1 and tableSize(vehicles) == 2)
assert(spawnOptions.config.paints[1].baseColor.x == 1 and red.cars[1].config.paints[1] == 1, "its own colour, the scene stays as it is")
SumoScenes.stop()
assert(core_replay.getState() == "inactive" and SumoScenes.getStatus().text:find("kept"))

-- an older replay: other cars go, the moving parts of now as well, and those come back after it
SumoScenes.openReplay("replays/1.rpl")
run(0.5)
assert(core_replay.getState() == "playback" and tableSize(vehicles) == 0 and #parts.parts == 1 and parts.parts[1].decor)
core_replay.stop()
assert(#parts.parts == 1, "not at once, the game would remove them")
run(1.5)
assert(#parts.parts == 2 and parts.start == 900, "with the time of the server")
assert(#SumoScenes.recordings() == 3 and SumoScenes.recordings()[1].file == "replays/3.rpl")

-- the server removes the second car and the ones after it
local spawn = core_vehicles.spawnNewVehicle
core_vehicles.spawnNewVehicle = function(...)
	local v = spawn(...)
	if tableSize(vehicles) > 1 then v:delete() end
	return v
end
assert(SumoScenes.play(scene, true) and run(30, idle))
assert(toasts[#toasts]:find("only let 1 of the 3 cars stay") and toasts[#toasts]:find("MaxCars") and toasts[#toasts]:find("at least 4"), toasts[#toasts])
core_vehicles.spawnNewVehicle = function() return false end
SumoScenes.clear()
assert(SumoScenes.play(scene, true) and run(30, idle) and toasts[#toasts]:find("did not spawn"))
core_vehicles.spawnNewVehicle = spawn
MPVehicleGE.getVehicleByGameID = function() return {} end -- no answer
assert(SumoScenes.play(scene, true) and run(40, idle) and toasts[#toasts]:find("did not answer"))
MPVehicleGE.getVehicleByGameID = function(id) return {serverVehicleString = "0-" .. id} end
local unknown = scenes.copy(scene)
unknown.cars[1].model = "unknown"
assert(SumoScenes.play(unknown) and run(20, idle) and toasts[#toasts]:find("not in this game"))
unknown = scenes.copy(scene)
unknown.goal = 5
assert(SumoScenes.play(unknown) and run(20, idle) and toasts[#toasts]:find("no goal 5"))

-- a car that goes during a take, and a round that starts
assert(SumoScenes.play(scene, true) and run(20, phase("run")))
getAllVehicles()[1]:delete()
assert(not SumoScenes.isPlaying() and core_replay.getState() == "inactive" and toasts[#toasts]:find("removed"))
assert(SumoScenes.play(scene, true) and run(20, phase("run")))
round = true
run(0.1)
assert(not SumoScenes.isPlaying() and tableSize(vehicles) == 0, "out of the way of the players")
round = false

-- a new version of the file knows the cars of the old one
assert(SumoScenes.play(scene, true) and run(20, phase("run")))
SumoScenes.onExtensionUnloaded()
SumoScenes = dofile("Client/lua/ge/extensions/SumoScenes.lua")
SumoScenes.onExtensionLoaded()
assert(SumoScenes.carCount() == 3)
SumoScenes.clear()
assert(tableSize(vehicles) == 0)

-- saving and loading
local file = assert(SumoScenes.save(scene))
assert(file == "/settings/sumoScenes/Test.json" and SumoScenes.exists(" Test") and #SumoScenes.load(file).cars == 3)
files["/sumoScenes/Example.json"] = {}
assert(#SumoScenes.list() == 2 and SumoScenes.list()[2].example)
SumoScenes.remove("/sumoScenes/Example.json")
assert(files["/sumoScenes/Example.json"], "examples stay")
SumoScenes.remove(file)
assert(not SumoScenes.exists("Test") and select(2, SumoScenes.save({name = "/"})):find("no name"))

-- the examples are right, on arenas and goals that exist
local function read(path) local f = assert(io.open(path, "rb"), path) local text = f:read("*a") f:close() return vim.json.decode(text) end
local arenas, examples = read("Server/Sumo/Data/arenas.json"), vim.fn.glob("Client/sumoScenes/*.json", true, true)
assert(#examples >= 9)
for _, path in ipairs(examples) do
	local example = assert(scenes.clean(read(path)))
	assert(scenes.problem(example) == nil and #example.cars >= 6 and example.about ~= "" and #example.views > 0 and example.unlimitedBoost, path)
	assert(path:gsub("\\", "/"):match("([^/]+)%.json$") == example.name and arenas[example.arena] and (example.goal == 0 or arenas[example.arena].goals[example.goal]), path)
end

-- Sumo as a mode of the game mode controller, and no server at all
local sent, vars, moving, playing = {}, {}, {parts = {1}, start = 5}, false
local movers = setmetatable({shown = moving, start = 5}, {__index = {time = function(self) return self.start == 0 and 12 or 7 end, crush = function() return "crushed" end, show = function(self, data) self.shown = data end, isPart = function(_, id) return id == 3 end}})
local rules = {showZone = function(self, data) self.zone = data end, hideZone = function(self) self.zone = nil end}
gmsession = {sessions = {{currentGameOBJ = {vars = vars, isPlaying = function() return playing end, sendEvent = function(_, ...) table.insert(sent, table.concat({...}, " ")) end, modules = {
	["sumo/admin"] = {isAdmin = true, arenaList = {{name = "Grid", title = "Concrete Grid", goals = 9}, {name = "Yard", title = "Yard", goals = 1}}}, movers = movers,
	arenas = {arena = {name = "Yard", data = {name = "Yard", goals = {{x = 1, y = 2, z = 3, rz = 0.5}}}}}, ["sumo/rules"] = rules}}}}}
local host = hosts.get()
assert(host.name == "Sumo game mode" and host.isAdmin() and not host.isRoundActive() and host.shownArena() == "Yard")
assert(host.arenas().Grid.goalCount == 9 and host.arenas().Yard.goals[1].x == 1)
host.showArena("Grid")
assert(sent[1] == "adminCommand show arena Grid")
host.showGoal("Yard", 1)
assert(rules.zone.x == 1 and rules.zone.rz == 0.5 and rules.zone.index == 1 and rules.zone.scale == 1, "the safezone of a round")
host.showGoal("Yard", 0)
assert(rules.zone == nil)
host.showGoal("Yard", 1)
rules.zone = {x = 9}
host.showGoal("Yard", 0)
assert(rules.zone.x == 9, "that of the server stays")
assert(not host.unlimitedBoost())
vars.unlimitedBoost = true
assert(host.unlimitedBoost())
assert(host.serverTime() == 12 and host.parts().parts == moving.parts and host.isPart(3))
host.setReplayTime(function() return 42 end)
assert(movers:time() == 42 and movers:crush() == nil)
host.setReplayTime(nil)
assert(movers:time() == 7 and movers:crush() == "crushed")
playing = true
assert(host.isRoundActive())
gmsession = nil
Sumo = nil
assert(hosts.get() == nil, "a server without Sumo")
MPCoreNetwork = nil
assert(hosts.get().name == "single player" and hosts.get().isAdmin())

-- the pedals in the car
local inputs, allowedSources, boosts, full, vehicleAI = {}, {}, {}, {}, nil
FILTER_DIRECT = 2
input = {event = function(name, value, filter, _, _, _, source) assert(filter == 2 and source == "sumoScene") inputs[name] = value end, setAllowedInputSource = function(name, source) allowedSources[name] = source end}
electrics = {setIgnitionLevel = function() end}
ai = {setMode = function(mode) vehicleAI = mode end}
local boost = {abInputDown = function() table.insert(boosts, "down") end, abInputUp = function() table.insert(boosts, "up") end, setUnlimitedBoost = function(on) table.insert(full, on) end}
controller = {getController = function(name) return name == "ab3" and boost or nil end, mainController = {setGearboxMode = function() end}}
local actor = dofile("Client/lua/vehicle/extensions/sumoActor.lua")
actor.drive(1, 0, 0, 0, true)
assert(next(inputs) == nil, "not before start")
actor.start()
assert(inputs.parkingbrake == 1 and vehicleAI == "disabled" and allowedSources.throttle == "sumoScene" and full[1] == true)
actor.drive(1, 0, -0.5, 0, true) actor.drive(1, 0, -0.5, 0, true)
assert(inputs.throttle == 1 and inputs.steering == -0.5 and inputs.parkingbrake == 0 and #boosts == 1, "pressed once")
actor.updateGFX(0.5)
assert(#full == 1)
actor.updateGFX(0.2)
assert(full[2] == false, "burns like a full tank, not forever")
actor.drive(0, 1, 0, 0, false)
assert(boosts[2] == "up")
actor.stop()
assert(next(allowedSources) == nil and inputs.throttle == 0 and inputs.parkingbrake == 1, "the player can drive it")
full = {}
actor.start(true)
actor.drive(1, 0, 0, 0, true) actor.updateGFX(5) actor.drive(1, 0, 0, 0, false)
assert(#full == 1 and full[1] == true, "stays full the whole scene")
actor.stop(false)
assert(full[2] == false)
actor.start(true) actor.stop(true)
assert(full[4] == true, "an admin has it on for everyone")
print("sumoScenes_test OK")
