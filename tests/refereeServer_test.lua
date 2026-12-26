-- Runs rounds on the real Server/Sumo/Sumo.lua with a fake BeamMP server around it.
-- Needs a JSON library, so run it from the repository root with Neovim: nvim -l tests/refereeServer_test.lua
local realPrint, realOpen = print, io.open
local printed, events, removed, players, cars, timers, handlers
local settings

print = function(...) table.insert(printed, table.concat(vim.tbl_map(tostring, {...}), " ")) end
io.open = function(path, mode) -- the repository's Data folder, read-only
	local name = path:gsub("^Resources/Server/", "Server/")
	if mode and mode:find("[wa]") then return {write = function() end, close = function() end} end
	if name:find("settings.json", 1, true) then
		return {read = function() return vim.json.encode(settings) end, close = function() end}
	end
	return realOpen(name, mode)
end
os.remove = function() return true end
Util = {
	JsonEncode = vim.json.encode, JsonPrettify = function(s) return s end, JsonMinify = function(s) return s end,
	JsonDecode = function(s) return vim.json.decode(s, {luanil = {object = true, array = true}}) end,
}
FS = {CreateDirectory = function() end, Exists = function() return false end, Remove = function() end}
MP = {
	RegisterEvent = function(event, handler) handlers[event] = handler end,
	CreateEventTimer = function(event, ms) timers[event] = ms end, CancelEventTimer = function() end,
	TriggerClientEvent = function(id, event, data) table.insert(events, {id = id, event = event, data = data}) end,
	TriggerClientEventJson = function() end, SendChatMessage = function() end, Sleep = function() end,
	GetPlayers = function() return players end, GetPlayerCount = function() return #players + 1 end,
	GetPlayerName = function(id) return players[id] end, IsPlayerConnected = function(id) return players[id] ~= nil end,
	GetPlayerVehicles = function(id) return cars[id] and {[0] = 'USER:x:0-0:{"jbm":"covet"}'} or nil end,
	GetPositionRaw = function(id) return cars[id], "" end,
	RemoveVehicle = function(id) removed[id] = true cars[id] = nil end, DropPlayer = function() end,
}

local function near(t, name) for _, v in ipairs(t) do if v:find(name, 1, true) then return true end end return false end
local function exploded(name)
	for _, e in ipairs(events) do if e.event == "explodeSumoCar" and e.data == name then return true end end
	return false
end

local clock, goal
local GOALS
local function place(id, x, y, z) clock = clock + 0.01 cars[id] = {pos = {x, y, z}, tim = clock} end

-- each frame function moves the cars, it gets the second and the current goal
local function run(mode, names, frame, seconds, randomVehicles)
	printed, events, removed, cars, timers, handlers, clock, goal = {}, {}, {}, {}, {}, {}, 0, nil
	players = {}
	for i, name in ipairs(names) do players[i - 1] = name end
	settings = {referee = mode, randomVehicles = randomVehicles == true, chatCommands = true, admins = {names[1]}, playersNeededForGame = 2}
	for _, file in ipairs(vim.fn.glob("Server/Sumo/*.lua", true, true)) do -- BeamMP loads every file of the plugin
		if vim.fn.fnamemodify(file, ":t") ~= "Sumo.lua" then dofile(file) end
	end
	dofile("Server/Sumo/Sumo.lua")
	onInit()
	for id in pairs(players) do place(id, 0, 0, 1000) end
	sumo({playerID = 0}, "arena Grid")
	sumo({playerID = 0}, "start")
	GOALS = GOALS or Util.JsonDecode(realOpen("Server/Sumo/Data/arenas.json"):read("*a")).Grid.goals
	for second = -9, seconds do
		sumoTimer()
		for i = #events, 1, -1 do
			if events[i].event == "spawnSumoGoal" then goal = GOALS[tonumber(events[i].data:match("goal(%d+)"))] break end
		end
		for _ = 1, 4 do frame(second, goal) sumoRefereeTick() end
	end
end
local function inZone(id, g) place(id, g.x, g.y, g.z + 0.5) end
local function away(id, g) place(id, g.x + 25, g.y, g.z + 0.5) end

