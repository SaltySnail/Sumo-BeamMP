-- Tests that the ctrl+s menu and the admin menu are overlays: opening and closing them never changes the app layout, so the
-- arena vote and the vehicle selection stay on the screen, and only admins can open the admin menu.
-- Run from the repository root with LuaJIT (what BeamNG uses), for example the one inside Neovim:
--   nvim -l tests/menuOverlay_test.lua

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
	"core_camera", "HeliCam", "FS", "core_input_bindings", "pushActionMapHighestPriority", "popActionMap" }) do
	_G[name] = stub
end
for _, name in ipairs({ "vec3", "quat", "ColorF", "ColorI" }) do _G[name] = stub end
MPConfig = { getNickname = function() return "me" end }
MPVehicleGE = setmetatable({ getOwnMap = function() return {} end }, { __index = function() return stub end })
jsonDecode = function(data) return data == "running" and { gameRunning = true, time = -19, players = {} } or data end -- the tests pass tables
jsonEncode = function() return "{}" end
dump = function() return "" end

local Sumo, layout, layoutChanges
local shown = {} -- the menus in the UI, by the name of their app
core_gamestate = {
	setGameState = function(state, appLayout, menuItems) -- nil keeps the current one, like the game does
		layout = appLayout or layout
		layoutChanges = layoutChanges + 1
		Sumo.onGameStateUpdate({ state = state or "freeroam", appLayout = layout, menuItems = menuItems or "freeroam" })
	end
}
be = setmetatable({
	queueJS = function(_, js)
		local name, open = js:match('%}%)%("(%a+)", (%a+), "[%w.]+"%)%s*$')
		if name then shown[name] = open == "true" or nil end
	end
}, { __index = function() return function() return stub end end })

local realPrint = print
print = function() end

local function start(admin) -- a fresh client in the player's own layout
	layout, layoutChanges, shown = "freeroam", 0, {}
	Sumo = dofile("Client/lua/ge/extensions/Sumo.lua")
	core_gamestate.setGameState("freeroam", "freeroam", "freeroam")
	if admin then Sumo.setSumoAdmin({ admin = true }) end
	layoutChanges = 0
end

local function expect(expectedLayout, expectedMenu, what) -- expectedMenu: the only menu that is open, or nil
	assert(layout == expectedLayout, what .. ": layout is " .. tostring(layout))
	for _, name in ipairs({ "sumomenu", "sumoadmin" }) do
		assert((shown[name] == true) == (name == expectedMenu), what .. ": " .. name .. " shown is " .. tostring(shown[name] == true))
	end
end

for menu, toggle in pairs({ sumomenu = "onToggleSumoMenu", sumoadmin = "onToggleSumoAdminMenu" }) do
	for _, stage in ipairs({ "arenaVote", "vehicleSelect" }) do
		start(true)
		Sumo.setSumoStage({ name = stage })
		expect("sumostage", nil, stage)
		layoutChanges = 0
		Sumo[toggle]()
		expect("sumostage", menu, stage .. " with the menu open")
		Sumo[toggle]()
		expect("sumostage", nil, stage .. " after closing the menu")
		assert(layoutChanges == 0, menu .. " does not touch the layout")
	end

	-- the stage starts and ends while the menu is open
	start(true)
	Sumo[toggle]()
	Sumo.setSumoStage({ name = "vehicleSelect" })
	expect("sumostage", menu, "stage started under the menu")
	Sumo.setSumoStage({ name = "idle" })
	expect("freeroam", menu, "stage ended under the menu")
	Sumo[toggle]()
	expect("freeroam", nil, "closed after the stage")

	-- a round starts while the menu is open: one key press still closes it
	start(true)
	Sumo[toggle]()
	Sumo.updateSumoGameState("running")
	setSumoLayout("sumo")
	expect("sumo", menu, "round started under the menu")
	Sumo[toggle]()
	expect("sumo", nil, "closed during the round")

	-- the UI was reloaded, which removes the menu
	start(true)
	Sumo[toggle]()
	shown = {}
	Sumo.onUiReady()
	expect("freeroam", menu, "UI reloaded with the menu open")
	onExtensionUnloaded()
	expect("freeroam", nil, "Sumo unloaded")
end

-- both menus are in the same corner, so one replaces the other
start(true)
Sumo.setSumoStage({ name = "arenaVote" })
Sumo.onToggleSumoMenu()
Sumo.sumoMenuOpenAdmin()
expect("sumostage", "sumoadmin", "admin menu opened from the ctrl+s menu")
Sumo.onToggleSumoMenu()
expect("sumostage", "sumomenu", "the ctrl+s menu replaces the admin menu")
Sumo.closeSumoMenu()
expect("sumostage", nil, "ctrl+s menu closed with its close button")

-- the "Want to play?" card for new players
start(false)
Sumo.setSumoStage({ name = "arenaVote" })
Sumo.onToggleSumoMenu()
Sumo.sumoAnswerJoinPrompt(true)
expect("sumostage", nil, "answered the join prompt")

-- only admins
start(false)
Sumo.onToggleSumoAdminMenu()
expect("freeroam", nil, "not an admin, key")
Sumo.openSumoAdminMenu(true)
expect("freeroam", nil, "not an admin, direct call")
Sumo.setSumoAdmin({ admin = true, open = true })
expect("freeroam", "sumoadmin", "became an admin")
Sumo.setSumoAdmin({ admin = false })
expect("freeroam", nil, "no longer an admin")

-- the scripts were reloaded, the menus are still in the UI
start(true)
Sumo.openSumoAdminMenu(true)
Sumo = dofile("Client/lua/ge/extensions/Sumo.lua")
Sumo.getSumoAdminState(false) -- the admin menu asks for this every second
expect("freeroam", nil, "an admin menu that Lua doesn't know about is closed")
Sumo.onToggleSumoMenu()
Sumo = dofile("Client/lua/ge/extensions/Sumo.lua")
Sumo.closeSumoMenu()
expect("freeroam", nil, "the close button works on a menu that Lua doesn't know about")

realPrint("menuOverlay tests passed")
