-- Makes the game use the models of this version of the mod. BeamNG converts every .dae once and keeps the result in temp/ of
-- the user folder. It never noticed that a model of ours changed, as the files in our zips always have the same date. So players
-- who had been on an older version kept its models: a ramp that used to be tilted by the arena was flat, for example.
-- tools/build_packs.py puts a fingerprint of every model in MODELS. The converted ones of models that are not the same as the
-- last time are deleted here, before an arena or car needs them, and the game converts them again.
local M = {}

local MODELS = "/art/sumoModels.json" -- path of a .dae -> fingerprint, made by tools/build_packs.py
local SEEN = "/temp/sumo/models.json" -- the same, of the last time. In temp/ too, so both are gone when that is emptied

local function readJson(path)
	local ok, data = pcall(function() return FS:fileExists(path) and jsonReadFile(path) end)
	return ok and type(data) == "table" and data or nil
end

-- Returns how many converted models were deleted
function M.refresh()
	local models = readJson(MODELS)
	if not models then return 0 end
	local seen, deleted, changed = readJson(SEEN) or {}, 0, false
	for path, fingerprint in pairs(models) do
		if seen[path] ~= fingerprint then
			local cached = "/temp/" .. path:gsub("%.[dD][aA][eE]$", ".cdae")
			local isGone = true
			if FS:fileExists(cached) then
				FS:removeFile(cached)
				isGone = not FS:fileExists(cached)
				if isGone then deleted = deleted + 1 end
			end
			if isGone then -- otherwise it is tried again the next time
				seen[path] = fingerprint
				changed = true
			end
		end
	end
	if changed then jsonWriteFile(SEEN, seen, true) end
	if deleted > 0 then log("I", "SumoModelCache", "Deleted " .. deleted .. " converted models of an older version") end
	return deleted
end

function M.onExtensionLoaded()
	local ok, err = pcall(M.refresh)
	if not ok then log("E", "SumoModelCache", tostring(err)) end
end

return M