-- enforce: the one who says "I'm inside" from outside the zone explodes, the honest player survives and wins
run("enforce", {"honest", "liar"}, function(_, g)
	inZone(0, g) away(1, g)
	unmarkSumoVehicleToExplode(1)
end, 33)
assert(exploded("liar") and not exploded("honest"), "liar explodes at the end of the safezone")
assert(near(printed, "liar is out: outside the safezone"))

-- enforce: nobody can mark or kill someone else
run("enforce", {"victim", "attacker"}, function(second, g)
	inZone(0, g) inZone(1, g)
	if second == 5 then markSumoVehicleToExplode(1, "victim") end
end, 33)
assert(not exploded("victim") and not exploded("attacker"), "both were inside")
run("log", {"victim", "attacker"}, function(second, g)
	inZone(0, g) inZone(1, g)
	if second == 3 then onSumoPlayerExplode(1, "victim") end
end, 6)
assert(not near(printed, "victim reported") and near(printed, "attacker reported their own death"), "only yourself")

-- enforce: falling off, deleting the car and freezing the position
run("enforce", {"honest", "faller", "deleter", "freezer"}, function(second, g)
	inZone(0, g)
	if second < 3 then inZone(1, g) inZone(2, g) inZone(3, g) return end
	place(1, g.x, g.y, 300)
	cars[2] = nil
end, 20)
assert(near(printed, "faller is out: out of bounds") and near(printed, "deleter is out: no car") and near(printed, "freezer is out: frozen"))
assert(not exploded("honest"))

-- enforce: a dead player that keeps driving loses the car
run("enforce", {"a", "b", "zombie"}, function(second, g)
	inZone(0, g) inZone(1, g)
	if removed[2] then return end
	if second < 3 then inZone(2, g) elseif second == 3 then place(2, g.x, g.y, 300) else place(2, g.x + clock * 60, g.y, g.z) end
end, 25)
assert(removed[2] and not removed[0] and not removed[1], "zombie car removed")

-- enforce: refused edit, only for players that are alive in the round
run("enforce", {"a", "b", "tuner"}, function(_, g) for id = 0, 2 do inZone(id, g) end end, 5)
assert(onVehicleEdited(2, 0, "") == 1 and exploded("tuner"))

-- log: differences are printed, but only the clients decide, except about a car that is gone
run("log", {"honest", "liar", "deleter"}, function(second, g)
	inZone(0, g) away(1, g)
	unmarkSumoVehicleToExplode(0) unmarkSumoVehicleToExplode(1) unmarkSumoVehicleToExplode(2)
	if second < 3 then inZone(2, g) else cars[2] = nil end
end, 33)
assert(not exploded("liar") and not next(removed), "log mode leaves the safezone to the clients")
assert(exploded("deleter") and near(printed, "deleter is out: no car"), "a player without a car is out")
assert(near(printed, "liar is outside the safezone, but their client says inside"))
assert(not near(printed, "honest is"))
assert(onVehicleEdited(1, 0, "") == nil)

-- log: a player that never had a car doesn't score or win, the last one with a car does. Also when it is only a unicycle.
for _, unicycle in ipairs({false, true}) do
	local vehicles, scoreboard, now = MP.GetPlayerVehicles, nil, nil
	MP.GetPlayerVehicles = function(id)
		if id == 2 then return unicycle and {[0] = 'USER:x:2-0:{"jbm":"unicycle"}'} or now == nil and vehicles(id) or nil end
		return vehicles(id)
	end
	run("log", {"honest", "faller", "carless"}, function(second, g)
		now = second
		inZone(0, g) inZone(1, g) inZone(2, g)
		if second == 10 then onSumoPlayerExplode(1) end
	end, 14)
	MP.GetPlayerVehicles = vehicles
	for _, e in ipairs(events) do if e.event == "onSumoShowScoreboard" then scoreboard = Util.JsonDecode(e.data) end end
	assert(scoreboard, "the round ended when the last other car was out")
	for _, player in ipairs(scoreboard.players) do
		assert((player.isRoundWinner == true) == (player.name == "honest"), player.name)
		assert(player.name ~= "carless" or player.roundScore == 0, "no points without a car")
	end
