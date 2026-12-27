"""Captain Hurry, the speedster who is always late (ETK K-Series coupe)."""
import make_skins as ms

LOOK = dict(bg=(255, 200, 20), bg2=(255, 215, 80), ink=(60, 10, 10), accent=(255, 60, 40), power="Hurry Up", shout="ZOOM!")


def design(c, look):
    if c.view in ("left", "right"):
        ms.text_fit(c.img, "MIDNIGHT", (c.W * .3, c.z(.8), c.W * .7, c.z(.4)), (255, 255, 255), look["ink"])


def theme(d, size, look):
    d.ellipse((50, 50, size - 50, size - 50), fill=look["accent"])
