-- The judge of the automated in-game test of moving parts (tools/movertestbed/check.lua), on made-up runs.
-- Run from the repository root with Neovim: nvim -l tests/moverCheck_test.lua
local check = dofile("tools/movertestbed/check.lua")
local path = dofile("Client/lua/common/sumoMoverPath.lua")
assert(loadfile("tools/movertestbed/probe.lua"), "the probe compiles")

local lift = {type = "lift", position = {0, 0, 0}, travel = 4, wait = 1, move = 4, phase = 0}
local turntable = {type = "turntable", model = "sumo_t", position = {50, 0, 0}, startAngle = 0, speedStart = 0.2, speedEnd = 0.2, speedUpTime = 10}
local hammer = {type = "swing", model = "sumo_h", position = {100, 0, 10}, heading = 90, angle = 60, period = 6, phase = 0}
local parts = {lift, turntable, hammer}
local START = 1000

-- What a good run looks like: the parts on their paths, a car riding the lift, a car turned by the turntable
local function goodRun()
	local spots = check.spots(parts, {cars = {
		{part = 2, position = {53, 0, 0.5}, heading = 0, expect = "turned", amount = 30},
		{part = 3, position = {100, 0, 0.5}, heading = 0, expect = "knocked", amount = 2},
	}})
	local samples = {}
	for i = 0, 80 do
		local now = START - 5 + i * 0.5
		local t = now - START
		local s = {serverTime = now, start = START, me = "bot1", players = {"bot1", "bot2"}, spectate = {"bot2"}, mp = {{id = 1, owner = "bot1"}, {id = 2, owner = "bot2"}}, parts = {}, cars = {}}
		for k, part in ipairs(parts) do
			local state = path.at(part, t >= 0 and t or nil)
			local start0 = path.at(part, nil)
			local center = check.carry(part, part.type == "swing" and {100, 0, 7} or {part.position[1] + 1, 0, -2}, start0, state)
			table.insert(s.parts, {id = 10 + k, model = "sumo_x", index = k, known = true, state = state, clock = now, center = center})
		end
		local height = path.at(lift, t >= 0 and t or nil)
		local angle = path.at(turntable, t >= 0 and t or nil)
		table.insert(s.cars, {id = 20, spot = "part1-lift", pos = {0, 0, height + 0.5}, dir = {0, 1, 0}})
		table.insert(s.cars, {id = 21, spot = "part2-turntable", pos = {50 + 3 * math.cos(angle), 3 * math.sin(angle), 0.5}, dir = {-math.sin(angle), math.cos(angle), 0}})
		table.insert(s.cars, {id = 22, spot = "part3-swing", pos = {100 + (t > 2 and 6 or 0), 0, 0.5}, dir = {1, 0, 0}})
		table.insert(s.cars, {id = 1, pos = {-30, 0, 0.5}, dir = {1, 0, 0}, own = true})
		table.insert(samples, {phase = "round", sample = s})
	end
	table.insert(samples, {phase = "after", sample = {parts = {}, cars = {{id = 1, pos = {0, 0, 0}, dir = {1, 0, 0}}}}})
	return {parts = parts, spots = spots, samples = samples, spawned = {}, bots = {"bot1", "bot2"},
		serverLog = "[referee log] safezone in MoverTestbed: agreed with 2 client(s), differed from 0\n",
		botLogs = {bot1 = "0.1|I|GameEngineLua|fine\n"}, scoresBefore = {bot1 = 3}, scoresAfter = {bot1 = 4, bot2 = 1}}
end

local function results(run)
	local byName, failed = {}, {}
	for _, r in ipairs(check.analyse(run)) do
		byName[r.name] = r
		if r.status == "FAIL" then table.insert(failed, r.name .. ": " .. r.detail) end
	end
	return byName, failed
end

