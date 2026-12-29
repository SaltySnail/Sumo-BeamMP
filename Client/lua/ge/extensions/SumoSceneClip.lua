-- Saves a piece of the replay that is open as numbered pictures, seen from where the camera is, without the UI in it.
-- tools/make_clip.py makes a GIF (and an MP4 if ffmpeg is installed) of the folder. Part of the scene recorder:
-- docs/scene-recorder.md. Tests: tests/sumoScenes_test.lua
local M = {}

local FOLDER = "/screenshots/sumoScenes/"
local VIEW = "sumoSceneClip"
local WARM_UP = 1.5 -- s, a new view starts dark and with blurry textures
local MOST_FRAMES = 1800
local FRAMES_AFTER_SEEK = 2 -- the game shows the new moment one frame later

local making, stopped = nil, false -- {done, total, folder}

local function aim(view, width, height) -- the camera of the player, which they can move while the clip is made
	local position, rotation = core_camera.getPosition(), core_camera.getQuat()
	local matrix = QuatF(rotation.x, rotation.y, rotation.z, rotation.w):getMatrix()
	matrix:setPosition(position)
	view.cameraMatrix = matrix
	local fov = core_camera.getFovDeg()
	view.frustum = Frustum.construct(false, math.rad(fov), width / height, 0.1, 5000)
	view.fov = fov
end

local function copyExposure(view) -- as bright as the picture on the screen
	local effect = scenetree.findObject("PostEffectLocalExposureObject")
	local main = RenderViewManagerInstance:getView("main")
	if not effect then return end
	view.useManualEV = effect.autoExposure ~= true
	if view.useManualEV then view.manualEV = effect.manualEV
	elseif main and main.currentExposure and main.currentExposure > 0 then view.currentExposure = main.currentExposure end
end

local function wait(job, frames) for _ = 1, frames do job.sleep(0) end end

local function work(job)
	local clip = job.args[1]
	local view = RenderViewManagerInstance:getOrCreateView(VIEW)
	view.luaOwned = true
	view.renderCubemap = false
	view.resolution = Point2I(clip.width, clip.height)
	view.viewPort = RectI(0, 0, clip.width, clip.height)
	view.namedTexTargetColor = VIEW
	view.renderEditorIcons = false
	copyExposure(view)
	aim(view, clip.width, clip.height)
	core_replay.pause(true)
	core_replay.seek(clip.from / clip.length)
	job.sleep(WARM_UP)
	local problem
	for i = 1, clip.total do
		if stopped then problem = "Stopped after " .. making.done .. " pictures." break end
		if core_replay.getState() ~= "playback" then problem = "The replay was closed." break end
		core_replay.seek(math.min(1, (clip.from + (i - 1) / clip.fps) / clip.length))
		aim(view, clip.width, clip.height)
		wait(job, FRAMES_AFTER_SEEK)
		if not view:saveToDisk(string.format("%s%04d.png", clip.folder, i)) then problem = "Could not save picture " .. i .. "." break end
		making.done = i
	end
	RenderViewManagerInstance:destroyView(view)
	jsonWriteFile(clip.folder .. "clip.json", {fps = clip.fps}, true)
	making = nil
	M.result = problem or (clip.total .. " pictures saved.")
	M.folder = clip.folder
	guihooks.trigger("toastrMsg", {type = problem and "warning" or "success", title = "Scene recorder", msg = M.result})
end

-- options: from, to (s in the replay), fps, width, height, name. Returns whether it started, and what is wrong
function M.start(options)
	if making then return false, "A clip is being made already." end
	if core_replay.getState() ~= "playback" then return false, "Open a replay first." end
	local length = core_replay.getTotalSeconds()
	if not length or length <= 0 then return false, "The replay is still loading." end
	local from, to = math.max(0, options.from), math.min(length, options.to)
	if to <= from then return false, "The end of the clip has to be after its start, and the replay is " .. string.format("%.1f", length) .. " s long." end
	local total = math.floor((to - from) * options.fps + 0.5)
	if total > MOST_FRAMES then return false, "That is " .. total .. " pictures, at most " .. MOST_FRAMES .. " are possible. Make it shorter or use fewer pictures per second." end
	local name = tostring(options.name or "clip"):gsub("[^%w _%-]", "")
	making = {done = 0, total = math.max(1, total)}
	stopped = false
	M.result = nil
	core_jobsystem.create(work, 0, {from = from, fps = options.fps, length = length, total = making.total, width = options.width, height = options.height,
		folder = FOLDER .. os.date("%Y-%m-%d_%H-%M-%S") .. " " .. name .. "/"})
	return true
end

function M.stop() stopped = true end
function M.progress() return making and making.done, making and making.total end

return M
