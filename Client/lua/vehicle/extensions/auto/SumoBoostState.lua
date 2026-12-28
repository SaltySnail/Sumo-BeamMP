-- Reads the boost of this car (controller/ab3.lua, or the game's own nitrous) for the boost bar and hides the ring button
-- that bar replaces. SumoBoostBar.lua (engine Lua) passes it on to Client/ui/modules/sumoBoostBar/sumoBoostBar.js.
-- The event car pack ships its own ab3.lua and the game loads only one of them, so the state is read from outside, in
-- whichever copy is loaded: it is in locals there, debug.getupvalue reaches those. Tests: tests/boostState_test.lua
local M = {}

local INTERVAL = 0.05 -- s
local RESEND_TIME = 1 -- s, also without changes: the UI can reload, and BeamMP needs a moment to know whose car it is
local CHARGING_HOLD = 0.3 -- s, keeps "charging" from flickering
local BOOST_BUTTON = "ab_controller" -- the id ab3.lua gives its ring button

local found = false -- looked for a boost since the car was loaded
local boostUpdate, upvalues -- the updateGFX of ab3 and where its locals are, nil on cars without it
local nitrous -- the nitrousOxideInjection of the engine
local memeName -- the name of a Meme Pack boost (controller/sumoMemeBoost.lua), shown instead of the kind
local flame -- the color of the boost flames on the car: "cyan" for the material mat_ab_cyanzap, "slot1" for its paint
local hiddenButtons = {}
local timer, resendTimer, chargingTimer = 0, 0, 0
local lastTotal, lastSent

local function hideButton(id)
	if hiddenButtons[id] then return end
	local control = extensions.ui_simplePowertrainControl
	if not next(hiddenButtons) then
		local setButton = control.setButton
		control.setButton = function(buttonID, ...)
			if not hiddenButtons[buttonID] then return setButton(buttonID, ...) end
		end
	end
	control.setButton(id, nil, nil, nil, nil, nil, true) -- remove it when it is there already
	hiddenButtons[id] = true
end

-- The flames are meshes that the config of the car lights with one of the materials in vehicles/common/boostfx
local function findFlame()
	for _, trigger in pairs(v.data._materials and v.data._materials.triggers or {}) do
		local material = tostring(trigger.on)
		local color = tostring(trigger.orgMat):find("^mat_ab_") and material:match("^mat_ab_(%w+)$")
		if color then return color:match("^(%w+)zap$") or color:match("^(%w+)fire$") or color end
	end
end

local function findBoost()
	found = true
	local boost = controller.getController("ab3")
	if boost and boost.updateGFX then
		upvalues = {}
		local i = 1
		while true do
			local name = debug.getupvalue(boost.updateGFX, i)
			if not name then break end
			upvalues[name] = i
			i = i + 1
		end
		if upvalues.tunables and upvalues.tank and upvalues.heat and upvalues.abActive then
			boostUpdate = boost.updateGFX
			flame = findFlame()
			local meme = controller.getController("sumoMemeBoost")
			memeName = meme and meme.getName and meme.getName() or nil
			hideButton(BOOST_BUTTON)
		else
			log("W", "SumoBoostState", "Can't read this version of ab3.lua, keeping its own button")
		end
		return
	end
	local engine = powertrain.getDevice("mainEngine")
	local control = controller.getControllersByType("nitrousOxideInjection")[1]
	if control and engine and engine.nitrousOxideInjection and engine.nitrousOxideInjection.isExisting then
		nitrous = engine.nitrousOxideInjection
		hideButton(control.name)
	end
end

local function get(name)
	if not upvalues[name] then return end
	local _, value = debug.getupvalue(boostUpdate, upvalues[name])
	return value
end

local function round(value, step) return math.floor(value / step + 0.5) * step end
local function toKmh(speed) return math.ceil(speed * 3.6 - 0.001) end

local function readOverheat(settings)
	local heat, critTimer = get("heat"), get("critTimer") or 0
	local safePart = settings.useTime / (settings.useTime + settings.critTime)
	local state = {kind = "overheat", danger = safePart, cells = {heat * safePart}}
	if get("destroyed") then
		state.status, state.cells[1] = "broken", 1
	elseif get("abActive") then
		local critical = heat >= 1 and critTimer > 0
		state.status = critical and "critical" or "boosting"
		if critical then
			state.cells[1] = safePart + (1 - safePart) * math.min(critTimer / settings.critTime, 1)
			state.timeLeft = math.max(settings.critTime - critTimer, 0)
		end
	elseif get("inLockout") or get("inCritLockout") then
		state.status = "cooldown"
		state.timeLeft = math.max(settings.lockoutTime - (get("lockoutTimer") or 0), settings.critLockoutTime - (get("critLockoutTimer") or 0), 0)
	else
		state.status = get("delayTimerActive") and "boosting" or "ready"
	end
	return state
end

local function readTanks(settings, dt)
	local tank, reserve = get("tank"), get("reserveTanks") or 0
	local active = get("abActive")
	local charges = settings.multitank
	local state = {kind = "tank", charges = charges, super = charges > 1 and settings.superBoost or nil, cells = {}}

	local levels = {}
	if get("superBoostReady") then -- all tanks at once: ab3 spreads what was in them over one tank
		tank = tank * charges
		reserve = 0
		while tank > 1 do
			table.insert(levels, 1)
			tank = tank - 1
		end
		table.insert(levels, tank)
	else
		local burningReserve = active and get("savedTankActive") -- a full one is used while the last one waits
		for _ = 1, burningReserve and reserve - 1 or reserve do table.insert(levels, 1) end
		table.insert(levels, tank)
		if burningReserve then table.insert(levels, get("savedTank") or 0) end
	end
	local total = 0
	for i = 1, math.max(charges, 1) do
		state.cells[i] = math.min(levels[i] or 0, 1)
		total = total + state.cells[i]
	end

	chargingTimer = lastTotal and total > lastTotal and CHARGING_HOLD or math.max(chargingTimer - dt, 0)
	lastTotal = total

	local canFire
	if charges > 0 then canFire = tank >= 1 or reserve > 0 else canFire = tank > settings.burnTax end
	if active or get("delayTimerActive") then
		state.status = "boosting"
	else
		state.status = not canFire and "charging" or get("inLockout") and "cooldown" or "ready"
		state.charging = chargingTimer > 0 or nil
	end
	if charges == 0 and settings.burnTax > 0 then state.mark = settings.burnTax end
	state.how = {
		drive = settings.chargePureTime > 0 and toKmh(settings.chargePureMinSpeed) or nil,
		drift = settings.chargeSlipTime > 0 or nil,
		jump = settings.chargeAirTime > 0 or nil,
		brake = settings.chargeBrakeTime > 0 or nil
	}
	if not next(state.how) then state.how = nil end
	return state
end

local function readNitrous()
	local level = nitrous.getTankRatio()
	local status = nitrous.isActive and "boosting" or level <= 0 and "empty" or nitrous.isArmed and "armed" or "off"
	return {kind = "nitrous", cells = {level}, status = status}
end

local function read(dt)
	if nitrous then return readNitrous() end
	if not boostUpdate then return end
	local settings = get("tunables")
	if not settings.useTime or not get("tank") then return end -- the car is still loading
	if settings.motorstorm then return readOverheat(settings) end
	return readTanks(settings, dt)
end

function M.updateGFX(dt)
	timer = timer + dt
	resendTimer = resendTimer + dt
	if timer < INTERVAL then return end
	local passed = timer
	timer = 0
	if not playerInfo.firstPlayerSeated then
		if not found then findBoost() end -- hides the button before anyone gets in
		lastSent = nil
		return
	end
	if not found then findBoost() end
	local state = read(passed)
	if state then
		state.flame = flame
		state.meme = memeName
		for i, level in ipairs(state.cells) do state.cells[i] = round(level, 0.002) end
		if state.timeLeft then state.timeLeft = round(state.timeLeft, 0.1) end
	end
	local data = state and jsonEncode(state) or "null" -- null: no boost, removes the bar of the config before this one
	if data == lastSent and resendTimer < RESEND_TIME then return end
	lastSent = data
	resendTimer = 0
	obj:queueGameEngineLua(string.format("if SumoBoostBar then SumoBoostBar.onState(%d, %q) end", obj:getID(), data))
end

return M
