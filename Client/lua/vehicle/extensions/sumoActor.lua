-- A car that plays in a scene of the scene recorder: holds the pedals and the wheel the way lua/ge/extensions/SumoScenes.lua
-- says, every frame, and presses the boost of this car. Only loaded in those cars.
-- Tests: tests/sumoScenes_test.lua
local M = {}

local SOURCE = "sumoScene"
local INPUTS = {"throttle", "brake", "steering", "parkingbrake"}
local FULL_TIME = 0.6 -- s after the boost button is pressed that the tank stays full, so the boost lasts as long as with a full tank

local active, boosting, fullFor, unlimited = false, false, 0, false

local function boostOf() return controller.getController("ab3") end

local function setFull(enabled) -- a boost tank is nearly empty after a reset, and the scene can't wait for it to charge
	local boost = boostOf()
	if boost and boost.setUnlimitedBoost then return boost.setUnlimitedBoost(enabled) end
	local other = SumoUnlimitedBoost or gmSumoUnlimitedBoost -- for the ab3.lua of another mod
	if boost and other then other.setEnabled(enabled) end
end

local function press(down)
	if down == boosting then return end
	boosting = down
	local boost = boostOf()
	if boost then
		if down then boost.abInputDown() else boost.abInputUp() end
	else
		local nitrous = controller.getControllersByType and controller.getControllersByType("nitrousOxideInjection")[1]
		if nitrous and nitrous.toggleActive then nitrous.toggleActive() end
	end
	if down and not unlimited then fullFor = FULL_TIME end
end

local function set(throttle, brake, steering, park)
	local values = {throttle, brake, steering, park}
	for i, name in ipairs(INPUTS) do input.event(name, values[i], FILTER_DIRECT, nil, nil, nil, SOURCE) end
end

-- Only we drive: a controller that lies on the desk, or the keys of whoever sits in the car, would steer it away
function M.start(unlimitedBoost)
	active, boosting, fullFor, unlimited = true, false, 0, unlimitedBoost == true
	ai.setMode("disabled")
	if controller.mainController and controller.mainController.setGearboxMode then controller.mainController.setGearboxMode("arcade") end
	if electrics.setIgnitionLevel then electrics.setIgnitionLevel(3) end
	for _, name in ipairs(INPUTS) do input.setAllowedInputSource(name, SOURCE, true) end
	set(0, 0, 0, 1)
	setFull(true)
end

function M.drive(throttle, brake, steering, park, boost)
	if not active then return end
	set(throttle, brake, steering, park)
	press(boost == true)
end

function M.stop(unlimitedBoost) -- the player can drive it again, with unlimited boost when that is on for everyone
	if not active then return end
	press(false)
	set(0, 0, 0, 1)
	for _, name in ipairs(INPUTS) do input.setAllowedInputSource(name, nil) end
	setFull(unlimitedBoost == true)
	active = false
end

function M.updateGFX(dt)
	if not active or fullFor <= 0 then return end
	fullFor = fullFor - dt
	if fullFor <= 0 then setFull(false) end
end

return M
