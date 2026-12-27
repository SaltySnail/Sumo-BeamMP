-- controls category for the holiday cars' boost, used by core/input/actions/PAafterburner.json
extensions.core_input_categories.PAafterburner = { order = 0, icon = "directions_car", title = "Project Academy Afterburner", desc = "Project Academy Afterburner Controls" }
load('SumoUpsideDown') -- used by Sumo
setExtensionUnloadMode('SumoUpsideDown', 'manual')
load('SumoEnvironment') -- used by Sumo
setExtensionUnloadMode('SumoEnvironment', 'manual')
load('SumoMovers') -- used by Sumo
setExtensionUnloadMode('SumoMovers', 'manual')
load('SumoArenaNames') -- the names of the arenas as players see them, used by Sumo
setExtensionUnloadMode('SumoArenaNames', 'manual')
load('Sumo')
setExtensionUnloadMode('Sumo', 'manual')
load('SumoPictures')
setExtensionUnloadMode('SumoPictures', 'manual')
load('SumoTests')
setExtensionUnloadMode('SumoTests', 'manual')
load('SumoBoostPrompt')
setExtensionUnloadMode('SumoBoostPrompt', 'manual')
load('SumoBoostBar')
setExtensionUnloadMode('SumoBoostBar', 'manual')
load('SumoWitness')
setExtensionUnloadMode('SumoWitness', 'manual')
load('SumoScores')
setExtensionUnloadMode('SumoScores', 'manual')
load('SumoGamepad')
setExtensionUnloadMode('SumoGamepad', 'manual')
load('SumoMemeBoost')
setExtensionUnloadMode('SumoMemeBoost', 'manual')
load('SumoClientReload') -- reloads Sumo after a local deploy without rejoining
setExtensionUnloadMode('SumoClientReload', 'manual')
