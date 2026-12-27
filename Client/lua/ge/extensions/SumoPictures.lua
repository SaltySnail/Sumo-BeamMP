-- Pictures of the arenas for the arena vote, and of the class cars for the vehicle selection.
-- Admins: takes them with BeamNG's off-screen camera and uploads them to the server.
-- Everyone: downloads the ones the server has and passes them to the UI.
-- Separate from Sumo.lua, which is close to Lua's limit of 200 local variables per file.
local M = {}

local logTag = "SumoPictures"
local PICTURE_FOLDER = "/temp/sumo/pictures/"
local PICTURE_WIDTH, PICTURE_HEIGHT = 640, 360
local SUPERSAMPLING = 2
local FOV = 40 -- vertical, in degrees
local MAX_BYTES = 400 * 1024 -- the server refuses bigger ones
local SERVER_TIMEOUT = 10 -- seconds to wait for the obstacles of an arena
local PARTS_TIME = 4 -- seconds for the moving parts of an arena to spawn and swing to where they belong
local CLEAR_DISTANCE = 150 -- meters around an arena without cars while its picture is taken
local CLEAR_HEIGHT = 1000 -- meters the cars go up, the camera always looks down so it never sees them there
local CLEAR_TIME = 30 -- seconds until the cars come back by themselves, every picture starts it again. Longer than one picture takes

