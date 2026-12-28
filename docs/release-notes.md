# Release notes

## Asset packs

The client mod is now split into a core zip and asset packs, each under 100 MB, so it can be uploaded
through hosting panels with a 100 MB limit instead of by SFTP.

Files in a release (`BeamMP-Sumo.zip`):

| File | Holds |
| --- | --- |
| `Client/SumoGamemode.zip` | lua, menus, sounds, cars, crowns, safe zone (about 14 MB) |
| `Client/SumoAssets_Classic.zip` | the original arena models (castle, wood blocks, glass tunnel, platforms, Thanksgiving, ...) |
| `Client/SumoAssets_Christmas.zip` | Christmas and Christmas Pack arenas |
| `Client/SumoAssets_Halloween.zip` | Halloween Pack arenas |
| `Client/SumoAssets_Spring.zip` | Easter and Lunar New Year arenas |
| `Client/SumoAssets_Sky.zip` | Sky, Space and Gravity arenas |
| `Client/SumoAssets_Moving.zip` | moving-parts arenas |
| `Client/SumoAssets_Movies.zip` | movie arenas |
| `Client/SumoAssets_Materials.zip` | textures that several packs share |
| `Server/Sumo/` | the server side |

How to upload:

1. Put **every** `.zip` from `Client/` into the server's `Resources/Client` folder. Missing packs leave their arenas without models.
2. Put `Server/Sumo` into `Resources/Server` as before. Keep the server's own `Data/arenas.json`, `Data/arenas/`, scores and class files if you changed them live.
3. The new `SumoGamemode.zip` replaces the old all-in-one one of the same name. Delete any `SumoAssets_*.zip` that is not in the release.

New arenas and car classes don't appear by themselves on a server that keeps its own `Data` files: copy their entries from the
release's `Data/arenas.json` and `Data/allowedConfigs.json`, and their folders in `Data/arenas/` and `Data/vehicles/`.

Updating later: upload only the zips that changed. A pack whose arenas did not change is the same file, byte for byte,
so players don't download it again.
