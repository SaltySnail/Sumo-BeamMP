-- Tests for Client/lua/ge/extensions/SumoSceneEditor.lua with a window that is not drawn: every button is pressed once and
-- every field gets another value, in scenes with every kind of step. Run from the repository root:
--   nvim -l tests/sumoSceneEditor_test.lua
package.path = "Client/lua/common/?.lua;" .. package.path
local scenes = require("sumoScene")
ffi = require("ffi")

local V = {}
V.__index = V
function vec3(x, y, z) if type(x) == "table" then return vec3(x.x, x.y, x.z) end return setmetatable({x = x, y = y, z = z}, V) end
V.__add = function(a, b) return vec3(a.x + b.x, a.y + b.y, a.z + b.z) end
V.__sub = function(a, b) return vec3(a.x - b.x, a.y - b.y, a.z - b.z) end
V.__unm = function(a) return vec3(-a.x, -a.y, -a.z) end
V.__mul = function(a, k) return vec3(a.x * k, a.y * k, a.z * k) end
function V:length() return math.sqrt(self.x ^ 2 + self.y ^ 2 + self.z ^ 2) end
function V:normalized() return self * (1 / self:length()) end
function V:cross(b) return vec3(self.y * b.z - self.z * b.y, self.z * b.x - self.x * b.z, self.x * b.y - self.y * b.x) end
local function near(a, b, text) assert(math.abs(a - b) < 1e-3, (text or "") .. " " .. a .. " is not " .. b) end

-- the window: press is the label of the button that is pressed this frame, seen lists every button and field
local press, seen, fields, depth, choose = nil, {}, {}, {combo = 0, id = 0, width = 0, indent = 0, disabled = 0, window = 0, wrap = 0}, nil
local combo = nil
local function button(label) seen[label] = (seen[label] or 0) + 1 if label == press then press = nil return true end return false end
local function begin(name) return function() depth[name] = depth[name] + 1 return true end end
local function finish(name) return function() depth[name] = depth[name] - 1 assert(depth[name] >= 0, name) end end
local function field(label, pointer) fields[label] = pointer[0] if press == label and choose ~= nil then pointer[0], press = choose, nil return true end return false end
ui_imgui = setmetatable({
	ImVec2 = function(x, y) return {x, y} end, ImVec4 = function(...) return {...} end,
	BoolPtr = function(v) return {[0] = v} end, FloatPtr = function(v) return {[0] = v} end, IntPtr = function(v) return {[0] = v} end,
	ArrayFloat = function(n) return ffi.new("float[?]", n) end, ArrayChar = function(n, text) local b = ffi.new("char[?]", n) ffi.copy(b, text:sub(1, n - 1)) return b end,
	Button = button, SmallButton = button,
	Begin = begin("window"), End = finish("window"),
	BeginCombo = function(label) depth.combo = depth.combo + 1 combo = label return true end, EndCombo = finish("combo"),
	Selectable1 = function(label) return button(combo .. ">" .. label) end,
	PushID4 = begin("id"), PopID = finish("id"), PushItemWidth = begin("width"), PopItemWidth = finish("width"),
	Indent = begin("indent"), Unindent = finish("indent"), BeginDisabled = begin("disabled"), EndDisabled = finish("disabled"),
	PushTextWrapPos = begin("wrap"), PopTextWrapPos = finish("wrap"),
	SliderFloat = field, SliderInt = field, Checkbox = field,
	InputText = function(label, buffer) seen[label] = 1 if press == label then ffi.copy(buffer, choose) return true end return false end,
	ColorEdit3 = function(label, c) if press == label then c[0], c[1], c[2] = 0, 0.5, 1 return true end return false end,
	CollapsingHeader1 = function() return true end,
	TextColored = function(color, format, text) assert(color and (text == nil and not format:find("%%") or type(text) == "string"), "text") end,
	Text = function(format, text) assert(type(format) == "string" and (format ~= "%s" or type(text) == "string")) end,
	IsItemHovered = function() return true end,
}, {__index = function(_, name) return function() end end})

