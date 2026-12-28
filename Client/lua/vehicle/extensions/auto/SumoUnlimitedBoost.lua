-- Debug, for taking pictures: "/sumo unlimited boost true" keeps the boost tank full, so one tap boosts until you brake.
-- Sumo's own lua/controller/ab3.lua has setUnlimitedBoost, which is used when it is there. Other mods (the event car pack)
-- ship their own ab3.lua and the game loads only one of them; for those this fills the tank from outside with
-- debug.setupvalue. The game's sandbox refuses that since December 2026, and an error here disables the car (it then
-- fails to spawn), so every debug call is protected and the boost just stays normal when one is refused.
-- Tests: tests/unlimitedBoost_test.lua
local M = {}

local enabled = false
local controllerUpdate -- the updateGFX of the car's ab3, nil on cars without boost
local tankIndex, activeIndex

local function findBoost()
	controllerUpdate, tankIndex, activeIndex = nil, nil, nil
	local boost = controller.getController("ab3")
	if not boost or not boost.updateGFX then return end
	if boost.setUnlimitedBoost then return end -- Sumo's ab3 does it itself
	if not debug or not debug.getupvalue or not debug.setupvalue then return end
	local i = 1
	while true do
		local ok, name = pcall(debug.getupvalue, boost.updateGFX, i)
		if not ok or not name then break end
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
	local boost = controller.getController("ab3")
	if boost and boost.setUnlimitedBoost then pcall(boost.setUnlimitedBoost, enabled) end
	if enabled then findBoost() else controllerUpdate = nil end
end

function M.updateGFX() -- runs after the controllers
	if not enabled or not controllerUpdate then return end
	local ok, _, active = pcall(debug.getupvalue, controllerUpdate, activeIndex)
	-- 1 while boosting would play the full tank sound every frame
	if not ok or not pcall(debug.setupvalue, controllerUpdate, tankIndex, active and 0.99 or 1) then
		controllerUpdate = nil -- refused, by the sandbox: stop trying, the car keeps a normal boost
		log("W", "SumoUnlimitedBoost", "The game does not allow filling this car's boost tank from outside")
	end
end

return M