end

-- log: someone who joined without a car after the round was set up isn't in it, so isn't judged
run("log", {"a", "b"}, function(second, g)
	inZone(0, g) inZone(1, g)
	if second == 2 then players[2] = "watcher" end
end, 8)
assert(not exploded("watcher") and not near(printed, "watcher"), "spectators are left alone")

-- frozen and out of bounds stay log-only
run("log", {"a", "faller", "freezer"}, function(second, g)
	inZone(0, g)
	if second < 3 then inZone(1, g) inZone(2, g) return end
	place(1, g.x, g.y, 300)
end, 20)
assert(not exploded("faller") and not exploded("freezer"))
assert(near(printed, "faller should be out (out of bounds)") and near(printed, "freezer should be out (frozen)"))

-- a falling car touches the trigger before the server sees it there: not an early death, also when it ends the round
for _, others in ipairs({{"a", "b"}, {"a"}}) do
	local names = vim.list_extend({"faller"}, others)
	local z
	run("log", names, function(second, g)
		for id = 1, #others do inZone(id, g) end
		if second < 6 then inZone(0, g) z = 391.5 return end -- the box in Grid starts at 390.3
		place(0, g.x, g.y, z)
		if z == 391.5 then onSumoPlayerExplode(0) end
		z = z - 3
	end, 12)
	assert(not near(printed, "reported their own death"), "seen out of bounds right after")
	run("log", names, function(second, g)
		for id = 0, #others do inZone(id, g) end
		if second == 6 then onSumoPlayerExplode(0) end
	end, 12)
	assert(near(printed, "faller reported their own death"), "never out of bounds")
end

-- log and off: a marked player still explodes like before
for _, mode in ipairs({"log", "off"}) do
	run(mode, {"honest", "slow"}, function(_, g)
		inZone(0, g) away(1, g)
		unmarkSumoVehicleToExplode(0) markSumoVehicleToExplode(1)
	end, 33)
	assert(exploded("slow") and not exploded("honest"), mode)
	assert(not near(printed, "but their client") , mode)
end
assert(not near(printed, "[referee"), "off prints nothing")

-- random vehicles: only the model of the car they got may be spawned
for mode, refused in pairs({enforce = 1, log = false}) do
	run(mode, {"a", "b"}, function() end, -9, true)
	assert(not onVehicleSpawn(1, 0, 'USER:b:1-0:{"jbm":"unicycle"}'))
	assert(not near(printed, "instead of their"))
	assert((onVehicleSpawn(1, 0, 'USER:b:1-0:{"jbm":"no_such_car","vcf":{}}') or false) == refused, mode .. " wrong car")
	local expected
	for _, line in ipairs(printed) do expected = expected or line:match("b spawned a no_such_car instead of their (%S+)") end
	assert(expected, "wrong car is printed")
	assert(not onVehicleSpawn(1, 1, 'USER:b:1-1:{"jbm":"' .. expected .. '"}'), "the right car is allowed")
end

-- random vehicles: a var that isn't in their config (a bigger car) is refused in enforce mode, logged in log mode
for mode, refused in pairs({enforce = 1, log = false}) do
	run(mode, {"a", "b"}, function() end, -9, true)
	local expected
	onVehicleSpawn(1, 0, 'USER:b:1-0:{"jbm":"no_such_car","vcf":{}}')
	for _, line in ipairs(printed) do expected = expected or line:match("b spawned a no_such_car instead of their (%S+)") end
	printed = {}
	local result = onVehicleSpawn(1, 1, 'USER:b:1-1:{"jbm":"' .. expected .. '","vcf":{"vars":{"$body_scale":1.6}}}')
	assert((result or false) == refused, mode .. " scaled car")
	assert(near(printed, "b spawned var $body_scale: 1.6 (not in their config)"), mode)
end

