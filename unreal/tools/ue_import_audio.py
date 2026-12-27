"""Import the project's WAV audio into the UE project.

Parameters come from the environment so the orchestrator can vary a run without
editing the file:

  VB_WAV_DIR        absolute folder holding the .wav files (required)
  VB_DEST_PATH      UE content path for imported assets (default /Game/Audio)
  VB_LOOP_FILTER    comma-separated name substrings to mark as looping (default music,wind)
  VB_IMPORT_REPORT  where to write the JSON report (default %TEMP%)

Run headless:

  UnrealEditor-Cmd.exe <Project>.uproject -run=PythonScript -script=<this file> \
      -unattended -nopause -nosplash -nullrhi -stdout
"""

import json
import os

import unreal

WAV_DIR = os.environ.get("VB_WAV_DIR", "")
DEST_PATH = os.environ.get("VB_DEST_PATH", "/Game/Audio")
LOOP_FILTER = os.environ.get("VB_LOOP_FILTER", "music,wind")
REPORT_PATH = os.environ.get(
    "VB_IMPORT_REPORT",
    os.path.join(os.environ.get("TEMP", r"C:\Windows\Temp"), "ue_import_audio.json"),
)

report = {
    "wav_dir": WAV_DIR,
    "dest_path": DEST_PATH,
    "loop_filter": LOOP_FILTER,
    "found": [],
    "imported": [],
    "looping": [],
    "errors": [],
}


def run():
    if not WAV_DIR or not os.path.isdir(WAV_DIR):
        report["errors"].append("VB_WAV_DIR is missing or not a directory: %r" % WAV_DIR)
        return

    files = sorted(
        name for name in os.listdir(WAV_DIR) if name.lower().endswith(".wav")
    )
    report["found"] = files
    loop_keys = [k.strip().lower() for k in LOOP_FILTER.split(",") if k.strip()]

    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    for name in files:
        src = os.path.join(WAV_DIR, name)
        stem = os.path.splitext(name)[0]
        task = unreal.AssetImportTask()
        task.set_editor_property("filename", src)
        task.set_editor_property("destination_path", DEST_PATH)
        task.set_editor_property("destination_name", stem)
        task.set_editor_property("automated", True)
        task.set_editor_property("replace_existing", True)
        task.set_editor_property("save", True)
        try:
            asset_tools.import_asset_tasks([task])
            imported = [str(p) for p in task.get_editor_property("imported_object_paths")]
            report["imported"].append({"file": name, "paths": imported})
            unreal.log("[ue_import_audio] %s -> %s" % (name, ", ".join(imported)))
            if any(key in stem.lower() for key in loop_keys):
                for path in imported:
                    wave = unreal.EditorAssetLibrary.load_asset(path)
                    if isinstance(wave, unreal.SoundWave):
                        wave.set_editor_property("looping", True)
                        unreal.EditorAssetLibrary.save_loaded_asset(wave)
                        report["looping"].append(path)
        except Exception as exc:  # noqa: BLE001 - report, do not abort the batch
            report["errors"].append("%s: %s" % (name, exc))
            unreal.log_error("[ue_import_audio] failed %s: %s" % (name, exc))

    report["assets_after"] = sorted(
        str(p) for p in unreal.EditorAssetLibrary.list_assets(DEST_PATH, recursive=True)
    )


run()

with open(REPORT_PATH, "w", encoding="utf-8") as handle:
    json.dump(report, handle, indent=2, ensure_ascii=False)

print(json.dumps({k: report[k] for k in ("found", "imported", "looping", "errors")},
                 ensure_ascii=False)[:4000])
