-- Tests for the Meme Pack boosts: Client/lua/controller/sumoMemeBoost.lua with the real boost controller, and
-- Client/lua/ge/extensions/SumoMemeBoost.lua with a fake game. Run from the repository root:
--   nvim -l tests/memeBoost_test.lua
local json = assert(vim and vim.json, "run with nvim -l")
jsonEncode, jsonDecode = json.encode, json.decode

-- Vehicle side ------------------------------------------------------------------------------------------------------
local V = {}
V.__index = V
function vec3(x, y, z) return setmetatable({x = x or 0, y = y or 0, z = z or 0}, V) end
V.__mul = function(a, b) if type(a) == "number" then a, b = b, a end return vec3(a.x * b, a.y * b, a.z * b) end
V.__add = function(a, b) return vec3(a.x + b.x, a.y + b.y, a.z + b.z) end
V.__sub = function(a, b) return vec3(a.x - b.x, a.y - b.y, a.z - b.z) end
function V:normalized() return self end
function V:dot() return 1 end
function V:distance(b) return math.sqrt((self.x - b.x) ^ 2 + (self.y - b.y) ^ 2 + (self.z - b.z) ^ 2) end
function clamp(x, a, b) return math.min(math.max(x, a), b) end
function deepcopy(t) local r = {} for k, value in pairs(t) do r[k] = value end return r end
local logged = {}
function log(level, source, message) table.insert(logged, {level, source, message}) end

local wheel = {contactMaterialID1 = 1, contactMaterialID2 = 1, nodes = {1}, node1 = 1, node2 = 2}
wheels = {wheels = {[0] = wheel, wheel, wheel, wheel}}
local engine = {torqueCurve = {1, 2}, maxTorqueRating = 1, maxPhysicalAV = 1, engineBlockNodes = {}}
powertrain = {getDevice = function(name) return name == "mainEngine" and engine or {lockTorque = 1} end}
v = {data = {nodes = {[0] = {name = "hood", cid = 0}}, refNodes = {[0] = {ref = 0, up = 1, back = 2}}}}
electrics = {values = {airspeed = 0, gearIndex = 1, brake = 0, throttle = 0, rpm = 0}}
extensions = {ui_simplePowertrainControl = {setButton = function() end}}
sounds = {playSoundOnceFollowNode = function() end}
local toEngine = {}
obj = setmetatable({
	getNodesVector = function() return vec3(0, 1, 0) end,
	calcBeamStats = function() return {total_weight = 1} end,
	getSmoothRefVelocityXYZ = function() return 0, 1, 0 end,
	inWater = function() return false end,
	getID = function() return 7 end,
	queueGameEngineLua = function(_, code) table.insert(toEngine, code) end,
}, {__index = function() return function() end end})

local boost = dofile("Client/lua/controller/ab3.lua")
local loaded = {ab3 = boost}
controller = {getController = function(name) return loaded[name] end}
local meme = dofile("Client/lua/controller/sumoMemeBoost.lua")
loaded.sumoMemeBoost = meme

-- one honk, refills in 2 s while standing still
boost.init({engBoostStrengthBase = 0, engBoostStrengthMax = 0, physBoostStrength = 0, multitank = 1, useTime = 0.4,
	delayTime = 0.1, minUseTime = 0.2, startingPercent = 1, chargeSlipTime = 0, chargeAirTime = 0, chargePureTime = 2, chargePureMinSpeed = -1})
boost.reset()
meme.init({kind = "honk", shove = 8, radius = 9, push = "nonsense"})
meme.reset()

local function run(seconds)
	for _ = 1, math.floor(seconds * 60) do
		boost.updateGFX(1 / 60)
		meme.updateGFX(1 / 60)
		boost.update(1 / 60)
	end
end
local function messages() -- what reached the engine Lua, decoded
	local list = {}
	for _, code in ipairs(toEngine) do
		local id, data = code:match('SumoMemeBoost%.onFired%((%d+), (".*")%) end$')
		assert(id == "7", "the car's own id: " .. code)
		table.insert(list, json.decode(assert(load("return " .. data))()))
	end
	toEngine = {}
	return list
end