-- too fast, endless boost and driving through another car, from the positions and velocities the server gets
local function drive(id, x, y, z, vx, vy) clock = clock + 0.01 cars[id] = {pos = {x, y, z}, vel = {vx, vy, 0}, tim = clock} end
do
	local speed, lastSecond, frame = 0, nil, 0
	run("log", {"a", "speeder", "ghost", "honest"}, function(second, g)
		inZone(0, g)
		if second ~= lastSecond then lastSecond, frame = second, 0 end
		frame = frame + 1 -- 1 to 4
		if second < 2 then speed = 0 elseif speed < 110 then speed = speed + 2.5 end -- 10 m/s² for 11 s
		drive(1, g.x + 50, g.y + 50, g.z + 0.5, speed, 0)
		-- ghost drives east at 30 m/s (7.5 m a check) right through honest, who stands at x = 0 until it gets pushed
		local gx = second < 4 and -20 or second > 4 and 20 or -11.25 + frame * 7.5 -- -3.75, 3.75 passes x = 0
		drive(2, g.x + gx, g.y - 40, g.z + 0.5, 30, 0)
		local pushed = second > 4 or second == 4 and frame >= 3 -- the ghost's car pushes honest on honest's client
		drive(3, g.x, g.y - 40, g.z + 0.5, pushed and 8 or 0, 0)
	end, 14)
	assert(near(printed, "speeder too fast") or near(printed, "speeder reached"), "too fast")
	assert(near(printed, "the fastest normal for any is 60 m/s (fixed limit)"))
	assert(near(printed, "speeder accelerated hard for"), "endless boost")
	assert(near(printed, "ghost drove through honest at 30 m/s"), "drove through")
	assert(not near(printed, "honest drove through"), "honest was pushed")
	assert(not near(printed, "a reached") and not near(printed, "a drove"))
	local lines = {}
	replySumo = function(_, text) table.insert(lines, text) end
	sumo({playerID = 0}, "referee")
	assert(near(lines, "speeder (too fast)") and near(lines, "ghost (drove through)"), "/sumo referee")
	assert(onSumoConsoleInput("sumo referee"):find("kick <name>", 1, true), "console")
	assert(onSumoConsoleInput("status") == nil)
end

-- other players' reports: a car that doesn't move when hit, and a car that is much bigger than the others
do
	run("log", {"a", "b", "c", "cheat"}, function(second, g)
		for id = 0, 3 do inZone(id, g) end
		if second == 3 then
			sumoWitness(3, '{"kind":"ghost","target":"a"}') -- the cheat alone can't get anyone logged
			sumoWitness(3, '{"kind":"ghost","target":"cheat"}') -- nor clear themselves
			sumoWitness(0, '{"kind":"ghost","target":"cheat"}')
			sumoWitness(1, '{"kind":"ghost","target":"cheat"}')
			for id = 0, 3 do
				for target, size in pairs({a = "[4,1.8,1.4]", b = "[4,1.8,1.4]", c = "[4,1.8,1.4]", cheat = "[6,2.7,2.1]"}) do
					sumoWitness(id, '{"kind":"size","target":"' .. target .. '","size":' .. size .. '}')
				end
			end
		end
	end, 5)
	assert(near(printed, "cheat was hit by 2 players without moving"), "ghost")
	assert(not near(printed, " a was hit"), "one report about a")
	assert(near(printed, "cheat looks 3.4x as big as a normal car"), "big car")
	assert(not near(printed, " a looks") and not near(printed, " b looks"))
	assert(not exploded("cheat"), "only logged")
end

-- clients can't run the timers or replace the arena list
run("log", {"a", "b"}, function(_, g) inZone(0, g) inZone(1, g) end, 5)
local function lastTime() local n = 0 for _ in pairs(events) do n = n + 1 end return n end
local before = lastTime()
for _ = 1, 100 do sumoTimer(1, "") sumoRefereeTick(1, "") end
assert(lastTime() == before and not exploded("a"), "timer events from a client are ignored")
run("enforce", {"laggy", "attacker"}, function(_, g) inZone(0, g) inZone(1, g) end, 5)
for _ = 1, 100 do sumoRefereeTick(1, "") end -- would make everyone look frozen
assert(not exploded("laggy"), "a client can't speed up the referee")
assert(not handlers.setSumoArenaNames and not handlers.setSumoGoalCount)
assert(timers.sumoReferee == 250)

realPrint("all referee server tests passed")
