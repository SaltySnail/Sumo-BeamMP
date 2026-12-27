"""Writes the five Superhero Pack cars: Server/Sumo/Data/vehicles/<model>/hero_*_sumo.pc with their info files.

Run from the repo root: python tools/superheroPack/make_configs.py [--dry]     (--dry only prints the balance table)

Every car starts from one of the game's own four-wheel-drive configs and gets the same treatment: the same tyres and
wheels, a roll cage, race radiator, ultra engine mounts, limited slip differentials, a six-speed manual and no driving aids.
What is set per car below is what brings the five to the same weight and thrust. The numbers behind the choices are in
docs/superhero-pack-balance.md, tests/superheroPack_test.py checks them.
"""
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import car_balance  # noqa: E402
import jbeam  # noqa: E402

OUT = ROOT / "Server/Sumo/Data/vehicles"
TYRES = {"wheel_F_5": "wheel_34b_18x9_F", "wheel_R_5": "wheel_34b_18x9_R",
         "tire_F_18x9": "tire_F_245_40_18_sport", "tire_R_18x9": "tire_R_245_40_18_sport"}
SHARED = {**TYRES, "brakepad_F": "brakepad_F_semi_race", "brakepad_R": "brakepad_R_semi_race", "gps": "",
          "licenseplate_design_2_1": "", "n2o_system": "", "linelock": ""}


# Both transfer cases are clutches a computer closes when an axle slips, which would leave one axle to do the pushing.
# Without its computer (etk_DSE) the ETK's stays closed; the Vivace's rally one is always closed, but only with a computer.
def etk(model, final):
    return {
        "etk_DSE": "",
        "etk_engine": "etk_engine_i6_3.0", "etk_engine_i6_3.0_petrol_ecu": "etk_engine_i6_3.0_petrol_ecu_300",
        "etk_engine_i6_3.0_petrol_internals": "etk_engine_i6_3.0_petrol_internals_heavy", "etk_engine_ecu_speedlimit":
        "etk_engine_ecu_speedlimit_off", "etk_enginemounts": "etk_enginemounts_ultra", "etk_flywheel": "etk_flywheel_race",
        "etk_transmission": "etk_transmission_6M_sport", "etk_transfer_case": "etk_transfer_case_AWD",
        "etk_finaldrive_F": f"etk_finaldrive_F_{final}", "etk_finaldrive_R": f"etk_finaldrive_R_{final}",
        "etk_oilpan_i6": "etk_oilpan_i6_race",
        f"{model}_differential_F": f"{model}_differential_F_race", f"{model}_differential_R": f"{model}_differential_R_race",
        f"{model}_radiator": f"{model}_radiator_race", f"{model}_rollcage": f"{model}_rollcage",
        f"{model}_shifter": f"{model}_shifter_M", f"{model}_strut_F": f"{model}_strut_F_tt",
        f"{model}_spring_R": f"{model}_spring_R_tt", f"{model}_shock_R": f"{model}_shock_R_tt",
        f"{model}_swaybar_F": f"{model}_swaybar_F_tt", f"{model}_swaybar_R": f"{model}_swaybar_R_tt",
        f"{model}_seats_R": "", f"{model}_steer": f"{model}_steer", f"{model}_hood": f"{model}_hood_race",
    }


def vivace(final):
    return {
        "vivace_DSE": "vivace_DSE_race", "vivace_DSE_ABS": "", "vivace_DSE_ESC": "", "vivace_DSE_TC": "",
        "vivace_engine": "vivace_engine_i4_2.0_petrol", "vivace_engine_ecu_i4_2.0": "vivace_engine_ecu_i4_2.0_310",
        "vivace_engine_internals_i4_2.0_petrol": "vivace_engine_internals_i4_2.0_petrol",
        "vivace_intake_i4_2.0_petrol": "vivace_turbo_i4_2.0_petrol", "vivace_enginemounts": "vivace_enginemounts_ultra",
        "vivace_flywheel": "vivace_flywheel_race", "vivace_transmission": "vivace_transmission_6M",
        "vivace_transfer_case": "vivace_transfer_case_AWD_rally", "vivace_finaldrive_F": f"vivace_finaldrive_F_{final}",
        "vivace_finaldrive_R": f"vivace_finaldrive_R_{final}", "vivace_oilpan": "vivace_oilpan_race",
        "vivace_differential_F": "vivace_differential_F_LSD", "vivace_differential_R": "vivace_differential_R_LSD",
        "vivace_radiator": "vivace_radiator_ultra",
    }


# The big ETK is about 100 kg heavier than the others: it drives without its door panels and half its dashboard
LIGHTER = {f"etk800_doorpanel_{door}": "" for door in ("FL", "FR", "RL", "RR")}

