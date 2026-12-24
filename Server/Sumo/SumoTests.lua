-- The tests of the admin menu's Tests tab. Add a test by adding an entry to this list, the menu shows it by itself.
--
--   id           unique, never shown
--   name         shown in the menu and in the results
--   description  one line below the name
--   perCarAndArena  true when the test repeats for every selected car on every selected arena, so the menu can estimate how long it takes
--   run(t)       the test, it can take as long as it wants:
--     t.check(name, problem)   a result: passed when problem is nil, else failed. A test needs at least one.
--     t.arenas, t.classes      names of the arenas and classes selected in the menu
--     t.waitTime               the seconds selected in the menu
--     t.arena(arena)           the arena's data: spawnLocations and goals
--     t.cars(class)            paths of the cars in a class
--     t.carName(path)          a short name for the results
--     t.readCar(path)          the car's config, or nil and the problem
--     t.showArena(arena)       shows an arena and moves the camera to it
--     t.carsOnSpawns(config, arena, seconds)  a car on every spawn: a list of {spawn, problem}, or nil and the problem
--     t.status(text)           what the test is doing now
--     t.wait(seconds)
--     t.ask(action, args, timeout)  runs an action in the admin's game, add those to Client/lua/ge/extensions/SumoTests.lua
--
-- An error in a test counts as a failure, the tests after it still run.

SumoTests = {
	{
		id = "carsOnSpawns",
		name = "Cars on all spawns",
		description = "Puts every car on every spawn. Fails when a car doesn't spawn, flips over, falls or moves away.",
		perCarAndArena = true,
		run = function(t)
			for _, arena in ipairs(t.arenas) do
				t.status(arena)
				t.showArena(arena)
				for _, class in ipairs(t.classes) do
					local cars = t.cars(class)
					for number, path in ipairs(cars) do
						t.status(arena .. ", " .. class .. ", car " .. number .. " of " .. #cars)
						local car = t.carName(path)
						local config, problem = t.readCar(path)
						local bad
						if config then bad, problem = t.carsOnSpawns(config, arena, t.waitTime) end
						if not bad then
							t.check(arena .. ", " .. car, problem)
						elseif #bad == 0 then
							t.check(arena .. ", " .. car)
						else
							for _, result in ipairs(bad) do
								t.check(arena .. ", spawn " .. result.spawn .. ", " .. car, result.problem)
							end
						end
					end
				end
			end
		end,
	},
	{
		id = "carFiles",
		name = "Car files exist",
		description = "Checks that the file of every car in the classes exists and is for the right vehicle.",
		run = function(t)
			for _, class in ipairs(t.classes) do
				for _, path in ipairs(t.cars(class)) do
					local config, problem = t.readCar(path)
					local folder = path:match("^vehicles/([^/]+)/")
					local model = config and (config.model or config.mainPartName)
					if config and not model then
						problem = "has no model"
					elseif config and model ~= folder then
						problem = "is a " .. tostring(model) .. ", but is in the " .. tostring(folder) .. " folder"
					end
					t.check(class .. ", " .. t.carName(path), problem)
				end
			end
		end,
	},
}
