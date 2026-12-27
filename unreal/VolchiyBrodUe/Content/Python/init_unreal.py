"""Хук автозапуска Python в редакторе.

Обычно ничего не делает. Если задана переменная среды ``VB_CAPTURE_SCRIPT``,
выполняет указанный файл в контексте загруженного редактора — этим пользуется
инструмент съёмки ``unreal/tools/ue_capture.py``: `-ExecutePythonScript` в UE 5.9
не поддерживается, а `init_unreal.py` из этого каталога движок запускает сам.
"""

import os
import runpy

_path = os.environ.get("VB_CAPTURE_SCRIPT")
if _path and os.path.isfile(_path):
    import unreal

    unreal.log("[vb_boot] запуск сценария из VB_CAPTURE_SCRIPT: %s" % _path)
    runpy.run_path(_path, run_name="__main__")
