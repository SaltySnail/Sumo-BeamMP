-- Tests for Client/lua/vehicle/extensions/auto/SumoIce.lua: on ice the game's hiss makes way for our own sounds.
-- Run from the repository root with LuaJIT (what the game uses), for example with Neovim:
--   nvim -l tests/iceSound_test.lua
local ICE, ASPHALT, RUBBER, AIR = 21, 10, 4, -1
local sources, created, volume, pitch, playing = {}, 0, {}, {}, {}
obj = {}
function obj:createSFXSource2(file, description)
	assert(description == "AudioDefaultLoop3D", "a loop")
	local handle = assert(io.open("Client/" .. file, "rb"), "missing sound " .. file)
	assert(handle:read(4) == "RIFF", file .. " is a wav")
	handle:close()
	created = created + 1
	sources[file:match("ice_(%a+)%.wav")] = created
	return created
end
function obj:setVolumePitch(source, v, p) volume[source], pitch[source] = v, p end
function obj:playSFX(source) playing[source] = true end
function obj:cutSFX(source) playing[source] = false end
function obj:getRefNodeId() return 0 end
v = {data = {refNodes = {[0] = {ref = 7}}}}
wheels = {wheels = {}}
local function reset(count)
	wheels.wheels = {}
	for i = 0, count - 1 do
		wheels.wheels[i] = {hasTire = true, radius = 0.3, angularVelocity = 0, lastSlip = 0, downForce = 3000, contactDepth = 0,
			contactMaterialID1 = RUBBER, contactMaterialID2 = ASPHALT, tireSoundVolumeCoef = 0.8}
	end
end
reset(4)
local I = dofile("Client/lua/vehicle/extensions/auto/SumoIce.lua")
local function drive(ground, speed, slip, seconds)
	for i, wheel in pairs(wheels.wheels) do
		wheel.contactMaterialID2 = type(ground) == "table" and ground[i + 1] or ground
		if wheel.contactMaterialID2 == AIR then wheel.contactMaterialID1 = AIR else wheel.contactMaterialID1 = RUBBER end
		wheel.angularVelocity, wheel.lastSlip = speed / wheel.radius, slip
	end
	for _ = 1, seconds * 50 do I.updateGFX(0.02) end
end
local function loud(name) return sources[name] and volume[sources[name]] or 0 end
local function hiss(i) return wheels.wheels[i].tireSoundVolumeCoef end

drive(ASPHALT, 20, 0, 1)
assert(created == 0 and hiss(0) == 0.8, "nothing happens off the ice")

drive(ICE, 15, 0, 1)
assert(created == 2 and playing[1] and playing[2], "both loops play")
for i = 0, 3 do
	assert(hiss(i) > 0, "the game only updates its sounds above 0")
	assert(hiss(i) < 0.001, "the game's ice sound is silent")
end
assert(loud("glide") > 0.2 and loud("scrape") == 0, "rolling glides")
local rolling = loud("glide")
drive(ICE, 5, 0, 1)
assert(loud("glide") > 0 and loud("glide") < rolling, "softer when slower")
drive(ICE, 0, 0, 1)
assert(loud("glide") == 0 and loud("scrape") == 0, "silent when standing still")
drive(ICE, 15, 8, 1)
assert(loud("scrape") > 0.2, "sliding scrapes")
assert(loud("glide") <= 1 and loud("scrape") <= 1, "not too loud")
drive(ICE, 0, 12, 1)
assert(loud("scrape") > 0.2, "so do locked wheels and wheelspin")

drive(AIR, 15, 0, 1)
assert(loud("glide") == 0 and loud("scrape") == 0, "silent in the air")
drive({ICE, ICE, ASPHALT, ASPHALT}, 15, 8, 1)
assert(hiss(0) < 0.001 and hiss(2) == 0.8, "every wheel on its own")
assert(loud("scrape") > 0, "half on the ice")
drive(ASPHALT, 15, 8, 1)
assert(hiss(0) == 0.8 and loud("glide") == 0 and loud("scrape") == 0, "back to normal")
assert(created == 2, "the loops are made once")

-- wheels where the ground comes first, and wheels the game keeps silent or that have no tire
wheels.wheels[0].contactMaterialID1, wheels.wheels[0].contactMaterialID2 = ICE, RUBBER
wheels.wheels[1].tireSoundVolumeCoef = 0
wheels.wheels[2].hasTire = false
for i = 1, 3 do wheels.wheels[i].contactMaterialID2 = ICE end
for _ = 1, 50 do I.updateGFX(0.02) end
assert(hiss(0) < 0.001, "either order")
assert(hiss(1) == 0, "a silent wheel stays silent")
assert(hiss(2) == 0.8, "the game has no ice sound for a bare rim")

drive(ICE, 15, 8, 1)
I.onReset()
assert(loud("glide") == 0 and loud("scrape") == 0, "a reset car starts silent")
assert(playing[1] and playing[2], "and its loops still play")
drive(ASPHALT, 15, 0, 1)
assert(hiss(0) == 0.8, "and gets its normal sound back")
print("iceSound_test: ok")
