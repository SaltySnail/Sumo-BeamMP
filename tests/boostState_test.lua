-- Tests for Client/lua/vehicle/extensions/auto/SumoBoostState.lua with the real boost controller and the settings of the
-- real cars. Run from the repository root:
--   texlua tests/boostState_test.lua [path to another ab3.lua, like the one of the event car pack]
local AB3 = arg[1] or "Client/lua/controller/ab3.lua"
local DT = 1 / 50

local function readSettings(path)
	local file = assert(io.open(path))
	local text = file:read("*a"):gsub("//[^\n]*", "")
	file:close()
	local settings = assert(text:match('"ab3",%s*(%b{})'), "no ab3 settings in " .. path)
	settings = settings:gsub('"([%w]+)"%s*:', ",%1="):gsub("{%s*,", "{"):gsub(",[%s,]*,", ",") -- jbeam commas are optional
	return assert(load("return " .. settings))()
end

-- Just enough of the game for the controller and the extension. ab3Settings: nil for a car without boost.
local function newCar(ab3Settings, nitrous, glowMaterials)
	local car = {speed = 0, slip = 0, air = false, sent = 0, buttons = {}, warnings = 0}
	local vec = {}
	vec.__index = vec
	local function v3(x, y, z) return setmetatable({x = x, y = y, z = z}, vec) end
	vec.normalized = function(a) return a end
	vec.dot = function(a, b) return a.x * b.x + a.y * b.y + a.z * b.z end
	vec.__mul = function(a, b) return type(b) == "number" and v3(a.x * b, a.y * b, a.z * b) or v3(a * b.x, a * b.y, a * b.z) end
	vec.__add = function(a, b) return v3(a.x + b.x, a.y + b.y, a.z + b.z) end
	local function wheel(i) return {node1 = i, node2 = i, nodes = {}, contactMaterialID1 = -1, contactMaterialID2 = -1} end
	local wheels = {[0] = wheel(0), wheel(1), wheel(2), wheel(3)}
	local env = setmetatable({}, {__index = _G})
	env.vec3 = v3
	env.clamp = function(x, low, high) return math.min(math.max(x, low), high) end
	env.deepcopy = function(t) local c = {} for k, v in pairs(t) do c[k] = v end return c end
	env.log = function() car.warnings = car.warnings + 1 end
	env.wheels = {wheels = wheels}
	env.playerInfo = {firstPlayerSeated = true}
	car.seat = env.playerInfo
	local engine = {torqueCurve = {100, 100}, maxTorqueRating = 1, maxPhysicalAV = 1, applyRevLimiter = function() end, engineBlockNodes = {},
		nitrousOxideInjection = nitrous}
	env.powertrain = {getDevice = function(name) return name == "mainEngine" and engine or name == "gearbox" and {lockTorque = 100} or nil end}
	env.v = {data = {nodes = {[0] = {name = "hood", cid = 0}}, refNodes = {[0] = {ref = 0, up = 1, back = 2}},
		_materials = {triggers = glowMaterials or {}}}}
	env.electrics = {values = {gearIndex = 1, brake = 0, throttle = 1, rpm = 1000}}
	car.pedals = env.electrics.values
	env.beamstate = {breakAllBreakgroups = function() end}
	env.sounds = {playSoundOnceFollowNode = function() end}
	env.extensions = {ui_simplePowertrainControl = {setButton = function(id, _, _, _, _, _, remove) car.buttons[id] = not remove or nil end}}
	car.setButton = function(id) env.extensions.ui_simplePowertrainControl.setButton(id, "", "", "", 1) end
	env.jsonEncode = function(state)
		car.state = state
		local function text(t)
			if type(t) ~= "table" then return tostring(t) end
			local keys, parts = {}, {}
			for k in pairs(t) do table.insert(keys, k) end
			table.sort(keys, function(a, b) return tostring(a) < tostring(b) end)
			for _, k in ipairs(keys) do table.insert(parts, k .. "=" .. text(t[k])) end
			return "{" .. table.concat(parts, ",") .. "}"
		end
		return text(state)
	end
	env.obj = setmetatable({
		getID = function() return 7 end,
		getNodesVector = function(_, a) return a == 2 and v3(0, 1, 0) or v3(0, 0, 1) end,
		getSmoothRefVelocityXYZ = function() return math.sin(math.rad(car.slip)), math.cos(math.rad(car.slip)), 0 end,
		calcBeamStats = function() return {total_weight = 1000} end,
		inWater = function() return false end,
		queueGameEngineLua = function(_, command) car.sent, car.command = car.sent + 1, command end
	}, {__index = function() return function() return 0 end end})

	local loaded = {}
	env.controller = {
		getController = function(name) return loaded[name] end,
		getControllersByType = function() return nitrous and {{name = "nitrousOxideInjection"}} or {} end
	}
	if ab3Settings then
		loaded.ab3 = assert(loadfile(AB3, "t", env))()
		loaded.ab3.init(ab3Settings)
		loaded.ab3.reset()
	end
	car.ab3, car.loaded = loaded.ab3, loaded
	car.extension = assert(loadfile("Client/lua/vehicle/extensions/auto/SumoBoostState.lua", "t", env))()

	function car.run(seconds, button, onFrame) -- button: true or false to press or release it, nil leaves it
		if button == true then car.ab3.abInputDown() elseif button == false then car.ab3.abInputUp() end
		for _ = 1, math.floor(seconds / DT + 0.5) do
			env.electrics.values.airspeed = car.speed
			for i = 0, 3 do wheels[i].contactMaterialID1 = car.air and -1 or 1 end
			if car.ab3 and car.ab3.updateGFX then car.ab3.updateGFX(DT) end
			car.extension.updateGFX(DT)
			if onFrame then onFrame(car.state) end
		end
		return car.state
	end
	return car
