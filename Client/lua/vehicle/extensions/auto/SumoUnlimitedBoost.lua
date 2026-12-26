-- Debug, for taking pictures: "/sumo unlimited boost true" keeps the boost tank full, so one tap boosts until you brake.
-- Other mods (the event car pack) ship their own lua/controller/ab3.lua and the game loads only one of them, so this
-- fills the tank from outside, in whichever copy is loaded. The tank is a local in there, debug.setupvalue reaches it.
-- Tests: tests/unlimitedBoost_test.lua
local M = {}

local enabled = false
local controllerUpdate -- the updateGFX of the car's ab3, nil on cars without boost
local tankIndex, activeIndex

local function findBoost()
	controllerUpdate, tankIndex, activeIndex = nil, nil, nil
	local boost = controller.getController("ab3")
	if not boost or not boost.updateGFX then return end
	local i = 1
	while true do
		local name = debug.getupvalue(boost.updateGFX, i)
		if not name then break end
		if name == "tank" then tankIndex = i elseif name == "abActive" then activeIndex = i end
		i = i + 1
	end
	if tankIndex and activeIndex then
		controllerUpdate = boost.updateGFX
	else
		log("W", "SumoUnlimitedBoost", "This version of ab3.lua has no tank to fill")
	end
end

function M.setEnabled(value)
	enabled = value == true
	if enabled then findBoost() end
end

function M.updateGFX() -- runs after the controllers
	if not enabled or not controllerUpdate then return end
	local _, active = debug.getupvalue(controllerUpdate, activeIndex)
	debug.setupvalue(controllerUpdate, tankIndex, active and 0.99 or 1) -- 1 while boosting would play the full tank sound every frame
end

return M
