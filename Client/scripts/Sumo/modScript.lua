-- controls category for the holiday cars' boost, used by core/input/actions/PAafterburner.json
extensions.core_input_categories.PAafterburner = { order = 0, icon = "directions_car", title = "Project Academy Afterburner", desc = "Project Academy Afterburner Controls" }

local names = {
	'SumoModelCache', -- first: before anything needs a model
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
	'SumoScenes', -- the scene recorder for admins, does nothing until its window is opened
	'SumoSceneClip', -- makes pictures of its replays
	'SumoSceneEditor', -- its window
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
	for _, name in ipairs({'sumoScene', 'sumoSceneDriver', 'sumoSceneHost'}) do package.loaded[name] = nil end -- used by SumoScenes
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
		setExtensionUnloadMode(name, 'manual')
		-- Not load(name): that is Lua's own, which loads nothing. The game then loads the extensions after this script, when
		-- AddEventHandler is BeamMP's again. BeamMP runs this script twice for each join, so every message was handled twice.
		extensions.load(name)
	end
end)
AddEventHandler = addEventHandler
if not ok then error(err, 0) end
