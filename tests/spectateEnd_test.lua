-- Tests that spectating (and its HeliCam helicopter) stops when a round ends.
-- Run from the repository root with LuaJIT (what BeamNG uses), for example the one inside Neovim:
--   nvim -l tests/spectateEnd_test.lua

-- Stands in for every game API the test doesn't care about: any field, call or sum gives another stub.
local stub
stub = setmetatable({}, {
	__index = function() return stub end,
	__newindex = function() end,
	__call = function() return stub end,
	__add = function() return stub end,
})
package.loaded["socket"] = stub
for _, name in ipairs({ "extensions", "core_gamestate", "guihooks", "scenetree", "be", "spawn", "settings",
	"core_input_actionFilter", "core_environment", "Engine", "core_vehicles", "core_quickAccess", "simTimeAuthority", "setSpawnpoint" }) do
	_G[name] = stub
end
for _, name in ipairs({ "vec3", "quat", "ColorF", "ColorI" }) do _G[name] = stub end

local camera, heliSpawned
core_camera = {
	getActiveCamName = function() return camera end,
	setByName = function(_, name) camera = name end,
	resetCamera = function() end,
}
HeliCam = {
	setAllInOne = function() heliSpawned = true camera = "helicam" end,
	despawnHeli = function() heliSpawned = false end,
	toggleUiRender = function() end,
	setAltitude = function() end,
	setRadius = function() end,
}
function getObjectByID() return nil end -- the car is irrelevant here
MPConfig = { getNickname = function() return "me" end }
MPVehicleGE = {
	getPlayerByName = function() return { vehicles = { { gameVehicleID = 1 } } } end,
	getPlayers = function() return {} end,
	getVehicles = function() return {} end,
	getOwnMap = function() return {} end,
	focusCameraOnPlayer = function() end,
}

local realPrint = print
print = function() end
local Sumo = dofile("Client/lua/ge/extensions/Sumo.lua")
function removeSumoPrefabs() end -- not under test, needs a loaded level

local function reset() camera, heliSpawned = "orbit", false end

-- Someone who isn't eliminated (not in the round, or auto spectate off) picks a player in the ctrl+s menu
reset()
Sumo.spectatePlayer("other")
assert(camera == "orbit" and not heliSpawned, "spectating shows the car with the game's camera first")
sumoHeli.tick(1)
assert(heliSpawned and camera == "helicam", "then the helicopter takes over")
Sumo.onSumoGameEnd("nil")
assert(not heliSpawned, "the helicopter is removed when the round ends")
assert(camera == "orbit", "the camera from before spectating is restored")

-- Without spectating, the round end leaves the camera and a helicopter the player spawned themselves alone
reset()
camera, heliSpawned = "driver", true
Sumo.onSumoGameEnd("nil")
assert(camera == "driver" and heliSpawned, "nothing changes for players who weren't spectating")

realPrint("spectateEnd tests passed")