run(0.5)
assert(#messages() == 0, "nothing without the key")
boost.abInputDown()
run(1)
boost.abInputUp()
local sent = messages()
assert(#sent == 1, "one boost while the key is held, got " .. #sent)
assert(sent[1].kind == "honk" and sent[1].shove == 8 and sent[1].radius == 9 and sent[1].push == 0, "the jbeam settings")
assert(meme.getName() == "Horn of Doom", "the name for the gauge")
boost.abInputDown()
run(0.3)
boost.abInputUp()
run(0.5)
assert(#messages() == 0, "an empty tank does not fire")
run(3)
boost.abInputDown()
run(0.2)
boost.abInputUp()
run(0.5)
assert(#messages() == 1, "fires again once refilled")

electrics.values.gearIndex = -1
run(3)
boost.abInputDown()
run(0.2)
boost.abInputUp()
assert(messages()[1].reverse == true, "tells it is reversing")
electrics.values.gearIndex = 1

meme.init({kind = "rocketship"})
assert(logged[#logged][1] == "E", "an unknown kind is an error")
run(3)
boost.abInputDown()
run(0.3)
assert(#messages() == 0 and meme.getName() == nil, "and does nothing")
boost.abInputUp()

loaded.ab3 = nil
meme.init({kind = "boing", hop = 8})
run(0.1)
assert(logged[#logged][1] == "W", "a car without ab3 gets a warning, no error")

-- Engine side -------------------------------------------------------------------------------------------------------
local cars = {}
local function newCar(id, x, y, z, extra)
	local car = {id = id, pos = vec3(x, y, z), vel = vec3(0, 0, 0), active = true, model = "covet", dir = vec3(0, 1, 0), commands = {}}
	for k, value in pairs(extra or {}) do car[k] = value end
	function car:getID() return self.id end
	function car:getPosition() return vec3(self.pos.x, self.pos.y, self.pos.z) end
	function car:getVelocity() return vec3(self.vel.x, self.vel.y, self.vel.z) end
	function car:getDirectionVector() return self.dir end
	function car:getActive() return self.active end
	function car:getJBeamFilename() return self.model end
	function car:getRefNodeId() return 0 end
	function car:applyClusterVelocityScaleAdd(_, scale, vx, vy, vz)
		assert(scale == 1, "keeps the velocity it had")
		self.vel = vec3(self.vel.x + vx, self.vel.y + vy, self.vel.z + vz)
	end
	function car:queueLuaCommand(code) table.insert(self.commands, code) end
	cars[id] = car
	return car
end
local order = {}
be = {
	getObjectByID = function(_, id) return cars[id] end,
	getObjectCount = function() return #order end,
	getObject = function(_, i) return cars[order[i + 1]] end,
}
local drawn = 0
debugDrawer = {drawTextAdvanced = function() drawn = drawn + 1 end, drawLine = function() end}
function ColorF() return {} end
function ColorI() return {} end
function String(s) return s end
local serverSent = {}
TriggerServerEvent = function(name, data) table.insert(serverSent, {name, json.decode(data)}) end
local handlers = {}
AddEventHandler = function(name, fn) handlers[name] = fn end

local M = dofile("Client/lua/ge/extensions/SumoMemeBoost.lua")
assert(handlers.sumoMemeBoost == M.onReceived, "listens to the server")

-- pure parts
local c = M.clean({kind = "honk", shove = 99, radius = -3, hop = "x", reverse = "yes"})
assert(c.shove == 12 and c.radius == 0 and c.hop == 0 and c.reverse == false, "settings within the limits")
assert(M.clean({kind = "nuke"}) == nil and M.clean("honk") == nil, "only known kinds")
assert(M.shoveSpeed(0, 8, 9, 1500) == 8, "point blank, normal car")
assert(math.abs(M.shoveSpeed(4.5, 8, 9, 1500) - 4) < 1e-9, "half the reach, half the shove")
assert(M.shoveSpeed(9, 8, 9, 1500) == 0 and M.shoveSpeed(20, 8, 9, 1500) == 0, "nothing at or past the reach")
assert(M.shoveSpeed(0, 8, 9, 750) > M.shoveSpeed(0, 8, 9, 1500) and M.shoveSpeed(0, 8, 9, 3000) < M.shoveSpeed(0, 8, 9, 1500), "light cars fly, heavy cars don't")
assert(math.abs(M.shoveSpeed(0, 8, 9, 100000) - 8 * M.MASS_FACTOR_MIN) < 1e-9, "even a truck moves a bit")
assert(math.abs(M.shoveSpeed(0, 12, 9, 10) - 12 * M.MASS_FACTOR_MAX) < 1e-9, "the lightest car has a limit too")
assert(M.shoveSpeed(0, 0 / 0, 9, 1500) == 0 and M.shoveSpeed(0, 8, 0, 1500) == 0, "no NaN, no zero radius")
local x, y, z = M.shoveVelocity(vec3(0, 0, 0), vec3(3, 4, 0), 10, 10, 1500)
assert(math.abs(x - 3) < 1e-9 and math.abs(y - 4) < 1e-9 and z == M.SHOVE_LIFT, "away from the shockwave")
x, y = M.shoveVelocity(vec3(0, 0, 0), vec3(0, 0, 1), 10, 10, 1500)
assert(x and y, "a car right on top still gets out")
assert(M.shoveVelocity(vec3(0, 0, 0), vec3(0, 0, 0), 10, 100, 1500) and select(1, M.shoveVelocity(vec3(0, 0, 0), vec3(20, 0, 0), 12, 100, 1500)) == nil,
	"the radius has a limit")
assert(M.decode("not json") == nil and M.decode('{"k":"nuke","x":1,"y":2,"z":3}') == nil and M.decode('{"k":"honk","x":1,"y":2}') == nil, "bad messages")
local d = M.decode('{"k":"honk","v":"1-0","x":1,"y":2,"z":3,"s":50,"r":50}')
assert(d.s == 12 and d.r == 14 and d.v == "1-0", "messages within the limits")

-- freeroam: every car is ours
local function frame(seconds) for _ = 1, math.floor(seconds * 60) do M.onUpdate(1 / 60) end end
local function massReplies() -- the cars answer the mass request like the game would
	for _, car in pairs(cars) do
		local rest = {}
		for _, code in ipairs(car.commands) do
			if code:find("calcBeamStats") then M.onMass(car.id, car.mass or 1500) else table.insert(rest, code) end
		end
		car.commands = rest
	end
end
local honker = newCar(1, 0, 0, 0)
local near = newCar(2, 3, 0, 0, {mass = 1500})
local far = newCar(3, 30, 0, 0)
local mover = newCar(4, 0, 3, 0, {model = "sumo_arm"})
local gone = newCar(5, -3, 0, 0, {active = false})
local heavy = newCar(6, 0, -3, 0, {mass = 4000})
order = {1, 2, 3, 4, 5, 6}

M.onFired(1, json.encode({kind = "honk", shove = 8, radius = 9}))
assert(near.vel.x == 0, "waits for the mass")
massReplies()
assert(math.abs(near.vel.x - 8 * (1 - 3 / 9)) < 1e-9 and near.vel.z == M.SHOVE_LIFT, "the car next to it is shoved away")
assert(heavy.vel.y < 0 and -heavy.vel.y < near.vel.x, "the heavy car is shoved less")
assert(far.vel.x == 0 and mover.vel.y == 0 and gone.vel.x == 0, "not too far, not arena parts, not hidden cars")
assert(honker.vel.x == 0 and honker.vel.y == 0, "not the honker itself")
assert(#serverSent == 0, "nothing to send without multiplayer")
frame(0.1)
assert(drawn > 0, "shows the label")
local sound = false
for _, code in ipairs(honker.commands) do sound = sound or code:find("honk.wav", 1, true) ~= nil end
assert(sound, "plays the honk on the honker")

near.vel = vec3()
M.onFired(1, json.encode({kind = "honk", shove = 8, radius = 9}))
massReplies()
assert(near.vel.x == 0, "not again within " .. M.MIN_GAP .. " s")
frame(1)
M.onFired(1, json.encode({kind = "honk", shove = 8, radius = 9}))
assert(near.vel.x > 0, "the mass is known now, shoved at once")

local sneezer = newCar(10, 100, 0, 0, {dir = vec3(0, 2, 0.5)})
order = {10}
M.onFired(10, json.encode({kind = "sneeze", push = 9}))
assert(sneezer.vel.x == 0 and math.abs(sneezer.vel.y - 9) < 1e-9 and sneezer.vel.z == 0, "a sneeze kicks forward, flat")
frame(1)
M.onFired(10, json.encode({kind = "sneeze", push = 99, reverse = true}))
assert(math.abs(sneezer.vel.y - (9 - M.LIMITS.push)) < 1e-9, "backward in reverse, never over the limit")

local pigeon = newCar(11, 200, 0, 0)
order = {11}
M.onFired(11, json.encode({kind = "boing", hop = 8}))
assert(pigeon.vel.z == 8, "boing goes up")

local van = newCar(12, 300, 0, 0)
local victim = newCar(13, 304, 0, 0, {mass = 1200})
order = {12, 13}
M.onFired(12, json.encode({kind = "slam", hop = 5, slam = 12, shove = 10, radius = 8}))
assert(van.vel.z == 5 and victim.vel.x == 0, "a slam hops first, no shove yet")
frame(0.2)
assert(van.vel.z == 5, "still going up")
van.vel.z = -0.5 -- the top of the hop
frame(0.05)
assert(van.vel.z == -12.5, "then slams down")
frame(0.05)
assert(victim.vel.x == 0, "still falling")
van.vel.z = 0 -- landed
frame(0.05)
massReplies()
assert(victim.vel.x > 0, "the landing shoves")

van.vel, victim.vel = vec3(0, 0, 0), vec3(0, 0, 0)
frame(1)
M.onFired(12, json.encode({kind = "slam", hop = 5, slam = 7, shove = 10, radius = 8}))
frame(0.2)
van.vel.z = -0.1
frame(0.02) -- one frame: the slam
van.vel.z = -0.1 -- the game still gives the speed from before the slam
frame(0.05)
massReplies()
assert(victim.vel.x == 0, "a late speed right after the slam is not a landing")
frame(0.4)
massReplies()
assert(victim.vel.x > 0, "a car that comes down on something right away does land")

local faller = newCar(14, 400, 0, 0)
local bystander = newCar(15, 404, 0, 0)
order = {14, 15}
M.onFired(14, json.encode({kind = "slam", hop = 5, slam = 12, shove = 10, radius = 8}))
faller.vel.z = -30
frame(4)
massReplies()
assert(bystander.vel.x == 0, "a slam that never lands (fell off) shoves nothing")

M.onFired(99, json.encode({kind = "honk"}))
M.onFired(10, "{broken")
M.onFired(10, json.encode({kind = "sneeze"}))
M.onMass(2, "heavy")
M.onReceived(nil)
M.onVehicleDestroyed(1)
frame(0.1) -- no errors from any of that

-- multiplayer
local own = {[20] = true, [22] = true}
MPCoreNetwork = {isMPSession = function() return true end}
MPVehicleGE = {
	isOwn = function(id) return own[id] == true end,
	getServerVehicleID = function(id) return "0-" .. id end,
	getGameVehicleID = function(sid) return sid == "5-0" and 21 or -1 end,
}
local mine = newCar(20, 500, 0, 0)
local theirs = newCar(21, 503, 0, 0)
local myOther = newCar(22, 500, 3, 0, {mass = 1500})
order = {20, 21, 22}
M.onFired(21, json.encode({kind = "honk", shove = 8, radius = 9}))
massReplies()
assert(#serverSent == 0 and mine.vel.x == 0, "another player's copy of their car does nothing here")
M.onFired(20, json.encode({kind = "honk", shove = 8, radius = 9}))
massReplies()
assert(#serverSent == 1 and serverSent[1][1] == "sumoMemeBoost", "our boost goes to the server")
local out = serverSent[1][2]
assert(out.k == "honk" and out.v == "0-20" and out.x == 500 and out.s == 8 and out.r == 9, "with what the others need")
assert(theirs.vel.x == 0, "their car is moved by their own client")
assert(myOther.vel.y > 0, "our other car is shoved here")

myOther.vel, mine.vel = vec3(), vec3()
handlers.sumoMemeBoost(json.encode({k = "honk", v = "5-0", x = 503, y = 0, z = 0, s = 8, r = 9}))
massReplies()
assert(mine.vel.x < 0, "their honk shoves our car")
assert(theirs.vel.x == 0, "not their own car")
local theirSound = false
for _, code in ipairs(theirs.commands) do theirSound = theirSound or code:find("honk.wav", 1, true) ~= nil end
assert(theirSound, "and we hear it on their car")
handlers.sumoMemeBoost(json.encode({k = "boing", v = "9-9", x = 1, y = 2, z = 3}))
frame(0.1) -- a car we don't know (yet): only the label

print("memeBoost_test: all passed")
