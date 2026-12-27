-- Tests for the car pictures: Server/Sumo/SumoArenaPictures.lua and the client's SumoPictures.lua, with the game faked.
-- Run from the repository root with any Lua 5.3 interpreter:
--   lua tests/carPictures_test.lua
dofile("Server/Sumo/SumoArenaPictures.lua")
local P = SumoArenaPictures
local JPG = "\255\216\255\224"

-- the server side, with files in memory
do
	local files = {}
	local realOpen = io.open
	io.open = function(path, mode)
		if mode:find("w") then
			return {write = function(_, data) files[path] = data end, close = function() end}
		end
		if not files[path] then return nil end
		return {read = function() return files[path] end, close = function() end}
	end
	local ok, err = pcall(function()
		local car, other = "vehicles/bx/Stunt Rod.pc", "vehicles/bx/New.pc"
		local jpg = "D/vehicles/bx/Stunt Rod.jpg"
		files[jpg] = JPG .. "hand made"
		local before = P.carVersions("D/", {A = {car, other}, B = {car}})
		assert(before[car] ~= "" and before[other] == "", "a car without a picture is listed too")
		assert(P.decodeBase64(P.getCar("D/", car).base64) == files[jpg])
		assert(P.getCar("D/", car).version == before[car])
		assert(P.getCar("D/", other) == nil)

		assert(P.saveCar("D/", car, P.encodeBase64(JPG .. "one")))
		assert(files[jpg] == JPG .. "one" and files[jpg .. ".bak"] == JPG .. "hand made")
		assert(P.carVersions("D/", {A = {car}})[car] ~= before[car], "a new version")
		assert(P.decodeBase64(P.getCar("D/", car).base64) == JPG .. "one")
		assert(P.saveCar("D/", car, P.encodeBase64(JPG .. "two")))
		assert(files[jpg .. ".bak"] == JPG .. "hand made", "the backup stays the first picture")

		files["D/vehicles/bx/Png.jpg"] = "\137PNG\r\n\26\nx"
		assert(P.getCar("D/", "vehicles/bx/Png.pc"), "a PNG named .jpg works too")

		assert(P.saveCar("D/", other, P.encodeBase64(JPG .. "new")))
		assert(files["D/vehicles/bx/New.jpg.bak"] == nil, "nothing to back up")
		assert(not P.saveCar("D/", other, P.encodeBase64("<html>")))
		assert(files["D/vehicles/bx/New.jpg"] == JPG .. "new", "a rejected picture keeps the old one")
	end)
	io.open = realOpen
	assert(ok, err)
end

-- the client side ---------------------------------------------------------------------------------
local game -- the fake game of the test that is running

local function start(options)
	options = options or {}
	game = {now = 0, sent = {}, spawned = {}, ui = {}, handlers = {}, files = {}, shots = {}, time = {time = 0.4, play = true}, job = nil,
		roundActive = false, randomVehicles = false, ownCar = options.ownCar ~= false, car = "mine"}
	log = function() end
	vec3 = function(x, y, z) return {x = x, y = y, z = z} end
	quatFromDir = function(dir) return dir end
	ColorI = function(...) return {...} end
	jsonDecode = function(data) -- tables are passed as they are, a config is the string "model:<name>"
		if type(data) ~= "string" then return data end
		local model = data:match("^model:(.+)$")
		return model and {model = model} or nil
	end
	jsonEncode = function(data) return data end
	guihooks = {trigger = function(name, data) game.ui[name] = data end}
	FS = {
		removeFile = function(_, f) game.files[f] = nil end,
		fileExists = function(_, f) return game.files[f] ~= nil end,
		directoryExists = function() return true end
	}
	RenderViewManagerInstance = {getView = function() return nil end}
	extensions = {load = function() end}
	render_renderViews = {takeScreenshot = function(o, done)
		table.insert(game.shots, {car = game.car, options = o, time = game.time.time, environment = game.environment, now = game.now})
		if game.onShot then game.onShot() end
		game.files[o.filename] = JPG .. game.car
		done(true)
	end}
	package.loaded.mime = {b64 = P.encodeBase64, unb64 = P.decodeBase64}
	core_environment = {
		getTimeOfDay = function() return {time = game.time.time, play = game.time.play} end,
		setTimeOfDay = function(t) game.time = t end
	}
	core_jobsystem = {create = function(f)
		game.job = coroutine.create(function() f({sleep = function(s) game.now = game.now + s coroutine.yield() end}) end)
	end}
	os.clock = function() return game.now end
	getPlayerVehicle = function()
		return {
			getSpawnWorldOOBB = function() return {getPoint = function(_, i)
				return {x = (i % 2) * 2, y = (math.floor(i / 2) % 2) * 5, z = math.floor(i / 4) * 1.5}
			end} end,
			getDirectionVector = function() return {x = 0, y = 1, z = 0} end,
			getJBeamFilename = function() return game.car end,
			getID = function() return 7 end,
			getDynDataFieldbyName = function() return "PLATE" end,
			queueLuaCommand = function() end
		}
	end
	Sumo = {
		getSumoPictureContext = function()
			return {admin = true, ownCar = game.ownCar, roundActive = game.roundActive, randomVehicles = game.randomVehicles, arenaData = {}}
		end,
		captureSumoVehicleConfig = function() return {model = "mine"} end,
		spawnVehicleConfig = function(config)
			table.insert(game.spawned, config)
			game.car = config.model
		end
	}
	TriggerServerEvent = function(name, data)
		table.insert(game.sent, {name = name, data = data})
		if name == "requestSumoPictureCar" then
			local model = data:match("^vehicles/([^/]+)/")
			game.handlers.sumoPictureCar({path = data, config = model == "broken" and "" or "model:" .. model})
		end
	end
	MPGameNetwork = true
	AddEventHandler = function(name, f) game.handlers[name] = f end
	game.pictures = dofile("Client/lua/ge/extensions/SumoPictures.lua")
	return game.pictures
