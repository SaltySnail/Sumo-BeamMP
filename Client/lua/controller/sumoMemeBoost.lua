-- The Meme Pack boosts (docs/superpowers/specs/2026-12-27-meme-pack-design.md) and the Superhero Pack powers
-- (docs/superpowers/specs/2026-12-27-superhero-pack-design.md). The boost mod (controller/ab3.lua) still
-- charges, stores and fires the boost, with its own push turned off. This only sees the moment ab3 starts boosting and
-- tells lua/ge/extensions/SumoMemeBoost.lua, which moves the cars. ab3 keeps abActive in a local, debug.getupvalue
-- reaches it in whichever copy of ab3.lua the game loaded (the event car pack ships its own).
-- BeamMP replays the boost key on the other players' copies of this car too, the engine Lua only acts for our own car.
-- Settings come from the car's boost jbeam: ["sumoMemeBoost", {"kind":"honk", "shove":8, "radius":9}]
-- A shockwave can also reach only the cars in front (cone: degrees to each side of the nose), pull them in (pull) or
-- throw them up (lift): ["sumoMemeBoost", {"kind":"grapple", "pull":4.6, "radius":14, "cone":40}]
-- Tests: tests/memeBoost_test.lua
local M = {}
M.type = "auxiliary"

local KINDS = {sneeze = true, boing = true, honk = true, slam = true, dash = true, pound = true, coil = true, grapple = true, updraft = true}
local FIELDS = {"push", "hop", "slam", "shove", "radius", "cone", "pull", "lift"}
local NAMES = { -- on the boost gauge
	sneeze = "Turbo Sneeze", boing = "Giant Boing", honk = "Horn of Doom", slam = "Belly Flop",
	dash = "Hurry Up", pound = "Ground Pound", coil = "Coil Blast", grapple = "Grapple Line", updraft = "Updraft",
}

local settings -- nil when the jbeam entry has no known kind
local boostUpdate, activeIndex -- ab3's updateGFX and where abActive is in it
local searched = false
local wasActive = false

local function findBoost()
	searched = true
	local boost = controller.getController("ab3")
	if not boost or type(boost.updateGFX) ~= "function" then
		log("W", "sumoMemeBoost", "This car has no ab3 boost, the meme boost does nothing")
		return
	end
	local i = 1
	while true do
		local name = debug.getupvalue(boost.updateGFX, i)
		if not name then break end
		if name == "abActive" then
			boostUpdate, activeIndex = boost.updateGFX, i
			return
		end
		i = i + 1
	end
	log("W", "sumoMemeBoost", "Can't read this version of ab3.lua, the meme boost does nothing")
end

local function fire()
	local message = {kind = settings.kind, reverse = (electrics.values.gearIndex or 0) < 0 or nil}
	for _, field in ipairs(FIELDS) do message[field] = settings[field] end
	obj:queueGameEngineLua(string.format("if SumoMemeBoost then SumoMemeBoost.onFired(%d, %q) end", obj:getID(), jsonEncode(message)))
end

local function init(jbeamData)
	settings = nil
	if not KINDS[jbeamData.kind] then
		log("E", "sumoMemeBoost", "Unknown meme boost kind: " .. tostring(jbeamData.kind))
		return
	end
	settings = {kind = jbeamData.kind}
	for _, field in ipairs(FIELDS) do settings[field] = tonumber(jbeamData[field]) or 0 end
	searched, boostUpdate, activeIndex, wasActive = false, nil, nil, false
end

local function reset()
	wasActive = false
end

local function updateGFX()
	if not settings then return end
	if not searched then findBoost() end
	if not boostUpdate then return end
	local _, active = debug.getupvalue(boostUpdate, activeIndex)
	active = active == true
	if active and not wasActive then fire() end
	wasActive = active
end

local function getName() return settings and NAMES[settings.kind] end

M.init = init
M.getName = getName
M.reset = reset
M.updateGFX = updateGFX

return M
