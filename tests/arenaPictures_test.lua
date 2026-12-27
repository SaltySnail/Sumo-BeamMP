-- Tests for Server/Sumo/SumoArenaPictures.lua and the camera of the client's SumoPictures.lua.
-- Run from the repository root with any Lua 5.3 interpreter:
--   lua tests/arenaPictures_test.lua
dofile("Server/Sumo/SumoArenaPictures.lua")
local P = SumoArenaPictures

-- base64
assert(P.encodeBase64("Man") == "TWFu")
assert(P.encodeBase64("Ma") == "TWE=")
assert(P.encodeBase64("M") == "TQ==")
do
	local all = {}
	for i = 0, 255 do all[#all + 1] = string.char(i) end
	for cut = 0, 2 do
		local bytes = table.concat(all):sub(1, 256 - cut)
		assert(P.decodeBase64(P.encodeBase64(bytes)) == bytes, "round trip " .. cut)
	end
end
for _, bad in ipairs({"", "abc", "ab!=", "a===", "=abc"}) do
	assert(P.decodeBase64(bad) == nil, "should be rejected: " .. bad)
end

-- saving, reading back and rejecting
do
	local root = os.tmpname():gsub("\\", "/") .. "_sumo/"
	local arenaDir = root .. "arenas/Test"
	local hasLfs, lfs = pcall(require, "lfs")
	if hasLfs then
		for _, dir in ipairs({root:sub(1, -2), root .. "arenas", arenaDir}) do lfs.mkdir(dir) end
	else
		os.execute(package.config:sub(1, 1) == "\\" and ('mkdir "' .. arenaDir:gsub("/", "\\") .. '"') or ('mkdir -p "' .. arenaDir .. '"'))
	end
	assert(P.get(root, "Test") == nil, "no picture yet")
	local jpg = "\255\216\255\224" .. ("\0\r\n\26x"):rep(100)
	assert(P.save(root, "Test", P.encodeBase64(jpg)))
	local first = P.versions(root, {"Test", "Other"})
	assert(first.Test and first.Other == nil)
	P.forget()
	assert(P.get(root, "Test").version == first.Test, "same version when read from disk")
	assert(P.decodeBase64(P.get(root, "Test").base64) == jpg, "bytes survive the disk")
	assert(not P.save(root, "Test", P.encodeBase64("<html>")), "not a jpg")
	assert(not P.save(root, "Test", P.encodeBase64("\255\216\255" .. ("x"):rep(P.MAX_BYTES))), "too big")
	assert(not P.save(root, "Test", nil))
	assert(P.get(root, "Test").version == first.Test, "a rejected picture keeps the old one")
	assert(P.save(root, "Test", P.encodeBase64(jpg .. "y")))
	assert(P.get(root, "Test").version ~= first.Test, "a new picture gets a new version")
	os.remove(arenaDir .. "/picture.jpg")
end

-- the launcher crashes on "Zp" in a long message, so an upload never contains it and still arrives intact
do
	package.loaded.mime = {b64 = P.encodeBase64}
	local upload = dofile("Client/lua/ge/extensions/SumoPictures.lua").encodeForUpload
	local bytes = "\255\216\255" .. P.decodeBase64(("ZpZZppZ+"):rep(100))
	assert(P.encodeBase64(bytes):find("Zp", 1, true), "the test picture has the problem")
	local text = upload(bytes)
	assert(not text:find("Z", 1, true))
	local written
	local realOpen = io.open
	io.open = function() return {write = function(_, data) written = data end, close = function() end} end
	local saved = P.save("", "Test", text)
	io.open = realOpen
	assert(saved and written == bytes, "same picture after the upload")
end

-- the camera sees every goal and spawn of an arena
do
	local frameArena = dofile("Client/lua/ge/extensions/SumoPictures.lua").frameArena
	local function dot(a, b) return a.x * b.x + a.y * b.y + a.z * b.z end
	local function check(label, arena)
		local fov, aspect = 40, 16 / 9
		local cam = assert(frameArena(arena, fov, aspect), label)
		local f = cam.dir
		assert(math.abs(dot(f, f) - 1) < 1e-9 and f.z < 0, label .. ": looks down")
		local len = math.sqrt(f.x * f.x + f.y * f.y)
		local r = {x = f.y / len, y = -f.x / len, z = 0}
		local u = {x = r.y * f.z, y = -r.x * f.z, z = r.x * f.y - r.y * f.x}
		local tanV = math.tan(math.rad(fov) / 2)
		local widest = 0
		for _, list in ipairs({arena.goals or {}, arena.spawnLocations or {}}) do
			for _, p in ipairs(list) do
				local d = {x = p.x - cam.pos.x, y = p.y - cam.pos.y, z = p.z - cam.pos.z}
				local depth = dot(d, f)
				assert(depth > 0, label .. ": behind the camera")
				local h, v = math.abs(dot(d, r)) / depth / (tanV * aspect), math.abs(dot(d, u)) / depth / tanV
				assert(h < 1 and v < 1, label .. ": outside the picture")
				widest = math.max(widest, h, v)
			end
		end
		return widest
	end
	assert(check("wide", {goals = {{x = -100, y = 0, z = 400}, {x = 100, y = 20, z = 410}}}) > 0.6, "wide arena fills the picture")
	assert(check("deep", {goals = {{x = 0, y = -100, z = 400}, {x = 20, y = 100, z = 410}}}) > 0.6, "deep arena fills the picture")
	check("one point", {goals = {{x = 5, y = 5, z = 400}}})
	assert(frameArena({}, 40, 1.7) == nil and frameArena(nil, 40, 1.7) == nil, "nothing to look at")
	-- the real arenas
	local file = assert(io.open("Server/Sumo/Data/arenas.json", "r"))
	local text, count = file:read("*a"), 0
	file:close()
	for name, body in text:gmatch('"([%w_%-]+)"%s*:%s*(%b{})') do
		local points = {}
		for point in body:sub(2, -2):gmatch("%b{}") do
			local function num(key) return tonumber(point:match('"' .. key .. '"%s*:%s*([%-%d%.eE+]+)')) end
			if num("x") then points[#points + 1] = {x = num("x"), y = num("y"), z = num("z")} end -- not its "environment"
		end
		if #points > 0 then
			count = count + 1
			print(string.format("%-14s fills %.0f%% of the picture", name, check(name, {goals = points}) * 100))
		end
	end
	assert(count >= 12, "found only " .. count .. " arenas")
end

-- something in the way: only then another angle or cutting away what is in front
do
	local chooseCamera = dofile("Client/lua/ge/extensions/SumoPictures.lua").chooseCamera
	local arena = {goals = {{x = -100, y = -50, z = 400}, {x = 100, y = 50, z = 400}, {x = 0, y = 0, z = 400}}}
	local function room(size, height) -- blocked by the walls and roof of a room around the arena
		return function(from, to)
			local function inside(p) return math.abs(p.x) < size and math.abs(p.y) < size and p.z < height end
			return inside(from) == inside(to)
		end
	end
	local open = chooseCamera(arena, 40, 16 / 9, function() return true end)
	assert(open.nearPlane == 0.1 and open.visible == 1, "nothing in the way, nothing cut away")
	local enclosed = chooseCamera(arena, 40, 16 / 9, room(110, 520))
	assert(enclosed.nearPlane > 1 and enclosed.visible == 1, "looks through the wall")
	for _, p in ipairs(arena.goals) do
		local depth = (p.x - enclosed.pos.x) * enclosed.dir.x + (p.y - enclosed.pos.y) * enclosed.dir.y + (p.z - enclosed.pos.z) * enclosed.dir.z
		assert(depth > enclosed.nearPlane + 10, "the arena itself is not cut away")
	end
	assert(chooseCamera({}, 40, 16 / 9, room(110, 520)) == nil)
end

-- cars near the arena go up while its picture is taken and come back exactly where they were
do
	local V = {}
	local function vec(x, y, z) return setmetatable({x = x, y = y, z = z}, V) end
	V.__sub = function(a, b) return vec(a.x - b.x, a.y - b.y, a.z - b.z) end
	V.__unm = function(a) return vec(-a.x, -a.y, -a.z) end
	V.__index = {length = function(a) return math.sqrt(a.x * a.x + a.y * a.y + a.z * a.z) end}
	local Q = {__mul = function() return {x = 0, y = 0, z = 0, w = 1} end}
	Q.__index = {inversed = function(q) return q end}
	vec3 = vec
	quatFromDir = function() return setmetatable({}, Q) end
	local function car(x, y, z)
		return {pos = vec(x, y, z), getPosition = function(c) return c.pos end, getDirectionVector = function() return vec(0, 1, 0) end,
			getDirectionVectorUp = function() return vec(0, 0, 1) end, getRefNodeId = function() return 0 end,
			setClusterPosRelRot = function(c, _, px, py, pz) c.pos = vec(px, py, pz) end, applyClusterVelocityScaleAdd = function() end}
	end
	local cars, handlers = {}, {}
	local context = {roundActive = false, arenaData = {A = {goals = {{x = 0, y = 0, z = 400}, {x = 100, y = 50, z = 400}}}, B = {goals = {{x = 5000, y = 0, z = 0}}}}}
	MPGameNetwork, AddEventHandler = true, function(name, handler) handlers[name] = handler end
	MPVehicleGE = {getOwnMap = function() local own = {} for id in pairs(cars) do own[id] = true end return own end}
	be = {getObjectByID = function(_, id) return cars[id] end}
	guihooks = {trigger = function() end}
	Sumo = {getSumoPictureContext = function() return context end}
	local pictures = dofile("Client/lua/ge/extensions/SumoPictures.lua")
	local function at(id, x, y, z) local p = cars[id].pos return p.x == x and p.y == y and p.z == z end
	local function start() cars = {near = car(10, 20, 401), far = car(3000, 0, 5)} handlers.sumoClearArenaForPicture("A") end

	start()
	assert(at("near", 10, 20, 1401) and at("far", 3000, 0, 5), "only the car near the arena moves")
	cars.near.pos = vec(10, 20, 1390)
	cars.new = car(50, 0, 401)
	pictures.onUpdate(0.3)
	assert(at("near", 10, 20, 1401) and at("new", 50, 0, 1401), "held up, and a car that appears meanwhile moves too")
	handlers.sumoClearArenaForPicture("B")
	assert(at("near", 10, 20, 1401), "stays up between the arenas, without going higher")
	cars.new = nil
	handlers.sumoArenaPicturesDone("nil")
	assert(at("near", 10, 20, 401) and at("far", 3000, 0, 5), "back where it was")
	pictures.onUpdate(0.3)
	assert(at("near", 10, 20, 401), "and left alone")

	start()
	for _ = 1, 31 do pictures.onUpdate(1) end
	assert(at("near", 10, 20, 401), "comes back by itself when the admin is gone")

	start()
	context.roundActive = true
	cars.near.pos = vec(100, 50, 402) -- the round put it on its spawn
	pictures.onUpdate(0.3)
	assert(at("near", 100, 50, 402), "a round keeps the car it placed")
	context.roundActive = false
	start()
	context.roundActive = true
	pictures.onUpdate(0.3)
	assert(at("near", 10, 20, 401), "a round brings back a car that is still up")
end

print("arenaPictures tests passed")
