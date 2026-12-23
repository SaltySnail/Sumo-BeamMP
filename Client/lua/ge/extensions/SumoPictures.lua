-- Pictures of the arenas for the arena vote.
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

local versions = {} -- arena name -> version of the picture on the server
local pictures = {} -- arena name -> path of the downloaded picture
local downloading = nil -- arena being downloaded, one at a time so joining stays smooth
local downloadQueue = {}
local busy = false -- taking pictures
local status = "" -- shown in the admin menu
local receivedObstacles = nil -- {arena = name, data = json} sent by the server for a picture

-- Camera ------------------------------------------------------------------------------------------

-- Looks down at an angle, far enough away to see all goals and spawns. Works on plain {x, y, z} tables.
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
	local forward = {x = math.sin(yaw) * math.cos(pitch), y = math.cos(yaw) * math.cos(pitch), z = -math.sin(pitch)}
	local right = {x = math.cos(yaw), y = -math.sin(yaw), z = 0}
	local up = {x = math.sin(yaw) * math.sin(pitch), y = math.cos(yaw) * math.sin(pitch), z = math.cos(pitch)}
	local tanV = math.tan(math.rad(fovDeg) / 2)
	local tanH = tanV * aspect

	-- Seen from (h, v, d) on the right, up and forward axes, every point has to be inside the sloped sides of the view.
	-- Opposite sides together give the distance, and the position that keeps the arena in the middle.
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
	local front = math.huge -- distance to the front of the arena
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

local function sendStatus(text)
	status = text
	guihooks.trigger('sumoPictureStatus', {busy = busy, text = status})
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

-- The BeamMP launcher (2.8.1, ServerSend in GlobalHandler.cpp) aborts on messages from the game over 500 characters
-- that contain "Zp", which base64 of a picture nearly always does. So Z is sent as -, SumoArenaPictures.save turns it back.
function M.encodeForUpload(bytes)
	return (require("mime").b64(bytes):gsub("Z", "-"))
end

local function captureAndUpload(job, arena, camera) -- true, or false and what went wrong
	local file = PICTURE_FOLDER .. "new_" .. arena .. ".jpg"
	FS:removeFile(file)
	local mainView = RenderViewManagerInstance:getView("main")
	local done, success = false, false
	local showGoalMarkers = hideGoalMarkers()
	extensions.load("render_renderViews")
	render_renderViews.takeScreenshot({
		renderViewName = "sumoArenaPicture",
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
		objectTypeBlacklistMask = SOTVehicle, -- no cars in the picture
		screenshotDelay = 1 -- the first frames of a new view are too dark
	}, function(result) done, success = true, result == true end)
	local waited = 0
	while not done and waited < 10 do
		job.sleep(0.1)
		waited = waited + 0.1
	end
	showGoalMarkers()
	local bytes = success and readBytes(file)
	FS:removeFile(file)
	if not bytes or #bytes == 0 then return false, "the game could not save the picture" end
	if #bytes > MAX_BYTES then return false, "the picture is too big" end
	TriggerServerEvent("sumoSaveArenaPicture", jsonEncode({arena = arena, data = M.encodeForUpload(bytes)}))
	return true
end

local function hasPoints(arenaData)
	return M.frameArena(arenaData, FOV, PICTURE_WIDTH / PICTURE_HEIGHT) ~= nil
end

local function automaticCamera(arenaData) -- the obstacles have to be spawned already, they can be in the way too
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
		toast("warning", "Already taking arena pictures.")
		return
	end
	busy = true
	core_jobsystem.create(function(job)
		local ok, err = pcall(work, job)
		busy = false
		if not ok then
			log('E', logTag, tostring(err))
			toast("error", "Taking arena pictures failed, see the console.")
			sendStatus("Failed")
		else
			sendStatus(status)
		end
	end)
end

