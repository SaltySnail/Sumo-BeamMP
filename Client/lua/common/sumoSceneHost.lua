-- What the scene recorder (lua/ge/extensions/SumoScenes.lua) needs from the Sumo it runs in: who is an admin, which arenas
-- there are, showing one, its goal and the clock of its moving parts. There are two: the standalone Sumo (Sumo.lua and
-- SumoMovers.lua) and Sumo as a mode of the game mode controller (a session with the modules arenas and movers).
-- Without a server there is no arena, scenes on the level itself still work. Tests: tests/sumoScenes_test.lua
local M = {}

local function has(name) return rawget(_G, name) end -- naming an extension that isn't there makes the game look for it

local function isMultiplayer()
	local network = has("MPCoreNetwork")
	return network ~= nil and network.isMPSession() == true
end
M.isMultiplayer = isMultiplayer

-- The standalone Sumo -----------------------------------------------------------------------------

local standalone = {name = "Sumo"}

local function context() return Sumo.getSumoPictureContext() end

function standalone.isAdmin() return context().admin == true end
function standalone.isRoundActive() return context().roundActive == true end
function standalone.arenas() return context().arenaData end
function standalone.shownArena() return context().obstaclesArena end
function standalone.showArena(name) Sumo.sumoAdminCommand("show arena " .. name) end

function standalone.showGoal(arena, number) -- the safezone of a round
	if number == 0 and context().roundActive then return end -- that one belongs to the round
	Sumo.removeSumoPrefabs("goal")
	if number == 0 then return end
	Sumo.setSumoCurrentArena(arena)
	Sumo.spawnSumoGoal("art/goal" .. number .. ".prefab.json")
end

function standalone.unlimitedBoost() return Sumo.unlimitedBoost == true end -- whether an admin switched it on for everyone

function standalone.parts()
	local movers = has("SumoMovers")
	local shown = movers and movers.getShown()
	return shown and {parts = shown.parts, start = shown.start} or nil
end

function standalone.serverTime()
	local movers = has("SumoMovers")
	return movers and movers.getServerTime()
end
function standalone.showParts(parts) SumoMovers.show(parts) end
function standalone.setReplayTime(getTime)
	local movers = has("SumoMovers")
	if movers then movers.setReplayTime(getTime) end
end

function standalone.isPart(id)
	local movers = has("SumoMovers")
	return movers ~= nil and movers.isPart(id)
end

-- Sumo as a mode of the game mode controller ------------------------------------------------------

local framework = {name = "Sumo game mode"}

local function findGame()
	local sessions = has("gmsession")
	for _, session in pairs(sessions and sessions.sessions or {}) do
		local game = session.currentGameOBJ
		if game and game.modules and game.modules["sumo/admin"] and game.modules.arenas then return game end
	end
end

local function module(name)
	local game = findGame()
	return game and game.modules[name]
end

function framework.isAdmin() return module("sumo/admin").isAdmin == true end
function framework.isRoundActive() -- also a round of others
	local game = findGame()
	return (game.vars or {}).roundActive == true or game:isPlaying() == true
end

function framework.arenas()
	local arenas, shown = {}, module("arenas").arena
	for _, arena in ipairs(module("sumo/admin").arenaList or {}) do arenas[arena.name] = {name = arena.title, goalCount = tonumber(arena.goals) or 0} end
	if shown then arenas[shown.name] = shown.data end -- only of the one that is shown we know where the goals are
	return arenas
end

function framework.requestArenas() findGame():sendEvent("adminState") end

function framework.shownArena()
	local arena = module("arenas").arena
	return arena and arena.name
end

function framework.showArena(name) findGame():sendEvent("adminCommand", "show arena " .. name) end

local ownZone = nil -- the safezone that we showed, the server can have put another one there since

function framework.showGoal(arena, number) -- the safezone of a round
	local arenas, rules = module("arenas"), module("sumo/rules")
	if not rules then return end
	local goal = number > 0 and arenas.arena and (arenas.arena.data.goals or {})[number]
	if goal then
		rules:showZone({x = goal.x, y = goal.y, z = goal.z, rx = goal.rx, ry = goal.ry, rz = goal.rz, index = number, scale = 1})
		ownZone = rules.zone
	elseif rules.zone and rules.zone == ownZone then rules:hideZone() end
	if not goal then ownZone = nil end
end

function framework.unlimitedBoost() -- whether an admin switched it on for everyone
	local game = findGame()
	return game ~= nil and game.vars.unlimitedBoost == true
end

function framework.parts()
	local movers = module("movers")
	local shown = movers and movers.shown
	return shown and {parts = shown.parts, start = shown.start} or nil
end

function framework.serverTime() -- its movers only tell how long parts have been moving, so ask it for parts that started at 0
	local movers = module("movers")
	return movers and movers.time({start = 0}) or nil
end

function framework.showParts(parts) module("movers"):show(parts) end

function framework.setReplayTime(getTime) -- on the object of this game, its class keeps its own functions
	local movers = module("movers")
	if not movers then return end
	movers.time = getTime and function() return getTime() end or nil
	movers.crush = getTime and function() end or nil
	movers.moveDecor = nil
	if not getTime or not movers.moveDecor then return end
	local path, moveDecor = require("gmMoverPath"), movers.moveDecor
	movers.moveDecor = function(self, dt) -- a replay jumps through time, decor doesn't travel there
		for _, d in ipairs(self.decor) do d.state = path.at(d.part, self:time()) end
		moveDecor(self, dt)
	end
end

function framework.isPart(id)
	local movers = module("movers")
	return movers ~= nil and movers:isPart(id)
end

-- No Sumo server ----------------------------------------------------------------------------------

local alone = {name = "single player"}
function alone.isAdmin() return true end
function alone.isRoundActive() return false end
function alone.arenas() return {} end
function alone.shownArena() return nil end
function alone.showArena() end
function alone.showGoal() end
function alone.unlimitedBoost() return false end
function alone.parts() return nil end
function alone.serverTime() return nil end
function alone.showParts() end
function alone.setReplayTime() end
function alone.isPart() return false end

function M.get()
	if findGame() then return framework end
	if has("Sumo") and Sumo.getSumoPictureContext and has("MPVehicleGE") and (isMultiplayer() or M.offlineArenas) then return standalone end
	if isMultiplayer() then return nil end -- a server without Sumo, or it isn't loaded yet
	return alone
end

return M
