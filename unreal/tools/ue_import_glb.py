"""Import the pipeline's GLB models into the UE project via Interchange.

Parameters come from the environment so the orchestrator can vary a run without
editing the file:

  VB_GLB_DIR        absolute folder holding the .glb files (required)
  VB_DEST_PATH      UE content path for imported assets (default /Game/Models)
  VB_IMPORT_FILTER  only import files whose name contains this (optional)
  VB_IMPORT_REPORT  where to write the JSON report (default %TEMP%)

Run headless:

  UnrealEditor-Cmd.exe <Project>.uproject -run=PythonScript -script=<this file> \
      -unattended -nopause -nosplash -nullrhi -stdout
"""

import json
import os

import unreal

GLB_DIR = os.environ.get("VB_GLB_DIR", "")
DEST_PATH = os.environ.get("VB_DEST_PATH", "/Game/Models")
FILTER = os.environ.get("VB_IMPORT_FILTER", "")
REPORT_PATH = os.environ.get(
    "VB_IMPORT_REPORT",
    os.path.join(os.environ.get("TEMP", r"C:\Windows\Temp"), "ue_import_report.json"),
)

report = {
    "glb_dir": GLB_DIR,
    "dest_path": DEST_PATH,
    "filter": FILTER,
    "found": [],
    "imported": [],
    "assets_after": [],
    "errors": [],
}


def run():
    if not GLB_DIR or not os.path.isdir(GLB_DIR):
        report["errors"].append("VB_GLB_DIR is missing or not a directory: %r" % GLB_DIR)
        return

    files = sorted(
        name for name in os.listdir(GLB_DIR) if name.lower().endswith(".glb")
    )
    report["found"] = files
    if FILTER:
        files = [name for name in files if FILTER in name]

    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    for name in files:
        src = os.path.join(GLB_DIR, name)
        task = unreal.AssetImportTask()
        task.set_editor_property("filename", src)
        task.set_editor_property("destination_path", DEST_PATH)
        task.set_editor_property("destination_name", os.path.splitext(name)[0])
        task.set_editor_property("automated", True)
        task.set_editor_property("replace_existing", True)
        task.set_editor_property("save", True)
        try:
            asset_tools.import_asset_tasks([task])
            imported = [str(p) for p in task.get_editor_property("imported_object_paths")]
            report["imported"].append({"file": name, "paths": imported})
            unreal.log("[ue_import] %s -> %s" % (name, ", ".join(imported)))
        except Exception as exc:  # noqa: BLE001 - report, do not abort the batch
            report["errors"].append("%s: %s" % (name, exc))
            unreal.log_error("[ue_import] failed %s: %s" % (name, exc))

    report["assets_after"] = sorted(
        str(p) for p in unreal.EditorAssetLibrary.list_assets(DEST_PATH, recursive=True)
    )


run()

with open(REPORT_PATH, "w", encoding="utf-8") as handle:
    json.dump(report, handle, indent=2, ensure_ascii=False)

print(json.dumps({k: report[k] for k in ("found", "imported", "errors", "assets_after")},
                 ensure_ascii=False)[:4000])
