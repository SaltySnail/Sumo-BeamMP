--Sumo by Julianstap, 2023
if print ~= sumoPrint then -- every line in the server log says that it is ours, also those of the other files in this folder
	local plainPrint = print
	function sumoPrint(first, ...) plainPrint("[Sumo] " .. tostring(first), ...) end
	print = sumoPrint
end
local useDB = (os.getenv("SUMO_USE_DB") and (os.getenv("SUMO_USE_DB"):lower() == "true")) or false
if useDB then
	db = require("mariadb")
	os.execute("sleep 5")
	db.connect_to_db(os.getenv("SUMO_DB_URL"), os.getenv("SUMO_DB_USERNAME"), os.getenv("SUMO_DB_PASSWORD"))
end

local M = {}

local floor = math.floor
local mod = math.fmod
local rand = math.random

local gameState = {players = {}}
local laststate = gameState
local arena = ""
local arenaNames = {}
local possibleArenas = {}
local requestedArena = ""
local fixedArena = "" -- arena every round is played on, empty for a random arena each round
local goalPrefabCount = 1
local teamSize = 1
local possibleTeams = {"Red", "LightBlue", "Green", "Yellow", "Purple"}
local chosenTeams = {}
local vehiclesToExplode = {}
local goalID = -1
local neededPlayers = 0
local class = ""
local arenaData = {}

gameState.gameRunning = false
gameState.gameEnding = false
gameState.goalCount = 1
gameState.goalScale = 1
gameState.safezoneEndAlarm = true
gameState.randomVehicleCountdown = 0

