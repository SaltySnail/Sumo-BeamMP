-- The window of the scene recorder (SumoScenes.lua): make, change, save and play scenes, open their replays and make clips.
-- While it is open the cars, their ways and the point the camera looks at are drawn in the world.
-- How to use it: docs/scene-recorder.md. Tests: tests/sumoSceneEditor_test.lua
local M = {}

local scenes = require("sumoScene")
local im = ui_imgui

local RED, GREEN, GREY = im.ImVec4(1, 0.45, 0.4, 1), im.ImVec4(0.5, 1, 0.5, 1), im.ImVec4(0.7, 0.7, 0.7, 1)
local AIM_DISTANCE = 500 -- m
local SIZES = {{640, 360}, {960, 540}, {1280, 720}, {1920, 1080}}
local MARKER_COLORS = {{1, 0.35, 0.3}, {0.35, 0.7, 1}, {1, 0.8, 0.25}, {0.5, 1, 0.5}, {0.9, 0.5, 1}, {1, 0.6, 0.2}, {0.4, 1, 0.95}, {1, 1, 1}}

local open = im.BoolPtr(false)
local flag, float, int = im.BoolPtr(false), im.FloatPtr(0), im.IntPtr(0) -- one of each is enough: they are filled before every use
local color = im.ArrayFloat(3)
local nameBuffer = im.ArrayChar(64, "")
local scene, file, changed = nil, nil, false -- the scene in the window, where it was saved, whether it was changed since
local message = nil -- {text, color}
local carBuffers = {} -- car -> buffer of its name
local list, recordings = {}, {}
local selected = nil -- number of the car that is marked in the world
local confirm = nil -- what the next click on the same button does for real
local clip = {from = 0, to = 4, fps = 20, size = 2}

local function tellUser(text, bad) message = text and {text = text, color = bad and RED or GREEN} or nil end

local function refresh()
	list, recordings = SumoScenes.list(), SumoScenes.recordings()
end

local function use(new, from)
	scene, file, changed, carBuffers, selected, confirm = new, from, false, {}, nil, nil
	nameBuffer = im.ArrayChar(64, new.name)
end

-- Fields: each returns the new value, or nil when it wasn't changed ---------------------------------

local function slider(label, value, low, high, format)
	float[0] = value
	if im.SliderFloat(label, float, low, high, format or "%.1f") then return math.max(low, math.min(high, float[0])) end -- a typed value can be anything
end

local function whole(label, value, low, high)
	int[0] = value
	if im.SliderInt(label, int, low, high) then return math.max(low, math.min(high, int[0])) end
end

local function checkbox(label, value)
	flag[0] = value
	if im.Checkbox(label, flag) then return flag[0] end
end

local function choice(label, value, options) -- options: list of {value, label}
	local shown, result = tostring(value), nil
	for _, option in ipairs(options) do if option[1] == value then shown = option[2] end end
	if im.BeginCombo(label, shown) then
		for i, option in ipairs(options) do
			if im.Selectable1(option[2] .. "##" .. i, option[1] == value) then result = option[1] end
		end
		im.EndCombo()
	end
	return result
end

local function set(target, key, value) -- nil: nothing was changed
	if value == nil then return end
	target[key], changed = value, true
end

local function hint(text)
	if im.IsItemHovered() then im.SetTooltip(text) end
end

local function sureButton(label, key) -- asks again before something is lost
	if im.Button((confirm == key and "Sure? Click again" or label) .. "##" .. key) then
		if confirm == key then confirm = nil return true end
		confirm = key
	end
	return false
end

-- Places ------------------------------------------------------------------------------------------

local function toList(v) return {v.x, v.y, v.z} end

local function floorAt(x, y, z) -- height of what is below
	local distance = castRayStatic(vec3(x, y, z), vec3(0, 0, -1), 10)
	return distance < 10 and z - distance or nil
end

function M.aim() -- the point in the middle of the screen, the direction the camera looks at it, and which way is up there
	local from, direction = vec3(core_camera.getPosition()), vec3(core_camera.getForward())
	local distance = castRayStatic(from, direction, AIM_DISTANCE)
	if distance >= AIM_DISTANCE then return nil end
	local point = from + direction * distance
	local forward = vec3(direction.x, direction.y, 0)
	forward = forward:length() > 0.05 and forward:normalized() or vec3(0, 1, 0)
	local side, z = vec3(forward.y, -forward.x, 0), point.z + 1
	local function height(offset) return floorAt(point.x + offset.x, point.y + offset.y, z) end
	local front, back, right, left = height(forward), height(-forward), height(side), height(-side)
	local up = vec3(0, 0, 1)
	if front and back and right and left and math.abs(front - back) < 1.5 and math.abs(right - left) < 1.5 then -- a slope
		local along, across = vec3(forward.x * 2, forward.y * 2, front - back), vec3(side.x * 2, side.y * 2, right - left)
		up = across:cross(along):normalized()
		forward = along:normalized()
	end
	return point, forward, up