CARS = {
    "hurry": dict(model="etkc", start="kc6x_360_M", name="Captain Hurry", colours=[(1, .8, .05), (.85, .05, .05), (1, 1, 1)],
                  text="Always late, never slow. Hurry Up! is one big kick forward, straight into whoever stands in the way.",
                  parts={**etk("etkc", "315"), "etkc_dash": "etkc_dash_race", "etkc_spoiler": "etkc_spoiler_sport",
                         "etkc_doorpanel_L": "etkc_doorpanel_L_race", "etkc_doorpanel_R": "etkc_doorpanel_R_race"}),
    "boulder": dict(model="etk800", start="856x_340_A", name="Boulder Dad", colours=[(.35, .4, .45), (.95, .45, .1), (.9, .85, .75)],
                    text="Strongest dad on the school run. Ground Pound hops, slams down and shoves every car close by away.",
                    parts={**etk("etk800", "315"), **LIGHTER, "etk800_dash_wagon": "etk800_dash_stripped_wagon",
                           "etk800_roof_wagon": "etk800_roof_wagon"}),
    "rivet": dict(model="etk800", start="846x_driving_experience_A", name="Professor Rivet", colours=[(.75, .42, .2), (.1, .5, .5), (.95, .85, .5)],
                  text="Built the armour in the shed. Coil Blast shoves the cars in front of the nose away, hard.",
                  parts={**etk("etk800", "315"), **LIGHTER, "etk800_dash": "etk800_dash_stripped", "etk800_spoiler_sedan": ""}),
    "midnight": dict(model="vivace", start="ardente_S_410Q_M", name="Inspector Midnight", colours=[(.05, .06, .16), (.45, .5, .75), (.95, .9, .55)],
                     text="Nobody leaves the scene. Grapple Line pulls the cars ahead towards you: step aside and let them fly past.",
                     parts={**vivace("3389"), "ardente_seats_R": "ardente_rollcage", "ardente_spoiler_extension": "", "ardente_dash": "ardente_dash_race",
                            "ardente_roof_finish": "ardente_roof_finish_paint", "ardente_pillars_finish": "ardente_pillars_finish_paint",
                            "vivace_skidplate_rally_M": "vivace_skidplate_rally_M"}),
    "gale": dict(model="vivace", start="vivace_S_410q_M", name="Gale Warning", colours=[(.35, .15, .6), (.2, .8, .95), (1, 1, 1)],
                 text="Bad weather on four wheels. Updraft lifts every car close by off its tyres and blows it back.",
                 parts={**vivace("3389"), "vivace_seats_R": "vivace_rollcage", "vivace_roof": "vivace_roof"}),
}
FUEL = 40  # litres


def build(game, key):
    car = CARS[key]
    model, parts = car["model"], game.parts(car["model"])
    with zipfile.ZipFile(game.vehicles / f"{model}.zip") as archive:
        start = jbeam.parse(archive.read(f"vehicles/{model}/{car['start']}.pc").decode("utf-8-sig"))
    wanted = {**{slot: part for slot, part in start["parts"].items() if not slot.startswith(("tire_", "paint_design", "skin_ardente"))},
              **SHARED, **car["parts"], f"{model}_mod": f"boostfx_hero_{key}" if parts.get(f"boostfx_hero_{key}") else ""}
    if parts.get(f"{model}_skin_sumohero_{key}"):
        wanted["paint_design"] = f"{model}_skin_sumohero_{key}"
    chosen = {}

    def visit(name):  # keep only slots this car has, and write down the defaults too
        for slot, allowed, default in jbeam.slots(parts.get(name)):
            pick = wanted.get(slot, default) or ""
            if pick and (parts.get(pick) is None or not set(jbeam.slot_types(parts.get(pick))) & set(allowed)):
                print(f"  {key}: {slot} can't take {pick}, using {default!r}")
                pick = default or ""
            chosen[slot] = pick
            if pick and parts.get(pick) is not None:
                visit(pick)
    visit(model)
    missed = [slot for slot in {**SHARED, **car["parts"]} if {**SHARED, **car["parts"]}[slot] and slot not in chosen]
    if missed:
        print(f"  {key}: no slot for {missed}")
    paints = [{"baseColor": [*colour, 1.2], "clearcoat": 1, "clearcoatRoughness": 0.06, "metallic": 0.1, "roughness": 0.35}
              for colour in car["colours"]]
    return {"Configuration": car["name"], "format": 2, "licenseName": "HERO", "mainPartName": model, "mainPartPath": f"/{model}",
            "model": model, "paints": paints, "parts": dict(sorted(chosen.items())),
            "vars": dict(sorted({**start.get("vars", {}), "$fuel": FUEL, **car.get("vars", {})}.items()))}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    game = car_balance.Game()
    measured = []
    for key, car in CARS.items():
        config = build(game, key)
        measured.append(car_balance.measure(config, game.parts(car["model"])))
        if "--dry" in sys.argv:
            continue
        folder = OUT / car["model"]
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"hero_{key}_sumo.pc").write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8", newline="\n")
        info = {"Configuration": car["name"], "Config Type": "Custom", "Description": car["text"]}
        (folder / f"info_hero_{key}_sumo.json").write_text(json.dumps(info, indent=2) + "\n", encoding="utf-8", newline="\n")
    car_balance.print_table(measured)


if __name__ == "__main__":
    main()