local CAR_FOV = 20 -- a long lens like BeamNG's own vehicle pictures
local CAR_PITCH = 8 -- degrees the camera looks down
local CAR_MARGIN = 0.1 -- meters around the car
local BACKGROUND = {20, 23, 29} -- of the car pictures, the dark of the menus (#14171d)

-- versions: arena name or config path -> version of the picture on the server ("" for a car without a picture)
-- pictures: the same -> path of the downloaded picture
local collections = {
	arena = {versions = {}, pictures = {}, request = "requestSumoArenaPicture"},
	car = {versions = {}, pictures = {}, request = "requestSumoCarPicture"}
}
local downloading = nil -- {kind, key, version, started} being downloaded, one at a time so joining stays smooth
local downloadQueue = {}
local busy = false -- taking pictures
local status = "" -- shown in the admin menu
local previewArena = nil -- the last arena that got its picture while taking them, shown in the admin menu
local receivedObstacles = nil -- {arena = name, data = json} sent by the server for a picture
local receivedCar = nil -- {path = config path, config = json} sent by the server for a picture
local takingCars = false
local stopRequested = false -- by the stop button of the car pictures
local retakesWaiting = {} -- config path -> true, saved while pictures were being taken
local retakeWaitingCars -- function, defined with the car pictures
local carsKnown = false -- the server sent its list of cars
local listsRequested = nil -- os.clock() when the lists were asked for
local takeWhenKnown = nil -- {take = function, since = os.clock()}, asked for before the list of cars was here

-- Camera ------------------------------------------------------------------------------------------

-- Looks from yaw and pitch (radians), just far enough away to see all points with a margin around them.
-- Works on plain {x, y, z} tables.
local function framePoints(points, margin, yaw, pitch, fovDeg, aspect)
	local forward = {x = math.sin(yaw) * math.cos(pitch), y = math.cos(yaw) * math.cos(pitch), z = -math.sin(pitch)}
	local right = {x = math.cos(yaw), y = -math.sin(yaw), z = 0}
	local up = {x = math.sin(yaw) * math.sin(pitch), y = math.cos(yaw) * math.sin(pitch), z = math.cos(pitch)}
	local tanV = math.tan(math.rad(fovDeg) / 2)
	local tanH = tanV * aspect

	-- Seen from (h, v, d) on the right, up and forward axes, every point has to be inside the sloped sides of the view.
	-- Opposite sides together give the distance, and the position that keeps the points in the middle.
	local function dot(p, axis) return p.x * axis.x + p.y * axis.y + p.z * axis.z end
	local function fit(axis, tan) -- how far back the camera has to be, and its position along the axis
		local highest, lowest = -math.huge, -math.huge
		for _, p in ipairs(points) do
			local across, depth = dot(p, axis), dot(p, forward)
			highest = math.max(highest, across + margin - depth * tan)
			lowest = math.max(lowest, -across + margin - depth * tan)
		end
		return -(highest + lowest) / (2 * tan), (highest - lowest) / 2
	end
	local depthH, h = fit(right, tanH)
	local depthV, v = fit(up, tanV)
	local d = math.min(depthH, depthV)
	local front = math.huge -- distance to the nearest point
	for _, p in ipairs(points) do front = math.min(front, dot(p, forward) - d) end
	return {
		points = points,
		front = math.max(0.1, front - margin * 1.5),
		pos = {
			x = right.x * h + up.x * v + forward.x * d,
			y = right.y * h + up.y * v + forward.y * d,
			z = right.z * h + up.z * v + forward.z * d
		},
		dir = forward
	}
end

-- Looks down at an angle, far enough away to see all goals and spawns.
function M.frameArena(arenaData, fovDeg, aspect, turn, pitchDeg) -- turn: degrees to walk around the arena
	local points = {}
	local low, high = {x = math.huge, y = math.huge, z = math.huge}, {x = -math.huge, y = -math.huge, z = -math.huge}
	for _, list in ipairs({arenaData and arenaData.goals or {}, arenaData and arenaData.spawnLocations or {}}) do
		for _, p in ipairs(list) do
			table.insert(points, p)
			for _, axis in ipairs({"x", "y", "z"}) do
				low[axis], high[axis] = math.min(low[axis], p[axis]), math.max(high[axis], p[axis])
			end
		end
	end
	if #points == 0 then return nil end
	local sizeX, sizeY = high.x - low.x, high.y - low.y
	local margin = math.max(10, 0.06 * math.max(sizeX, sizeY)) -- the platforms under the points stick out a bit

	local yaw = math.rad((sizeX >= sizeY and 25 or 65) + (turn or 0)) -- the long side of the arena goes across the picture
	local pitch = math.rad(pitchDeg or 35)
	return framePoints(points, margin, yaw, pitch, fovDeg, aspect)
end

-- Arenas can be inside a building (sumo_dojo), where the camera ends up behind a wall. So look from several sides and
-- count how many goals and spawns are visible. When something is in the way, everything in front of the arena can be
-- cut away (nearPlane), like a dollhouse. isClear(from, to) tells whether nothing is between two points.
function M.chooseCamera(arenaData, fovDeg, aspect, isClear)
	local best, bestScore
	for pitchIndex, pitch in ipairs({35, 50, 25, 80}) do -- 80: nearly straight down, for arenas as big as the building
		for turnIndex, turn in ipairs({0, 180, 90, 270}) do
			local camera = M.frameArena(arenaData, fovDeg, aspect, turn, pitch)
			if not camera then return nil end
			for _, nearPlane in ipairs({0.1, camera.front}) do
				local visible = 0
				for _, p in ipairs(camera.points) do
					local target = {x = p.x, y = p.y, z = p.z + 2} -- above the platform it is on
					local ray = {x = target.x - camera.pos.x, y = target.y - camera.pos.y, z = target.z - camera.pos.z}
					local depth = ray.x * camera.dir.x + ray.y * camera.dir.y + ray.z * camera.dir.z
					local start = math.min(1, nearPlane / depth)
					local from = {x = camera.pos.x + ray.x * start, y = camera.pos.y + ray.y * start, z = camera.pos.z + ray.z * start}
					if isClear(from, target) then visible = visible + 1 end
				end
				-- only a clearly better view is worth cutting things away or another angle
				local score = visible / #camera.points - (nearPlane > 0.1 and 0.04 or 0) - (turnIndex - 1) * 0.02 - (pitchIndex - 1) * 0.06
				if not bestScore or score > bestScore then
					best, bestScore = camera, score
					best.nearPlane, best.visible = nearPlane, visible / #camera.points
				end
				if score == 1 then return best end
			end
		end
	end
	return best
end

-- Taking pictures ---------------------------------------------------------------------------------

local function sendStatusToUi()
	guihooks.trigger('sumoPictureStatus', {
		busy = busy,
		text = status,
		arena = busy and previewArena or nil,
		cars = takingCars,
		carsKnown = carsKnown,
		carsMissing = #M.carsToTake(collections.car.versions, true)
	})
end

local function sendStatus(text)
	status = text
	sendStatusToUi()
end

local function toast(type, msg)
	guihooks.trigger('toastrMsg', {type = type, title = "Sumo", msg = msg})
end

local function readBytes(path)
	local file = io.open(path, "rb")
	if not file then return nil end
	local bytes = file:read("*a")
	file:close()
	return bytes
end

local function hideGoalMarkers() -- the ones shown for editing, returns a function that shows them again
	local hidden = {}
	for _, name in ipairs(scenetree.getAllObjects()) do
		if name:find("^goal%d*TSStatic$") then
			local obj = scenetree.findObject(name)
			if obj and not obj.hidden then
				obj.hidden = true
				table.insert(hidden, name)
			end
		end
	end
	return function()
		for _, name in ipairs(hidden) do
			local obj = scenetree.findObject(name)
			if obj then obj.hidden = false end
		end
	end
end

-- Most moving parts of an arena are vehicles to the game (see SumoMovers.lua), and those belong in the picture.
local function movingPartsShown()
	if not SumoMovers then return false end
	for _, veh in ipairs(getAllVehicles()) do
		if SumoMovers.isPart(veh:getID()) then return true end
	end
	return false
end

local function hideCars() -- every vehicle that is not a moving part, returns a function that shows them again
	local hidden = {}
	for _, veh in ipairs(getAllVehicles()) do
		if not SumoMovers.isPart(veh:getID()) then
			veh:setMeshAlpha(0, "", false)
			table.insert(hidden, veh:getID())
		end
	end
	return function()
		for _, id in ipairs(hidden) do
			local veh = getObjectByID(id)
			if veh then veh:setMeshAlpha(1, "", false) end
		end
	end
end

-- The BeamMP launcher (2.8.1, ServerSend in GlobalHandler.cpp) aborts on messages from the game over 500 characters
-- that contain "Zp", which base64 of a picture nearly always does. So Z is sent as -, SumoArenaPictures.save turns it back.
function M.encodeForUpload(bytes)
	return (require("mime").b64(bytes):gsub("Z", "-"))
end

local function capture(job, camera, options) -- the JPG, or nil and what went wrong
	local file = PICTURE_FOLDER .. "new.jpg"
	FS:removeFile(file)
	local mainView = RenderViewManagerInstance:getView("main")
	local done, success = false, false
	extensions.load("render_renderViews")
	render_renderViews.takeScreenshot({
		renderViewName = "sumoPicture",
		filename = file,
		pos = camera.pos,
		rot = camera.rot,
		fov = camera.fov,
		nearPlane = camera.nearPlane,
		resolution = vec3(PICTURE_WIDTH * SUPERSAMPLING, PICTURE_HEIGHT * SUPERSAMPLING, 0),
		downscaleFactor = SUPERSAMPLING,
		copyMainViewExposure = true,
		allowAntialiasing = true,
		farClip = mainView and mainView.frustum:getFarDist() or nil,
		objectTypeBlacklistMask = options.objectTypeBlacklistMask,
		focusObjects = options.focusObjects,
		clearColor = options.clearColor,
		screenshotDelay = 1 -- the first frames of a new view are too dark
	}, function(result) done, success = true, result == true end)
	local waited = 0
	while not done and waited < 10 do
		job.sleep(0.1)
		waited = waited + 0.1
	end
	local bytes = success and readBytes(file)
	FS:removeFile(file)
	if not bytes or #bytes == 0 then return nil, "the game could not save the picture" end
	if #bytes > MAX_BYTES then return nil, "the picture is too big" end
	return bytes
end

local function captureAndUpload(job, arena, camera) -- true, or false and what went wrong
	local showGoalMarkers = hideGoalMarkers()
	if MPVehicleGE and MPVehicleGE.hideNicknames then MPVehicleGE.hideNicknames(true) end
	-- No cars in the picture. Without moving parts that is all vehicles, otherwise only the cars.
	local withParts = movingPartsShown()
	local showCars = withParts and hideCars() or function() end
	local ok, bytes, reason = pcall(capture, job, camera, {objectTypeBlacklistMask = not withParts and SOTVehicle or nil})
	showCars()
	showGoalMarkers()
	if MPVehicleGE and MPVehicleGE.hideNicknames then MPVehicleGE.hideNicknames(false) end
	if not ok then error(bytes, 0) end
	if not bytes then return false, reason end
	TriggerServerEvent("sumoSaveArenaPicture", jsonEncode({arena = arena, data = M.encodeForUpload(bytes)}))
	return true
end

local function hasPoints(arenaData)
	return M.frameArena(arenaData, FOV, PICTURE_WIDTH / PICTURE_HEIGHT) ~= nil
end

-- Best without the obstacles of the arena: a goal inside a tunnel is not visible from anywhere, and then every camera
-- looks equally bad, also the ones behind a wall of the map.
local function automaticCamera(arenaData)
	local camera = M.chooseCamera(arenaData, FOV, PICTURE_WIDTH / PICTURE_HEIGHT, function(from, to)
		local dir = vec3(to.x - from.x, to.y - from.y, to.z - from.z)
		local distance = dir:length()
		if distance < 0.01 then return true end
		return castRayStatic(vec3(from.x, from.y, from.z), dir / distance, distance) >= distance - 0.01
	end)
	log('I', logTag, string.format("Camera sees %.0f%% of the goals and spawns, near plane %.1f", camera.visible * 100, camera.nearPlane))
	return {
		pos = vec3(camera.pos.x, camera.pos.y, camera.pos.z),
		rot = quatFromDir(vec3(camera.dir.x, camera.dir.y, camera.dir.z), vec3(0, 0, 1)),
		fov = FOV,
		nearPlane = camera.nearPlane
	}
end

local function startJob(work)
	if busy then
		toast("warning", "Already taking pictures.")
		return
	end
	busy = true
	previewArena = nil
	core_jobsystem.create(function(job)
		local ok, err = pcall(work, job)
		busy = false
		if not ok then
			log('E', logTag, tostring(err))
			toast("error", "Taking pictures failed, see the console.")
			sendStatus("Failed")
		else
			sendStatus(status)
		end
		retakeWaitingCars()
	end)
end

local function startArenaJob(work) -- the cars that were moved away for the pictures always come back at the end
	startJob(function(job)
		local ok, err = pcall(work, job)
		TriggerServerEvent("sumoArenaPicturesDone", "nil")
		if not ok then error(err, 0) end
	end)
end

local function canTakePictures()
	local state = Sumo.getSumoPictureContext()
	if not state.admin then return nil end
	if state.roundActive then
		toast("warning", "Pictures can't be taken during a round.")
		return nil
	end
	return state
end

-- Loads the arenas one by one (they float above the same spot) and takes a picture of each.
local function takeArenaPictures(names)
	local before = canTakePictures()
	if not before then return end
	if before.editing then
		toast("warning", "Save your obstacles and hide the arena first, taking pictures replaces what is shown.")
		return
	end
	startArenaJob(function(job)
		local failed, taken, interrupted = {}, 0, false
		for i, name in ipairs(names) do
			sendStatus("Taking picture " .. i .. " of " .. #names .. ": " .. name)
			receivedObstacles = nil
			TriggerServerEvent("sumoClearArenaForPicture", name)
			TriggerServerEvent("requestSumoPictureObstacles", name)
			local waited = 0
			while not (receivedObstacles and receivedObstacles.arena == name) and waited < SERVER_TIMEOUT do
				job.sleep(0.1)
				waited = waited + 0.1
			end
			local state = Sumo.getSumoPictureContext()
			if state.roundActive or state.editing then interrupted = true break end
			if not hasPoints(state.arenaData[name]) or not receivedObstacles or receivedObstacles.arena ~= name then
				table.insert(failed, name)
			else
				Sumo.removeSumoObstacles() -- of the previous arena, see automaticCamera
				local camera = automaticCamera(state.arenaData[name])
				Sumo.spawnSumoObstacles(receivedObstacles.data)
				-- let the models and textures load, and the cars of the others move away
				job.sleep(movingPartsShown() and PARTS_TIME or 1.5)
				local ok, reason = captureAndUpload(job, name, camera)
				-- a round that starts, or an admin that shows another arena, replaces the obstacles while we work
				if Sumo.getSumoPictureContext().obstaclesArena ~= name then interrupted = true break end
				if ok then
					taken = taken + 1
				else
					log('E', logTag, "No picture of " .. name .. ": " .. tostring(reason))
					table.insert(failed, name)
				end
			end
		end
		if not interrupted then -- put back what was shown
			if before.obstaclesArena and before.obstaclesData then
				Sumo.spawnSumoObstacles(before.obstaclesData)
			else
				Sumo.removeSumoObstacles()
			end
		end
		local text = "Took " .. taken .. " of " .. #names .. " arena pictures."
		if interrupted then text = text .. " Stopped because the arena changed." end
		if #failed > 0 then text = text .. " Failed: " .. table.concat(failed, ", ") .. "." end
		sendStatus(text)
		toast((interrupted or #failed > 0) and "warning" or "success", text)
	end)
end

function M.takeAll()
	local names = {}
	for name in pairs(Sumo.getSumoPictureContext().arenaData) do table.insert(names, name) end
	table.sort(names)
	if #names > 0 then takeArenaPictures(names) end
end

local function takeOfShownArena(name, camera)
	startArenaJob(function(job)
		sendStatus("Taking a picture of " .. name)
		TriggerServerEvent("sumoClearArenaForPicture", name)
		-- in its saved weather, time of day and lights, also when the admin menu is previewing another
		local environmentBack = SumoEnvironment and SumoEnvironment.keep()
		if SumoEnvironment then SumoEnvironment.applyArena(name) end
		job.sleep(1.5) -- let the cars move away
		local ok, reason = captureAndUpload(job, name, camera)
		if environmentBack then environmentBack() end
		sendStatus(ok and ("Took a picture of " .. name .. ".") or ("No picture of " .. name .. ": " .. reason .. "."))
		if not ok then toast("error", status) end
	end)
end

function M.takeOne(name) -- with the obstacles that are being edited when it is this arena, otherwise it is loaded first
	local state = canTakePictures()
	if not state then return end
	if not hasPoints(state.arenaData[name]) then
		toast("error", tostring(name) .. " has no goals or spawns yet.")
	elseif state.editing and state.obstaclesArena == name then
		takeOfShownArena(name, automaticCamera(state.arenaData[name]))
	else
		takeArenaPictures({name})
	end
end

function M.takeFromMyView(name)
	local state = canTakePictures()
	if not state then return end
	if state.obstaclesArena ~= name and not state.editing then
		toast("warning", "Show " .. tostring(name) .. " first.")
		return
	end
	takeOfShownArena(name, {pos = core_camera.getPosition(), rot = core_camera.getQuat(), fov = core_camera.getFovDeg()})
end

local function retakeSumoArenaPicture(name) -- the server saved an edit of ours
	local state = Sumo.getSumoPictureContext()
	if busy or not state.admin or state.roundActive then return end
	if not hasPoints(state.arenaData[name]) then return end -- a new arena without goals and spawns, the picture is taken when those are saved
	if state.editing and (state.obstaclesArena == name or not state.obstaclesArena) then
		takeOfShownArena(name, automaticCamera(state.arenaData[name]))
	elseif not state.editing then
		takeArenaPictures({name})
	end -- otherwise the obstacles of another arena are being edited, leave those alone
end

local function sumoPictureObstacles(data)
	local decoded = jsonDecode(data)
	if type(decoded) == "table" then receivedObstacles = {arena = decoded.arena, data = data} end
end

-- Pictures of the class cars ----------------------------------------------------------------------

-- Every car from the same side against the same plain background. corners: of its bounding box, forward: where it points.
function M.frameCar(corners, forward, fovDeg, aspect)
	-- in front of the car on its right side, looking back at it. The right side of a car that points to (x, y) is (y, -x)
	local lookX = -(0.66 * forward.x + 0.75 * forward.y)
	local lookY = -(0.66 * forward.y - 0.75 * forward.x)
	return framePoints(corners, CAR_MARGIN, (math.atan2 or math.atan)(lookX, lookY), math.rad(CAR_PITCH), fovDeg, aspect)
end

local function carCamera(veh)
	local box = veh:getSpawnWorldOOBB()
	local corners = {}
	for i = 0, 7 do
		local p = box:getPoint(i)
		table.insert(corners, {x = p.x, y = p.y, z = p.z})
	end
	local forward = veh:getDirectionVector()
	local length = math.max(0.01, math.sqrt(forward.x * forward.x + forward.y * forward.y))
	local camera = M.frameCar(corners, {x = forward.x / length, y = forward.y / length}, CAR_FOV, PICTURE_WIDTH / PICTURE_HEIGHT)
	return {
		pos = vec3(camera.pos.x, camera.pos.y, camera.pos.z),
		rot = quatFromDir(vec3(camera.dir.x, camera.dir.y, camera.dir.z), vec3(0, 0, 1)),
		fov = CAR_FOV
	}
end

-- Noon for every picture, without the weather of an arena that is shown. Returns a function that brings both back.
local function sameLight()
	local environmentBack = SumoEnvironment and SumoEnvironment.keep()
	if SumoEnvironment then SumoEnvironment.restore() end
	local back = environmentBack or function() end
	local before = core_environment.getTimeOfDay()
	if not before or not before.time then return back end
	core_environment.setTimeOfDay({time = 0.06, play = false})
	return function()
		core_environment.setTimeOfDay({time = before.time, play = before.play})
		back()
	end
end

local function waitForCar(job, path) -- the config of a class car, or nil
	receivedCar = nil
	TriggerServerEvent("requestSumoPictureCar", path)
	local waited = 0
	while not (receivedCar and receivedCar.path == path) and waited < SERVER_TIMEOUT do
		job.sleep(0.1)
		waited = waited + 0.1
	end
	local config = receivedCar and receivedCar.path == path and type(receivedCar.config) == "string" and jsonDecode(receivedCar.config)
	return type(config) == "table" and (config.model or config.mainPartName) and config or nil
end

local function takeCar(job, path) -- "taken", "failed" or "interrupted"
	local config = waitForCar(job, path)
	if Sumo.getSumoPictureContext().roundActive then return "interrupted" end
	if not config then return "failed" end
	Sumo.spawnVehicleConfig(config)
	job.sleep(0.5)
	local veh = getPlayerVehicle(0)
	if veh then veh:queueLuaCommand("input.event('parkingbrake', 1, 1)") end
	job.sleep(2) -- let it drop on its wheels and the textures load
	local state = Sumo.getSumoPictureContext()
	if state.roundActive then return "interrupted" end
	veh = getPlayerVehicle(0)
	if not veh or not state.ownCar or veh:getJBeamFilename() ~= (config.model or config.mainPartName) then return "failed" end
	local id = veh:getID()
	local bytes, reason = capture(job, carCamera(veh), {
		focusObjects = {veh}, -- only the car, so the map doesn't matter
		clearColor = ColorI(BACKGROUND[1], BACKGROUND[2], BACKGROUND[3], 255)
	})
	-- a round that started meanwhile can have given us another car
	if Sumo.getSumoPictureContext().roundActive then return "interrupted" end
	veh = getPlayerVehicle(0)
	if not bytes or not veh or veh:getID() ~= id then
		log('E', logTag, "No picture of " .. path .. ": " .. tostring(reason or "the car changed"))
		return "failed"
	end
	TriggerServerEvent("sumoSaveCarPicture", jsonEncode({car = path, data = M.encodeForUpload(bytes)}))
	return "taken"
end

local function takeCarPictures(paths)
	if #paths == 0 then return end
	local before = canTakePictures()
	if not before then return end
	local myCar = before.ownCar and Sumo.captureSumoVehicleConfig()
	if not myCar then
		toast("warning", "Spawn a car first, it changes into each class car for its picture.")
		return
	end
	local plate = getPlayerVehicle(0):getDynDataFieldbyName("licenseText", 0)
	if type(plate) == "string" and plate ~= "" then myCar.licenseName = plate end
	stopRequested = false
	takingCars = true
	startJob(function(job)
		local failed, taken, interrupted = {}, 0, false
		local restoreLight = sameLight()
		local ok, err = pcall(function()
			for i, path in ipairs(paths) do
				if stopRequested then break end
				sendStatus("Taking picture " .. i .. " of " .. #paths .. ": " .. path:match("([^/]+)%.pc$"))
				local result = takeCar(job, path)
				if result == "interrupted" then interrupted = true break end
				if result == "taken" then taken = taken + 1 else table.insert(failed, path:match("([^/]+)%.pc$")) end
			end
		end)
		restoreLight()
		takingCars = false
		-- a round with random vehicles gives us a car itself, otherwise we want our own back
		local state = Sumo.getSumoPictureContext()
		if not (state.roundActive and state.randomVehicles) then Sumo.spawnVehicleConfig(myCar) end
		if not ok then error(err, 0) end
		local text = "Took " .. taken .. " of " .. #paths .. " car pictures."
		if interrupted then text = text .. " Stopped because a round started." end
		if #failed > 0 then text = text .. " Failed: " .. table.concat(failed, ", ") .. "." end
		sendStatus(text)
		toast((interrupted or #failed > 0) and "warning" or "success", text)
	end)
end

function M.carsToTake(versions, onlyMissing) -- config paths in a fixed order
	local paths = {}
	for path, version in pairs(versions) do
		if not onlyMissing or version == "" then table.insert(paths, path) end
	end
	table.sort(paths)
	return paths
end

-- The server sends its lists when we join, which is too early when this script is loaded after that
local function requestLists()
	if carsKnown or not MPGameNetwork then return end
	if listsRequested and os.clock() - listsRequested < 5 then return end
	listsRequested = os.clock()
	TriggerServerEvent("requestSumoPictureLists", "nil")
end

local function takeCars(onlyMissing)
	if not carsKnown then
		takeWhenKnown = {take = function() takeCars(onlyMissing) end, since = os.clock()}
		requestLists()
		toast("info", "Asking the server for its list of cars...")
		return
	end
	local paths = M.carsToTake(collections.car.versions, onlyMissing)
	if #paths == 0 then
		toast("info", next(collections.car.versions) and "Every car has a picture already." or "There are no cars in the classes.")
		return
	end
	takeCarPictures(paths)
end

function M.takeMissingCars() takeCars(true) end
function M.takeAllCars() takeCars(false) end -- also the ones that have a picture
function M.takeCar(path) takeCarPictures({path}) end
function M.stopCars() stopRequested = true end

local function retakeSumoCarPicture(path) -- the server saved a car of ours
	if type(path) ~= "string" then return end
	if busy then
		retakesWaiting[path] = true
	elseif not Sumo.getSumoPictureContext().roundActive then
		takeCarPictures({path})
	end
end

retakeWaitingCars = function()
	local paths = {}
	for path in pairs(retakesWaiting) do table.insert(paths, path) end
	retakesWaiting = {}
	table.sort(paths)
	if #paths > 0 and not Sumo.getSumoPictureContext().roundActive then takeCarPictures(paths) end
end

local function sumoPictureCar(data)
	local decoded = jsonDecode(data)
	if type(decoded) == "table" then receivedCar = decoded end
end

-- Keeping the cars out of the pictures --------------------------------------------------------------
-- Every game moves its own cars, the others see that through BeamMP. They go straight up and are held there.

local movedCars = {} -- vehicle ID -> {pos, rot} from before it was moved
local clearArena = nil -- name of the arena that is kept clear
local clearTimeLeft, holdTimer = 0, 0

function M.isNearArena(arenaData, pos, distance) -- seen from above, on plain {x, y, z} tables
	local lowX, highX, lowY, highY = math.huge, -math.huge, math.huge, -math.huge
	for _, list in ipairs({arenaData and arenaData.goals or {}, arenaData and arenaData.spawnLocations or {}}) do
		for _, p in ipairs(list) do
			lowX, highX = math.min(lowX, p.x), math.max(highX, p.x)
			lowY, highY = math.min(lowY, p.y), math.max(highY, p.y)
		end
	end
	return pos.x >= lowX - distance and pos.x <= highX + distance and pos.y >= lowY - distance and pos.y <= highY + distance
end

local function carRotation(veh)
	return quatFromDir(-veh:getDirectionVector(), veh:getDirectionVectorUp())
end

local function placeCar(veh, pos, rot) -- standing still, and without repairing it
	local node = veh:getRefNodeId()
	local turn = carRotation(veh):inversed() * rot
	veh:setClusterPosRelRot(node, pos.x, pos.y, pos.z, turn.x, turn.y, turn.z, turn.w)
	veh:applyClusterVelocityScaleAdd(node, 0, 0, 0, 0)
end

local function heldPosition(car) return vec3(car.pos.x, car.pos.y, car.pos.z + CLEAR_HEIGHT) end

local function holdCars() -- moves the cars near the arena up, and the ones that are there already back to where they fell from
	local arenaData = Sumo.getSumoPictureContext().arenaData[clearArena]
	for id in pairs(MPVehicleGE.getOwnMap()) do
		local veh = be:getObjectByID(id)
		if veh then
			local pos = veh:getPosition()
			if not movedCars[id] and M.isNearArena(arenaData, pos, CLEAR_DISTANCE) then
				movedCars[id] = {pos = vec3(pos.x, pos.y, pos.z), rot = carRotation(veh)}
			end
			if movedCars[id] then placeCar(veh, heldPosition(movedCars[id]), movedCars[id].rot) end
		end
	end
end

local function returnCars()
	local roundActive = Sumo.getSumoPictureContext().roundActive
	for id, car in pairs(movedCars) do
		local veh = be:getObjectByID(id)
		-- a round that started can have put the car on its spawn already
		if veh and (not roundActive or (veh:getPosition() - heldPosition(car)):length() < CLEAR_HEIGHT / 2) then
			placeCar(veh, car.pos, car.rot)
		end
	end
	movedCars = {}
	clearArena = nil
end

local function sumoClearArenaForPicture(name)
	if Sumo.getSumoPictureContext().roundActive then return end
	if not clearArena then toast("info", "Taking arena pictures. If your car is in the way it is moved up for a moment.") end
	clearArena = name
	clearTimeLeft, holdTimer = CLEAR_TIME, 0
	holdCars()
end

function M.onUpdate(dtReal)
	if not clearArena then return end
	clearTimeLeft = clearTimeLeft - dtReal
	holdTimer = holdTimer + dtReal
	if holdTimer < 0.25 then return end
	holdTimer = 0
	if clearTimeLeft <= 0 or Sumo.getSumoPictureContext().roundActive then
		returnCars()
	else
		holdCars()
	end
end

-- Downloading pictures ----------------------------------------------------------------------------

local function sendPicturesToUi()
	guihooks.trigger('sumoArenaPictures', collections.arena.pictures)
	guihooks.trigger('sumoCarPictures', collections.car.pictures)
	sendStatusToUi()
end

function M.sendToUi() -- called by the UI apps when they are (re)loaded
	sendPicturesToUi()
	requestLists()
end

-- Arena names and config paths end up in a file name, so only accept safe ones
function M.pictureFile(kind, key, version)
	if type(key) ~= "string" or type(version) ~= "string" or not version:match("^%x+$") then return nil end
	if kind == "arena" and key:match("^[%w_%-]+$") then
		return PICTURE_FOLDER .. key .. "_" .. version .. ".jpg"
	elseif kind == "car" and key:match("^vehicles/[%w_%-]+/[%w _%-]+%.pc$") then
		return PICTURE_FOLDER .. "car_" .. key:sub(10, -4):gsub("[/ ]", "_") .. "_" .. version .. ".jpg"
	end
	return nil
end

local function downloadNext()
	downloading = table.remove(downloadQueue, 1)
	if downloading then
		downloading.started = os.clock()
		TriggerServerEvent(collections[downloading.kind].request, downloading.key)
	end
end

local function setPictures(kind, data) -- which pictures the server has
	local decoded = jsonDecode(data)
	if type(decoded) ~= "table" then return end
	local collection = collections[kind]
	collection.versions = {}
	if kind == "car" then carsKnown = true end
	for i = #downloadQueue, 1, -1 do
		if downloadQueue[i].kind == kind then table.remove(downloadQueue, i) end
	end
	-- the server answers every request, only ask again when that took too long
	if downloading and os.clock() - downloading.started > SERVER_TIMEOUT then downloading = nil end
	local wanted = {}
	for key, version in pairs(decoded) do
		collection.versions[key] = version
		local file = M.pictureFile(kind, key, version)
		if file then
			if FS:fileExists(file) then
				collection.pictures[key] = file
			elseif not (downloading and downloading.kind == kind and downloading.key == key and downloading.version == version) then
				table.insert(wanted, {kind = kind, key = key, version = version}) -- the old picture stays until the new one is here
			end
		end
	end
	table.sort(wanted, function(a, b) return a.key < b.key end)
	for _, entry in ipairs(wanted) do table.insert(downloadQueue, entry) end
	for key in pairs(collection.pictures) do
		if (collection.versions[key] or "") == "" then collection.pictures[key] = nil end
	end
	sendPicturesToUi()
	if not downloading then downloadNext() end
	local waiting = takeWhenKnown
	if kind == "car" and waiting then
		takeWhenKnown = nil
		if os.clock() - waiting.since < SERVER_TIMEOUT then waiting.take() end
	end
end

local function setPicture(kind, data)
	local decoded = jsonDecode(data)
	if type(decoded) ~= "table" then return end
	local key = decoded[kind]
	local collection = collections[kind]
	local file = M.pictureFile(kind, key, decoded.version)
	local bytes = type(decoded.data) == "string" and require("mime").unb64(decoded.data)
	if file and collection.versions[key] and bytes and (bytes:sub(1, 3) == "\255\216\255" or bytes:sub(1, 4) == "\137PNG") then
		if not FS:directoryExists(PICTURE_FOLDER) then FS:directoryCreate(PICTURE_FOLDER, true) end
		local out = io.open(file, "wb")
		if out then
			out:write(bytes)
			out:close()
			collection.pictures[key] = file
			if kind == "arena" then previewArena = key end
			sendPicturesToUi()
		else
			log('E', logTag, "Could not write " .. file)
		end
	end
	if downloading and downloading.kind == kind and downloading.key == key then downloadNext() end
end

if MPGameNetwork then
	AddEventHandler("setSumoArenaPictures", function(data) setPictures("arena", data) end)
	AddEventHandler("setSumoArenaPicture", function(data) setPicture("arena", data) end)
	AddEventHandler("setSumoCarPictures", function(data) setPictures("car", data) end)
	AddEventHandler("setSumoCarPicture", function(data) setPicture("car", data) end)
	AddEventHandler("sumoPictureCar", sumoPictureCar)
	AddEventHandler("retakeSumoCarPicture", retakeSumoCarPicture)
	AddEventHandler("sumoPictureObstacles", sumoPictureObstacles)
	AddEventHandler("retakeSumoArenaPicture", retakeSumoArenaPicture)
	AddEventHandler("sumoClearArenaForPicture", sumoClearArenaForPicture)
	AddEventHandler("sumoArenaPicturesDone", returnCars)
end

return M