local roundLength = 5*60 -- length of the game in seconds
-- Seconds a safezone lasts, for arenas without a "safezoneTime" in arenas.json. The goals shrink to 0.7 times their size per this many seconds.
local DEFAULT_SAFEZONE_TIME = 30
local MIN_SAFEZONE_TIME, MAX_SAFEZONE_TIME = 10, 120
local defaultRedFadeDistance = 100 -- the distance between a flag carrier and someone that doesn't have the flag, where the screen of the flag carrier will turn red
local defaultColorPulse = true -- if the car color should pulse between the car color and blue
local defaultFlagTint = true -- if the infecor should have a blue tint
local defaultDistancecolor = 0.3 -- max intensity of the red filter
local teams = false
local alivePlayers = {}
local MAX_ALIVE = 1 --for debugging use 0, else use 1
local playersNeededForGame = 2 --minimum players needed to start a game
local randomVehicles = false
local autoStart = false
local commandsAllowed = true
local safezoneEndAlarm = true
local scoringSystem = true
local totalScore = {}
local blockConsole = false 
local blockEditor = false
local autoStartTimer = 0
local SUMO_SERVER_DATA_PATH = "Resources/Server/Sumo/Data/" --this is the path from beammp-server.exe (change this if it is in a different path)
local SCORE_FOLDER_OVERWRITE = ""
local BANNED_PLAYERS_FOLDER_OVERWRITE = ""
local allowedConfigs = {}
local fixedClass = "" -- class every round uses, empty for a random class each round
local disabledArenas = {} -- arena name -> true, skipped by random arena picks and votes (Data/disabled.json)
local disabledClasses = {} -- class name -> true, skipped by random class picks (Data/disabled.json)
local crowns = true -- gold, silver and bronze crowns on the cars of the 3 players with the highest total score (settings.json "crowns")
local safezoneArrow = true -- the 3D arrow above your car that points at the safezone, for everyone (settings.json "safezoneArrow")
local classSettings = {} -- class name -> options of that class, like {crowns = false} (Data/classSettings.json)
local amountOfSpawnsOnArena = {}
local playerJoinsNextRound = {}
local SCORES_LOCK_FILE = 'scores.lock'
local BANNED_PLAYERS_LOCK_FILE = 'banned.lock'
local unknown = {}
local bannedPlayers = {}
local waitingForVehiclesToSpawn = false
local vehicleSpawnWaitTime = 0
local MAX_VEHICLE_SPAWN_WAIT_TIME = 60 -- if after 60 seconds it still didn't spawn your car, stop waiting and remove player from round
local waitingForVehicleOf = {} -- player name -> true
local tooLateForRound = {} -- player name -> true, their car took too long
local vehicleSelection = false -- with randomVehicles: let players pick a vehicle of the random class before the round
local vehicleSelectionTime = 20 -- seconds
local arenaVoting = false -- with autoStart: let players vote for the next arena while waiting for the next round
local arenaVoteOptionCount = 4
local AUTO_START_WAIT_TIME = 30 -- seconds between rounds in auto mode, without an arena vote
local ARENA_VOTE_TIME = 15 -- seconds between rounds in auto mode, with an arena vote
-- What makes the wait between rounds end early. One table: a file can have at most 200 locals.
local early = {
	CHOSEN_TIME = 3, -- seconds left to change your mind once everyone voted or picked
	START_TIME = -6, -- game time to go on from once every game has loaded: 1 second for the teleport to the spawns, 5 to get ready
	BOT_TIME = 3, -- seconds that players who are ready wait for the bots
	ready = {}, -- player name -> true, their game has the cars of everyone in this round
	waitedForBots = 0,
	satOut = {} -- player name -> true, did not join the last round
}
-- The stage drives the stage UI on the clients (Client/ui/modules/apps/SumoStages):
-- idle, arenaVote, vehicleSelect, round. Spectating is decided by each client during a round.
local stage = {name = "idle"}
local vehicleChoices = {} -- player name -> config path picked during vehicle selection
local classPreselected = false -- the class was already picked for the vehicle selection
local sentPickToJoin = nil -- the last join rule the clients were told, see isSumoPickToJoin
local vehicleOptionCache = {}
local sumoAdmins = {} -- player names that are always admin (settings.json "admins")
local adminPassword = "" -- players can make themselves admin with "/sumo admin <password>" (settings.json "adminPassword")
local sessionAdmins = {} -- player names that became admin with the password, until the server restarts
local failedAdminLogins = {} -- player name -> wrong password count
local MAX_FAILED_ADMIN_LOGINS = 5
-- The referee judges players by the positions the server has (SumoReferee.lua), settings.json "referee":
-- "off", "log" (the clients still decide, differences are printed) or "enforce" (the server decides, clients are ignored)
local REFEREE_MODES = {off = true, log = true, enforce = true}
local refereeMode = "log"
local refereeStates = {} -- player name -> what the referee knows about them this round
local refereeBounds = {} -- out of bounds boxes of the arena of this round
local refereeZone = nil -- the safezone the clients currently show
-- cheat checks: round = what SumoReferee keeps for the round (overlaps, other players' reports), findings = every line
-- the referee printed this round (/sumo referee), stats = refereeStats.json (normal top speed, boost and size per class)
local refereeCheats = {round = {}, findings = {}, stats = nil}
-- Hot reload: the Data files are read again every few seconds (they are small) and applied when their contents changed.
-- The last contents are remembered here, so files the server writes itself don't count as edits.
local DATA_FILE_CHECK_INTERVAL = 2 -- seconds
local dataFileCheckTimer = 0
local settingsFileContents = nil
local allowedConfigsFileContents = nil
local arenasFileContents = nil
local testPlayerID = nil -- the admin whose game runs the tests (SumoTestRunner.lua)
local lastValidArenasContents = nil -- sent to players while arenas.json is broken
local randomVehicleStartWaitTime = -45 --should be equal or less than -30, tested a bunch with -45 so leaving it at that, but with some restructuring this could be closer to -10 I believe (doesn't work great on Magneto n)

-- The following line was used to generate the allowedConfigs.json file.
-- local f=io.open("car_configs.json","w") f:write(jsonEncode((function() local t={} local allowedConfigs={'autobello','miramar','etk800','vivace','etkc','etki','bluebuck','nine','sbr','bx','utv','burnside','moonhawk','barstow','covet','bolide','legran','pigeon','wigeon','bastion','scintilla','midsize','pessima','fullsize','sunburst2','lansdale','wendover'} for _,c in pairs(core_vehicles.getConfigList(true)) do if c[1] then print(dump(c)) for _,config in pairs(c) do local isAllowed=false for _,key in ipairs(allowedConfigs) do if config.model_key == key then isAllowed=true break end end if config.aggregates and config.aggregates.Type and config.aggregates.Type.Car and isAllowed then table.insert(t,config) end end end end return t end)())) f:close()
-- hand picked allowedConfigs using for _, model in pairs(core_vehicles.getModelList(true).models) do if model.Type == "Car" then print(dump(model)) end end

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

local function randomizeArray(array)
    math.randomseed(os.time())
    local newArray = array
    for i = #newArray, 2, -1 do
        local j = math.random(1, i)
        newArray[i], newArray[j] = newArray[j], newArray[i]
    end
    return newArray
end

local function readDataFile(name) -- contents of a file in the Data folder, or nil
	local file = io.open(SUMO_SERVER_DATA_PATH .. name, "r")
	if not file then return nil end
	local contents = file:read("*a")
	file:close()
	return contents
end

local function decodeJson(contents) -- nil instead of an error for broken JSON (e.g. a file that is being edited)
	if type(contents) ~= "string" or contents == "" then return nil end
	local ok, data = pcall(Util.JsonDecode, contents)
	if ok and type(data) == "table" then return data end
	return nil
end

local function readAllowedConfigs()
	local contents = readDataFile("allowedConfigs.json")
	if not contents then
		print("allowedconfigs.json not found")
		return
	end
	allowedConfigsFileContents = contents
	local data = decodeJson(contents)
	if data then
		allowedConfigs = data
	else
		print("allowedConfigs.json is not valid JSON, keeping the classes that were loaded before")
	end
end

-- Disabled arenas and classes stay in their files but are skipped when the server picks a random arena,
-- the arena vote options or a random class. Admins toggle them in the admin menu or with "/sumo enable|disable arena|class <name>".
-- Stored in Data/disabled.json: {"arenas": [...], "classes": [...]}
local function readDisabled()
	disabledArenas, disabledClasses = {}, {}
	local file = io.open(SUMO_SERVER_DATA_PATH .. "disabled.json", "r")
	if not file then return end
	local contents = file:read("*a")
	file:close()
	local ok, data = pcall(Util.JsonDecode, contents)
	if not ok or type(data) ~= "table" then
		print("disabled.json could not be read, every arena and class is enabled")
		return
	end
	for _, name in ipairs(data.arenas or {}) do disabledArenas[name] = true end
	for _, name in ipairs(data.classes or {}) do disabledClasses[name] = true end
end

local function sortedKeys(set)
	local list = {}
	for name in pairs(set) do table.insert(list, name) end
	table.sort(list)
	return list
end

local function writeDisabled()
	local file = io.open(SUMO_SERVER_DATA_PATH .. "disabled.json", "w")
	if not file then return false end
	-- written by hand so empty lists stay [] instead of {}
	local function list(set)
		local items = {}
		for _, name in ipairs(sortedKeys(set)) do table.insert(items, '"' .. name:gsub('[\\"]', '\\%0') .. '"') end
		return "[" .. table.concat(items, ", ") .. "]"
	end
	file:write("{\n    \"arenas\": " .. list(disabledArenas) .. ",\n    \"classes\": " .. list(disabledClasses) .. "\n}\n")
	file:close()
	return true
end

-- Messages to players --------------------------------------------------------------------------------
-- The chat is for the players: only the answer to a /sumo command somebody typed goes there, to that player.
local answerInChat = false -- true while a typed command runs

local function runChatCommand(command, ...)
	answerInChat = true
	local ok, err = pcall(command, ...)
	answerInChat = false
	if not ok then error(err, 0) end
end

-- tells one player something: in chat when they typed a command, as a pop-up otherwise (admin menu, joining, ...)
-- kind: "info" (default) or "error"
function replySumo(playerID, message, kind)
	if answerInChat then
		MP.SendChatMessage(playerID, message)
	else
		MP.TriggerClientEvent(playerID, "sumoNotify", Util.JsonEncode({message = message, kind = kind or "info"}))
	end
end

-- shows a short line below the status bar of every player
function sendSumoNews(text)
	MP.TriggerClientEvent(-1, "sumoNews", Util.JsonEncode({text = text}))
end

-- what the status bar counts down to outside of the game state, sent every second while it lasts:
-- {kind = "nextRound", timeLeft}, {kind = "players", needed} or {kind = "waiting", names, timeLeft}
function sendSumoStatus(status)
	MP.TriggerClientEvent(-1, "setSumoStatus", Util.JsonEncode(status))
end

local function saveDisabled(playerID, message)
	if not writeDisabled() then
		replySumo(playerID, "Couldn't write disabled.json on the server.", "error")
		return
	end
	replySumo(playerID, message)
end

-- the arenas random picks and votes may use; every arena when all of them are disabled
local function getEnabledArenaNames()
	local enabled = {}
	for _, name in pairs(arenaNames) do
		if not disabledArenas[name] and not (SumoMovers.broken and readDataFile("arenas/" .. name .. "/moving.json")) then table.insert(enabled, name) end
	end
	if #enabled == 0 then
		for _, name in pairs(arenaNames) do table.insert(enabled, name) end
	end
	return enabled
end

-- Per class options, kept apart from allowedConfigs.json so that file stays a plain class -> cars list.
-- Later this can hold per vehicle options too.
local function readClassSettings()
	classSettings = {}
	local file = io.open(SUMO_SERVER_DATA_PATH .. "classSettings.json", "r")
	if not file then return end
	local contents = file:read("*a")
	file:close()
	local ok, data = pcall(Util.JsonDecode, contents)
	if ok and type(data) == "table" then classSettings = data end
end

local function writeClassSettings()
	local file = io.open(SUMO_SERVER_DATA_PATH .. "classSettings.json", "w")
	if not file then return false end
	file:write(Util.JsonPrettify(Util.JsonEncode(classSettings)))
	file:close()
	return true
end

local function sumoCrownsEnabled() -- crowns can be turned off for everything, or for the class of this round
	if not crowns then return false end
	if randomVehicles and class ~= "" and type(classSettings[class]) == "table" and classSettings[class].crowns == false then return false end
	return true
end

local function readSumoTotalScores()
	if useDB then
		local scoresQuery = db.execute_query("SELECT * FROM scores")
		local totalScore = {}
		for _, entry in ipairs(scoresQuery or {}) do totalScore[entry.playername] = entry.score end
		return totalScore
	end
	-- not loadScores(): that takes the scores lock and only saveScores() gives it back, this only reads
	local file = io.open((SCORE_FOLDER_OVERWRITE ~= "" and SCORE_FOLDER_OVERWRITE or SUMO_SERVER_DATA_PATH) .. "scores.json", "r")
	if not file then return {} end
	local contents = file:read("*a")
	file:close()
	local ok, data = pcall(Util.JsonDecode, contents or "")
	if ok and type(data) == "table" then return data end
	return {}
end

-- When an event is over an admin locks the total scores: rounds are still played, but their points are not added.
-- Stored next to scores.json, so it survives a restart: {"locked": true}
local function scoresLockPath()
	return (SCORE_FOLDER_OVERWRITE ~= "" and SCORE_FOLDER_OVERWRITE or SUMO_SERVER_DATA_PATH) .. "scoresLock.json"
end

function areSumoScoresLocked()
	local file = io.open(scoresLockPath(), "r")
	if not file then return false end
	local contents = file:read("*a")
	file:close()
	local ok, data = pcall(Util.JsonDecode, contents or "")
	if ok and type(data) == "table" then return data.locked == true end
	print("scoresLock.json could not be read, the scores stay locked until an admin unlocks them")
	return true -- points that were added by mistake can't be taken out again
end

function setSumoScoresLocked(playerID, locked)
	if areSumoScoresLocked() == locked then
		replySumo(playerID, locked and "The scores are already locked." or "The scores are not locked.")
		return
	end
	local file = io.open(scoresLockPath(), "w")
	if not file then
		replySumo(playerID, "Couldn't write scoresLock.json on the server.", "error")
		return
	end
	file:write("{\n    \"locked\": " .. tostring(locked) .. "\n}\n")
	file:close()
	print(MP.GetPlayerName(playerID) .. (locked and " locked" or " unlocked") .. " the scores")
	replySumo(playerID, locked and "The scores are locked, rounds no longer change them." or "The scores are unlocked, rounds count again.")
	sendSumoNews(locked and "The scores are locked, rounds no longer count" or "The scores are unlocked, rounds count again")
	sendSumoScoreboard(-1) -- the scoreboard of the ctrl+s menu shows the lock
end

-- Sends the total score of everyone online, the clients put the crowns on the 3 highest scores that have a car.
function sendSumoCrowns(playerID, totalScore, leavingPlayer)
	totalScore = totalScore or readSumoTotalScores()
	local scores = {}
	for _, name in pairs(MP.GetPlayers() or {}) do
		if name ~= leavingPlayer then scores[name] = tonumber(totalScore[name]) or 0 end
	end
	MP.TriggerClientEvent(playerID, "setSumoCrowns", Util.JsonEncode({enabled = sumoCrownsEnabled(), scores = scores}))
	sendSumoScoreboard(playerID, totalScore, leavingPlayer) -- the scores changed, or a player came or left
end

-- The scoreboard of the ctrl+s menu: the saved total scores, highest first, with everyone online (0 for new players)
-- and the best 50 players who are not online. Sent together with the crowns, so whenever they change.
function sumoScoreboardRows(totalScore, onlineNames)
	local rows, online = {}, {}
	for _, name in pairs(onlineNames or {}) do
		name = tostring(name)
		if not online[name] then
			online[name] = true
			table.insert(rows, {name = name, score = tonumber((totalScore or {})[name]) or 0, online = true})
		end
	end
	local offline = {}
	for name, score in pairs(totalScore or {}) do
		name = tostring(name)
		if not online[name] then table.insert(offline, {name = name, score = tonumber(score) or 0, online = false}) end
	end
	local function better(a, b)
		if a.score ~= b.score then return a.score > b.score end
		return a.name < b.name
	end
	table.sort(offline, better)
	for i = 1, math.min(#offline, 50) do table.insert(rows, offline[i]) end
	table.sort(rows, better)
	return rows
end

function requestSumoScoreboard(playerID) -- a client that missed it, its scoreboard extension loaded late
	sendSumoScoreboard(playerID)
end

function sendSumoScoreboard(playerID, totalScore, leavingPlayer)
	totalScore = totalScore or readSumoTotalScores()
	local names = {}
	for _, name in pairs(MP.GetPlayers() or {}) do
		if name ~= leavingPlayer then table.insert(names, name) end
	end
	MP.TriggerClientEvent(playerID, "setSumoScoreboard", Util.JsonEncode({
		locked = areSumoScoresLocked(), scoring = scoringSystem == true, rows = sumoScoreboardRows(totalScore, names)
	}))
end

-- Tells a player (or everyone, -1) whether the 3D arrow to the safezone is shown.
function sendSafezoneArrow(playerID)
	MP.TriggerClientEvent(playerID, "setSafezoneArrow", tostring(safezoneArrow))
end

-- Level data (goals, spawns and obstacles) lives on the server, so arenas can be edited live without rebuilding the client mod.
-- goals & spawns: Data/arenas.json, obstacles: Data/arenas/<arena>/obstacles.prefab.json (BeamNG prefab format, one object per line)
local function isValidArenaName(name)
	return type(name) == "string" and name ~= "" and name:match("^[%w_%-]+$") ~= nil
end

-- The name of an arena as players see it, see SumoArenaNames.lua. The key is used everywhere else.
function sumoArenaTitle(arenaName)
	return SumoArenaNames.get(arenaName, arenaData[arenaName])
end

local function sumoObstaclesPath(arenaName)
	return SUMO_SERVER_DATA_PATH .. "arenas/" .. arenaName .. "/obstacles.prefab.json"
end

local function readSumoObstacles(arenaName)
	if not isValidArenaName(arenaName) then return nil end
	local file = io.open(sumoObstaclesPath(arenaName), "r")
	if not file then return nil end
	local contents = file:read("*a")
	file:close()
	return contents
end

-- The moving parts of an arena, nil when it has none. A file with a mistake is the same as no parts, plus a line in the log.
local function readSumoMovers(arenaName)
	local contents = isValidArenaName(arenaName) and readDataFile("arenas/" .. arenaName .. "/moving.json")
	if not contents then return nil end
	local parts, problem = SumoMovers.check(decodeJson(contents))
	if not parts then print("moving.json of arena " .. arenaName .. " is not used: " .. problem) end
	return parts
end

-- eventName is spawnSumoObstacles (always spawn) or updateSumoObstacles (only respawn on clients showing that arena)
function sendSumoObstacles(playerID, arenaName, eventName, editorName)
	local contents = readSumoObstacles(arenaName)
	if not contents then
		print("No obstacles found for arena " .. tostring(arenaName) .. " at " .. sumoObstaclesPath(tostring(arenaName)))
		return
	end
	MP.TriggerClientEvent(playerID, eventName or "spawnSumoObstacles", Util.JsonEncode({arena = arenaName, prefab = contents, editor = editorName or "",
		movers = SumoMovers.message(readSumoMovers(arenaName), gameState.gameRunning and arenaName == arena, arenaData[arenaName] and arenaData[arenaName].motion)}))
end

local function cleanSafezoneTime(value) -- whole seconds within the limits, or nil when it isn't a number
	value = tonumber(value)
	if not value or value ~= value then return nil end
	return floor(math.max(MIN_SAFEZONE_TIME, math.min(MAX_SAFEZONE_TIME, value)))
end

local function arenaSafezoneTime(arenaName)
	local data = arenaData[arenaName]
	return data and cleanSafezoneTime(data.safezoneTime) or DEFAULT_SAFEZONE_TIME
end

function loadSumoArenas() -- (re)reads arenas.json, returns the raw file contents
	local file = io.open(SUMO_SERVER_DATA_PATH .. "arenas.json", "r")
	if not file then
		print("arenas.json not found")
		return nil
	end
	local contents = file:read("*a")
	file:close()
	arenasFileContents = contents
	local data = decodeJson(contents)
	if not data then
		print("arenas.json is not valid JSON, keeping the arenas that were loaded before")
		return lastValidArenasContents
	end
	lastValidArenasContents = contents
	arenaData = data
	arenaNames = {}
	amountOfSpawnsOnArena = {}
	for name, value in pairs(arenaData) do
		table.insert(arenaNames, name)
		if value.spawnLocations then
			amountOfSpawnsOnArena[name] = #value.spawnLocations
		end
	end
	return contents
end

function broadcastSumoArenas()
	local contents = loadSumoArenas()
	if contents then
		MP.TriggerClientEvent(-1, "setSumoArenasData", Util.JsonMinify(contents))
	end
end

-- Admins can use every /sumo command, the admin menu, the World Editor and arena editing.
-- When no admins and no admin password are configured, everyone that may use chat commands is an admin (how the server behaved before admins existed).
-- The World Editor stays blocked for them when blockEditor is on, only configured admins get it back.
local function sumoAdminsConfigured()
	return #sumoAdmins > 0 or adminPassword ~= ""
end

local function canUseSumoEditor(playerID)
	return not blockEditor or (sumoAdminsConfigured() and isSumoAdmin(playerID))
end

function isSumoAdmin(playerID)
	if not sumoAdminsConfigured() then return commandsAllowed == true end -- open server: whoever may use chat commands
	local name = MP.GetPlayerName(playerID)
	if not name then return false end
	if sessionAdmins[name] then return true end
	for _, admin in ipairs(sumoAdmins) do
		if admin == name then return true end
	end
	return false
end

-- tells the client whether it is an admin, openMenu opens the admin menu right away
function sendSumoAdminStatus(playerID, openMenu)
	MP.TriggerClientEvent(playerID, "setSumoAdmin", Util.JsonEncode({admin = isSumoAdmin(playerID), open = openMenu == true, editor = canUseSumoEditor(playerID), console = not blockConsole}))
end

local function sumoAdminLogin(playerID, password)
	local name = MP.GetPlayerName(playerID)
	if isSumoAdmin(playerID) then
		sendSumoAdminStatus(playerID, true)
		replySumo(playerID, "You are an admin, press ctrl+shift+s to open or close the admin menu.")
		return
	end
	if adminPassword == "" then
		replySumo(playerID, "This server only allows the admins in its settings.json, ask one of them to add you.", "error")
		return
	end
	if (failedAdminLogins[name] or 0) >= MAX_FAILED_ADMIN_LOGINS then
		replySumo(playerID, "Too many wrong admin passwords, ask an admin or restart the server.", "error")
		return
	end
	if password ~= adminPassword then
		failedAdminLogins[name] = (failedAdminLogins[name] or 0) + 1
		print(name .. " used a wrong admin password (" .. failedAdminLogins[name] .. "/" .. MAX_FAILED_ADMIN_LOGINS .. ")")
		replySumo(playerID, "Wrong admin password.", "error")
		return
	end
	sessionAdmins[name] = true
	failedAdminLogins[name] = nil
	print(name .. " is now a sumo admin")
	replySumo(playerID, "You are now an admin until the server restarts, press ctrl+shift+s to open or close the admin menu.")
	sendSumoAdminStatus(playerID, true)
end

local function canEditSumoArenas(playerID)
	if isSumoAdmin(playerID) then return true end
	replySumo(playerID, "Only admins can edit arenas on this server.", "error")
	return false
end

--called whenever the extension is loaded
function onInit()
  MP.RegisterEvent("requestSumoGameState","requestSumoGameState")
	MP.CancelEventTimer("sumoReferee")
	MP.CreateEventTimer("sumoReferee", floor(SumoReferee.CHECK_INTERVAL * 1000))
	MP.RegisterEvent("sumoReferee", "sumoRefereeTick")
  MP.RegisterEvent("sumo","sumo")
  MP.RegisterEvent("SUMO","SUMO")
  MP.TriggerClientEventJson(-1, "receiveSumoGameState", gameState)

	MP.CancelEventTimer("counter")
	MP.CancelEventTimer("sumoSecond")
	MP.CreateEventTimer("sumoSecond",1000)
	MP.RegisterEvent("sumoSecond", "sumoTimer")

	MP.RegisterEvent("onSumoContact", "onSumoContact")
	MP.RegisterEvent("onChatMessage", "onChatMessage")
	-- MP.RegisterEvent("setSumoLevelName", "setSumoLevelName")
	MP.RegisterEvent("onSumoGoal", "onSumoGoal")
	-- MP.RegisterEvent("setSumoLevels", "setSumoLevels")
	MP.RegisterEvent("markSumoVehicleToExplode", "markSumoVehicleToExplode")
	MP.RegisterEvent("unmarkSumoVehicleToExplode", "unmarkSumoVehicleToExplode")
	MP.RegisterEvent("onSumoPlayerExplode", "onSumoPlayerExplode")
	MP.RegisterEvent("sumoWitness", "sumoWitness")
	MP.RegisterEvent("sumoMoverPing", "sumoMoverPing")
	MP.RegisterEvent("sumoMemeBoost", "sumoMemeBoost")
	MP.RegisterEvent("onConsoleInput", "onSumoConsoleInput")
	MP.RegisterEvent("onPlayerFirstAuth", "onPlayerFirstAuth")
	MP.RegisterEvent("onPlayerAuth", "onPlayerAuth")
	MP.RegisterEvent("onPlayerJoining", "onPlayerJoining")
	MP.RegisterEvent("onPlayerJoin", "onPlayerJoin")
	MP.RegisterEvent("onPlayerDisconnect", "onPlayerDisconnect")
	MP.RegisterEvent("postVehicleSpawn", "postVehicleSpawn")
	MP.RegisterEvent("onVehicleSpawn", "onVehicleSpawn")
	MP.RegisterEvent("onVehicleEdited", "onVehicleEdited")
	MP.RegisterEvent("onVehicleReset", "onVehicleReset")
	MP.RegisterEvent("onVehicleDeleted", "onVehicleDeleted")
	MP.RegisterEvent("onRconCommand", "onRconCommand")
	MP.RegisterEvent("onNewRconClient", "onNewRconClient")
	MP.RegisterEvent("onStopServer", "onStopServer")
	MP.RegisterEvent("sumoSaveArena", "sumoSaveArena")
	MP.RegisterEvent("sumoSaveObstacles", "sumoSaveObstacles")
	MP.RegisterEvent("sumoSaveArenaEnvironment", "sumoSaveArenaEnvironment")
	MP.RegisterEvent("sumoSaveArenaMotion", "sumoSaveArenaMotion")
	MP.RegisterEvent("sumoSaveArenaName", "sumoSaveArenaName")
	MP.RegisterEvent("sumoSaveArenaPicture", "sumoSaveArenaPicture")
	MP.RegisterEvent("requestSumoArenaPicture", "requestSumoArenaPicture")
	MP.RegisterEvent("requestSumoPictureObstacles", "requestSumoPictureObstacles")
	MP.RegisterEvent("sumoSaveCarPicture", "sumoSaveCarPicture")
	MP.RegisterEvent("requestSumoCarPicture", "requestSumoCarPicture")
	MP.RegisterEvent("requestSumoPictureLists", "requestSumoPictureLists")
	MP.RegisterEvent("requestSumoPictureCar", "requestSumoPictureCar")
	MP.RegisterEvent("sumoClearArenaForPicture", "sumoClearArenaForPicture")
	MP.RegisterEvent("sumoArenaPicturesDone", "sumoArenaPicturesDone")
	MP.RegisterEvent("sumoAdminCommand", "sumoAdminCommand")
	MP.RegisterEvent("requestSumoAdminState", "requestSumoAdminState")
	MP.RegisterEvent("requestSumoAdminScores", "requestSumoAdminScores")
	MP.RegisterEvent("requestSumoScoreboard", "requestSumoScoreboard")
	MP.RegisterEvent("sumoClassAction", "sumoClassAction")
	MP.RegisterEvent("sumoSaveClassCar", "sumoSaveClassCar")
	MP.RegisterEvent("sumoSaveSettings", "sumoSaveSettings")
	MP.RegisterEvent("sumoTestAction", "sumoTestAction")
	MP.RegisterEvent("sumoTestReply", "sumoTestReply")
	MP.RegisterEvent("setSumoJoinNextRound", "setSumoJoinNextRound")
	MP.RegisterEvent("setSumoList", "setSumoList")
	MP.RegisterEvent("requestSumoStage", "requestSumoStage")
	MP.RegisterEvent("sumoChooseVehicle", "sumoChooseVehicle")
	MP.RegisterEvent("sumoVoteArena", "sumoVoteArena")
	MP.RegisterEvent("sumoRoundReady", "sumoRoundReady")

	print("Sumo Loaded") -- deploy.ps1 waits for this
	loadSettings()
	loadSumoArenas()
	syncBannedPlayers()
	math.randomseed(os.time())
	-- BeamMP reloads the whole plugin when one of its files changes, which is how a deploy between rounds
	-- brings new server code without kicking anyone. Players already on the server don't join again, so
	-- give them what onPlayerJoin would. At server start nobody is connected yet.
	for playerID in pairs(MP.GetPlayers() or {}) do
		onPlayerJoin(playerID)
	end
end

function sumoGameStarting()
end

function compareTable(gameState,tempTable,laststate)
	for variableName,variable in pairs(gameState) do
		if type(variable) == "table" then
			if not laststate[variableName] then
				laststate[variableName] = {}
			end
			if not tempTable[variableName] then
				tempTable[variableName] = {}
			end
			compareTable(gameState[variableName],tempTable[variableName],laststate[variableName])
			if type(tempTable[variableName]) == "table" and next(tempTable[variableName]) == nil then
				tempTable[variableName] = nil
			end
		elseif variable == "remove" then
			tempTable[variableName] = gameState[variableName]
			laststate[variableName] = nil
			gameState[variableName] = nil
		elseif laststate[variableName] ~= variable then
			tempTable[variableName] = gameState[variableName]
			laststate[variableName] = gameState[variableName]
		end
	end
end

function updateSumoClients()
	local tempTable = {}
	compareTable(gameState,tempTable,laststate)
	-- print("updateSumoClients: " .. dump(tempTable))

	if tempTable and next(tempTable) ~= nil then
		MP.TriggerClientEventJson(-1, "updateSumoGameState", tempTable)
	end
end

-- Stages ------------------------------------------------------------------------------------------
-- setSumoStage replaces the whole stage on the clients, updateSumoStage only the given fields.
function setSumoStage(name, data)
	stage = data or {}
	stage.name = name
	MP.TriggerClientEvent(-1, "setSumoStage", Util.JsonEncode(stage))
end

function updateSumoStage(fields)
	for key, value in pairs(fields) do
		stage[key] = value
	end
	MP.TriggerClientEvent(-1, "updateSumoStage", Util.JsonEncode(fields))
end

function requestSumoStage(playerID)
	MP.TriggerClientEvent(playerID, "setSumoPickToJoin", tostring(isSumoPickToJoin()))
	MP.TriggerClientEvent(playerID, "setSumoStage", Util.JsonEncode(stage))
end

-- Who plays. With random vehicles and the vehicle selection on, picking a car in the selection joins the round.
-- Players that already have a car are in without a pick too, they get a random car.
-- Otherwise having a car or the "Join next round" toggle signs a player up.
function isSumoPickToJoin()
	if not randomVehicles or not vehicleSelection then return false end
	for _, configs in pairs(allowedConfigs) do
		if #configs > 0 then return true end
	end
	return false -- there is nothing to pick from
end

local function isSumoSignedUp(ID, Name)
	return MP.IsPlayerConnected(ID) and (MP.GetPlayerVehicles(ID) or playerJoinsNextRound[Name]) and true or false
end

local function hasPickedSumoVehicle(ID, Name)
	return MP.IsPlayerConnected(ID) and vehicleChoices[Name] ~= nil
end

local function hasSumoVehicle(ID)
	return MP.IsPlayerConnected(ID) and MP.GetPlayerVehicles(ID) and true or false
end

local function joinsSumoPickRound(ID, Name)
	return hasPickedSumoVehicle(ID, Name) or hasSumoVehicle(ID)
end

local function stopWaitingForVehicleOf(name) -- the round goes on once nobody is left to wait for
	waitingForVehicleOf[name] = nil
	if next(waitingForVehicleOf) == nil then
		waitingForVehiclesToSpawn = false
		vehicleSpawnWaitTime = 0
	end
end

local function stopWaitingForVehicles()
	waitingForVehicleOf = {}
	waitingForVehiclesToSpawn = false
	vehicleSpawnWaitTime = 0
end

local function isInSumoRound(ID, Name) -- during a round
	if tooLateForRound[Name] then return false end
	if not gameState.pickToJoin then return isSumoSignedUp(ID, Name) end
	return MP.IsPlayerConnected(ID) and gameState.players[Name] ~= nil
end

local function getSumoPlayerNames(condition) -- the connected players, only those that meet the condition when there is one
	local names = {}
	for ID, Name in pairs(MP.GetPlayers()) do
		if MP.IsPlayerConnected(ID) and (not condition or condition(ID, Name)) then
			table.insert(names, Name)
		end
	end
	return names
end

local function countSumoCandidates() -- players that count towards starting a round: everyone can still pick a car in the selection
	return #getSumoPlayerNames(not isSumoPickToJoin() and isSumoSignedUp or nil)
end

local function syncSumoPickToJoin() -- tells the clients when the join rule changed, they hide the toggle when it does nothing
	local pickToJoin = isSumoPickToJoin()
	if pickToJoin == sentPickToJoin then return end
	sentPickToJoin = pickToJoin
	MP.TriggerClientEvent(-1, "setSumoPickToJoin", tostring(pickToJoin))
end

local function pickSumoClass()
	if fixedClass ~= "" and allowedConfigs[fixedClass] and #allowedConfigs[fixedClass] > 0 then -- set in the admin menu
		class = fixedClass
		return
	end
	local keys = {}
	for k,v in pairs(allowedConfigs) do
		if k ~= class and #v > 0 and not disabledClasses[k] then -- classes without cars can't be played
			table.insert(keys, k)
		end
	end
	if #keys == 0 and (not allowedConfigs[class] or #allowedConfigs[class] == 0 or disabledClasses[class]) then
		-- the last class can't be played again: allow any enabled class, then any class with cars
		for k,v in pairs(allowedConfigs) do
			if #v > 0 and not disabledClasses[k] then table.insert(keys, k) end
		end
		if #keys == 0 then
			for k,v in pairs(allowedConfigs) do
				if #v > 0 then table.insert(keys, k) end
			end
		end
	end
	if #keys > 0 then
		class = keys[rand(1,#keys)]
	end
end

local function prettifySumoConfigName(path)
	local name = path:match("([^/]+)%.pc$") or path
	return (name:gsub("_", " "):gsub("(%l)(%u)", "%1 %2"))
end

-- What the vehicle selection shows for a config: its model (the client adds brand, name and preview picture)
-- and, when there is an info_<config>.json next to it, its stats.
local function getSumoVehicleOption(path)
	if vehicleOptionCache[path] then return vehicleOptionCache[path] end
	local option = {name = prettifySumoConfigName(path), path = path} -- the path finds its picture on the client
	local file = io.open(SUMO_SERVER_DATA_PATH .. path, "r")
	if file then
		local ok, config = pcall(Util.JsonDecode, file:read("*a"))
		file:close()
		if ok and type(config) == "table" then
			option.model = config.model or config.mainPartName
		end
	end
	option.model = option.model or path:match("^vehicles/([^/]+)/")
	local infoFile = io.open(SUMO_SERVER_DATA_PATH .. (path:gsub("([^/]+)%.pc$", "info_%1.json")), "r")
	if infoFile then
		local ok, info = pcall(Util.JsonDecode, infoFile:read("*a"))
		infoFile:close()
		if ok and type(info) == "table" then
			if type(info.Configuration) == "string" then option.name = info.Configuration end
			option.power = tonumber(info.Power)
			option.weight = tonumber(info.Weight)
			option.drivetrain = info.Drivetrain
			option.description = info.Description
		end
	end
	vehicleOptionCache[path] = option
	return option
end

-- A bot is a guest that plays on the server's own PC. They never vote or pick.
function early.isBot(ID)
	if not MP.IsPlayerGuest or not MP.IsPlayerGuest(ID) then return false end
	return SumoClientReload.isThisPC((MP.GetPlayerIdentifiers(ID) or {}).ip)
end

function early.everyoneVoted()
	local votes = stage.votes or {}
	if not next(votes) then return false end
	return #getSumoPlayerNames(function(ID, Name) return not votes[Name] and not early.isBot(ID) end) == 0
end

function early.everyonePicked() -- everyone we expect a pick from, and enough players to start
	local picks = stage.picks or {}
	if not next(picks) or #getSumoPlayerNames(joinsSumoPickRound) < playersNeededForGame then return false end
	return #getSumoPlayerNames(function(ID, Name) return not picks[Name] and not early.satOut[Name] and not early.isBot(ID) end) == 0
end

function early.everyoneReady() -- every game in the round has loaded all of its cars
	if not randomVehicles or waitingForVehiclesToSpawn or gameState.gameEnding or not gameState.players then return false end
	local people, bots, slowBots = 0, 0, {}
	for ID, name in pairs(MP.GetPlayers()) do
		if isInSumoRound(ID, name) and gameState.players[name] then
			local isBot = early.isBot(ID)
			if isBot then bots = bots + 1 else people = people + 1 end
			if not early.ready[name] then
				if not isBot then return false end
				table.insert(slowBots, name)
			end
		end
	end
	if #slowBots == 0 then return people + bots > 0 end
	if people == 0 then return false end
	early.waitedForBots = early.waitedForBots + 1
	if early.waitedForBots <= early.BOT_TIME then return false end
	print("Starting without waiting for " .. table.concat(slowBots, ", "))
	return true
end

-- A game reports that it has loaded the cars of everyone in the round. Without this report the countdown runs in full.
function sumoRoundReady(playerID)
	local name = playerID and MP.GetPlayerName(playerID)
	if name and gameState.gameRunning and gameState.players and gameState.players[name] and not waitingForVehiclesToSpawn then
		early.ready[name] = true
	end
end

function startSumoVehicleSelect()
	if not next(allowedConfigs) then readAllowedConfigs() end
	onSumoArenaChange()
	pickSumoClass()
	local options = {}
	for _, path in ipairs(allowedConfigs[class] or {}) do
		table.insert(options, getSumoVehicleOption(path))
	end
	if #options == 0 then -- nothing to choose from, use the random vehicles
		sumoGameSetup()
		return
	end
	classPreselected = true
	vehicleChoices = {}
	sendSumoCrowns(-1) -- the class can have its crowns turned off
	setSumoStage("vehicleSelect", {
		timeLeft = vehicleSelectionTime,
		duration = vehicleSelectionTime,
		class = class,
		arena = arena,
		arenaName = sumoArenaTitle(arena),
		options = options,
		picks = {},
		players = getSumoPlayerNames(),
		withCar = getSumoPlayerNames(hasSumoVehicle) -- in without a pick
	})
end

local function cancelSumoVehicleSelect(message)
	classPreselected = false
	vehicleChoices = {}
	setSumoStage("idle")
	sendSumoNews(message)
end

local function tickSumoVehicleSelect()
	if not randomVehicles then
		cancelSumoVehicleSelect("Random vehicles were turned off, the round was cancelled.")
		return
	end
	local players = getSumoPlayerNames()
	if #players < playersNeededForGame then
		cancelSumoVehicleSelect("Not enough players left, the round was cancelled.")
		return
	end
	local timeLeft = (stage.timeLeft or 0) - 1
	if timeLeft > early.CHOSEN_TIME and early.everyonePicked() then timeLeft = early.CHOSEN_TIME end -- the last one to pick left
	if timeLeft <= 0 then
		local joining = #getSumoPlayerNames(joinsSumoPickRound)
		if joining < playersNeededForGame then
			cancelSumoVehicleSelect("Not enough players joined (" .. joining .. " of the " .. playersNeededForGame .. " needed), the round was cancelled.")
			return
		end
		sumoGameSetup()
		return
	end
	updateSumoStage({timeLeft = timeLeft, players = players, withCar = getSumoPlayerNames(hasSumoVehicle)})
end

function sumoChooseVehicle(playerID, data)
	if stage.name ~= "vehicleSelect" then return end
	local index = tonumber(data)
	local configs = allowedConfigs[class]
	if not index or not configs or not configs[index] then return end
	local name = MP.GetPlayerName(playerID)
	vehicleChoices[name] = configs[index]
	local picks = stage.picks or {}
	picks[name] = index
	updateSumoStage({picks = picks})
	if stage.timeLeft and stage.timeLeft > early.CHOSEN_TIME and early.everyonePicked() then -- no need to keep waiting
		updateSumoStage({timeLeft = early.CHOSEN_TIME})
	end
end

function startSumoArenaVote()
	local candidates = {}
	for _, name in pairs(getEnabledArenaNames()) do
		if name ~= arena then
			table.insert(candidates, name)
		end
	end
	if #candidates < 2 then return false end -- nothing to vote on
	local options = {}
	while #options < arenaVoteOptionCount and #candidates > 0 do
		table.insert(options, table.remove(candidates, rand(1, #candidates)))
	end
	local timeLeft = ARENA_VOTE_TIME - autoStartTimer
	local optionNames = {}
	for i, name in ipairs(options) do optionNames[i] = sumoArenaTitle(name) end
	setSumoStage("arenaVote", {timeLeft = timeLeft, duration = timeLeft, options = options, optionNames = optionNames, votes = {}})
	return true
end

function sumoVoteArena(playerID, data)
	if stage.name ~= "arenaVote" then return end
	local index = tonumber(data)
	if not index or not stage.options or not stage.options[index] then return end
	local votes = stage.votes or {}
	votes[MP.GetPlayerName(playerID)] = index
	updateSumoStage({votes = votes})
	if ARENA_VOTE_TIME - autoStartTimer > early.CHOSEN_TIME and early.everyoneVoted() then -- no need to keep waiting
		autoStartTimer = ARENA_VOTE_TIME - early.CHOSEN_TIME
		updateSumoStage({timeLeft = early.CHOSEN_TIME})
	end
end

local function resolveSumoArenaVote()
	local counts = {}
	for _, index in pairs(stage.votes or {}) do
		counts[index] = (counts[index] or 0) + 1
	end
	local best, winners = 0, {}
	for index = 1, #stage.options do
		local count = counts[index] or 0
		if count > best then
			best, winners = count, {index}
		elseif count == best then
			table.insert(winners, index)
		end
	end
	requestedArena = stage.options[winners[rand(1, #winners)]] -- ties (and no votes at all) are decided randomly
	onSumoArenaChange()
	if best > 0 then
		sendSumoNews(sumoArenaTitle(requestedArena) .. " won the vote")
	else
		sendSumoNews("Nobody voted, playing on " .. sumoArenaTitle(requestedArena))
	end
end

-- starts a round, with the vehicle selection first when it is turned on
function beginSumoRound()
	autoStartTimer = 0
	if randomVehicles and vehicleSelection then
		startSumoVehicleSelect()
	else
		sumoGameSetup()
	end
end

function spawnSumoGoal()
	local shownScale = gameState.goalScale -- the clients spawn the goal before they receive the new scale below
	-- The clients spawn this goal with the scale they already have, so this is the scale of the next one.
	-- It follows the time and not the number of goals, otherwise arenas with short safezones shrink to nothing.
	gameState.goalScale = 0.7 ^ (gameState.safezoneEndTime / DEFAULT_SAFEZONE_TIME)

	local goalIndexList = {}
	for i=1, goalPrefabCount do
		if i ~= goalID then
			table.insert(goalIndexList, i)
		end
	end
	if #goalIndexList == 0 then table.insert(goalIndexList, 1) end -- an arena with a single goal
	goalID = goalIndexList[rand(1,#goalIndexList)]
	local goals = arenaData[arena] and arenaData[arena].goals or {}
	refereeZone = SumoReferee.zone(goals[goalID] or goals[#goals], shownScale)
	MP.TriggerClientEvent(-1, "spawnSumoGoal", "art/goal" .. goalID .. ".prefab.json")
end

function onSumoArenaChange()	
	local foundArena = false
	for key,arenaName in pairs(arenaNames) do
		if arenaName == requestedArena then
			arena = arenaName
			foundArena = true
		end
	end
	if arena == "" or not foundArena then
		if arenaNames[1] then
			arena = getEnabledArenaNames()[1]
			print("The requested arena for the sumo gamemode was not on this map, so it will default to the arena " .. arena)
		else
			sendSumoNews("Could not find an arena to play on")
		end
	end
	if arena and arenaData and arenaData[arena] and arenaData[arena].spawnLocations then
		amountOfSpawnsOnArena[arena] = #arenaData[arena].spawnLocations
	else
		print("Arena " .. tostring(arena) .. " has no spawn locations in arenas.json")
	end
	if arenaData[arena] and arenaData[arena].goals and #arenaData[arena].goals > 0 then
		goalPrefabCount = #arenaData[arena].goals
	end
	MP.TriggerClientEvent(-1, "setSumoCurrentArena", arena)
end

function sumoTeamAlreadyChosen(team)
    if not team then return false end
    if not chosenTeams then return false end
    if not chosenTeams[team] then return false end
    return chosenTeams[team].chosen
end

function sumoGameSetup()
	onSumoArenaChange()
	alivePlayers = {}
	stopWaitingForVehicles()
	tooLateForRound = {}
	if teams then
		for k,v in pairs(possibleTeams) do
			chosenTeams[v] = {}
			chosenTeams[v].chosen = false
		end
	end
	gameState = {}
	gameState.settings = {
		redFadeDistance = defaultRedFadeDistance,
		ColorPulse = defaultColorPulse,
		flagTint = defaultFlagTint,
		distancecolor = defaultDistancecolor
		}
	gameState.pickToJoin = stage.name == "vehicleSelect" -- the players that picked or already have a car are in, the others sit out
	local joinsRound = gameState.pickToJoin and joinsSumoPickRound or isSumoSignedUp
	local playerCount = #getSumoPlayerNames(joinsRound)
	early.ready, early.satOut, early.waitedForBots = {}, {}, 0
	for _, name in ipairs(getSumoPlayerNames(function(ID, Name) return not joinsRound(ID, Name) end)) do early.satOut[name] = true end
	if playerCount % 2 == 0 then
		teamSize = playerCount / 2
	elseif playerCount % 3 == 0 then
		teamSize = playerCount / 3
	else
		teamSize = 1
	end
	local chosenTeam = possibleTeams[rand(1,#possibleTeams)]
	local teamCount = 0
	local possibleConfigs = {}
	if randomVehicles then
		if classPreselected then -- the class was already shown in the vehicle selection
			classPreselected = false
		else
			pickSumoClass()
		end
	end
	for ID,Name in pairs(MP.GetPlayers()) do
		if teams then
			if teamCount == teamSize then
				chosenTeam = possibleTeams[rand(1,#possibleTeams)]
				while sumoTeamAlreadyChosen(chosenTeam) do --possibility for endless loop, maybe need some better way for this
					chosenTeam = possibleTeams[rand(1,#possibleTeams)]
				end
				chosenTeams[chosenTeam].chosen = true
			end
			teamCount = 0
		end
		if randomVehicles and #possibleConfigs == 0 and allowedConfigs and allowedConfigs[class] then
			for _,v in pairs(allowedConfigs[class]) do
				table.insert(possibleConfigs, v)
			end
		end
		possibleConfigs = randomizeArray(possibleConfigs)
		--print(dump(possibleConfigs))
		if MP.IsPlayerConnected(ID) then
			local player = {}
			if randomVehicles and joinsRound(ID, Name) then
				if not gameState then gameState = {} end
				if not gameState.players then gameState.players = {} end
				if not gameState.players[Name] then gameState.players[Name] = {} end
				local configPath = vehicleChoices[Name] -- picked in the vehicle selection
				local chosenConfig
				if not configPath then
					chosenConfig = rand(1,#possibleConfigs)
					configPath = possibleConfigs[chosenConfig]
				end
				-- print("chosenConfig: " .. chosenConfig .. " possibleConfigs: " .. dump(possibleConfigs) .. " allowedConfigs: " .. dump(allowedConfigs))
				--print(dump(allowedConfigs[class]))
				local configFile = io.open(SUMO_SERVER_DATA_PATH .. configPath, 'r')
				if not configFile then
					print(SUMO_SERVER_DATA_PATH .. configPath .. " not found")
					vehicleChoices = {}
					stopWaitingForVehicles()
					setSumoStage("idle")
					return
				end
				local contents = configFile:read("*a")
				configFile:close()
				gameState.players[Name].chosenConfig = Util.JsonDecode(contents) 
				gameState.players[Name].chosenConfigPath = configPath -- lets admins overwrite the car they got
				gameState.players[Name].carClass = class
				waitingForVehicleOf[Name] = true
				waitingForVehiclesToSpawn = true
				if chosenConfig then table.remove(possibleConfigs, chosenConfig) end
				--print("Chosen config: " .. dump(gameState.players[Name].chosenConfig))
			end
			if joinsRound(ID, Name) and (randomVehicles or MP.GetPlayerVehicles(ID)) then -- without random vehicles you need your own car
				if not gameState then gameState = {} end
				if not gameState.players then gameState.players = {} end
				if not gameState.players[Name] then gameState.players[Name] = {} end
				gameState.players[Name].ID = ID
				gameState.players[Name].team = chosenTeam
				gameState.players[Name].dead = false
				gameState.players[Name].isRoundWinner = false
				teamCount = teamCount + 1
			end
		end
	end

	vehicleChoices = {}

	if playerCount == 0 then
		sendSumoNews("The round could not start, nobody has a vehicle")
		setSumoStage("idle")
		return
	end

	gameState.playerCount = playerCount
	gameState.randomVehicles = randomVehicles
	gameState.randomVehicleStartWaitTime = randomVehicleStartWaitTime
	if randomVehicles then
		gameState.time = gameState.randomVehicleStartWaitTime + 1
	else
		gameState.time = -9
	end
	gameState.roundLength = roundLength
	gameState.safezoneLength = arenaSafezoneTime(arena) -- for the whole round, edits apply from the next one
	gameState.safezoneEndTime = gameState.safezoneLength -- game time at which the current safezone closes
	gameState.endtime = -1
	gameState.gameRunning = true
	gameState.gameEnding = false
	gameState.gameEnded = false
	gameState.teams = teams
	gameState.goalCount = 1
	gameState.goalScale = 1
	gameState.safezoneEndAlarm = safezoneEndAlarm

	startSumoReferee()
	SumoMovers.newRound(readSumoMovers(arena), arenaData[arena] and arenaData[arena].motion)
	sendSumoObstacles(-1, arena)
	updateSumoClients()
	spawnSumoGoal()

	local names = {}
	for name in pairs(gameState.players) do table.insert(names, name) end
	table.sort(names)
	print("Round starting in " .. tostring(arena) .. (randomVehicles and ", " .. tostring(class) or "") .. ", " .. #names .. " player(s): " .. table.concat(names, ", ")) -- tools/movertestbed/run-test.ps1 looks for this

	MP.TriggerClientEventJson(-1, "receiveSumoGameState", gameState)
	setSumoStage("round", {arena = arena, class = randomVehicles and class or nil})
	sendSumoCrowns(-1)
end

function sumoGameEnd(reason)
	-- print("Sumo round ending...")
	stopWaitingForVehicles() -- the clock stands still while waiting, so the round would never end
	gameState.gameEnding = true
	gameState.goalScale = 1
	if reason == nil or reason == "nil" then
		sendSumoNews("The round was stopped")
	else
		if reason == "time" then
			if #alivePlayers > 0 then
				sendSumoNews("Time's up!")
				if not scoringSystem then sendSumoNews("Winners: " .. table.concat(alivePlayers, ", ")) end -- otherwise the scoreboard shows them
				for i=1,#alivePlayers do
					gameState.players[alivePlayers[i]].isRoundWinner = true
					if scoringSystem then
						if not gameState.players[alivePlayers[i]].survivedSafezones then gameState.players[alivePlayers[i]].survivedSafezones = 0 end
						if not gameState.players[alivePlayers[i]].roundScore then gameState.players[alivePlayers[i]].roundScore = 0 end
						gameState.players[alivePlayers[i]].roundScore = gameState.players[alivePlayers[i]].roundScore + gameState.players[alivePlayers[i]].survivedSafezones + 1 -- +1 to make it fair for the +1 below
					end
				end
			else
				sendSumoNews("Time's up!")
			end
		elseif reason == "manual" then
			if gameState.gameRunning then sendSumoNews("The round was stopped") end
		elseif reason == "last alive" then
			if #alivePlayers > 0 then
				if not scoringSystem then sendSumoNews(alivePlayers[1] .. " wins!") end -- otherwise the scoreboard shows it --FIXME: if MAX_ALIVE is more than 1 this is fucked, don't think you should set it to more though
				gameState.players[alivePlayers[1]].isRoundWinner = true
				if scoringSystem then
					if not gameState.players[alivePlayers[1]].survivedSafezones then gameState.players[alivePlayers[1]].survivedSafezones = 0 end
					if not gameState.players[alivePlayers[1]].roundScore then gameState.players[alivePlayers[1]].roundScore = 0 end
					gameState.players[alivePlayers[1]].roundScore = gameState.players[alivePlayers[1]].roundScore + gameState.players[alivePlayers[1]].survivedSafezones + 1 -- +1 to not have 0 points when everyone falls off in the first 30 seconds
				end
			else
				sendSumoNews("Nobody survived")
			end
		end
	end
	if next(gameState.players or {}) then
		local winners = {}
		for name, player in pairs(gameState.players) do
			if type(player) == "table" and player.isRoundWinner then table.insert(winners, name) end
		end
		table.sort(winners)
		print("Round over after " .. tostring(gameState.time) .. "s (" .. tostring(reason or "stopped") .. "), winner(s): " .. (winners[1] and table.concat(winners, ", ") or "nobody"))
	end
	-- recorded before the scoring below resets roundScore, shown on the scoreboard
	local learnOk, learnError = pcall(learnRefereeStats, reason)
	if not learnOk then print("Recording referee stats failed: " .. tostring(learnError)) end
	MP.TriggerClientEvent(-1, "setSumoWitness", "off")
	local statsOk, bestCar = pcall(recordSumoCarStats, reason) -- a stats error must not keep the round from ending
	if not statsOk then
		print("Recording car stats failed: " .. tostring(bestCar))
		bestCar = nil
	end
	local bestCarText = bestCar and (SumoCarStats.displayName(bestCar.config) .. " (" .. bestCar.player .. ")") or nil
	if not gameState.time then gameState.time = -9 end
	gameState.endtime = gameState.time + 10

	if scoringSystem then
		local totalScore = {}
		local locked = areSumoScoresLocked()
		if locked then
			totalScore = readSumoTotalScores() -- only shown, nothing below saves it
		elseif useDB then
			local scoresQuery = db.execute_query("SELECT * FROM scores")
			if not scoresQuery then
				print("Make sure the SUMO_USE_DB env variable is set correctly, reading the database failed")
				useDB = false
				return
			end
			for _, entry in ipairs(scoresQuery) do
				local playername = entry.playername
				totalScore[playername] = entry.score
			end
		else
			totalScore = loadScores()
		end
		local data = { players = {}, bestCar = bestCarText, scoresLocked = locked }
		for playername, player in pairs(gameState.players) do
			if not totalScore then totalScore = {} end
			if not totalScore[playername] then 
				if useDB and not locked then 
					db.execute_query("INSERT INTO scores (playername, score) VALUES (?, 0)", playername); 
				end 
				totalScore[playername] = 0 
					
			end
			if not player then player = {} end
			if not player.roundScore then player.roundScore = 0 end
			-- print(dump(player))
			if not locked then totalScore[playername] = totalScore[playername] + player.roundScore end
			if useDB and not locked then db.execute_query("UPDATE scores SET score = ? WHERE playername = ?", totalScore[playername], playername) end
			table.insert(data.players, {
				name  = playername,
				totalScore = totalScore[playername],
				roundScore = player.roundScore,
				isRoundWinner = player.isRoundWinner
			})
			player.roundScore = 0
			player.survivedSafezones = 0
		end
		MP.TriggerClientEvent(-1, "onSumoShowScoreboard", Util.JsonEncode(data))
		sendSumoCrowns(-1, totalScore)
		if not useDB and not locked then
			saveScores(totalScore)
		end
	end
	if bestCarText and not scoringSystem then sendSumoNews("Best car: " .. bestCarText) end
	alivePlayers = {}
end

-- Adds this round's results to carStats.json and returns the round's best car result (or nil).
-- Only random-vehicle rounds that were actually played count.
function recordSumoCarStats(reason)
	if not gameState.randomVehicles or (reason ~= "time" and reason ~= "last alive") then return nil end
	local results = {}
	for playername, player in pairs(gameState.players or {}) do
		if player.chosenConfigPath and player.carClass then
			local survivalSeconds = player.diedAt or gameState.time or 0
			if survivalSeconds < 0 then survivalSeconds = 0 end
			table.insert(results, {
				class = player.carClass,
				config = player.chosenConfigPath,
				player = playername,
				won = player.isRoundWinner and true or false,
				points = player.roundScore or 0,
				survivalSeconds = survivalSeconds,
			})
		end
	end
	if #results < 2 then return nil end -- a car alone in the round (others left or never spawned) beat nobody
	saveCarStats(SumoCarStats.recordRound(loadCarStats(), results))
	return SumoCarStats.bestOfRound(results)
end

function showSumoCarStats(playerID, carClass)
	local stats = loadCarStats()
	if carClass then -- accept any capitalisation, e.g. "mini class"
		for className, _ in pairs(stats) do
			if className:lower() == carClass:lower() then carClass = className end
		end
	end
	local rows = SumoCarStats.ranking(stats, carClass, CAR_STATS_MIN_ROUNDS)
	if #rows == 0 then
		replySumo(playerID, "No car stats yet" .. (carClass and (" for " .. carClass) or "") .. ".")
		return
	end
	replySumo(playerID, "Best cars" .. (carClass and (" in " .. carClass) or "") .. " (cars with " .. CAR_STATS_MIN_ROUNDS .. "+ rounds rank first):")
	for i = 1, math.min(5, #rows) do
		replySumo(playerID, SumoCarStats.formatRow(rows[i], i) .. (carClass and "" or (" [" .. rows[i].class .. "]")))
	end
end

function showSumoPrefabs(player, goals) --shows the prefabs belonging to this map and this arena
	sendSumoObstacles(player.playerID, arena)
	if not goals then return end
	local goalCount = goalPrefabCount
	if arenaData[arena] and arenaData[arena].goals then goalCount = #arenaData[arena].goals end
	for goalID=1,goalCount do
		MP.TriggerClientEvent(player.playerID, "spawnSumoGoal", "art/goal" .. goalID .. ".prefab.json")
	end
end

function sumo(player, argument)
	if argument == "admin" or string.find(argument, "^admin ") then
		sumoAdminLogin(player.playerID, string.sub(argument, 7, 10000))
		return 1
	end
	local viewsCarStats = (argument == "carstats" or string.find(argument, "^carstats ")) and argument ~= "carstats reset" -- read-only, open to everyone
	if argument ~= "help" and argument ~= "list arenas" and not viewsCarStats and not isSumoAdmin(player.playerID) then
		replySumo(player.playerID, "Only admins can use this command. Use \"/sumo admin 'password'\" if you know the admin password.", "error")
		return 1
	end
	if argument == "help" then
		replySumo(player.playerID, "Anything between double qoutes; \"\" is a command. \n Anything between single quotes; \'\' is an argument, \n if there is a slash it means those are the argument options for that command.")
		replySumo(player.playerID, "\"/sumo start\" to start a sumo game.")
		replySumo(player.playerID, "\"/sumo stop\" to stop a sumo game.")
		replySumo(player.playerID, "\"/sumo arena \'chosenArena\' \" to choose an arena to play sumo on.")
		replySumo(player.playerID, "\"/sumo arena random\" to play every round on a random arena again.")
		replySumo(player.playerID, "\"/sumo list \'arenas\' \" to list the possible arenas to play sumo on.")
		replySumo(player.playerID, "\"/sumo admin \'password\' \" to become an admin, admins can use the admin menu (ctrl+shift+s) and every command.")
		replySumo(player.playerID, "\"/sumo show all\" to show all goals and obstacles in the current arena.")
		replySumo(player.playerID, "\"/sumo show arena\" to show the current arena.")
		replySumo(player.playerID, "\"/sumo hide\" to hide all goals and obstacles in the current arena.")
		replySumo(player.playerID, "\"/sumo start \'minutes\' \" to start a sumo game with a duration of the specified minutes.")
		replySumo(player.playerID, "\"/sumo time limit \'minutes\' \" to set the duration of a sumo game to the specified minutes.")
		replySumo(player.playerID, "\"/sumo teams \'true/false\' \" to specify if the sumo games uses teams.")
		replySumo(player.playerID, "\"/sumo create \'goal\' \" to create a goal, so you can make your own arenas! \n Consult the tutorial on GitHub to learn how to do this.")
		replySumo(player.playerID, "\"/sumo edit\" to show the current arena so you can edit its obstacles in the World Editor.")
		replySumo(player.playerID, "\"/sumo save obstacles \'arena\' \" to save your edited obstacles to the server and update them for everyone (defaults to the current arena).")
		replySumo(player.playerID, "\"/sumo reload arenas\" to reload all arena files from the server's Data folder.")
		replySumo(player.playerID, "\"/sumo vehicle select \'true/false\' \" to let players pick a vehicle of the random class before a round. No pick: a random one if you already have a car, otherwise you sit out.")
		replySumo(player.playerID, "\"/sumo crowns \'true/false\' \" to show gold, silver and bronze crowns on the cars of the 3 highest total scores (can be turned off per class in the admin menu).")
		replySumo(player.playerID, "\"/sumo arena vote \'true/false\' \" to let players vote for the next arena in auto mode.")
		replySumo(player.playerID, "\"/sumo carstats \'class\' \" to show which cars do best in random vehicle rounds (defaults to the current class).")
		replySumo(player.playerID, "\"/sumo carstats reset\" to reset the car stats.")
		replySumo(player.playerID, "\"/sumo scores \'lock/unlock\' \" to lock the total scores when an event is over: rounds no longer change them, also the one being played.")
		replySumo(player.playerID, "\"/sumo referee\" to list what the referee found this round (also \"sumo referee\" in the server console).")
		replySumo(player.playerID, "\"/sumo disable/enable arena \'arena\' \" to leave an arena out of random picks and votes, or put it back.")
		replySumo(player.playerID, "\"/sumo safezone time \'arena\' \'seconds\' \" to set how long every safezone on an arena lasts.")
		replySumo(player.playerID, "\"/sumo enable all arenas\" to enable every disabled arena.")
		replySumo(player.playerID, "\"/sumo disable/enable class \'class\' \" to leave a vehicle class out of random picks, or put it back.")
		replySumo(player.playerID, "\"/sumo test \'seconds\' \" to run every test of the admin menu's Tests tab, \"/sumo stop test\" to stop.")
	elseif argument == "enable all arenas" then
		disabledArenas = {}
		saveDisabled(player.playerID, "Every arena is enabled again.")
	elseif string.find(argument, "^disable arena %S") or string.find(argument, "^enable arena %S") then
		local enable = string.find(argument, "^enable") ~= nil
		setSumoArenaEnabled(player.playerID, argument:match("^%a+ arena (.+)$"), enable)
	elseif string.find(argument, "^disable class %S") or string.find(argument, "^enable class %S") then
		local enable = string.find(argument, "^enable") ~= nil
		setSumoClassEnabled(player.playerID, argument:match("^%a+ class (.+)$"), enable)
	elseif string.find(argument, "^safezone time ") then
		local arenaName, seconds = argument:match("^safezone time (%S+) (%S+)$")
		if arenaName then
			setSumoSafezoneTime(player.playerID, arenaName, seconds)
		else
			replySumo(player.playerID, "Use \"/sumo safezone time 'arena' 'seconds'\".", "error")
		end
	elseif argument == "show all" then
		onSumoArenaChange()
		showSumoPrefabs(player, true)
	elseif argument == "test" or string.find(argument, "^test %d") then
		startSumoTests(player.playerID, nil, {wait = tonumber(argument:match("^test (%d+)"))})
	elseif argument == "stop test" then
		SumoTestRunner.stop("stopped by " .. tostring(MP.GetPlayerName(player.playerID)))
	elseif argument == "show arena" then
		onSumoArenaChange()
		showSumoPrefabs(player, false)
	elseif string.find(argument, "^show arena %S") then -- only look at it, does not change which arena the rounds are played on
		requestedArena = string.sub(argument,12,10000)
		onSumoArenaChange()
		showSumoPrefabs(player, false)
	elseif argument == "hide" then
		MP.TriggerClientEvent(player.playerID, "removeSumoPrefabs", "all")
	elseif (argument == "start" or string.find(argument, "start %d")) and SumoTestRunner.isRunning() then
		replySumo(player.playerID, "Can't start a round while tests are running, stop them first.", "error")
	elseif argument == "start" or string.find(argument, "start %d") then
		local number = 5
		if string.find(argument, "start %d") then
			number = tonumber(string.sub(argument,7,10000))
			roundLength = number * 60
			print("Sumo game starting with duration: " .. number)
		end
		local playerCount = countSumoCandidates()
		if playerCount < playersNeededForGame then
			replySumo(player.playerID, "Can't start the game with less than " .. playersNeededForGame .. ".", "error")
			return 1
		end
		if stage.name == "vehicleSelect" then
			replySumo(player.playerID, "A sumo game is already starting.", "error")
		elseif not gameState or not gameState.gameRunning then
			selectNextArena()
			beginSumoRound()
		else
			replySumo(player.playerID, "A sumo game has already started.", "error")
		end
	elseif string.find(argument, "time limit %d") then
		local number = tonumber(string.sub(argument,11,10000))
		roundLength = number * 60
		print("Sumo game time limit is now: " .. roundLength)
	elseif argument == "unlimited boost true" or argument == "unlimited boost false" then -- debug, for taking pictures of the holiday cars
		MP.TriggerClientEvent(-1, "setSumoUnlimitedBoost", string.sub(argument, 17, 10000))
		MP.SendChatMessage(player.playerID, "Unlimited boost: " .. string.sub(argument, 17, 10000))
	elseif string.find(argument, "^crowns %S") then
		local value = string.sub(argument,8,10000)
		if value == "true" or value == "false" then
			crowns = value == "true"
			sendSumoCrowns(-1)
		end
		replySumo(player.playerID, "Crowns for the 3 highest total scores : " .. tostring(crowns))
	elseif string.find(argument, "teams %S") then
		local teamsString = string.sub(argument,7,10000)
		if teamsString == "true" then
			teams = true
		elseif teamsString == "false" then
			teams = false
		end
		replySumo(player.playerID, "Playing with teams: " .. dump(teams) .. " (available options are true or false)")
	elseif string.find(argument, "auto %S") then
		local autoString = string.sub(argument,6,10000)
		if autoString == "true" then
			autoStart = true
		elseif autoString == "false" then
			autoStart = false
		end
		replySumo(player.playerID, "Sumo auto mode : " .. autoString)
	elseif string.find(argument, "random vehicles %S") then
		local randomVehiclesString = string.sub(argument,17,10000)
		if randomVehiclesString == "true" then
			randomVehicles = true
			readAllowedConfigs()
		elseif randomVehiclesString == "false" then
			randomVehicles = false
		else
			replySumo(player.playerID, "I don't know " .. randomVehiclesString .. ", available options are true or false.", "error")
		end
		replySumo(player.playerID, "Sumo random vehicles mode : " .. tostring(randomVehicles))
	elseif string.find(argument, "^vehicle select %S") then
		local value = string.sub(argument,16,10000)
		if value == "true" or value == "false" then
			vehicleSelection = value == "true"
		end
		replySumo(player.playerID, "Sumo vehicle selection (needs random vehicles) : " .. tostring(vehicleSelection))
	elseif string.find(argument, "^arena vote %S") then -- must come before "arena %S"
		local value = string.sub(argument,12,10000)
		if value == "true" or value == "false" then
			arenaVoting = value == "true"
		end
		replySumo(player.playerID, "Sumo arena voting (needs auto mode) : " .. tostring(arenaVoting))
	elseif string.find(argument, "create %S") then
		local createString = string.sub(argument,8,10000) 
		if createString == "goal" then
			MP.TriggerClientEvent(player.playerID, "onSumoCreateGoal", "nil")
		elseif createString == "spawn" then
			MP.TriggerClientEvent(player.playerID, "onSumoCreateSpawn", "nil")
		end
	elseif string.find(argument, "remove %S") then
		local createString = string.sub(argument,8,10000) 
		if createString == "goals" then
			MP.TriggerClientEvent(player.playerID, "removeSumoPrefabs", "goal")
		elseif createString == "spawns" then
			MP.TriggerClientEvent(player.playerID, "onSumoRemoveSpawns", "nil")
		end
	elseif argument == "edit" then
		onSumoArenaChange()
		showSumoPrefabs(player, true)
		replySumo(player.playerID, "Editing arena " .. arena .. ": open the World Editor, unpack the sumoObstacles_" .. arena .. " prefab and move, add or delete objects in it. Then \"/sumo save obstacles\" sends your changes to everyone.")
	elseif argument == "save obstacles" or string.find(argument, "^save obstacles %S") then
		if not canEditSumoArenas(player.playerID) then return 1 end
		local arenaName = string.sub(argument,16,10000)
		if arenaName == "" then arenaName = arena end
		if not isValidArenaName(arenaName) then
			replySumo(player.playerID, "Arena names can only contain letters, numbers, - and _.", "error")
			return 1
		end
		MP.TriggerClientEvent(player.playerID, "onSumoSaveObstacles", arenaName)
	elseif argument == "reload arenas" then
		if not canEditSumoArenas(player.playerID) then return 1 end
		broadcastSumoArenas()
		onSumoArenaChange()
		for _, arenaName in pairs(arenaNames) do
			sendSumoObstacles(-1, arenaName, "updateSumoObstacles")
		end
		SumoArenaPictures.forget() -- they may have been replaced by hand
		sendSumoArenaPictures(-1)
		sendSumoCarPictures(-1)
		replySumo(player.playerID, "Reloaded arenas from the server's Data folder.")
	elseif string.find(argument, "save as %S") then
		if not canEditSumoArenas(player.playerID) then return 1 end
		local arenaName = string.sub(argument,9,10000)
		MP.TriggerClientEvent(player.playerID, "onSumoSaveArena", arenaName)
	elseif string.find(argument, "list %S") then
		local subArgument = string.sub(argument,6,10000)
		if subArgument == "arenas" then
			if arenaNames == {} then
				replySumo(player.playerID, "There are no arenas made for this map, a server restart might fix it or try a different map.", "error")
			else
				local enabled, disabled = {}, {}
				for _, name in pairs(arenaNames) do
					table.insert(disabledArenas[name] and disabled or enabled, name)
				end
				table.sort(enabled)
				table.sort(disabled)
				replySumo(player.playerID, "Possible arenas to play on this map: " .. table.concat(enabled, ", "))
				if #disabled > 0 then
					replySumo(player.playerID, "Disabled arenas: " .. table.concat(disabled, ", "))
				end
			end
		else
			replySumo(player.playerID, "I can't " .. argument .. ", try something else (like list arenas).", "error")
		end
	elseif argument == "arena random" then
		fixedArena = ""
		replySumo(player.playerID, "Every round is played on a random arena again.")
	elseif string.find(argument, "arena %S") then
		local arenaName = string.sub(argument,7,10000)
		if not isSumoArena(arenaName) then
			replySumo(player.playerID, "There is no arena called " .. arenaName .. ", use \"/sumo list arenas\" to see the options.", "error")
			return 1
		end
		fixedArena = arenaName
		requestedArena = arenaName
		if stage.name == "arenaVote" then setSumoStage("idle") end -- nothing left to vote on
		onSumoArenaChange()
		replySumo(player.playerID, "Requested arena: " .. sumoArenaTitle(requestedArena) .. " (" .. requestedArena .. ")")
		if disabledArenas[requestedArena] then
			replySumo(player.playerID, sumoArenaTitle(requestedArena) .. " is disabled, it is played now but random picks and votes skip it.")
		end
	elseif argument == "stop" and stage.name == "vehicleSelect" then
		classPreselected = false
		vehicleChoices = {}
		setSumoStage("idle")
		replySumo(player.playerID, "Sumo stopping...")
	elseif argument == "stop" then
		sumoGameEnd("manual")
		replySumo(player.playerID, "Sumo stopping...")
	elseif argument == "scores lock" or argument == "scores unlock" then
		setSumoScoresLocked(player.playerID, argument == "scores lock")
	elseif argument == "referee" then
		for _, line in ipairs(sumoRefereeFindings()) do replySumo(player.playerID, line) end
	elseif argument == "carstats reset" then
		saveCarStats({})
		replySumo(player.playerID, "Car stats have been reset.")
	elseif argument == "carstats" then
		showSumoCarStats(player.playerID, class ~= "" and class or nil) -- current class, or all classes before the first round
	elseif string.find(argument, "^carstats %S") then
		showSumoCarStats(player.playerID, string.sub(argument, 10))
	end
	return 1
end

function SUMO(player, argument) --alias for sumo
	sumo(player, argument)
end

function sumoGameRunningLoop()
	if gameState.time < 0 then
		if gameState.time > gameState.randomVehicleStartWaitTime + 20 then 
			local playerCount = #getSumoPlayerNames(isInSumoRound)
			if not gameState.gameEnding and playerCount < playersNeededForGame then
				sumoGameEnd('manual')
			end
		end
	elseif gameState.time == 0 then
		sumoGameStarting()
	end
	if gameState.time < early.START_TIME and early.everyoneReady() then gameState.time = early.START_TIME end
	SumoMovers.tick(gameState.time)

	if gameState.time < -3 and gameState.time > -10 then
		local possibleSpawns = {}
		for ID,Player in pairs(MP.GetPlayers()) do
			if isInSumoRound(ID, Player) then
				if amountOfSpawnsOnArena and requestedArena and amountOfSpawnsOnArena[arena] then
					if #possibleSpawns == 0 then
						for i=1, amountOfSpawnsOnArena[arena] do
							table.insert(possibleSpawns, i) 
						end
					end
					possibleSpawns = randomizeArray(possibleSpawns)
					local chosenSpawn = rand(1,amountOfSpawnsOnArena[arena]) --chosenSpawn is the index so that we can remove it by index from possibleSpawns
					MP.TriggerClientEvent(ID, "teleportToSumoArena", "" .. tostring(possibleSpawns[chosenSpawn % #possibleSpawns + 1]))
					table.remove(possibleSpawns, chosenSpawn % #possibleSpawns + 1)
				else
					if not arena then requestedArena = "" end
					print("Warning! the amountOfSpawnsOnArena wasn't filled correctly " .. arena .. " " .. dump(amountOfSpawnsOnArena))
					MP.TriggerClientEvent(ID, "teleportToSumoArena", "" .. tostring(ID))
				end
			end
		end
	end

	if not gameState.gameEnding and gameState.playerCount == 0 then
		gameState.gameEnding = true
		gameState.endtime = gameState.time + 2
	end

	local aliveCount = 2 
	if gameState.gameRunning and not gameState.gameEnding and gameState.time > 0 then
		aliveCount = 0
		local playercount = 0
		alivePlayers = {}
		--print(dump(players))
		for playername,player in pairs(gameState.players) do
			playercount = playercount + 1
			-- print(dump(player))
			if not player.dead then
				aliveCount = aliveCount + 1
				table.insert(alivePlayers, playername)
			end
		end
		gameState.playerCount = playercount
		if gameState.time >= 5 and aliveCount <= MAX_ALIVE then
			sumoGameEnd("last alive")
		end
	end
	if not gameState.gameEnding and gameState.time == gameState.roundLength then
		sumoGameEnd("time")
	elseif gameState.gameEnding and gameState.time == gameState.endtime then
		gameState = {}
		gameState.players = {}
		gameState.gameRunning = false
		gameState.gameEnding = false
		gameState.gameEnded = true
		setSumoStage("idle")
		MP.TriggerClientEvent(-1, "onSumoGameEnd", "nil")
		MP.TriggerClientEvent(-1, "removeSumoPrefabs", "all")
	end
	if gameState.gameRunning then
		if gameState.time == gameState.safezoneEndTime then
			judgeSumoSafezone()
			for playername, explode in pairs(vehiclesToExplode) do
				if explode and gameState.pickToJoin and not gameState.players[playername] then -- sitting this round out with a car
					vehiclesToExplode[playername] = false
				elseif explode and refereeMode ~= "enforce" then
					MP.TriggerClientEvent(-1, "explodeSumoCar", playername)
					vehiclesToExplode[playername] = false
				end
			end
			MP.TriggerClientEvent(-1, "removeSumoPrefabs", "goal")
			if #alivePlayers > 0 then
				for i=1,#alivePlayers do
					if scoringSystem and not gameState.players[alivePlayers[i]].dead then -- the referee may just have exploded them
						if not gameState.players[alivePlayers[i]].survivedSafezones then gameState.players[alivePlayers[i]].survivedSafezones = 0 end
						if not gameState.players[alivePlayers[i]].roundScore then gameState.players[alivePlayers[i]].roundScore = 0 end
						gameState.players[alivePlayers[i]].survivedSafezones = gameState.players[alivePlayers[i]].survivedSafezones + 1
						gameState.players[alivePlayers[i]].roundScore = gameState.players[alivePlayers[i]].roundScore + 1
					end
				end
			end
			gameState.safezoneEndTime = gameState.time + gameState.safezoneLength
			spawnSumoGoal()
		end
		-- print("TEST: " .. tostring(randomVehicles) .. " and (" .. tostring(not waitingForVehiclesToSpawn) .. " or " .. tostring(gameState.time < randomVehicleStartWaitTime + 3) .. ")")
		if randomVehicles and (not waitingForVehiclesToSpawn or gameState.time < randomVehicleStartWaitTime + 3) then
			gameState.time = gameState.time + 1
		end
		if not randomVehicles then
			gameState.time = gameState.time + 1
		end
	end

	updateSumoClients()
end

function sumoTimer(playerID)
	if playerID ~= nil then return end -- timers pass nothing, so a client sent this event to speed up the clock
	checkSumoDataFiles()
	syncSumoPickToJoin()
	if randomVehicles and waitingForVehiclesToSpawn then
		vehicleSpawnWaitTime = vehicleSpawnWaitTime + 1
		if vehicleSpawnWaitTime > MAX_VEHICLE_SPAWN_WAIT_TIME then
			for name, _ in pairs(waitingForVehicleOf) do
				tooLateForRound[name] = true
				if gameState and gameState.players and gameState.players[name] then
					gameState.players[name] = "remove" -- sent below together with the new time: at a standing clock clients would spawn again
					sendSumoNews(name .. " took too long to spawn a vehicle and is out of this round")
				end
			end
			stopWaitingForVehicles()
		else
			sendSumoStatus({kind = "waiting", names = sortedKeys(waitingForVehicleOf), timeLeft = MAX_VEHICLE_SPAWN_WAIT_TIME - vehicleSpawnWaitTime})
		end
	end
	if gameState.gameRunning then
		sumoGameRunningLoop()
		--force stopping the game when there are less players than MAX_ALIVE:
		local aliveCount = 2 
		if gameState.gameRunning and not gameState.gameEnding and gameState.time > 0 then
			aliveCount = 0
			for playername,player in pairs(gameState.players) do
				if not player.dead then
					aliveCount = aliveCount + 1
				end
			end
			if gameState.time >= 5 and aliveCount == MAX_ALIVE then
				sumoGameEnd("last alive")
			end
		end
	elseif stage.name == "vehicleSelect" then
		tickSumoVehicleSelect()
	elseif SumoTestRunner.isRunning() then -- no automatic rounds during the tests
		SumoTestRunner.tick()
	elseif autoStart and MP.GetPlayerCount() >= playersNeededForGame then
		local playerCount = countSumoCandidates()
		if playerCount < playersNeededForGame then
			neededPlayers = playersNeededForGame - playerCount
			if stage.name == "arenaVote" then -- not enough players anymore, vote again once they are back
				autoStartTimer = 0
				setSumoStage("idle")
			end
			sendSumoStatus({kind = "players", needed = neededPlayers})
			return
		end
		if autoStartTimer == 0 and arenaVoting and not isSumoArena(fixedArena) and stage.name ~= "arenaVote" then
			startSumoArenaVote()
		end
		autoStartTimer = autoStartTimer + 1
		local waitTime = stage.name == "arenaVote" and ARENA_VOTE_TIME or AUTO_START_WAIT_TIME
		sendSumoStatus({kind = "nextRound", timeLeft = waitTime - autoStartTimer})
		if autoStartTimer >= waitTime then
			if stage.name == "arenaVote" then
				resolveSumoArenaVote()
			else
				selectNextArena()
			end
			beginSumoRound()
		elseif stage.name == "arenaVote" then
			updateSumoStage({timeLeft = waitTime - autoStartTimer})
		end
	elseif stage.name == "arenaVote" then -- auto mode was turned off or players left during the vote
		autoStartTimer = 0
		setSumoStage("idle")
	elseif autoStart then -- fewer players on the server than a round needs
		sendSumoStatus({kind = "players", needed = math.max(1, playersNeededForGame - countSumoCandidates())})
	end
end


function onUnload()

end

--called whenever a player is authenticated by the server for the first time.
function onPlayerFirstAuth(playerID)

end

--called whenever the player is authenticated by the server.
function onPlayerAuth(name)
	if bannedPlayers[name] == true then
		return "You are banned from this server"
	end
end

--called when a player begins loading
function onPlayerJoining(player)

end

--called whenever a player has fully joined the session
function onPlayerJoin(playerID)
	-- MP.TriggerClientEvent(-1, "requestSumoLevelName", "nil") --TODO: fix this when changing levels somehow - EDIT: is this even an issue anymore?
	local contents = loadSumoArenas()
	if not contents then return end
	MP.TriggerClientEvent(playerID, "clearSumoLeftovers", "nil")
	MP.TriggerClientEvent(playerID, "setSumoArenasData", Util.JsonMinify(contents))
	sendSumoArenaPictures(playerID)
	sendSumoCarPictures(playerID)
	if arena and gameState.gameRunning then
		sendSumoObstacles(playerID, arena)
		MP.TriggerClientEvent(playerID, "spawnSumoGoal", "art/goal" .. goalID .. ".prefab.json")
		if not gameState.gameEnding then -- only the countdown and who they can spectate: with the whole game state their game would apply the rules of the round to them
			local players = {}
			for name, player in pairs(gameState.players) do
				if type(player) == "table" then players[name] = {dead = player.dead == true} end
			end
			MP.TriggerClientEventJson(playerID, "watchSumoRound", {
				time = gameState.time,
				safezoneLength = gameState.safezoneLength,
				safezoneEndTime = gameState.safezoneEndTime,
				players = players
			})
		end
	end
	if blockConsole then
		MP.TriggerClientEvent(playerID, "blockConsole", "nil")
	end
	if not canUseSumoEditor(playerID) then -- configured admins keep the World Editor to edit arenas
		MP.TriggerClientEvent(playerID, "blockEditor", "nil")
	end
	sendSumoAdminStatus(playerID, false)
	MP.TriggerClientEvent(playerID, "setSumoLayout", "nil")
	sendSumoCrowns(-1) -- everyone needs the score of the new player
	sendSafezoneArrow(playerID)
	requestSumoStage(playerID)
end

--called whenever a player disconnects from the server
function onPlayerDisconnect(playerID)
	if playerID == testPlayerID then SumoTestRunner.stop("the admin running the tests left") end
	sendSumoCrowns(-1, nil, MP.GetPlayerName(playerID)) -- their crown goes to the next highest score
	gameState.players[MP.GetPlayerName(playerID)] = nil
	vehicleChoices[MP.GetPlayerName(playerID)] = nil
	if stage.picks and stage.picks[MP.GetPlayerName(playerID)] then
		stage.picks[MP.GetPlayerName(playerID)] = nil
		updateSumoStage({picks = stage.picks})
	end
	playerJoinsNextRound[MP.GetPlayerName(playerID)] = nil
	stopWaitingForVehicleOf(MP.GetPlayerName(playerID))
end

--called whenever a player sends a chat message
function onChatMessage(playerID, playerName, chatMessage)
	local adminLogin = string.match(chatMessage, "^/[sS][uU][mM][oO] (admin.*)$")
	if adminLogin and (adminLogin == "admin" or string.find(adminLogin, "^admin ")) then -- works even with chat commands off, and the password never reaches the chat
		runChatCommand(sumoAdminLogin, playerID, string.sub(adminLogin, 7, 10000))
		return 1
	end
	if not commandsAllowed and not isSumoAdmin(playerID) then return end -- configured admins keep their chat commands
	local player = {}
	player.playerID = playerID
	-- print("onChatMessage( " .. dump(player) .. ", " .. chatMessage .. ")")
	if string.find(chatMessage, "/sumo ") then
		chatMessage = string.gsub(chatMessage, "/sumo ", "")
		runChatCommand(sumo, player, chatMessage)
		return 1
	elseif string.find(chatMessage, "/SUMO ") then
		chatMessage = string.gsub(chatMessage, "/SUMO ", "")
		runChatCommand(sumo, player, chatMessage)
		return 1
	end
end

function postVehicleSpawn(spawnConfirmed, playerID, vehID, data)
	if not spawnConfirmed then return end

end

--called whenever a player spawns a vehicle.
function onVehicleSpawn(playerID, vehID, data)
	if SumoMovers.isPart(data) then -- a client could not hide it from BeamMP, probably because of a BeamMP update
		if SumoMovers.report(tostring(MP.GetPlayerName(playerID)), MP.GetPlayerCount()) then
			print("A moving arena part arrived as a car of " .. tostring(MP.GetPlayerName(playerID)) .. ": arenas with moving parts are off until the server restarts")
			for ID in pairs(MP.GetPlayers()) do
				if isSumoAdmin(ID) then replySumo(ID, "This BeamMP version can't handle moving arena parts, those arenas are off until the server restarts.", "error") end
			end
			if gameState.gameRunning and not gameState.gameEnding and readSumoMovers(arena) then sumoGameEnd("manual") end
		end
		return 1
	end
	if (not randomVehicles and gameState and gameState.gameRunning) 
		or (randomVehicles and gameState and gameState.gameRunning and gameState.time and gameState.randomVehicleStartWaitTime 
		and gameState.time > (gameState.randomVehicleStartWaitTime + 20)) then -- 20 seconds to allow slower PC's to spawn a car
		if isSumoPickToJoin() then
			replySumo(playerID, "You can't spawn during a round, pick a car before the next round to join.", "error")
		else
			replySumo(playerID, "You can't spawn during a round, press \'ctrl+s\' and check join next round.", "error")
		end
		return 1
	end	
	if gameState.gameRunning and tooLateForRound[MP.GetPlayerName(playerID)] then
		replySumo(playerID, "Your car took too long to load, you can join the next round.", "error")
		return 1
	end
	if autoStart and not SumoTestRunner.isRunning() then
		local playerCount = countSumoCandidates()
		neededPlayers = playersNeededForGame - playerCount
		if neededPlayers < 0 then
			neededPlayers = 0
		end
	end
	if refereeRejectsSpawn(playerID, data) then return 1 end
	if not tostring(data):find('"jbm":"unicycle"', 1, true) then stopWaitingForVehicleOf(MP.GetPlayerName(playerID)) end
end

--called whenever a player applies their vehicle edits.
function onVehicleEdited(playerID, vehID,  data)
	local name = MP.GetPlayerName(playerID)
	local player = gameState.gameRunning and not gameState.gameEnding and (gameState.time or 0) > 0 and gameState.players[name]
	if refereeMode == "off" or not player or player.dead then return end
	-- with random vehicles the edit is compared with the config they got: a new paint is fine, bigger wheels are not
	local diffs = player.chosenConfig and SumoReferee.configDiff(player.chosenConfig, decodeJson(tostring(data):match("{.*}")))
	if diffs and #diffs == 0 then return end
	refereeLog(name, "edited", diffs and ("changed their car during the round: " .. table.concat(diffs, ", "))
		or "changed the parts of their car during the round")
	if refereeMode == "enforce" then
		killSumoPlayer(name, "changed the parts of their car")
		return 1 -- BeamMP removes a car when its edit is refused
	end
end

--called whenever a player resets their vehicle, holding insert spams this function.
function onVehicleReset(playerID, vehID, data)

end

--called whenever a vehicle is deleted
function onVehicleDeleted(playerID, vehID,  source)

end

--whenever a message is sent to the Rcon
function onRconCommand(playerID, message, password, prefix)

end

--whenever a new client interacts with the RCON
function onNewRconClient(client)

end

--called when the server is stopped through the stopServer() function
function onStopServer()

end

function requestSumoGameState(localPlayerID)
	-- if levelName == "" then MP.TriggerClientEvent(-1, "requestSumoLevelName", "nil") end
	-- if levels == {} then MP.TriggerClientEvent(-1, "requestSumoLevels", "nil") end
	if arena == "" then onSumoArenaChange() end
	MP.TriggerClientEventJson(localPlayerID, "receiveSumoGameState", gameState)
end

-- function onSumoGoal(playerID)
--	MP.TriggerClientEvent(-1, "removeSumoPrefabs", "goal")
--	MP.TriggerClientEvent(playerID, "onScore", "nil")
--	updateSumoClients()
--	spawnSumoGoal()
-- end

-- function setSumoLevels(playerID, data)
--	levels = {}
--	for name in data:gmatch("%S+") do 
--		table.insert(levels, name) 
--	end
-- end
-- Players can only report about themselves: the name is the one the server knows, not the one in the event
function onSumoPlayerExplode(playerID)
	local playerName = MP.GetPlayerName(playerID)
	local player = gameState and gameState.players and gameState.players[playerName]
	if not player or player.dead then return end
	print(playerName .. " is out after " .. tostring(gameState.time) .. "s")
	player.diedAt = gameState.time -- for the car stats survival time
	player.dead = true
	local state = refereeStates[playerName]
	if state and not state.exploded then state.confirmDeath = true end -- sumoRefereeTick looks whether they really fell
end

function markSumoVehicleToExplode(playerID)
	vehiclesToExplode["" .. MP.GetPlayerName(playerID)] = true
end

function unmarkSumoVehicleToExplode(playerID)
	vehiclesToExplode["" .. MP.GetPlayerName(playerID)] = false
end

-- Referee: applies the verdicts of SumoReferee.lua ----------------------------------------------------

function refereeLog(name, key, text) -- key: every kind of message is printed once per player per round
	local state = refereeStates[name]
	if state then
		state.logged = state.logged or {}
		if state.logged[key] then return end
		state.logged[key] = true
	end
	print("[referee " .. refereeMode .. "] " .. tostring(gameState.time) .. "s " .. name .. " " .. text)
	table.insert(refereeCheats.findings, tostring(gameState.time) .. "s " .. name .. " (" .. key .. "): " .. text)
end

function startSumoReferee() -- a new round starts in arena
	refereeStates = {}
	refereeCheats.round, refereeCheats.findings = {}, {}
	if refereeMode ~= "off" then MP.TriggerClientEvent(-1, "setSumoWitness", "on") end
	vehiclesToExplode = {}
	local objects = {}
	for line in (readSumoObstacles(arena) or ""):gmatch("[^\r\n]+") do
		if line:find("outOfBoundTrigger", 1, true) then
			local object = decodeJson(line)
			if object then table.insert(objects, object) end
		end
	end
	refereeBounds = SumoReferee.bounds(objects, arenaData[arena] and arenaData[arena].goals)
	if refereeMode ~= "off" and #refereeBounds == 0 then
		print("[referee " .. refereeMode .. "] arena " .. arena .. " has no outOfBoundTrigger, only its safezones are checked")
	end
end

function killSumoPlayer(name, reason) -- the referee takes a player out of the round
	local player = gameState.players[name]
	if not player or player.dead then return end
	player.dead = true
	player.diedAt = gameState.time
	if refereeStates[name] then refereeStates[name].exploded = true end
	print("[referee " .. refereeMode .. "] " .. tostring(gameState.time) .. "s " .. name .. " is out: " .. reason)
	MP.TriggerClientEvent(-1, "explodeSumoCar", name)
end

local function findSumoCar(playerID, state) -- keeps following the car they started with, so a second car doesn't help
	local vehicles = MP.GetPlayerVehicles(playerID) or {}
	if state.vehID then return vehicles[state.vehID] ~= nil end
	for vehID, data in pairs(vehicles) do
		if not data:find('"jbm":"unicycle"', 1, true) and (not state.vehID or vehID < state.vehID) then state.vehID = vehID end
	end
	return state.vehID ~= nil
end

function sumoRefereeTick(clientID)
	if clientID ~= nil then return end -- sent by a client, timers pass nothing
	if refereeMode == "off" or not gameState.gameRunning or (gameState.time or 0) <= 0 then return end
	local moving = {} -- living cars with a new position, for SumoReferee.driveThroughs
	for playerID, name in pairs(MP.GetPlayers() or {}) do
		local player = gameState.players[name]
		-- once the round is ending only the last death still has to be confirmed
		if player and (not gameState.gameEnding or refereeStates[name] and refereeStates[name].confirmDeath) then
			local state = refereeStates[name] or {}
			refereeStates[name] = state
			local hasCar = findSumoCar(playerID, state)
			local position = hasCar and SumoReferee.readPosition((MP.GetPositionRaw(playerID, state.vehID))) or nil
			local previous, waited = state.pos, (state.frozen or 0) + 1
			local reason, jump = SumoReferee.check(state, hasCar, position, refereeBounds)
			if jump then refereeLog(name, "jump", "moved at " .. floor(jump) .. " m/s, that is probably a teleport") end
			if position and state.pos == position and not jump and not player.dead and not reason then
				checkSumoMotion(name, player, state, position, waited * SumoReferee.CHECK_INTERVAL)
				moving[name] = {prev = previous, pos = position}
			end
			if state.confirmDeath then
				local result = SumoReferee.confirmDeath(state)
				if result then state.confirmDeath = nil end
				if result == "unseen" and not SumoMovers.canCrush(state.pos or {}) then
					local p = state.pos or {}
					refereeLog(name, "early death", string.format("reported their own death, but the server didn't see them out of bounds (car %.1f %.1f %.1f)",
						p.x or 0, p.y or 0, p.z or 0))
				end
			end
			if player.dead then
				if position and SumoMovers.canPush(position) then
					state.deadDriving = 0
				elseif SumoReferee.isDrivingWhileDead(state) then
					refereeLog(name, "dead driving", "keeps driving after dying")
					if refereeMode == "enforce" then MP.RemoveVehicle(playerID, state.vehID) end
				end
			elseif reason and (refereeMode == "enforce" or reason == "no car") then
				-- a missing car counts in log mode too: the server is sure about it, and no client would ever report it,
				-- so the player would score until the end of the round
				killSumoPlayer(name, reason)
			elseif reason then
				state.unreported = (state.unreported or 0) + 1
				if state.unreported == 12 then -- 3 seconds for the client to report it
					refereeLog(name, reason, "should be out (" .. reason .. "), but their client didn't report it")
				end
			else
				state.unreported = 0
			end
		end
	end
	for _, found in ipairs(SumoReferee.driveThroughs(refereeCheats.round, moving)) do
		refereeLog(found.suspect, "drove through", string.format("drove through %s at %d m/s without either of them bouncing off, collisions off?",
			found.other, floor(found.speed)))
	end
end

-- Cheat checks ---------------------------------------------------------------------------------------------------------

function loadRefereeStats()
	if not refereeCheats.stats then
		local file = io.open(SUMO_SERVER_DATA_PATH .. "refereeStats.json", "r")
		local data = file and decodeJson(file:read("*a"))
		if file then file:close() end
		refereeCheats.stats = type(data) == "table" and data or {}
	end
	return refereeCheats.stats
end

-- The car class a player got this round, nil outside a round (for SumoMemeBoost.lua)
function sumoPlayerCarClass(playerID)
	local player = gameState.gameRunning and gameState.players[MP.GetPlayerName(playerID) or ""]
	return player and player.carClass or nil
end

function checkSumoMotion(name, player, state, position, dt)
	local classStats = loadRefereeStats().classes
	local class = player.carClass or "any"
	local limits = SumoReferee.limits(classStats, class)
	local fast, boost = SumoReferee.motion(state, position, dt, limits)
	if fast then
		refereeLog(name, "too fast", string.format("reached %d m/s (%d km/h), the fastest normal for %s is %d m/s%s", floor(fast),
			floor(fast * 3.6), class, floor(limits.topSpeed), limits.learned and "" or " (fixed limit)"))
	end
	if boost then
		refereeLog(name, "endless boost", string.format("accelerated hard for %.1f s straight, the longest boost is %.1f s%s",
			boost, limits.boostSeconds, limits.learned and "" or " (fixed limit)"))
	end
end

-- Adds the top speed, longest boost and box size of every player the referee had nothing to say about
function learnRefereeStats(reason)
	if refereeMode == "off" or (reason ~= "time" and reason ~= "last alive") then return end
	local stats = loadRefereeStats()
	stats.classes = type(stats.classes) == "table" and stats.classes or {}
	stats.sizes = type(stats.sizes) == "table" and stats.sizes or {}
	local changed = false
	for name, player in pairs(gameState.players or {}) do
		local state = refereeStates[name]
		if state and not next(state.logged or {}) then
			if state.topSpeed then
				SumoReferee.learn(stats.classes, player.carClass or "any", state.topSpeed, state.longestBoost)
				changed = true
			end
			local volume = player.chosenConfigPath and SumoReferee.reportedVolume(refereeCheats.round, name)
			if volume then
				local old = tonumber(stats.sizes[player.chosenConfigPath])
				stats.sizes[player.chosenConfigPath] = old and (old + volume) / 2 or volume
				changed = true
			end
		end
	end
	if not changed then return end
	local file = io.open(SUMO_SERVER_DATA_PATH .. "refereeStats.json", "w")
	if not file then return end
	file:write(Util.JsonPrettify(Util.JsonEncode(stats)))
	file:close()
end

-- Reports of the Sumo client (SumoWitness.lua) about the cars of other players. Nobody can report about themselves,
-- and a report only counts once SumoReferee.WITNESSES different players sent it.
-- data: {"kind": "ghost", "target": name} (hit it and it didn't move) or {"kind": "size", "target": name, "size": [x, y, z]}
function sumoWitness(playerID, data)
	local reporter = MP.GetPlayerName(playerID)
	local report = decodeJson(data)
	if refereeMode == "off" or not gameState.gameRunning or gameState.gameEnding or type(report) ~= "table" then return end
	local target = type(report.target) == "string" and gameState.players[report.target] and report.target
	if not target or gameState.players[target].dead or not reporter then return end
	refereeStates[target] = refereeStates[target] or {} -- so refereeLog prints each finding once
	if report.kind == "ghost" then
		local count = SumoReferee.witness(refereeCheats.round, "ghost", reporter, target)
		if count >= SumoReferee.WITNESSES then
			refereeLog(target, "ghost", "was hit by " .. count .. " players without moving, collisions off?")
		end
	elseif report.kind == "size" and SumoReferee.volume(report.size) then
		SumoReferee.witness(refereeCheats.round, "size", reporter, target, report.size)
		local player, others = gameState.players[target], {}
		for name, other in pairs(gameState.players) do
			if other.carClass == player.carClass then table.insert(others, name) end
		end
		local sizes = loadRefereeStats().sizes
		local normal = SumoReferee.normalVolume(refereeCheats.round, type(sizes) == "table" and sizes[player.chosenConfigPath or ""], others)
		local factor = SumoReferee.bigCar(refereeCheats.round, target, normal)
		if factor then
			refereeLog(target, "big car", string.format("looks %.1fx as big as a normal %s to other players (%.1f m3 against %.1f m3)",
				factor, player.chosenConfigPath and SumoCarStats.displayName(player.chosenConfigPath) or "car", factor * normal, normal))
		end
	end
end

-- What the referee printed this round, for /sumo referee and the server console ("sumo referee")
function sumoRefereeFindings()
	if #refereeCheats.findings == 0 then return {"The referee found nothing this round (mode " .. refereeMode .. ")."} end
	local lines = {"Referee findings this round (kick from the console with: kick <name>):"}
	for _, line in ipairs(refereeCheats.findings) do table.insert(lines, line) end
	return lines
end

function onSumoConsoleInput(input)
	if input == "sumo referee" then return table.concat(sumoRefereeFindings(), "\n") end
end

function judgeSumoSafezone() -- the safezone timer ran out
	if refereeMode == "off" then return end
	local agreed, differed = 0, 0
	for name, player in pairs(gameState.players) do
		if not player.dead then
			local state = refereeStates[name]
			local verdict = SumoReferee.zoneVerdict(state, refereeZone)
			local marked = vehiclesToExplode[name] == true
			if (verdict == "outside" and not marked) or (verdict == "inside" and marked) then
				differed = differed + 1
				local p = state.pos
				print(string.format("[referee %s] %ss %s is %s the safezone, but their client says %s (car %.1f %.1f %.1f, zone %.1f %.1f %.1f)",
					refereeMode, tostring(gameState.time), name, verdict, marked and "outside" or "inside",
					p.x, p.y, p.z, refereeZone.x, refereeZone.y, refereeZone.z))
			else
				agreed = agreed + 1
			end
			if refereeMode == "enforce" then
				if verdict == "outside" then killSumoPlayer(name, "outside the safezone") end
			elseif marked and state then
				state.exploded = true
			end
		end
	end
	if differed > 0 then print("[referee " .. refereeMode .. "] safezone in " .. arena .. ": agreed with " .. agreed .. " client(s), differed from " .. differed) end
end

-- With random vehicles everyone has to spawn the car they got. The whole config is compared (SumoReferee.configDiff),
-- in enforce mode a different model or var is refused. Parts are only logged: the game fills in and renames parts.
function refereeRejectsSpawn(playerID, data)
	if refereeMode == "off" or not randomVehicles or not gameState.gameRunning then return false end
	local name = MP.GetPlayerName(playerID)
	local config = gameState.players[name] and gameState.players[name].chosenConfig
	local spawned = decodeJson(tostring(data):match("{.*}"))
	if not config or not spawned or spawned.jbm == "unicycle" then return false end
	local diffs, certain = SumoReferee.configDiff(config, spawned)
	if not diffs or #diffs == 0 then return false end
	refereeLog(name, "wrong car", "spawned " .. table.concat(diffs, ", "))
	return refereeMode == "enforce" and certain -- parts alone could also be renamed by a game update
end

function isSumoArena(name)
	for _, arenaName in pairs(arenaNames) do
		if arenaName == name then return true end
	end
	return false
end

-- the arena an admin picked, or a random one when none was picked (or when it is gone, like after a map change)
function selectNextArena()
	if isSumoArena(fixedArena) then
		requestedArena = fixedArena
		onSumoArenaChange()
	else
		selectRandomArena()
	end
end

function selectRandomArena()
	for i = #possibleArenas, 1, -1 do -- drop arenas that were disabled since the list was made
		if disabledArenas[possibleArenas[i]] then table.remove(possibleArenas, i) end
	end
	if #possibleArenas == 0 then
		for k,name in pairs(getEnabledArenaNames()) do
			table.insert(possibleArenas, name)
		end 
	end
	possibleArenas = randomizeArray(possibleArenas)
	if next(possibleArenas) ~= nil then
		-- math.random(#arenaNames) will generate a random index in the range of the arenaNames table
		local chosenIndex = math.random(1,#possibleArenas)
		requestedArena = possibleArenas[chosenIndex]
		table.remove(possibleArenas, chosenIndex)
	end
	onSumoArenaChange()
end

-- settings.json keys that the admin menu can edit, and the environment variables that win over them
local SETTINGS = {
	{key = "autoStart", type = "boolean", env = "SUMO_AUTO_START"},
	{key = "chatCommands", type = "boolean", env = "SUMO_CHAT_COMMANDS"},
	{key = "blockConsole", type = "boolean", env = "SUMO_BLOCK_CONSOLE"},
	{key = "blockEditor", type = "boolean", env = "SUMO_BLOCK_EDITOR"},
	{key = "safezoneEndAlarm", type = "boolean", env = "SUMO_SAFE_ZONE_END_ALARM"},
	{key = "safezoneArrow", type = "boolean"},
	{key = "randomVehicles", type = "boolean", env = "SUMO_RANDOM_VEHICLES"},
	{key = "vehicleSelection", type = "boolean", env = "SUMO_VEHICLE_SELECTION"},
	{key = "vehicleSelectionTime", type = "number", env = "SUMO_VEHICLE_SELECTION_TIME", min = 5, max = 120},
	{key = "arenaVoting", type = "boolean", env = "SUMO_ARENA_VOTING"},
	{key = "arenaVoteOptions", type = "number", env = "SUMO_ARENA_VOTE_OPTIONS", min = 2, max = 10},
	{key = "playersNeededForGame", type = "number", env = "SUMO_PLAYER_NEEDED_FOR_GAME", min = 1, max = 64},
	{key = "referee", type = "choice", env = "SUMO_REFEREE", choices = REFEREE_MODES},
	{key = "admins", type = "names"},
	{key = "adminPassword", type = "string", env = "SUMO_ADMIN_PASSWORD"},
}

-- the value of a setting's environment variable when it overrides settings.json, otherwise nil
-- (true/false settings are only overridden by "true", like before)
local function settingFromEnv(setting)
	local value = setting.env and os.getenv(setting.env)
	if value == nil then return nil end
	if setting.type == "boolean" then return value:lower() == "true" or nil end
	if setting.type == "number" then return tonumber(value) end
	return value
end

local function applySettings(data)
	local function get(key)
		for _, setting in ipairs(SETTINGS) do
			if setting.key == key then
				local fromEnv = settingFromEnv(setting)
				if fromEnv ~= nil then return fromEnv end
			end
		end
		return data[key]
	end
	autoStart = get("autoStart") == true
	commandsAllowed = get("chatCommands") == true
	safezoneEndAlarm = get("safezoneEndAlarm") == true
	safezoneArrow = get("safezoneArrow") ~= false -- on when an older settings.json does not have it
	randomVehicles = get("randomVehicles") == true
	playersNeededForGame = tonumber(get("playersNeededForGame")) or playersNeededForGame
	blockConsole = get("blockConsole") == true
	blockEditor = get("blockEditor") == true
	vehicleSelection = get("vehicleSelection") == true
	vehicleSelectionTime = tonumber(get("vehicleSelectionTime")) or vehicleSelectionTime
	arenaVoting = get("arenaVoting") == true
	arenaVoteOptionCount = tonumber(get("arenaVoteOptions")) or arenaVoteOptionCount
	refereeMode = REFEREE_MODES[get("referee")] and get("referee") or "log"
	sumoAdmins = {}
	for _, name in ipairs(type(data["admins"]) == "table" and data["admins"] or {}) do table.insert(sumoAdmins, tostring(name)) end
	for _, name in ipairs(type(data["arenaEditors"]) == "table" and data["arenaEditors"] or {}) do table.insert(sumoAdmins, tostring(name)) end -- older name of "admins"
	adminPassword = tostring(get("adminPassword") or "")
	if os.getenv("SUMO_CROWNS") then crowns = os.getenv("SUMO_CROWNS"):lower() == "true" else crowns = data["crowns"] ~= false end
end

-- (re)reads settings.json, returns false when it is missing or not valid JSON (the settings that were loaded stay)
function loadSettings()
	local contents = readDataFile("settings.json")
	settingsFileContents = contents
	local data = decodeJson(contents)
	if data then
		applySettings(data)
	elseif contents then
		print("settings.json is not valid JSON, keeping the settings that were loaded before")
	else
		print("Cannot open file: " .. SUMO_SERVER_DATA_PATH .. "settings.json")
	end
	readAllowedConfigs() -- also without random vehicles, the admin menu shows and edits the classes
	readDisabled()
	readClassSettings()
	return data ~= nil
end

-- the settings as the admin menu shows them, plus which ones an environment variable decides
local function sumoSettingsForMenu()
	local admins = {}
	for _, name in ipairs(sumoAdmins) do table.insert(admins, name) end
	local fromEnv = {}
	for _, setting in ipairs(SETTINGS) do
		if settingFromEnv(setting) ~= nil then fromEnv[setting.key] = true end
	end
	return {
		autoStart = autoStart == true,
		chatCommands = commandsAllowed == true,
		blockConsole = blockConsole == true,
		blockEditor = blockEditor == true,
		safezoneEndAlarm = safezoneEndAlarm == true,
		safezoneArrow = safezoneArrow == true,
		randomVehicles = randomVehicles == true,
		vehicleSelection = vehicleSelection == true,
		vehicleSelectionTime = vehicleSelectionTime,
		arenaVoting = arenaVoting == true,
		arenaVoteOptions = arenaVoteOptionCount,
		playersNeededForGame = playersNeededForGame,
		referee = refereeMode,
		admins = admins,
		adminPassword = adminPassword,
	}, fromEnv
end

-- tells every player what the new settings mean for them: admin or not, World Editor and console blocked or not
local function onSumoSettingsChanged()
	for playerID, _ in pairs(MP.GetPlayers() or {}) do
		if blockConsole then MP.TriggerClientEvent(playerID, "blockConsole", "nil") end
		if not canUseSumoEditor(playerID) then MP.TriggerClientEvent(playerID, "blockEditor", "nil") end
		sendSumoAdminStatus(playerID, false)
		requestSumoAdminState(playerID)
	end
	sendSumoCrowns(-1) -- "crowns" may have changed
	sendSafezoneArrow(-1)
end

-- Hot reload: called every second by sumoTimer, reads the Data files every DATA_FILE_CHECK_INTERVAL seconds
-- and applies the ones whose contents changed (edited by hand, or by another server sharing the folder).
function checkSumoDataFiles()
	dataFileCheckTimer = dataFileCheckTimer + 1
	if dataFileCheckTimer < DATA_FILE_CHECK_INTERVAL then return end
	dataFileCheckTimer = 0

	local contents = readDataFile("settings.json")
	if contents and contents ~= settingsFileContents then
		if loadSettings() then
			print("settings.json changed, reloaded the settings")
			onSumoSettingsChanged()
		end
	end

	contents = readDataFile("allowedConfigs.json")
	if contents and contents ~= allowedConfigsFileContents then
		readAllowedConfigs()
		print("allowedConfigs.json changed, reloaded the vehicle classes")
		if fixedClass ~= "" and not (allowedConfigs[fixedClass] and #allowedConfigs[fixedClass] > 0) then fixedClass = "" end
		sendSumoCarPictures(-1)
		for playerID, _ in pairs(MP.GetPlayers() or {}) do requestSumoAdminState(playerID) end
	end

	contents = readDataFile("arenas.json")
	if contents and contents ~= arenasFileContents then
		local before = lastValidArenasContents
		broadcastSumoArenas()
		if lastValidArenasContents ~= before then
			print("arenas.json changed, sent the arenas to everyone")
			for playerID, _ in pairs(MP.GetPlayers() or {}) do requestSumoAdminState(playerID) end
		end
	end
end

local function cleanSettingValue(setting, value) -- the value to save, or nil when it is invalid
	if setting.type == "boolean" then
		if type(value) == "boolean" then return value end
	elseif setting.type == "number" then
		value = tonumber(value)
		if value then return math.max(setting.min, math.min(setting.max, math.floor(value))) end
	elseif setting.type == "string" then
		if type(value) == "string" and #value <= 100 then return value end
	elseif setting.type == "choice" then
		if setting.choices[value] then return value end
	elseif setting.type == "names" then
		if type(value) ~= "table" then return nil end
		local names, seen = {}, {}
		for _, name in ipairs(value) do
			if type(name) == "string" then
				name = name:gsub("^%s+", ""):gsub("%s+$", "")
				if name ~= "" and #name <= 64 and not seen[name] then
					seen[name] = true
					table.insert(names, name)
				end
			end
		end
		return names
	end
	return nil
end

-- data: settings.json keys and their new values, from the admin menu's Settings tab
function sumoSaveSettings(playerID, data)
	if not isSumoAdmin(playerID) then
		replySumo(playerID, "Only admins can change the settings.", "error")
		sendSumoAdminStatus(playerID, false)
		return
	end
	local changes = decodeJson(data)
	if not changes then return end
	local oldContents = readDataFile("settings.json")
	local settings = decodeJson(oldContents) or {} -- keeps keys the menu doesn't know about
	local changed = {}
	for _, setting in ipairs(SETTINGS) do
		if changes[setting.key] ~= nil then
			local value = cleanSettingValue(setting, changes[setting.key])
			if value == nil then
				replySumo(playerID, "Saving the settings failed: invalid value for " .. setting.key .. ".", "error")
				return
			end
			table.insert(changed, setting.key)
			settings[setting.key] = value
		end
	end
	if changes.admins ~= nil then settings.arenaEditors = nil end -- merged into admins
	local function write(contents)
		local file = io.open(SUMO_SERVER_DATA_PATH .. "settings.json", "w")
		if not file then return false end
		file:write(contents)
		file:close()
		return true
	end
	if not write(Util.JsonPrettify(Util.JsonEncode(settings))) then
		replySumo(playerID, "Couldn't write settings.json on the server.", "error")
		return
	end
	loadSettings()
	if not isSumoAdmin(playerID) then -- don't let an admin lock themselves out
		if oldContents then write(oldContents) end
		loadSettings()
		replySumo(playerID, "Not saved: with these settings you would no longer be an admin. Keep your name in the admins list.", "error")
		requestSumoAdminState(playerID)
		return
	end
	local name = MP.GetPlayerName(playerID)
	print(name .. " changed the settings: " .. table.concat(changed, ", "))
	replySumo(playerID, "Saved the settings, they apply right away.")
	onSumoSettingsChanged()
end

function aqcuireFileLock(lockFileName) --blocking
	local path = SUMO_SERVER_DATA_PATH .. lockFileName
	if lockFileName == "scores.json" and SCORE_FOLDER_OVERWRITE then 
		path = SCORE_FOLDER_OVERWRITE .. lockFileName
	end	
	local initialFileLock = io.open(path, 'r')
	local waitingForLock = false
	if initialFileLock then
		waitingForLock = true
		initialFileLock:close()
	end
	while(waitingForLock) do -- block while another process is accessing the file
		print(lockFileName .. ' is locked by another process')
		fileLock = io.open(path, 'r')
		if fileLock then
			fileLock:close()
			local timeNow = os.time()
			while(os.time() - timeNow < 3) do end -- wait three seconds to lower the chance of two threads waiting and thinking they aqcuired the lock at the same time
		else
			waitingForLock = false
			print(lockFileName .. ' is free again')
		end
	end		
	local newFileLock = io.open(path, 'w')
	if not newFileLock then print("Could not make " .. path) return end
	newFileLock:write('locked')
	newFileLock:close()
end

function releaseFileLock(lockFileName)
	local path = SUMO_SERVER_DATA_PATH .. lockFileName
	if lockFileName == "scores.json" and SCORE_FOLDER_OVERWRITE then 
		path = SCORE_FOLDER_OVERWRITE .. lockFileName
	end
  os.remove(path)
  print(lockFileName .. ' is released')
end

function loadScores()
	aqcuireFileLock(SCORES_LOCK_FILE)
	local file
	if SCORE_FOLDER_OVERWRITE == "" then
		file = io.open(SUMO_SERVER_DATA_PATH .. "scores.json", "r")
	else
		file = io.open(SCORE_FOLDER_OVERWRITE .. "scores.json", "r")
	end
  if file then
    local content = file:read("*all")
    file:close()
		if not content then content = "{}" end
    local data = Util.JsonDecode(content)
		if data then
			return data
		end
  else
    print("Cannot open file:", path)
  end
	return {}
end

local CAR_STATS_FILE = "carStats.json"
CAR_STATS_MIN_ROUNDS = 5 -- a car needs this many rounds before it can rank above cars with fewer rounds

function loadCarStats()
	local file = io.open(SUMO_SERVER_DATA_PATH .. CAR_STATS_FILE, "r")
	if not file then return {} end
	local content = file:read("*all")
	file:close()
	if not content or content == "" then return {} end
	local data = Util.JsonDecode(content)
	if type(data) ~= "table" then return {} end
	return data
end

function saveCarStats(stats)
	local file = io.open(SUMO_SERVER_DATA_PATH .. CAR_STATS_FILE, "w")
	if not file then
		print("Cannot open file:", SUMO_SERVER_DATA_PATH .. CAR_STATS_FILE)
		return
	end
	file:write(Util.JsonPrettify(Util.JsonEncode(stats)))
	file:close()
end

function saveScores(totalScore) -- reads the scores.json file and adds the new scores to it
	local file
	if SCORE_FOLDER_OVERWRITE == "" then
		file = io.open(SUMO_SERVER_DATA_PATH .. "scores.json", "w")
	else
		file = io.open(SCORE_FOLDER_OVERWRITE .. "scores.json", "w")
	end
  if file then
		file:write(Util.JsonPrettify(Util.JsonEncode(totalScore)))
		file:close()
  else
    print("Cannot open file:", SUMO_SERVER_DATA_PATH .. "scores.json")
  end
	releaseFileLock(SCORES_LOCK_FILE)
end

function syncBannedPlayers()
	aqcuireFileLock(BANNED_PLAYERS_LOCK_FILE)
	local data = {}
	local path = SUMO_SERVER_DATA_PATH .. "bannedPlayers.json"
	local file = io.open(path, "r")
	if file == nil then 
		releaseFileLock(BANNED_PLAYERS_LOCK_FILE)
		return
	end
	local content = file:read("*all")
	file:close()
	if not content then content = "{}" end
	data = Util.JsonDecode(content)
	if data then
		for k,v in pairs(data) do
			if v == true then
				bannedPlayers[k] = v
			end
		end
		for k,v in pairs(bannedPlayers) do
			if v == true then
				data[k] = v
			end
		end
	end
	file = io.open(path, "w")
	if file then
		file:write(Util.JsonPrettify(Util.JsonEncode(content)))
		file:close()
	end
	releaseFileLock(BANNED_PLAYERS_LOCK_FILE)
end

function sumoSaveArena(playerID, data)
	if not canEditSumoArenas(playerID) then return end
	local jsonTable = {}
	local file = io.open(SUMO_SERVER_DATA_PATH .. "arenas.json", "r")
	if file then
		jsonTable = Util.JsonDecode(file:read("*a")) or {}
		file:close()
	end
	data = Util.JsonDecode(data)
	if not data or not isValidArenaName(data.name) then
		replySumo(playerID, "Arena names can only contain letters, numbers, - and _.", "error")
		return
	end
	local arenaName = data.name
	data.name = nil
	data.safezoneTime = jsonTable[arenaName] and jsonTable[arenaName].safezoneTime -- set separately, see setSumoSafezoneTime
	data.environment = jsonTable[arenaName] and jsonTable[arenaName].environment -- set separately, see sumoSaveArenaEnvironment
	data.motion = jsonTable[arenaName] and jsonTable[arenaName].motion -- set separately, see sumoSaveArenaMotion
	data.name = jsonTable[arenaName] and jsonTable[arenaName].name -- the name players see, set separately, see sumoSaveArenaName
	jsonTable[arenaName] = data
	file = io.open(SUMO_SERVER_DATA_PATH .. "arenas.json", "w")
	if not file then
		replySumo(playerID, "Couldn't write arenas.json on the server.", "error")
		return
	end
	file:write(Util.JsonPrettify(Util.JsonEncode(jsonTable)))
	file:close()
	broadcastSumoArenas() -- push the new goals and spawns to everyone right away
	replySumo(playerID, "Saved goals and spawns of arena " .. arenaName .. ".")
	retakeSumoArenaPicture(playerID, arenaName)
end

-- Arena pictures: taken by the game of an admin, shown to everyone in the arena vote (see SumoArenaPictures.lua)
function sendSumoArenaPictures(playerID) -- only which pictures there are, players request the ones they don't have
	MP.TriggerClientEvent(playerID, "setSumoArenaPictures", Util.JsonEncode(SumoArenaPictures.versions(SUMO_SERVER_DATA_PATH, arenaNames)))
end

function requestSumoArenaPicture(playerID, arenaName)
	if not isValidArenaName(arenaName) or not arenaData[arenaName] then return end
	local picture = SumoArenaPictures.get(SUMO_SERVER_DATA_PATH, arenaName)
	MP.TriggerClientEvent(playerID, "setSumoArenaPicture", Util.JsonEncode({
		arena = arenaName,
		version = picture and picture.version or "",
		data = picture and picture.base64 or ""
	}))
end

function requestSumoPictureObstacles(playerID, arenaName) -- an admin is about to take a picture of this arena
	if not canEditSumoArenas(playerID) or gameState.gameRunning then return end
	sendSumoObstacles(playerID, arenaName, "sumoPictureObstacles")
end

function sumoClearArenaForPicture(playerID, arenaName) -- every game moves its own cars out of the picture
	if not canEditSumoArenas(playerID) or gameState.gameRunning then return end
	MP.TriggerClientEvent(-1, "sumoClearArenaForPicture", arenaName)
end

function sumoArenaPicturesDone(playerID) -- and puts them back
	if not isSumoAdmin(playerID) then return end
	MP.TriggerClientEvent(-1, "sumoArenaPicturesDone", "nil")
end

function retakeSumoArenaPicture(playerID, arenaName) -- after an edit, by the game of the admin that made it
	if gameState.gameRunning or not arenaData[arenaName] or not readSumoObstacles(arenaName) then return end
	MP.TriggerClientEvent(playerID, "retakeSumoArenaPicture", arenaName)
end

function sumoSaveArenaPicture(playerID, data)
	if not canEditSumoArenas(playerID) then return end
	local ok, decoded = pcall(Util.JsonDecode, data)
	if not ok or type(decoded) ~= "table" or not isValidArenaName(decoded.arena) or not arenaData[decoded.arena] then
		replySumo(playerID, "Saving the arena picture failed: invalid data.", "error")
		return
	end
	pcall(FS.CreateDirectory, SUMO_SERVER_DATA_PATH .. "arenas/" .. decoded.arena)
	local saved, reason = SumoArenaPictures.save(SUMO_SERVER_DATA_PATH, decoded.arena, decoded.data)
	if not saved then
		replySumo(playerID, "Saving the picture of arena " .. decoded.arena .. " failed: " .. reason .. ".", "error")
		return
	end
	print(MP.GetPlayerName(playerID) .. " saved a picture of arena " .. decoded.arena)
	sendSumoArenaPictures(-1)
end

-- The weather and time of day of an arena, for the clients' SumoEnvironment.lua: only known fields within their limits,
-- nil when nothing is left. time: 0 is noon, 0.5 midnight. fog: the level's fogDensity. theme: one of SumoEnvironment's.
-- lights: "on", "off" or "auto" (at night).
function cleanSumoArenaEnvironment(values)
	if type(values) ~= "table" then return nil end
	local clean = {}
	if type(values.theme) == "string" and values.theme:match("^%a+$") and #values.theme <= 20 then clean.theme = values.theme end
	local limits = {time = {0, 1}, fog = {0, 0.2}, clouds = {0, 1}}
	for key, limit in pairs(limits) do
		local value = tonumber(values[key])
		if value and value == value then clean[key] = math.max(limit[1], math.min(limit[2], value)) end
	end
	if type(values.snow) == "boolean" then clean.snow = values.snow end
	if values.lights == "on" or values.lights == "off" or values.lights == "auto" then clean.lights = values.lights end
	if next(clean) == nil then return nil end
	return clean
end

function sumoSaveArenaEnvironment(playerID, data) -- from the arena editor of the admin menu: {arena, environment}, false to remove it
	if not canEditSumoArenas(playerID) then return end
	local decoded = type(data) == "string" and decodeJson(data)
	if type(decoded) ~= "table" or type(decoded.arena) ~= "string" then return end
	local arenaName = decoded.arena
	local contents = readDataFile("arenas.json")
	local arenas = contents and decodeJson(contents)
	if not arenas then
		replySumo(playerID, "Couldn't read arenas.json on the server, nothing saved.", "error")
		return
	end
	if not arenas[arenaName] then
		replySumo(playerID, "There is no arena called " .. arenaName .. ", save its goals and spawns first.", "error")
		return
	end
	local environment = cleanSumoArenaEnvironment(decoded.environment)
	arenas[arenaName].environment = environment
	local file = io.open(SUMO_SERVER_DATA_PATH .. "arenas.json", "w")
	if not file then
		replySumo(playerID, "Couldn't write arenas.json on the server.", "error")
		return
	end
	file:write(Util.JsonPrettify(Util.JsonEncode(arenas)))
	file:close()
	broadcastSumoArenas()
	print(MP.GetPlayerName(playerID) .. " saved the weather of arena " .. arenaName)
	replySumo(playerID, environment and ("Saved the weather and time of day of " .. arenaName .. ".")
		or (arenaName .. " has the weather and time of day of its theme again."))
end

-- From the arena editor of the admin menu: {arena, motion}, when its moving parts move, see SumoMovers.cleanMotion. "always" is
-- the default and leaves the field out. Shown right away where the arena is shown, unless its round is being played.
function sumoSaveArenaMotion(playerID, data)
	if not canEditSumoArenas(playerID) then return end
	local decoded = type(data) == "string" and decodeJson(data)
	if type(decoded) ~= "table" or type(decoded.arena) ~= "string" then return end
	local arenaName, motion = decoded.arena, SumoMovers.cleanMotion(decoded.motion)
	local contents = readDataFile("arenas.json")
	local arenas = contents and decodeJson(contents)
	if not arenas then
		replySumo(playerID, "Couldn't read arenas.json on the server, nothing saved.", "error")
		return
	end
	if not arenas[arenaName] then
		replySumo(playerID, "There is no arena called " .. arenaName .. ", save its goals and spawns first.", "error")
		return
	end
	arenas[arenaName].motion = motion ~= "always" and motion or nil
	local file = io.open(SUMO_SERVER_DATA_PATH .. "arenas.json", "w")
	if not file then
		replySumo(playerID, "Couldn't write arenas.json on the server.", "error")
		return
	end
	file:write(Util.JsonPrettify(Util.JsonEncode(arenas)))
	file:close()
	broadcastSumoArenas()
	local playing = gameState.gameRunning and arenaName == arena
	if not playing and readSumoMovers(arenaName) then sendSumoObstacles(-1, arenaName, "updateSumoObstacles") end
	print(MP.GetPlayerName(playerID) .. " set the moving parts of arena " .. arenaName .. " to " .. motion)
	local words = {always = "always move", round = "only move during rounds", off = "stand still"}
	replySumo(playerID, "The moving parts of " .. arenaName .. " " .. words[motion] .. (playing and " from the next round on." or " now."))
end

-- From the arena editor of the admin menu: {arena, name}, the name players see. An empty name removes the field, then
-- the key split into words is shown. The key itself (folder, scores, picture) never changes.
function sumoSaveArenaName(playerID, data)
	if not canEditSumoArenas(playerID) then return end
	local decoded = type(data) == "string" and decodeJson(data)
	if type(decoded) ~= "table" or type(decoded.arena) ~= "string" then return end
	local arenaName, name = decoded.arena, SumoArenaNames.clean(decoded.name)
	local contents = readDataFile("arenas.json")
	local arenas = contents and decodeJson(contents)
	if not arenas then
		replySumo(playerID, "Couldn't read arenas.json on the server, nothing saved.", "error")
		return
	end
	if type(arenas[arenaName]) ~= "table" then
		replySumo(playerID, "There is no arena called " .. arenaName .. ", save its goals and spawns first.", "error")
		return
	end
	arenas[arenaName].name = name
	local file = io.open(SUMO_SERVER_DATA_PATH .. "arenas.json", "w")
	if not file then
		replySumo(playerID, "Couldn't write arenas.json on the server.", "error")
		return
	end
	file:write(Util.JsonPrettify(Util.JsonEncode(arenas)))
	file:close()
	broadcastSumoArenas()
	if stage.name == "arenaVote" then -- the names on the vote cards
		local optionNames = {}
		for i, option in ipairs(stage.options or {}) do optionNames[i] = sumoArenaTitle(option) end
		updateSumoStage({optionNames = optionNames})
	end
	requestSumoAdminState(playerID)
	print(MP.GetPlayerName(playerID) .. " named arena " .. arenaName .. " " .. SumoArenaNames.get(arenaName, arenas[arenaName]))
	replySumo(playerID, arenaName .. " is called " .. SumoArenaNames.get(arenaName, arenas[arenaName]) .. (name and "" or " again, its own name was removed") .. ".")
end

function setSumoSafezoneTime(playerID, arenaName, value)
	if not canEditSumoArenas(playerID) then return end
	local seconds = cleanSafezoneTime(value)
	if not seconds then
		replySumo(playerID, "The safezone time has to be a number of seconds, from " .. MIN_SAFEZONE_TIME .. " to " .. MAX_SAFEZONE_TIME .. ".", "error")
		return
	end
	local contents = readDataFile("arenas.json")
	local arenas = contents and decodeJson(contents)
	if not arenas then
		replySumo(playerID, "Couldn't read arenas.json on the server, nothing saved.", "error")
		return
	end
	if not arenas[arenaName] then
		replySumo(playerID, "There is no arena called " .. arenaName .. ", save its goals and spawns first.", "error")
		return
	end
	arenas[arenaName].safezoneTime = seconds
	local file = io.open(SUMO_SERVER_DATA_PATH .. "arenas.json", "w")
	if not file then
		replySumo(playerID, "Couldn't write arenas.json on the server.", "error")
		return
	end
	file:write(Util.JsonPrettify(Util.JsonEncode(arenas)))
	file:close()
	broadcastSumoArenas()
	local message = "Safezones on " .. arenaName .. " last " .. seconds .. " seconds now"
	if gameState.gameRunning and arena == arenaName then message = message .. ", starting next round" end
	replySumo(playerID, message .. ".")
end

function sumoSaveObstacles(playerID, data)
	if not canEditSumoArenas(playerID) then return end
	data = Util.JsonDecode(data)
	if not data or not isValidArenaName(data.arena) or type(data.prefab) ~= "string" then
		replySumo(playerID, "Saving obstacles failed: invalid data.", "error")
		return
	end
	local objectCount = 0
	for line in data.prefab:gmatch("[^\r\n]+") do -- every line has to be a valid prefab object
		local ok, object = pcall(Util.JsonDecode, line)
		if not ok or type(object) ~= "table" or type(object.class) ~= "string" then
			replySumo(playerID, "Saving obstacles failed: invalid object in prefab.", "error")
			return
		end
		objectCount = objectCount + 1
	end
	if objectCount == 0 then
		replySumo(playerID, "Saving obstacles failed: no objects found.", "error")
		return
	end
	local path = sumoObstaclesPath(data.arena)
	pcall(FS.CreateDirectory, SUMO_SERVER_DATA_PATH .. "arenas/" .. data.arena) -- needed for new arenas
	local previous = readSumoObstacles(data.arena)
	if previous then -- keep one backup in case an edit goes wrong
		local backup = io.open(path .. ".bak", "w")
		if backup then
			backup:write(previous)
			backup:close()
		end
	end
	local file = io.open(path, "w")
	if not file then
		replySumo(playerID, "Couldn't write " .. path .. " on the server.", "error")
		return
	end
	file:write(data.prefab)
	file:close()
	local editorName = MP.GetPlayerName(playerID)
	print(editorName .. " saved " .. objectCount .. " obstacles for arena " .. data.arena)
	sendSumoNews(editorName .. " updated the obstacles of " .. sumoArenaTitle(data.arena))
	sendSumoObstacles(-1, data.arena, "updateSumoObstacles", editorName) -- live update everyone currently showing this arena
	warnIfSumoArenaIncomplete(playerID, data.arena)
	retakeSumoArenaPicture(playerID, data.arena)
end

-- The admin menu runs /sumo commands through this event, so they also work when chat commands are turned off
function sumoAdminCommand(playerID, argument)
	if not isSumoAdmin(playerID) then
		replySumo(playerID, "Only admins can use the admin menu.", "error")
		sendSumoAdminStatus(playerID, false)
		return
	end
	if type(argument) ~= "string" or argument == "" then return end
	print(MP.GetPlayerName(playerID) .. " used admin command: " .. argument)
	sumo({playerID = playerID}, argument)
	requestSumoAdminState(playerID)
	if argument == "scores lock" or argument == "scores unlock" then requestSumoAdminScores(playerID) end
end

function requestSumoAdminState(playerID)
	if not isSumoAdmin(playerID) then return end
	local settings, settingsFromEnv = sumoSettingsForMenu()
	local players = {}
	for _, name in pairs(MP.GetPlayers() or {}) do table.insert(players, name) end
	MP.TriggerClientEvent(playerID, "setSumoAdminState", Util.JsonEncode({
		arena = arena,
		arenas = arenaNames,
		arenaTitles = SumoArenaNames.all(arenaData), -- arena -> name as players see it
		fixedArena = isSumoArena(fixedArena) and fixedArena or "",
		gameRunning = gameState and gameState.gameRunning == true,
		roundMinutes = roundLength / 60,
		teams = teams == true,
		autoStart = autoStart == true,
		randomVehicles = randomVehicles == true,
		playersNeededForGame = playersNeededForGame,
		classes = allowedConfigs or {},
		fixedClass = fixedClass,
		lastClass = class,
		settings = settings,
		settingsFromEnv = settingsFromEnv,
		players = players,
		myName = MP.GetPlayerName(playerID),
		disabledArenas = sortedKeys(disabledArenas),
		disabledClasses = sortedKeys(disabledClasses),
		crowns = crowns == true,
		classSettings = classSettings,
	}))
	sendSumoTestState(playerID)
end

-- Tests -------------------------------------------------------------------------------------------
-- SumoTests.lua has the tests and SumoTestRunner.lua runs them. The test cars, the arena and the camera
-- only change in the game of the admin that started them; the arena of the next round stays the same.
function sendSumoTestState(playerID)
	MP.TriggerClientEvent(playerID, "setSumoTestState", Util.JsonEncode(SumoTestRunner.menuState()))
end

function startSumoTests(playerID, tests, options) -- tests: ids, nil for all of them. options: arena, class, wait
	if gameState.gameRunning or stage.name == "vehicleSelect" then
		replySumo(playerID, "Wait until the round is over to run tests.", "error")
		return
	end
	readAllowedConfigs()
	local ok, problem = SumoTestRunner.start(tests, options, {
		arenas = arenaData,
		classes = allowedConfigs,
		readCar = function(path)
			local contents = readDataFile(path)
			if not contents then return nil, "file not found" end
			local config = decodeJson(contents)
			if not config then return nil, "is not valid JSON" end
			return config
		end,
		showArena = function(name)
			MP.TriggerClientEvent(playerID, "removeSumoPrefabs", "all")
			MP.TriggerClientEvent(playerID, "setSumoCurrentArena", name)
			sendSumoObstacles(playerID, name)
			for goal = 1, #((arenaData[name] or {}).goals or {}) do
				MP.TriggerClientEvent(playerID, "spawnSumoGoal", "art/goal" .. goal .. ".prefab.json")
			end
		end,
		request = function(id, action, args)
			MP.TriggerClientEvent(playerID, "sumoTestRequest", Util.JsonEncode({id = id, action = action, args = args}))
		end,
		cleanup = function()
			if not MP.IsPlayerConnected(playerID) then return end
			MP.TriggerClientEvent(playerID, "sumoTestCleanup", "nil")
			MP.TriggerClientEvent(playerID, "removeSumoPrefabs", "all")
			MP.TriggerClientEvent(playerID, "setSumoCurrentArena", arena)
		end,
		onChange = function() sendSumoTestState(playerID) end,
		onFinish = function(report)
			local summary = "Tests " .. (report.stopped and "stopped" or "done") .. ": " .. report.passed .. " passed, " .. report.failed .. " failed."
			local file = io.open(SUMO_SERVER_DATA_PATH .. "testResults.json", "w")
			if file then
				file:write(Util.JsonPrettify(Util.JsonEncode(report)))
				file:close()
			else
				summary = summary .. " Could not write testResults.json."
			end
			print(summary)
			replySumo(playerID, summary)
		end,
	})
	if not ok then
		replySumo(playerID, problem, "error")
		return
	end
	testPlayerID = playerID
	if stage.name == "arenaVote" then setSumoStage("idle") end
	autoStartTimer = 0
	sendSumoTestState(playerID)
end

function sumoTestAction(playerID, data) -- {action = "run" or "stop", tests, arena, class, wait} from the Tests tab
	if not isSumoAdmin(playerID) then
		replySumo(playerID, "Only admins can run tests.", "error")
		return
	end
	data = decodeJson(data) or {}
	if data.action == "stop" then
		SumoTestRunner.stop("stopped by " .. tostring(MP.GetPlayerName(playerID)))
	elseif data.action == "run" then
		local function selected(name) return type(name) == "string" and name ~= "" and name or nil end
		startSumoTests(playerID, type(data.tests) == "table" and data.tests or nil,
			{arena = selected(data.arena), class = selected(data.class), wait = tonumber(data.wait)})
	end
	sendSumoTestState(playerID)
end

function sumoTestReply(playerID, data) -- the game of the admin finished an action
	if playerID ~= testPlayerID then return end
	data = decodeJson(data)
	if data then SumoTestRunner.reply(data.id, data.result, data.error) end
end

-- The saved total score of everyone who ever played, highest first, for the admin menu's Scores tab.
-- Not part of the admin state: this reads the scores file or database, so it's only sent while that tab is open.
function requestSumoAdminScores(playerID)
	if not isSumoAdmin(playerID) then return end
	local online = {}
	for _, name in pairs(MP.GetPlayers() or {}) do online[name] = true end
	local scores = {}
	for name, score in pairs(readSumoTotalScores()) do
		name = tostring(name)
		table.insert(scores, {name = name, score = tonumber(score) or 0, online = online[name] == true})
	end
	table.sort(scores, function(a, b)
		if a.score ~= b.score then return a.score > b.score end
		return a.name < b.name
	end)
	MP.TriggerClientEvent(playerID, "setSumoAdminScores", Util.JsonEncode({scores = scores, locked = areSumoScoresLocked()}))
end

function setSumoArenaEnabled(playerID, arenaName, enable)
	local exists = false
	for _, name in pairs(arenaNames) do
		if name == arenaName then exists = true end
	end
	if not exists then
		replySumo(playerID, "There is no arena called " .. tostring(arenaName) .. ".", "error")
		return
	end
	if enable then
		disabledArenas[arenaName] = nil
		saveDisabled(playerID, arenaName .. " is enabled again.")
	else
		disabledArenas[arenaName] = true
		local message = arenaName .. " is disabled, random picks and arena votes skip it."
		if #getEnabledArenaNames() == #arenaNames then
			message = message .. " Every arena is disabled now, so all of them are used anyway."
		end
		saveDisabled(playerID, message)
	end
end

function setSumoClassEnabled(playerID, className, enable)
	if not allowedConfigs or not allowedConfigs[className] then
		replySumo(playerID, "There is no class called " .. tostring(className) .. ".", "error")
		return
	end
	if enable then
		disabledClasses[className] = nil
		saveDisabled(playerID, "The class " .. className .. " is enabled again.")
	else
		disabledClasses[className] = true
		local message = "The class " .. className .. " is disabled, random picks skip it."
		if fixedClass == className then
			fixedClass = ""
			message = message .. " Rounds use a random class again."
		end
		saveDisabled(playerID, message)
	end
end

-- Vehicle classes: allowedConfigs.json maps a class name to .pc files in Data/vehicles/<model>/.
-- Admins edit them from the admin menu, cars are added by sending the config of the car they drive.
local function isValidClassName(name)
	return type(name) == "string" and #name > 0 and #name <= 40 and name:match("^[%w _%-]+$") ~= nil and name:match("%S") ~= nil
end

local function isValidConfigPath(path) -- only .pc files inside Data/vehicles
	return type(path) == "string" and path:match("^vehicles/[%w_%-]+/[%w _%-]+%.pc$") ~= nil
end

local function sanitizeFileName(name)
	name = tostring(name or ""):gsub("[^%w _%-]", ""):gsub("^%s+", ""):gsub("%s+$", "")
	if name == "" then name = "SumoCar" end
	return name:sub(1, 60)
end

local function writeAllowedConfigs()
	local file = io.open(SUMO_SERVER_DATA_PATH .. "allowedConfigs.json", "w")
	if not file then return false end
	file:write(Util.JsonPrettify(Util.JsonEncode(allowedConfigs)))
	file:close()
	return true
end

local function fileExists(path)
	local file = io.open(path, "r")
	if file then file:close() return true end
	return false
end

-- reads allowedConfigs.json again, edits it with change(), writes it back
local function changeAllowedConfigs(playerID, change)
	readAllowedConfigs()
	if type(allowedConfigs) ~= "table" then allowedConfigs = {} end
	local message = change()
	if message == false then return end
	if not writeAllowedConfigs() then
		replySumo(playerID, "Couldn't write allowedConfigs.json on the server.", "error")
		return
	end
	if message then replySumo(playerID, message) end
	sendSumoCarPictures(-1)
end

-- data: {action = "create"|"delete"|"rename"|"removeCar"|"fixed"|"preview", class = ..., value = ...}
function sumoClassAction(playerID, data)
	if not isSumoAdmin(playerID) then
		replySumo(playerID, "Only admins can edit vehicle classes.", "error")
		return
	end
	data = Util.JsonDecode(data) or {}
	local action, className, value = data.action, data.class, data.value
	if action == "fixed" then
		if className == "" or className == nil then
			fixedClass = ""
			replySumo(playerID, "Rounds use a random class again.")
		elseif disabledClasses[className] then
			replySumo(playerID, "The class " .. tostring(className) .. " is disabled, enable it first.", "error")
		elseif allowedConfigs[className] and #allowedConfigs[className] > 0 then
			fixedClass = className
			replySumo(playerID, "Rounds now always use the class " .. className .. ".")
		else
			replySumo(playerID, "The class " .. tostring(className) .. " has no cars.", "error")
		end
	elseif action == "preview" then
		if not isValidConfigPath(value) then return end
		local file = io.open(SUMO_SERVER_DATA_PATH .. value, "r")
		if not file then
			replySumo(playerID, value .. " was not found on the server.", "error")
			return
		end
		local contents = file:read("*a")
		file:close()
		MP.TriggerClientEvent(playerID, "sumoPreviewClassCar", Util.JsonEncode({path = value, config = contents}))
	elseif action == "enable" or action == "disable" then
		setSumoClassEnabled(playerID, className, action == "enable")
	elseif not isValidClassName(className) then
		replySumo(playerID, "Class names can only contain letters, numbers, spaces, - and _.", "error")
		return
	elseif action == "crowns" then
		if not allowedConfigs[className] then return end
		readClassSettings()
		if type(classSettings[className]) ~= "table" then classSettings[className] = {} end
		classSettings[className].crowns = value == true or value == "true"
		if not writeClassSettings() then
			replySumo(playerID, "Couldn't write classSettings.json on the server.", "error")
		else
			replySumo(playerID, "Crowns are now " .. (classSettings[className].crowns and "on" or "off") .. " for the class " .. className .. ".")
		end
		sendSumoCrowns(-1)
	elseif action == "create" then
		changeAllowedConfigs(playerID, function()
			if allowedConfigs[className] then
				replySumo(playerID, "The class " .. className .. " already exists.", "error")
				return false
			end
			allowedConfigs[className] = {}
			return "Created the class " .. className .. ", add cars to it to use it in rounds."
		end)
	elseif action == "delete" then
		changeAllowedConfigs(playerID, function()
			if not allowedConfigs[className] then return false end
			allowedConfigs[className] = nil
			if fixedClass == className then fixedClass = "" end
			if disabledClasses[className] then
				disabledClasses[className] = nil
				writeDisabled()
			end
			readClassSettings()
			if classSettings[className] ~= nil then
				classSettings[className] = nil
				writeClassSettings()
			end
			return "Deleted the class " .. className .. " (its .pc files are kept)."
		end)
	elseif action == "rename" then
		if not isValidClassName(value) then
			replySumo(playerID, "Class names can only contain letters, numbers, spaces, - and _.", "error")
			return
		end
		changeAllowedConfigs(playerID, function()
			if not allowedConfigs[className] or allowedConfigs[value] then
				replySumo(playerID, "Can't rename " .. className .. " to " .. value .. ".", "error")
				return false
			end
			allowedConfigs[value] = allowedConfigs[className]
			allowedConfigs[className] = nil
			if fixedClass == className then fixedClass = value end
			if disabledClasses[className] then -- stays disabled under its new name
				disabledClasses[className] = nil
				disabledClasses[value] = true
				writeDisabled()
			end
			readClassSettings()
			if classSettings[className] ~= nil then
				classSettings[value] = classSettings[className]
				classSettings[className] = nil
				writeClassSettings()
			end
			return "Renamed the class " .. className .. " to " .. value .. "."
		end)
	elseif action == "removeCar" then
		changeAllowedConfigs(playerID, function()
			local cars = allowedConfigs[className]
			if not cars then return false end
			for i, path in ipairs(cars) do
				if path == value then
					table.remove(cars, i)
					if #cars == 0 and fixedClass == className then fixedClass = "" end
					return "Removed " .. path .. " from " .. className .. " (the .pc file is kept)."
				end
			end
			return false
		end)
	end
	requestSumoAdminState(playerID)
end

local function isClassCar(path)
	for _, cars in pairs(allowedConfigs or {}) do
		for _, carPath in ipairs(cars) do
			if carPath == path then return true end
		end
	end
	return false
end

-- Car pictures: like the arena pictures, but of the class cars for the vehicle selection
function sendSumoCarPictures(playerID) -- every class car, the ones without a picture too so an admin's game can take those
	if not next(allowedConfigs) then readAllowedConfigs() end
	MP.TriggerClientEvent(playerID, "setSumoCarPictures", Util.JsonEncode(SumoArenaPictures.carVersions(SUMO_SERVER_DATA_PATH, allowedConfigs)))
end

function requestSumoPictureLists(playerID) -- a client that loaded its script after the lists were sent on joining
	sendSumoArenaPictures(playerID)
	sendSumoCarPictures(playerID)
end

function requestSumoCarPicture(playerID, path)
	if not isValidConfigPath(path) or not isClassCar(path) then return end
	local picture = SumoArenaPictures.getCar(SUMO_SERVER_DATA_PATH, path)
	MP.TriggerClientEvent(playerID, "setSumoCarPicture", Util.JsonEncode({
		car = path,
		version = picture and picture.version or "",
		data = picture and picture.base64 or ""
	}))
end

function requestSumoPictureCar(playerID, path) -- an admin is about to take a picture of this car
	if not isSumoAdmin(playerID) or gameState.gameRunning or not isValidConfigPath(path) or not isClassCar(path) then return end
	local file = io.open(SUMO_SERVER_DATA_PATH .. path, "r")
	local contents = file and file:read("*a") or ""
	if file then file:close() end
	MP.TriggerClientEvent(playerID, "sumoPictureCar", Util.JsonEncode({path = path, config = contents}))
end

function sumoSaveCarPicture(playerID, data)
	if not isSumoAdmin(playerID) then return end
	local ok, decoded = pcall(Util.JsonDecode, data)
	if not ok or type(decoded) ~= "table" or not isValidConfigPath(decoded.car) or not isClassCar(decoded.car) then
		replySumo(playerID, "Saving the car picture failed: invalid data.", "error")
		return
	end
	local saved, reason = SumoArenaPictures.saveCar(SUMO_SERVER_DATA_PATH, decoded.car, decoded.data)
	if not saved then
		replySumo(playerID, "Saving the picture of " .. decoded.car .. " failed: " .. reason .. ".", "error")
		return
	end
	print(MP.GetPlayerName(playerID) .. " saved a picture of " .. decoded.car)
	sendSumoCarPictures(-1)
end

local function retakeSumoCarPicture(playerID, path) -- the car is new or changed, the game of the admin that saved it takes the picture
	if gameState.gameRunning then return end
	MP.TriggerClientEvent(playerID, "retakeSumoCarPicture", path)
end

-- replaces a class car's .pc with the admin's edited version of it, every class that has the car gets the change
local function overwriteClassCar(playerID, path, config)
	readAllowedConfigs()
	if not isValidConfigPath(path) or not isClassCar(path) then
		replySumo(playerID, "Overwriting failed: " .. tostring(path) .. " is not a car of any class.", "error")
		return
	end
	if path:match("^vehicles/([%w_%-]+)/") ~= config.model then
		replySumo(playerID, "Overwriting failed: your car is a " .. config.model .. ", " .. path .. " is not.", "error")
		return
	end
	local fullPath = SUMO_SERVER_DATA_PATH .. path
	local old = io.open(fullPath, "r")
	if old then -- keep one backup in case the edit goes wrong
		local previous = old:read("*a")
		old:close()
		local backup = io.open(fullPath .. ".bak", "w")
		if backup then
			backup:write(previous)
			backup:close()
		end
	end
	local file = io.open(fullPath, "w")
	if not file then
		replySumo(playerID, "Couldn't write " .. path .. " on the server.", "error")
		return
	end
	file:write(Util.JsonPrettify(Util.JsonEncode(config)))
	file:close()
	print(MP.GetPlayerName(playerID) .. " overwrote " .. path)
	replySumo(playerID, "Overwrote " .. path .. " with your car (the old version is kept as .pc.bak).")
	retakeSumoCarPicture(playerID, path)
end

-- data: {class = ..., name = ..., config = <.pc table of the admin's car>} adds a car,
-- {overwrite = <path of a class car>, config = ...} replaces that car
function sumoSaveClassCar(playerID, data)
	if not isSumoAdmin(playerID) then
		replySumo(playerID, "Only admins can edit vehicle classes.", "error")
		return
	end
	data = Util.JsonDecode(data) or {}
	local config = data.config
	if type(config) ~= "table" or type(config.model) ~= "string" or not config.model:match("^[%w_%-]+$") then
		replySumo(playerID, "Saving the car failed: invalid data.", "error")
		return
	end
	if data.overwrite then
		overwriteClassCar(playerID, data.overwrite, config)
		requestSumoAdminState(playerID)
		return
	end
	if not isValidClassName(data.class) then
		replySumo(playerID, "Adding the car failed: invalid data.", "error")
		return
	end
	local name = sanitizeFileName(data.name)
	local folder = "vehicles/" .. config.model .. "/"
	pcall(FS.CreateDirectory, SUMO_SERVER_DATA_PATH .. "vehicles")
	pcall(FS.CreateDirectory, SUMO_SERVER_DATA_PATH .. folder)
	local path = folder .. name .. ".pc"
	local number = 2
	while fileExists(SUMO_SERVER_DATA_PATH .. path) do -- never overwrite a config another class might use
		path = folder .. name .. " " .. number .. ".pc"
		number = number + 1
	end
	local file = io.open(SUMO_SERVER_DATA_PATH .. path, "w")
	if not file then
		replySumo(playerID, "Couldn't write " .. path .. " on the server.", "error")
		return
	end
	file:write(Util.JsonPrettify(Util.JsonEncode(config)))
	file:close()
	changeAllowedConfigs(playerID, function()
		allowedConfigs[data.class] = allowedConfigs[data.class] or {}
		table.insert(allowedConfigs[data.class], path)
		return "Added " .. path .. " to the class " .. data.class .. "."
	end)
	print(MP.GetPlayerName(playerID) .. " added " .. path .. " to class " .. data.class)
	requestSumoAdminState(playerID)
	retakeSumoCarPicture(playerID, path)
end


-- Obstacles alone don't make an arena: it is only listed and playable once arenas.json has its goals and spawns
function warnIfSumoArenaIncomplete(playerID, arenaName)
	loadSumoArenas()
	local data = arenaData[arenaName]
	local missing = {}
	if not data or not data.goals or #data.goals == 0 then table.insert(missing, "goals") end
	if not data or not data.spawnLocations or #data.spawnLocations == 0 then table.insert(missing, "spawns") end
	if #missing == 0 then return end
	replySumo(playerID, "Warning: arena " .. arenaName .. " has no " .. table.concat(missing, " or ") .. ", so it can't be listed or played yet. Edit it with \"/sumo show all\" or \"/sumo edit\", add them with \"/sumo create goal\" and \"/sumo create spawn\", then \"/sumo save as " .. arenaName .. "\".", "error")
end

local missingItem = ""
local function tables_equal(t1, t2) --unordered
	local ignore_list = {
		core_vehicle_partmgmt = true,
		ui_gameBlur = true,
		ui_console = true,
		core_repository = true,
		core_metrics = true
	}
	missingItem = ""
	local set1, set2 = {}, {}
	for _, v in ipairs(t1) do
		if not ignore_list[v] then set1[v] = true end
	end
	for _, v in ipairs(t2) do
		if not ignore_list[v] then set2[v] = true end
	end
	for k in pairs(set1) do
		if not set2[k] then
			missingItem = k
			return false
		end
	end
	for k in pairs(set2) do
		if not set1[k] then
			missingItem = k
			return false
		end
	end
	return true
end

function setSumoList(playerID, data)
	local file = io.open(SUMO_SERVER_DATA_PATH .. "normalStuff.json", "r")
	local contents = Util.JsonDecode(file:read("*a"))
	file:close()
	data = Util.JsonDecode(data)
	if tables_equal(data, contents.stuff) then return end --same stuff
	local amount = #unknown
	unknown[missingItem] = true
	if amount ~= #unknown then 
		print(dump(unknown))
	end
	-- print("DATA:   " .. dump(data) .. "    CONTENTS:   " .. dump(contents.stuff))
	-- MP.DropPlayer(playerID, "Unknown mod detected: " .. missingItem)
end

function setSumoJoinNextRound(playerID, state)
	print(MP.GetPlayerName(playerID) .. (state == "true" and " joins the next round" or " doesn't join the next round"))
	if state == "true" then
		playerJoinsNextRound[MP.GetPlayerName(playerID)] = true
	else
		playerJoinsNextRound[MP.GetPlayerName(playerID)] = nil	
	end
end

function banPlayer(name)
	print(name .. " is banned")
	bannedPlayers[name] = true
	for ID,Player in pairs(MP.GetPlayers()) do
		if bannedPlayers[Player] == true then
			MP.DropPlayer(ID, 'You are banned from this server')
		end
	end
end

function unbanPlayer(name)
	bannedPlayers[tostring(name)] = nil
end

M.onInit = onInit
M.onUnload = onUnload

M.onPlayerFirstAuth = onPlayerFirstAuth

M.onPlayerAuth = onPlayerAuth
-- M.onPlayerConnecting = onPlayerConnecting
M.onPlayerJoining = onPlayerJoining
M.onPlayerJoin = onPlayerJoin
M.onPlayerDisconnect = onPlayerDisconnect

M.onChatMessage = onChatMessage

M.postVehicleSpawn = postVehicleSpawn
M.onVehicleSpawn = onVehicleSpawn
M.onVehicleEdited = onVehicleEdited
M.onVehicleReset = onVehicleReset
M.onVehicleDeleted = onVehicleDeleted

M.onRconCommand = onRconCommand
M.onNewRconClient = onNewRconClient

M.onStopServer = onStopServer

M.requestSumoGameState = requestSumoGameState

-- M.onSumoGoal = onSumoGoal
-- M.setSumoLevels = setSumoLevels

-- M.setSumoLevelName = setSumoLevelName

M.markSumoVehicleToExplode = markSumoVehicleToExplode
M.unmarkSumoVehicleToExplode = unmarkSumoVehicleToExplode
M.onSumoPlayerExplode = onSumoPlayerExplode

M.selectRandomArena = selectRandomArena

M.sumo = sumo
M.SUMO = SUMO
M.sumoSaveArena = sumoSaveArena
M.sumoSaveObstacles = sumoSaveObstacles
M.sumoSaveArenaPicture = sumoSaveArenaPicture
M.requestSumoArenaPicture = requestSumoArenaPicture
M.requestSumoPictureObstacles = requestSumoPictureObstacles
M.sumoSaveCarPicture = sumoSaveCarPicture
M.requestSumoCarPicture = requestSumoCarPicture
M.requestSumoPictureLists = requestSumoPictureLists
M.requestSumoPictureCar = requestSumoPictureCar
M.sumoClearArenaForPicture = sumoClearArenaForPicture
M.sumoArenaPicturesDone = sumoArenaPicturesDone
M.loadSumoArenas = loadSumoArenas
M.loadScores = loadScores
M.saveScores = saveScores
M.setSumoJoinNextRound = setSumoJoinNextRound
M.loadSettings = loadSettings
M.sumoSaveSettings = sumoSaveSettings
M.checkSumoDataFiles = checkSumoDataFiles
M.setSumoList = setSumoList
M.banPlayer = banPlayer
M.unbanPlayer = unbanPlayer
M.syncBannedPlayers = syncBannedPlayers
M.requestSumoStage = requestSumoStage
M.sumoChooseVehicle = sumoChooseVehicle
M.sumoVoteArena = sumoVoteArena

return M