end

local function near(a, b, slack) assert(math.abs(a - b) <= (slack or 0.02), a .. " is not about " .. b) end
local function sum(cells) local total = 0 for _, level in ipairs(cells) do total = total + level end return total end

-- One shot: the holiday cars
do
	local settings = readSettings("Client/vehicles/covet/boostfx.jbeam")
	local car = newCar(settings)
	local state = car.run(2)
	assert(state.kind == "tank" and state.charges == 1 and #state.cells == 1)
	assert(state.status == "charging" and not state.charging and state.cells[1] == 0, "standing still doesn't charge")
	assert(state.how.drive == 40, "11 m/s is 39.6 km/h")
	assert(state.how.jump and not state.how.drift and not state.how.brake, "airtime charges too, that is ab3's default")
	car.speed = 12
	state = car.run(settings.chargePureTime / 2)
	near(state.cells[1], 0.5)
	assert(state.status == "charging" and state.charging)
	car.speed = 0
	assert(not car.run(1).charging)
	car.run(0.2, true)
	assert(car.run(1, false).status == "charging", "half full does nothing")
	car.speed = 12
	state = car.run(settings.chargePureTime / 2 + 0.5)
	assert(state.status == "ready" and state.cells[1] == 1)
	assert(car.run(0.1, true).status == "boosting", "from the moment of the press")
	car.run(0.4 + settings.useTime / 2, false)
	near(car.state.cells[1], 0.5, 0.1)
	assert(car.run(settings.useTime).status == "charging")

	-- the button of the game is gone, others stay
	assert(car.buttons.ab_controller == nil)
	car.setButton("ab_controller")
	car.setButton("4wd")
	assert(car.buttons.ab_controller == nil and car.buttons["4wd"])
	assert(car.command:find("SumoBoostBar.onState(7, ", 1, true))
end

-- Burn, without and with a minimum
do
	local car = newCar({multitank = 0, burnTax = 0.2, chargePureTime = 20, chargePureMinSpeed = 5, chargeSlipTime = 0, chargeAirTime = 2, useTime = 5})
	car.speed = 10
	local state = car.run(3)
	assert(state.charges == 0 and state.mark == 0.2 and state.status == "charging")
	assert(state.how.drive == 18 and state.how.jump)
	assert(car.run(2).status == "ready", "over the mark")
	car.run(8)
	car.run(0.1, true)
	assert(car.run(0.6).status == "boosting")
	car.pedals.brake = 1
	state = car.run(0.1, false)
	assert(state.cells[1] < 0.05 and state.status == "charging", "braking throws it away")

	local old = newCar(readSettings("Server/Sumo/Data/vehicles/covet/boostfx.jbeam"))
	old.speed, old.slip = 10, 45
	state = old.run(3)
	assert(state.how.drift and state.how.jump and not state.how.drive and not state.mark and state.status == "ready")
end

-- Three charges: the space cars
do
	local settings = readSettings("Client/vehicles/sbr/spaceboostfx.jbeam")
	local car = newCar(settings)
	local state = car.run(2)
	assert(state.charges == 3 and #state.cells == 3 and state.super)
	assert(state.cells[1] == 1 and state.cells[3] == 0 and state.status == "ready", "starts with one")
	near(state.cells[2], 0.05)
	car.run(0.1, true)
	car.run(0.4 + settings.useTime / 2, false)
	near(sum(car.state.cells), 0.55, 0.12)
	state = car.run(settings.useTime)
	near(state.cells[1], 0.05)
	assert(state.status == "charging", "no full charge left")

	car.air = true
	state = car.run(settings.chargeAirTime * 3 + 1)
	assert(sum(state.cells) == 3 and state.status == "ready")
	car.air = false
	-- one of three: never a jump in the total while it burns
	local last = 3
	car.run(0.1, true)
	car.run(settings.useTime + 1, false, function(now)
		local total = sum(now.cells)
		assert(total <= last + 0.001 and total > last - 0.15, "jumped from " .. last .. " to " .. total)
		last = total
	end)
	assert(last == 2, "two left, not " .. last)

	-- double tap: all at once
	car.run(1)
	car.run(0.1, true) car.run(0.1, false) car.run(0.1, true)
	near(sum(car.state.cells), 2, 0.05)
	car.run(0.3 + settings.useTime / 3, false)
	assert(car.state.status == "boosting" and sum(car.state.cells) < 1.5)
	assert(sum(car.run(settings.useTime).cells) == 0)
end

-- Overheat: the haunted cars
do
	local settings = readSettings("Client/vehicles/bastion/hauntedboostfx.jbeam")
	local safe = settings.useTime / (settings.useTime + settings.critTime)
	local car = newCar(settings)
	local state = car.run(4)
	assert(state.kind == "overheat" and state.status == "ready" and state.cells[1] == 0)
	near(state.danger, safe, 0.001)
	state = car.run(settings.delayTime + settings.useTime / 2, true)
	near(state.cells[1], safe / 2, 0.03)
	assert(state.status == "boosting" and not state.timeLeft)
	state = car.run(settings.useTime / 2 + settings.critTime / 2)
	assert(state.status == "critical" and state.cells[1] > safe)
	near(state.timeLeft, settings.critTime / 2, 0.2)
	state = car.run(0.5, false)
	assert(state.status == "cooldown" and state.timeLeft > 2 and state.cells[1] <= safe)
	assert(car.run(settings.critLockoutTime).status == "ready", "usable while still warm")
	state = car.run(settings.useTime + settings.critTime + 1, true)
	assert(state.status == "broken" and state.cells[1] == 1)
	car.ab3.abInputUp()
	car.ab3.reset()
	assert(car.run(4).status == "ready", "repaired")
end

-- The game's nitrous
do
	local level = 1
	local nitrous = {isExisting = true, isArmed = false, isActive = false, getTankRatio = function() return level end}
	local car = newCar(nil, nitrous)
	assert(car.run(1).kind == "nitrous" and car.state.status == "off")
	nitrous.isArmed = true
	assert(car.run(0.1).status == "armed")
	nitrous.isActive, level = true, 0.4
	assert(car.run(0.1).status == "boosting" and car.state.cells[1] == 0.4)
	nitrous.isActive, level = false, 0
	assert(car.run(0.1).status == "empty")
	car.setButton("nitrousOxideInjection")
	assert(car.buttons.nitrousOxideInjection == nil)
	assert(newCar(nil, {isExisting = false}).run(1) == nil)
end

-- Sending: once a second without changes, not at all from a car nobody sits in
do
	local car = newCar(readSettings("Client/vehicles/bastion/hauntedboostfx.jbeam"))
	car.run(5)
	car.sent = 0
	car.run(10)
	assert(car.sent >= 9 and car.sent <= 11, car.sent .. " messages in 10 s")
	car.sent = 0
	car.run(3, true)
	assert(car.sent <= 61, "at most 20 a second")
	car.run(2, false)
	car.sent = 0
	car.seat.firstPlayerSeated = false
	car.run(3)
	assert(car.sent == 0)
	car.seat.firstPlayerSeated = true
	car.run(0.1)
	assert(car.sent > 0, "right away after getting in")
end

-- The color of the flames on the car, from the material its config lights them with
do
	local settings = readSettings("Client/vehicles/sbr/spaceboostfx.jbeam")
	local function flameOf(...)
		local triggers = {{orgMat = "sbr_lights", on = "sbr_lights_on"}}
		for _, material in ipairs({...}) do table.insert(triggers, {orgMat = "mat_ab_1a", off = "invis", on = material}) end
		return newCar(settings, nil, triggers).run(0.2).flame
	end
	assert(flameOf("mat_ab_cyanzap") == "cyan")
	assert(flameOf("mat_ab_deepbluefire") == "deepblue")
	assert(flameOf("mat_ab_slot1zap") == "slot1" and flameOf("mat_ab_heat") == "heat")
	assert(flameOf() == nil and flameOf("my_own_flame") == nil, "unknown: the gauge has a color of its own")
end

-- A Meme Pack car (controller/sumoMemeBoost.lua) tells the gauge the name of its boost
do
	local settings = readSettings("Client/vehicles/sbr/spaceboostfx.jbeam")
	local car = newCar(settings)
	car.loaded.sumoMemeBoost = {getName = function() return "Turbo Sneeze" end}
	assert(car.run(0.2).meme == "Turbo Sneeze")
	assert(newCar(settings).run(0.2).meme == nil, "other cars have no name for it")
end

-- No boost, and an ab3 that can't be read: no bar, and that one keeps its own button
do
	local car = newCar()
	car.run(0.1)
	assert(car.command:find('"null"', 1, true))
	local other = newCar()
	other.loaded.ab3 = {updateGFX = function() end}
	other.run(0.1)
	other.setButton("ab_controller")
	assert(other.command:find('"null"', 1, true) and other.buttons.ab_controller and other.warnings == 1)
end

print("boostState: all tests passed")
