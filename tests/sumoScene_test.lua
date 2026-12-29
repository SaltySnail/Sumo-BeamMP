-- Tests for Client/lua/common/sumoScene.lua, the data of the scene recorder. Run from the repository root:
--   nvim -l tests/sumoScene_test.lua
local scenes = dofile("Client/lua/common/sumoScene.lua")

local function car(steps, extra)
	local result = {model = "covet", position = {1, 2, 3}, forward = {0, 2, 0}, steps = steps or {}}
	for key, value in pairs(extra or {}) do result[key] = value end
	return result
end
local function fails(scene, expected)
	local result, problem = scenes.clean(scene)
	assert(result == nil and problem:find(expected, 1, true), "expected '" .. expected .. "', got " .. tostring(problem))
end

-- every kind of step is complete
local count = 0
for kind in pairs(scenes.STEPS) do count = count + 1 assert(scenes.newStep(kind)["do"] == kind) end
assert(count == #scenes.STEP_ORDER, "every step is in the menu")
for _, kind in ipairs(scenes.STEP_ORDER) do assert(scenes.STEPS[kind], kind) end
assert(scenes.newStep("fly") == nil)

-- what is not in the file gets its default, what is unknown goes, what is out of range is limited
local clean = assert(scenes.clean({name = " Crash: 1/2 ", hack = 1, length = 9999, arena = "../x", cars = {
	car({{["do"] = "ram", car = 2, speed = -5, boost = "near"}}, {paint = {2, 0.5, -1}, config = "vehicles/covet/holiday sumo.pc"}),
	car({{["do"] = "drive", to = {1, 2, 3}, boost = "?"}}, {config = "../../secret"}),
}}))
assert(clean.name == "Crash 12" and clean.hack == nil and clean.length == 300 and clean.arena == "" and clean.leadIn == 1 and clean.openReplay)
assert(clean.cars[1].forward[2] == 1 and clean.cars[1].name == "covet" and clean.cars[1].config == "vehicles/covet/holiday sumo.pc")
assert(clean.cars[1].paint[1] == 1 and clean.cars[1].paint[3] == 0)
assert(clean.cars[1].steps[1].speed == 5 and clean.cars[1].steps[1].boost == "near" and clean.cars[1].steps[1].near == 25)
assert(clean.unlimitedBoost and clean.startView and #clean.views == 0 and clean.cars[1].steps[1].hold == 1.5)
local viewed = assert(scenes.clean({name = "a", unlimitedBoost = false, views = {{position = {1, 2, 3}, forward = {0, 0, -5}, fov = 500}, "x", {fov = 3}}}))
assert(not viewed.unlimitedBoost and #viewed.views == 1 and viewed.views[1].forward[3] == -1 and viewed.views[1].fov == 120)
assert(clean.cars[2].config == nil and clean.cars[2].steps[1].boost == "none")
local again = assert(scenes.clean(clean))
assert(vim.deep_equal(again, clean), "cleaning twice changes nothing")
assert(again.cars[1] ~= clean.cars[1], "and gives a copy")

-- files that are wrong say what is wrong
fails("x", "not a scene")
fails({name = "../"}, "no name")
fails({name = "a", format = 99}, "newer version")
fails({name = "a", cars = {{model = "x/../y", position = {1, 2, 3}}}}, "Car 1 has no valid model")
fails({name = "a", cars = {{model = "x", position = {1, 2, 0 / 0}}}}, "Car 1 has no place")
fails({name = "a", cars = {car({{["do"] = "ram", car = 1}})}}, "step 1 rams a car that is not there")
fails({name = "a", cars = {car({{["do"] = "wait"}, {["do"] = "drive"}})}}, "step 2 has no point")
fails({name = "a", cars = {car({{["do"] = "dance"}})}}, "something unknown")
local many = {name = "a", cars = {}}
for i = 1, scenes.MAX_CARS + 1 do many.cars[i] = car() end
fails(many, "more than")

-- why a scene can't be played
local new = scenes.new()
assert(scenes.problem(new):find("Add a car"))
new = scenes.clean({name = "a", cars = {car({{["do"] = "goal"}})}})
assert(scenes.problem(new):find("no goal"))
new.goal = 1
assert(scenes.problem(new) == nil)
new = scenes.clean({name = "a", cars = {car({{["do"] = "ram"}})}})
assert(scenes.problem(new):find("no other car"))

-- removing and copying cars keeps who rams whom
new = scenes.clean({name = "a", cars = {car(), car({{["do"] = "ram", car = 3}}), car({{["do"] = "ram", car = 1}})}})
scenes.removeCar(new, 1)
assert(new.cars[1].steps[1].car == 2 and new.cars[2].steps[1].car == 0)
local twin = scenes.copyCar(new, 1)
twin.position[1] = 50
assert(#new.cars == 3 and new.cars[1].position[1] == 1 and twin.steps[1].car == 2)
assert(scenes.clean(new))

-- a car is used again only when it looks the same
local a, b = car(nil, {config = {parts = {x = 1, y = 2}}}), car(nil, {config = {parts = {y = 2, x = 1}}, position = {9, 9, 9}})
assert(scenes.look(a) == scenes.look(b))
b.paint = {1, 0, 0}
assert(scenes.look(a) ~= scenes.look(b))
print("sumoScene_test OK")
