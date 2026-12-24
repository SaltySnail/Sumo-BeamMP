-- Tests that the admin menu is an overlay: opening and closing it never changes the app layout, so the arena vote and
-- the vehicle selection stay on the screen, and only admins can open it.
-- Run from the repository root with LuaJIT (what BeamNG uses), for example the one inside Neovim:
--   nvim -l tests/adminOverlay_test.lua

-- Stands in for every game API the test doesn't care about: any field, call or sum gives another stub.
local stub
stub = setmetatable({}, {
	__index = function() return stub end,
	__newindex = function() end,
	__call = function() return stub end,
	__add = function() return stub end,
})
package.loaded["socket"] = stub
for _, name in ipairs({ "extensions", "guihooks", "scenetree", "spawn", "settings", "career_career",
	"core_input_actionFilter", "core_environment", "Engine", "core_vehicles", "core_quickAccess", "simTimeAuthority", "setSpawnpoint",
	"core_camera", "HeliCam", "FS" }) do
	_G[name] = stub
end
for _, name in ipairs({ "vec3", "quat", "ColorF", "ColorI" }) do _G[name] = stub end
MPConfig = { getNickname = function() return "me" end }
MPVehicleGE = setmetatable({ getOwnMap = function() return {} end }, { __index = function() return stub end })
jsonDecode = function(data) return data end -- the tests pass tables
jsonEncode = function() return "{}" end
dump = function() return "" end

local Sumo, layout, layoutChanges, menuShown
core_gamestate = {
	setGameState = function(state, appLayout, menuItems) -- nil keeps the current one, like the game does
		layout = appLayout or layout
		layoutChanges = layoutChanges + 1
		Sumo.onGameStateUpdate({ state = state or "freeroam", appLayout = layout, menuItems = menuItems or "freeroam" })
	end
}
be = setmetatable({
	queueJS = function(_, js)
		if not js:find("sumoAdminOverlay", 1, true) then return end
		menuShown = js:match("%}%)%((%a+)%)%s*$") == "true"
	end
}, { __index = function() return function() return stub end end })

local realPrint = print
print = function() end

local function start(admin) -- a fresh client in the player's own layout
	layout, layoutChanges, menuShown = "freeroam", 0, false
	Sumo = dofile("Client/lua/ge/extensions/Sumo.lua")
	core_gamestate.setGameState("freeroam", "freeroam", "freeroam")
	if admin then Sumo.setSumoAdmin({ admin = true }) end
	layoutChanges = 0
end

local function expect(expectedLayout, expectedShown, what)
	assert(layout == expectedLayout, what .. ": layout is " .. tostring(layout))
	assert(menuShown == expectedShown, what .. ": admin menu shown is " .. tostring(menuShown))
end

for _, stage in ipairs({ "arenaVote", "vehicleSelect" }) do
	start(true)
	Sumo.setSumoStage({ name = stage })
	expect("sumostage", false, stage)
	layoutChanges = 0
	Sumo.onToggleSumoAdminMenu()
	expect("sumostage", true, stage .. " with the menu open")
	Sumo.onToggleSumoAdminMenu()
	expect("sumostage", false, stage .. " after closing the menu")
	assert(layoutChanges == 0, "the admin menu does not touch the layout")
end

-- the stage starts and ends while the menu is open
start(true)
Sumo.openSumoAdminMenu(true)
Sumo.setSumoStage({ name = "vehicleSelect" })
expect("sumostage", true, "stage started under the menu")
Sumo.setSumoStage({ name = "idle" })
expect("freeroam", true, "stage ended under the menu")
Sumo.openSumoAdminMenu(false)
expect("freeroam", false, "closed after the stage")

-- from the ctrl+s menu, which is in the same corner
start(true)
Sumo.setSumoStage({ name = "arenaVote" })
Sumo.onToggleSumoMenu()
expect("sumomenu", false, "ctrl+s menu")
Sumo.sumoMenuOpenAdmin()
expect("sumostage", true, "admin menu opened from the ctrl+s menu")
Sumo.onToggleSumoMenu()
expect("sumomenu", false, "the ctrl+s menu replaces the admin menu")
Sumo.onToggleSumoMenu()
expect("sumostage", false, "ctrl+s menu closed")

-- only admins
start(false)
Sumo.onToggleSumoAdminMenu()
expect("freeroam", false, "not an admin, key")
Sumo.openSumoAdminMenu(true)
expect("freeroam", false, "not an admin, direct call")
Sumo.setSumoAdmin({ admin = true, open = true })
expect("freeroam", true, "became an admin")
Sumo.setSumoAdmin({ admin = false })
expect("freeroam", false, "no longer an admin")

-- the UI page outlives the scripts and the other way around
start(true)
Sumo.openSumoAdminMenu(true)
menuShown = false -- the UI was reloaded
Sumo.onUiReady()
expect("freeroam", true, "UI reloaded with the menu open")
Sumo = dofile("Client/lua/ge/extensions/Sumo.lua") -- the scripts were reloaded, the menu in the UI still asks for its state
Sumo.getSumoAdminState(false)
expect("freeroam", false, "a menu that Lua doesn't know about is closed")

realPrint("adminOverlay tests passed")