end

local function aimOrTell()
	local point, forward, up = M.aim()
	if not point then tellUser("Aim the middle of the screen at the ground first. Moving parts can't be aimed at, drive your car there instead.", true) end
	return point, forward, up
end

local function ownVehicle() return getPlayerVehicle(0) end

local function captureLook(vehicle) -- model and configuration of a car, without a file that others may not have
	local data = core_vehicle_manager.getVehicleData(vehicle:getID())
	if not data or not data.config then return nil end
	local config = {parts = data.config.partsTree and core_vehicle_partmgmt.partsTreeToPartsMap(data.config.partsTree) or deepcopy(data.config.parts),
		vars = deepcopy(data.config.vars), paints = {}}
	local colors = vehicle:getColorFTable()
	for i = 1, tableSize(colors) do
		local paint = createVehiclePaint({x = colors[i].r, y = colors[i].g, z = colors[i].b, w = colors[i].a}, stringToTable(vehicle:getField("metallicPaintData", i - 1)))
		validateVehiclePaint(paint)
		table.insert(config.paints, paint)
	end
	return vehicle:getJBeamFilename(), config
end

local function newCar(position, forward, up) -- with the look of the car you are in, or of the last one of the scene
	if #scene.cars >= scenes.MAX_CARS then return tellUser("A scene has at most " .. scenes.MAX_CARS .. " cars.", true) end
	local vehicle, last, model, config, paint = ownVehicle(), scene.cars[#scene.cars], nil, nil, nil
	if vehicle and not SumoScenes.isOurCar(vehicle:getID()) then model, config = captureLook(vehicle) end
	if not model and last then model, config, paint = last.model, scenes.copy(last.config), scenes.copy(last.paint) end
	local car = {name = "Car " .. (#scene.cars + 1), model = model or "covet", config = config, paint = paint, position = position, forward = forward, up = up, steps = {}}
	table.insert(scene.cars, car)
	selected, changed = #scene.cars, true
	tellUser()
end

local function turn(car, degrees) -- around its own up direction
	local up, forward = vec3(car.up[1], car.up[2], car.up[3]), vec3(car.forward[1], car.forward[2], car.forward[3])
	local angle = math.rad(degrees)
	car.forward, changed = toList(forward * math.cos(angle) + forward:cross(up) * math.sin(angle)), true -- to the right
end

-- The world ---------------------------------------------------------------------------------------

local function drawWorld()
	local host = SumoScenes.host()
	local arena = host and (host.arenas() or {})[scene.arena]
	local goal = scene.goal > 0 and arena and (arena.goals or {})[scene.goal]
	for i, car in ipairs(scene.cars) do
		local c = MARKER_COLORS[(i - 1) % #MARKER_COLORS + 1]
		local tint, black = ColorF(c[1], c[2], c[3], i == selected and 0.9 or 0.5), ColorI(0, 0, 0, 160)
		local up, forward = vec3(car.up[1], car.up[2], car.up[3]), vec3(car.forward[1], car.forward[2], car.forward[3])
		local base = vec3(car.position[1], car.position[2], car.position[3]) + up * 0.7
		debugDrawer:drawSquarePrism(base - forward * 2.2, base + forward * 1.6, Point2F(1.3, 1.9), Point2F(1.3, 1.9), tint)
		debugDrawer:drawSquarePrism(base + forward * 1.6, base + forward * 3.2, Point2F(1.3, 1.9), Point2F(0.1, 0.1), tint) -- its nose
		debugDrawer:drawTextAdvanced(base + up * 1.3, String(i .. ". " .. car.name), ColorF(1, 1, 1, 1), true, false, black)
		local from = base
		for n, step in ipairs(car.steps) do
			local to
			if step["do"] == "drive" and step.to then to = vec3(step.to[1], step.to[2], step.to[3])
			elseif step["do"] == "goal" and goal then to = vec3(goal.x, goal.y, goal.z)
			elseif step["do"] == "ram" and scene.cars[step.car] then
				local other = scene.cars[step.car].position
				to = vec3(other[1], other[2], other[3])
			end
			if to then
				to = to + vec3(0, 0, 0.5)
				debugDrawer:drawCylinder(from, to, 0.08, tint)
				if step["do"] == "drive" then
					debugDrawer:drawSphere(to, 0.6, tint)
					debugDrawer:drawTextAdvanced(to + vec3(0, 0, 1), String(i .. "." .. n), ColorF(1, 1, 1, 1), true, false, black)
				end
				from = to
			end
		end
	end
	local point = commands.isFreeCamera() and M.aim()
	if point then debugDrawer:drawSphere(point, 0.25, ColorF(1, 1, 1, 0.9)) end
end

-- The window --------------------------------------------------------------------------------------

local function drawFiles()
	im.PushItemWidth(260)
	if im.BeginCombo("##load", file and file:match("([^/]+)%.json$") or "Load a scene...") then
		for i, entry in ipairs(list) do
			if im.Selectable1(entry.name .. (entry.example and "  (example)" or "") .. "##" .. i, entry.file == file) then
				local loaded, problem = SumoScenes.load(entry.file)
				if loaded then
					use(loaded, entry.file)
					tellUser(loaded.about ~= "" and loaded.about or nil)
				else tellUser(problem, true) end
			end
		end
		im.EndCombo()
	end
	im.SameLine()
	if sureButton("New", "new") then
		local host = SumoScenes.host()
		use(scenes.new("New scene", host and host.shownArena()), nil)
	end
	if im.InputText("##name", nameBuffer, 64) then scene.name, changed = ffi.string(nameBuffer), true end
	im.PopItemWidth()
	im.SameLine()
	local own = "/settings/sumoScenes/" .. (scenes.fileName(scene.name) or "") .. ".json"
	local replaces = own ~= file and SumoScenes.exists(scene.name) -- another scene with this name
	local save = false
	if replaces then save = sureButton("Save", "save") else save = im.Button("Save") end
	if save then
		local saved, problem = SumoScenes.save(scene)
		if saved then
			file, changed = saved, false
			refresh()
			tellUser("Saved.")
		else tellUser(problem, true) end
	end
	if replaces and confirm == "save" then im.TextColored(RED, "There is another scene with this name.") end
	if changed then im.SameLine() im.TextColored(GREY, "not saved") end
	if file and file:sub(1, 21) == "/settings/sumoScenes/" then
		im.SameLine()
		if sureButton("Delete", "delete") then
			SumoScenes.remove(file)
			file, changed = nil, true
			refresh()
		end
	end
end

local function drawPlay()
	local state, blocked = SumoScenes.getStatus(), SumoScenes.blocked()
	if SumoScenes.isPlaying() then
		if im.Button(SumoScenes.isRecording() and "Stop recording" or "Stop", im.ImVec2(228, 34)) then SumoScenes.stop() end
	else
		im.BeginDisabled(blocked ~= nil)
		if im.Button("Play", im.ImVec2(110, 34)) then SumoScenes.play(scene) end
		hint("Try the scene as often as you like, nothing is saved.")
		im.SameLine()
		if im.Button("Record", im.ImVec2(110, 34)) then SumoScenes.play(scene, true) end
		hint("Play the scene and save it as a replay.")
		im.EndDisabled()
	end
	if SumoScenes.carCount() > 0 then
		im.SameLine()
		if im.Button("Remove the cars", im.ImVec2(130, 34)) then SumoScenes.clear() end
		hint("The cars stay for the next take, so it starts sooner.\nThis removes them.")
	end
	if state.progress then im.ProgressBar(state.progress, im.ImVec2(-1, 0)) end
	im.PushTextWrapPos(0)
	if blocked then im.TextColored(RED, "%s", blocked)
	elseif state.text ~= "" then im.TextColored(state.kind == "error" and RED or GREY, "%s", state.text) end
	im.PopTextWrapPos()
end

local function drawSettings()
	local host = SumoScenes.host()
	local arenas, options = host and host.arenas() or {}, {{"", "No arena, the level as it is"}}
	local names = tableKeys(arenas)
	table.sort(names)
	for _, name in ipairs(names) do table.insert(options, {name, arenas[name].name or name}) end
	set(scene, "arena", choice("Arena", scene.arena, options))
	if host and host.requestArenas and #names < 2 and im.SmallButton("Get the arenas") then host.requestArenas() end
	local arena = arenas[scene.arena]
	local goals = arena and (arena.goalCount or #(arena.goals or {})) or 0
	if goals > 0 then
		set(scene, "goal", whole("Goal", scene.goal, 0, goals))
		hint("Which goal of the arena is shown. 0: none")
	end
	set(scene, "length", slider("Length (s)", scene.length, 1, 120, "%.0f"))
	set(scene, "leadIn", slider("Recorded before the start (s)", scene.leadIn, 0, 10))
	if scene.arena ~= "" then
		set(scene, "partsTime", slider("Moving parts started (s before)", scene.partsTime, 0, 60))
		hint("How long the moving parts of the arena have been moving when the cars start.\nThe same in every take: change it until a car is hit at the right moment.")
	end
	set(scene, "unlimitedBoost", checkbox("Unlimited boost for these cars", scene.unlimitedBoost))
	hint("Their tanks never empty while the scene plays. Your own setting comes back after it.")
	set(scene, "openReplay", checkbox("Open the replay after recording", scene.openReplay))
end

local function viewHere()
	return {position = toList(core_camera.getPosition()), forward = toList(core_camera.getForward()), fov = core_camera.getFovDeg()}
end

local function drawViews()
	set(scene, "startView", checkbox("Go to the first view when the scene starts", scene.startView))
	for i, view in ipairs(scene.views) do
		im.PushID4(i)
		if im.Button("View " .. i, im.ImVec2(110, 0)) then SumoScenes.showView(view) end
		hint("Also works while a replay plays.")
		im.SameLine()
		if im.SmallButton("From here") then scene.views[i], changed = viewHere(), true end
		hint("Replaces it with where the camera is now")
		im.SameLine()
		if im.SmallButton("remove") then table.remove(scene.views, i) changed = true end
		im.PopID()
	end
	if #scene.views < scenes.MAX_VIEWS and im.Button("Add a view from here") then
		table.insert(scene.views, viewHere())
		changed = true
	end
end

local function carOptions(own)
	local options = {{0, "the nearest one"}}
	for i, car in ipairs(scene.cars) do if i ~= own then table.insert(options, {i, i .. ". " .. car.name}) end end
	return options
end

local function drawStep(car, index, number, step)
	local info = scenes.STEPS[step["do"]]
	local kinds = {}
	for _, kind in ipairs(scenes.STEP_ORDER) do table.insert(kinds, {kind, scenes.STEPS[kind].label}) end
	im.PushItemWidth(190)
	local kind = choice(number .. "##kind", step["do"], kinds)
	if kind and kind ~= step["do"] then
		local new = scenes.newStep(kind)
		if scenes.STEPS[kind].point then new.to = step.to or M.pointAhead(car) end
		car.steps[number], changed = new, true
		step, info = new, scenes.STEPS[kind]
	end
	im.PopItemWidth()
	im.SameLine()
	if im.SmallButton("up") and number > 1 then car.steps[number], car.steps[number - 1], changed = car.steps[number - 1], car.steps[number], true end
	im.SameLine()
	if im.SmallButton("remove") then table.remove(car.steps, number) changed = true end
	im.Indent()
	im.PushItemWidth(150)
	if info.point then
		if im.SmallButton("Drive to where I aim") then
			local point = aimOrTell()
			if point then step.to, changed = toList(point), true end
		end
	end
	if info.car then set(step, "car", choice("Which car", step.car, carOptions(index))) end
	for _, field in ipairs(info.fields) do set(step, field[1], slider(field[2], step[field[1]], field[4], field[5], field[5] <= 1 and "%.2f" or "%.1f")) end
	if info.boost then
		local boosts = {}
		for _, name in ipairs(scenes.BOOST_ORDER) do table.insert(boosts, {name, scenes.BOOSTS[name]}) end
		set(step, "boost", choice("Boost", step.boost, boosts))
		if step.boost == "near" and step["do"] ~= "straight" then set(step, "near", slider("Boost this close (m)", step.near, scenes.BOOST_NEAR[2], scenes.BOOST_NEAR[3], "%.0f")) end
		if step.boost ~= "none" then set(step, "hold", slider("Boost for (s)", step.hold, scenes.BOOST_HOLD[2], 20)) end
	end
	im.PopItemWidth()
	im.Unindent()
end

function M.pointAhead(car) return {car.position[1] + car.forward[1] * 30, car.position[2] + car.forward[2] * 30, car.position[3] + car.forward[3] * 30} end

local function drawCar(index, car)
	if im.SmallButton("Copy") then
		local twin = scenes.copyCar(scene, index)
		if twin then
			local side = vec3(car.forward[1], car.forward[2], car.forward[3]):cross(vec3(car.up[1], car.up[2], car.up[3])) * 3
			twin.position = {car.position[1] + side.x, car.position[2] + side.y, car.position[3] + side.z}
			twin.name, changed = "Car " .. #scene.cars, true
		end
	end
	hint("Another one, 3 m to the right")
	im.SameLine()
	if sureButton("Remove", "car" .. index) then
		scenes.removeCar(scene, index)
		selected, changed = nil, true
		return
	end
	carBuffers[car] = carBuffers[car] or im.ArrayChar(40, car.name)
	im.PushItemWidth(190)
	if im.InputText("Name", carBuffers[car], 40) then car.name, changed = ffi.string(carBuffers[car]), true end
	im.PopItemWidth()
	im.Text("%s", "Model: " .. car.model .. (type(car.config) == "string" and ", " .. (car.config:match("([^/]+)%.pc$") or "") or ""))
	im.SameLine()
	if im.SmallButton("Use the car I am in") then
		local vehicle = ownVehicle()
		local model, config = nil, nil
		if vehicle then model, config = captureLook(vehicle) end
		if model then car.model, car.config, changed = model, config, true else tellUser("Get in the car that you want to use first.", true) end
	end
	local painted = checkbox("Own colour", car.paint ~= nil)
	if painted ~= nil then car.paint, changed = painted and {1, 0.2, 0.1} or nil, true end
	if car.paint then
		im.SameLine()
		for i = 1, 3 do color[i - 1] = car.paint[i] end
		im.PushItemWidth(180)
		if im.ColorEdit3("##colour", color) then car.paint, changed = {color[0], color[1], color[2]}, true end
		im.PopItemWidth()
	end
	im.Text("Start place:")
	im.SameLine()
	if im.SmallButton("Where I aim") then
		local point, forward, up = aimOrTell()
		if point then car.position, car.forward, car.up, changed = toList(point), toList(forward), toList(up), true end
	end
	im.SameLine()
	if im.SmallButton("Where my car is") then
		local vehicle = ownVehicle()
		if vehicle then
			car.position, car.forward, car.up = SumoScenes.placeOf(vehicle)
			changed = true
		else tellUser("You are not in a car.", true) end
	end
	for i, degrees in ipairs({-15, -5, 5, 15}) do
		if i > 1 then im.SameLine() end
		if im.SmallButton((degrees > 0 and "turn +" or "turn ") .. degrees) then turn(car, degrees) end
	end
	im.Text("What it does:")
	for number, step in ipairs(car.steps) do
		im.PushID4(number)
		drawStep(car, index, number, step)
		im.PopID()
	end
	if #car.steps < scenes.MAX_STEPS and im.SmallButton("Add a step") then
		local step = scenes.newStep("drive")
		step.to = M.pointAhead(car)
		local point = M.aim()
		if point then step.to = toList(point) end
		table.insert(car.steps, step)
		changed = true
	end
end

local function drawCars()
	if im.Button("Add a car where I aim") then
		local point, forward, up = aimOrTell()
		if point then newCar(toList(point), toList(forward), toList(up)) end
	end
	hint("In the free camera (Shift+C): at the white dot in the middle of the screen, looking away from you.\nIt looks like the car you are in, or like the last car of the scene.")
	im.SameLine()
	if im.Button("Add my car") then
		local vehicle = ownVehicle()
		if vehicle then newCar(SumoScenes.placeOf(vehicle)) else tellUser("You are not in a car.", true) end
	end
	hint("A car like yours, where yours is now")
	for index, car in ipairs(scene.cars) do
		im.PushID4(index)
		if im.CollapsingHeader1(index .. ". " .. car.name .. "###car") then
			selected = index
			im.Indent()
			drawCar(index, car)
			im.Unindent()
		end
		im.PopID()
	end
end

local function drawRecordings()
	if #recordings == 0 then im.TextColored(GREY, "%s", "None on this level yet.") end
	for i, recording in ipairs(recordings) do
		if i > 15 then break end
		im.PushID4(i)
		if im.SmallButton("Open") then SumoScenes.openReplay(recording.file) end
		im.SameLine()
		im.Text("%s", recording.scene .. "  " .. recording.name:sub(1, 19))
		im.PopID()
	end
	im.Separator()
	local done, total = SumoSceneClip.progress()
	if done then
		im.ProgressBar(done / total, im.ImVec2(-1, 0), done .. " of " .. total .. " pictures")
		if im.Button("Stop the clip") then SumoSceneClip.stop() end
		return
	end
	local playing = core_replay.getState() == "playback"
	if not playing then im.TextColored(GREY, "%s", "Open a replay to make a clip of it.") return end
	local length = math.max(1, core_replay.getTotalSeconds() or 1)
	local now = core_replay.getPositionSeconds() or 0
	im.PushItemWidth(170)
	clip.from = slider("From (s)", clip.from, 0, length) or clip.from
	im.SameLine()
	if im.SmallButton("now##from") then clip.from = now end
	clip.to = slider("To (s)", clip.to, 0, length) or clip.to
	im.SameLine()
	if im.SmallButton("now##to") then clip.to = now end
	clip.fps = whole("Pictures per second", clip.fps, 5, 60) or clip.fps
	local sizes = {}
	for i, size in ipairs(SIZES) do sizes[i] = {i, size[1] .. " x " .. size[2]} end
	clip.size = choice("Size", clip.size, sizes) or clip.size
	im.PopItemWidth()
	if im.Button("Make a clip from this camera") then
		local size = SIZES[clip.size]
		local ok, problem = SumoSceneClip.start({from = clip.from, to = clip.to, fps = clip.fps, width = size[1], height = size[2], name = SumoScenes.watchedScene()})
		tellUser(not ok and problem or nil, true)
	end
	hint("Saves pictures of this piece of the replay, without this window in them.\ntools/make_clip.py makes a GIF of the folder.")
	if SumoSceneClip.folder then
		im.SameLine()
		if im.Button("Open its folder") then Engine.Platform.exploreFolder(SumoSceneClip.folder) end
	end
	if SumoSceneClip.result then im.TextColored(GREY, "%s", SumoSceneClip.result) end
end

local function drawWindow()
	im.SetNextWindowSize(im.ImVec2(540, 640), im.Cond_FirstUseEver)
	im.SetNextWindowPos(im.ImVec2(30, 120), im.Cond_FirstUseEver)
	if im.Begin("Sumo scene recorder", open) then
		drawFiles()
		im.Separator()
		drawPlay()
		if message then
			im.PushTextWrapPos(0)
			im.TextColored(message.color, "%s", message.text)
			im.PopTextWrapPos()
		end
		im.Separator()
		im.BeginDisabled(SumoScenes.isPlaying())
		if im.CollapsingHeader1("Scene") then drawSettings() end
		if im.CollapsingHeader1("Cars (" .. #scene.cars .. ")###cars", im.TreeNodeFlags_DefaultOpen) then drawCars() end
		im.EndDisabled()
		if im.CollapsingHeader1("Camera views (" .. #scene.views .. ")###views") then drawViews() end
		if im.CollapsingHeader1("Recordings and clips") then drawRecordings() end
	end
	im.End()
end

function M.toggle()
	open[0] = not open[0]
	if not open[0] then return end
	local blocked = SumoScenes.blocked()
	if blocked and not SumoScenes.isPlaying() then
		open[0] = false
		guihooks.trigger("toastrMsg", {type = "warning", title = "Scene recorder", msg = blocked})
		return
	end
	local host = SumoScenes.host()
	if not scene then use(scenes.new("New scene", host and host.shownArena()), nil) end
	if host and host.requestArenas then host.requestArenas() end
	refresh()
end

function M.playPause(record) -- the keys: play or record the scene that is in the window, or stop it
	if SumoScenes.isPlaying() then return SumoScenes.stop() end
	if scene then SumoScenes.play(scene, record) else M.toggle() end
end

function M.isOpen() return open[0] end
function M.getScene() return scene end

function M.onReplayStateChanged(state)
	if type(state) == "table" and state.state ~= M.replayState then
		M.replayState = state.state
		if open[0] then refresh() end
	end
end

function M.onPreRender()
	if not open[0] or not scene then return end
	drawWindow()
	if scene and not SumoScenes.isPlaying() and core_replay.getState() == "inactive" then drawWorld() end
end

function M.onSerialize() return {scene = scene, file = file, open = open[0]} end
function M.onDeserialized(data)
	if type(data) ~= "table" or not data.scene then return end
	local clean = scenes.clean(data.scene)
	if clean then use(clean, data.file) open[0] = data.open == true end
end

return M
