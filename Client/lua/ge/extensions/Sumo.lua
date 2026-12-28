local M = {}

local sock = require('socket')
local safezoneTimer = {} -- countdown of the current safezone, empty when no round is being timed

local floor = math.floor
local mod = math.fmod
local rand = math.random

local gamestate = {players = {}, settings = {}}
local alivePlayers = {}

--blocked inputs when dead
local blockedInputActionsOnRound =			{'slower_motion','faster_motion','toggle_slow_motion','modify_vehicle','vehicle_selector','saveHome','loadHome', 'reset_all_physics','toggleTraffic',										 "recover_vehicle_alt", "recover_to_last_road", "reload_vehicle", "reload_all_vehicles", "parts_selector", "dropPlayerAtCamera", "nodegrabberRender",'reset_physics','dropPlayerAtCameraNoReset',"forceField", "funBoom", "funBreak", "funExtinguish", "funFire", "funHinges", "funTires", "funRandomTire", "latchesOpen", "latchesClose","toggleWalkingMode","photomode","toggleTrackBuilder","toggleBigMap","toggleRadialMenuSandbox", "toggleRadialMenuPlayerVehicle", "toggleRadialMenuFavorites", "toggleRadialMenuMulti","appedit","pause"}
local allInputActions =									{'slower_motion','faster_motion','toggle_slow_motion','modify_vehicle','vehicle_selector','saveHome','loadHome', 'reset_all_physics','toggleTraffic', "recover_vehicle", "recover_vehicle_alt", "recover_to_last_road", "reload_vehicle", "reload_all_vehicles", "parts_selector", "dropPlayerAtCamera", "nodegrabberRender",'reset_physics','dropPlayerAtCameraNoReset',"forceField", "funBoom", "funBreak", "funExtinguish", "funFire", "funHinges", "funTires", "funRandomTire", "latchesOpen", "latchesClose","toggleWalkingMode","photomode","toggleTrackBuilder","toggleBigMap","toggleRadialMenuSandbox", "toggleRadialMenuPlayerVehicle", "toggleRadialMenuFavorites", "toggleRadialMenuMulti","appedit","pause"}
--for testing with nodegrabber:
-- local blockedInputActionsOnRound =				{'slower_motion','faster_motion','toggle_slow_motion','modify_vehicle','vehicle_selector','saveHome','loadHome', 'reset_all_physics','toggleTraffic',										 "recover_vehicle_alt", "recover_to_last_road", "reload_vehicle", "reload_all_vehicles", "parts_selector", "dropPlayerAtCamera",'reset_physics','dropPlayerAtCameraNoReset',"forceField", "funBoom", "funBreak", "funExtinguish", "funFire", "funHinges", "funTires", "funRandomTire", "latchesOpen", "latchesClose","toggleWalkingMode","photomode","toggleTrackBuilder","toggleBigMap","toggleRadialMenuSandbox", "toggleRadialMenuPlayerVehicle", "toggleRadialMenuFavorites", "toggleRadialMenuMulti","appedit","pause"}
-- local allInputActions =								{'slower_motion','faster_motion','toggle_slow_motion','modify_vehicle','vehicle_selector','saveHome','loadHome', 'reset_all_physics','toggleTraffic', "recover_vehicle", "recover_vehicle_alt", "recover_to_last_road", "reload_vehicle", "reload_all_vehicles", "parts_selector", "dropPlayerAtCamera",'reset_physics','dropPlayerAtCameraNoReset',"forceField", "funBoom", "funBreak", "funExtinguish", "funFire", "funHinges", "funTires", "funRandomTire", "latchesOpen", "latchesClose","toggleWalkingMode","photomode","toggleTrackBuilder","toggleBigMap","toggleRadialMenuSandbox", "toggleRadialMenuPlayerVehicle", "toggleRadialMenuFavorites", "toggleRadialMenuMulti","appedit","pause"}

local colors = {["Red"] = {255,50,50,255},["LightBlue"] = {50,50,160,255},["Green"] = {50,255,50,255},["Yellow"] = {200,200,25,255},["Purple"] = {150,50,195,255}}
local mapData = {}
local isPlayerInCircle = false
local isPlayerBelowSpeedLimit = false
local isPlayerDead = false
local playerDiedAtTime = 0
local playerIsResetting = false
local startResettingTime = 0
local resetDelay = 1.5 --s
local resetSpeedLimitKmh = 20 -- players can only reset below this speed
local playerSpeedKmh = 0
local resetPromptVisible = false -- the SumoResetBar prompt is shown while the reset button is held
local gravityZones = {cars = {}, guides = {}} -- cars[vehicle id][trigger id] = {gravity, guide} of a zone that car is in, see onSumoGravityTrigger. guides[vehicle id] = trigger id of the zone that guides it
local spectatingPlayer = "" -- player that is being spectated

-- stage sent by the server (idle, arenaVote, vehicleSelect, round), shown by the SumoStages UI app
local sumoStage = {name = "idle"}
local stageLayoutActive = false -- the sumostage app layout is shown for the arena vote and vehicle selection
local pushSumoStageUi -- defined below, sends the stage and spectator state to the UI
local showSumoJoinPrompt -- defined below, opens the ctrl+s menu asking a new player to join the next round
local joinPromptTimer = nil -- seconds until the join prompt opens, set once the player is in the world
local JOIN_PROMPT_DELAY = 1.5 -- lets the UI settle after the welcome screen closes

local ogCamBeforeSpectating = "orbit"
local ogUIState = "multiplayer"
local sumoMenuOpen = false

local currentArena = ""
local currentLevel = ""
local lastCreatedGoalID = 1

local defaultRedFadeDistance = 20

local goalPrefabActive = false
local goalPrefabPath
local goalPrefabName
local goalPrefabObj
local goalLocation
local goalPos
local goalVecX
local goalVecY
local goalVecZ
local vecX = vec3(1,0,0)
local vecY = vec3(0,1,0)
local vecZ = vec3(0,0,1)

local obstaclesPrefabActive = false
local spawnedObstaclePrefabs = {}
local obstaclesArena = nil -- arena whose obstacles are currently spawned
local obstaclesFileVersion = 0

local debugSphereColorTriggered = ColorF(0,1,0,1)
local debugSphereColorNeutral = ColorF(1,0,0,1)
local debugView = false --make sure to set this to false for release!

local ogLuaExecute = executeLuaSandboxed

local gameRunning = false -- this is dumb but needed for comparing if gameRunning state has changed

