# Scene recorder

Makes the pictures and clips for an event without a server full of people: you set up a scene, your cars drive themselves,
and the game records it when you want. Then you go through the timeline of the replay, put the camera anywhere and take your screenshot.

One player does it all. Only Sumo admins can use it, and not during a round. Other players on the server see your cars, but
not the arena, so an empty server is best.

## The first recording

1. Join your server as an admin and press `ctrl+shift+e`.
2. Choose an example at the top, for example **Boost crash**, and press **Play** (`ctrl+shift+p`). The arena loads, the cars
   spawn, they get ready for a few seconds and do their thing. Nothing is saved, so change something and play it again as often as you like.
3. Happy with it? Press **Record** (`ctrl+shift+c`). It plays the scene once more and saves it. The recording starts and stops by itself, and then the replay opens.
4. Go to the free camera (`shift+c`), move it where you want, and use the timeline at the bottom of the screen.
   Take a picture with the game's own screenshot key or photo mode.
5. The cars stay, so another take starts within seconds. Both keys also stop a take, and a recording that you stop is kept until there. **Remove the cars** cleans up when you are done.

The keys are in the game's controls menu, under Sumo scene recorder.

| Example | What happens |
| --- | --- |
| Boost crash | Two rows of three cars boost into each other |
| Rush to the goal | Eight cars from four sides want the same goal |
| Slammed by the bulldozer | Six cars boost across the lane of the bulldozer in the Wrecking Yard |
| Boost into the wrecking ball | Eight cars boost at each other over a bridge, and the ball sweeps them off it |
| Piston alley | Ten cars boost along the engine in four waves, every wave has a piston waiting for it |
| Boxing glove | Six cars boost down a ramp, right past the boxing glove |
| Leap into the goal | Eight cars jump off the roof of Big Ape to the goal in the street, two more boost in from the sides |
| Arcade drop | Eight cars jump down two steps of the Neon Arcade and pile up in the goal |
| Wrecking ball bridge | Three pairs of cars cross a bridge while the ball comes by |

## Your own scene

Press **New**, or change an example and save it under another name. Your scenes are files in `settings/sumoScenes` in the
user folder of the game, so you can also give them to someone else.

**Scene**: the arena, its goal (it looks like the safezone of a round), how long a take is, and how many seconds are recorded before the start.

**Cars**: fly the free camera until the white dot in the middle of the screen is where the car has to stand, and press
**Add a car where I aim**. It looks the way you look. It gets the model of the car you are in, so get in the car you want
first. **Add my car** puts one exactly where your car is now, which also works on moving parts. **Copy** makes another one next to it.

**What it does**: steps that follow each other.

| Step | |
| --- | --- |
| Stand still | Waits a number of seconds |
| Drive to a point | Aim at the point and press *Drive to where I aim*. With *Arrive at* it picks its own speed to be there on time |
| Drive to the goal | The goal of the scene |
| Ram another car | One you choose, or the nearest. It aims at where that car will be |
| Full speed ahead, Drive in circles, Drive backwards, Brake to a stop | |

Driving, ramming and full speed can boost: right away, or when it is close, for as many seconds as you like. The car needs a boost, like the holiday
cars of the examples. *Unlimited boost for these cars*, under **Scene**, keeps their tanks full while the scene plays. It is on in a new scene, and
the setting of the server comes back after it. A boosting car reaches 90 km/h in 2 seconds, so boost only for a moment (0.3 to 0.7 s) before a jump that has to end in a goal.

### Camera views

Put the free camera somewhere and press **Add a view from here** under **Camera views**. The camera goes to the first view when the scene starts, unless you
switch that off, and the buttons **View 1**, **View 2** also work while a replay plays. Every example has at least one.

### Getting hit by a moving part

*Moving parts started (s before)* is how long the parts of the arena have been moving when the cars start. It is the same in every take, so change it
in small steps until the car is hit at the right moment. *Arrive at* does the same from the other side: it says when the car is there.

## A clip or a GIF

1. Open the replay and put the camera where you want it. It may move while the clip is made.
2. Under **Recordings and clips** choose from and to (**now** takes the moment of the timeline), and press **Make a clip from this
   camera**. It saves numbered pictures without any UI in them. This is slower than real time, the clip is not.
3. Run this in the folder of the Sumo repository. It takes the newest clip and puts a GIF next to its folder:

   ```
   python tools/make_clip.py
   ```

   It needs Pillow (`pip install pillow`). If ffmpeg is installed, you get an MP4 as well. `--width 480` or `--colors 128` make a smaller GIF.

Without any of this: play the replay, hide the UI with `alt+u`, and record the screen with the Xbox Game Bar (`win+alt+r`) or the NVIDIA app.

## When something is wrong

- **The server only let ... cars stay**: the server allows too few cars per player. Raise `MaxCars` in its `ServerConfig.toml` to at least the
  number the message says, and restart it.
- **The arena did not load**: this server doesn't have that arena, or you are no longer admin.
- **Two takes are never exactly the same.** Crashes are physics. The start and the moving parts are the same every time.
- **Replays** are about 1 MB per second and are in the `replays` folder. The recorder's list shows those of this level. Keep the small `.sumoScene.json` file
  next to a replay: it says which arena belongs to it and where its moving scenery was.
