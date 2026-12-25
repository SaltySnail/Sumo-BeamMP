-- The sound of tires on ice. The game's own (material 21 in lua/vehicle/sounds.lua) is close to white noise, so on ice
-- this turns it down and plays two loops instead: a hollow glide while rolling and a crisp scrape while sliding.
-- They are made by tools/christmasPack/make_ice_sounds.py. The grip comes from the ground type and stays the same.
-- Tests: tests/iceSound_test.lua
local M = {}

local ICE, RUBBER = 21, 4 -- lua/common/particles.json
local SILENT = 0.0001 -- the game stops updating a wheel's sounds at 0, they would keep playing
local FADE = 5 -- per second, about as fast as the game fades between surfaces
local GLIDE_VOLUME, GLIDE_SPEED = 0.6, 15 -- the loudest, and at what speed (m/s)
local SCRAPE_VOLUME, SCRAPE_SLIP = 0.7, 10
local QUIET_SLIP = 1 -- m/s, even a rolling tire slips a bit

local min, max, abs = math.min, math.max, math.abs
local normalVolume = {} -- by wheel, its tireSoundVolumeCoef while it isn't on ice
local onIce = {} -- by wheel, 0 to 1
local glide, scrape
local glideVolume, scrapeVolume = 0, 0

local function towards(value, target, step)
	return value < target and min(target, value + step) or max(target, value - step)
end

local function createLoops() -- only for cars that get on ice
	local node = v.data.refNodes and v.data.refNodes[0] and v.data.refNodes[0].ref or 0
	glide = obj:createSFXSource2("art/sound/ice/ice_glide.wav", "AudioDefaultLoop3D", "SumoIceGlide", node, 0)
	scrape = obj:createSFXSource2("art/sound/ice/ice_scrape.wav", "AudioDefaultLoop3D", "SumoIceScrape", node, 0)
	M.onReset()
end

function M.updateGFX(dt)
	local count, rolling, sliding = 0, 0, 0
	for i, wheel in pairs(wheels.wheels) do
		count = count + 1
		local ground, tire = wheel.contactMaterialID1, wheel.contactMaterialID2
		if ground == RUBBER then ground, tire = tire, ground end
		local touching = ground == ICE and tire == RUBBER and wheel.hasTire
		local amount = onIce[i] or 0
		if touching or amount > 0 then
			amount = towards(amount, touching and 1 or 0, FADE * dt)
			normalVolume[i] = normalVolume[i] or wheel.tireSoundVolumeCoef
			if normalVolume[i] > 0 then wheel.tireSoundVolumeCoef = max(normalVolume[i] * (1 - amount), SILENT) end
			onIce[i] = amount
			if amount == 0 then normalVolume[i] = nil end
			if touching then
				rolling = rolling + abs(wheel.angularVelocity * wheel.radius)
				sliding = sliding + max(0, wheel.lastSlip * min(wheel.downForce * 0.1, 1) - QUIET_SLIP)
				if not glide then createLoops() end
			end
		end
	end
	if not glide or count == 0 then return end
	rolling, sliding = min(rolling / count / GLIDE_SPEED, 1), min(sliding / count / SCRAPE_SLIP, 1)
	if rolling < 0.02 then rolling = 0 end
	local glideTarget, scrapeTarget = rolling * GLIDE_VOLUME, sliding * SCRAPE_VOLUME
	if glideTarget == glideVolume and scrapeTarget == scrapeVolume and glideTarget + scrapeTarget == 0 then return end
	glideVolume = towards(glideVolume, glideTarget, FADE * dt)
	scrapeVolume = towards(scrapeVolume, scrapeTarget, FADE * dt)
	obj:setVolumePitch(glide, glideVolume, 0.85 + 0.3 * rolling)
	obj:setVolumePitch(scrape, scrapeVolume, 0.85 + 0.35 * sliding)
end

function M.onReset()
	if not glide then return end
	glideVolume, scrapeVolume = 0, 0
	for _, source in ipairs({glide, scrape}) do
		obj:cutSFX(source)
		obj:playSFX(source)
		obj:setVolumePitch(source, 0, 1)
	end
end

return M
