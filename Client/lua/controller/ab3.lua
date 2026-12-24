local M = {}
M.type = "auxiliary"

-- afterburner 3.1
-- last updated nov 27 2026
	-- changed to use sal's formula for charging tank from drifts. tunables are different, check the doc.
	-- new debug visualization

-- CURRENT KNOWN ISSUES
	-- water detection is not really reliable (kinda not my problem, certain bits of water in the game just aren't detected properly, they detect the same as the wheel being in mid-air (this affects the in air stat, but still not fixed afaik even though i reported it)

-- cobbled together by SideswipeBL with help from
-- Dudekahedron (mp sync)
-- Inn0centJok3r (original afterburner code)
-- Velocity (sounds)
-- Kjorn Dogg (logic, my calc homework)
-- ZilverBlade (logic)
-- please respect CC BY-NC-SA https://creativecommons.org/licenses/by-nc-sa/4.0/

-- state/logic vars
local powershot = false -- heat mode if false
local abActive = false
local abInputActive = false
local abUsedEver = false -- keeping track of this was really useful before, we shall see if it ends up being useful again
local useTimer = 0
local delayTimer = 0
local dontPlayNopeSoundSwitch = false
local unlimitedBoost = false -- debug: the tank never empties (/sumo unlimited boost true), one tap boosts until you brake

-- universal vars
local airTime = 0
local inAir = false

-- mode specific vars
	-- heat
		local destroyed = false -- yes rico, kaboom
		local inLockout = false -- if we are waiting for the delay between firing heat
		local inCritLockout = false -- if we are waiting for the extended delay between firing heat after going to critical heat
		local lockoutTimer = 0
		local critTimer = 0
		local critLockoutTimer = 0
		local heat = 0
		local explosionTimer = 0
		local engNodes = {}
		local coolingBonusActive = false
	-- tank
		local tank
		local reserveTanks = 0
		local delayTimerActive = false
		local savedTank = 0 -- when you burn a reserve tank we need to take what tank level you had and save it for later
		local savedTankActive = false
		local burnTaxPaid = false
		local superBoostSwitch = false
		local superBoostReady = false
		local superBoostFactor = 1
		
-- sounds
local soundPlayed = {on = false, off = false, explode = false, nope = false, tank = false, alltanks = false, delay = false, super = false,
					loops = false, loopAlarm = false}

-- loops
local loopSource = nil
local pitchSource = nil
local alarmSource = nil
local delaySource = nil

local soundSources = {}

-- vfx
local flamePropRotateTime = 0
local flameSizes = {}

-- more stuff idk
local aspd
local wt = wheels.wheels
local up
local wgt
-- forward isnt here because i have to grab it every frame

local engineDevice
local gearboxDevice
local isAuto = false
local engBoostStrength = 0
local originalTorqueCurve = {}
local boostedTorqueCurve = {}
local originalLockTorque
local boostedLockTorque
local originalRevLimitMethod
local originalMaxTorqueRating
local originalMaxPhysicalAV
local hoodNodeID = 0

local tunables = {}

local math = math -- TODO benchmark to see if this is any faster

local function abInputDown()
	abInputActive = true
end

local function abInputUp()
	abInputActive = false
end

local function setUnlimitedBoost(enabled)
	unlimitedBoost = enabled == true
end

-- yes this works lol
local function dummyOverrideRevlimiterFunction(a,b,c,d)
  return c
end

local function overrideEngineParams(disableLimiter, newTorqueCurve, newLockTorque, newMaxTorqueRating, newMaxPhysicalAV)
	if disableLimiter then engineDevice.applyRevLimiter = dummyOverrideRevlimiterFunction else engineDevice.applyRevLimiter = originalRevLimitMethod end
	if isAuto then gearboxDevice.lockupClutchTorque = newLockTorque else gearboxDevice.lockTorque = newLockTorque end
	engineDevice.torqueCurve = newTorqueCurve
	engineDevice.maxTorqueRating = newMaxTorqueRating
	engineDevice.maxPhysicalAV = newMaxPhysicalAV
end

local function init(jbeamData)

	-- grab references we need to actually boost the car's power
	engineDevice = powertrain.getDevice("mainEngine") -- for raw torque + power
	gearboxDevice = powertrain.getDevice("gearbox")
	-- TODO make above a proper error log and have it only do all this if debug is on (and add more debug prints later)
	
	if gearboxDevice.lockTorque == nil then gearboxDevice = powertrain.getDevice("clutch") end
	if gearboxDevice == nil then gearboxDevice = powertrain.getDevice("torqueConverter") isAuto = true end	 
	
	if engineDevice == nil or gearboxDevice == nil then
		log("E", "PAAFTERBURNER", "UH OH!!! Car has no valid engine or no valid gearbox. It needs those.")
	end
	
	 -- for preventing slipping (at least it feels like that, revs just hang)
	originalLockTorque = gearboxDevice.lockTorque
	if isAuto then originalLockTorque = gearboxDevice.lockupClutchTorque end
	
	-- for bypassing rev limit
	originalRevLimitMethod = engineDevice.applyRevLimiter
	
	-- get jbeamData (if this ever doesnt work try using initSecondStage)
	
	-- tuning reference graph for slip based charging and physics boost https://www.desmos.com/calculator/ai4g2s0aq7 (slip based charging stuff is outdated now, it's just linear)
	tunables = {                                                        
	-- !!! TIME = SECONDS, SPEED = m/s, TORQUE = Nm, FORCE = N, SLIP ANGLE = DEGREES !!!
	
		motorstorm = jbeamData.motorstorm or false,                     -- false for burn/powershot, true for motorstorm overheating
		multitank = jbeamData.multitank or 0, 						    -- set to 0 for burn, set to 1 or more (for number of tanks) for powershot
		burnTax = jbeamData.burnTax or 0,                               -- percentage (0 = 0%, 1 = 100%) of useTime worth of your tank that is sacrificed to use afterburner in burn mode (e.g. with usetime = 5, 0.3 burnTax means 0.3 * 5 = 1.5 seconds worth of tank is sacrificed)
		startingPercent = jbeamData.startingPercent or 0,               -- percentage of tank you get at spawn/reset
		startingTanks = jbeamData.startingTanks or 0,                   -- number of reserve tanks you get at spawn/reset
		useTime = jbeamData.useTime or 5,                               -- how long you can use afterburner for (in motorstorm mode, this is time before you reach the critical zone)
		delayTime = jbeamData.delayTime or 0.35,                        -- how long before afterburner activates
		lockoutTime = jbeamData.lockoutTime or 1,                       -- how long before you can use afterburner again after using it, also delays cooling in motorstorm mode so actual total cooling time is always at least lockoutTime
		minUseTime = jbeamData.minUseTime or 0.5,                       -- minimum time afterburner must be active, so even when you let go of the button it stays on
		engBoostStrengthBase = jbeamData.engBoostStrengthBase or 75,    -- torque added as soon as afterburner is active
		engBoostStrengthMax = jbeamData.engBoostStrengthMax or 150,     -- torque added if you use an entire afterburner tank at once
		physBoostStrength = jbeamData.physBoostStrength or 0,           -- force pushing the car forward (or backward if it's in reverse gear) at optimal speed
		physBoostSpeed = jbeamData.physBoostSpeed or 0, 			    -- speed where physics boost is most effective, make it 0 to assist with acceleration and make it high to assist with top speed
		physBoostSpeedWidth = jbeamData.physBoostSpeedWidth or 15, 	    -- how close you have to get to physBoostSpeed for optimal boost strength (if you imagine a parabola with x = current airspeed, y = phys boost strength, this is the width of that parabola
		brakeCancel = jbeamData.brakeCancel or true,                    -- if lockOn, using brake turns off boost and zeroes out the current tank (or all of them in superboost)
		superBoost = jbeamData.superBoost or false,                     -- if true and using multitank, press the boost button again during the delay to use every full tank at once, so duration is normal but strength is multiplied by how many full tanks you have (requires delayTime > 0)
		chargeSlipAngle  = jbeamData.chargeSlipAngle or 45,             -- sal's formula, read https://www.desmos.com/calculator/w8hnzbzkem
		chargeSlipAtHalf  = jbeamData.chargeSlipAtHalf or 0.75,         -- ditto, this is a percentage
		chargeSlipMinSpeed = jbeamData.chargeSlipMinSpeed or 2,         -- speed above which tank will charge
		chargeSlipMaxSpeed = jbeamData.chargeSlipMaxSpeed or 7,         -- speed for maximum charge rate, scales linearly and multiplied with above (i.e. at optimal slip angle but 50% of max speed, you still charge 50% as fast)
		chargeSlipTime = jbeamData.chargeSlipTime or 7,                 -- how long you need to drift at or above chargeSlipMax and chargeSlipMaxSpeed to fill tank
		chargeSlipAnytime = jbeamData.chargeSlipAnytime or false,       -- whether you can charge with slip while boosting or not, the other charging methods all require afterburner to be inactive
		chargeAirTime = jbeamData.chargeAirTime or 4,                   -- how long you need to be in the air (all 4 wheels off the ground) to fill one tank
		chargeAirMinTime = jbeamData.chargeAirMinTime or 0.25,          -- minimum time to be in the air to start charging
		chargeBrakeTime = jbeamData.chargeBrakeTime or 0,               -- how long you need to be on full brakes to get 100% charge
		chargeBrakeMinSpeed  = jbeamData.chargeBrakeMinSpeed or 5,      -- how fast you need to be going to charge via braking
		chargePureTime = jbeamData.chargePureTime or 0,                 -- how long you need to wait for boost to charge on its own just from time
		chargePureMinSpeed = jbeamData.chargePureMinSpeed or 5,         -- how fast you need to be going to charge from time elapsed
		-- below tunables only affect motorstorm mode
		coolingTime = jbeamData.coolingTime or 8,                       -- how long it takes to cool from a full heat bar (not including lockout time)
		coolingBonus = jbeamData.coolingBonus or 4,                     -- how much faster (as in a multiplier/factor) cooling happens if you are in air or touching water (so if coolingTime is 8 and coolingBonus is 2 then it will take 4 instead of 8 seconds)
		critTime = jbeamData.critTime or 2,                             -- how long you can use afterburner in critical
		critLockoutTime = jbeamData.critLockoutTime or 3,               -- how long you have to wait before using afterburner again if you were in critical, does not make cooling take any longer
		explosionForce = jbeamData.explosionForce or 35,                -- how hard the explosion flings you, you shouldn't need to adjust this because it compensates for mass
		
		-- below tunables are for sounds
		
		-- names that start in "sound" are formatted like "file:>somefolder>someotherfolder>sound.wav"
		-- names that start in "loop" have filenames formatted like "somefolder/someotherfolder/sound.wav"
		
		soundVolume = jbeamData.soundVolume or 5,                            -- volume of all sounds, balance with engine sound volume
		soundEmitNode = jbeamData.soundEmitNode,                        -- node ID to emit sounds from (this is automatically set as the node named "hood", but you can override it here)
		soundOn = jbeamData.soundOn or "file:>art>sound>afterburner>ab_heat_start.wav",                       -- plays when afterburner starts
		soundOff = jbeamData.soundOff or "file:>art>sound>afterburner>ab_heat_end.wav",                            -- plays when afterburner ends
		soundExplode = jbeamData.soundExplode or "file:>art>sound>afterburner>ab_heat_kaboom.wav",                    -- plays when you explode (motorstorm mode only)
		loopActive = jbeamData.loopActive or "art/sound/afterburner/ab_heat_loop.wav",                        -- loops while afterburner is active
		loopActive2 = jbeamData.loopActive2 or "art/sound/afterburner/ab_heat_pitch.wav",                      -- loops while afterburner is active, but also changes pitch; in tank mode it's based on time used and in motorstorm mode it's based on your heat level
		loopCharge = jbeamData.loopCharge or "art/sound/gearbox/whine1.wav",      -- loops while charging from drift
		chargeLoopPitchBase = jbeamData.chargeLoopPitchBase or 4,             -- base pitch of charging loop
		chargeLoopPitchAdd = jbeamData.chargeLoopPitchAdd or 2,               -- base + this = max pitch of charging loop
		basePitch = jbeamData.basePitch or 1,                           -- starting pitch of second loop sound
		pitchMod = jbeamData.pitchMod or 0.1,                             -- modifier to pitch change rate (based on heat (0-1) in motorstorm mode, otherwise based on useTime (seconds)), set to 0 to keep pitch constant
		loopAlarm = jbeamData.loopAlarm or "art/sound/afterburner/ab_heat_alarm.wav",                          -- loops while in critical heat (motorstorm mode only)
		soundNope = jbeamData.soundNope or "file:>art>sound>horns>fart.flac",                          -- plays if you try to use afterburner when it's not available
		soundTank = jbeamData.soundTank or "file:>art>sound>boost>PowerBoost.mp3",                          -- plays if you fill one tank
		soundAllTanks = jbeamData.soundAllTanks or "file:>art>sound>boost>PowerBoost2.mp3",                  -- plays if you fill all tanks
		soundDelay = jbeamData.soundDelay or "file:>art>sound>afterburner>ab_power_delay.wav",                        -- plays when delay starts
		soundSuper = jbeamData.soundSuper or "file:>art>sound>boost>BonerCharge.mp3",                        -- plays if you cancel delay and use superboost
		-- below tunables are for visuals
		flameCount = jbeamData.flameCount or 2,                         -- number of flames, set this based on the max amount of exhaust tips the car could ever have (or set to 0 if the car is electric i guess)
		debugMode = jbeamData.debugMode or false,                 -- keep flames on at all times to help position them
	}
	
	if tunables.debugMode then
		print("---------------------------")
		print("GEARBOX PARAMS")
		print("---------------------------")
		for a,b in pairs(gearboxDevice) do print(tostring(a) .. " " .. tostring(b)) end
		
		print("---------------------------")
		print("POWERTRAIN DEVICES")
		print("---------------------------")
		for a,b in pairs(powertrain.getDevices()) do print(tostring(a)) end
		
		if gearboxDevice.lockTorque == nil then print("gearbox has no lockTorque, switching to clutch") end
		if isAuto then print("clutch doesn't exist, switching to torque converter (isAuto is true)") end	
	end
	
	-- TODO delete sound sources if we can even get their references or if they aren't GC'd (i suspect they are at some point, but need to test)
	
	-- get hood node to emit sounds from
	local allNodes = v.data.nodes
	local foundHoodNode = false
	
	if not tunables.soundEmitNode then
		for i=0,#allNodes do
			--if string.match(allNodes[i].name, "exhaust..") then table.insert TODO make (some?) sounds come from exhaust nodes
			if allNodes[i].name == "hood" and not foundHoodNode then hoodNodeID = allNodes[i].cid foundHoodNode = true end
		end
	else
		foundHoodNode = true
		hoodNodeID = tunables.soundEmitNode
	end
	
	if not foundHoodNode then log("E", "PAAFTERBURNER", "There's no node called \"hood\" on this car and no soundEmitNode was specified, falling back to node 0 to emit sounds from. You probably don't want this.") end
	
	-- get engine nodes to emit fire particles from
	engNodes = engineDevice.engineBlockNodes
	
	-- set up engine boost
	originalTorqueCurve = deepcopy(engineDevice.torqueCurve)
	boostedTorqueCurve = deepcopy(originalTorqueCurve)
	-- note: for KERS do this every frame and engBoostStrength can vary by airspeed
	boostedLockTorque = originalLockTorque + tunables.engBoostStrengthMax
	originalMaxTorqueRating = engineDevice.maxTorqueRating
	originalMaxPhysicalAV = engineDevice.maxPhysicalAV
	-- big numbers lol
	boostedMaxTorqueRating = 1000000000
	boostedMaxPhysicalAV = 1000000000 
	
	-- get stuff we need for phys boost and explosion (refnodes, up direction, and car weight)
	refs = v.data.refNodes[0]
	up = obj:getNodesVector(refs.ref, refs.up):normalized() -- TODO this can probably be changed to a literal unit vector but will test
	wgt = obj:calcBeamStats().total_weight
	
	for i=1,tunables.flameCount do flameSizes[i] = 0 end
	
end

local function reset()
	
	heat = 0
	lockoutTimer = tunables.lockoutTime
	critTimer = 0
	critLockoutTimer = tunables.critLockoutTime
	explosionTimer = 0
	abUsedEver = false
	destroyed = false
	
	tank = tunables.startingPercent
	reserveTanks = tunables.startingTanks
	savedTank = 0 
	abActive = false
	
	engineDevice.outputTorqueState = 1
	wheelToThrow = math.random(0,3)
	
	for i,j in pairs(soundPlayed) do soundPlayed[i] = false end
	
	loopSource = obj:createSFXSource2(tunables.loopActive, "AudioDefaultLoop3D", "PAAfterburnerConstantLoop", 0, 0)
	chargeSource = obj:createSFXSource2(tunables.loopCharge, "AudioDefaultLoop3D", "PAAfterburnerChargeLoop", 0, 0)
	pitchSource = obj:createSFXSource2(tunables.loopActive2, "AudioDefaultLoop3D", "PAAfterburnerPitchShiftLoop", 0, 0)
	alarmSource = obj:createSFXSource2(tunables.loopAlarm, "AudioDefaultLoop3D", "PAAfterburnerAlarmLoop", 0, 0)
	
	soundSources = {loopSource, pitchSource, alarmSource, delaySource}
	
	for	i=1,#soundSources do
		obj:cutSFX(soundSources[i])
		obj:playSFX(soundSources[i])
		obj:setVolumePitch(soundSources[i], 0, 1)
	end
	
	--for i,j in pairs(engineDevice) do print(tostring(i) .. " " .. tostring(j)) end
	
	if tunables.startingPercent >= tunables.burnTax then
		soundPlayed.tank = true
	end
	if tunables.startingPercent == 1 then
		soundPlayed.tank = true
		soundPlayed.alltanks = true
	end
	
end

local function update(dt)
	
	-- yeah i know this sucks stfu TODO make it not suck
	if destroyed then
		if explosionTimer < 0.3 then		
			obj:applyForceVector(wt[wheelToThrow].node2, up*wgt*tunables.explosionForce)
		end
	end
	
	local revgear = -1
	if electrics.values.gearIndex >= 0 then revgear = 1 end
	local physBoostStrengthFac = math.max(0, -1/tunables.physBoostSpeedWidth^2 * (aspd - tunables.physBoostSpeed)^2 + 1) * revgear
	
	if abActive then
		obj:applyForce(wt[2].node1, wt[0].node1, tunables.physBoostStrength*physBoostStrengthFac*superBoostFactor*wgt)
		obj:applyForce(wt[3].node1, wt[1].node1, tunables.physBoostStrength*physBoostStrengthFac*superBoostFactor*wgt)
		obj:applyForce(wt[0].node1, wt[2].node1, -tunables.physBoostStrength*physBoostStrengthFac*superBoostFactor*wgt)
		obj:applyForce(wt[1].node1, wt[3].node1, -tunables.physBoostStrength*physBoostStrengthFac*superBoostFactor*wgt)
	end
	
end

local function updateGFX(dt)
	
	aspd = math.abs(electrics.values["airspeed"])
	
	local inAir = true
	local wet = false
	
	for i=0,3 do
		if wt[i].contactMaterialID1 ~= -1 or wt[i].contactMaterialID2 ~= -1 then inAir = false airTime = 0 end -- fun fact some maps have water that makes your car think it's in the air
		-- this SUUUUUUCKS
		local numWheelNodes = #wt[i].nodes
		for j=1,numWheelNodes do
			if obj:inWater(wt[i].nodes[j]) then wet = true break end
		end
	end
	
	coolingBonusActive = false
	if inAir or wet then coolingBonusActive = true end
	
	-- this sucks, i don't want to deep copy every time but i think i have to, one improvement would be only doing this while afterburner is active but if it affects performance it still would lag when using afterburner
	useTimer = clamp(useTimer, 0, tunables.useTime)
	engBoostStrength = (tunables.engBoostStrengthBase * ((tunables.useTime - useTimer)/tunables.useTime)) + (tunables.engBoostStrengthMax * (useTimer/tunables.useTime))
	boostedTorqueCurve = deepcopy(originalTorqueCurve)
	for rpm,torque in ipairs(boostedTorqueCurve) do boostedTorqueCurve[rpm] = originalTorqueCurve[rpm] + engBoostStrength * superBoostFactor end  -- TODO allow passing a table here instead of engBoostStrength (i.e. originalTorqueCurve[i] + boostCurve[i]), will have to see how/if that can be done with jbeamData (how are you supposed to pass a lua table in jbeam without having a stroke?)
	
	-- slip angle measurement
	local forward = obj:getNodesVector(refs.back, refs.ref):normalized()
	local veldir = vec3(obj:getSmoothRefVelocityXYZ()):normalized()
	
	local slipangle = math.acos(forward:dot(veldir)) * 180/math.pi -- in degrees baby
	
	-- local driftFactor = math.min(1,(math.max(0, (slipangle - tunables.chargeSlipMin)) / tunables.chargeSlipMax) * (math.max(0, (aspd - tunables.chargeSlipMinSpeed)) / tunables.chargeSlipMaxSpeed))
	
	-- sal's formula, above is just linear scaling
	local driftFactor = 0
	local halfang = (tunables.chargeSlipAngle)/2
	if slipangle < halfang then
		driftFactor = tunables.chargeSlipAtHalf * (slipangle/halfang)^3
	elseif slipangle < tunables.chargeSlipAngle then
		driftFactor = 1-(1-tunables.chargeSlipAtHalf) * ((tunables.chargeSlipAngle - slipangle)/halfang)^2.5
	else
		driftFactor = 1
	end
	
	driftFactor = clamp(driftFactor, 0, 1) -- if you dont clamp this the game crashes from spawning five hundred shittillion particles
	driftFactor = driftFactor * clamp(((aspd - tunables.chargeSlipMinSpeed) / tunables.chargeSlipMaxSpeed), 0, 1) -- need to be moving please
	if slipangle > 100 then driftFactor = 0 end -- prevent driving backwards gaining you boost
	if driftFactor < 0.01 then driftFactor = 0 end -- reduce false positives
		
	-- debug slip angle visualization
	if tunables.debugMode then
		obj.debugDrawProxy:drawLine((obj:getPosition() + vec3(0,0,1)), (obj:getPosition() + forward * 5) + vec3(0,0,1), color(255,0,0))
		obj.debugDrawProxy:drawLine((obj:getPosition() + vec3(0,0,1)), (obj:getPosition() + veldir * 5) + vec3(0,0,1), color(0,255,0))
		obj.debugDrawProxy:drawText(obj:getPosition() + vec3(0,0,1), color(255,255,0), "FAC " .. tostring(driftFactor))
		obj.debugDrawProxy:drawText(obj:getPosition() + vec3(0,0,0.8), color(255,0,0), "ANG " .. tostring(slipangle))
	end
		
	if driftFactor > 0 and tank < 1 and tunables.chargeSlipTime > 0 then
		obj:playSFX(chargeSource)
		obj:setVolumePitch(chargeSource, tunables.soundVolume * driftFactor,  tunables.chargeLoopPitchBase + tunables.chargeLoopPitchAdd * driftFactor)
	else
		obj:cutSFX(chargeSource)
	end
	
	-- because dividing by 0 is bad
	if tunables.chargeSlipTime ~= 0 and not destroyed and driftFactor > 0 then
		if tunables.chargeSlipAnytime and abActive or not abActive then tank = tank + ( (dt/tunables.chargeSlipTime) * driftFactor ) end
	end
	
	if tunables.chargeAirTime ~= 0 and inAir and not destroyed and not abActive then
		airTime = airTime + dt
		if airTime >= tunables.chargeAirMinTime then tank = tank + ( (dt/tunables.chargeAirTime) ) end
	end
	if tunables.chargeBrakeTime ~= 0 and aspd > tunables.chargeBrakeMinSpeed and not destroyed and not abActive then
		local chargefac = electrics.values.brake
		if electrics.values.brake > 0 and electrics.values.throttle > 0 then chargefac = electrics.values.brake - electrics.values.throttle end
		if not inAir then tank = tank + ( (dt/tunables.chargeBrakeTime) * chargefac) end
	end
	if not inLockout and not abActive and aspd > tunables.chargePureMinSpeed and tunables.chargePureTime > 0 and not destroyed then
		tank = tank + (dt/tunables.chargePureTime)
	end
	
	if not tunables.motorstorm then 
		if tank > 1 then
			if tunables.multitank > 1 and reserveTanks < tunables.multitank - 1 then
				if not soundPlayed.tank then sounds.playSoundOnceFollowNode(tunables.soundTank, hoodNodeID, tunables.soundVolume) soundPlayed.tank = true end
				tank = 0
				reserveTanks = reserveTanks + 1
			end
		end
		
		if tank >= 1 and tunables.multitank > 1 and reserveTanks == tunables.multitank - 1 then
			if not soundPlayed.alltanks then sounds.playSoundOnceFollowNode(tunables.soundAllTanks, hoodNodeID, tunables.soundVolume) soundPlayed.alltanks = true end
		end
		
		if tank >= 1 and tunables.multitank == 1 then
			if not soundPlayed.tank then sounds.playSoundOnceFollowNode(tunables.soundTank, hoodNodeID, tunables.soundVolume) soundPlayed.tank = true end
		end
		
		if tank > 1 and tunables.multitank == 0 then
			if not soundPlayed.alltanks then sounds.playSoundOnceFollowNode(tunables.soundAllTanks, hoodNodeID, tunables.soundVolume) soundPlayed.alltanks = true end
		end
		
		if tunables.multitank == 0 and tank <= tunables.burnTax then
			soundPlayed.tank = false
		end
		
		if tank < 1 and tunables.multitank == 0 then
			soundPlayed.alltanks = false
		end
		
		if tank > tunables.burnTax and tunables.multitank == 0 then
			if not soundPlayed.tank then sounds.playSoundOnceFollowNode(tunables.soundTank, hoodNodeID, tunables.soundVolume) soundPlayed.tank = true end
		end
	else
		tank = 1
	end
	
	if abInputActive then
		local doNopeSound = true
		if delayTimerActive then doNopeSound = false end
		if not inLockout and not inCritLockout and tank > 0 then
			if tunables.multitank > 0 then
				if tank >= 1 or reserveTanks > 0 then delayTimerActive = true doNopeSound = false end
			else
				if tank > tunables.burnTax then delayTimerActive = true doNopeSound = false end
			end
		end
		if not soundPlayed.nope and doNopeSound and not dontPlayNopeSoundSwitch then sounds.playSoundOnceFollowNode(tunables.soundNope, hoodNodeID, tunables.soundVolume) soundPlayed.nope = true end
	else
		if tunables.multitank == 0 then
		if useTimer > tunables.minUseTime then abActive = false end
			delayTimerActive = false
		end
		soundPlayed.nope = false
	end
	
	if delayTimerActive then
		lockoutTimer = 0
		if not soundPlayed.delay and tunables.delayTime > 0 and not destroyed then sounds.playSoundOnceFollowNode(tunables.soundDelay, hoodNodeID, tunables.soundVolume) soundPlayed.delay = true end
		delayTimer = delayTimer + dt
		if not abInputActive and not tunables.motorstorm and ((reserveTanks >= 1 and tank > 0) or (reserveTanks > 1)) and tunables.superBoost then superBoostSwitch = true end -- not abInputActive and not tunables.motorstorm and reserveTanks == tunables.multitank - 1 and tank == 1 and tunables.superBoost then superBoostSwitch = true end
		if superBoostSwitch and abInputActive then
			superBoostReady = true			
			if not soundPlayed.super then -- lol
				superBoostFactor = reserveTanks + tank
				tank = (reserveTanks + tank) / tunables.multitank
				sounds.playSoundOnceFollowNode(tunables.soundSuper, hoodNodeID, tunables.soundVolume) soundPlayed.super = true
			end
		end
	else
		delayTimer = 0
		superBoostSwitch = false
		soundPlayed.delay = false
		soundPlayed.super = false
	end
	
	if delayTimer > tunables.delayTime then
		if reserveTanks > 0 then
			if superBoostReady then
				reserveTanks = 0
			else
				if not savedTankActive then -- this fixes a bug dont ask
					superBoostFactor = 1
					savedTank = tank
					tank = 1
					savedTankActive = true
				end
			end
		end
		abActive = true
		delayTimerActive = false
	end
	
	if destroyed then
		if not soundPlayed.explode then sounds.playSoundOnceFollowNode(tunables.soundExplode, hoodNodeID, tunables.soundVolume) soundPlayed.explode = true end
		explosionTimer = explosionTimer + dt
		if explosionTimer > 0.3 then beamstate.breakAllBreakgroups() end
		abActive = false
		heat = 0
		engineDevice.outputTorqueState = 0
	end
	
	if tank <= 0 then
		if tunables.multitank > 1 and reserveTanks > 0 and abActive then
			if savedTankActive then
				tank = savedTank
				reserveTanks = reserveTanks - 1
				savedTankActive = false
			else
				tank = 1
				reserveTanks = reserveTanks - 1
			end
		end
		abActive = false
	end
		
	if abActive then
		if not soundPlayed.loops then
			obj:cutSFX(loopSource)
			obj:setVolume(loopSource, tunables.soundVolume)
			obj:playSFX(loopSource)
			obj:cutSFX(pitchSource)
			obj:setVolume(pitchSource, tunables.soundVolume)
			obj:playSFX(pitchSource)
			soundPlayed.loops = true
		end
		if tunables.motorstorm then
			obj:setPitch(pitchSource, tunables.basePitch + heat * tunables.pitchMod)
		else
			obj:setVolumePitch(pitchSource, math.min(useTimer, 1) * tunables.soundVolume, tunables.basePitch + useTimer * tunables.pitchMod)
		end
		if tunables.multitank == 0 then dontPlayNopeSoundSwitch = true end
		abUsedEver = true
		if not burnTaxPaid and not tunables.motorstorm then tank = tank - tunables.burnTax burnTaxPaid = true end
		if not soundPlayed.on then sounds.playSoundOnceFollowNode(tunables.soundOn, hoodNodeID, tunables.soundVolume) soundPlayed.on = true soundPlayed.off = false end
		overrideEngineParams(true, boostedTorqueCurve, boostedLockTorque, boostedMaxTorqueRating, boostedMaxPhysicalAV)
		useTimer = useTimer + dt
		if tunables.motorstorm then heat = heat + (dt/tunables.useTime) else tank = tank - (dt/tunables.useTime) end
		lockoutTimer = 0
		if heat >= 1 then
			critTimer = critTimer + dt
			critLockoutTimer = 0
			if critTimer > tunables.critTime then destroyed = true end
			if not soundPlayed.loopAlarm then
				obj:cutSFX(alarmSource)
				obj:playSFX(alarmSource)
				obj:setVolume(alarmSource, tunables.soundVolume)
				soundPlayed.loopAlarm = true
			end
		else
			critTimer = 0
		end
		if coolingBonusActive then
			heat = heat - (dt/tunables.coolingTime)
		end
		if tunables.brakeCancel and electrics.values.brake > 0 then
			abActive = false
			if savedTankActive then tank = savedTank reserveTanks = reserveTanks - 1 else tank = 0 end
		end
	else
		obj:cutSFX(loopSource)
		obj:cutSFX(alarmSource)
		soundPlayed.loopAlarm = false
		if not tunables.motorstorm then obj:cutSFX(pitchSource) end
		obj:setVolumePitch(pitchSource, heat * (tunables.soundVolume / 2), tunables.basePitch + heat * tunables.pitchMod)
		soundPlayed.loops = false
		if not abInputActive then dontPlayNopeSoundSwitch = false end
		if not delayTimerActive then superBoostReady = false end
		if not soundPlayed.off and abUsedEver then sounds.playSoundOnceFollowNode(tunables.soundOff, hoodNodeID, tunables.soundVolume) soundPlayed.off = true soundPlayed.on = false end
		overrideEngineParams(false, originalTorqueCurve, originalLockTorque, originalMaxTorqueRating, boostedMaxPhysicalAV)
		burnTaxPaid = false
		if engineDevice.revLimiterRPM and electrics.values["rpm"] < engineDevice.revLimiterRPM then
			engineDevice.maxPhysicalAV = originalMaxPhysicalAV
		else
			engineDevice.maxPhysicalAV = originalMaxPhysicalAV
		end
		useTimer = 0
		if critTimer then critLockoutTimer = critLockoutTimer + dt end
		lockoutTimer = lockoutTimer + dt
		inLockout = lockoutTimer < tunables.lockoutTime
		if critLockoutTimer < tunables.critLockoutTime then
			inCritLockout = true
		else
			inCritLockout = false
			critTimer = 0
		end
		if inLockout then
			if coolingBonusActive then heat = heat - (dt/tunables.coolingTime) end
		else
			if coolingBonusActive then heat = heat - (dt/(tunables.coolingTime/tunables.coolingBonus)) else heat = heat - (dt/tunables.coolingTime) end
		end
	end
		
	if unlimitedBoost then tank = 1 end -- before the check below, or the full tank sound repeats every frame

	if tunables.multitank > 0 then
		if tank < 1 then soundPlayed.tank = false soundPlayed.alltanks = false end
	else
		if tank == 0 then soundPlayed.tank = false end
	end
	
	heat = clamp(heat, 0, 1)
	tank = clamp(tank, 0, 1)
	
	-- Visuals
	
	-- explosion fx
	if destroyed then
		if explosionTimer < 0.3 then		
			for i=1, #engNodes do
				obj:addParticleByNodesRelative(refs.ref, refs.up, 10, 31, 1, 3)
				obj:addParticleByNodesRelative(refs.ref, refs.up, 10, 29, 2.5, 2)
			end
		end
	end
	
	if destroyed or critTimer > 0 then
		for i=1, #engNodes do
			local critpc
			if abActive then critpc = critTimer / tunables.critTime else critpc = math.max(0, heat - 0.5) end
			obj:addParticleByNodesRelative(engNodes[i], refs.ref, 3, 26, 0.25, 1)
		end
	end
	
	-- hud
	if tunables.motorstorm then
		local displayHeat = heat
		if displayHeat == 0 then displayHeat = 0.001 end -- color ring breaks if you pass it 0 for some reason TODO try and find where the fuck the icons for this live
		extensions.ui_simplePowertrainControl.setButton("ab_controller", "Afterburner", "", "ff" .. tostring(math.floor(9-((critTimer/tunables.critTime) * 9))) .. tostring(math.floor(9-((critTimer/tunables.critTime) * 9))) .. "00", displayHeat, nil)
	else
		local displayTank = tank
		if displayTank == 0 then displayTank = 0.001 end -- color ring breaks if you pass it 0 for some reason TODO try and find where the fuck the icons for this live
		extensions.ui_simplePowertrainControl.setButton("ab_controller", "Afterburner", "", "0099ff", displayTank, nil)
	end
	
	--Charge particles
	if tank < 1 and tunables.chargeSlipTime > 0 then
		obj:addParticleByNodesRelative(wt[2].node1, wt[2].node1, math.random(1)*5, 1, 0.005, 2*driftFactor)
		obj:addParticleByNodesRelative(wt[3].node1, wt[3].node1, math.random(1)*5, 1, 0.005, 2*driftFactor)
	end
		
	-- Decide size for each flame
	if tunables.flameCount > 0 then
		for i=1,tunables.flameCount do
			local minSize = math.max(heat - 0.6,0)
			if not tunables.motorstorm then minSize = math.max(useTimer - 0.6*tunables.useTime,0) end
			if abActive then
				if tunables.motorstorm then
					if math.random() < 0.3 then flameSizes[i] = heat end -- randomly pulse the flame size
					if flameSizes[i] < minSize then flameSizes[i] = minSize end
					flameSizes[i] = flameSizes[i] - dt * 5 -- faster decay rate when flame is active
				else
					if math.random() < 0.3 then flameSizes[i] = useTimer/tunables.useTime end -- randomly pulse the flame size
					if flameSizes[i] < minSize then flameSizes[i] = minSize end
					flameSizes[i] = flameSizes[i] - dt * 5 -- faster decay rate when flame is ac
				end
			else
				if tunables.motorstorm then flameSizes[i] = flameSizes[i] - dt else flameSizes[i] = flameSizes[i] - dt * 5 end
			end
			if flameSizes[i] < 0 then flameSizes[i] = 0 end
			electrics.values["ab_flamesize_" .. i] = flameSizes[i] * 10
			if tunables.debugMode then electrics.values["ab_flamesize_" .. i] = 1 end
		end
	end
	

		
	-- Rotate flames for variation
	if flamePropRotateTime > 0.03 then
		electrics.values["ab_rot"] = math.random()
		flamePropRotateTime = 0
	end
	flamePropRotateTime = flamePropRotateTime + dt
	
	if tunables.debugMode then
		obj.debugDrawProxy:drawText(obj:getNodePosition(refs.ref) + obj:getPosition(), color(0,255,128), "TANK " .. tank .. " RES " .. reserveTanks)
	end
	
end

M.init = init
M.reset = reset
M.update = update
M.updateGFX = updateGFX

M.abInputDown = abInputDown
M.abInputUp = abInputUp
M.setUnlimitedBoost = setUnlimitedBoost

return M