# Sumo-BeamMP
Sumo gamemode from GTA V in BeamMP. This can be played on any level.

 The gamemode teleports you to the arena. Once there you will see a blue marker, which is the safe zone. Whenever 30 seconds pass all cars outside the safezone will explode. If you fall off the arena you will also explode. Last car alive wins!

Available Commands:
  - `/sumo help`
  - `/sumo start`
  - `/sumo stop`
  - `/sumo list arenas`
  - `/sumo arena Containers` (Containers can be any arena listed by `/sumo list arenas`)
  - `/sumo vehicle select true/false`
  - `/sumo arena vote true/false`
  - `/sumo carstats` / `/sumo carstats Mini Class` / `/sumo carstats reset`
  - `/sumo disable arena Containers` / `/sumo enable arena Containers` / `/sumo enable all arenas`
  - `/sumo disable class Low End` / `/sumo enable class Low End`

Arena pictures:
  - The arena vote shows a picture of each arena. In the admin menu, go to Arena editor > Pictures and click "Take pictures of all arenas", your game does the rest.
  - Saving an arena in the arena editor takes its picture again.
  - Pictures are stored on the server as `Data/arenas/<arena>/picture.jpg`. You can also put your own JPG there (at most 400 KB) and use `/sumo reload arenas`.
