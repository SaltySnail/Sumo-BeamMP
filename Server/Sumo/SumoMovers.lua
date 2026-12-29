-- Moving arena parts, the optional Data/arenas/<arena>/moving.json. Every client simulates its own copy of the parts at the
-- time of this server's clock (lua/ge/extensions/SumoMovers.lua of the client), the server only sends what there is and when
-- it starts. The parts are props that BeamMP must not know about: one that arrives here as a player's car means that the
-- client can't hide them any more, see broken.
-- Pure Lua apart from the clock, so it can be tested standalone, see tests/moversServer_test.lua.
-- BeamMP loads every top-level .lua file of the plugin into one state, so Sumo.lua uses the global below.

SumoMovers = {}

SumoMovers.MAX_PARTS = 8 -- that cars can touch: each is a physics object on every client
SumoMovers.MAX_DECOR = 24 -- that only look like they move, see "decor" below
SumoMovers.start = nil -- time on our clock at which the parts of this round start moving
SumoMovers.motion = "always" -- of the arena of this round, see cleanMotion
-- Outside a round (arena editor, vote picture, between rounds) parts that move "always" run on this clock time: every client
-- gets the same, so they agree without a round. In a round they start when its arena is sent and keep that start, also at GO:
-- with another one they would have to travel to other places first.
SumoMovers.IDLE_START = 0
SumoMovers.roundParts = nil -- of the arena that is being played
SumoMovers.broken = false -- until the server restarts: arenas with moving parts are skipped and get no parts

-- lowest and highest value of every number a part needs
local FIELDS = {
	arm = {startAngle = {-360, 360}, speedStart = {0.01, 1.5}, speedEnd = {0.01, 1.5}, speedUpTime = {1, 3600}},
	lift = {travel = {0.1, 20}, wait = {0, 60}, move = {1, 60}, phase = {0, 3600}},
	slide = {heading = {-360, 360}, travel = {0.1, 60}, wait = {0, 60}, move = {0.5, 60}, phase = {0, 3600}},
	turntable = {startAngle = {-360, 360}, speedStart = {-1.5, 1.5}, speedEnd = {-1.5, 1.5}, speedUpTime = {1, 3600}},
	punch = {heading = {-360, 360}, travel = {0.1, 40}, wait = {0, 60}, warn = {0, 10}, out = {0.1, 10}, hold = {0, 60}, back = {0.3, 60}, phase = {0, 3600}},
	snap = {heading = {-360, 360}, from = {-180, 180}, to = {-180, 180}, wait = {0, 60}, warn = {0, 10}, out = {0.1, 10}, hold = {0, 60}, back = {0.3, 60}, phase = {0, 3600}},
	roll = {heading = {-360, 360}, startAngle = {-360, 360}, speedStart = {-6, 6}, speedEnd = {-6, 6}, speedUpTime = {1, 3600}},
	swing = {heading = {-360, 360}, angle = {1, 80}, period = {2, 120}, phase = {0, 3600}},
}
-- numbers a part may leave out, and what they are then
local OPTIONAL = {slide = {pitch = {-90, 90, 0}}, punch = {pitch = {-90, 90, 0}, windup = {0, 2, 0.25}}, snap = {windup = {0, 30, 4}}}
local OWN_MODEL = {slide = true, turntable = true, swing = true, punch = true, snap = true, roll = true} -- the others have a normal one: sumo_arm and sumo_lift

local function isNumber(value, low, high)
	return type(value) == "number" and value >= (low or -1e5) and value <= (high or 1e5) -- NaN is neither
end

local function isPlace(p) return type(p) == "table" and isNumber(p[1]) and isNumber(p[2]) and isNumber(p[3]) end