-- the game
local toasts, played, vehicle = {}, nil, nil
guihooks = {trigger = function(_, data) table.insert(toasts, data.msg) end}
deepcopy = scenes.copy
tableSize = function(t) local n = 0 for _ in pairs(t) do n = n + 1 end return n end
tableKeys = function(t) local keys = {} for key in pairs(t) do table.insert(keys, key) end return keys end
getPlayerVehicle = function() return vehicle end
commands = {isFreeCamera = function() return true end}
core_camera = {getPosition = function() return vec3(0, 0, 10) end, getForward = function() return vec3(0, 0.8, -0.6) end, getFovDeg = function() return 50 end}
local slope = 0 -- how much the ground goes up per m to the north
castRayStatic = function(from, direction, distance)
	local down = direction.y * slope - direction.z
	local d = (from.z - from.y * slope) / down
	return d > 0 and math.min(d, distance) or distance
end
Point2F, ColorF, ColorI, String = function() return {} end, function(...) return {...} end, function() return {} end, tostring
local drawn = 0
debugDrawer = setmetatable({}, {__index = function() return function() drawn = drawn + 1 end end})
Engine = {Platform = {exploreFolder = function() end}}
local replay = "inactive"
core_replay = {getState = function() return replay end, getTotalSeconds = function() return 12 end, getPositionSeconds = function() return 3 end}
createVehiclePaint, validateVehiclePaint, stringToTable = function(c) return {baseColor = c} end, function() end, function() return {} end
core_vehicle_manager = {getVehicleData = function() return {config = {partsTree = {}, vars = {a = 1}}} end}
core_vehicle_partmgmt = {partsTreeToPartsMap = function() return {engine = "big"} end}
local recorded = false
local shownView
local blocked, saved, clipped, opened, playing = nil, {}, nil, nil, false
local host = {arenas = function() return {Grid = {name = "Grid", goals = {{x = 1, y = 2, z = 3}, {x = 5, y = 6, z = 7}}}, Yard = {name = "Yard"}} end, shownArena = function() return "Grid" end}
SumoScenes = {
	list = function() return {{name = "Mine", file = "/settings/sumoScenes/Mine.json"}, {name = "Crash", file = "/sumoScenes/Crash.json", example = true}} end,
	recordings = function() return {{file = "replays/a.rpl", scene = "Crash", name = "2026-12-29_14-59-56 x"}} end,
	load = function(file) return file:find("Crash") and scenes.new("Crash", "Yard") or nil, "broken file" end,
	save = function(scene) local clean, problem = scenes.clean(scene) if not clean then return nil, problem end table.insert(saved, clean) return "/settings/sumoScenes/" .. clean.name .. ".json" end,
	exists = function(name) return name == "Mine" end, remove = function(file) table.insert(saved, "removed " .. file) end,
	blocked = function() return blocked end, isPlaying = function() return playing end, carCount = function() return 2 end, clear = function() played = "clear" end,
	getStatus = function() return {text = "busy", kind = "info", progress = 0.5} end, play = function(scene, record) played, recorded = scene, record == true return true end, isRecording = function() return recorded end, stop = function() played = "stop" end,
	showView = function(view) shownView = view end,
	host = function() return host end, isOurCar = function() return false end, openReplay = function(file) opened = file end, watchedScene = function() return "Crash" end,
	placeOf = function() return {7, 8, 9}, {1, 0, 0}, {0, 0, 1} end,
}
SumoSceneClip = {progress = function() end, start = function(options) clipped = options return false, "too long" end, folder = "/x/", result = "done"}

local editor = dofile("Client/lua/ge/extensions/SumoSceneEditor.lua")
local function frame(label, value)
	press, choose, seen, fields = label, value, {}, {}
	editor.onPreRender()
	press = nil
	for name, count in pairs(depth) do assert(count == 0, name .. " is not closed after " .. tostring(label)) end
	assert(label == nil or seen[label] or fields[label] ~= nil or value, "there is no '" .. tostring(label) .. "'")
end