-- the spots: given ones, plus a car on the lift that has none
local spots = check.spots(parts, {cars = {{part = 2, position = {53, 0, 0.5}, expect = "turned", amount = 30}}})
assert(#spots == 2 and spots[1].name == "part1-lift" and spots[1].expect == "lifted" and math.abs(spots[1].amount - 2.4) < 1e-9)
assert(spots[1].position[3] == 0.6 and spots[2].name == "part2-turntable")
local arm = {type = "arm", position = {0, 0, 5}, startAngle = 0, speedStart = 0.3, speedEnd = 0.5, speedUpTime = 60}
local armSpot = check.spots({arm})[1]
assert(armSpot.expect == "knocked" and math.abs(math.atan2(armSpot.position[2], armSpot.position[1]) - math.rad(70)) < 1e-9, "ahead of the arm")
assert(#check.spots({{type = "slide", position = {0, 0, 0}}}) == 0, "a slide needs a spot from the file")

-- carry: a point on a swing turns around its axis, right-handed around the heading
local p = check.carry(hammer, {100, 0, 7}, 0, math.pi / 2)
assert(math.abs(p[1] - 97) < 1e-9 and math.abs(p[2]) < 1e-9 and math.abs(p[3] - 10) < 1e-9, table.concat(p, " "))
p = check.carry(turntable, {53, 0, 0}, 0, math.pi / 2)
assert(math.abs(p[1] - 50) < 1e-9 and math.abs(p[2] - 3) < 1e-9)

local good, failed = results(goodRun())
assert(#failed == 0, "a good run passes: " .. table.concat(failed, "; "))
assert(good["car part1-lift lifted"].status == "PASS" and good["car part2-turntable turned"].status == "PASS")
assert(good["part 3 (swing) follows its path"].status == "PASS" and good["parts cleaned up"].status == "PASS")

-- a part that lags behind its path
local run = goodRun()
for _, s in ipairs(run.samples) do for _, p in ipairs(s.sample.parts or {}) do if p.index == 1 then p.state = path.at(lift, s.sample.serverTime - START - 1.5 >= 0 and s.sample.serverTime - START - 1.5 or nil) end end end
assert(results(run)["part 1 (lift) follows its path"].status == "FAIL")

-- a part whose nodes stay behind while its state moves on
run = goodRun()
for _, s in ipairs(run.samples) do for _, p in ipairs(s.sample.parts or {}) do if p.index == 2 then p.center = {51, 0, -2} end end end
local r = results(run)
assert(r["part 2 (turntable) body follows its state"].status == "FAIL" and r["part 2 (turntable) follows its path"].status == "PASS")

-- a part that stands still: never passes, even if it stands where its path starts
run = goodRun()
for _, s in ipairs(run.samples) do for _, p in ipairs(s.sample.parts or {}) do if p.index == 2 then p.state = 0 p.center = {51, 0, -2} end end end
assert(results(run)["part 2 (turntable) follows its path"].status == "FAIL")

-- a missing part, and a part BeamMP knows
run = goodRun()
for _, s in ipairs(run.samples) do
	local keep = {}
	for _, p in ipairs(s.sample.parts or {}) do if p.index ~= 3 then table.insert(keep, p) end end
	s.sample.parts = keep
	if s.sample.mp then table.insert(s.sample.mp, {id = 11, owner = "bot1", jbeam = "sumo_lift"}) end
end
r = results(run)
assert(r["parts spawn"].status == "FAIL" and r["parts spawn"].detail:find("part 3 %(swing%)"))
assert(r["parts hidden from BeamMP"].status == "FAIL")

-- a car the lift didn't lift: it fell off at once, so its height doesn't count
run = goodRun()
for _, s in ipairs(run.samples) do for _, c in ipairs(s.sample.cars or {}) do if c.spot == "part1-lift" and s.sample.serverTime > START then c.pos = {9, 0, -20} end end end
assert(results(run)["car part1-lift lifted"].status == "FAIL")

-- a car that didn't spawn
run = goodRun()
run.spawned = {{name = "part3-swing", error = "no vehicle appeared"}}
assert(results(run)["car part3-swing knocked"].detail:find("did not spawn"))

-- a part that became a player, in the round and in the scores
run = goodRun()
table.insert(run.samples[40].sample.players, "sumo_lift")
run.scoresAfter.stranger = 2
r = results(run)
assert(r["parts are no players"].status == "FAIL" and r["parts are no players"].detail:find("sumo_lift") and r["parts are no players"].detail:find("stranger"))

-- the logs
run = goodRun()
run.serverLog = run.serverLog .. "A moving arena part arrived as a car of bot1: arenas with moving parts are off until the server restarts\n"
	.. "[referee log] 12s bot1 moved at 80 m/s, that is probably a teleport\n"
run.botLogs.bot1 = "12.3|E|GameEngineLua:Exception|lua/ge/extensions/SumoMovers.lua:40: attempt to index nil\n"
r = results(run)
assert(r["server log"].status == "FAIL" and r["referee"].status == "FAIL" and r["no Lua errors in bot1's beamng.log"].status == "FAIL")

-- parts that stay after the round
run = goodRun()
run.samples[#run.samples].sample.parts = {{id = 11, model = "sumo_lift"}}
assert(results(run)["parts cleaned up"].status == "FAIL")

-- no start time at all
run = goodRun()
for _, s in ipairs(run.samples) do s.sample.start = nil end
assert(results(run)["start time"].status == "FAIL")

-- The probe in a made-up game: it reads SumoMovers' and Sumo's locals, samples, parks cars hidden from BeamMP, removes them
do
	package.path = "Client/lua/common/?.lua;" .. package.path
	local queued, sent, deleted = {}, {}, 0
	local function vehicle(id, model, x)
		return {id = id, model = model, getID = function(self) return self.id end, getJBeamFilename = function(self) return self.model end,
			getPosition = function() return {x = x, y = 0, z = 1} end, getDirectionVector = function() return {x = 0, y = 1, z = 0} end,
			getDirectionVectorUp = function() return {x = 0, y = 0, z = 1} end, queueLuaCommand = function(self, code) table.insert(queued, {self.id, code}) end,
			delete = function(self) deleted = deleted + 1 self.gone = true end}
	end
	local world = {vehicle(1, "etk800", 0), vehicle(11, "sumo_lift", 5)}
	getAllVehicles = function() local l = {} for _, v in ipairs(world) do if not v.gone then table.insert(l, v) end end return l end
	getObjectByID = function(id) for _, v in ipairs(world) do if v.id == id and not v.gone then return v end end end
	vec3 = function(x, y, z) return {x = x, y = y, z = z} end
	quat = function(x, y, z, w) return {x, y, z, w} end
	local start, spawned = 990, {[11] = {type = "lift", position = {0, 0, 0}}}
	local movers = {getServerTime = function() return 1000 end}
	function movers.sumoMoversStart(data) start = tonumber(data) end
	function movers.isPart(id) return spawned[id] ~= nil end
	SumoMovers = movers
	local gamestate, alivePlayers = {gameRunning = true, time = 3, players = {bot1 = {}, bot2 = {}}}, {}
	Sumo = {updateAlivePlayers = function() alivePlayers = {} for name in pairs(gamestate.players) do if name ~= "bot1" then table.insert(alivePlayers, name) end end end}
	local game = {send = function(data) table.insert(sent, data) end}
	extensions = {MPVehicleGE = {getVehicles = function() return {{gameVehicleID = 1, ownerName = "bot1"}} end, getOwnMap = function() return {[1] = true} end,
		getServerVehicleID = function(id) return id == 1 and "0-0" or nil end}, MPGameNetwork = game}
	MPConfig = {getNickname = function() return "bot1" end}
	commands = {setGameCamera = function() error("the camera must stay") end}
	local asked = {}
	core_vehicles = {spawnNewVehicle = function(model, options)
		table.insert(asked, options)
		game.send("Os:0:{}")
		table.insert(world, vehicle(30 + #world, model, options.pos.x))
	end}
	assert(dofile("tools/movertestbed/probe.lua") == "probe ready")
	moverProbe.parts = {lift}
	local s = moverProbe.sample()
	assert(s.serverTime == 1000 and s.start == 990 and #s.parts == 1 and s.parts[1].index == 1 and s.parts[1].known and not s.parts[1].serverID)
	assert(#s.cars == 1 and s.cars[1].own and s.cars[1].pos[1] == 0 and s.me == "bot1" and s.gameRunning and #s.players == 2)
	assert(#s.spectate == 1 and s.spectate[1] == "bot2", "the spectate list")
	assert(#queued == 1 and queued[1][1] == 11 and assert(loadstring or load)(queued[1][2]), "asks the part, with code that compiles")
	moverProbe.reply(11, {state = 1.5, ghost = false, clock = 999.9, center = {0, 0, -1}})
	s = moverProbe.sample()
	assert(s.parts[1].state == 1.5 and s.parts[1].clock == 999.9 and s.parts[1].center[3] == -1)
	assert(moverProbe.sample().parts[1].state == nil, "an answer is used once")
	-- the lift has moved since the parts started: the car goes where the lift's top is now
	local out = moverProbe.spawnCars({{name = "a", part = 1, position = {0, 0, 0.6}, heading = 0}, {name = "b", position = {9, 9, 1}, heading = 30}})
	local now = path.at(lift, 10) - path.at(lift, nil)
	assert(#out == 2 and out[1].id and math.abs(out[1].position[3] - (0.6 + now)) < 1e-9 and out[2].position[1] == 9, "parked where the parts are now")
	for i, facing in ipairs({0, 30}) do
		assert(asked[i].safeSpawn == false, "a safe spawn would move the car off its part")
		assert(math.abs(90 - math.deg(2 * math.atan2(asked[i].rot[3], asked[i].rot[4])) - facing) < 1e-9, "faces its heading")
	end
	game.send("Zp:still sent")
	assert(sent[#sent] == "Zp:still sent", "only the spawn packets are dropped")
	for _, packet in ipairs(sent) do assert(packet:sub(1, 2) ~= "Os", "BeamMP never hears of a test car") end
	s = moverProbe.sample()
	local spots = {}
	for _, c in ipairs(s.cars) do if c.spot then spots[c.spot] = true end end
	assert(spots.a and spots.b and getObjectByID(out[1].id).playerUsable == false)
	assert(moverProbe.clearCars() == 2 and deleted == 2 and #moverProbe.sample().cars == 1)
	SumoMovers, Sumo, extensions, MPConfig, commands, core_vehicles, moverProbe = nil, nil, nil, nil, nil, nil, nil
end

print("moverCheck_test: all passed")