local teleported = false
local joinNextRound = false
local sumoPickToJoin = false -- you join by picking a car in the vehicle selection or by already having one, joinNextRound does nothing then (sent by the server)
local autoSpectate = true
local motd = {}
motd.title = "This server is running Sumo"
motd.description = [[
  [color=#8D8300]Join by Spawning:[/color][br] Spawn any Car to join the game. [br]If a game is already in progress, press [b]ctrl+S[/b] to open the menu and check [b]Join Next Round[/b] to auto-spawn when the current game ends. [br]If the server lets you [b]pick a car[/b] before each round, picking one is how you join. Already have a car? Then you get a random one if you don't pick.
  [color=#8D8300]Automatic Start:[/color][br] The game starts automatically when five or more players have joined.
  [color=#8D8300]Safezone Mechanics:[/color][br] When the circle at the top is full, the safezone closes and a new smaller one appears. How long that takes depends on the arena.
  [color=#8D8300]Explosive Elimination:[/color][br] Still outside the zone when the timer runs out? You’ll explode!
  [color=#8D8300]Vehicle Reset:[/color][br] [b]Hold the reset in place button[/b] until the bar fills to repair your car. You must be outside the safezone and below 20 km/h; if you can't reset yet, holding the button tells you why.
  [color=#8D8300]No Resets After Death:[/color][br] Once eliminated, all reset functions are disabled until the round ends.
  [color=#8D8300]Victory Conditions:[/color][br] You win by being the last player standing, or by being among the survivors after 5 minutes.
  [color=#8D8300]Scoring:[/color][br] You earn 1 point for every safezone you survive. Winners get bonus points equal to zones survived.

  [color=#7F7F00][i][right]Brought to you by Julianstap & the BeamMP team![/right][/i][/color]
]]
motd.type = "htmlOnly" -- htmlOnly: simple (large) motd || selectableVehicle: motd with the ability to select a vehicle
motd.enabled = true

local newArena = {}
newArena.goals = {}
newArena.spawnLocations = {}

local triggersThatPlayerIsIn = 0

local logTag = "Sumo"

function dump(o)
    if type(o) == 'table' then
       local s = '{ '
       for k,v in pairs(o) do
          if type(k) ~= 'number' then k = '"'..k..'"' end
          s = s .. '['..k..'] = ' .. dump(v) .. ','
       end
       return s .. '} '
    else
       return tostring(o)
    end
end

function distance(vec1, vec2)
	return math.sqrt((vec2.x-vec1.x)^2 + (vec2.y-vec1.y)^2 + (vec2.z-vec1.z)^2)
end

function angle2D(vec1, vec2) --in degrees, because I thought it would be less conversions
	-- if vec1 == nil or vec2 == nil then return end
	local angle = math.atan2( vec1.y - vec2.y, vec2.x - vec1.x)
	return angle * (180 / math.pi)
end

local function isSittingOut() -- you had no car and didn't pick one when this round was set up: a car you got since stays out of it
	return gamestate.gameRunning == true and gamestate.pickToJoin == true and not (gamestate.players and gamestate.players[MPConfig.getNickname()])
end

local function updateAlivePlayers()
	alivePlayers = {}
	for playername, player in pairs(gamestate.players) do
		if not player.dead and playername ~= MPConfig.getNickname() then
			table.insert(alivePlayers, playername)
		end
	end
	table.sort(alivePlayers) -- stable order for cycling through players while spectating
	--guihooks.trigger('setSumoPlayerList', alivePlayers)
end

local function getPlayerList()
	updateAlivePlayers()
	guihooks.trigger('setSumoPlayerList', alivePlayers)
	if spectatingPlayer ~= "" then
		guihooks.trigger('setSpectatingPlayer', spectatingPlayer)
	end
end

-- The spectator helicopter hovers above the car it follows, or below it while the car is upside down in a
-- reverse gravity zone. HeliCam takes a negative altitude as the distance to keep below the car.
-- In arenas with a roof it stays between the car and the roof (or the floor, for an upside down car).
-- In an arena we fly it ourselves (HeliCam only when the arena is unknown, in the open with the car in sight):
-- a damped spring pulls it to a free spot around the car, on the side away from the arena's middle where it can,
-- so on SpiralTree it watches from outside the spiral, not from above the tree. The spot eases around the car
-- instead of jumping, so the picture moves smoothly. A teleport is the last resort.
-- Spectating a car starts with the game's own camera on it, and the helicopter takes over from right where that
-- camera is. Switching to another car while the helicopter flies keeps it in the air: it glides over to that car,
-- higher on the way when something is in between, and watches it from the same side as the last car.
-- The player can fly it around the car with the left stick of a controller (SumoGamepad.lua), to look past something. It stays where they leave it, until a wall gets in between or they go to another car.
-- (Vectors are read by their x, y and z only, the tests stand in plain tables for vec3.)
sumoHeli = {
	DISTANCE = 25, -- m above or below the car, also the radius around it. Less when there is no room
	JUMP_COOLDOWN = 2, -- s, a car bouncing on the edge of a zone shouldn't make the picture jump every time
	UPDATE_INTERVAL = 0.25, -- s
	MAX_BLOCKED = 3, -- s, teleport to a free spot when flying there hasn't brought the car back in sight by then
	FAR = 80, -- m, teleport instead of flying when the car is this far away, after a respawn
	ASSIST_TIME = 2, -- s, we keep flying the helicopter this long after the car was last hidden, then HeliCam takes over
	FOLLOW_RATE = 2.5, -- 1/s, how stiffly the helicopter is pulled to its spot, critically damped so it doesn't overshoot
	MAX_ACCEL = 30, -- m/s², caps that pull after a big change of spot
	SPOT_TIME = 0.6, -- s, the spot around the car takes about this long to glide to a new angle, radius or height
	CAR_VEL_TIME = 0.4, -- s, the helicopter goes along with the car's smoothed speed: a car rocking back and forth doesn't shake it
	FLY_OUTSIDE = true, -- fly it ourselves whenever the arena is known, to keep it outside. false: only under a roof or while the car is hidden
	OUTWARD_MIN = 6, -- m, closer than this to the arena's middle the car has no outside, the spot stays where it is
	FURTHER = 1.4, -- times the radius, how much further out it tries when the outward spot is blocked, before going lower
	LOWER = 0.5, -- times the height, how low it goes when the outward spot is blocked
	TURN_RATE = math.pi / 2, -- rad/s, the most the spot turns around the car, so it eases around the outside instead of crossing over
	ROT_SMOOTHER = 2.5, -- HeliCam's look-at smoothing while spectating. It aims ahead of the car, so the aim flips when the car reverses
	DEFAULT_ROT_SMOOTHER = 5, -- HeliCam's own, put back after spectating
	HANDOVER_TIME = 0.6, -- s, the game's camera shows the newly spectated car this long before the helicopter takes over
	HANDOVER_NEAR = 30, -- m, the helicopter takes over only once the game's camera is this close to the car,
	HANDOVER_WAIT = 2, -- s, or this much longer at most
	GLIDE_SPEED = 20, -- m/s, average speed at which the helicopter glides to the next car, within these times:
	GLIDE_MIN = 1.5, -- s
	GLIDE_MAX = 5, -- s
	GLIDE_LIFT = 20, -- m, at most this much higher halfway when something is in between
	GLIDE_FAR = 500, -- m, cut to the next car only when it is nowhere near the arena
	GLIDE_ROT_SMOOTHER = 1.8, -- the camera turns to the next car calmly too
	STICK_DEAD = 0.05, -- less than this is a stick that doesn't rest exactly in the middle
	STICK_TURN = 0.8, -- rad/s around the car with the stick all the way over
	STICK_TILT = 0.4, -- rad/s higher or lower
	STICK_TIME = 0.35, -- s, how gently that starts and stops
	STICK_LOW = math.rad(8), -- the lowest and highest the player can go, seen from the car
	STICK_HIGH = math.rad(75),
	STICK_ROT_SMOOTHER = 9, -- the camera has to keep up while turning around the car
	STICK_BLOCKED = 1, -- s, a wall in between this long and it finds its own spot again
	manual = nil, -- where the player steered it: angle, tilt and distance from the car, turn and rise (rad/s), last (offset)
	glide = nil, -- while gliding: time, duration, from (offset from the new car), last (offset in the last frame), fov (at the start)
	pending = nil, -- vehicle id the game's camera shows, waiting for the helicopter
	untilHandover = 0,
	upsideDownCars = {}, -- by vehicle id, every car that is in a reverse gravity zone
	target = nil, -- vehicle id of the spectated car
	below = false, -- which side of the car the helicopter is on
	height = nil, -- m, what HeliCam was last told to use
	angle = 0, -- direction from the car to the helicopter's free spot, and how far away it is
	radius = 25,
	spotHeight = nil, -- m, the spot's height above (or below) the car: lower than height when the outward spot is blocked
	offset = nil, -- where the helicopter is flown to, from the car: glides towards the spot above
	vel = nil, -- the velocity we last gave the helicopter
	carVel = nil, -- the car's smoothed velocity
	lastCam = nil, -- camera position in the last frame, and the camera's velocity from it
	camVel = nil,
	assist = 0, -- s, how much longer we fly the helicopter
	blocked = 0, -- s, how long the car has been out of sight
	untilUpdate = 0,
	lastJump = 0
}

-- The helicopter was just spawned above this car. from: put it right there (where the game's camera was),
-- without from it jumps to a free spot, HeliCam spawns it 20 m up, which can be above the roof.
function sumoHeli.follow(vehID, from)
	sumoHeli.manual = nil
	sumoHeli.target = vehID
	sumoHeli.below = from and sumoHeli.upsideDownCars[vehID] == true or nil -- nil: always place it
	sumoHeli.height = from and math.huge or sumoHeli.DISTANCE -- still tell HeliCam the height
	sumoHeli.blocked = 0
	sumoHeli.lastJump = 0
	sumoHeli.assist = 0
	sumoHeli.offset, sumoHeli.vel, sumoHeli.carVel, sumoHeli.lastCam, sumoHeli.camVel = nil, nil, nil, nil, nil
	if HeliCam.setRotSmoother then HeliCam.setRotSmoother(sumoHeli.ROT_SMOOTHER) end
	sumoHeli.update()
	if sumoHeli.height == math.huge then sumoHeli.height = sumoHeli.DISTANCE end
	if from then sumoHeli.place(from) end
end

-- Puts the helicopter so its camera is right at pos. HeliCam.teleport adds its altitude to the ground below the spot.
function sumoHeli.place(pos)
	local z = pos.z + 1 -- HeliCam's camera hangs 1 m under the helicopter
	local ground = be:getSurfaceHeightBelow(vec3(pos.x, pos.y, z + 2))
	HeliCam.setAltitude((type(ground) ~= "number" or ground < -1e10) and 0 or z - ground)
	HeliCam.teleport(vec3(pos.x, pos.y, z))
	HeliCam.setAltitude(sumoHeli.height)
	sumoHeli.lastCam, sumoHeli.camVel = nil, nil
end

function sumoHeli.spectate(vehID) -- the game's camera goes to the car now, the helicopter follows in waitForHandover
	sumoHeli.endGlide()
	sumoHeli.target = nil
	sumoHeli.pending, sumoHeli.untilHandover = vehID, sumoHeli.HANDOVER_TIME
	core_camera.setByName(0, "orbit")
	core_camera.resetCamera(0)
end

function sumoHeli.waitForHandover(dt)
	sumoHeli.untilHandover = sumoHeli.untilHandover - dt
	local vehicle = getObjectByID(sumoHeli.pending)
	if vehicle then
		if sumoHeli.untilHandover > 0 then return end
		local pos, cam = vehicle:getPosition(), core_camera.getPosition()
		local dx, dy, dz = cam.x - pos.x, cam.y - pos.y, cam.z - pos.z
		local near = dx * dx + dy * dy + dz * dz <= sumoHeli.HANDOVER_NEAR * sumoHeli.HANDOVER_NEAR
		if not near and sumoHeli.untilHandover > -sumoHeli.HANDOVER_WAIT then return end
	end
	local vehID, from = sumoHeli.pending, vehicle and core_camera.getPosition()
	sumoHeli.pending = nil
	HeliCam.setAllInOne(vehID, 3, sumoHeli.DISTANCE, sumoHeli.DISTANCE, false)
	sumoHeli.follow(vehID, from and vec3(from.x, from.y, from.z))
	HeliCam.toggleUiRender(false) --somehow need to call this twice to not make the UI spawn
	HeliCam.toggleUiRender(false)
end

-- The direction the helicopter watches this car from, and how steeply (always positive, also from below)
function sumoHeli.viewFrom(cam, vehicle)
	local pos = vehicle and vehicle:getPosition()
	if sumoHeli.manual or sumoHeli.glide or not pos then -- where it is flying to
		return sumoHeli.angle, math.atan2(math.abs(sumoHeli.spotHeight or sumoHeli.DISTANCE), sumoHeli.radius)
	end
	local dx, dy = cam.x - pos.x, cam.y - pos.y
	return math.atan2(dy, dx), math.atan2(math.abs(cam.z - pos.z), math.sqrt(dx * dx + dy * dy))
end

function sumoHeli.manualDistance() -- as far away as it would be by itself, within the room there is above (or below) the car
	local room = math.abs(sumoHeli.height)
	return math.sqrt(room * room + math.min(sumoHeli.DISTANCE, math.max(8, room * 1.2)) ^ 2)
end

function sumoHeli.limitTilt(tilt, distance) -- tilt: positive on its own side of the car
	local high = math.min(sumoHeli.STICK_HIGH, math.asin(math.min(1, math.abs(sumoHeli.height) / math.max(distance, 0.1))))
	return math.max(sumoHeli.STICK_LOW, math.min(math.max(high, sumoHeli.STICK_LOW), tilt))
end

-- A spot like the ones the player flies to, on the side of the car where the helicopter has to be
function sumoHeli.manualSpot(angle, tilt)
	local distance = sumoHeli.manualDistance()
	tilt = sumoHeli.limitTilt(tilt, distance) * (sumoHeli.below and -1 or 1)
	local flat = math.cos(tilt) * distance
	return { angle = angle, tilt = tilt, distance = distance, turn = 0, rise = 0,
		last = vec3(math.cos(angle) * flat, math.sin(angle) * flat, math.sin(tilt) * distance) }
end

-- Switches the flying helicopter to another car. Returns false when there is none, spectating then starts from the car.
function sumoHeli.switchTo(vehID)
	local vehicle = sumoHeli.target and core_camera.getActiveCamName(0) == "helicam" and getObjectByID(vehID)
	if not vehicle then return false end
	if vehID == sumoHeli.target then return true end
	local cam, old = core_camera.getPosition(), getObjectByID(sumoHeli.target)
	cam = vec3(cam.x, cam.y, cam.z)
	local angle, tilt = sumoHeli.viewFrom(cam, old)
	sumoHeli.endGlide()
	sumoHeli.letGo()
	local fov = core_camera.getFovDeg()
	local isAutoFov = old and math.abs(fov - sumoHeli.autoFov(cam, old:getPosition())) < 1 -- players can turn HeliCam's zoom off
	HeliCam.setTarget(vehID)
	sumoHeli.target = vehID
	sumoHeli.below = sumoHeli.upsideDownCars[vehID] == true
	sumoHeli.height = math.huge -- still tell HeliCam the height
	sumoHeli.blocked, sumoHeli.untilUpdate = 0, sumoHeli.UPDATE_INTERVAL
	sumoHeli.lastCam, sumoHeli.camVel = nil, nil -- carVel stays, it eases to the new car's
	sumoHeli.update()

	local pos, velocity = vehicle:getPosition(), vehicle:getVelocity()
	local eye = vec3(pos.x, pos.y, pos.z + (sumoHeli.below and -1 or 1))
	local dx, dy, dz = cam.x - eye.x, cam.y - eye.y, cam.z - eye.z
	local spot = sumoHeli.manualSpot(angle, tilt)
	if sumoHeli.canSee(eye, eye.x + spot.last.x, eye.y + spot.last.y, eye.z + spot.last.z) then
		sumoHeli.manual = spot
		sumoHeli.angle, sumoHeli.radius, sumoHeli.spotHeight = spot.angle, math.sqrt(spot.last.x ^ 2 + spot.last.y ^ 2), spot.last.z
	else
		sumoHeli.angle, sumoHeli.radius, sumoHeli.spotHeight = sumoHeli.findSpot(eye, velocity, sumoHeli.height, angle)
	end
	local goal = vec3(math.cos(sumoHeli.angle) * sumoHeli.radius, math.sin(sumoHeli.angle) * sumoHeli.radius, sumoHeli.spotHeight)
	local gx, gy, gz = goal.x - dx, goal.y - dy, goal.z - dz
	local distance = math.sqrt(gx * gx + gy * gy + gz * gz)
	sumoHeli.assist = sumoHeli.ASSIST_TIME
	if distance > sumoHeli.GLIDE_FAR then
		sumoHeli.manual = nil
		sumoHeli.place(vec3(eye.x + goal.x, eye.y + goal.y, eye.z + goal.z))
		core_camera:setRotation(quatFromDir(vec3(-goal.x, -goal.y, -goal.z):normalized(), vec3(0, 0, 1))) -- don't turn from where the last car was
		sumoHeli.offset, sumoHeli.carVel = goal, vec3(velocity.x, velocity.y, velocity.z)
		sumoHeli.vel = vec3(velocity.x, velocity.y, velocity.z)
		HeliCam.setVelocity(sumoHeli.vel)
		return true
	end
	local lift = 0
	if goal.z > 0 and not sumoHeli.canSee(cam, eye.x + goal.x, eye.y + goal.y, eye.z + goal.z) then
		lift = math.min(sumoHeli.GLIDE_LIFT, distance * 0.3)
		lift = math.max(0, math.min(lift, castRayStatic(cam, vec3(0, 0, 1), lift + 2, true) - 2)) -- not through a roof
	end
	local offset = vec3(dx, dy, dz)
	sumoHeli.glide = {
		lift = lift,
		time = 0,
		duration = math.max(sumoHeli.GLIDE_MIN, math.min(sumoHeli.GLIDE_MAX, distance / sumoHeli.GLIDE_SPEED)),
		from = offset,
		last = offset,
		fov = isAutoFov and fov or nil
	}
	if isAutoFov then HeliCam.toggleAutoFov(false) end -- it zooms by the distance to the car, which jumps now
	if HeliCam.setRotSmoother then HeliCam.setRotSmoother(sumoHeli.GLIDE_ROT_SMOOTHER) end
	return true
end

function sumoHeli.autoFov(cam, pos) -- how far HeliCam zooms in by itself
	local dx, dy, dz = cam.x - pos.x, cam.y - pos.y, cam.z - pos.z
	return math.max(10, 40 - math.sqrt(dx * dx + dy * dy + dz * dz) / 200 * 40)
end

-- The velocity that follows a path around the car: the car's, the path's, and what brings it back where it should be by now
function sumoHeli.pathVelocity(eye, cam, last, offset, dt)
	local car = sumoHeli.carVel
	local function speed(axis)
		return car[axis] + (offset[axis] - last[axis]) / dt + (eye[axis] + last[axis] - cam[axis]) * 4
	end
	return vec3(speed("x"), speed("y"), speed("z"))
end

-- Flies from the last car to the spot at the new one: starts and ends gently, and goes along with the new car.
function sumoHeli.glideOver(eye, pos, cam, dt)
	local glide = sumoHeli.glide
	glide.time = math.min(glide.duration, glide.time + dt)
	local part = glide.time / glide.duration
	part = part * part * (3 - 2 * part)
	local goal = vec3(math.cos(sumoHeli.angle) * sumoHeli.radius, math.sin(sumoHeli.angle) * sumoHeli.radius, sumoHeli.spotHeight)
	local offset, car = sumoHeli.ease(glide.from, goal, part), sumoHeli.carVel
	offset.z = offset.z + glide.lift * 4 * part * (1 - part)
	sumoHeli.vel = sumoHeli.pathVelocity(eye, cam, glide.last, offset, dt)
	HeliCam.setVelocity(sumoHeli.vel)
	sumoHeli.offset, glide.last = offset, offset
	if glide.fov then core_camera:setFOV(glide.fov + (sumoHeli.autoFov(cam, pos) - glide.fov) * part) end
	if glide.time >= glide.duration then
		sumoHeli.vel = vec3(car.x, car.y, car.z)
		sumoHeli.endGlide()
	end
end

function sumoHeli.endGlide()
	local glide = sumoHeli.glide
	if not glide then return end
	sumoHeli.glide = nil
	if glide.fov then HeliCam.toggleAutoFov(true) end
	if HeliCam.setRotSmoother then HeliCam.setRotSmoother(sumoHeli.ROT_SMOOTHER) end
end

function sumoHeli.stop()
	sumoHeli.endGlide()
	sumoHeli.letGo()
	if sumoHeli.target then
		HeliCam.setAltitude(sumoHeli.DISTANCE)
		HeliCam.setRadius(sumoHeli.DISTANCE)
		if HeliCam.setRotSmoother then HeliCam.setRotSmoother(sumoHeli.DEFAULT_ROT_SMOOTHER) end
	end
	sumoHeli.target, sumoHeli.pending = nil, nil
	sumoHeli.below = false
	sumoHeli.assist = 0
end

function sumoHeli.setUpsideDown(vehID, state)
	sumoHeli.upsideDownCars[vehID] = state or nil
	if vehID ~= sumoHeli.target then return end
	if sumoHeli.glide and sumoHeli.below ~= (state == true) then sumoHeli.endGlide() end -- it has to go to the other side now
	sumoHeli.update()
end

function sumoHeli.upSign(vehID) -- which way is up for this car: 1 normally, -1 in reverse gravity (the crown and the arrow use it)
	return sumoHeli.upsideDownCars[vehID] and -1 or 1
end

function sumoHeli.update()
	local vehicle = HeliCam and sumoHeli.target and getObjectByID(sumoHeli.target)
	if not vehicle then return end
	local below = sumoHeli.upsideDownCars[sumoHeli.target] == true
	local up = below and -1 or 1
	local pos = vehicle:getPosition()
	local eye = vec3(pos.x, pos.y, pos.z + up) -- a bit off the ground the car stands on
	local room = castRayStatic(eye, vec3(0, 0, up), sumoHeli.DISTANCE + 2, true) -- up to the roof, or down to the floor
	local height = math.max(3, math.min(sumoHeli.DISTANCE, room - 1)) * up
	if below ~= sumoHeli.below or math.abs(height - sumoHeli.height) > 0.5 then -- only on a change, players can adjust it with HeliCam's keys
		sumoHeli.height, sumoHeli.spotHeight = height, height
		HeliCam.setAltitude(height)
		HeliCam.setRadius(math.max(8, math.min(sumoHeli.DISTANCE, math.abs(height) * 1.2))) -- closer in low arenas, fewer walls in between
	end
	if below ~= sumoHeli.below then
		sumoHeli.below = below
		sumoHeli.jump(eye, vehicle:getVelocity())
	end
end

function sumoHeli.canSee(from, x, y, z)
	local dx, dy, dz = x - from.x, y - from.y, z - from.z
	local distance = math.sqrt(dx * dx + dy * dy + dz * dz)
	if distance < 0.1 then return true end
	return castRayStatic(from, vec3(dx / distance, dy / distance, dz / distance), distance, true) >= distance
end

-- The middle of the arena: of its spawns, or of its goals. nil without an arena.
function sumoHeli.centre()
	local arena = mapData.arenaData and mapData.arenaData[currentArena]
	local points = arena and ((arena.spawnLocations and #arena.spawnLocations > 0) and arena.spawnLocations or arena.goals)
	if not points or #points == 0 then return end
	local x, y = 0, 0
	for _, point in ipairs(points) do x, y = x + point.x, y + point.y end
	return { x = x / #points, y = y / #points }
end

function sumoHeli.outward(eye) -- direction from the arena's middle to the car, nil when there is none
	local centre = sumoHeli.centre()
	if not centre then return end
	local dx, dy = eye.x - centre.x, eye.y - centre.y
	if dx * dx + dy * dy < sumoHeli.OUTWARD_MIN * sumoHeli.OUTWARD_MIN then return end
	return math.atan2(dy, dx)
end

function sumoHeli.wrap(angle) -- the same angle between -pi and pi
	return (angle + math.pi) % (2 * math.pi) - math.pi
end

-- Picks a spot around the car that sees it now and half a second further on, outside first: in the outer half,
-- the nearest to straight out, the camera's own side first. Where the turn above blocks it, further out, then lower.
-- An outer spot that only sees the car now beats the inner half, closer in comes after that, straight above is last.
-- Returns the angle, the distance and the height of the spot.
function sumoHeli.findSpot(eye, velocity, height, angle)
	local radius = math.max(8, math.min(sumoHeli.DISTANCE, math.abs(height) * 1.2))
	local ahead = vec3(eye.x + velocity.x * 0.5, eye.y + velocity.y * 0.5, eye.z)
	local out = sumoHeli.outward(eye) or angle
	local side = sumoHeli.wrap(angle - out) < 0 and -1 or 1
	local further, lower = radius * sumoHeli.FURTHER, height * sumoHeli.LOWER
	local fallback
	local function try(turned, distance, h)
		local x, y = math.cos(turned) * distance, math.sin(turned) * distance
		if not sumoHeli.canSee(eye, eye.x + x, eye.y + y, eye.z + h) then return end
		if sumoHeli.canSee(ahead, ahead.x + x, ahead.y + y, ahead.z + h) then return { turned, distance, h } end
		fallback = fallback or { turned, distance, h }
	end
	local function around(steps) -- the angles this many 30 degree steps away from straight out
		if steps == 0 then return { out } end
		return { out + side * steps * math.pi / 6, out - side * steps * math.pi / 6 }
	end
	local found
	for steps = 0, 3 do
		for _, turned in ipairs(around(steps)) do
			found = try(turned, radius, height) or try(turned, further, height) or try(turned, radius, lower) or try(turned, further, lower)
			if found then return found[1], found[2], found[3] end
		end
	end
	if fallback then return fallback[1], fallback[2], fallback[3] end
	for _, part in ipairs({ 1, 0.6, 0.3 }) do
		for steps = part == 1 and 4 or 0, 6 do
			for _, turned in ipairs(around(steps)) do
				found = try(turned, radius * part, height)
				if found then return found[1], found[2], found[3] end
			end
		end
	end
	if fallback then return fallback[1], fallback[2], fallback[3] end
	return angle, 1, height -- straight above or below the car is always free
end

function sumoHeli.ease(from, to, amount) -- from a part of the way to to
	return vec3(from.x + (to.x - from.x) * amount, from.y + (to.y - from.y) * amount, from.z + (to.z - from.z) * amount)
end

-- The last resort: teleport to a free spot, when the car respawned far away or stayed hidden while we flew.
function sumoHeli.jump(eye, velocity)
	local now = sock.gettime()
	if now - sumoHeli.lastJump < sumoHeli.JUMP_COOLDOWN then return end
	sumoHeli.lastJump = now
	sumoHeli.blocked = 0
	sumoHeli.letGo()
	local cam = core_camera.getPosition()
	sumoHeli.angle, sumoHeli.radius, sumoHeli.spotHeight = sumoHeli.findSpot(eye, velocity, sumoHeli.height, math.atan2(cam.y - eye.y, cam.x - eye.x))
	local x, y = math.cos(sumoHeli.angle) * sumoHeli.radius, math.sin(sumoHeli.angle) * sumoHeli.radius
	HeliCam.teleport(vec3(eye.x + x, eye.y + y, eye.z)) -- at HeliCam's altitude, flying brings it lower when the spot is
	sumoHeli.offset, sumoHeli.vel = vec3(x, y, sumoHeli.height), vec3(0, 0, 0) -- teleport stops it
	sumoHeli.lastCam, sumoHeli.camVel = nil, nil
end

-- Smooths the car's velocity, and measures the camera's, so we can take over from HeliCam at the speed it flies.
function sumoHeli.trackSpeeds(velocity, cam, dt)
	local carVel = sumoHeli.carVel
	sumoHeli.carVel = carVel and sumoHeli.ease(carVel, velocity, 1 - math.exp(-dt / sumoHeli.CAR_VEL_TIME)) or vec3(velocity.x, velocity.y, velocity.z)
	local last = sumoHeli.lastCam
	if last then
		local camVel = vec3((cam.x - last.x) / dt, (cam.y - last.y) / dt, (cam.z - last.z) / dt)
		sumoHeli.camVel = sumoHeli.camVel and sumoHeli.ease(sumoHeli.camVel, camVel, 1 - math.exp(-dt / 0.1)) or camVel
	end
	sumoHeli.lastCam = vec3(cam.x, cam.y, cam.z)
	return sumoHeli.carVel
end

function sumoHeli.takeOver(eye, cam) -- start flying from where the helicopter is, as fast as it goes
	local dx, dy = cam.x - eye.x, cam.y - eye.y
	sumoHeli.angle, sumoHeli.radius = math.atan2(dy, dx), math.sqrt(dx * dx + dy * dy)
	sumoHeli.offset = vec3(dx, dy, cam.z - eye.z)
	local vel = sumoHeli.camVel or sumoHeli.carVel
	sumoHeli.vel = vec3(vel.x, vel.y, vel.z)
end

-- HeliCam trails a driving car by tens of meters, too far to keep it in sight under a roof, and doesn't know the outside.
function sumoHeli.steer(eye, cam, dt)
	local goal = vec3(math.cos(sumoHeli.angle) * sumoHeli.radius, math.sin(sumoHeli.angle) * sumoHeli.radius, sumoHeli.spotHeight or sumoHeli.height)
	local offset = sumoHeli.ease(sumoHeli.offset or goal, goal, 1 - math.exp(-dt / sumoHeli.SPOT_TIME))
	sumoHeli.offset = offset
	local car, vel, rate = sumoHeli.carVel, sumoHeli.vel or sumoHeli.carVel, sumoHeli.FOLLOW_RATE
	local ax = (eye.x + offset.x - cam.x) * rate * rate + (car.x - vel.x) * 2 * rate
	local ay = (eye.y + offset.y - cam.y) * rate * rate + (car.y - vel.y) * 2 * rate
	local az = (eye.z + offset.z - cam.z) * rate * rate + (car.z - vel.z) * 2 * rate
	local accel = math.sqrt(ax * ax + ay * ay + az * az)
	local scale = dt * math.min(1, sumoHeli.MAX_ACCEL / math.max(accel, 0.001))
	sumoHeli.vel = vec3(vel.x + ax * scale, vel.y + ay * scale, vel.z + az * scale)
	HeliCam.setVelocity(sumoHeli.vel)
end

function sumoHeli.stick() -- where the player flies it: to the right and up, both -1 to 1
	local stick = SumoGamepad and SumoGamepad.stick
	if type(stick) ~= "table" then return 0, 0 end
	local function axis(value)
		return math.abs(value) > sumoHeli.STICK_DEAD and math.max(-1, math.min(1, value)) or 0
	end
	return axis(stick.right), axis(stick.up)
end

function sumoHeli.isFlying()
	return sumoHeli.target ~= nil and not sumoHeli.pending and core_camera.getActiveCamName(0) == "helicam"
end

-- Flies the helicopter around the car. Returns false while it finds its own spot.
function sumoHeli.steerByHand(eye, cam, dt)
	local right, up = sumoHeli.stick()
	local isSteering = right ~= 0 or up ~= 0
	local manual = sumoHeli.manual
	if not manual then
		if not isSteering then return false end
		local dx, dy, dz = cam.x - eye.x, cam.y - eye.y, cam.z - eye.z -- from where it is now
		local flat = math.sqrt(dx * dx + dy * dy)
		manual = { angle = math.atan2(dy, dx), tilt = math.atan2(dz, flat), distance = math.sqrt(flat * flat + dz * dz),
			turn = 0, rise = 0, last = vec3(dx, dy, dz) }
		sumoHeli.manual = manual
	end
	manual.isSteering = isSteering
	if isSteering then sumoHeli.blocked = 0 end
	local gently = 1 - math.exp(-dt / sumoHeli.STICK_TIME)
	manual.turn = manual.turn + (right * sumoHeli.STICK_TURN - manual.turn) * gently
	manual.rise = manual.rise + (up * sumoHeli.STICK_TILT - manual.rise) * gently
	manual.angle = sumoHeli.wrap(manual.angle + manual.turn * dt)
	manual.distance = manual.distance + (sumoHeli.manualDistance() - manual.distance) * (1 - math.exp(-dt))
	local side = sumoHeli.below and -1 or 1
	local tilt = sumoHeli.limitTilt(side * (manual.tilt + manual.rise * dt), manual.distance) * side
	manual.tilt = manual.tilt + math.max(-dt, math.min(dt, tilt - manual.tilt)) -- eases in when it started outside the limits
	local flat = math.cos(manual.tilt) * manual.distance
	local offset = vec3(math.cos(manual.angle) * flat, math.sin(manual.angle) * flat, math.sin(manual.tilt) * manual.distance)
	local wanted = sumoHeli.pathVelocity(eye, cam, manual.last, offset, dt)
	sumoHeli.vel = sumoHeli.ease(sumoHeli.vel or sumoHeli.camVel or sumoHeli.carVel, wanted, 1 - math.exp(-dt / 0.1))
	HeliCam.setVelocity(sumoHeli.vel)
	manual.last = offset
	-- where its own flying goes on from
	sumoHeli.angle, sumoHeli.radius, sumoHeli.spotHeight, sumoHeli.offset = manual.angle, flat, offset.z, offset
	sumoHeli.assist = sumoHeli.ASSIST_TIME
	local isTurning = isSteering or math.abs(manual.turn) + math.abs(manual.rise) > 0.02
	if isTurning ~= manual.isTurning then
		manual.isTurning = isTurning
		if HeliCam.setRotSmoother then HeliCam.setRotSmoother(isTurning and sumoHeli.STICK_ROT_SMOOTHER or sumoHeli.ROT_SMOOTHER) end
	end
	return true
end

function sumoHeli.letGo() -- it finds its own spot again
	if not sumoHeli.manual then return end
	sumoHeli.manual = nil
	if HeliCam.setRotSmoother then HeliCam.setRotSmoother(sumoHeli.ROT_SMOOTHER) end
end

function sumoHeli.tick(dt)
	if sumoHeli.pending then return sumoHeli.waitForHandover(dt) end
	if not sumoHeli.target then return end
	sumoHeli.untilUpdate = sumoHeli.untilUpdate - dt
	local isUpdate = sumoHeli.untilUpdate <= 0 and not sumoHeli.glide
	if isUpdate then
		sumoHeli.untilUpdate = sumoHeli.UPDATE_INTERVAL
		sumoHeli.update()
	end
	local vehicle = getObjectByID(sumoHeli.target)
	if not vehicle or core_camera.getActiveCamName(0) ~= "helicam" or dt <= 0 then
		sumoHeli.lastCam = nil
		if dt > 0 then sumoHeli.endGlide() end
		return
	end
	local pos, cam = vehicle:getPosition(), core_camera.getPosition()
	local velocity = sumoHeli.trackSpeeds(vehicle:getVelocity(), cam, dt)
	local eye = vec3(pos.x, pos.y, pos.z + (sumoHeli.below and -1 or 1))
	if sumoHeli.glide then return sumoHeli.glideOver(eye, pos, cam, dt) end
	if isUpdate then
		local dx, dy, dz = cam.x - eye.x, cam.y - eye.y, cam.z - eye.z
		if dx * dx + dy * dy + dz * dz > sumoHeli.FAR * sumoHeli.FAR then return sumoHeli.jump(eye, velocity) end
		local seen = sumoHeli.canSee(eye, cam.x, cam.y, cam.z)
		sumoHeli.blocked = seen and 0 or sumoHeli.blocked + sumoHeli.UPDATE_INTERVAL
		if not seen or math.abs(sumoHeli.height) < sumoHeli.DISTANCE or (sumoHeli.FLY_OUTSIDE and sumoHeli.centre()) then -- hidden, under a roof, or in an arena
			if sumoHeli.assist <= 0 and not sumoHeli.manual then sumoHeli.takeOver(eye, cam) end
			sumoHeli.assist = sumoHeli.ASSIST_TIME
		end
		if sumoHeli.manual and not sumoHeli.manual.isSteering and sumoHeli.blocked >= sumoHeli.STICK_BLOCKED then sumoHeli.letGo() end
		if sumoHeli.assist > 0 and not sumoHeli.manual then
			local angle, radius, height = sumoHeli.findSpot(eye, velocity, sumoHeli.height, sumoHeli.angle)
			local most = sumoHeli.TURN_RATE * sumoHeli.UPDATE_INTERVAL -- eases around the car, doesn't cross over it
			sumoHeli.angle = sumoHeli.angle + math.max(-most, math.min(most, sumoHeli.wrap(angle - sumoHeli.angle)))
			sumoHeli.radius, sumoHeli.spotHeight = radius, height
		end
		if sumoHeli.blocked >= sumoHeli.MAX_BLOCKED then return sumoHeli.jump(eye, velocity) end
	end
	if sumoHeli.steerByHand(eye, cam, dt) then return end
	if sumoHeli.assist > 0 then
		sumoHeli.assist = sumoHeli.assist - dt
		sumoHeli.steer(eye, cam, dt)
	end
end

local function spectatePlayer(playername)
	--updateAlivePlayers()
	local activeCam = core_camera.getActiveCamName(0)
	if spectatingPlayer == "" and activeCam ~= "external" and activeCam ~= "helicam" then -- while spectating it can be the orbit camera, before the helicopter comes
		ogCamBeforeSpectating = core_camera.getActiveCamName(0)
	end
	if HeliCam then
		local gameVehID = 0
		if not MPVehicleGE.getPlayerByName(playername) then 
			print("No player by the name of " .. playername .. " the player list is: " .. dump(MPVehicleGE.getPlayers))
			return
		end 
		for _, vehicleData in pairs(MPVehicleGE.getPlayerByName(playername).vehicles) do gameVehID = vehicleData.gameVehicleID break end
		if spectatingPlayer == "" or not sumoHeli.switchTo(gameVehID) then
			if spectatingPlayer ~= "" then
				sumoHeli.endGlide() -- first, HeliCam ignores its settings without a helicopter
				HeliCam.despawnHeli()
			end
			MPVehicleGE.focusCameraOnPlayer(playername)
			sumoHeli.spectate(gameVehID)
		end
	else
		MPVehicleGE.focusCameraOnPlayer(playername)
		core_camera.setByName(0,"external")
		core_camera.resetCamera(0)
	end
	spectatingPlayer = playername
	guihooks.trigger('setSpectatingPlayer', spectatingPlayer)
	pushSumoStageUi()
end

local function sumoSpectateCycle(direction) -- spectate the next (1) or previous (-1) alive player
	updateAlivePlayers()
	local count = #alivePlayers
	if count == 0 then return end
	local index = 0
	for i, name in ipairs(alivePlayers) do
		if name == spectatingPlayer then index = i break end
	end
	if index == 0 then
		index = direction < 0 and count or 1
	else
		index = ((index - 1 + direction) % count) + 1
	end
	spectatePlayer(alivePlayers[index])
end

function sumoSpectateAlivePlayer()
	updateAlivePlayers()
	guihooks.trigger('setSumoPlayerList', alivePlayers) 
	for _, playername in pairs(alivePlayers) do
		if playername ~= MPConfig.getNickname() then
			spectatePlayer(playername)
			--guihooks.trigger('spectatePlayerByName', playername)
			break
		end
	end
end

function sumoStopSpectating()
	spectatingPlayer = ""
	MPVehicleGE.focusCameraOnPlayer(MPConfig.getNickname())
	if HeliCam then
		sumoHeli.stop()
		HeliCam.despawnHeli()
	end
	print(ogCamBeforeSpectating)
	core_camera.setByName(0,ogCamBeforeSpectating)
	core_camera.resetCamera(0)
	pushSumoStageUi()
end

function resetSumoCarColors(data)
	if data then
		local vehicle = data
		if vehicle then
			if vehicle.originalColor then
				vehicle.color = vehicle.originalColor
			end
			if vehicle.originalcolorPalette0 then
				vehicle.colorPalette0 = vehicle.originalcolorPalette0
			end
			if vehicle.originalcolorPalette1 then
				vehicle.colorPalette1 = vehicle.originalcolorPalette1
			end
		end
	else
		for k,serverVehicle in pairs(MPVehicleGE.getVehicles()) do
			local ID = serverVehicle.gameVehicleID
			local vehicle = be:getObjectByID(ID)
			if vehicle then
				if serverVehicle.originalColor then
					vehicle.color = serverVehicle.originalColor
				end
				if serverVehicle.originalcolorPalette0 then
					vehicle.colorPalette0 = serverVehicle.originalcolorPalette0
				end
				if serverVehicle.originalcolorPalette1 then
					vehicle.colorPalette1 = serverVehicle.originalcolorPalette1
				end
			end
		end
	end
	scenetree["PostEffectCombinePassObject"]:setField("enableBlueShift", 0,0)
	scenetree["PostEffectCombinePassObject"]:setField("blueShiftColor", 0,"0 0 0")
end

function receiveSumoGameState(data)
	local data = jsonDecode(data)
	print("receiveSumoGameState called: " .. dump(data))
	gamestate = data
	M.roundLoad.start()
end

-- Tells the server when this game has the cars of everyone in the round, so the countdown doesn't have to last long enough
-- for the slowest PC. The arena and its moving parts are there by then: they load at once, before any car.
M.roundLoad = {oldCars = {}, seen = 0, told = true}

function M.roundLoad.start() -- the cars of the last round are still there, those don't count
	local load = M.roundLoad
	load.oldCars, load.seen, load.told = {}, 0, false
	load.asked, load.without, load.retries = false, 0, 0
	for _, vehicle in pairs(MPVehicleGE.getVehicles() or {}) do load.oldCars[vehicle.gameVehicleID] = true end
end

-- A new car can get lost: a server with a limit of one car per player refuses it while it still counts the old one.
-- Called every second from asking for the car until the last moment the server still accepts one.
function M.roundLoad.replaceLostCar()
	local load = M.roundLoad
	if not load.asked or load.told or load.retries >= 3 or not gamestate.gameRunning or gamestate.gameEnding then return end
	if not gamestate.players or not gamestate.players[MPConfig.getNickname()] then return end
	if (gamestate.time or 0) > gamestate.randomVehicleStartWaitTime + 18 then return end
	local hasCar = next(MPVehicleGE.getOwnMap()) ~= nil
	for _, veh in ipairs(hasCar and {} or getAllVehicles()) do -- one that the server still has to confirm
		local id = veh:getID()
		if not MPVehicleGE.getVehicleByGameID(id) and veh.playerUsable ~= false and not (SumoMovers and SumoMovers.partOf(id)) then hasCar = true end
	end
	load.without = hasCar and 0 or load.without + 1
	if load.without < 3 then return end
	load.without, load.retries = 0, load.retries + 1
	log('W', 'Sumo', "the car for this round is gone, asking for it again")
	spawnSumoRandomVehicle(true)
end

function M.roundLoad.isComplete()
	local cars = {}
	for _, vehicle in pairs(MPVehicleGE.getVehicles() or {}) do
		local id = vehicle.gameVehicleID
		if vehicle.isSpawned and not vehicle.isDeleted and id and id ~= -1 and not M.roundLoad.oldCars[id] and be:getObjectByID(id) then
			cars[vehicle.ownerName] = true
		end
	end
	if not cars[MPConfig.getNickname()] then return false end
	for name in pairs(gamestate.players) do
		if not cars[name] then return false end
	end
	return true
end

function M.roundLoad.prepare() -- cars of others that BeamMP still holds back, gravity, wind and collisions
	MPVehicleGE.applyQueuedEvents()
	--TODO: find a better spot for the gravity and collision stuff
	be:queueAllObjectLua("obj:setGravity(-9.81)")
	gravityZones.applyAll()
	core_environment.setWindSpeed(0)
	be:setDynamicCollisionEnabled(true)
end

function M.roundLoad.useOrbitCamera()
	for vehID, _ in pairs(MPVehicleGE.getOwnMap()) do
		core_camera.setVehicleCameraByNameWithId(vehID, 'orbit', true, {})
	end
end

function M.roundLoad.check(time) -- every second of the countdown, after our new car was asked for
	local load = M.roundLoad
	if load.told or not gamestate.players or not gamestate.players[MPConfig.getNickname()] then return end
	if time <= gamestate.randomVehicleStartWaitTime + 2 or time >= -6 then return end
	M.roundLoad.prepare()
	load.seen = load.isComplete() and load.seen + 1 or 0
	if load.seen < 2 then return end -- a second to settle
	load.told = true
	load.useOrbitCamera() -- the clock skips the moments at which this is done otherwise
	if TriggerServerEvent then TriggerServerEvent("sumoRoundReady", "nil") end
end

function mergeSumoTable(table,gamestateTable)
	if gamestateTable == nil then gamestateTable = {} end
	for variableName,value in pairs(table) do
		if type(value) == "table" then
			mergeSumoTable(value,gamestateTable[variableName])
		elseif value == "remove" then
			gamestateTable[variableName] = nil
		else
			gamestateTable[variableName] = value
		end
	end
end

function allowSumoResets(data)
	extensions.core_input_actionFilter.setGroup('sumo', data)
	extensions.core_input_actionFilter.addAction(0, 'sumo', false)
	-- print('allowSumoResets called')
end

function disallowSumoResets(data)
	extensions.core_input_actionFilter.setGroup('sumo', data)
	extensions.core_input_actionFilter.addAction(0, 'sumo', true)
	-- print('disallowSumoResets called')
end

-- The safezone is a glowing sphere around the goal, of which the ground hides the lower half.
local SAFEZONE_RADIUS = 6.6 -- m at goalScale 1, covers the same floor area as the old 11.7 x 11.7 m box
local SAFEZONE_MIN_HEIGHT = 2.5 -- m, small safezones stay this tall so they can still be seen from a distance

-- Whether a box (center and half axes) touches the safezone (center and radii as vectors).
-- Works in the space where the safezone is a sphere with radius 1: finds the point of the box closest to its center.
local function boxTouchesSafezone(boxCenter, boxAxes, center, radiusX, radiusY, radiusZ)
	local function toUnitSphere(v)
		v = vec3(v)
		return vec3(v:dot(radiusX) / radiusX:dot(radiusX), v:dot(radiusY) / radiusY:dot(radiusY), v:dot(radiusZ) / radiusZ:dot(radiusZ))
	end
	local closest = toUnitSphere(boxCenter - center)
	local axes = {toUnitSphere(boxAxes[1]), toUnitSphere(boxAxes[2]), toUnitSphere(boxAxes[3])}
	local along = {0, 0, 0}
	for _ = 1, 8 do -- one pass is exact for a sphere, a stretched one needs a few
		for i, axis in ipairs(axes) do
			local moved = math.max(-1, math.min(1, along[i] - closest:dot(axis) / math.max(axis:dot(axis), 1e-9)))
			closest = closest + axis * (moved - along[i])
			along[i] = moved
		end
		if closest:dot(closest) <= 1 then return true end
	end
	return false
end

-- The server decides when a safezone closes (gamestate.safezoneEndTime, in game time). This puts that moment on our own clock,
-- so everything that shows the countdown can move smoothly between the server's messages.
function safezoneTimer.sync(time)
	if not gamestate.safezoneEndTime or not gamestate.safezoneLength then return end
	local closesAt = sock.gettime() + gamestate.safezoneEndTime - time
	-- small differences are messages that arrive a bit early or late, following those would make the circle stutter
	if safezoneTimer.endTime ~= gamestate.safezoneEndTime or math.abs(closesAt - safezoneTimer.closesAt) > 0.5 then
		safezoneTimer.closesAt = closesAt
		safezoneTimer.endTime = gamestate.safezoneEndTime
	end
end

function safezoneTimer.stop()
	safezoneTimer.closesAt = nil
	safezoneTimer.endTime = nil
	safezoneTimer.watching = false
end

-- Players who join halfway a round are not in it: gamestate.gameRunning stays off for them, so they keep their menus and
-- resets. They only get the countdown and who is alive, the server's messages every second keep it up to date.
function watchSumoRound(data)
	gamestate.gameEnding, gamestate.endtime = false, nil -- can be left over from a round before reconnecting
	M.watcher.isOn, M.watcher.hasStarted, M.watcher.untilNext = true, false, 0
	data = jsonDecode(data)
	mergeSumoTable(data, gamestate)
	gamestate.players = data.players or {} -- the merge leaves out tables that weren't there yet
	safezoneTimer.watching = true
	safezoneTimer.layoutShown = false
	if gamestate.time > 0 then safezoneTimer.sync(gamestate.time - 1) end
end

-- Players who join halfway a round without a car start out spectating it, until they stop that or spawn a car
M.watcher = {isOn = false, hasStarted = false, untilNext = 0, DEATH_TIME = 3}

function M.watcher.canFollow(name) -- alive, and their car is here
	local player = name ~= "" and gamestate.players[name]
	if not player or player.dead or name == MPConfig.getNickname() then return false end
	local theirs = MPVehicleGE.getPlayerByName(name)
	for _, vehicle in pairs(theirs and theirs.vehicles or {}) do
		return vehicle.gameVehicleID ~= nil and vehicle.gameVehicleID ~= -1 and getObjectByID(vehicle.gameVehicleID) ~= nil -- spectatePlayer takes the first one too
	end
	return false
end

function M.watcher.tick() -- every second, once the menus they get when joining are closed
	local watcher = M.watcher
	if not watcher.isOn or not autoSpectate then return end
	if next(MPVehicleGE.getOwnMap()) ~= nil then
		watcher.isOn = false
		if watcher.hasStarted and spectatingPlayer ~= "" then sumoStopSpectating() end
		return
	end
	if watcher.hasStarted and spectatingPlayer == "" then watcher.isOn = false return end -- they stopped it themselves
	if M.watcher.canFollow(spectatingPlayer) then watcher.untilNext = watcher.DEATH_TIME return end
	watcher.untilNext = watcher.untilNext - 1
	if watcher.untilNext > 0 then return end -- look at how they went out for a moment
	updateAlivePlayers()
	for _, name in ipairs(alivePlayers) do
		if watcher.canFollow(name) then
			spectatePlayer(name)
			watcher.hasStarted, watcher.untilNext = true, watcher.DEATH_TIME
			return
		end
	end
end

function safezoneTimer.progress() -- 0 when the safezone appears, 1 when it closes, nil when nothing is being timed
	if not safezoneTimer.closesAt or not gamestate.safezoneLength then return nil end
	return math.max(0, math.min(1, 1 - (safezoneTimer.closesAt - sock.gettime()) / gamestate.safezoneLength))
end

function spawnSumoGoal(filepath, offset, rotation) 
	goalPrefabActive = true
	goalPrefabPath   = filepath
	goalPrefabName   = string.gsub(filepath, "(.*/)(.*)", "%2"):sub(1, -13)
	local goalNumber = tonumber(string.match(goalPrefabName, "%d+"))
	if		goalNumber
		and mapData.arenaData
		and mapData.arenaData[currentArena]
		and mapData.arenaData[currentArena].goals
		and goalNumber > #mapData.arenaData[currentArena].goals then
			goalNumber = #mapData.arenaData[currentArena].goals		
			--if goal number is greater than amount of goals on the client side, just spawn the last goal
	end
	goalPrefabPath = "art/goal.prefab.json"
	local offsetString = '0 0 0'
	local rotationString = '0 0 1'
	local scaleString = '1 1 1'
	print("Spawning goal: " .. currentArena .. " " .. goalNumber)
	if		mapData.arenaData 
		and mapData.arenaData[currentArena] 
		and mapData.arenaData[currentArena].goals 
		and mapData.arenaData[currentArena].goals[goalNumber] then
		offsetString = "" .. mapData.arenaData[currentArena].goals[goalNumber].x .. " " .. mapData.arenaData[currentArena].goals[goalNumber].y .. " " .. mapData.arenaData[currentArena].goals[goalNumber].z
		goalLocation = {}
		goalLocation = mapData.arenaData[currentArena].goals[goalNumber]
		local rot = {rx = mapData.arenaData[currentArena].goals[goalNumber].rx, ry = mapData.arenaData[currentArena].goals[goalNumber].ry, rz = mapData.arenaData[currentArena].goals[goalNumber].rz}
		rot = quatFromEuler(rot.rx, rot.ry, rot.rz)
		rotationString = rot.x .. " " .. rot.y .. " " .. rot.z .. " " .. rot.w
	end
	if offset then
		offsetString = "" .. offset.x .. " " .. offset.y .. " " .. offset.z
	end
	if rotation then
		rotationString = "" .. rotation.x .. " " .. rotation.y .. " " .. rotation.z
	end
	if gamestate.goalScale then
		scaleString = "" .. gamestate.goalScale .. " " .. gamestate.goalScale .. " 1" --.. gamestate.goalScale
	end
	goalPrefabObj    = spawnPrefab(goalPrefabName, goalPrefabPath,  offsetString, rotationString, scaleString)
	
	local newObj = createObject('TSStatic')
	if offset then
		newObj:setPosition(vec3(offset.x, offset.y, offset.z))
	elseif		mapData.arenaData
			and mapData.arenaData[currentArena]
			and mapData.arenaData[currentArena].goals
			and mapData.arenaData[currentArena].goals[goalNumber] then
		newObj:setPosition(vec3(mapData.arenaData[currentArena].goals[goalNumber].x, mapData.arenaData[currentArena].goals[goalNumber].y, mapData.arenaData[currentArena].goals[goalNumber].z))
	else
		newObj:setPosition(vec3(0,0,0))
	end
	newObj:setField('rotation', 0, rotationString)
	newObj:setField('shapeName', 0, "/art/safezone_dome.dae")
	local radius = SAFEZONE_RADIUS * (tonumber(gamestate.goalScale) or 1)
	newObj.scale = vec3(radius, radius, math.max(radius, SAFEZONE_MIN_HEIGHT)) -- the shape is a sphere with a radius of 1 m
	newObj:setField('collisionType', 0, "Collision Mesh")
	newObj:setField('decalType', 0, "Collision Mesh")
	newObj.canSave = true
	newObj:registerObject(goalPrefabName .. "TSStatic")
	scenetree.MissionGroup:addObject(newObj)
	
	-- set position for checking the trigger
	local rot, scl
	goalPos, rot, scl = newObj:getWorldBox():getCenter(), quat(newObj:getRotation()), newObj:getScale()
	goalVecZ, goalVecY, goalVecX = rot*vecZ*scl.z, rot*vecY*scl.y, rot*vecX*scl.x
end

function onSumoCreateGoal()
	local currentVehID = be:getPlayerVehicleID(0)
	local veh = be:getObjectByID(currentVehID)
	if not veh then return end
	local pos = veh:getPosition()
	local rot = veh:getRotation()
	rot = rot:toEuler()
	-- removeSumoPrefabs("goal")
	-- rot = rot * (180/math.pi) --convert to degrees so people can read it in the json file
	local upVec = veh:getDirectionVectorUp()
	if upVec.z > 50 and upVec.z < 60 then
		pos.z = pos.z - 11
	end
	spawnSumoGoal("art/goal" .. #newArena.goals .. ".prefab.json", pos)
	table.insert(newArena.goals, {x = pos.x, y = pos.y, z = pos.z, rx = rot.x, ry = rot.y, rz = rot.z})
end

function onSumoCreateSpawn()
	local currentVehID = be:getPlayerVehicleID(0)
	local veh = be:getObjectByID(currentVehID)
	if not veh then return end
	vehPos = veh:getPosition()
	vehRot = veh:getDirectionVector()
	table.insert(newArena.spawnLocations, {x = vehPos.x, y = vehPos.y, z = vehPos.z, rx = vehRot.x * (180/math.pi),  ry = vehRot.y * (180/math.pi),  rz = vehRot.z * (180/math.pi)})
	print(dump(newArena.spawnLocations))
end

function onSumoRemoveSpawns()
	if newArena.spawnLocations then
		newArena.spawnLocations = {}
	end
end
-- Low and zero gravity zones. An arena's trigger calls this from its luaFunction, for example MoonBase:
--   local function lowGravity(data) onSumoGravityTrigger(data, -3.5) end  lowGravity
-- gravity: -9.81 is normal, 0 floats. push: m/s a car gets when it enters, so nobody floats on the spot.
-- guide: {x, y, x, y, z}, the middles of the two edges of a gap and their height. The player's car is helped across it,
-- see lua/vehicle/extensions/auto/SumoFloat.lua.
function gravityZones.apply(vehID)
	local vehicle = getObjectByID(vehID)
	if not vehicle then return end
	local gravity
	local zones, guiding = gravityZones.cars[vehID] or {}, gravityZones.guides[vehID]
	if guiding and not zones[guiding] then guiding = nil end -- where two zones overlap the first one keeps the car
	for triggerID, zone in pairs(zones) do
		gravity = math.max(gravity or zone.gravity, zone.gravity)
		if zone.guide and not guiding then guiding = triggerID end
	end
	vehicle:queueLuaCommand("obj:setGravity(" .. (gravity or -9.81) .. ")")
	if (guiding or gravityZones.guides[vehID]) and MPVehicleGE.isOwn(vehID) then
		local guide = guiding and table.concat(zones[guiding].guide, ",") or ""
		vehicle:queueLuaCommand("if SumoFloat then SumoFloat.setGuide(" .. guide .. ") end")
	end
	gravityZones.guides[vehID] = guiding
end

function gravityZones.applyAll()
	for vehID in pairs(gravityZones.cars) do gravityZones.apply(vehID) end
end

function gravityZones.useChaseCamera(vehID) -- most cameras can't handle the player's car being upside down
	local name = core_camera.getActiveCamName(0)
	if gravityZones.camera or not name or name == "chase" or name == "onboard_hood" or name == "driver" then return end
	gravityZones.camera = {car = vehID, name = name}
	core_camera.setByName(0, "chase")
	core_camera.resetCamera(0)
end

-- Puts the camera back that useChaseCamera replaced for this car, or for any car without vehID.
-- gone: the car or the arena disappeared, the player may be spectating or have picked another camera since
function gravityZones.restoreCamera(vehID, gone)
	local camera = gravityZones.camera
	if not camera or (vehID and camera.car ~= vehID) then return end
	gravityZones.camera = nil
	if gone and core_camera.getActiveCamName(0) ~= "chase" then
		if spectatingPlayer ~= "" and ogCamBeforeSpectating == "chase" then ogCamBeforeSpectating = camera.name end
		return
	end
	core_camera.setByName(0, camera.name)
	core_camera.resetCamera(0)
end

function gravityZones.leaveReverse(vehID, gone) -- don't ask BeamMP whose car it is, it forgets that once the car is gone
	if gone then
		sumoHeli.upsideDownCars[vehID] = nil -- nothing left to fly around
	else
		sumoHeli.setUpsideDown(vehID, false)
	end
	SumoUpsideDown.leave(vehID)
	gravityZones.restoreCamera(vehID, gone)
end

function gravityZones.reset() -- the arena is gone, its triggers may never report that a car left
	gravityZones.cars, gravityZones.guides = {}, {}
	sumoHeli.upsideDownCars = {}
	gravityZones.restoreCamera(nil, true)
	SumoUpsideDown.clear()
	core_environment.setGravity(-9.81) -- CastleIslands changes the whole level's gravity
	be:queueAllObjectLua("obj:setGravity(-9.81)")
	be:queueAllObjectLua("if SumoFloat then SumoFloat.setGuide() end")
end

function gravityZones.push(vehID, speed) -- the way the car moves, or faces when it stands still
	local vehicle = getObjectByID(vehID)
	if not vehicle then return end
	local direction = vehicle:getVelocity()
	local length = math.sqrt(direction.x ^ 2 + direction.y ^ 2)
	if length < 1 then
		direction = vehicle:getDirectionVector()
		length = math.max(math.sqrt(direction.x ^ 2 + direction.y ^ 2), 0.01)
	end
	vehicle:applyClusterVelocityScaleAdd(vehicle:getRefNodeId(), 1, direction.x / length * speed, direction.y / length * speed, 0)
end

function onSumoGravityTrigger(data, gravity, push, guide)
	local vehID, zones = data.subjectID, gravityZones.cars[data.subjectID]
	if data.event == "enter" then
		if not zones then
			zones = {}
			gravityZones.cars[vehID] = zones
		end
		zones[data.triggerID] = {gravity = gravity, guide = guide}
		gravityZones.apply(vehID)
		if push and MPVehicleGE.isOwn(vehID) then gravityZones.push(vehID, push) end
	elseif data.event == "exit" and zones and zones[data.triggerID] then
		zones[data.triggerID] = nil
		if not next(zones) then gravityZones.cars[vehID] = nil end
		gravityZones.apply(vehID)
	end
end

-- Obstacles are sent by the server as prefab text (one object per line), so arenas can be edited live.
-- The text is written to a temp file and spawned as a regular prefab named sumoObstacles_<arena>.
local function sumoObstaclesPrefabName(arena)
	return "sumoObstacles_" .. arena
end

local function removeSumoObstacles()
	for _, prefabName in ipairs(spawnedObstaclePrefabs) do
		removePrefab(prefabName)
		local unpacked = scenetree.findObject(prefabName .. "_unpacked") -- the World Editor renames a prefab when unpacking it
		if unpacked then unpacked:delete() end
		print( "Removing: " .. prefabName)
	end
	spawnedObstaclePrefabs = {}
	obstaclesPrefabActive = false
	obstaclesArena = nil
	gravityZones.reset()
	if SumoMovers then SumoMovers.clear() end
	if SumoEnvironment then SumoEnvironment.restore() end -- the level's own weather and time of day
	if sumoAdminOnObstaclesRemoved then sumoAdminOnObstaclesRemoved() end
	be:reloadStaticCollision(true)
end

function spawnSumoObstacles(data)
	career_career.closeAllMenus() -- just to be sure
	M.shownObstaclesData = data -- SumoPictures.lua puts it back after taking pictures of other arenas
	data = jsonDecode(data)
	if not data or not data.arena or not data.prefab or not data.arena:match("^[%w_%-]+$") then
		log('E', logTag, 'spawnSumoObstacles received invalid data')
		return
	end
	removeSumoObstacles()
	obstaclesFileVersion = obstaclesFileVersion + 1 -- new file name every time, so an old cached prefab is never reused
	local file = "/temp/sumo/" .. data.arena .. "_" .. obstaclesFileVersion .. ".prefab.json"
	-- Arena lights only burn when it's dark: the game switches every light with nightLight set. It finds lights by name,
	-- so each gets one that nothing else has. A light with nightLight "0" always burns.
	local lightCount = 0
	local prefab = data.prefab:gsub("[^\r\n]+", function(line)
		if not line:find('"class"%s*:%s*"PointLight"') and not line:find('"class"%s*:%s*"SpotLight"') then return end
		lightCount = lightCount + 1
		local fields = string.format('"name":"sumoLight_%s_%d_%d",', data.arena, obstaclesFileVersion, lightCount)
		if not line:find('"nightLight"%s*:') then fields = fields .. '"nightLight":"1",' end
		return (line:gsub('"name"%s*:%s*"[^"]*"%s*,?%s*', "", 1):gsub(",%s*}%s*$", "}"):gsub("{", function() return "{" .. fields end, 1))
	end)
	if not writeFile(file, prefab) then
		log('E', logTag, 'Could not write obstacles to ' .. file)
		return
	end
	local prefabName = sumoObstaclesPrefabName(data.arena)
	print("Spawning prefab: " .. prefabName .. " from " .. file)
	spawnPrefab(prefabName, file, '0 0 0', '0 0 1', '1 1 1')
	table.insert(spawnedObstaclePrefabs, prefabName)
	if SumoEnvironment then SumoEnvironment.applyArena(data.arena, mapData.arenaData and mapData.arenaData[data.arena]) end -- its weather and time of day
	if core_environment.refreshnightLightsObjects then core_environment.refreshnightLightsObjects() end -- it only looks for them when a level loads
	obstaclesPrefabActive = true
	obstaclesArena = data.arena
	be:reloadStaticCollision(true)
	if SumoMovers then SumoMovers.show(data.movers) end -- its moving parts
	if sumoAdminOnObstaclesSpawned then sumoAdminOnObstaclesSpawned(data.arena) end
end

function updateSumoObstacles(data) -- an arena was edited, only replace it when we are showing that arena
	local decoded = jsonDecode(data)
	if not decoded or not obstaclesPrefabActive or decoded.arena ~= obstaclesArena then return end
	if decoded.editor == MPConfig.getNickname() then return end -- the editor already has the latest version in their editor
	spawnSumoObstacles(data)
end

local function serializeSumoObject(obj, parentName, lines)
	local isGroup = obj:getClassName() == "SimGroup" or obj:getClassName() == "SimSet"
	if isGroup and obj:getName() == "SimGroup_" then -- the prefab's own root group, flatten it into ours
		for i = 0, obj:size() - 1 do
			local child = obj:at(i)
			if child then serializeSumoObject(Sim.upcast(child), parentName, lines) end
		end
		return
	end
	local json = obj:serialize(true, -1)
	local object = json and jsonDecode(json)
	if not object then return end
	object.__parent = parentName
	object.persistentId = nil -- let the game assign new ones, the edited originals still exist in the editor's scene
	if isGroup then
		if not object.name or object.name == "" then
			object.name = Sim.getUniqueName("SumoGroup")
		end
		object.unpacked_prefab = nil
		object.prefab_filename = nil
		object.prefab_name = nil
		table.insert(lines, jsonEncode(object))
		for i = 0, obj:size() - 1 do
			local child = obj:at(i)
			if child then serializeSumoObject(Sim.upcast(child), object.name, lines) end
		end
	else
		table.insert(lines, jsonEncode(object))
	end
end

-- Collects the edited obstacles and sends them to the server, which saves them and updates every other player.
-- Uses the unpacked obstacles of the shown arena, or a SimGroup called SumoObstacles for a brand new arena.
function onSumoSaveObstacles(arenaName)
	local group
	if obstaclesArena then
		group = scenetree.findObject(sumoObstaclesPrefabName(obstaclesArena) .. "_unpacked")
	end
	if not group then group = scenetree.findObject("SumoObstacles") end
	if not group then
		if obstaclesArena and scenetree.findObject(sumoObstaclesPrefabName(obstaclesArena)) then
			guihooks.trigger('toastrMsg', {type = "warning", title = "Sumo", msg = "Unpack the " .. sumoObstaclesPrefabName(obstaclesArena) .. " prefab in the World Editor before saving."})
		else
			guihooks.trigger('toastrMsg', {type = "error", title = "Sumo", msg = "No obstacles to save, use /sumo edit first or put new obstacles in a SimGroup called SumoObstacles."})
		end
		return
	end
	group = Sim.upcast(group)
	local lines = {jsonEncode({name = "SimGroup_", class = "SimGroup", groupPosition = "0 0 0"})}
	for i = 0, group:size() - 1 do
		local child = group:at(i)
		if child then serializeSumoObject(Sim.upcast(child), "SimGroup_", lines) end
	end
	if #lines <= 1 then
		guihooks.trigger('toastrMsg', {type = "error", title = "Sumo", msg = "The obstacles group is empty, nothing saved."})
		return
	end
	print("Saving " .. (#lines - 1) .. " obstacles for arena " .. arenaName)
	if TriggerServerEvent then TriggerServerEvent("sumoSaveObstacles", jsonEncode({arena = arenaName, prefab = table.concat(lines, "\n") .. "\n"})) end
end

function removeSumoPrefabs(type)
	print( "removeSumoPrefabs(" .. type .. ") Called" )
	if type == "goal" and goalPrefabActive then 
		
		for _, objectName in pairs(scenetree.getAllObjects()) do
			if objectName:find("^goal%d*TSStatic$") then 
				scenetree.findObject(objectName):delete()
			end
			if objectName:find("^goal%d*$") then 
				scenetree.findObject(objectName):delete()
			end
		end
		goalVecX, goalVecY, goalVecZ = nil, nil, nil
		-- print( "Removing: " .. goalPrefabName)
		goalPrefabActive = false
	elseif type == "all" then
		if goalPrefabActive then
			removePrefab(goalPrefabName)
			-- print( "Removing: " .. goalPrefabName)
			goalPrefabActive = false
		end
		if obstaclesPrefabActive then
			removeSumoObstacles()
		elseif SumoMovers then
			SumoMovers.clear() -- parts from before this extension was reloaded
		end
		local prefabPath = ""
		local levelName = core_levels.getLevelName(getMissionFilename())
		local goals = "1"
		print( "Removing everything in; Map: " .. levelName .. " and Arena: " .. currentArena)
		-- print( "mapData: " .. dump(mapData))
		local levelData = {}
		levelData = mapData.arenaData
		-- print( "levelData: " .. dump(levelData))
		local arenaData = {}
		arenaData = levelData[currentArena]
		-- print( "arenaData (" .. currentArena .. "): " .. dump(arenaData))
		if arenaData 
			and arenaData.goals then
			goals = #arenaData.goals
		else
			goals = 1
		end
		for goalID=1,tonumber(goals) do
			prefabPath = "goal" .. goalID
			-- print( "Removing: " .. prefabPath)
			removePrefab(prefabPath)
		end
		for _, objectName in pairs(scenetree.getAllObjects()) do
			if objectName:find("^goal%d*TSStatic$") then 
				scenetree.findObject(objectName):delete()
			end
		end
	end
	triggersThatPlayerIsIn = 0
end

-- We (re)joined a server. A game that lost its connection during a round never heard that the round ended, and when it rejoins
-- without loading the level again the arena of that round is still there: its player drives in an arena nobody else sees.
-- The server also sends this to everyone when its scripts were reloaded, which ends a round without telling.
function clearSumoLeftovers()
	if spectatingPlayer ~= "" then sumoStopSpectating() end
	if gamestate.gameRunning then
		allowSumoResets(blockedInputActionsOnRound)
		allowSumoResets(allInputActions)
	end
	gamestate = {players = {}, settings = {}}
	safezoneTimer.stop()
	M.watcher.isOn = false
	goalLocation = nil
	if M.getSumoPictureContext().editing then return end -- an admin is changing an arena, it isn't saved yet
	local wasHere = obstaclesPrefabActive or goalPrefabActive
	for _, objectName in pairs(scenetree.getAllObjects()) do -- also those from before this extension was reloaded, it doesn't know them
		if objectName:find("^sumoObstacles_") or objectName:find("^goal%d*$") or objectName:find("^goal%d*TSStatic$") then
			wasHere = true
			local object = scenetree.findObject(objectName)
			if object then object:delete() end -- can be gone together with the prefab it was in
		end
	end
	goalPrefabActive = false
	if wasHere then
		print("Removing the arena of a round from before joining")
		removeSumoObstacles()
	elseif SumoMovers then
		SumoMovers.clear()
	end
	pushSumoStageUi()
end

function teleportToSumoArena(spawnPointID)
	print("" .. tostring(spawnPointID))
	print("teleportToSumoArena Called")
	if teleported == true then return end -- only teleport once per round
	for vehID, vehData in pairs(MPVehicleGE.getOwnMap()) do
		-- local veh = be:getObjectByID(be:getPlayerVehicleID(0))
		-- print("veh:" .. vehID .." : " .. dump(vehData))
		local veh = be:getObjectByID(vehID)
		if not veh then return end --Should not be called but just to be safe
		local arenaData = mapData.arenaData[currentArena]
		local chosenLocation = (spawnPointID % #arenaData.spawnLocations) + 1 -- make sure the spawn point is within the range of the spawn locations

		if arenaData.spawnLocations[chosenLocation] then
			-- print(dump(quatFromEuler(arenaData.spawnLocations[chosenLocation].rx, arenaData.spawnLocations[chosenLocation].ry, arenaData.spawnLocations[chosenLocation].rz)))
			local q = quatFromEuler(math.rad(arenaData.spawnLocations[chosenLocation].rx), math.rad(arenaData.spawnLocations[chosenLocation].ry), math.rad(arenaData.spawnLocations[chosenLocation].rz))
			-- veh:setPositionRotation(arenaData.spawnLocations[chosenLocation].x, arenaData.spawnLocations[chosenLocation].y, arenaData.spawnLocations[chosenLocation].z, q.x, q.y, q.z, q.w)
			spawn.safeTeleport(veh, arenaData.spawnLocations[chosenLocation], q) 
			teleported = true
		end
		veh:queueLuaCommand("recovery.recoverInPlace()")
	end
end

--[[         this function comes from spawn.lua in beamng's lua folder. I need this to pick a valid spawn point but not spawn the default vehicle.
pickSpawnPoint s responsible for finding a valid spawn point for a player and camera
@param spawnName string represent player or camera spawn point
]]
local function pickSpawnPoint(spawnName)
	local playerSP,spawnPointName
	local defaultSpawnPoint = setSpawnpoint.loadDefaultSpawnpoint()
	local spawnDefaultGroups = {"CameraSpawnPoints", "PlayerSpawnPoints", "PlayerDropPoints"}
	if defaultSpawnPoint then
		local spawnPoint = scenetree.findObject(defaultSpawnPoint)
		if spawnPoint then
		return spawnPoint
		else
		log('W', logTag, 'No SpawnPointName in mission file vehicle spawn in the default position')
		end
	end
	--Walk through the groups until we find a valid object
	for i,v in pairs(spawnDefaultGroups) do
		if scenetree.findObject(spawnDefaultGroups[i]) then
		local spawngroupPoint = scenetree.findObject(spawnDefaultGroups[i]):getRandom()
		if not spawngroupPoint then
			break
		end
		local sgPpointID = scenetree.findObjectById(spawngroupPoint:getId())
		if not sgPpointID then
			break
		end
		return sgPpointID
		end
	end
  
	--[[ ensuring backward compability with mods
	]]
	local dps = scenetree.findObject("DefaultPlayerSpawnSphere")
	if dps then
		return scenetree.findObjectById(dps.obj:getId())
	end
  
	--[[Didn't find a spawn point by looking for the groups so let's return the
	 "default" SpawnSphere First create it if it doesn't already exist
	]]
	playerSP = createObject('SpawnSphere')
	if not playerSP then
		log('E', logTag, 'could not create playerSP')
		return
	end
	playerSP.dataBlock = scenetree.findObject('SpawnSphereMarker')
	if spawnName == "player" then
		playerSP.spawnClass = "BeamNGVehicle"
		playerSP.spawnDatablock = "default_vehicle"
		spawnPointName = "DefaultPlayerSpawnSphere"
		playerSP:registerObject(spawnPointName)
	elseif spawnName == 'camera' then
		playerSP.spawnClass = "Camera"
		playerSP.spawnDatablock = "Observer"
		spawnPointName = "DefaultCameraSpawnSphere"
		playerSP:registerObject(spawnPointName)
	end
	local missionCleanup = scenetree.MissionCleanup
	if not missionCleanup then
		log('E', logTag, 'MissionCleanup does not exist')
		return
	end
	--[[ Add it to the MissionCleanup group so that it doesn't get saved
		to the Mission (and gets cleaned up of course)
	]]
	missionCleanup:addObject(playerSP.obj)
	return playerSP
  end

function onSumoGameEnd()
	if spectatingPlayer ~= "" then sumoStopSpectating() end -- first, so nobody keeps the helicopter, whether they were eliminated or just watching
	core_gamestate.setGameState(ogUIState['state'], ogUIState['appLayout'], ogUIState['appLayout']) --reset the app layout
	allowSumoResets(blockedInputActionsOnRound)
	allowSumoResets(allInputActions)
	sumoHeli.upsideDownCars = {} -- the zones are removed with the arena, they may never report that a car left
	goalScale = 1
	safezoneTimer.stop()
	goalLocation = nil
	removeSumoPrefabs("all")
	if isSittingOut() then return end -- your car never went to the arena
	local spawnPoint = pickSpawnPoint('player')
	if not spawnPoint then return end
	for vehID, vehData in pairs(MPVehicleGE.getOwnMap()) do
		local veh = be:getObjectByID(vehID)
		if not veh then return end
		local spawnPos = spawnPoint:getPosition()
		local spawnQuat = quat(spawnPoint:getRotation()) * quat(0,0,1,0)
		spawnPos.x = spawnPos.x + rand(-10,10)
		spawnPos.y = spawnPos.y + rand(-10,10)
		spawnPos.z = spawnPos.z + rand(1,10)
		spawn.safeTeleport(veh, spawnPos, spawnQuat)
		-- veh:setPositionRotation(spawnPos.x + rand(-10,10), spawnPos.y + rand(-10,10), spawnPos.z + rand(1,10), spawnQuat.x, spawnQuat.y, spawnQuat.z, spawnQuat.w) -- random offset to make it less likely to spawn inside of each other
		veh:queueLuaCommand("recovery.recoverInPlace()")
	end
	teleported = false
end
	
local function onSumoStartResetting()
	playerIsResetting = true
	startResettingTime = sock.gettime()
end

local function onSumoStopResetting()
	playerIsResetting = false
	startResettingTime = 0
end

-- Returns why the player can't reset right now ('safezone' or 'speed'), or nil when they can.
local function getResetBlockReason()
	if isPlayerInCircle then return 'safezone' end
	if not isPlayerBelowSpeedLimit then return 'speed' end
	return nil
end

local function setResetPrompt(data)
	resetPromptVisible = data.state ~= 'hidden'
	guihooks.trigger('sumoResetPrompt', data)
end

-- Alive players keep the reset button even while a rule blocks resetting: the vehicle extension
-- never repairs on its own, it waits for the hold timer below, which only runs while every rule is met.
-- That way pressing reset always shows the prompt, either the hold progress or why it is blocked.
function handleResetState()
	if isPlayerDead then
		disallowSumoResets(allInputActions)
		onSumoStopResetting()
	else
		disallowSumoResets(blockedInputActionsOnRound)
	end
end

local function updateResetHold()
	if isPlayerDead or not playerIsResetting then
		startResettingTime = 0
		if resetPromptVisible then setResetPrompt({state = 'hidden'}) end
		return
	end
	local timeNow = sock.gettime()
	local blockReason = getResetBlockReason()
	if blockReason then
		startResettingTime = timeNow -- the hold only starts counting once every rule is met
		setResetPrompt({state = 'blocked', reason = blockReason, speed = playerSpeedKmh, speedLimit = resetSpeedLimitKmh})
		return
	end
	for vehID, _ in pairs(MPVehicleGE.getOwnMap()) do
		local veh = be:getObjectByID(vehID)
		veh:queueLuaCommand("Sumo.setTryResettingTime(" .. tostring(timeNow - startResettingTime) .. ")")
	end
	setResetPrompt({state = 'holding', progress = (timeNow - startResettingTime) / resetDelay})
end

function M.recoverSumoCar(vehID) -- the reset button was held long enough, called by lua/vehicle/extensions/auto/Sumo.lua
	if SumoUpsideDown.reset(vehID) or SumoMovers and SumoMovers.recover(vehID, true) then return end
	local vehicle = getObjectByID(vehID)
	if vehicle then vehicle:queueLuaCommand("recovery.recoverInPlace()") end -- don't allow for rewinds when gameIsRunning
end

-- Function to explode a car by its vehicle ID
function explodeSumoCar(playername)
	print('explodeSumoCar called: ' .. playername)
	for vid, vehData in pairs(MPVehicleGE.getVehicles()) do
		-- local veh = be:getObjectByID(vehData.gameVehicleID)
		local serverVeh = MPVehicleGE.getVehicleByGameID(vehData.gameVehicleID)
		print('explodeSumoCar - checking if player ' .. playername .. ' is the same as ' .. serverVeh.ownerName .. '  ' .. dump(serverVeh))
		if serverVeh.ownerName == playername then
			local veh = be:getObjectByID(vehData.gameVehicleID)
			veh:queueLuaCommand("fire.explodeVehicle()")
			veh:queueLuaCommand("beamstate.breakAllBreakgroups()")
			veh:queueLuaCommand("fire.igniteVehicle()") -- TODO make sure this is not causing the issues and update random about it
			if MPConfig.getNickname() == serverVeh.ownerName then
				disallowSumoResets(allInputActions)
				isPlayerDead = true
				playerDiedAtTime = gamestate.time 
				if autoSpectate and serverVeh and serverVeh.ownerName == spectatingPlayer then
					print("Spectating new player because " .. serverVeh.ownerName .. " died and you were spectating " .. spectatingPlayer)
					sumoSpectateAlivePlayer() -- spectate a new player when the current one dies
				end
				if TriggerServerEvent and serverVeh and serverVeh.ownerName then
					TriggerServerEvent("onSumoPlayerExplode", serverVeh.ownerName) 
				end
			end
		end
	end
end

function onSumoTrigger(data)
    if data == "null" then return end
	-- if data.event ~= "enter" then return end
    local trigger = data.triggerName
	local isLocalVehicle = false
    -- if MPVehicleGE.isOwn(data.subjectID) == true then
	if string.find(trigger, "^goalTrigger%d*$") then	
		if data.event == "enter" then
			for vehID, vehData in pairs(MPVehicleGE.getOwnMap()) do
				if vehID == data.subjectID then
					-- if TriggerServerEvent then TriggerServerEvent("unmarkSumoVehicleToExplode", data.subjectID) end
					triggersThatPlayerIsIn = triggersThatPlayerIsIn + 1
					-- disallowSumoResets(allInputActions)
					isLocalVehicle = true
					break
				end
			end
			if isLocalVehicle then
				for vehID, vehData in pairs(MPVehicleGE.getOwnMap()) do
					-- mark player to not explode
					if TriggerServerEvent then TriggerServerEvent("unmarkSumoVehicleToExplode", vehData.ownerName) end
					isPlayerInCircle = true
				end
			end
			-- print( "Unmarked " .. data.subjectID .. " for exploding")
		elseif data.event == "exit" then
			for vehID, vehData in pairs(MPVehicleGE.getOwnMap()) do
				if vehID == data.subjectID then
					triggersThatPlayerIsIn = triggersThatPlayerIsIn - 1
					if triggersThatPlayerIsIn <= 0 then
						-- if TriggerServerEvent then TriggerServerEvent("markSumoVehicleToExplode",  data.subjectID) end
						-- allowSumoResets(allInputActions) 
						isLocalVehicle = true
						break
					end
				end
			end
			if isLocalVehicle then
				for vehID, vehData in pairs(MPVehicleGE.getOwnMap()) do
					if TriggerServerEvent then TriggerServerEvent("markSumoVehicleToExplode", vehData.ownerName) end
					isPlayerInCircle = false
				end
			end
			-- print( "Marked " .. data.subjectID .. " for exploding")
			--mark player to explode
		-- else
		--	if TriggerServerEvent then TriggerServerEvent("unmarkSumoVehicleToExplode", data.subjectID) end
		end
	elseif string.find(trigger, "outOfBoundTrigger") then
		if gamestate and (gamestate.time and gamestate.time < -3) or not gamestate.gameRunning then return end
		if isSittingOut() then return end
		--explode player
		for vehID, vehData in pairs(MPVehicleGE.getOwnMap()) do
			if vehID == data.subjectID then
				-- if TriggerServerEvent then TriggerServerEvent("markSumoVehicleToExplode",  data.subjectID) end
				-- allowSumoResets(allInputActions) --removed this because players might spawn back on the platform, which ruins it for others
				isLocalVehicle = true
				break
			end
		end
		if isLocalVehicle then
			for vehID, vehData in pairs(MPVehicleGE.getOwnMap()) do
				explodeSumoCar(vehData.ownerName)
				if TriggerServerEvent then TriggerServerEvent("markSumoVehicleToExplode", vehData.ownerName) end
			end
		end
		-- print( "outOfBoundTrigger was triggered")
	end
    -- end
	-- print( "trigger data: " .. dump(data))
end

function onReverseGravityTrigger(data) -- also called with "tick" while a car is in the zone
	local vehID, vehicle = data.subjectID, getObjectByID(data.subjectID)
	-- a car that was deleted or replaced in the zone still leaves it, but is no longer there
	if data.event == "exit" or not vehicle then gravityZones.leaveReverse(vehID, not vehicle) end
	if not vehicle then return end
	if data.event ~= "exit" then sumoHeli.setUpsideDown(vehID, true) end
	if data.event == "enter" then
		vehicle:queueLuaCommand("obj:setGravity(9.81)")
		if MPVehicleGE.isOwn(vehID) then
			gravityZones.useChaseCamera(vehID)
			SumoUpsideDown.enter(vehID)
		end
	elseif data.event == "exit" then
		vehicle:queueLuaCommand("obj:setGravity(-9.81)")
	end
end

-- function requestSumoLevelName()
--   currentLevel = core_levels.getLevelName(getMissionFilename())
--   if TriggerServerEvent then TriggerServerEvent("setSumoLevelName", currentLevel) end
-- --   if TriggerServerEvent then TriggerServerEvent("markSumoVehicleToExplode", currentVehID) end
-- end

function setSumoCurrentArena(arena)
	currentArena = arena
end

-- function requestSumoLevels()
--	if TriggerServerEvent then TriggerServerEvent("setSumoLevels", mapData.levels) end
-- end

function setSumoLayout(appLayout)
	if gamestate.gameRunning then
		career_career.closeAllMenus()
		core_gamestate.setGameState('scenario', appLayout, 'scenario')
	end
end

-- The countdowns at the top of the screen (Client/ui/modules/sumoStatusBar). They aren't a UI app because they have to
-- show in every app layout, also the player's own one between rounds, so the first call loads the script into the UI.
-- The UI page outlives mod updates, so a bar of another version (the hash of its file) is replaced.
function callSumoStatusBar(method, data)
	local path = "/ui/modules/sumoStatusBar/sumoStatusBar.js"
	sumoStatusBarVersion = sumoStatusBarVersion or tostring(FS:hashFile(path)) -- global: this file is close to Lua's limit of 200 locals
	be:queueJS(string.format([[(function(){
		var w = window, path = "%s", version = "%s", method = "%s", data = %s, bar = w.sumoStatusBar;
		if (bar && bar.version === version) { bar[method](data); return; }
		(w.sumoStatusBarQueue = w.sumoStatusBarQueue || []).push([method, data]);
		if (w.sumoStatusBarLoading === version) return;
		w.sumoStatusBarLoading = version;
		if (bar) bar.remove();
		function done() { if (w.sumoStatusBarLoading === version) delete w.sumoStatusBarLoading; }
		function load(src, fallback) {
			var script = document.createElement("script");
			script.src = src;
			script.onload = function() { if (w.sumoStatusBar) w.sumoStatusBar.version = version; done(); };
			script.onerror = function() { if (fallback) load(fallback); else { delete w.sumoStatusBarQueue; done(); } };
			document.head.appendChild(script);
		}
		load(path + "?v=" + version, path); // the version keeps the UI from using its cached copy of an older file
	})()]], path, sumoStatusBarVersion, method, jsonEncode(data)))
end

function pushSumoStatusBar()
	local progress = safezoneTimer.progress()
	callSumoStatusBar("state", {
		visible = not (ui_visibility and ui_visibility.getCef and ui_visibility.getCef() == false), -- alt+u
		stage = sumoStage.name,
		running = gamestate.gameRunning == true or safezoneTimer.watching == true,
		ending = gamestate.gameEnding == true,
		time = (gamestate.time or 1) - 1,
		roundLength = gamestate.roundLength,
		endtime = gamestate.endtime,
		zoneLength = progress and gamestate.safezoneLength or nil,
		zoneElapsed = progress and progress * gamestate.safezoneLength or nil
	})
end

function setSumoStatus(data) -- what the server is waiting for, sent every second
	local status = jsonDecode(data) or {}
	callSumoStatusBar("status", status)
	if status.kind == "waiting" then M.roundLoad.replaceLostCar() end -- the clock stands still, so nothing else comes by
end

function sumoNews(data)
	callSumoStatusBar("news", jsonDecode(data) or {})
end

function sumoNotify(data) -- a message for this player only
	local decoded = jsonDecode(data)
	if type(decoded) ~= "table" then return end
	guihooks.trigger('toastrMsg', {type = decoded.kind or "info", title = "Sumo", msg = decoded.message})
end

function onCefVisibilityChanged()
	pushSumoStatusBar()
end

function updateSumoGameState(data)
	print('updateSumoGameState called: ' .. data)
	mergeSumoTable(jsonDecode(data),gamestate)
--	if gameRunning ~= gamestate.gameRunning then
		gameRunning = gamestate.gameRunning
		be:queueAllObjectLua("Sumo.setSumoGameRunning(".. tostring(gameRunning) ..")")
--	end
	
	local time = 0

	if gamestate.time then time = gamestate.time-1 end

	if gamestate.gameRunning and gamestate.randomVehicles and time and time == gamestate.randomVehicleStartWaitTime + 2 and not M.roundLoad.asked then 
		M.roundLoad.asked = true -- once per round: the clock stands still here while the server waits, and can be sent again
		settings.setValue("trafficSimpleVehicles", false)
		settings.setValue("simplifyRemoteVehicles", false)
		spawnSumoRandomVehicle()
		setSumoLayout('sumo')
		disallowSumoResets(allInputActions)
	end
	if gamestate.gameRunning and gamestate.randomVehicles and time and time == gamestate.randomVehicleStartWaitTime + 10 then 
		-- reloadUI() --ensures all apps are on the screen (sometimes the gauge cluster wasn't)		
		M.roundLoad.useOrbitCamera()
	end
	if gamestate.gameRunning and gamestate.randomVehicles and time and time >= gamestate.randomVehicleStartWaitTime + 12 and time <= gamestate.randomVehicleStartWaitTime + 22 then 
		M.roundLoad.prepare()
	end
	if gamestate.gameRunning and gamestate.randomVehicles then
		M.roundLoad.replaceLostCar()
		M.roundLoad.check(time)
	end
	if gamestate.gameRunning and not gamestate.randomVehicles and time and time == -8 then 
		setSumoLayout('sumo')
		disallowSumoResets(allInputActions)
	end
	if gamestate.gameRunning and time and time >= -5 and time <= 0 then
		if not goalPrefabActive then -- mitigation for when no goal spawned
			spawnSumoGoal("art/goal1.prefab.json") -- might be causing two safezones to spawn in each other
		end
	end
	if gamestate.gameRunning and time and time < 0 then
		be:queueAllObjectLua("controller.setFreeze(1)")
		be:queueAllObjectLua("Sumo.setResetDelay(" .. resetDelay .. ")")
		-- for vehID, vehData in pairs(MPVehicleGE.getOwnMap()) do
		--	local veh = be:getObjectByID(vehID)
		--	veh:queueLuaCommand('controller.setFreeze(1)')
		-- end
		disallowSumoResets(allInputActions)
		--core_environment.enableChanges(false) -- this disables lua controls as well
		isPlayerDead = false
	end
	if gamestate.gameRunning and time and time == 0 then 
		be:queueAllObjectLua("controller.setFreeze(0)")
		-- for vehID, vehData in pairs(MPVehicleGE.getOwnMap()) do
		--	local veh = be:getObjectByID(vehID)
		--	veh:queueLuaCommand('controller.setFreeze(0)')
		-- end
		-- allowSumoResets(allInputActions)
		disallowSumoResets(blockedInputActionsOnRound)
	end
	if gamestate.gameRunning then safezoneTimer.watching = false end -- a new round started, this one we are told all about
	if (gamestate.gameRunning or safezoneTimer.watching) and not gamestate.gameEnding and time >= 0 then
		safezoneTimer.sync(time)
	end
	if safezoneTimer.watching then
		safezoneTimer.showWatchLayout()
		if safezoneTimer.layoutShown then M.watcher.tick() end
	end
	if gamestate.gameRunning and time and time <= 0 and time > -4 then
		if gamestate.players[MPConfig.getNickname()] and next(MPVehicleGE.getOwnMap()) == nil then gamestate.players[MPConfig.getNickname()] = nil end -- failsafe for people without vehicles counting in game
		guihooks.trigger('sumoCountdown', math.abs(time))
		if time < 0 then
			Engine.Audio.playOnce('AudioGui', "/art/sound/countdownTick", {volume = 1})
		else
			Engine.Audio.playOnce('AudioGui', "/art/sound/countdownGo", {volume = 1})
		end
	end
	if gamestate.gameRunning and time and time >= 1 and time <= 2 then
		guihooks.trigger('sumoClearCountdown', 0)
	end

	if gamestate.gameRunning and time and time < -3 then
		-- nothing to do yet, the status bar counts down
	elseif gamestate.gameRunning and time and time < -0 then
		for vehID, vehData in pairs(MPVehicleGE.getOwnMap()) do
			if TriggerServerEvent then TriggerServerEvent("markSumoVehicleToExplode", vehData.ownerName) end
		end
	elseif gamestate.gameRunning and not gamestate.gameEnding and time or gamestate.endtime and (gamestate.endtime - time) > 9 then
		local secondsLeft = gamestate.safezoneEndTime and gamestate.safezoneEndTime - time or 0
		if time > 0 and secondsLeft >= 1 and secondsLeft <= 6 then
			if gamestate.safezoneEndAlarm then
				Engine.Audio.playOnce('AudioGui', "/art/sound/timerTick", {volume = 3})
			end
		end
		if isPlayerDead and gamestate.time == playerDiedAtTime + 3 then -- 3 seconds after player died		
			playerDiedAtTime = 0
			if autoSpectate then 
				sumoSpectateAlivePlayer() 
			end
		end
	elseif time and gamestate.endtime and (gamestate.endtime - time) < 7 then
		if autoSpectate and isPlayerDead and (gamestate.endtime - time) == 3 then
			sumoStopSpectating()
		end
		safezoneTimer.stop()
	end
	if TriggerServerEvent then TriggerServerEvent('setSumoList', jsonEncode(extensions.getLoadedExtensionsNames())) end
	pushSumoStatusBar()
	pushSumoStageUi() -- keeps the spectator bar up to date
end

function requestSumoGameState()
	if TriggerServerEvent then TriggerServerEvent("requestSumoGameState","nil") end
end

local distancecolor = -1

function sumoColor(player,vehicle,team,dt)
	local teamColor
	if gamestate.teams and player.team then
		teamColor = colors[player.team]
	end
	-- if player.hasFlag == true then
		if not vehicle.transition or not vehicle.colortimer then
			vehicle.transition = 1
			vehicle.colortimer = 1.6
		end
		local veh = be:getObjectByID(vehicle.gameVehicleID)
		if veh then
			if not vehicle.originalColor then
				vehicle.originalColor = veh.color
			end
			if not vehicle.originalcolorPalette0 then
				vehicle.originalcolorPalette0 = veh.colorPalette0
			end
			if not vehicle.originalcolorPalette1 then
				vehicle.originalcolorPalette1 = veh.colorPalette1
			end

			if not gamestate.gameEnding or (gamestate.endtime - gamestate.time) > 1 then
				local transition = vehicle.transition
				local colortimer = vehicle.colortimer
				local color = 0.6 - (1*((1+math.sin(colortimer))/2)*0.2)
				local colorfade = (1*((1+math.sin(colortimer))/2))*math.max(0.6,transition)
				local bluefade = 1 -((1*((1+math.sin(colortimer))/2))*(math.max(0.6,transition)))
				local teamColorfade = 1 -((1*((1+math.sin(colortimer))/2))*(math.max(0.6,transition)))
				if gamestate.settings and not gamestate.settings.ColorPulse then
					color = 0.6
					colorfade = transition
					bluefade = 1 - transition
				end

				if teamColor then
					veh.color = ColorF((teamColor[1] * teamColorfade) / 255, (teamColor[2] * teamColorfade) / 255, (teamColor[3] * teamColorfade) / 255, vehicle.originalColor.w):asLinear4F()
					veh.colorPalette0 = ColorF((teamColor[1] * teamColorfade) / 255,(teamColor[2] * teamColorfade) / 255, (teamColor[3] * teamColorfade) / 255, vehicle.originalcolorPalette0.w):asLinear4F()
					veh.colorPalette1 = ColorF((teamColor[1] * teamColorfade) / 255,(teamColor[2] * teamColorfade) / 255, (teamColor[3] * teamColorfade) / 255, vehicle.originalcolorPalette1.w):asLinear4F()
				else
					veh.color = ColorF(vehicle.originalColor.x*colorfade, vehicle.originalColor.y*colorfade, (vehicle.originalColor.z*colorfade) + (color*bluefade), vehicle.originalColor.w):asLinear4F()
					veh.colorPalette0 = ColorF(vehicle.originalcolorPalette0.x*colorfade, vehicle.originalcolorPalette0.y*colorfade, (vehicle.originalcolorPalette0.z*colorfade) + (color*bluefade), vehicle.originalcolorPalette0.w):asLinear4F()
					veh.colorPalette1 = ColorF(vehicle.originalcolorPalette1.x*colorfade, vehicle.originalcolorPalette1.y*colorfade, (vehicle.originalcolorPalette1.z*colorfade) + (color*bluefade), vehicle.originalcolorPalette1.w):asLinear4F()
				end
				vehicle.colortimer = colortimer + (dt*2.6)
				if transition > 0 then
					vehicle.transition = math.max(0,tFransition - dt)
				end

				vehicle.color = color
				vehicle.colorfade = colorfade
				vehicle.bluefade = bluefade
			elseif (gamestate.endtime - gamestate.time) <= 1 then
				local transition = vehicle.transition
				local color = vehicle.color or 0
				local colorfade = vehicle.colorfade or 1
				local bluefade = vehicle.bluefade or 0
			
				veh.color = ColorF(vehicle.originalColor.x*colorfade, vehicle.originalColor.y*colorfade , (vehicle.originalColor.z*colorfade) + (color*bluefade), vehicle.originalColor.w):asLinear4F()
				veh.colorPalette0 = ColorF(vehicle.originalcolorPalette0.x*colorfade, vehicle.originalcolorPalette0.y*colorfade, (vehicle.originalcolorPalette0.z*colorfade) + (color*bluefade), vehicle.originalcolorPalette0.w):asLinear4F()
				veh.colorPalette1 = ColorF(vehicle.originalcolorPalette1.x*colorfade, vehicle.originalcolorPalette1.y*colorfade, (vehicle.originalcolorPalette1.z*colorfade) + (color*bluefade), vehicle.originalcolorPalette1.w):asLinear4F()
			
				vehicle.colorfade = math.min(1,colorfade + dt)
				vehicle.bluefade = math.max(0,bluefade - dt)
				vehicle.colortimer = 1.6
				if transition < 1 then
					vehicle.transition = math.min(1,transition + dt)
				end
			end
		end
	-- end
end

-- Crazy Taxi style arrow: floats at the top of the view, in front of the camera, and points at the safezone in 3D.
-- Drawn with debugDrawer triangles, shaded by hand because they are unlit.
local arrowEnabled = true -- the server's "safezoneArrow" setting (setSafezoneArrow)
local arrowTime = 0
local arrowPulse = 0 -- phase of the size pulse, added up per frame so changing its speed never makes it jump
local arrowDir -- smoothed pointing direction
local arrowOutline = { -- arrow shape in local space: x = right, y = forward (towards the safezone)
	{-0.22, -0.75}, { 0.22, -0.75}, { 0.22,  0.10}, { 0.55,  0.10},
	{ 0.00,  0.80}, {-0.55,  0.10}, {-0.22,  0.10},
}
local arrowTopTris = {{1, 2, 3}, {1, 3, 7}, {4, 5, 6}} -- the shaft and the head
local arrowThickness = 0.18
local arrowLightDir = vec3(0.3, -0.4, 0.85):normalized()
-- The lowest point of the arrow (tilted, bobbing) is about 0.3 m below its centre, so its centre stays
-- this high above the roof of your car, or above the top of your podium crown when you have one.
-- One table for all of it: the client file is close to Lua's limit of 200 top-level locals.
local arrowHeight = {
	roofClearance = 0.5,
	crownClearance = 0.6,
	propMargin = 0.1, -- a prop's position is its origin, so its mesh reaches a bit higher
	maxAbove = 2.5, -- anything higher above the box is a bad reading, not a roof prop or decoration
	propRefresh = 2, -- seconds between prop measurements
	scanBudget = 4000, -- flexbody vertices read per frame, so measuring a car never stutters
	vehID = nil, above = 0, age = math.huge, -- how far roof props stick out above the node box, and when it was measured
	flex = nil, -- flexbody scan of your car: how far its highest flexbody vertex sits above its highest node, at rest
}

-- Highest point of the car's meshes above its node box top: getSpawnWorldOOBB() only covers the nodes, so
-- props on the roof (light bars, racks, signs) stick out above it. Uses the vehicle's world box, which
-- covers its meshes, and the live position of every prop. 0 when nothing sticks out.
function arrowHeight.propsAboveBox(veh, vehData, boxTop, upSign) -- boxTop is a height: z * upSign
	local highest = boxTop
	local ok, worldBox = pcall(veh.getWorldBox, veh)
	if ok and worldBox and worldBox.maxExtents then highest = math.max(highest, upSign > 0 and worldBox.maxExtents.z or -worldBox.minExtents.z) end
	local props = vehData and vehData.vdata and vehData.vdata.props
	local vehZ = veh:getPosition().z
	for _, prop in pairs(props or {}) do
		if prop.pid and not prop.disabled and prop.mesh ~= "SPOTLIGHT" and prop.mesh ~= "POINTLIGHT" then
			local okProp, z = pcall(function()
				return veh:getProp(prop.pid):getLiveTransformWorld():getColumn(3).z + vehZ
			end)
			if okProp and type(z) == "number" then highest = math.max(highest, z * upSign + arrowHeight.propMargin) end
		end
	end
	local above = highest - boxTop
	if above > arrowHeight.maxAbove then return 0 end
	return math.max(0, above)
end

-- Decorations like the holiday presents and candy canes are flexbodies placed above the roof, which
-- neither the node box nor the world box nor the props cover. Their rest-pose vertices (getInitVertexPos,
-- in jbeam space like the nodes) say how far they reach above the highest node. Reads a few thousand per
-- frame, as the game's part camera does, once per spawn: a new vehicle data table starts a new scan.
function arrowHeight.flexAboveNodes(veh, vehData)
	local scan = arrowHeight.flex
	if not scan or scan.vehData ~= vehData then
		scan = {vehData = vehData, above = 0, list = {}, i = 1, vert = 0, top = -math.huge, nodeTop = -math.huge}
		arrowHeight.flex = scan
		local vdata = vehData and vehData.vdata
		if not (vdata and vdata.nodes) then scan.done = true return 0 end
		for _, node in pairs(vdata.nodes) do
			if node.pos and node.pos.z > scan.nodeTop then scan.nodeTop = node.pos.z end
		end
		for _, flexbody in pairs(vdata.flexbodies or {}) do
			if flexbody.fid then table.insert(scan.list, flexbody.fid) end
		end
	end
	local budget = arrowHeight.scanBudget
	while not scan.done and budget > 0 do
		local fid = scan.list[scan.i]
		if not fid then
			scan.done = true
			local above = scan.top - scan.nodeTop
			scan.above = (above > 0 and above <= arrowHeight.maxAbove) and above or 0
			break
		end
		local ok, mesh = pcall(veh.getFlexmesh, veh, fid)
		local okCount, count = pcall(function() return mesh:getVertexCount() end)
		count = (ok and mesh and okCount and count) or 0
		local last = math.min(count - 1, scan.vert + budget - 1)
		local okScan = pcall(function()
			for v = scan.vert, last do
				local z = mesh:getInitVertexPos(v).z
				if z > scan.top then scan.top = z end
			end
		end)
		budget = budget - math.max(1, last - scan.vert + 1)
		if not okScan or last >= count - 1 then
			scan.i, scan.vert = scan.i + 1, 0
		else
			scan.vert = last + 1
		end
	end
	return scan.above
end

-- Roof props and decorations sit below the car when it is on its side or roof, so they only count while
-- it is upright. Props are measured on the first frame for a car, then every few seconds while it is
-- upright and nearly still, where the meshes and the node box agree; in between the stored offset just
-- rides on the box top. Decorations are measured once per spawn, at rest, so they never move.
function arrowHeight.roofProps(dt, veh, boxTop, uprightness, upSign)
	local h = arrowHeight
	local vehID = veh:getID()
	local vehData = extensions.core_vehicle_manager and extensions.core_vehicle_manager.getVehicleData(vehID)
	if h.vehID ~= vehID then
		h.vehID, h.above, h.age = vehID, 0, math.huge
	end
	local firstReading = h.age == math.huge
	h.age = h.age + dt
	if h.age >= h.propRefresh and uprightness > 0.9 and (firstReading or veh:getVelocity():length() < 3) then
		h.above = h.propsAboveBox(veh, vehData, boxTop, upSign)
		h.age = 0
	end
	local decorations = h.flexAboveNodes(veh, vehData)
	return math.max(h.above, decorations) * clamp((uprightness - 0.5) * 2, 0, 1) -- fades out as the car tips over, no jump
end

local function sumoOwnCrownTop(vehPos, upSign) -- top of the podium crown on this car (sumoCrown1-3), or nil
	for rank = 1, 3 do
		local crown = scenetree.findObject("sumoCrown" .. rank)
		if crown then
			local pos = crown:getPosition()
			if (vec3(pos.x, pos.y, 0) - vec3(vehPos.x, vehPos.y, 0)):length() < 2
				and math.abs(pos.z - vehPos.z) < 8 then -- not the crown of a car on the ceiling above, or on the floor below
				local box = crown:getWorldBox()
				return upSign > 0 and box.maxExtents.z or box.minExtents.z
			end
		end
	end
end

local function drawShadedTri(lightDir, n, a, b, c, r, g, bl, alpha) -- n: outward normal of the face
	local light = 0.45 + 0.55 * math.max(0, n:dot(lightDir)) -- flat shading with some ambient
	local cr, cg, cb = floor(r * light), floor(g * light), floor(bl * light)
	-- drawTriSolid takes a packed colour number, which BeamNG's global color() makes
	local col = color and color(cr, cg, cb, alpha) or bit.bor(bit.lshift(cr, 24), bit.lshift(cg, 16), bit.lshift(cb, 8), alpha)
	debugDrawer:drawTriSolid(a, b, c, col)
	debugDrawer:drawTriSolid(a, c, b, col) -- both windings, so culling never hides a face
end

local function drawSafezoneArrow(dt, isInsideSafezone, vehBox, veh)
	if not arrowEnabled or isPlayerDead or not goalPos or not goalPrefabActive then return end
	local camPos = core_camera.getPosition()
	local camRot = core_camera.getQuat()
	if not camPos or not camRot then return end
	camRot = quat(camRot)
	local camForward = camRot * vecY
	local camUp = camRot * vecZ

	arrowTime = arrowTime + dt
	local anchor = camPos + camForward * 6 + camUp * 1.4
	-- highest point of the car, also when it is on its side or roof. Heights are z * upSign, so higher is always
	-- further from the surface the car drives on, also on the ceiling in reverse gravity.
	local upSign = veh and sumoHeli.upSign(veh:getID()) or 1
	local vehPos, half = vehBox:getCenter(), vehBox:getHalfExtents()
	local roof = vehPos.z * upSign + math.abs(vehBox:getAxis(0).z) * half.x + math.abs(vehBox:getAxis(1).z) * half.y + math.abs(vehBox:getAxis(2).z) * half.z
	if veh then roof = roof + arrowHeight.roofProps(dt, veh, roof, vehBox:getAxis(2).z * upSign, upSign) end -- plus props on the roof
	local crownTop = sumoOwnCrownTop(vehPos, upSign)
	local height = math.max(anchor.z * upSign, roof + arrowHeight.roofClearance, crownTop and crownTop * upSign + arrowHeight.crownClearance or -math.huge)
	anchor.z = (height + math.sin(arrowTime * 3) * 0.06) * upSign -- bob

	local toGoal = goalPos - anchor
	if toGoal:length() < 0.01 then return end
	local target = toGoal:normalized()
	local dist = (goalPos - vehPos):length()
	target.z = clamp(target.z, -0.35, 0.35) -- keep it readable when the safezone is far below or above
	target = target:normalized()
	if not arrowDir then arrowDir = target end
	local blended = arrowDir + (target - arrowDir) * math.min(1, dt * 8) -- swing smoothly when the safezone moves
	arrowDir = blended:length() > 1e-3 and blended:normalized() or target

	local worldUp = vec3(0, 0, upSign)
	local lightDir = vec3(arrowLightDir.x, arrowLightDir.y, arrowLightDir.z * upSign)
	local right = arrowDir:cross(worldUp)
	if right:length() < 1e-3 then right = camRot * vecX end
	right = right:normalized()
	local up = right:cross(arrowDir):normalized()

	-- green when there is time, red when the safezone is about to close, faded when you are already safe
	local phase = safezoneTimer.progress() or 0
	local urgency = clamp((phase - 0.5) * 2, 0, 1)
	local r, g, b = floor(40 + 215 * urgency), floor(230 - 170 * urgency), 40
	local alpha = isInsideSafezone and 90 or 235
	arrowPulse = (arrowPulse + dt * (4 + 4 * urgency)) % (2 * math.pi) -- a calm pulse that gets a little faster near the end
	local scale = 0.7 * (1 + (0.03 + 0.03 * urgency) * math.sin(arrowPulse))

	local top, bottom = {}, {}
	local half = arrowThickness * 0.5
	for i, p in ipairs(arrowOutline) do
		local base = anchor + right * (p[1] * scale) + arrowDir * (p[2] * scale)
		top[i] = base + up * (half * scale)
		bottom[i] = base - up * (half * scale)
	end
	for _, t in ipairs(arrowTopTris) do
		drawShadedTri(lightDir, up, top[t[1]], top[t[2]], top[t[3]], r, g, b, alpha)
		drawShadedTri(lightDir, -up, bottom[t[1]], bottom[t[3]], bottom[t[2]], r, g, b, alpha)
	end
	local n = #arrowOutline
	for i = 1, n do
		local j = i % n + 1
		-- the outline goes counterclockwise, so (dy, -dx) of an edge points out of the arrow
		local dx, dy = arrowOutline[j][1] - arrowOutline[i][1], arrowOutline[j][2] - arrowOutline[i][2]
		local side = (right * dy - arrowDir * dx):normalized()
		drawShadedTri(lightDir, side, top[i], bottom[i], bottom[j], r, g, b, alpha)
		drawShadedTri(lightDir, side, top[i], bottom[j], top[j], r, g, b, alpha)
	end

	if not isInsideSafezone then
		debugDrawer:drawTextAdvanced(anchor + camUp * 0.55, string.format("%d m", floor(dist)), ColorF(1, 1, 1, 1), true, false, ColorI(0, 0, 0, 160))
	end
end

function setSafezoneArrow(enabled) -- "true" or "false", an admin can turn the arrow off for everyone
	arrowEnabled = enabled ~= "false"
end

-- ============ Podium crowns ============
-- Gold, silver and bronze crowns float on top of the cars of the 3 players with the highest total score.
-- The server sends the total score of everyone online (setSumoCrowns), every client ranks them itself.
-- Crowns show all the time (in rounds, between rounds and in auto mode), as long as the player has a car.
local CROWN_SHAPES = {"/art/sumo_crown_gold.dae", "/art/sumo_crown_silver.dae", "/art/sumo_crown_bronze.dae"}
local CROWN_WIDTH = 0.5 -- m, the shapes are 1 m wide
local CROWN_GAP = 0.03 -- m between the roof and the crown
local CROWN_SPIN = 0.8 -- rad/s
local CROWN_RANK_INTERVAL = 0.5 -- s between rankings, cars spawn and get deleted all the time
local crownsEnabled = false
local crownScores = {} -- player name -> total score
local crownObjects = {} -- rank -> {id = scene object id of the crown TSStatic}
local crownRanking = {} -- rank -> {name, score, vehID}
local crownRankTimer = 0
local crownAngle = 0
local crownBoxes = {} -- vehID -> the car's bounding box, kept in the car's own frame (see sumoCrownBox)
-- How high the car's meshes stick out above its node box (one table: the client file is close to Lua's 200 locals)
local crownHeight = {
	BOX_REFRESH = 2, -- s between box refreshes while the car is (nearly) standing still
	PROP_MARGIN = 0.1, -- m above a prop's origin, props have no size we can read
	MAX_ABOVE = 2.5, -- m, anything higher than this above the node box is ignored (broken off, glitched boxes)
	SCAN_BUDGET = 4000, -- flexbody vertices read per frame, so measuring a car never stutters
	flex = {}, -- vehID -> flexbody scan: how far the highest flexbody vertex sits above the highest node, at rest
}

local function removeSumoCrown(rank)
	local crown = crownObjects[rank]
	crownObjects[rank] = nil -- cleared first, so a failed delete can't leave a stale entry behind
	-- look the object up by the id stored at creation: calling anything on crown.obj itself throws
	-- once the game has deleted it (rejoin, server restart, level change)
	local obj = crown and crown.id and scenetree.findObjectById(crown.id)
	if obj then pcall(obj.delete, obj) end
end

local function removeSumoCrowns()
	for rank in pairs(crownObjects) do removeSumoCrown(rank) end
	crownRanking = {}
end

local function rankSumoCrowns() -- the 3 highest total scores of everyone online, whether they have a car or not
	crownRanking = {}
	if not crownsEnabled then return end
	local ranked = {}
	for name, score in pairs(crownScores) do
		score = tonumber(score) or 0
		if score > 0 then table.insert(ranked, {name = name, score = score}) end
	end
	table.sort(ranked, function(a, b)
		if a.score ~= b.score then return a.score > b.score end
		return a.name < b.name
	end)
	local carOf = {} -- player name -> {vehID, serverVehID}, one car per player
	if MPVehicleGE then
		for serverVehID, vehData in pairs(MPVehicleGE.getVehicles() or {}) do
			local name, vehID = vehData.ownerName, vehData.gameVehicleID
			if name and vehID and vehID >= 0 and be:getObjectByID(vehID) then
				local current = carOf[name]
				if not current or tostring(serverVehID) < tostring(current.serverVehID) then -- same car on every client
					carOf[name] = {vehID = vehID, serverVehID = serverVehID}
				end
			end
		end
	end
	for rank = 1, math.min(3, #ranked) do
		local car = carOf[ranked[rank].name]
		crownRanking[rank] = {name = ranked[rank].name, score = ranked[rank].score, vehID = car and car.vehID}
	end
end

-- The car's frame from its ref nodes, in absolute double precision positions like the game's cameras use.
-- getPosition() and getSpawnWorldOOBB() follow the scene object, which jumps on the floating point grid
-- while the car moves, so anything placed from them shakes back and forth.
local function sumoCarFrame(veh, refNodes)
	local ref = vec3(veh:getNodeAbsPositionXYZ(refNodes.ref))
	local nx = (vec3(veh:getNodeAbsPositionXYZ(refNodes.left)) - ref):normalized()
	local ny = vec3(veh:getNodeAbsPositionXYZ(refNodes.back)) - ref
	local nz = nx:cross(ny):normalized()
	return ref, nx, nz:cross(nx), nz
end

-- Highest point of the car's meshes above its node box: getSpawnWorldOOBB() only covers the nodes, so
-- props on the roof (light bars, racks, signs) stick out above it. Uses the vehicle's world box and the
-- live position of every prop. 0 when nothing sticks out.
function crownHeight.propsAboveBox(veh, vehData, boxTop, upSign) -- boxTop is a height: z * upSign
	local highest = boxTop
	local ok, worldBox = pcall(veh.getWorldBox, veh)
	if ok and worldBox and worldBox.maxExtents then highest = math.max(highest, upSign > 0 and worldBox.maxExtents.z or -worldBox.minExtents.z) end
	local vehZ = veh:getPosition().z
	for _, prop in pairs(vehData.vdata.props or {}) do
		if prop.pid and not prop.disabled and prop.mesh ~= "SPOTLIGHT" and prop.mesh ~= "POINTLIGHT" then
			local okProp, z = pcall(function()
				return veh:getProp(prop.pid):getLiveTransformWorld():getColumn(3).z + vehZ
			end)
			if okProp and type(z) == "number" then highest = math.max(highest, z * upSign + crownHeight.PROP_MARGIN) end
		end
	end
	local above = highest - boxTop
	if above > crownHeight.MAX_ABOVE then above = 0 end
	return math.max(0, above)
end

-- Decorations like the holiday presents and candy canes are flexbodies placed above the roof, which
-- neither the node box nor the props cover. Their rest-pose vertices (getInitVertexPos, in jbeam space like
-- the nodes) say how far they reach above the highest node. Read a few thousand per frame, as the game's
-- part camera does, and only for the crowned cars. Returns {above = m, up = jbeam up in the car's frame}.
function crownHeight.flexAboveNodes(vehID, veh, vehData)
	local scan = crownHeight.flex[vehID]
	if not scan then
		local vdata = vehData.vdata
		local refNodes = vdata.refNodes[0]
		local function restPos(cid) local n = vdata.nodes and vdata.nodes[cid] return n and n.pos and vec3(n.pos.x, n.pos.y, n.pos.z) end
		local ref, left, back = restPos(refNodes.ref), restPos(refNodes.left), restPos(refNodes.back)
		scan = {above = 0, list = {}, i = 1, vert = 0, top = -math.huge, nodeTop = -math.huge}
		crownHeight.flex[vehID] = scan
		if not (ref and left and back) then scan.done = true return scan end
		local nx = (left - ref):normalized()
		local nz = nx:cross(back - ref):normalized()
		scan.up = vec3(nx.z, nz:cross(nx).z, nz.z) -- jbeam up in the car's frame (see sumoCarFrame)
		for _, node in pairs(vdata.nodes) do
			if node.pos and node.pos.z > scan.nodeTop then scan.nodeTop = node.pos.z end
		end
		for _, flexbody in pairs(vdata.flexbodies or {}) do
			if flexbody.fid then table.insert(scan.list, flexbody.fid) end
		end
	end
	local budget = crownHeight.SCAN_BUDGET
	while not scan.done and budget > 0 do
		local fid = scan.list[scan.i]
		if not fid then
			scan.done = true
			local above = scan.top - scan.nodeTop
			scan.above = (above > 0 and above <= crownHeight.MAX_ABOVE) and above or 0
			break
		end
		local ok, mesh = pcall(veh.getFlexmesh, veh, fid)
		local okCount, count = pcall(function() return mesh:getVertexCount() end)
		count = (ok and mesh and okCount and count) or 0
		local last = math.min(count - 1, scan.vert + budget - 1)
		local okScan = pcall(function()
			for v = scan.vert, last do
				local z = mesh:getInitVertexPos(v).z
				if z > scan.top then scan.top = z end
			end
		end)
		budget = budget - (last - scan.vert + 1)
		if not okScan or last >= count - 1 then
			scan.i, scan.vert = scan.i + 1, 0
		else
			scan.vert = last + 1
		end
	end
	return scan
end

-- The bounding box is read when the car is first seen and then only while it (nearly) stands still,
-- where the box and the nodes agree, and stored relative to the car's frame.
local function sumoCrownBox(vehID, veh, dt, upSign)
	local box = crownBoxes[vehID]
	if box == false then return nil end
	if box then
		box.age = box.age + dt
		if box.flex and not box.flex.done then crownHeight.flexAboveNodes(vehID, veh, box.vehData) end
		if box.age < crownHeight.BOX_REFRESH or veh:getVelocity():length() > 1 then return box end
	end
	local vehData = extensions.core_vehicle_manager and extensions.core_vehicle_manager.getVehicleData(vehID)
	local refNodes = vehData and vehData.vdata and vehData.vdata.refNodes and vehData.vdata.refNodes[0]
	if not (refNodes and refNodes.ref and refNodes.left and refNodes.back) then
		crownBoxes[vehID] = false
		return nil
	end
	local ref, nx, ny, nz = sumoCarFrame(veh, refNodes)
	local oobb = veh:getSpawnWorldOOBB()
	local half = oobb:getHalfExtents()
	local function toCar(v) return vec3(v:dot(nx), v:dot(ny), v:dot(nz)) end
	box = {
		refNodes = refNodes, age = 0, vehData = vehData,
		center = toCar(oobb:getCenter() - (veh:getPosition() + veh:getNodePosition(refNodes.ref))),
		axes = {toCar(oobb:getAxis(0) * half.x), toCar(oobb:getAxis(1) * half.y), toCar(oobb:getAxis(2) * half.z)},
		up = toCar(vec3(0, 0, upSign)), -- up for the car when the props were measured
	}
	local boxTop = oobb:getCenter().z * upSign
	for _, axis in ipairs({oobb:getAxis(0) * half.x, oobb:getAxis(1) * half.y, oobb:getAxis(2) * half.z}) do boxTop = boxTop + math.abs(axis.z) end
	box.props = crownHeight.propsAboveBox(veh, vehData, boxTop, upSign)
	box.flex = crownHeight.flexAboveNodes(vehID, veh, vehData)
	crownBoxes[vehID] = box
	return box
end

local function updateSumoCrowns(dt)
	if not crownsEnabled then
		if next(crownObjects) then removeSumoCrowns() end
		return
	end
	crownRankTimer = crownRankTimer - dt
	if crownRankTimer <= 0 then
		crownRankTimer = CROWN_RANK_INTERVAL
		rankSumoCrowns()
	end
	crownAngle = (crownAngle + dt * CROWN_SPIN) % (2 * math.pi)
	local spin = quatFromEuler(0, 0, crownAngle)
	local spinUpsideDown = quatFromAxisAngle(vec3(1, 0, 0), math.pi) * spin
	for rank = 1, 3 do
		local ranked = crownRanking[rank]
		local veh = ranked and ranked.vehID and be:getObjectByID(ranked.vehID) -- no car: no crown, the rank stays theirs
		local player = ranked and gamestate.gameRunning and gamestate.players and gamestate.players[ranked.name]
		if player and player.dead then veh = nil end -- the crown keeps its rank, it just isn't shown on the wreck
		local crown = crownObjects[rank]
		local crownObj = crown and crown.id and scenetree.findObjectById(crown.id)
		if crown and not crownObj then -- deleted by the game (level change, rejoin, server restart)
			crownObjects[rank] = nil
			crown = nil
		end
		if not veh then
			if crown then removeSumoCrown(rank) end
		else
			if not crown then
				local obj = createObject('TSStatic')
				obj:setField('shapeName', 0, CROWN_SHAPES[rank])
				obj:setField('collisionType', 0, "None")
				obj:setField('decalType', 0, "None")
				obj.canSave = false
				obj.scale = vec3(CROWN_WIDTH, CROWN_WIDTH, CROWN_WIDTH)
				-- moved every frame: like the game's own moving TSStatics (arrowGPS, race markers), keep it out of the
				-- static shape manager, which batches static shapes and made the crown lag back and forth behind the car
				obj.dynamic = true
				obj:registerObject("sumoCrown" .. rank)
				scenetree.MissionGroup:addObject(obj)
				crown = {id = obj:getID()}
				crownObjects[rank] = crown
				crownObj = obj
			end
			-- straight up above the highest point of the car, also when it is on its side or roof.
			-- In reverse gravity up is world down, so the crown hangs upside down on the roof side of the car.
			local upSign = sumoHeli.upSign(ranked.vehID)
			local rot = upSign > 0 and spin or spinUpsideDown
			local center, top
			local box = sumoCrownBox(ranked.vehID, veh, dt, upSign)
			if box then
				local ref, nx, ny, nz = sumoCarFrame(veh, box.refNodes)
				local function toWorld(v) return nx * v.x + ny * v.y + nz * v.z end
				center = ref + toWorld(box.center)
				top = 0
				for _, axis in ipairs(box.axes) do top = top + math.abs(toWorld(axis).z) end
				-- roof props and decorations only stick out up while the car is (about) the right way up
				local props = box.props * math.max(0, toWorld(box.up).z * upSign)
				local flex = box.flex
				local decorations = (flex and flex.up) and flex.above * math.max(0, toWorld(flex.up).z * upSign) or 0
				top = top + math.max(props, decorations)
			else -- no ref nodes: the scene object's box, which shakes while driving
				local oobb = veh:getSpawnWorldOOBB()
				local half = oobb:getHalfExtents()
				center = oobb:getCenter()
				top = math.abs(oobb:getAxis(0).z) * half.x + math.abs(oobb:getAxis(1).z) * half.y + math.abs(oobb:getAxis(2).z) * half.z
			end
			local transform = QuatF(rot.x, rot.y, rot.z, rot.w):getMatrix()
			transform:setPosition(vec3(center.x, center.y, center.z + (top + CROWN_GAP) * upSign))
			crownObj:setTransform(transform)
		end
	end
end

local function forgetSumoCrownBox(vehID) -- respawned or replaced cars get a new box
	crownBoxes[vehID] = nil
	crownHeight.flex[vehID] = nil
end

function setSumoUnlimitedBoost(enabled) -- debug, for taking pictures: "true" or "false", for every car with the holiday boost (vehicle/extensions/auto/SumoUnlimitedBoost.lua)
	M.unlimitedBoost = tostring(enabled) == "true"
	be:queueAllObjectLua("if SumoUnlimitedBoost then SumoUnlimitedBoost.setEnabled(" .. tostring(M.unlimitedBoost) .. ") end")
end

function onSumoCarSpawned(vehID)
	forgetSumoCrownBox(vehID)
	local veh = M.unlimitedBoost and be:getObjectByID(vehID)
	if veh then veh:queueLuaCommand("if SumoUnlimitedBoost then SumoUnlimitedBoost.setEnabled(true) end") end
end

function setSumoCrowns(data) -- {enabled = bool, scores = {player name = total score}}
	data = jsonDecode(data or "") or {}
	crownsEnabled = data.enabled == true
	crownScores = type(data.scores) == "table" and data.scores or {}
	crownRankTimer = 0
	if not crownsEnabled then removeSumoCrowns() end
end

-- Keeps menus closed while a round runs. The game turns every MenuHide into a navigation to the gameplay route,
-- even when it is already there, so sending it every frame started (and cancelled) a new navigation 30+ times a second.
-- Only send it when another route is open, and at most every MENU_HIDE_INTERVAL so the previous one can finish.
local MENU_HIDE_INTERVAL = 0.5 -- s
local menuHideTimer = 0
local function blockSumoMenuDuringRound(dt)
	menuHideTimer = menuHideTimer - dt
	if menuHideTimer > 0 then return end
	local router, menuManager = extensions.ui_router, extensions.ui_menuManager
	if router and router.getCurrent then
		local current = router.getCurrent()
		local routeName = current and current.resolved and current.resolved.name
		local gameplayRoute = menuManager and menuManager.getGameplayRoute and menuManager.getGameplayRoute() or "play"
		if routeName == "play" or routeName == gameplayRoute then return end
	end
	menuHideTimer = MENU_HIDE_INTERVAL
	guihooks.trigger('MenuHide') -- block menu when game is running
end

function onPreRender(dt)
	-- onDrawSumoMenu()
	sumoHeli.tick(dt)
	if SumoGamepad then SumoGamepad.setFlying(sumoHeli.isFlying()) end
	updateSumoCrowns(dt)
	executeLuaSandboxed = newExecuteLua
	if joinPromptTimer then
		joinPromptTimer = joinPromptTimer - dt
		if joinPromptTimer <= 0 then
			joinPromptTimer = nil
			showSumoJoinPrompt()
		end
	end
	if isSumoAdminEditing and isSumoAdminEditing() then drawSumoAdminMarkers(dt) end
	if not gamestate.gameRunning then
		if resetPromptVisible then setResetPrompt({state = 'hidden'}) end
		return
	end
	handleResetState()
	blockSumoMenuDuringRound(dt)
	settings.setValue("trafficSimpleVehicles", false)
	updateResetHold()
	if simTimeAuthority.get ~= 1 then
		simTimeAuthority.setInstant(1)
	end
	for vehID, vehData in pairs(MPVehicleGE.getOwnMap()) do
		local veh = be:getObjectByID(vehID)
		veh:queueLuaCommand("Sumo.requestSumoAirSpeedKmh()")
	end
	if not goalPos or not goalVecX or not goalVecY or not goalVecZ then return end
	if not be:getPlayerVehicle(0) then return end
	local playerVehicle = be:getPlayerVehicle(0)
	local bb1 = playerVehicle:getSpawnWorldOOBB()
	local half = bb1:getHalfExtents()
	local carAxes = {bb1:getAxis(0) * half.x, bb1:getAxis(1) * half.y, bb1:getAxis(2) * half.z}
	local isInsideSafezone = boxTouchesSafezone(bb1:getCenter(), carAxes, goalPos, goalVecX, goalVecY, goalVecZ)
	drawSafezoneArrow(dt, isInsideSafezone, bb1, playerVehicle)

	-- this checks if player has transistioned from inside to outside the safezone or vice versa or it is the first time checking
	if not playerVehicle.isInsideSafezone 
		or isInsideSafezone == true
			or playerVehicle.isInsideSafezone ~= isInsideSafezone 
		then 
			
		playerVehicle.isInsideSafezone = isInsideSafezone
		if isInsideSafezone then
			if debugView then
				debugDrawer:drawSphere(goalPos, 0.1, debugSphereColorTriggered)
				debugDrawer:drawSphere(goalPos + goalVecX, 0.1, debugSphereColorTriggered)
				debugDrawer:drawSphere(goalPos + goalVecY, 0.1, debugSphereColorTriggered)
				debugDrawer:drawSphere(goalPos + goalVecZ, 0.1, debugSphereColorTriggered)
				debugDrawer:drawSphere(goalPos - goalVecX, 0.1, debugSphereColorTriggered)
				debugDrawer:drawSphere(goalPos - goalVecY, 0.1, debugSphereColorTriggered)
				debugDrawer:drawSphere(goalPos - goalVecZ, 0.1, debugSphereColorTriggered)
				debugDrawer:drawTextAdvanced(goalPos, 						"goalPos", ColorF(1,1,1,1), true, false, ColorI(20,255,20,255))
				debugDrawer:drawTextAdvanced(goalPos + goalVecX, "goalVecX", ColorF(1,1,1,1), true, false, ColorI(20,255,20,255))
				debugDrawer:drawTextAdvanced(goalPos + goalVecY, "goalVecY", ColorF(1,1,1,1), true, false, ColorI(20,255,20,255))
				debugDrawer:drawTextAdvanced(goalPos + goalVecZ, "goalVecZ", ColorF(1,1,1,1), true, false, ColorI(20,255,20,255))
				debugDrawer:drawTextAdvanced(goalPos - goalVecX, "goalVec-X", ColorF(1,1,1,1), true, false, ColorI(20,255,20,255))
				debugDrawer:drawTextAdvanced(goalPos - goalVecY, "goalVec-Y", ColorF(1,1,1,1), true, false, ColorI(20,255,20,255))
				debugDrawer:drawTextAdvanced(goalPos - goalVecZ, "goalVec-Z", ColorF(1,1,1,1), true, false, ColorI(20,255,20,255))
			end
			trigger = {}
			trigger.event = "enter"
			trigger.triggerName = "goalTrigger0"
			trigger.subjectID = playerVehicle:getID()
			onSumoTrigger(trigger)
		else
			if debugView then
				debugDrawer:drawSphere(goalPos, 0.1, debugSphereColorNeutral)
				debugDrawer:drawSphere(goalPos + goalVecX, 0.1, debugSphereColorNeutral)
				debugDrawer:drawSphere(goalPos + goalVecY, 0.1, debugSphereColorNeutral)
				debugDrawer:drawSphere(goalPos + goalVecZ, 0.1, debugSphereColorNeutral)
				debugDrawer:drawSphere(goalPos - goalVecX, 0.1, debugSphereColorNeutral)
				debugDrawer:drawSphere(goalPos - goalVecY, 0.1, debugSphereColorNeutral)
				debugDrawer:drawSphere(goalPos - goalVecZ, 0.1, debugSphereColorNeutral)
				debugDrawer:drawTextAdvanced(goalPos, 						"goalPos", ColorF(1,1,1,1), true, false, ColorI(255,20,20,255))
				debugDrawer:drawTextAdvanced(goalPos + goalVecX, "goalVecX", ColorF(1,1,1,1), true, false, ColorI(255,20,20,255))
				debugDrawer:drawTextAdvanced(goalPos + goalVecY, "goalVecY", ColorF(1,1,1,1), true, false, ColorI(255,20,20,255))
				debugDrawer:drawTextAdvanced(goalPos + goalVecZ, "goalVecZ", ColorF(1,1,1,1), true, false, ColorI(255,20,20,255))
				debugDrawer:drawTextAdvanced(goalPos - goalVecX, "goalVec-X", ColorF(1,1,1,1), true, false, ColorI(255,20,20,255))
				debugDrawer:drawTextAdvanced(goalPos - goalVecY, "goalVec-Y", ColorF(1,1,1,1), true, false, ColorI(255,20,20,255))
				debugDrawer:drawTextAdvanced(goalPos - goalVecZ, "goalVec-Z", ColorF(1,1,1,1), true, false, ColorI(255,20,20,255))
			end
			trigger = {}
			trigger.event = "exit"
			trigger.triggerName = "goalTrigger0"
			trigger.subjectID = playerVehicle:getID()
			onSumoTrigger(trigger)
		end
	end
end

function onResetGameplay(id)
	-- print( "onResetGameplay called")
end

function onExtensionUnloaded()
	M.setSelectorShown(false)
	-- resetSumoCarColors()
	setSumoCrowns('{"enabled":false}') -- removes the crowns
	be:queueJS("delete window.sumoStatusBarQueue; delete window.sumoStatusBarLoading; if (window.sumoStatusBar) window.sumoStatusBar.remove()")
	executeLuaSandboxed = ogLuaExecute
	M.showSumoOverlay("sumoadmin", false)
	M.showSumoOverlay("sumomenu", false)
end

function newExecuteLua(cmd, source)
	if blockConsole and src == "GEConsole" then return end
	print('newExecuteLua called ' .. source)
	return ogLuaExecute(cmd, source)	
end

function onExtensionLoaded(extensionName) --this function gets called each time you close the menu (press esc twice)
	-- if gamestate and gamestate.gameRunning then --don't do this
	--	setSumoLayout('scenario')
	-- end
	executeLuaSandboxed = newExecuteLua
end

function onSumoVehicleSpawned(vehID)

end

function onSumoVehicleDeleted(vehID)

end

function onSumoAirSpeedKmh(kmh)
	-- print('onSumoAirSpeedKmh called ' .. kmh)
	playerSpeedKmh = kmh
	if kmh > resetSpeedLimitKmh then
		isPlayerBelowSpeedLimit = false
	else
		isPlayerBelowSpeedLimit = true
	end
end

function setSumoArenasData(contents)
	print("setSumoArenasData called")
	print(contents)
	mapData.arenaData = jsonDecode(contents)
	if SumoEnvironment then SumoEnvironment.setArenaData(mapData.arenaData) end -- a saved environment shows right away
end

function onSumoSaveArena(name)
	newArena.name = name
	if TriggerServerEvent then TriggerServerEvent("sumoSaveArena", jsonEncode(newArena)) end
end

function isInTable(tbl, value)
    for _, v in ipairs(tbl) do
        if v == value then
            return true
        end
    end
    return false
end

local function spawnVehicleConfig(config)
	if type(config) ~= 'table' then config = jsonDecode(config) end
	core_vehicles.replaceVehicle(config.model or config.mainPartName, {model = config.model or config.mainPartName, config = config})
end

function spawnSumoRandomVehicle(isRetry) -- isRetry: the car of this round got lost, we are in the round for sure
	local hasCar = false
	local playerName = ""
	local vehCount = 0
	playerName = MPConfig.getNickname()
	for vehID, vehData in pairs(MPVehicleGE.getOwnMap()) do
		hasCar = true
		print("Playername: " .. playerName .. " vehCount: " .. vehCount)
		break
	end 
	print("Join next round in spawn vehicle: " .. dump(joinNextRound))
	if gamestate.pickToJoin then
		if isSittingOut() then return end -- keeps a car they got since
	elseif not hasCar and not joinNextRound and isRetry ~= true then return end -- skip spectators
	if not playerName then print("No playername!?!?") return end	
	-- every car in this game with who BeamMP says it belongs to, to find cars that stay behind
	local function logCars(when)
		local list = {}
		for _, veh in ipairs(getAllVehicles()) do
			local id = veh:getID()
			local mp = MPVehicleGE.getVehicleByGameID(id)
			list[#list + 1] = string.format("%d %s %s%s", id, tostring(veh:getJBeamFilename()),
				mp and (mp.isLocal and "own" or tostring(mp.ownerName)) or "unlisted",
				SumoMovers and SumoMovers.partOf(id) and " part" or "")
		end
		log('I', 'Sumo', "cars " .. when .. ": " .. table.concat(list, ", "))
	end
	logCars("before the new car")
	if extensions.core_jobsystem then extensions.core_jobsystem.create(function(job) job.sleep(3) logCars("3 s after the new car") end, 1) end
	career_career.closeAllMenus()
	local ogCamNameRVeh = core_camera.getActiveCamName(0)
	core_camera.setByName(0, "free")
	core_camera.resetCamera(0)
	career_career.closeAllMenus()
	for vehID, theCar in pairs(MPVehicleGE.getOwnMap()) do
		local vehicle = scenetree.findObjectById(theCar.gameVehicleID)
		if vehicle then
			vehicle:delete()
		end
    end
	-- BeamMP lists a car as ours only once the server has confirmed it: a car of ours it does not know (still waiting for that,
	-- or left over) would stay next to the new one. Other players' cars are always known; moving parts are not ours to delete.
	for _, veh in ipairs(getAllVehicles()) do
		local id = veh:getID()
		if not MPVehicleGE.getVehicleByGameID(id) and veh.playerUsable ~= false and not (SumoMovers and SumoMovers.partOf(id)) then
			log('W', 'Sumo', "deleting car " .. id .. " (" .. tostring(veh:getJBeamFilename()) .. ") that BeamMP does not list, before the new one spawns")
			veh:delete()
		end
	end
	career_career.closeAllMenus() -- spam this son of a bitch
	for playername, player in pairs(gamestate.players) do
		if playername == playerName then
			print("Playername: " .. playername .. " chosenConfig: " .. dump(player.chosenConfig))
			spawnVehicleConfig(player.chosenConfig)
			if sumoAdminRememberClassCar then sumoAdminRememberClassCar(player.chosenConfigPath) end
			break
		end
	end
	core_camera.setByName(0, ogCamNameRVeh)
	core_camera.resetCamera(0)
end

function onVehicleResetted(vehID)
	print( "onVehicleResetted called")
	if gravityZones.cars[vehID] then gravityZones.apply(vehID) end
	if MPVehicleGE and MPVehicleGE.isOwn(vehID) then SumoUpsideDown.onReset(vehID) end
end

function onSumoShowScoreboard(data)
	print("onSumoShowScoreboard called ")
	if not data then return end
	print("data: " .. data)
	data = jsonDecode(data)
	guihooks.trigger('scoreboardSpawn', {})
	guihooks.trigger('scoreboardSetScores', data)
end

function blockConsole()
	-- print("blockConsole called")
	extensions.core_input_actionFilter.setGroup('sumoConsole', {"toggleConsoleNG"})
	extensions.core_input_actionFilter.addAction(0, 'sumoConsole', true)
	toggleCEFDevConsole = nil --kills the ui console until you restart the game or reload lua
end

function blockEditor()
	-- print("blockEditor called")
	extensions.core_input_actionFilter.setGroup('sumoEditor', {"editorToggle", "objectEditorToggle", "editorSafeModeToggle"}) 
	extensions.core_input_actionFilter.addAction(0, 'sumoEditor', true)

end

local function onGameStateUpdate(state)
	print("onGameStateUpdate called ")
	print(dump(state))
	if gamestate and gamestate.gameRunning and state["state"] == "radial" then
		setSumoLayout(ogUIState['state'],ogUIState['appLayout'],ogUIState['menuItems'])
		return
	end
	-- the radial menu temporarily swaps in the "radial" app layout and puts the previous state back when it closes,
	-- so never remember it as a layout to return to (restoring it later shows a stale radial menu)
	if state["appLayout"] == "radial" then return end
	if state["appLayout"] ~= "sumo" and state["appLayout"] ~= "sumostage" and state["appLayout"] ~= "scenario" then
		ogUIState = state
	end
end

local function onWorldReadyState(state) 
	if motd.enabled then
		guihooks.trigger("ChangeState", {state = "scenario-start"})
	elseif not joinPromptTimer then
		joinPromptTimer = JOIN_PROMPT_DELAY * 2 -- no welcome screen, ask once the world has loaded
	end
	extensions.load("core_funstuff") --TODO: make these function again when extension is unloaded
	core_funstuff.boost = function()
		print("Custom funstuff function called")
		return
	end

	core_funstuff.boostBackwards = function()
		print("Custom funstuff function called")
		return
	end

	core_funstuff.flingDownward = function()
		print("Custom funstuff function called")
		return
	end

	core_funstuff.flingUpward = function()
		print("Custom funstuff function called")
		return
	end

	core_funstuff.closeLatches = function()
		print("Custom funstuff function called")
		return
	end

	core_funstuff.openLatches = function()
		print("Custom funstuff function called")
		return
	end

	core_funstuff.toggleForceField = function()
		print("Custom funstuff function called")
		return
	end

	core_funstuff.explodeVehicle = function()
		print("Custom funstuff function called")
		return
	end

	core_funstuff.extinguishVehicle = function()
		print("Custom funstuff function called")
		return
	end

	core_funstuff.igniteVehicle = function()
		print("Custom funstuff function called")
		return
	end

	core_funstuff.deflateRandomTire = function()
		print("Custom funstuff function called")
		return
	end

	core_funstuff.deflateTires = function()
		print("Custom funstuff function called")
		return
	end

	core_funstuff.breakHinges = function()
		print("Custom funstuff function called")
		return
	end

	core_funstuff.breakAllBreakgroups = function()
		print("Custom funstuff function called")
		return
	end
end

local function onScenarioUIReady(state)
	print("        onScenarioUIReady called " .. tostring(state))
	if state == "start" then
		guihooks.trigger('ScenarioChange', {name = motd.title, description = motd.description, introType = motd.type})
  end
  if state == "play" then	
		guihooks.trigger("ChangeState", {state = "play"}) 
		if not joinPromptTimer then joinPromptTimer = JOIN_PROMPT_DELAY end -- the welcome screen was closed
  end
end

-- Admin menu: the server tells us whether we are an admin (setSumoAdmin), admins toggle the menu with ctrl+shift+s.
-- Server commands go through the sumoAdminCommand event, the server checks again that the sender is an admin.
local isSumoAdmin = false
function isSumoAdminEditing() return isSumoAdmin end -- onPreRender is above this block
local sumoAdminMenuOpen = false

local function sumoToast(type, msg)
	guihooks.trigger('toastrMsg', {type = type, title = "Sumo", msg = msg})
end

-- Goals and spawns are edited as objects in the scene, so they can also be moved with the World Editor:
-- goals are the goal<N>TSStatic markers that spawnSumoGoal makes, spawns are BeamNGWaypoints called sumoSpawn_<N> (the way Transporter does its spawns).
local SUMO_SPAWN_MARKER_PREFIX = "sumoSpawn_"
local editGoalRotations = {} -- goal marker name -> {rx, ry, rz} of goals added with "+ Goal at my car"
local editArenaName = nil -- the arena whose goals and spawns are shown as markers
local sumoMarkerRotationConjugated = nil -- learned from the first marker: whether getRotation returns the conjugate of the rotation we set

local function sumoMarkerNumber(name)
	return tonumber(name:match("(%d+)")) or math.huge
end

local function findSumoEditorObjects(kind)
	local found = {}
	for _, name in pairs(scenetree.getAllObjects()) do
		local matches
		if kind == "goal" then matches = name:find("^goal%d+TSStatic") ~= nil
		else matches = name:find("^" .. SUMO_SPAWN_MARKER_PREFIX) ~= nil end
		if matches then
			local obj = scenetree.findObject(name)
			if obj then table.insert(found, {name = name, obj = obj}) end
		end
	end
	table.sort(found, function(a, b)
		local na, nb = sumoMarkerNumber(a.name), sumoMarkerNumber(b.name)
		if na ~= nb then return na < nb end
		return a.name < b.name
	end)
	return found
end

-- Inverse of quatFromEuler (which rotates in Y * Z * X order): quatFromEuler(sumoQuatToEuler(q)) gives q back
local function sumoQuatToEuler(q)
	local x, y, z, w = q.x, q.y, q.z, q.w
	local r10 = 2 * (x * y + w * z)
	local r00 = 1 - 2 * (y * y + z * z)
	local r20 = 2 * (x * z - w * y)
	local r11 = 1 - 2 * (x * x + z * z)
	local r12 = 2 * (y * z - w * x)
	return math.atan2(-r12, r11), math.atan2(-r20, r00), math.asin(math.max(-1, math.min(1, r10)))
end

local function sumoSpawnQuat(point) -- the rotation teleportToSumoArena gives a car on this spawn
	return quatFromEuler(math.rad(point.rx or 0), math.rad(point.ry or 0), math.rad(point.rz or 0))
end

local function sumoMarkerQuat(obj)
	local r = obj:getRotation()
	if sumoMarkerRotationConjugated then return quat(-r.x, -r.y, -r.z, r.w) end
	return quat(r.x, r.y, r.z, r.w)
end

local function createSumoSpawnMarker(index, pos, q)
	local name = SUMO_SPAWN_MARKER_PREFIX .. index
	local old = scenetree.findObject(name)
	if old then old:delete() end
	local marker = createObject("BeamNGWaypoint")
	marker:setPosition(vec3(pos.x, pos.y, pos.z))
	local tq = q:toTorqueQuat() -- the rotation field takes an axis and an angle in degrees
	marker:setField('rotation', 0, tq.x .. " " .. tq.y .. " " .. tq.z .. " " .. tq.w)
	marker.scale = vec3(1, 1, 1)
	marker:registerObject(name)
	scenetree.MissionGroup:addObject(marker)
	if sumoMarkerRotationConjugated == nil then
		local r = marker:getRotation()
		local dot = q.x * r.x + q.y * r.y + q.z * r.z + q.w * r.w
		local conjugateDot = -q.x * r.x - q.y * r.y - q.z * r.z + q.w * r.w
		if math.abs(dot) > 0.999 then
			sumoMarkerRotationConjugated = false
		elseif math.abs(conjugateDot) > 0.999 then
			sumoMarkerRotationConjugated = true
		else
			log('W', logTag, 'Spawn marker rotation does not match the spawn, set ' .. dump(q) .. ' got ' .. dump(r))
		end
	end
end

local function readSumoSpawnMarker(obj) -- back to the format of arenas.json, rx, ry and rz are what teleportToSumoArena expects
	local pos = obj:getPosition()
	local rx, ry, rz = sumoQuatToEuler(sumoMarkerQuat(obj))
	return {x = pos.x, y = pos.y, z = pos.z, rx = math.deg(rx), ry = math.deg(ry), rz = math.deg(rz)}
end

local function clearSumoEditorMarkers()
	for _, marker in ipairs(findSumoEditorObjects("spawn")) do marker.obj:delete() end
	for _, name in pairs(scenetree.getAllObjects()) do
		if name:find("^goal%d*TSStatic") or name:find("^goal%d*$") then
			local obj = scenetree.findObject(name)
			if obj then obj:delete() end
		end
	end
	goalPrefabActive = false
	goalVecX, goalVecY, goalVecZ = nil, nil, nil
	triggersThatPlayerIsIn = 0
	editGoalRotations = {}
	editArenaName = nil
end

local function selectedOrNearestSumoEditorObject(kind) -- the marker selected in the World Editor, otherwise the one closest to the camera
	local markers = findSumoEditorObjects(kind)
	if editor and editor.selection and editor.selection.object then
		for _, id in ipairs(editor.selection.object) do
			for _, marker in ipairs(markers) do
				if marker.obj:getId() == id then return marker end
			end
		end
	end
	local from = core_camera.getPosition()
	local best, bestDistance
	for _, marker in ipairs(markers) do
		local d = distance(marker.obj:getPosition(), from)
		if not bestDistance or d < bestDistance then best, bestDistance = marker, d end
	end
	return best
end

local spawnMarkerNames = {}
local spawnMarkerRefresh = 0
function drawSumoAdminMarkers(dt) -- spawn waypoints are only visible in the World Editor, so draw them while editing
	spawnMarkerRefresh = spawnMarkerRefresh - (dt or 0)
	if spawnMarkerRefresh <= 0 then
		spawnMarkerRefresh = 1
		spawnMarkerNames = {}
		for _, marker in ipairs(findSumoEditorObjects("spawn")) do table.insert(spawnMarkerNames, marker.name) end
	end
	for i, name in ipairs(spawnMarkerNames) do
		local obj = scenetree.findObject(name)
		if obj then
			local p = obj:getPosition()
			local base = vec3(p.x, p.y, p.z + 0.5)
			local dir = sumoMarkerQuat(obj) * vec3(0, 1, 0)
			debugDrawer:drawSphere(base, 0.4, ColorF(0.2, 0.6, 1, 0.8))
			debugDrawer:drawLine(base, base + dir * 3, ColorF(1, 0.6, 0, 1))
			debugDrawer:drawSphere(base + dir * 3, 0.15, ColorF(1, 0.6, 0, 1))
			debugDrawer:drawTextAdvanced(vec3(p.x, p.y, p.z + 1.4), "Spawn " .. i, ColorF(1, 1, 1, 1), true, false, ColorI(0, 0, 0, 180))
		end
	end
end

-- Vehicle classes: the car you drive is captured as a .pc config (parts and paint, like BeamNG's own "save config") and sent to the server
-- getVehicleData returns the loader's bundle: the model is in its config (or vdata), not at the top
local function sumoVehicleModel(vehData)
	if not vehData then return nil end
	local model = vehData.model or (vehData.config and vehData.config.model) or (vehData.vdata and vehData.vdata.model)
	if not model and type(vehData.vehicleDirectory) == "string" then
		model = vehData.vehicleDirectory:match("vehicles/([^/]+)")
	end
	return model or vehData.mainPartName
end

local function captureSumoVehicleConfig()
	local vehID = be:getPlayerVehicleID(0)
	local veh = be:getObjectByID(vehID)
	local vehData = extensions.core_vehicle_manager and extensions.core_vehicle_manager.getVehicleData(vehID)
	if not veh or not vehData or not vehData.config then return nil end
	local pc = deepcopy(vehData.config)
	pc.partConfigFilename = nil
	pc.format = 2
	pc.model = sumoVehicleModel(vehData)
	if not pc.model then return nil end
	if pc.partsTree then
		pc.parts = extensions.core_vehicle_partmgmt.partsTreeToPartsMap(pc.partsTree)
		pc.partsTree = nil
	end
	local paints = {}
	local colors = veh:getColorFTable()
	for i = 1, tableSize(colors) do
		local paint = createVehiclePaint({x = colors[i].r, y = colors[i].g, z = colors[i].b, w = colors[i].a}, stringToTable(veh:getField('metallicPaintData', i - 1)))
		validateVehiclePaint(paint)
		table.insert(paints, paint)
	end
	if #paints > 0 then
		pc.paints = paints
		pc.colors = nil
	end
	pc.licenseName = "SUMO"
	return pc
end

local function sumoAdminCurrentCar() -- model and configuration name of your car, for the menu
	local vehData = extensions.core_vehicle_manager and extensions.core_vehicle_manager.getVehicleData(be:getPlayerVehicleID(0))
	if not vehData then return "", "" end
	local model = sumoVehicleModel(vehData) or ""
	local configuration = vehData.config and vehData.config.Configuration
	if not configuration and vehData.config and type(vehData.config.partConfigFilename) == "string" then
		configuration = vehData.config.partConfigFilename:match("([^/]+)%.pc$")
	end
	return model, configuration or model
end

-- The class car you drive (from "Try" or a round), so the menu can offer to overwrite it with your changes
local drivingClassCar = nil -- {path = ..., model = ...}

function sumoAdminRememberClassCar(path)
	if type(path) ~= "string" or path == "" then
		drivingClassCar = nil
		return
	end
	drivingClassCar = {path = path, model = path:match("^vehicles/([^/]+)/")}
end

local function sumoAdminDrivingClassCar() -- path of the class car you are driving, or ""
	if not drivingClassCar then return "" end
	local vehID = be:getPlayerVehicleID(0)
	local vehData = extensions.core_vehicle_manager and extensions.core_vehicle_manager.getVehicleData(vehID)
	if not vehData or sumoVehicleModel(vehData) ~= drivingClassCar.model then return "" end -- another car, but keep it in case you go back
	local configFile = vehData.config and vehData.config.partConfigFilename
	if type(configFile) == "string" and configFile ~= "" and not configFile:find(drivingClassCar.path, 1, true) then
		return "" -- the same model, but a config picked in the vehicle selector
	end
	return drivingClassCar.path
end

local function sumoAdminOverwriteCar(path)
	if not isSumoAdmin or not TriggerServerEvent then return end
	if path ~= sumoAdminDrivingClassCar() then
		sumoToast("error", "You are not driving " .. tostring(path) .. " anymore.")
		return
	end
	local config = captureSumoVehicleConfig()
	if not config then
		sumoToast("error", "Spawn the car you want to save first.")
		return
	end
	TriggerServerEvent("sumoSaveClassCar", jsonEncode({overwrite = path, config = config}))
end

local function sumoAdminClassAction(action, className, value)
	if not isSumoAdmin or not TriggerServerEvent then return end
	TriggerServerEvent("sumoClassAction", jsonEncode({action = action, class = className, value = value}))
end

local function sumoAdminAddMyCar(className, name)
	if not isSumoAdmin or not TriggerServerEvent then return end
	local config = captureSumoVehicleConfig()
	if not config then
		sumoToast("error", "Spawn the car you want to add first.")
		return
	end
	TriggerServerEvent("sumoSaveClassCar", jsonEncode({class = className, name = name, config = config}))
end

local function sumoPreviewClassCar(data) -- try a car of a class
	if gamestate.gameRunning then
		sumoToast("warning", "Wait until the round is over to try cars.")
		return
	end
	data = jsonDecode(data) or {}
	if type(data.config) ~= "string" then return end
	spawnVehicleConfig(data.config)
	sumoAdminRememberClassCar(data.path)
end

local obstaclesUnpackedInto = nil -- set when we unpacked the shown obstacles, so they are removed together with the arena
local unpackObstaclesFor = nil -- arena whose obstacles get unpacked as soon as the server sends them
local function sendSumoAdminLocalState() -- what only this client knows: arena data, the edited obstacles, new goals and spawns
	local arenas = {}
	for name, data in pairs(mapData.arenaData or {}) do
		table.insert(arenas, {name = name, title = SumoArenaNames and SumoArenaNames.get(name, data) or name, ownTitle = type(data.name) == "string" and data.name or "", goals = data.goals and #data.goals or 0, spawns = data.spawnLocations and #data.spawnLocations or 0, safezoneTime = tonumber(data.safezoneTime) or 30,
			environment = data.environment, defaultTheme = SumoEnvironment and SumoEnvironment.ARENA_THEMES[name] or "day", motion = data.motion or "always"})
	end
	table.sort(arenas, function(a, b) return a.name:lower() < b.name:lower() end)
	local myCarModel, myCarConfig = sumoAdminCurrentCar()
	local worldEditorOpen = false
	if editor and editor.isEditorActive then worldEditorOpen = editor.isEditorActive() == true end
	guihooks.trigger('sumoAdminLocalState', {
		admin = isSumoAdmin,
		arenas = arenas,
		currentArena = currentArena or "",
		obstaclesArena = obstaclesArena or "",
		obstaclesUnpacked = obstaclesArena ~= nil and (obstaclesUnpackedInto ~= nil or scenetree.findObject(sumoObstaclesPrefabName(obstaclesArena) .. "_unpacked") ~= nil),
		obstaclesUnpackedInto = obstaclesUnpackedInto or "",
		newObstacleGroup = scenetree.findObject("SumoObstacles") ~= nil,
		editArena = editArenaName or "",
		sceneGoals = #findSumoEditorObjects("goal"),
		sceneSpawns = #findSumoEditorObjects("spawn"),
		worldEditorOpen = worldEditorOpen,
		myCarModel = myCarModel,
		myCarConfig = myCarConfig,
		myClassCar = sumoAdminDrivingClassCar(),
		environmentThemes = SumoEnvironment and SumoEnvironment.THEMES or {},
	})
end

-- Obstacles are edited inside a SumoObstacles group: the shown arena's prefab is unpacked into it (like the World Editor's unpack),
-- automatically after "Show for editing", which is the group onSumoSaveObstacles saves.
local SUMO_OBSTACLES_GROUP = "SumoObstacles"

local function sumoAdminUnpackObstacles()
	if not obstaclesArena then
		sumoToast("error", "Show an arena first, then its obstacles can be unpacked.")
		return
	end
	if obstaclesUnpackedInto or scenetree.findObject(sumoObstaclesPrefabName(obstaclesArena) .. "_unpacked") then
		sumoToast("info", "The obstacles of " .. obstaclesArena .. " are already unpacked.")
		return
	end
	local prefab = scenetree.findObject(sumoObstaclesPrefabName(obstaclesArena))
	if not prefab then
		sumoToast("error", "The obstacles of " .. obstaclesArena .. " are not shown.")
		return
	end
	local existing = scenetree.findObject(SUMO_OBSTACLES_GROUP)
	if existing then
		existing = Sim.upcast(existing)
		if existing:size() > 0 then
			sumoToast("error", "There already is a " .. SUMO_OBSTACLES_GROUP .. " group with objects in it, save or delete it first.")
			return
		end
		existing:delete()
	end
	local group = prefab:explode(true)
	if not group then
		sumoToast("error", "Could not unpack the obstacles of " .. obstaclesArena .. ".")
		return
	end
	group:setName(SUMO_OBSTACLES_GROUP)
	prefab:deleteObject()
	obstaclesUnpackedInto = SUMO_OBSTACLES_GROUP
	be:reloadStaticCollision(true)
	sumoToast("success", "Unpacked the obstacles of " .. obstaclesArena .. " into " .. SUMO_OBSTACLES_GROUP .. ", edit them in the World Editor.")
	sendSumoAdminLocalState()
end

function sumoAdminOnObstaclesSpawned(arena) -- called by spawnSumoObstacles
	if unpackObstaclesFor and unpackObstaclesFor == arena then
		unpackObstaclesFor = nil
		sumoAdminUnpackObstacles()
	end
end

function sumoAdminOnObstaclesRemoved() -- called by removeSumoObstacles, the unpacked group goes with the prefab it came from
	if not obstaclesUnpackedInto then return end
	local group = scenetree.findObject(obstaclesUnpackedInto)
	if group then group:delete() end
	obstaclesUnpackedInto = nil
end

local function getSumoAdminState(includeServer)
	if not sumoAdminMenuOpen then -- a menu left in the UI from before the scripts were reloaded
		M.showSumoOverlay("sumoadmin", false)
		return
	end
	sendSumoAdminLocalState()
	if includeServer and isSumoAdmin and TriggerServerEvent then TriggerServerEvent("requestSumoAdminState", "nil") end
end

local function setSumoAdminState(data) -- what the server knows: current arena, game running, game settings
	guihooks.trigger('sumoAdminServerState', jsonDecode(data) or {})
end

local function getSumoAdminScores()
	if isSumoAdmin and TriggerServerEvent then TriggerServerEvent("requestSumoAdminScores", "nil") end
end

local function setSumoAdminScores(data) -- the total scores of everyone who ever played, also players who are offline
	guihooks.trigger('sumoAdminScores', jsonDecode(data) or {})
end

local function sumoAdminSaveSettings(json) -- saves the Settings tab to the server's settings.json
	if not isSumoAdmin or type(json) ~= "string" or json == "" then return end
	if TriggerServerEvent then TriggerServerEvent("sumoSaveSettings", json) end
end

local function sumoAdminCommand(command) -- runs "/sumo <command>" on the server
	if not isSumoAdmin or type(command) ~= "string" or command == "" then return end
	if command == "start" or command:find("^start ") then clearSumoEditorMarkers() end -- the round spawns its own goals
	if TriggerServerEvent then TriggerServerEvent("sumoAdminCommand", command) end
end

-- The ctrl+s menu and the admin menu are overlays on top of whatever app layout is showing. They never change the layout, so
-- they can open and close at any time without losing the arena vote, the vehicle selection or the apps of a round.
-- They only exist in the UI while they are open: the game's app service mounts their UI app in an element that we add
-- to the layer of the UI apps, so they are above the apps, below the game's menus and hidden whenever the apps are.
function M.showSumoOverlay(name, open) -- name: "sumomenu" or "sumoadmin", the directive of the UI app
	be:queueJS([[(function(name, open, width) {
		var w = window, overlays = w.sumoOverlays = w.sumoOverlays || {};
		if (!open) { if (overlays[name]) overlays[name].close(); return; }
		if (overlays[name]) return;
		var id = "sumo-overlay-" + name + "-" + Date.now(), root = null, timer = null, closed = false;
		function unmount() { if (w.UIAppsServiceShim) w.UIAppsServiceShim.unmountDirective(id); }
		function mount() {
			var layer = document.querySelector(".app-uiapps-overlay-wrapper");
			if (!layer || !w.UIAppsServiceShim) { timer = setTimeout(mount, 200); return; } // the UI is still loading
			root = document.createElement("div");
			root.className = "sumo-overlay";
			root.style.width = width;
			root.innerHTML = "<style>"
				+ ".sumo-overlay { display:none; position:absolute; box-sizing:border-box; user-select:none;"
				+ " top:calc(var(--safezone, 0px) + 3.75rem); right:calc(var(--safezone, 0px) + 1.25rem); height:40rem; }"
				+ ".ui-apps-overlay ~ .sumo-overlay { display:block; }" // the game removes .ui-apps-overlay to hide the apps
				+ "</style><div style='width:100%; height:100%'></div>";
			root.lastChild.id = id;
			layer.appendChild(root);
			Promise.resolve(w.UIAppsServiceShim.mountDirective(id, {
				appName: name, directive: name, domElement: "<" + name + "></" + name + ">",
				jsSource: "/ui/modules/apps/" + { sumomenu: "SumoMenu", sumoadmin: "SumoAdmin" }[name] + "/app.js"
			})).then(function() { if (closed) unmount(); }); // closed while the app was loading
		}
		overlays[name] = { close: function() {
			closed = true;
			clearTimeout(timer);
			unmount();
			if (root) root.remove();
			delete overlays[name];
		} };
		mount();
	})("]] .. name .. '", ' .. tostring(open) .. ', "' .. (name == "sumoadmin" and "28.75rem" or "25rem") .. '")')
end

function M.onUiReady() -- the UI was reloaded, which removed the overlays
	if sumoAdminMenuOpen then M.showSumoOverlay("sumoadmin", true) end
	if sumoMenuOpen then M.showSumoOverlay("sumomenu", true) end
end

local function openSumoAdminMenu(open)
	open = open == true and isSumoAdmin -- nobody else gets the menu, the server checks every command as well
	if open == sumoAdminMenuOpen then return end
	if open and sumoMenuOpen then M.onToggleSumoMenu() end -- the ctrl+s menu is in the same corner
	sumoAdminMenuOpen = open
	M.showSumoOverlay("sumoadmin", open)
	if open then getSumoAdminState(true) end
end

local function onToggleSumoAdminMenu()
	if not isSumoAdmin then
		sumoToast("warning", "Only admins can open the admin menu, type \"/sumo admin <password>\" in chat to become one.")
		return
	end
	openSumoAdminMenu(not sumoAdminMenuOpen)
end

local function setSumoAdmin(data)
	data = jsonDecode(data) or {}
	isSumoAdmin = data.admin == true
	if data.editor then -- undo blockEditor, admins need the World Editor to edit arenas
		pcall(extensions.core_input_actionFilter.addAction, 0, 'sumoEditor', false)
	elseif data.editor == false then -- blockEditor was turned on while playing
		blockEditor()
	end
	if data.console == true then -- blockConsole was turned off while playing (the UI console stays off until lua reloads)
		pcall(extensions.core_input_actionFilter.addAction, 0, 'sumoConsole', false)
	end
	if not isSumoAdmin then
		openSumoAdminMenu(false)
	elseif data.open then
		openSumoAdminMenu(true)
	end
	sendSumoAdminLocalState()
end

local function showSumoEditorPoints(name) -- goals and spawns of an arena as markers you can move
	clearSumoEditorMarkers()
	editArenaName = name
	currentArena = name
	local data = mapData.arenaData and mapData.arenaData[name]
	if data then
		for i = 1, #(data.goals or {}) do spawnSumoGoal("art/goal" .. i .. ".prefab.json") end
		for i, point in ipairs(data.spawnLocations or {}) do createSumoSpawnMarker(i, point, sumoSpawnQuat(point)) end
	end
	sendSumoAdminLocalState()
end

local function sumoAdminEditArena(name) -- select the arena, show its obstacles and its goals and spawns as markers
	if not (mapData.arenaData and mapData.arenaData[name]) then
		sumoToast("error", "Arena " .. tostring(name) .. " has no goals or spawns yet.")
		return
	end
	unpackObstaclesFor = name
	sumoAdminCommand("show arena " .. name) -- only the obstacles, the goals and spawns are spawned here as markers
	showSumoEditorPoints(name)
end

local function sumoAdminHideMarkers()
	clearSumoEditorMarkers()
	sendSumoAdminLocalState()
end

local function sumoAdminOpenWorldEditor()
	if not (editor and editor.setEditorActive) then
		sumoToast("error", "The World Editor is not available.")
		return
	end
	openSumoAdminMenu(false)
	editor.setEditorActive(true)
end

local function sumoAdminCreateObstacleGroup() -- the group onSumoSaveObstacles saves when no arena is unpacked, for brand new arenas
	if scenetree.findObject("SumoObstacles") then
		sumoToast("info", "The SumoObstacles group already exists, put the new arena's obstacles in it.")
		return
	end
	local group = createObject("SimGroup")
	group:registerObject("SumoObstacles")
	scenetree.MissionGroup:addObject(group)
	sumoToast("success", "Created the SumoObstacles group, put the new arena's obstacles in it with the World Editor.")
	sendSumoAdminLocalState()
end

local function sumoAdminAddPoint(kind) -- a goal or spawn at the position of your car
	local veh = be:getObjectByID(be:getPlayerVehicleID(0))
	if not veh then
		sumoToast("error", "Spawn a car first, the " .. kind .. " is placed where your car is.")
		return
	end
	local pos = veh:getPosition()
	if kind == "goal" then
		local number = 0
		for _, marker in ipairs(findSumoEditorObjects("goal")) do
			number = math.max(number, tonumber(marker.name:match("^goal(%d+)")) or 0)
		end
		number = number + 1
		local euler = veh:getRotation():toEuler() -- same as onSumoCreateGoal
		spawnSumoGoal("art/goal" .. number .. ".prefab.json", pos)
		editGoalRotations["goal" .. number .. "TSStatic"] = {rx = euler.x, ry = euler.y, rz = euler.z}
	elseif kind == "spawn" then
		local number = 0
		for _, marker in ipairs(findSumoEditorObjects("spawn")) do
			number = math.max(number, tonumber(marker.name:match("(%d+)$")) or 0)
		end
		-- like Transporter: the car's direction, not veh:getRotation(), is what safeTeleport needs
		local q = quatFromDir(vec3(veh:getDirectionVector()):normalized(), vec3(veh:getDirectionVectorUp()):normalized())
		createSumoSpawnMarker(number + 1, pos, q)
	end
	sendSumoAdminLocalState()
end

local function sumoAdminRemovePoint(kind) -- the selected or nearest goal or spawn
	local marker = selectedOrNearestSumoEditorObject(kind)
	if not marker then return end
	if kind == "goal" then
		local prefab = scenetree.findObject(marker.name:match("^(goal%d+)"))
		if prefab then prefab:delete() end
		editGoalRotations[marker.name] = nil
	end
	marker.obj:delete()
	sendSumoAdminLocalState()
end

local function sumoAdminTestSpawn() -- teleport to the selected or nearest spawn exactly like a round would
	local marker = selectedOrNearestSumoEditorObject("spawn")
	local veh = be:getObjectByID(be:getPlayerVehicleID(0))
	if not marker or not veh then
		sumoToast("error", "You need a car and a spawn marker to test a spawn.")
		return
	end
	local point = readSumoSpawnMarker(marker.obj)
	spawn.safeTeleport(veh, vec3(point.x, point.y, point.z), sumoSpawnQuat(point))
end

local function sumoAdminSavePoints(name) -- saves the goal and spawn markers in the scene as the arena's goals and spawns
	local goals, spawns = {}, {}
	local original = mapData.arenaData and mapData.arenaData[editArenaName or currentArena]
	for _, marker in ipairs(findSumoEditorObjects("goal")) do
		local pos = marker.obj:getPosition()
		local duplicate = false
		for _, goal in ipairs(goals) do
			if distance(goal, pos) < 0.01 then duplicate = true end
		end
		if not duplicate then
			local number = tonumber(marker.name:match("^goal(%d+)"))
			local rot = editGoalRotations[marker.name] or (original and original.goals and number and original.goals[number]) or {}
			table.insert(goals, {x = pos.x, y = pos.y, z = pos.z, rx = rot.rx or 0, ry = rot.ry or 0, rz = rot.rz or 0})
		end
	end
	for _, marker in ipairs(findSumoEditorObjects("spawn")) do
		table.insert(spawns, readSumoSpawnMarker(marker.obj))
	end
	if #goals == 0 or #spawns == 0 then
		sumoToast("error", "An arena needs at least one goal and one spawn, nothing saved.")
		return
	end
	newArena.goals = goals
	newArena.spawnLocations = spawns
	editArenaName = name
	sumoAdminCommand("save as " .. name)
end

local function sumoAdminRefreshPoints() -- respawn the markers from the arena data, after saving
	if editArenaName then showSumoEditorPoints(editArenaName) end
end

local joinPromptOpen = false -- the menu shows the "Want to play?" card
local joinPromptShown = false -- only ask once per visit to the server

-- Everything the ctrl+s menu (SumoMenu app) shows: the round, your own status, who you can spectate and your settings.
local function setSumoMenuSettings()
	local me = MPConfig.getNickname()
	local running = gamestate.gameRunning == true or safezoneTimer.watching == true and gamestate.players ~= nil
	local player = running and gamestate.players and gamestate.players[me] or nil
	local status = "idle" -- not in a round
	if player then
		status = (player.dead == true or isPlayerDead) and "eliminated" or "playing"
	elseif running then
		status = "spectator"
	end
	local total = 0
	local alive = {}
	if running then
		updateAlivePlayers()
		alive = alivePlayers
		for _ in pairs(gamestate.players or {}) do total = total + 1 end
	end
	local time = gamestate.time and gamestate.time - 1 or nil
	local timeLeft, countdown
	if running and time then
		if time < 0 then
			countdown = -time
		elseif gamestate.roundLength and not gamestate.gameEnding then
			timeLeft = math.max(0, gamestate.roundLength - time)
		end
	end
	guihooks.trigger('sumoMenuState', {
		me = me,
		admin = isSumoAdmin,
		joinNextRound = joinNextRound,
		pickToJoin = sumoPickToJoin,
		autoSpectate = autoSpectate,
		gameRunning = running,
		gameEnding = gamestate.gameEnding == true,
		stage = sumoStage.name or "idle",
		arena = currentArena or "",
		arenaName = SumoArenaNames and currentArena and currentArena ~= "" and SumoArenaNames.get(currentArena, (mapData.arenaData or {})[currentArena]) or currentArena or "",
		status = status,
		target = spectatingPlayer or "",
		alive = alive,
		aliveCount = #alive + ((status == "playing") and 1 or 0),
		total = total,
		timeLeft = timeLeft,
		countdown = countdown,
		roundLength = gamestate.roundLength,
		safezoneLength = running and gamestate.safezoneLength or tonumber(((mapData.arenaData or {})[currentArena] or {}).safezoneTime) or 30,
		teams = gamestate.teams == true,
		joinPrompt = joinPromptOpen
	})
end

local function onToggleSumoMenu()
	print("onToggleSumoMenu called")
	sumoMenuOpen = not sumoMenuOpen
	if sumoMenuOpen then openSumoAdminMenu(false) end -- it is in the same corner
	if not sumoMenuOpen then joinPromptOpen = false end
	M.showSumoOverlay("sumomenu", sumoMenuOpen)
	if sumoMenuOpen then setSumoMenuSettings() end
end

local function closeSumoMenu() -- the close button of the menu
	if sumoMenuOpen then
		onToggleSumoMenu()
	else -- a menu left in the UI from before the scripts were reloaded
		M.showSumoOverlay("sumomenu", false)
	end
end

local function sumoMenuOpenAdmin() -- the "Admin menu" button of the menu, only shown to admins
	if not isSumoAdmin then return end
	openSumoAdminMenu(true)
end

local function setAutoSpectate(state)
	print("setAutoSpectate called")
	autoSpectate = state
	setSumoMenuSettings()
end

local function setJoinNextRound(state)
	print("setJoinNextRound called")
	joinNextRound = state
	if TriggerServerEvent then TriggerServerEvent("setSumoJoinNextRound", tostring(state)) end
	pushSumoStageUi()
end

local function getSumoMenuState()
	setSumoMenuSettings()
end

-- New players are asked once whether they want to join the next round, in the ctrl+s menu.
-- Skipped when they already signed up, are already in the round or have another Sumo menu open.
-- Not needed when the vehicle selection asks everyone before each round, or for who joins halfway a round without a car: they
-- spectate right away, and the spectator bar has the same switch.
showSumoJoinPrompt = function()
	if joinPromptShown then return end
	joinPromptShown = true
	if sumoPickToJoin or safezoneTimer.watching and next(MPVehicleGE.getOwnMap()) == nil then return end
	local me = MPConfig.getNickname()
	if joinNextRound or sumoAdminMenuOpen then return end
	if gamestate.gameRunning and gamestate.players and gamestate.players[me] then return end
	joinPromptOpen = true
	if sumoMenuOpen then
		setSumoMenuSettings()
	else
		onToggleSumoMenu()
	end
end

-- The circle is part of the sumo app layout. Wait for the welcome screen and any Sumo menu to close first.
function safezoneTimer.showWatchLayout()
	if safezoneTimer.layoutShown or not joinPromptShown or sumoMenuOpen or sumoAdminMenuOpen or stageLayoutActive then return end
	safezoneTimer.layoutShown = true
	core_gamestate.setGameState(nil, 'sumo', nil)
end

local function sumoAnswerJoinPrompt(join) -- the buttons of the "Want to play?" card
	joinPromptOpen = false
	if join then setJoinNextRound(true) end
	closeSumoMenu()
end

function M.getSumoPictureContext() -- what SumoPictures.lua needs to know to take pictures of the arenas and class cars
	local ownCar = false
	for _, car in pairs(MPVehicleGE.getOwnMap()) do
		if car.gameVehicleID == be:getPlayerVehicleID(0) then ownCar = true end
	end
	return {
		ownCar = ownCar, -- driving our own car, not looking at someone else's
		randomVehicles = gamestate.randomVehicles == true,
		admin = isSumoAdmin,
		roundActive = gamestate.gameRunning == true or sumoStage.name == "vehicleSelect" or sumoStage.name == "round",
		arenaData = mapData.arenaData or {},
		obstaclesArena = obstaclesArena,
		obstaclesData = M.shownObstaclesData,
		editing = obstaclesUnpackedInto ~= nil or scenetree.findObject("SumoObstacles") ~= nil
			or (obstaclesArena ~= nil and scenetree.findObject(sumoObstaclesPrefabName(obstaclesArena) .. "_unpacked") ~= nil)
	}
end

-- Stages ------------------------------------------------------------------------------------------
-- The server tells which stage the game is in, the SumoStages UI app shows the matching screen:
-- arenaVote and vehicleSelect (in their own sumostage app layout), and the spectator bar during a round
-- for players that are eliminated or not playing.
local stageReceived = false

pushSumoStageUi = function()
	local me = MPConfig.getNickname()
	local spectator = {active = false}
	if gamestate.gameRunning or safezoneTimer.watching and gamestate.players then
		local player = gamestate.players and gamestate.players[me]
		local eliminated = player ~= nil and (player.dead == true or isPlayerDead)
		if not player or eliminated then
			updateAlivePlayers()
			local total = 0
			for _ in pairs(gamestate.players or {}) do total = total + 1 end
			spectator = {
				active = true,
				inRound = player ~= nil,
				eliminated = eliminated,
				target = spectatingPlayer,
				alive = alivePlayers,
				aliveCount = #alivePlayers,
				total = total,
				joinNextRound = joinNextRound,
				pickToJoin = sumoPickToJoin,
				arena = SumoArenaNames and currentArena and currentArena ~= "" and SumoArenaNames.get(currentArena, (mapData.arenaData or {})[currentArena]) or currentArena or ""
			}
		end
	end
	guihooks.trigger('sumoStageState', {stage = sumoStage, me = me, spectator = spectator})
	if sumoMenuOpen then setSumoMenuSettings() end -- keeps the ctrl+s menu up to date
end

local function setSumoPickToJoin(data)
	sumoPickToJoin = data == "true"
	if sumoPickToJoin then joinPromptOpen = false end
	pushSumoStageUi()
end

local function applySumoStageLayout()
	local wantsStageLayout = (sumoStage.name == "arenaVote" or sumoStage.name == "vehicleSelect") and not gamestate.gameRunning
	if wantsStageLayout and not stageLayoutActive then
		stageLayoutActive = true
		career_career.closeAllMenus()
		core_gamestate.setGameState(nil, 'sumostage', nil)
	elseif not wantsStageLayout and stageLayoutActive then
		stageLayoutActive = false
		if not gamestate.gameRunning and type(ogUIState) == "table" then
			core_gamestate.setGameState(ogUIState['state'], ogUIState['appLayout'], ogUIState['menuItems'])
		end
	end
end

local function enrichSumoVehicleOptions(options) -- adds the brand, name and preview picture of the vehicle models
	if type(options) ~= "table" then return end
	for _, option in ipairs(options) do
		if type(option) == "table" and option.model and not option.modelName then
			local ok, modelData = pcall(core_vehicles.getModel, option.model)
			local model = ok and type(modelData) == "table" and modelData.model
			if type(model) == "table" then
				option.preview = model.preview
				option.brand = model.Brand
				option.modelName = model.Name
			end
		end
	end
end

local function setSumoStage(data)
	local decoded = jsonDecode(data)
	if type(decoded) ~= "table" then return end
	stageReceived = true
	sumoStage = decoded
	sumoStage.name = sumoStage.name or "idle"
	if sumoStage.name == "round" then
		isPlayerDead = false -- still true from the last round otherwise
	end
	if sumoStage.name == "vehicleSelect" then
		enrichSumoVehicleOptions(sumoStage.options)
	end
	applySumoStageLayout()
	pushSumoStageUi()
	pushSumoStatusBar()
end

local function updateSumoStage(data) -- only the changed fields (time left, votes, picks)
	local decoded = jsonDecode(data)
	if type(decoded) ~= "table" then return end
	for key, value in pairs(decoded) do
		sumoStage[key] = value
	end
	pushSumoStageUi()
end

local function requestSumoStageUi() -- called by the SumoStages app when it is (re)loaded
	pushSumoStageUi()
	if not stageReceived and TriggerServerEvent then TriggerServerEvent("requestSumoStage", "nil") end
end

-- A controller's d-pad and A/Cross in the arena vote and vehicle selection.
-- Their actions are in the SumoSelector action map (sumo_controls.json), which is only on while one of those screens is shown, so the buttons still work as usual otherwise.
-- The stick, triggers and keyboard are left alone: you can drive around while choosing.
-- It's off while a menu of the game is open, which uses the same buttons.
M.selectorShown = false
M.selectorKeysOn = false

function M.updateSelectorKeys(gameMenuOpen)
	local on = M.selectorShown and not gameMenuOpen
	if on == M.selectorKeysOn then return end
	M.selectorKeysOn = on
	if on then pushActionMapHighestPriority("SumoSelector") else popActionMap("SumoSelector") end
end

function M.setSelectorShown(shown) -- called by the SumoStages app
	M.selectorShown = shown == true
	M.updateSelectorKeys(core_input_bindings.getMenuActionMapEnabled() == true)
end

function M.onMenuActionMapEnabled(enabled) -- game hook: a menu of the game opened or closed
	M.updateSelectorKeys(enabled == true)
end

function M.onSelectorKey(key) -- up, down, left, right or select
	guihooks.trigger('sumoSelectorKey', key)
end

local function sumoChooseVehicle(index)
	if TriggerServerEvent then TriggerServerEvent("sumoChooseVehicle", tostring(index)) end
end

local function sumoVoteArena(index)
	if TriggerServerEvent then TriggerServerEvent("sumoVoteArena", tostring(index)) end
end

local ogRemoveCurrent = core_vehicles.removeCurrent
core_vehicles.removeCurrent = function() -- overwrite in-game function to not remove other players vehicles
	local isLocalVehicle = false
	for vehID, vehData in pairs(MPVehicleGE.getOwnMap()) do
		if vehID == be:getPlayerVehicleID(0) then
			isLocalVehicle = true
			break
		end
	end
	if not isLocalVehicle then return end
	ogRemoveCurrent()
end

core_vehicles.removeAll = function()
	-- In a session only your own cars. While joining, BeamMP calls this before it connects, to remove every car left
	-- from the previous session: none of those are known as yours anymore, so then all of them have to go.
	if MPGameNetwork and MPGameNetwork.launcherConnected() then
		for vehID, serverVeh in pairs(MPVehicleGE.getOwnMap()) do
			local veh = be:getObjectByID(vehID)
			if veh then
				commands.setFreeCamera() -- reuse current vehicle camera position for free camera, before removing vehicles
				veh:delete()
			end
		end
		return
  end
  local vehicle = getPlayerVehicle(0)
  if vehicle then
    commands.setFreeCamera() -- reuse current vehicle camera position for free camera, before removing vehicles
  end
  for i = be:getObjectCount()-1, 0, -1 do
    be:getObject(i):delete()
  end
end

core_vehicles.removeAllExceptCurrent = function()
	local vid = be:getPlayerVehicleID(0)
	if MPGameNetwork then
		for vehID, serverVeh in pairs(MPVehicleGE.getOwnMap()) do
			if vehID ~= vid then
				local veh = be:getObjectByID(vehID)
				if veh then
					commands.setFreeCamera() -- reuse current vehicle camera position for free camera, before removing vehicles
					veh:delete()
				end
			end
		end
		return
	end
  for i = be:getObjectCount()-1, 0, -1 do
    local veh = be:getObject(i)
    if veh:getId() ~= vid then
      veh:delete()
    end
  end
end

extensions.load("core_quickAccess") -- ensure this is loaded as it is normally only loaded when switching to a mode (like freeroam)
core_quickAccess.toggle = function(level) -- overwrite in-game function to disable radial menu while sumo round is in progress 
  if core_quickAccess.isEnabled() then
    core_quickAccess.setEnabled(false)
  elseif gamestate and gamestate.gameRunning then
			return 
  else
    core_quickAccess.setEnabled(true, level)
  end
end

local ogTogglePause = simTimeAuthority.togglePause
simTimeAuthority.togglePause = function()
	if gamestate and gamestate.gameRunning then return end
	ogTogglePause()
end

if MPGameNetwork then AddEventHandler("resetSumoCarColors", resetSumoCarColors) end
if MPGameNetwork then AddEventHandler("spawnSumoGoal", spawnSumoGoal) end
if MPGameNetwork then AddEventHandler("onSumoCreateGoal", onSumoCreateGoal) end
if MPGameNetwork then AddEventHandler("spawnSumoObstacles", spawnSumoObstacles) end
if MPGameNetwork then AddEventHandler("updateSumoObstacles", updateSumoObstacles) end
if MPGameNetwork then AddEventHandler("onSumoSaveObstacles", onSumoSaveObstacles) end
if MPGameNetwork then AddEventHandler("removeSumoPrefabs", removeSumoPrefabs) end
if MPGameNetwork then AddEventHandler("clearSumoLeftovers", clearSumoLeftovers) end
if MPGameNetwork then AddEventHandler("setSumoCurrentArena", setSumoCurrentArena) end
if MPGameNetwork then AddEventHandler("requestSumoLevelName", requestSumoLevelName) end 
if MPGameNetwork then AddEventHandler("requestSumoLevels", requestSumoLevels) end
if MPGameNetwork then AddEventHandler("receiveSumoGameState", receiveSumoGameState) end
if MPGameNetwork then AddEventHandler("requestSumoGameState", requestSumoGameState) end
if MPGameNetwork then AddEventHandler("updateSumoGameState", updateSumoGameState) end
if MPGameNetwork then AddEventHandler("watchSumoRound", watchSumoRound) end
if MPGameNetwork then AddEventHandler("allowSumoResets", allowSumoResets) end
if MPGameNetwork then AddEventHandler("disallowSumoResets", disallowSumoResets) end
if MPGameNetwork then AddEventHandler("explodeSumoCar", explodeSumoCar) end
if MPGameNetwork then AddEventHandler("onSumoGameEnd", onSumoGameEnd) end
if MPGameNetwork then AddEventHandler("teleportToSumoArena", teleportToSumoArena) end
if MPGameNetwork then AddEventHandler("onSumoTrigger", onSumoTrigger) end
if MPGameNetwork then AddEventHandler("onReverseGravityTrigger", onReverseGravityTrigger) end
if MPGameNetwork then AddEventHandler("onSumoAirSpeedKmh", onSumoAirSpeedKmh) end
if MPGameNetwork then AddEventHandler("setSumoArenasData", setSumoArenasData) end
if MPGameNetwork then AddEventHandler("onSumoSaveArena", onSumoSaveArena) end
if MPGameNetwork then AddEventHandler("onSumoCreateSpawn", onSumoCreateSpawn) end
if MPGameNetwork then AddEventHandler("spawnSumoRandomVehicle", spawnSumoRandomVehicle) end
if MPGameNetwork then AddEventHandler("onVehicleResetted", onVehicleResetted) end
if MPGameNetwork then AddEventHandler("onSumoShowScoreboard", onSumoShowScoreboard) end
if MPGameNetwork then AddEventHandler("setSumoUnlimitedBoost",setSumoUnlimitedBoost) end
if MPGameNetwork then AddEventHandler("onSumoRemoveSpawns", onSumoRemoveSpawns) end
if MPGameNetwork then AddEventHandler("blockConsole", blockConsole) end
if MPGameNetwork then AddEventHandler("blockEditor", blockEditor) end
if MPGameNetwork then AddEventHandler("setSumoAdmin", setSumoAdmin) end
if MPGameNetwork then AddEventHandler("setSumoAdminState", setSumoAdminState) end
if MPGameNetwork then AddEventHandler("setSumoAdminScores", setSumoAdminScores) end
if MPGameNetwork then AddEventHandler("sumoPreviewClassCar", sumoPreviewClassCar) end
if MPGameNetwork then AddEventHandler("spawnConfigOnEverySpawn",spawnConfigOnEverySpawn) end
if MPGameNetwork then AddEventHandler("spawnVehicleConfig",spawnVehicleConfig) end
if MPGameNetwork then AddEventHandler("setSumoStatus",setSumoStatus) end
if MPGameNetwork then AddEventHandler("sumoNews",sumoNews) end
if MPGameNetwork then AddEventHandler("sumoNotify",sumoNotify) end
if MPGameNetwork then AddEventHandler("setSumoStage",setSumoStage) end
if MPGameNetwork then AddEventHandler("updateSumoStage",updateSumoStage) end
if MPGameNetwork then AddEventHandler("setSumoPickToJoin",setSumoPickToJoin) end
if MPGameNetwork then AddEventHandler("setSumoCrowns",setSumoCrowns) end
if MPGameNetwork then AddEventHandler("setSafezoneArrow",setSafezoneArrow) end

M.requestSumoGameState = requestSumoGameState
M.receiveSumoGameState = receiveSumoGameState
M.updateSumoGameState = updateSumoGameState
M.watchSumoRound = watchSumoRound
M.requestSumoLevelName = requestSumoLevelName
M.requestSumoLevels = requestSumoLevels
M.onPreRender = onPreRender
M.resetSumoCarColors = resetSumoCarColors
M.spawnFlag = spawnFlag
M.spawnSumoGoal = spawnSumoGoal
M.onSumoCreateGoal = onSumoCreateGoal
M.spawnSumoObstacles = spawnSumoObstacles
M.removeSumoObstacles = removeSumoObstacles
M.updateSumoObstacles = updateSumoObstacles
M.onSumoSaveObstacles = onSumoSaveObstacles
M.removeSumoPrefabs = removeSumoPrefabs
M.clearSumoLeftovers = clearSumoLeftovers
M.setSumoCurrentArena = setSumoCurrentArena
M.onExtensionUnloaded = onExtensionUnloaded
M.onVehicleSpawned = onSumoCarSpawned
function M.onVehicleDestroyed(vehID)
	gravityZones.cars[vehID], gravityZones.guides[vehID] = nil, nil
	gravityZones.leaveReverse(vehID, true)
	forgetSumoCrownBox(vehID)
end
M.onResetGameplay = onResetGameplay
M.allowSumoResets = allowSumoResets
M.disallowSumoResets = disallowSumoResets
M.onVehicleResetted = onVehicleResetted
M.explodeSumoCar = explodeSumoCar
M.onSumoTrigger = onSumoTrigger
M.onSumoGameEnd = onSumoGameEnd
M.teleportToSumoArena = teleportToSumoArena
M.onSumoAirSpeedKmh = onSumoAirSpeedKmh
M.setSumoArenasData = setSumoArenasData
M.onSumoSaveArena = onSumoSaveArena
M.onSumoCreateSpawn = onSumoCreateSpawn
M.onReverseGravityTrigger = onReverseGravityTrigger
M.onSumoGravityTrigger = onSumoGravityTrigger
M.spawnSumoRandomVehicle = spawnSumoRandomVehicle
M.onSumoShowScoreboard = onSumoShowScoreboard
M.setSumoUnlimitedBoost = setSumoUnlimitedBoost
M.onSumoRemoveSpawns = onSumoRemoveSpawns
M.blockConsole = blockConsole
M.blockEditor = blockEditor
M.onExtensionLoaded = onExtensionLoaded
M.sumoSpectateAlivePlayer = sumoSpectateAlivePlayer
M.sumoStopSpectating = sumoStopSpectating
M.onGameStateUpdate = onGameStateUpdate
M.setSumoLayout = setSumoLayout
M.onScenarioUIReady = onScenarioUIReady
M.onWorldReadyState = onWorldReadyState
M.onToggleSumoMenu = onToggleSumoMenu
M.onToggleSumoAdminMenu = onToggleSumoAdminMenu
M.setSumoAdmin = setSumoAdmin
M.setSumoAdminState = setSumoAdminState
M.getSumoAdminState = getSumoAdminState
M.setSumoAdminScores = setSumoAdminScores
M.getSumoAdminScores = getSumoAdminScores
M.sumoAdminCommand = sumoAdminCommand
M.sumoAdminSaveSettings = sumoAdminSaveSettings
M.openSumoAdminMenu = openSumoAdminMenu
M.sumoAdminEditArena = sumoAdminEditArena
M.sumoAdminOpenWorldEditor = sumoAdminOpenWorldEditor
M.sumoAdminCreateObstacleGroup = sumoAdminCreateObstacleGroup
M.sumoAdminAddPoint = sumoAdminAddPoint
M.sumoAdminRemovePoint = sumoAdminRemovePoint
M.sumoAdminTestSpawn = sumoAdminTestSpawn
M.sumoAdminSavePoints = sumoAdminSavePoints
M.sumoAdminRefreshPoints = sumoAdminRefreshPoints
M.sumoAdminHideMarkers = sumoAdminHideMarkers
M.sumoAdminUnpackObstacles = sumoAdminUnpackObstacles
M.sumoAdminClassAction = sumoAdminClassAction
M.sumoAdminAddMyCar = sumoAdminAddMyCar
M.sumoAdminOverwriteCar = sumoAdminOverwriteCar
M.sumoPreviewClassCar = sumoPreviewClassCar
M.setAutoSpectate = setAutoSpectate
M.setJoinNextRound = setJoinNextRound
M.setSumoMenuSettings = setSumoMenuSettings
M.closeSumoMenu = closeSumoMenu
M.sumoAnswerJoinPrompt = sumoAnswerJoinPrompt
M.sumoMenuOpenAdmin = sumoMenuOpenAdmin
M.getSumoMenuState = getSumoMenuState
M.updateAlivePlayers = updateAlivePlayers
M.getPlayerList = getPlayerList
function M.isSumoPlayerInRound() -- alive in a running round, used by SumoBoostPrompt.lua
	local player = gamestate.gameRunning and gamestate.players and gamestate.players[MPConfig.getNickname()]
	return player ~= nil and player ~= false and not player.dead and not isPlayerDead
end
M.spectatePlayer = spectatePlayer
M.onSumoStopResetting = onSumoStopResetting
M.onSumoStartResetting = onSumoStartResetting
M.spawnVehicleConfig = spawnVehicleConfig
M.captureSumoVehicleConfig = captureSumoVehicleConfig
M.spawnConfigOnEverySpawn = spawnConfigOnEverySpawn
M.onCefVisibilityChanged = onCefVisibilityChanged
M.setSumoStage = setSumoStage
M.updateSumoStage = updateSumoStage
M.requestSumoStageUi = requestSumoStageUi
M.sumoChooseVehicle = sumoChooseVehicle
M.sumoVoteArena = sumoVoteArena
M.sumoSpectateCycle = sumoSpectateCycle
M.setSumoCrowns = setSumoCrowns
M.setSafezoneArrow = setSafezoneArrow

return M
--
-- local veh = be:getObjectByID(be:getPlayerVehicleID(0));
-- local eulerRot = quat(veh:getRotation()):toEulerYXZ();
-- local newRot = quatFromEuler(eulerRot.x, 3.1415,eulerRot.z);
-- local currentPos = veh:getPosition();
-- veh:setPositionRotation(currentPos.x, currentPos.y, currentPos.z, newRot.x, newRot.y, newRot.z, newRot.w)
--
-- local veh = be:getObjectByID(be:getPlayerVehicleID(0));
-- local eulerRot = quat(veh:getRotation()):toEulerYXZ();
-- local newRot = quatFromEuler(eulerRot.x, eulerRot.y + math.pi, eulerRot.z);
-- local currentPos = veh:getPosition();
-- veh:setPositionRotation(currentPos.x, currentPos.y, currentPos.z, newRot.x, newRot.y, newRot.z, newRot.w)
--
--
-- local veh = be:getObjectByID(be:getPlayerVehicleID(0));
-- local currentRot = quat(veh:getRotation());
-- local currentPos = veh:getPosition();
-- local vehicleUp = currentRot * vec3(0, 0, 1);
-- local targetUp = vec3(0, 0, -1);
-- local dot = vehicleUp:dot(targetUp);
-- local rotAxis = vehicleUp:cross(targetUp);
-- local angle = math.acos(math.min(math.max(dot, -1), 1));
-- if angle > 0.001 then
--     local alignQuat = quatFromAxisAngle(rotAxis:normalized(), angle);
--     local newRot = alignQuat * currentRot;
--     veh:setPositionRotation(currentPos.x, currentPos.y, currentPos.z, newRot.x, newRot.y, newRot.z, newRot.w)
-- end
--
-- local veh = be:getObjectByID(be:getPlayerVehicleID(0));
-- local eulerRot = quat(veh:getRotation()):toEulerYXZ();
-- local newRot = quatFromEuler(eulerRot.x, eulerRot.y,eulerRot.z);
-- local currentPos = veh:getPosition();
-- veh:setPositionRotation(currentPos.x, currentPos.y, currentPos.z, newRot.x, newRot.y, newRot.z, newRot.w)
--
--
-- local veh=be:getObjectByID(be:getPlayerVehicleID(0));
-- local pos=veh:getPosition();
-- local rot=quat(veh:getRotation());
-- local forward=(rot*vec3(0,1,0)):normalized();
-- local up=vec3(0,0,1);
-- local right=forward:cross(up):normalized();
-- forward=up:cross(right):normalized();
-- local newRot=quatFromAxes(right,forward,up);
-- veh:setPositionRotation(pos.x,pos.y,pos.z,newRot.x,newRot.y,newRot.z,newRot.w)
--
-- local veh=be:getObjectByID(be:getPlayerVehicleID(0));
-- local pos=veh:getPosition();
-- local rot=quat(veh:getRotation());
-- local forward=(rot*vec3(0,1,0)):normalized();
-- local up=vec3(0,0,1);
-- local newRot=quatFromDir(forward,up);
-- veh:setPositionRotation(pos.x,pos.y,pos.z,newRot.x,newRot.y,newRot.z,newRot.w)