-- decoded: the contents of moving.json. Returns the parts with only the fields we know, or nil and what is wrong with it.
function SumoMovers.check(decoded)
	local list = type(decoded) == "table" and decoded.parts
	if type(list) ~= "table" or #list == 0 then return nil, "it has no list of parts" end
	local parts, solid, decor = {}, 0, 0
	for i, part in ipairs(list) do
		local fields = type(part) == "table" and FIELDS[part.type]
		if not fields then return nil, "part " .. i .. " has an unknown type" end
		local p = part.position
		if not isPlace(p) then
			return nil, "part " .. i .. " has no valid position"
		end
		-- decor: a shape without collision that the clients move themselves, no physics object. For what no car can reach
		if part.decor ~= nil and part.decor ~= true then return nil, "part " .. i .. " has no valid decor" end
		if part.decor then decor = decor + 1 else solid = solid + 1 end
		if part.decor and not (type(part.shape) == "string" and part.shape:match("^/art/[%w_/]+%.dae$") and not part.shape:find("..", 1, true)) then
			return nil, "part " .. i .. " has no valid shape"
		end
		if part.offset ~= nil and not (part.decor and isPlace(part.offset)) then return nil, "part " .. i .. " has no valid offset" end
		if part.upright ~= nil and not (part.decor and type(part.upright) == "boolean") then return nil, "part " .. i .. " has no valid upright" end
		if part.spin ~= nil and not (part.decor and part.type == "turntable" and isNumber(part.spin, -60, 60)) then return nil, "part " .. i .. " has no valid spin" end
		local model = part.model
		if not part.decor and (model ~= nil and not (type(model) == "string" and model:match("^sumo_[%w_]+$")) or not model and OWN_MODEL[part.type]) then
			return nil, "part " .. i .. " has no valid model"
		end
		if part.reach ~= nil and not (type(part.reach) == "number" and part.reach > 0 and part.reach <= 100) then return nil, "part " .. i .. " has no valid reach" end
		local clean = {type = part.type, model = not part.decor and part.model or nil, reach = not part.decor and part.reach or nil, position = {p[1], p[2], p[3]}}
		if part.decor then
			clean.decor, clean.shape, clean.upright, clean.spin = true, part.shape, part.upright or nil, part.spin
			clean.offset = part.offset and {part.offset[1], part.offset[2], part.offset[3]}
		end
		for name, limits in pairs(fields) do
			if not isNumber(part[name], limits[1], limits[2]) then
				return nil, string.format("%s of part %d has to be a number from %g to %g", name, i, limits[1], limits[2])
			end
			clean[name] = part[name]
		end
		for name, limits in pairs(OPTIONAL[part.type] or {}) do
			if part[name] ~= nil and not isNumber(part[name], limits[1], limits[2]) then return nil, "part " .. i .. " has no valid " .. name end
			clean[name] = part[name] or limits[3]
		end
		clean.deck = part.deck == true or nil -- one can drive on it at the height of its origin, but something stands on it
		if part.things ~= nil then -- what stands on a turntable, {{x, y, radius}, ...}: a car is reset beside it
			if part.type ~= "turntable" or part.decor or type(part.things) ~= "table" or #part.things == 0 or #part.things > 12 then return nil, "part " .. i .. " has no valid things" end
			clean.things = {}
			for _, thing in ipairs(part.things) do
				if not isPlace(thing) or thing[3] <= 0 then return nil, "part " .. i .. " has no valid things" end
				table.insert(clean.things, {thing[1], thing[2], thing[3]})
			end
		end
		if fields.out then
			for _, name in ipairs({"warnSound", "hitSound"}) do
				if part[name] ~= nil and not (type(part[name]) == "string" and part[name]:match("^[%w_]+$")) then return nil, "part " .. i .. " has no valid " .. name end
				clean[name] = part[name]
			end
			if part.crush ~= nil and not part.decor then -- a box in the world, whoever is in it when the part has closed is out
				local box = part.crush
				if type(box) ~= "table" or not (isPlace(box.from) and isPlace(box.to)) then return nil, "part " .. i .. " has no valid crush" end
				clean.crush = {from = {box.from[1], box.from[2], box.from[3]}, to = {box.to[1], box.to[2], box.to[3]}}
				if box.row ~= nil then -- the line of the teeth, {{x, y}, ...}: only a car they come down through is out
					if type(box.row) ~= "table" or #box.row < 2 or #box.row > 20 then return nil, "part " .. i .. " has no valid row" end
					clean.crush.row = {}
					for _, p in ipairs(box.row) do
						if type(p) ~= "table" or not (isNumber(p[1]) and isNumber(p[2])) then return nil, "part " .. i .. " has no valid row" end
						table.insert(clean.crush.row, {p[1], p[2]})
					end
				end
			end
		end
		table.insert(parts, clean)
	end
	if solid > SumoMovers.MAX_PARTS then return nil, "it has more than " .. SumoMovers.MAX_PARTS .. " parts" end
	if decor > SumoMovers.MAX_DECOR then return nil, "it has more than " .. SumoMovers.MAX_DECOR .. " decor parts" end
	return parts
