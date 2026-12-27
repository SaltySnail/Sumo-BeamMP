-- Moving parts are vehicles to the game, and have to be in the picture of their arena while the cars are not.
-- Run from the repository root with Neovim: nvim -l tests/arenaPictureParts_test.lua
local SOT_VEHICLE = 64
local vehicles, shots, sent, events, now, job, failShot, context

local function vehicle(id, isPart)
	return {
		alpha = 1, isPart = isPart,
		getID = function() return id end,
		setMeshAlpha = function(self, alpha, mesh) assert(mesh == "", "the whole car") self.alpha = alpha end
	}
end

log = function() end
SOTVehicle = SOT_VEHICLE
vec3 = function(x, y, z)
	return setmetatable({x = x, y = y, z = z, length = function(v) return math.sqrt(v.x ^ 2 + v.y ^ 2 + v.z ^ 2) end}, {__div = function(v) return v end})
end
quatFromDir = function(dir) return dir end
castRayStatic = function(_, _, distance) return distance end
jsonDecode = function(data) return data end
jsonEncode = function(data) return data end
guihooks = {trigger = function() end}
scenetree = {getAllObjects = function() return {} end}
extensions = {load = function() end}
RenderViewManagerInstance = {getView = function() return nil end}
package.loaded.mime = {b64 = function(bytes) return bytes end}
FS = {removeFile = function() end}
local realOpen = io.open
io.open = function(path, ...)
	if path:find("/temp/sumo/pictures/", 1, true) then return {read = function() return "jpg" end, close = function() end} end
	return realOpen(path, ...)
end
getAllVehicles = function()
	local all = {}
	for _, veh in pairs(vehicles) do table.insert(all, veh) end
	return all
end
getObjectByID = function(id) return vehicles[id] end
core_jobsystem = {create = function(work)
	job = coroutine.create(function() work({sleep = function(s) now = now + s coroutine.yield() end}) end)
end}
render_renderViews = {takeScreenshot = function(options, done)
	local seen = {} -- what the game would draw
	for id, veh in pairs(vehicles) do seen[id] = options.objectTypeBlacklistMask ~= SOT_VEHICLE and veh.alpha > 0 end
	table.insert(shots, {seen = seen, mask = options.objectTypeBlacklistMask, waited = now - (context.spawnedAt or 0)})
	if failShot then error("no picture") end
	if context.onShot then context.onShot() end
	done(true)
end}
MPGameNetwork = true
AddEventHandler = function(name, f) events[name] = f end
TriggerServerEvent = function(name, data)
	table.insert(sent, name)
	if name == "requestSumoPictureObstacles" then events.sumoPictureObstacles({arena = data}) end
end
Sumo = {
	getSumoPictureContext = function() return context end,
	removeSumoObstacles = function()
		context.obstaclesArena = nil
		for id, veh in pairs(vehicles) do if veh.isPart then vehicles[id] = nil end end
	end,
	spawnSumoObstacles = function(data)
		Sumo.removeSumoObstacles()
		context.obstaclesArena, context.spawnedAt = data.arena, now
		if data.arena == "Moving" then vehicles[10], vehicles[11] = vehicle(10, true), vehicle(11, true) end
	end
}

local function setup()
	vehicles = {[1] = vehicle(1), [2] = vehicle(2)} -- our car and someone else's
	shots, sent, events, now, job, failShot = {}, {}, {}, 0, nil, false
	local points = {goals = {{x = -50, y = 0, z = 400}, {x = 50, y = 20, z = 400}}}
	context = {admin = true, arenaData = {Moving = points, Still = points}}
	SumoMovers = {isPart = function(id) return vehicles[id] ~= nil and vehicles[id].isPart == true end}
	return dofile("Client/lua/ge/extensions/SumoPictures.lua")
end
local function run()
	while coroutine.status(job) ~= "dead" do assert(coroutine.resume(job)) end
end
local function count(name)
	local n = 0
	for _, other in ipairs(sent) do if other == name then n = n + 1 end end
	return n
end
local function carsBack() return vehicles[1].alpha == 1 and vehicles[2].alpha == 1 end

-- an arena with moving parts: they are in the picture, the cars are not, and they got the time to reach their place
local pictures = setup()
pictures.takeOne("Moving")
run()
assert(#shots == 1 and count("sumoSaveArenaPicture") == 1)
assert(shots[1].seen[10] and shots[1].seen[11], "the moving parts are in the picture")
assert(not shots[1].seen[1] and not shots[1].seen[2], "the cars are not")
assert(shots[1].waited >= 3, "the parts can swing into place first")
assert(carsBack(), "the cars are visible again")

-- all arenas in a row: the ones without moving parts hide every vehicle, as before
pictures = setup()
pictures.takeAll()
run()
assert(#shots == 2 and count("sumoSaveArenaPicture") == 2)
assert(shots[1].seen[10] and not shots[1].seen[1], "Moving")
assert(shots[2].mask == SOT_VEHICLE and not shots[2].seen[1] and shots[2].waited < 2, "Still")
assert(carsBack())

-- of the arena that is shown, from the admin's own view
pictures = setup()
Sumo.spawnSumoObstacles({arena = "Moving"})
core_camera = {getPosition = function() end, getQuat = function() end, getFovDeg = function() return 60 end}
pictures.takeFromMyView("Moving")
run()
assert(shots[1].seen[10] and not shots[1].seen[1] and carsBack())

-- a car that leaves while the picture is taken, and a picture that fails: the cars still come back
pictures = setup()
context.onShot = function() vehicles[2] = nil end
pictures.takeOne("Moving")
run()
assert(vehicles[1].alpha == 1)
pictures = setup()
failShot = true
pictures.takeOne("Moving")
run()
assert(carsBack() and count("sumoSaveArenaPicture") == 0 and count("sumoArenaPicturesDone") == 1)

-- without SumoMovers (an older or broken mod) it works like before
pictures = setup()
SumoMovers = nil
pictures.takeOne("Still")
run()
assert(shots[1].mask == SOT_VEHICLE and count("sumoSaveArenaPicture") == 1)

io.open = realOpen
print("arenaPictureParts tests passed")