-- only for those who may
blocked = "Only admins"
editor.toggle()
assert(not editor.isOpen() and toasts[1] == "Only admins")
blocked = nil
frame() -- closed: draws nothing
assert(next(seen) == nil)
editor.toggle()
frame()
local scene = editor.getScene()
assert(scene.arena == "Grid" and #scene.cars == 0, "starts with the arena that is shown")

-- a car where the camera looks: on the ground, looking the same way, on a slope as well
frame("Add a car where I aim")
local car = scene.cars[1]
near(car.position[2], 10 / 0.6 * 0.8, "place") near(car.position[3], 0, "ground") near(car.forward[2], 1, "heading") near(car.up[3], 1, "up")
assert(car.model == "covet")
slope = 0.2
frame("Where I aim")
near(car.forward[3] / car.forward[2], 0.2, "slope") near(car.up[2] / car.up[3], -0.2, "slope")
slope = 0
frame("Where my car is") -- not in a car
near(car.forward[1], 0)
vehicle = {getID = function() return 5 end, getJBeamFilename = function() return "bx" end, getColorFTable = function() return {{r = 1, g = 0, b = 0, a = 1}} end, getField = function() return "" end}
frame("Where my car is")
assert(car.position[1] == 7 and car.forward[1] == 1)
frame("turn +15")
near(car.forward[1], math.cos(math.rad(15))) near(car.forward[2], -math.sin(math.rad(15)), "to the right")
frame("Use the car I am in")
assert(car.model == "bx" and car.config.parts.engine == "big" and #car.config.paints == 1)
frame("Add my car")
assert(#scene.cars == 2 and scene.cars[2].model == "bx")
frame("Own colour", true)
assert(car.paint)

-- steps of every kind, with all their fields
table.remove(scene.cars)
frame("Add a step")
assert(car.steps[1]["do"] == "drive" and car.steps[1].to)
frame("Copy")
assert(#scene.cars == 2 and scene.cars[2].name == "Car 2")
scene.cars[2].steps = {}
for i, kind in ipairs(scenes.STEP_ORDER) do
	frame("1##kind>" .. scenes.STEPS[kind].label .. "##" .. i)
	assert(car.steps[1]["do"] == kind, kind)
	frame()
	for _, f in ipairs(scenes.STEPS[kind].fields) do
		assert(fields[f[2]] ~= nil, kind .. " shows " .. f[1])
		frame(f[2], 1e9)
		assert(car.steps[1][f[1]] == f[5], "at most")
	end
	scene.goal = 1
	assert(scenes.clean(scene), kind .. " is a scene that can be saved")
	if scenes.STEPS[kind].boost then
		frame("Boost>Boost when close##3")
		assert(car.steps[1].boost == "near")
	end
end
frame("1##kind>Ram another car##4")
frame("Which car>2. Car 2##2")
assert(car.steps[1].car == 2)
frame("Add a step") frame("up") frame("remove")
drawn = 0
frame()
assert(drawn > 6, "the cars are drawn in the world")
playing = true drawn = 0
frame("Stop")
assert(played == "stop" and drawn == 0, "nothing is drawn in the recording")
playing = false

-- views for the camera
frame("Add a view from here") frame("Add a view from here")
assert(#scene.views == 2 and scene.views[1].position[3] == 10 and scene.views[1].fov == 50 and math.abs(scene.views[1].forward[2] - 0.8) < 1e-6)
frame("View 2")
assert(shownView == scene.views[2])
frame("remove")
frame("Go to the first view when the scene starts", false) frame("Unlimited boost for these cars", false)
assert(scene.startView == false and scene.unlimitedBoost == false)

-- files
frame("##name", "Mine")
frame("Save##save") -- replaces another scene: asks first
assert(#saved == 0)
frame("Sure? Click again##save")
assert(saved[1].name == "Mine")
frame("Save")
assert(#saved == 2, "it is that scene now")
frame("##load>Crash  (example)##2")
assert(editor.getScene().name == "Crash" and editor.getScene().arena == "Yard")
frame("##load>Mine##1")
assert(editor.getScene().name == "Crash", "a broken file changes nothing")
frame("Play")
assert(played == editor.getScene() and not recorded)
frame("Record")
assert(played == editor.getScene() and recorded)
playing, played = true, nil
frame("Stop recording")
assert(played == "stop")
playing = false
frame("Remove the cars")
assert(played == "clear")
frame("Open")
assert(opened == "replays/a.rpl")

-- clips
replay = "playback"
frame("now##from") frame("To (s)", 9) frame("Size>1280 x 720##3")
frame("Make a clip from this camera")
assert(clipped.from == 3 and clipped.to == 9 and clipped.width == 1280 and clipped.name == "Crash")
frame("New##new") frame("Sure? Click again##new")
assert(editor.getScene().name == "New scene")
editor.playPause()
assert(played == editor.getScene() and not recorded)
editor.playPause(true)
assert(recorded)
print("sumoSceneEditor_test OK")
