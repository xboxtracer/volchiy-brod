"""Headless smoke test: verify UnrealEditor + PythonScriptPlugin work.

Writes a JSON report to a fixed temp path so the orchestrator can read it back
without parsing editor logs. Run via:

  UnrealEditor-Cmd.exe <Project>.uproject -run=PythonScript \
      -script=<this file> -unattended -nopause -nosplash -nullrhi -stdout
"""

import json
import os

import unreal

REPORT_PATH = os.path.join(
    os.environ.get("TEMP", r"C:\Windows\Temp"), "ue_smoke_report.json"
)

report = {
    "engine_version": unreal.SystemLibrary.get_engine_version(),
    "project_dir": unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()),
    "project_content_dir": unreal.Paths.convert_relative_path_to_full(
        unreal.Paths.project_content_dir()
    ),
    "python_ok": True,
    "interchange_available": hasattr(unreal, "InterchangeManager"),
    "asset_tools_available": hasattr(unreal, "AssetToolsHelpers"),
    "editor_asset_lib_available": hasattr(unreal, "EditorAssetLibrary"),
}

with open(REPORT_PATH, "w", encoding="utf-8") as handle:
    json.dump(report, handle, indent=2, ensure_ascii=False)

unreal.log("[ue_smoke] " + json.dumps(report, ensure_ascii=False))
print(json.dumps(report, ensure_ascii=False))