end

-- When an arena's parts move, the "motion" of its entry in arenas.json, set in the arena editor: "always" (also outside rounds,
-- the default), "round" (only from GO on, they stand still before) or "off" (never).
local MOTIONS = {always = true, round = true, off = true}
function SumoMovers.cleanMotion(value) return MOTIONS[value] and value or "always" end

-- What goes along with the obstacles of an arena. running: whether this arena is the one being played. motion: see cleanMotion
function SumoMovers.message(parts, running, motion)
	if not parts or SumoMovers.broken then return nil end
	motion = SumoMovers.cleanMotion(motion)
	local start = nil
	if motion ~= "off" then
		start = running and SumoMovers.start or nil
		if not start and motion == "always" then start = SumoMovers.IDLE_START end
	end
	return {parts = parts, start = start}
end

local REACH, CAR, HEIGHT = 18, 4, 4 -- m: how far a part gets from its position unless it has its own "reach", a car, and how far above or below
local PUSHERS = {arm = true, slide = true, swing = true, turntable = true, punch = true, snap = true, roll = true}
local TILTS = {swing = true, snap = true, roll = true}

function SumoMovers.newRound(parts, motion) -- of the arena that will be played, or nil
	SumoMovers.roundParts, SumoMovers.motion = parts, SumoMovers.cleanMotion(motion)
	SumoMovers.start = parts and SumoMovers.motion == "always" and SumoMovers.now() or nil
end

-- Whether a part can be pushing something at this position: a wreck that moves there isn't driven by anyone
function SumoMovers.canPush(position)
	for _, part in ipairs(SumoMovers.roundParts or {}) do
		local x, y, z = position.x - part.position[1], position.y - part.position[2], position.z - part.position[3]
		if PUSHERS[part.type] and not part.decor and x * x + y * y < ((part.reach or REACH) + CAR + (part.travel or 0)) ^ 2
			and math.abs(z) < (TILTS[part.type] and (part.reach or REACH) or part.pitch and part.pitch ~= 0 and part.travel + HEIGHT or HEIGHT) then return true end
	end
	return false
end

-- Whether a car at this position can have been crushed: its client says that it is out, and it is not out of bounds
function SumoMovers.canCrush(position)
	for _, part in ipairs(SumoMovers.roundParts or {}) do
		local box, inside = part.crush, true
		for i, axis in ipairs({"x", "y", "z"}) do
			inside = inside and box and position[axis] and position[axis] > box.from[i] - CAR and position[axis] < box.to[i] + CAR
		end
		if inside then return true end
	end
	return false
end

function SumoMovers.isPart(spawnData) -- the text BeamMP gives to onVehicleSpawn
	return tostring(spawnData):find('"jbm"%s*:%s*"sumo_') ~= nil
end

-- A client that can't hide the parts from BeamMP, probably because of a BeamMP update, sends them as cars. True when that makes
-- these arenas unusable. One player alone could also have spawned a part as a car.
local reporters = {}
function SumoMovers.report(name, playerCount)
	if SumoMovers.broken then return false end
	reporters[name] = true
	local count = 0
	for _ in pairs(reporters) do count = count + 1 end
	SumoMovers.broken = count >= math.min(2, playerCount) or nil
	return SumoMovers.broken == true
end

local clock, before = nil, 0
function SumoMovers.now()
	clock = clock or MP.CreateTimer()
	local time = clock:GetCurrent()
	if time > 600 then -- the timer gets less precise the longer it runs, that would be days on a server
		before, time = before + time, 0
		clock:Start()
	end
	return before + time
end

-- The clients show GO at the end of the round's tick that begins at time 0. Called at every tick: the one before
-- that sends the start a second ahead, so it is there in time. Only for parts that stand still until GO.
function SumoMovers.tick(time)
	if time ~= -1 or not SumoMovers.roundParts or SumoMovers.motion ~= "round" then return end
	SumoMovers.start = SumoMovers.now() + 1
	MP.TriggerClientEvent(-1, "sumoMoversStart", string.format("%.4f", SumoMovers.start))
end

function sumoMoverPing(playerID, data) -- how a client finds out the time of our clock
	if type(data) ~= "string" or #data > 32 or not tonumber(data) then return end
	MP.TriggerClientEvent(playerID, "sumoMoverPong", data .. ";" .. string.format("%.6f", SumoMovers.now()))
end
