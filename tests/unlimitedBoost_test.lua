-- Tests for Client/lua/vehicle/extensions/auto/SumoUnlimitedBoost.lua with the real boost controller. Run from the repository root:
--   lua tests/unlimitedBoost_test.lua [path to another ab3.lua, like the one of the event car pack]
local V = {}
V.__index = V
function vec3(x, y, z) return setmetatable({x = x, y = y, z = z}, V) end
V.__mul = function(a, b) if type(a) == "number" then a, b = b, a end return vec3(a.x * b, a.y * b, a.z * b) end
V.__add = function(a, b) return vec3(a.x + b.x, a.y + b.y, a.z + b.z) end
function V:normalized() return self end
function V:dot() return 1 end
function clamp(x, a, b) return math.min(math.max(x, a), b) end
function deepcopy(t) local r = {} for k, value in pairs(t) do r[k] = value end return r end
local warnings = 0
function log() warnings = warnings + 1 end

local wheel = {contactMaterialID1 = 1, contactMaterialID2 = 1, nodes = {1}, node1 = 1, node2 = 2}
wheels = {wheels = {[0] = wheel, wheel, wheel, wheel}}
local engine = {torqueCurve = {1, 2}, maxTorqueRating = 1, maxPhysicalAV = 1, engineBlockNodes = {}}
powertrain = {getDevice = function(name) return name == "mainEngine" and engine or {lockTorque = 1} end}
v = {data = {nodes = {[0] = {name = "hood", cid = 0}}, refNodes = {[0] = {ref = 0, up = 1, back = 2}}}}
electrics = {values = {airspeed = 0, gearIndex = 1, brake = 0, throttle = 0, rpm = 0}}
extensions = {ui_simplePowertrainControl = {setButton = function() end}}
local played = {}
sounds = {playSoundOnceFollowNode = function(sound) played[sound] = (played[sound] or 0) + 1 end}
obj = setmetatable({
	getNodesVector = function() return vec3(0, 1, 0) end,
	calcBeamStats = function() return {total_weight = 1} end,
	getSmoothRefVelocityXYZ = function() return 0, 1, 0 end,
	inWater = function() return false end,
}, {__index = function() return function() end end})

local boost = dofile(arg[1] or "Client/lua/controller/ab3.lua")
local loaded = {ab3 = boost}
controller = {getController = function(name) return loaded[name] end}
local unlimited = dofile("Client/lua/vehicle/extensions/auto/SumoUnlimitedBoost.lua")

boost.init({engBoostStrengthBase = 0, engBoostStrengthMax = 0, physBoostStrength = 10, physBoostSpeedWidth = 25, multitank = 1,
	useTime = 1.5, chargeSlipTime = 0, chargePureMinSpeed = 11, chargePureTime = 7.5}) -- a holiday car
boost.reset()

local function run(seconds) -- returns which part of that time the flame was on
	local lit, frames = 0, seconds * 60
	for _ = 1, frames do
		boost.updateGFX(1 / 60)
		unlimited.updateGFX(1 / 60)
		boost.update(1 / 60)
		if electrics.values.ab_flamesize_1 > 0 then lit = lit + 1 end
	end
	return lit / frames
end
local function tap()
	boost.abInputDown()
	run(0.1)
	boost.abInputUp()
end

run(2)
tap()
assert(run(5) == 0, "an empty tank does not boost")

unlimited.setEnabled(true)
run(2)
played = {}
tap()
run(2)
assert(run(60) == 1, "one tap keeps boosting")
for sound, times in pairs(played) do assert(times == 1, sound .. " played " .. times .. " times") end

electrics.values.brake = 1
run(1)
assert(run(1) == 0, "the brake stops it")
electrics.values.brake = 0
run(1.5)
tap()
run(2)
assert(run(10) == 1, "it can boost again")

boost.reset()
run(2)
tap()
run(2)
assert(run(10) == 1, "it survives a reset")

unlimited.setEnabled(false)
run(3)
assert(run(5) == 0, "turned off, the tank runs out")
assert(warnings == 0)

loaded.ab3 = nil
unlimited.setEnabled(true) -- a car without boost
unlimited.updateGFX(1 / 60)
assert(warnings == 0)
loaded.ab3 = {updateGFX = function() end} -- a different ab3
unlimited.setEnabled(true)
unlimited.updateGFX(1 / 60)
assert(warnings == 1)

print("unlimitedBoost: all tests passed")
