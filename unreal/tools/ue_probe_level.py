"""Числовая проверка расстановки пропов на карте /Game/Maps/Main.

Сопоставляет актёров уровня с записями `world.json` и печатает расхождения по
положению, повороту и масштабу. Помогает поймать ошибки осей и поворотов без
картинок.

Запуск (headless, RHI не нужен):
    UnrealEditor-Cmd.exe <uproject> -run=PythonScript -script=<этот файл> \
        -unattended -nopause -nosplash -nullrhi -stdout
"""

import json
import math
import os

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
WORLD_JSON = os.environ.get("VB_WORLD_JSON", os.path.join(os.path.dirname(HERE), "Data", "world.json"))
OUT = os.environ.get("VB_REPORT", os.path.join(os.environ.get("TEMP", "."), "ue_probe_level.json"))
MAP = "/Game/Maps/Main"

PREFIX_KIND = (("fir", "fir"), ("rock", "rock"), ("campfire", "campfire"), ("ridge", "ridge"))


def godot_to_ue(position, units=100.0):
    """Godot (x, y=вверх, z) метры -> UE (X=-z, Y=x, Z=y) сантиметры."""
    gx, gy, gz = [float(v) for v in position]
    return (-gz * units, gx * units, gy * units)


def kind_and_index(label):
    for prefix, kind in PREFIX_KIND:
        if label.startswith(prefix + "_"):
            try:
                return kind, int(label[len(prefix) + 1:])
            except ValueError:
                return kind, None
    return None, None


def run():
    report = {"errors": [], "actors": [], "summary": {}}
    with open(WORLD_JSON, "r", encoding="utf-8") as handle:
        world = json.load(handle)

    index_by_kind = {}
    for prop in world.get("props", []):
        index_by_kind.setdefault(prop["kind"], []).append(prop)

    unreal.EditorLoadingAndSavingUtils.load_map(MAP)
    actors = []
    for actor in unreal.EditorLevelLibrary.get_all_level_actors():
        label = str(actor.get_actor_label())
        kind, number = kind_and_index(label)
        if kind is None:
            continue
        actors.append((number if number is not None else 0, label, kind, actor))
    actors.sort(key=lambda row: (row[0], row[1]))

    seen = {}
    best = {}
    yaw_ok = 0
    yaw_checked = 0
    for _number, label, kind, actor in actors:
        position = seen.get(kind, 0)
        seen[kind] = position + 1
        props = index_by_kind.get(kind, [])
        prop = props[position] if position < len(props) else (props[-1] if props else None)

        location = actor.get_actor_location()
        rotation = actor.get_actor_rotation()
        scale = actor.get_actor_scale3d()
        item = {
            "label": label,
            "kind": kind,
            "ue": {
                "loc": [round(location.x, 2), round(location.y, 2), round(location.z, 2)],
                "rot": [round(rotation.roll, 2), round(rotation.pitch, 2), round(rotation.yaw, 2)],
                "scale": [round(scale.x, 4), round(scale.y, 4), round(scale.z, 4)],
            },
        }
        try:
            origin, extent = actor.get_actor_bounds(False)
            item["ue"]["bounds_min"] = [
                round(origin.x - extent.x, 1), round(origin.y - extent.y, 1),
                round(origin.z - extent.z, 1),
            ]
            item["ue"]["bounds_max"] = [
                round(origin.x + extent.x, 1), round(origin.y + extent.y, 1),
                round(origin.z + extent.z, 1),
            ]
        except Exception as exc:  # noqa: BLE001
            item["bounds_error"] = str(exc)

        if prop is not None:
            expected = godot_to_ue(prop["position"])
            expected_yaw = -float(prop.get("yaw", 0.0))
            item["godot"] = {
                "expected_loc": [round(v, 2) for v in expected],
                "yaw": round(expected_yaw, 2),
                "scale": round(float(prop.get("scale", 1.0)), 4),
                "height": round(float(prop.get("height", 0.0)), 2),
                "base_radius": round(float(prop.get("base_radius", 0.0)), 2),
            }
            item["delta_loc"] = [round(item["ue"]["loc"][i] - expected[i], 2) for i in range(3)]
            if kind != "ridge":
                yaw_checked += 1
                dyaw = (rotation.yaw - expected_yaw + 180.0) % 360.0 - 180.0
                item["delta_yaw"] = round(dyaw, 2)
                if abs(rotation.pitch) < 0.05 and abs(rotation.roll) < 0.05 and abs(dyaw) < 0.05:
                    yaw_ok += 1
        report["actors"].append(item)
        best[kind] = best.get(kind, 0) + 1

    report["summary"]["actor_counts"] = best
    report["summary"]["godot_counts"] = {k: len(v) for k, v in index_by_kind.items()}
    report["summary"]["yaw_ok"] = yaw_ok
    report["summary"]["yaw_checked"] = yaw_checked
    report["summary"]["total_actors"] = len(report["actors"])

    with open(OUT, "w", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2, ensure_ascii=False, default=str)
    unreal.log("[ue_probe_level] итог: %s" % json.dumps(report["summary"], ensure_ascii=False))
    for item in report["actors"][:12]:
        unreal.log("[ue_probe_level] %s" % json.dumps(item, ensure_ascii=False))


if __name__ == "__main__":
    run()
