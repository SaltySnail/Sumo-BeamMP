-- The part of the admin menu's tests that runs in the game. Server/Sumo/SumoTests.lua has the tests,
-- they run an action of this file with t.ask(name, args). Only the admin that started the tests gets these requests.
--
-- An action gets its args and returns a table with its result. It runs in a coroutine, so it can use wait(seconds).
-- An error is sent back to the test as the problem.

local M = {}

local SECONDS_BETWEEN_SPAWNS = 0.3 -- so the game and BeamMP can keep up
local FELL_DISTANCE = 3 -- meters below the spawn
local MOVED_DISTANCE = 4 -- meters next to the spawn, cars are placed a bit off when something is in the way
local UPRIGHT = 0.3 -- z of the car's up direction: 1 is upright, 0 is on its side

local job = nil -- {id, thread, wait} of the action that is running
local testCars = {} -- ids of the cars the tests spawned
local cameraMoved = false

local function wait(seconds) coroutine.yield(seconds) end

local function deleteTestCars()
	for _, id in ipairs(testCars) do
		local veh = be:getObjectByID(id)
		if veh then veh:delete() end
	end
	testCars = {}
end

local function carProblem(id, spawnPoint) -- nil when the car still stands on its spawn
	local veh = id and be:getObjectByID(id)
	if not id then return "didn't spawn" end
	if not veh then return "was removed, is MaxCars in the server's ServerConfig.toml high enough?" end
	local pos = veh:getPosition()
	local fell = spawnPoint.z - pos.z
	if fell > FELL_DISTANCE then return string.format("fell %.1f m", fell) end
	if veh:getDirectionVectorUp().z < UPRIGHT then return "flipped over" end
	local moved = math.sqrt((pos.x - spawnPoint.x) ^ 2 + (pos.y - spawnPoint.y) ^ 2)
	if moved > MOVED_DISTANCE then return string.format("is %.1f m away from its spawn", moved) end
	return nil
end

local actions = {}

function actions.carsOnSpawns(args) -- config, spawns, seconds
	local model = args.config.model or args.config.mainPartName
	local ids = {} -- spawn number -> car id
	for i, point in ipairs(args.spawns) do
		local veh = core_vehicles.spawnNewVehicle(model, {
			config = args.config, pos = vec3(point.x, point.y, point.z),
			autoEnterVehicle = false, canSpawnAnotherVehicleCheck = false,
		})
		if veh then
			ids[i] = veh:getId()
			table.insert(testCars, ids[i])
		end
		wait(SECONDS_BETWEEN_SPAWNS)
	end
	wait(2)
	for i, point in ipairs(args.spawns) do -- the same as teleportToSumoArena does for a round
		local veh = ids[i] and be:getObjectByID(ids[i])
		if veh then
			local q = quatFromEuler(math.rad(point.rx or 0), math.rad(point.ry or 0), math.rad(point.rz or 0))
			spawn.safeTeleport(veh, vec3(point.x, point.y, point.z), q)
			veh:queueLuaCommand("recovery.recoverInPlace()")
		end
	end
	wait(args.seconds)
	local problems = {}
	for i, point in ipairs(args.spawns) do
		local problem = carProblem(ids[i], point)
		if problem then table.insert(problems, {spawn = i, problem = problem}) end
	end
	deleteTestCars()
	wait(1)
	return {problems = problems}
end

function actions.lookAtArena(args) -- spawns
	if #args.spawns == 0 then return {} end
	local center = vec3(0, 0, 0)
	for _, point in ipairs(args.spawns) do center = center + vec3(point.x, point.y, point.z) end
	center = center / #args.spawns
	local radius = 10
	for _, point in ipairs(args.spawns) do radius = math.max(radius, center:distance(vec3(point.x, point.y, point.z))) end
	local pos = center + vec3(0, -1.6, 1.2) * radius
	local q = quatFromDir((center - pos):normalized(), vec3(0, 0, 1))
	commands.setFreeCamera()
	core_camera.setPosRot(0, pos.x, pos.y, pos.z, q.x, q.y, q.z, q.w)
	cameraMoved = true
	return {}
end

local function reply(id, result, problem)
	if TriggerServerEvent then TriggerServerEvent("sumoTestReply", jsonEncode({id = id, result = result, error = problem})) end
end

local function continueJob()
	local current = job
	local ok, result = coroutine.resume(current.thread)
	if job ~= current then return end
	if not ok then
		log('E', 'SumoTests', tostring(result))
		job = nil
		deleteTestCars()
		reply(current.id, nil, tostring(result))
	elseif coroutine.status(current.thread) == "dead" then
		job = nil
		reply(current.id, result or {})
	else
		current.wait = result
	end
end

local function onUpdate(dtReal)
	if not job then return end
	job.wait = job.wait - dtReal
	if job.wait <= 0 then continueJob() end
end

local function sumoTestRequest(data)
	data = jsonDecode(data)
	if not data then return end
	deleteTestCars() -- left behind when an earlier action never finished
	job = nil
	local action = actions[data.action]
	if not action then
		reply(data.id, nil, "the game has no test action called " .. tostring(data.action))
		return
	end
	job = {id = data.id, wait = 0, thread = coroutine.create(function() return action(data.args) end)}
end

local function sumoTestCleanup() -- the tests are over or were stopped
	job = nil
	deleteTestCars()
	if cameraMoved then
		cameraMoved = false
		if be:getPlayerVehicle(0) then commands.setGameCamera() end
	end
end

local function setSumoTestState(data)
	guihooks.trigger('sumoTestState', jsonDecode(data) or {})
end

local function sumoTestAction(json) -- from the admin menu, the server checks that the sender is an admin
	if TriggerServerEvent then TriggerServerEvent("sumoTestAction", json) end
end

if MPGameNetwork then AddEventHandler("sumoTestRequest", sumoTestRequest) end
if MPGameNetwork then AddEventHandler("sumoTestCleanup", sumoTestCleanup) end
if MPGameNetwork then AddEventHandler("setSumoTestState", setSumoTestState) end

M.onUpdate = onUpdate
M.onExtensionUnloaded = deleteTestCars
M.sumoTestRequest = sumoTestRequest
M.sumoTestCleanup = sumoTestCleanup
M.setSumoTestState = setSumoTestState
M.sumoTestAction = sumoTestAction

return M
