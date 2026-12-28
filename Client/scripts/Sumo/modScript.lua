-- controls category for the holiday cars' boost, used by core/input/actions/PAafterburner.json
extensions.core_input_categories.PAafterburner = { order = 0, icon = "directions_car", title = "Project Academy Afterburner", desc = "Project Academy Afterburner Controls" }

local names = {
	'SumoUpsideDown', -- used by Sumo
	'SumoEnvironment', -- used by Sumo
	'SumoMovers', -- used by Sumo
	'SumoArenaNames', -- the names of the arenas as players see them, used by Sumo
	'Sumo',
	'SumoPictures',
	'SumoTests',
	'SumoBoostPrompt',
	'SumoBoostBar',
	'SumoWitness',
	'SumoScores',
	'SumoGamepad',
	'SumoMemeBoost',
	'SumoClientReload', -- gets a new version after a local deploy
}

-- A game that rejoins without reloading its Lua (the bots, SumoClientReload) gets the new files, but still has the
-- extensions of the old version: the game never unloads those, and loading them again does nothing.
local reloading = false
for i = #names, 1, -1 do
	if extensions.isExtensionLoaded(names[i]) then
		reloading = true
		extensions.unload(names[i])
	end
end
local addEventHandler = AddEventHandler
if reloading then
	package.loaded.sumoMoverPath = nil -- lua/common, used by SumoMovers
	if addEventHandler and RemoveEventHandler then
		-- BeamMP keeps an event's only handler when the same file adds it again, so both versions would answer
		AddEventHandler = function(event, func, name)
			local source = name or debug.getinfo(2, "S").source
			RemoveEventHandler(event, source)
			return addEventHandler(event, func, source)
		end
	end
end

local ok, err = pcall(function()
	for _, name in ipairs(names) do
		load(name)
		setExtensionUnloadMode(name, 'manual')
	end
end)
AddEventHandler = addEventHandler
if not ok then error(err, 0) end
