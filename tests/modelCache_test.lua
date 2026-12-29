-- Converted models of an older version of the mod are deleted, and only those (SumoModelCache.lua).
local files, written, removals, locked = {}, nil, {}, {}
FS = {
	fileExists = function(_, path) return files[path] ~= nil end,
	removeFile = function(_, path)
		removals[#removals + 1] = path
		if not locked[path] then files[path] = nil end
	end,
}
jsonReadFile = function(path) return files[path] end
jsonWriteFile = function(path, data)
	local copy = {}
	for k, v in pairs(data) do copy[k] = v end
	files[path], written = copy, true
end
log = function() end

local function start(models)
	files["/art/sumoModels.json"], written, removals = models, nil, {}
	local cache = dofile("Client/lua/ge/extensions/SumoModelCache.lua")
	cache.onExtensionLoaded()
end

local RAMP, BRIDGE, CAR = "/temp/art/Pack/Ramp.cdae", "/temp/art/Pack/Bridge.cdae", "/temp/vehicles/sumo_x/sumo_x.cdae"
files[RAMP], files[BRIDGE], files[CAR], files["/temp/art/other/mod.cdae"] = "old", "old", "old", "x"
local models = {["art/Pack/Ramp.dae"] = "a1", ["art/Pack/Bridge.dae"] = "b1", ["vehicles/sumo_x/sumo_x.dae"] = "c1", ["art/Pack/Never.dae"] = "d1"}

start(models)
assert(not files[RAMP] and not files[BRIDGE] and not files[CAR], "the first time nothing is known, so all of ours are deleted")
assert(files["/temp/art/other/mod.cdae"], "models of others stay")

files[RAMP], files[BRIDGE], files[CAR] = "new", "new", "new"
start(models)
assert(#removals == 0 and not written, "the same version changes nothing")

models["art/Pack/Ramp.dae"] = "a2"
start(models)
assert(#removals == 1 and removals[1] == RAMP and files[BRIDGE], "only the model that changed")

files[RAMP], locked[RAMP] = "new", true
models["art/Pack/Ramp.dae"] = "a3"
start(models)
assert(files[RAMP])
locked[RAMP] = nil
start(models)
assert(not files[RAMP], "one that could not be deleted is tried again")

start(nil)
assert(#removals == 0, "without the list nothing happens")
print("ok")