local function canTakePictures()
	local state = Sumo.getSumoPictureContext()
	if not state.admin then return nil end
	if state.roundActive then
		toast("warning", "Arena pictures can't be taken during a round.")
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
	startJob(function(job)
		local failed, taken, interrupted = {}, 0, false
		for i, name in ipairs(names) do
			sendStatus("Taking picture " .. i .. " of " .. #names .. ": " .. name)
			receivedObstacles = nil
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
				Sumo.spawnSumoObstacles(receivedObstacles.data)
				job.sleep(1.5) -- let the models and textures load
				local ok, reason = captureAndUpload(job, name, automaticCamera(state.arenaData[name]))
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
	startJob(function(job)
		sendStatus("Taking a picture of " .. name)
		local ok, reason = captureAndUpload(job, name, camera)
		sendStatus(ok and ("Took a picture of " .. name .. ".") or ("No picture of " .. name .. ": " .. reason .. "."))
		if not ok then toast("error", status) end
	end)
end

function M.takeOne(name) -- with the obstacles that are shown when it is this arena, otherwise it is loaded first
	local state = canTakePictures()
	if not state then return end
	if not hasPoints(state.arenaData[name]) then
		toast("error", tostring(name) .. " has no goals or spawns yet.")
	elseif state.obstaclesArena == name then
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
	if state.obstaclesArena == name or (state.editing and not state.obstaclesArena) then
		takeOfShownArena(name, automaticCamera(state.arenaData[name]))
	elseif not state.editing then
		takeArenaPictures({name})
	end -- otherwise the obstacles of another arena are being edited, leave those alone
end

local function sumoPictureObstacles(data)
	local decoded = jsonDecode(data)
	if type(decoded) == "table" then receivedObstacles = {arena = decoded.arena, data = data} end
end

-- Downloading pictures ----------------------------------------------------------------------------

function M.sendToUi() -- called by the UI apps when they are (re)loaded
	guihooks.trigger('sumoArenaPictures', pictures)
	guihooks.trigger('sumoPictureStatus', {busy = busy, text = status})
end

local function pictureFile(name, version) -- the names end up in a path, so only accept safe ones
	if type(name) ~= "string" or not name:match("^[%w_%-]+$") then return nil end
	if type(version) ~= "string" or not version:match("^%x+$") then return nil end
	return PICTURE_FOLDER .. name .. "_" .. version .. ".jpg"
end

local function downloadNext()
	downloading = table.remove(downloadQueue, 1)
	if downloading then TriggerServerEvent("requestSumoArenaPicture", downloading) end
end

local function setSumoArenaPictures(data) -- which pictures the server has
	local decoded = jsonDecode(data)
	if type(decoded) ~= "table" then return end
	versions = {}
	downloadQueue = {}
	for name, version in pairs(decoded) do
		local file = pictureFile(name, version)
		if file then
			versions[name] = version
			if FS:fileExists(file) then
				pictures[name] = file
			else
				table.insert(downloadQueue, name) -- the old picture stays until the new one is here
			end
		end
	end
	for name in pairs(pictures) do
		if not versions[name] then pictures[name] = nil end
	end
	M.sendToUi()
	downloadNext()
end

local function setSumoArenaPicture(data)
	local decoded = jsonDecode(data)
	if type(decoded) ~= "table" then return end
	local file = pictureFile(decoded.arena, decoded.version)
	local bytes = type(decoded.data) == "string" and require("mime").unb64(decoded.data)
	if file and bytes and bytes:sub(1, 3) == "\255\216\255" then
		if not FS:directoryExists(PICTURE_FOLDER) then FS:directoryCreate(PICTURE_FOLDER, true) end
		local out = io.open(file, "wb")
		if out then
			out:write(bytes)
			out:close()
			pictures[decoded.arena] = file
			M.sendToUi()
		else
			log('E', logTag, "Could not write " .. file)
		end
	end
	if decoded.arena == downloading then downloadNext() end
end

if MPGameNetwork then
	AddEventHandler("setSumoArenaPictures", setSumoArenaPictures)
	AddEventHandler("setSumoArenaPicture", setSumoArenaPicture)
	AddEventHandler("sumoPictureObstacles", sumoPictureObstacles)
	AddEventHandler("retakeSumoArenaPicture", retakeSumoArenaPicture)
end

return M