end

local function run()
	while game.job do
		local job = game.job
		while coroutine.status(job) ~= "dead" do
			local ok, err = coroutine.resume(job)
			assert(ok, err)
		end
		if game.job == job then game.job = nil end
	end
end

local function sentOf(name)
	local found = {}
	for _, event in ipairs(game.sent) do if event.name == name then table.insert(found, event.data) end end
	return found
end

local realClock, realOpen = os.clock, io.open
io.open = function(path, mode)
	if mode:find("w") then
		return {write = function(_, data) game.files[path] = data end, close = function() end}
	end
	if not game.files[path] then return nil end
	return {read = function() return game.files[path] end, close = function() end}
end
local ok, err = pcall(function()
	local cars = {["vehicles/a/A.pc"] = "abc", ["vehicles/b/B b.pc"] = "", ["vehicles/c/C.pc"] = ""}

	-- filling in: only the cars without a picture, and my own car and the time of day come back
	local pictures = start()
	game.handlers.setSumoCarPictures(cars)
	assert(game.ui.sumoPictureStatus.carsMissing == 2)
	pictures.takeMissingCars()
	run()
	local saved = sentOf("sumoSaveCarPicture")
	assert(#saved == 2 and saved[1].car == "vehicles/b/B b.pc" and saved[2].car == "vehicles/c/C.pc")
	assert(P.decodeBase64((saved[2].data:gsub("-", "Z"))) == JPG .. "c", "the picture is of that car")
	assert(game.spawned[3].model == "mine" and game.spawned[3].licenseName == "PLATE")
	assert(game.time.time == 0.4 and game.time.play == true)
	assert(game.shots[1].time == game.shots[2].time and game.shots[1].time ~= 0.4, "the same light for every car")
	assert(game.shots[1].options.focusObjects[1] and game.shots[1].options.clearColor, "only the car on a plain background")
	assert(game.ui.sumoPictureStatus.busy == false and game.ui.sumoPictureStatus.cars == false)

	-- the weather of an arena that is shown is put aside for the cars, see SumoEnvironment.lua
	pictures = start()
	game.environment = "Christmas snow"
	SumoEnvironment = {
		keep = function() local kept = game.environment return function() game.environment = kept end end,
		restore = function() game.environment = "level" end,
	}
	game.handlers.setSumoCarPictures(cars)
	pictures.takeMissingCars()
	run()
	SumoEnvironment = nil
	assert(#game.shots == 2 and game.shots[1].environment == "level" and game.shots[2].environment == "level", "cars in the level's own weather")
	assert(game.environment == "Christmas snow" and game.time.time == 0.4, "the arena's weather and the time come back")

	-- an arena picture from the admin's view: in the arena's saved weather, then back to what the admin menu previewed
	pictures = start()
	game.environment = "preview"
	SumoEnvironment = {
		keep = function() local kept = game.environment return function() game.environment = kept end end,
		restore = function() game.environment = "level" end,
		applyForPicture = function(name) game.environment = "picture of " .. name return true end, -- a night arena at dusk
	}
	Sumo.getSumoPictureContext = function() return {admin = true, obstaclesArena = "SnowGlobe", arenaData = {}} end
	core_camera = {getPosition = function() return {x = 0, y = 0, z = 0} end, getQuat = function() return {} end, getFovDeg = function() return 60 end}
	scenetree = {getAllObjects = function() return {} end}
	pictures.takeFromMyView("SnowGlobe")
	run()
	SumoEnvironment = nil
	assert(#game.shots == 1 and game.shots[1].environment == "picture of SnowGlobe", "the arena in its own weather, got " .. tostring(game.shots[1] and game.shots[1].environment))
	assert(game.shots[1].now >= 3.5, "the camera gets time to adjust to the dusk, shot at " .. game.shots[1].now)
	assert(game.environment == "preview", "the preview comes back")

	-- retake all takes every car
	pictures = start()
	game.handlers.setSumoCarPictures(cars)
	pictures.takeAllCars()
	run()
	assert(#sentOf("sumoSaveCarPicture") == 3)

	-- a config that is gone doesn't stop the others
	pictures = start()
	game.handlers.setSumoCarPictures({["vehicles/broken/X.pc"] = "", ["vehicles/c/C.pc"] = ""})
	pictures.takeMissingCars()
	run()
	assert(#sentOf("sumoSaveCarPicture") == 1 and game.ui.sumoPictureStatus.text:find("Failed: X", 1, true))

	-- stop finishes the car it is at
	pictures = start()
	game.handlers.setSumoCarPictures(cars)
	game.onShot = function() pictures.stopCars() end
	pictures.takeAllCars()
	run()
	assert(#sentOf("sumoSaveCarPicture") == 1 and game.car == "mine")

	-- a round that starts meanwhile: nothing is uploaded, and only a round with everyone's own car needs mine back
	for _, randomVehicles in ipairs({true, false}) do
		pictures = start()
		game.handlers.setSumoCarPictures(cars)
		game.onShot = function() game.roundActive, game.randomVehicles = true, randomVehicles end
		pictures.takeAllCars()
		run()
		assert(#sentOf("sumoSaveCarPicture") == 0)
		assert((game.car == "mine") == not randomVehicles)
		assert(game.time.time == 0.4)
	end

	-- something going wrong still gives everything back
	pictures = start()
	game.handlers.setSumoCarPictures(cars)
	game.onShot = function() error("broken") end
	pictures.takeAllCars()
	run()
	assert(game.car == "mine" and game.time.time == 0.4 and game.ui.sumoPictureStatus.busy == false)
	assert(game.ui.sumoPictureStatus.text == "Failed")

	-- without a car of my own nothing happens
	pictures = start({ownCar = false})
	game.handlers.setSumoCarPictures(cars)
	pictures.takeAllCars()
	assert(game.job == nil and #game.spawned == 0)

	-- cars saved while pictures are being taken get theirs afterwards
	pictures = start()
	game.handlers.setSumoCarPictures(cars)
	pictures.takeCar("vehicles/a/A.pc")
	game.handlers.retakeSumoCarPicture("vehicles/c/C.pc")
	run()
	saved = sentOf("sumoSaveCarPicture")
	assert(#saved == 2 and saved[2].car == "vehicles/c/C.pc" and game.car == "mine")

	-- downloading: one at a time, arenas and cars together, and safe file names
	pictures = start()
	game.handlers.setSumoArenaPictures({Grid = "a1"})
	game.handlers.setSumoCarPictures({["vehicles/b/B b.pc"] = "b1", ["vehicles/c/C.pc"] = "", ["../../x.pc"] = "c1"})
	assert(#game.sent == 1, "one at a time")
	game.handlers.setSumoArenaPictures({Grid = "a1"})
	assert(#game.sent == 1, "not asked twice")
	game.handlers.setSumoArenaPicture({arena = "Grid", version = "a1", data = P.encodeBase64(JPG)})
	assert(game.sent[2].name == "requestSumoCarPicture" and game.sent[2].data == "vehicles/b/B b.pc")
	game.handlers.setSumoCarPicture({car = "vehicles/b/B b.pc", version = "b1", data = P.encodeBase64(JPG)})
	assert(#game.sent == 2, "nothing left")
	assert(game.ui.sumoArenaPictures.Grid == "/temp/sumo/pictures/Grid_a1.jpg")
	assert(game.ui.sumoCarPictures["vehicles/b/B b.pc"] == "/temp/sumo/pictures/car_b_B_b_b1.jpg")
	game.handlers.setSumoCarPictures({["vehicles/b/B b.pc"] = "b2"})
	assert(game.ui.sumoCarPictures["vehicles/b/B b.pc"]:find("b1"), "the old picture stays until the new one is here")
	game.handlers.setSumoCarPictures({})
	assert(next(game.ui.sumoCarPictures) == nil, "a removed car is forgotten")

	-- the camera sees the whole car, from its front right, and fills the picture
	for _, angle in ipairs({0, 1, 2.5, 4}) do
		local forward = {x = math.sin(angle), y = math.cos(angle)}
		local right = {x = forward.y, y = -forward.x}
		local corners = {}
		for i = 0, 7 do
			local along, across = (i % 2) * 5 - 2.5, (math.floor(i / 2) % 2) * 2 - 1
			corners[#corners + 1] = {x = 100 + forward.x * along + right.x * across, y = 50 + forward.y * along + right.y * across, z = math.floor(i / 4) * 1.5}
		end
		local cam = pictures.frameCar(corners, forward, 20, 16 / 9)
		local out = {x = cam.pos.x - 100, y = cam.pos.y - 50}
		assert(out.x * forward.x + out.y * forward.y > 2, "in front")
		assert(out.x * right.x + out.y * right.y > 2, "on the right")
		local f, widest = cam.dir, 0
		local len = math.sqrt(f.x * f.x + f.y * f.y)
		local r = {x = f.y / len, y = -f.x / len}
		local u = {x = r.y * f.z, y = -r.x * f.z, z = r.x * f.y - r.y * f.x}
		for _, p in ipairs(corners) do
			local d = {x = p.x - cam.pos.x, y = p.y - cam.pos.y, z = p.z - cam.pos.z}
			local depth = d.x * f.x + d.y * f.y + d.z * f.z
			local tanV = math.tan(math.rad(10))
			local h = math.abs(d.x * r.x + d.y * r.y) / depth / (tanV * 16 / 9)
			local v = math.abs(d.x * u.x + d.y * u.y + d.z * u.z) / depth / tanV
			assert(depth > 0 and h < 1 and v < 1, "outside the picture")
			widest = math.max(widest, h, v)
		end
		assert(widest > 0.85, "too small")
	end
end)
if ok then ok, err = pcall(function()
	-- the script can be loaded after the server sent its lists on joining: ask for them instead of assuming there are no cars
	local cars = {["vehicles/a/A.pc"] = "abc", ["vehicles/b/B.pc"] = "def"}
	local pictures = start()
	pictures.sendToUi()
	assert(game.ui.sumoPictureStatus.carsKnown == false)
	assert(#sentOf("requestSumoPictureLists") == 1)
	pictures.sendToUi()
	assert(#sentOf("requestSumoPictureLists") == 1, "not again right away")

	pictures = start()
	pictures.takeAllCars()
	run()
	assert(#game.shots == 0 and #sentOf("requestSumoPictureLists") == 1)
	assert(not tostring(game.ui.toastrMsg.msg):find("already"))
	game.handlers.setSumoCarPictures(cars)
	run()
	assert(#game.shots == 2 and #sentOf("sumoSaveCarPicture") == 2, "retakes the cars that have a picture too")
	assert(game.ui.sumoPictureStatus.carsKnown == true)
	game.handlers.setSumoCarPictures(cars)
	run()
	assert(#game.shots == 2, "only once")
	pictures.sendToUi()
	assert(#sentOf("requestSumoPictureLists") == 1, "the list is known now")

	pictures = start()
	pictures.takeAllCars()
	game.now = 60
	game.handlers.setSumoCarPictures(cars)
	run()
	assert(#game.shots == 0, "doesn't start out of nowhere much later")
	pictures.takeAllCars()
	run()
	assert(#game.shots == 2)

	pictures = start()
	game.handlers.setSumoCarPictures({})
	pictures.takeAllCars()
	assert(not game.ui.toastrMsg.msg:find("already"), "no cars is something else than no missing pictures")
end) end
os.clock, io.open = realClock, realOpen
assert(ok, err)

print("carPictures tests passed")
