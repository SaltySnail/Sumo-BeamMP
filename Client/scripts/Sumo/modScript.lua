-- controls category for the holiday cars' boost, used by core/input/actions/PAafterburner.json
extensions.core_input_categories.PAafterburner = { order = 0, icon = "directions_car", title = "Project Academy Afterburner", desc = "Project Academy Afterburner Controls" }
load('Sumo')
setExtensionUnloadMode('Sumo', 'manual')
load('SumoPictures')
setExtensionUnloadMode('SumoPictures', 'manual')
load('SumoTests')
setExtensionUnloadMode('SumoTests', 'manual')
load('SumoBoostPrompt')
setExtensionUnloadMode('SumoBoostPrompt', 'manual')
load('SumoWitness')
setExtensionUnloadMode('SumoWitness', 'manual')
