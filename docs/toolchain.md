# Инструменты для пробы Godot — 25.12.2026

Обе программы установлены 25.12.2026 из официальных источников и распакованы в пользовательский каталог `C:\Users\Курбатов\Tools` (в git не входят). Системный `PATH` не менялся; ниже приведены полные пути. Загрузки и официальные файлы контрольных сумм лежат в `C:\Users\Курбатов\Tools\_downloads`.

## Машина

- Windows 10 19045, 8 ГБ ОЗУ (8 459 083 776 байт).
- Intel Core i5-7300U, 2 ядра / 4 потока; Intel HD Graphics 620, драйвер 31.0.101.2140.
- Тяжёлые приложения (Godot и Blender) одновременно не запускаются: сначала работает Blender-моделлер, затем Godot-программист и лид.

## Godot

- Версия: **4.8 stable**, official build `4.8.stable.official.6b1d9928d`.
- Источник: [Godot 4.8-stable](https://github.com/godotengine/godot-builds/releases/tag/4.8-stable), загрузка с официального редиректора `https://downloads.godotengine.org/?version=4.8&flavor=stable&slug=win64.exe.zip&platform=windows.64`.
- Установка: официальный `Godot_v4.8-stable_win64.exe.zip` распакован в `C:\Users\Курбатов\Tools\Godot-4.8`.
- Исполняемые файлы:
  - редактор/рантайм: `C:\Users\Курбатов\Tools\Godot-4.8\Godot_v4.8-stable_win64.exe`;
  - консольная обёртка для логов и headless-команд: `C:\Users\Курбатов\Tools\Godot-4.8\Godot_v4.8-stable_win64_console.exe`.
- Контрольная сумма `Godot_v4.8-stable_win64.exe.zip`: SHA-512 `77434f7784af1cdec189904028a8ba1fe491c101d95eed480f9fe09d960eb33c06bd1115b03f5ad70a644315973b869296eb1cc9b8be45940b0acce4a0dd9b7a` — совпала с официальным `SHA512-SUMS.txt`.
- Экспортные шаблоны: официальный `Godot_v4.8-stable_export_templates.tpz` (SHA-512 `1a9f118018565249d83751c9278940b08c1c00bf5c02951a55741a122cefed497fe7178832ec3818b3887f7adab03b0e4f07b0526080325292d2a08679f7e307`), загрузка с официального редиректора `https://downloads.godotengine.org/?version=4.8&flavor=stable&slug=export_templates.tpz&platform=templates`. Расположение после установки: `C:\Users\Курбатов\AppData\Roaming\Godot\export_templates\4.8.stable`.
- Лицензия: **MIT** (Copyright © 2014–present Godot Engine contributors; © 2007–2014 Juan Linietsky, Ariel Manzur). Официальный текст из тега `4.8-stable` сохранён в [docs/licenses/godot-LICENSE.txt](licenses/godot-LICENSE.txt); источник: <https://raw.githubusercontent.com/godotengine/godot/4.8-stable/LICENSE.txt>.
- Проверка: `--version` вывела `4.8.stable.official.6b1d9928d`. Импорт, тесты, экспорт и замер FPS описаны в [godot-vertical-slice.md](godot-vertical-slice.md) и [godot-migration-plan.md](godot-migration-plan.md).

## Blender

- Версия: **4.5.18 LTS**, build date 2026-12-15, build commit date 2026-12-14.
- Источник: [официальный каталог Blender 4.5 LTS](https://download.blender.org/release/Blender4.5/), файл `https://download.blender.org/release/Blender4.5/blender-4.5.18-windows-x64.zip`.
- Установка: официальный портативный архив распакован в `C:\Users\Курбатов\Tools\Blender-4.5.18`.
- Исполняемый файл: `C:\Users\Курбатов\Tools\Blender-4.5.18\blender-4.5.18-windows-x64\blender.exe`.
- Контрольная сумма архива: SHA-256 `a30713554b8fe83e92114d7792a75cbc5204333b6edd886852c82195572a6c34` — совпала с официальным `blender-4.5.18.sha256`.
- Лицензия: **GNU GPL, версия 2 или новее** (так указано в поставляемом `copyright.txt`; полный текст и сведения о сторонних компонентах — в `C:\Users\Курбатов\Tools\Blender-4.5.18\blender-4.5.18-windows-x64\license\license.md`). Blender используется только как инструмент; созданные в нём оригинальные модели передаются по MIT проекта.
- Проверка: `blender.exe --version` вывела `Blender 4.5.18 LTS`. Генерация и проверка ассетов — в [godot-art.md](godot-art.md).

## Домашний стенд RTX 3080

- Godot `4.8.stable.official.6b1d9928d`: `C:\Users\Overlord\Documents\Strata\Workspace\tools\godot\Godot_v4.8-stable_win64_console.exe`, шаблоны `%APPDATA%\Godot\export_templates\4.8.stable`.
- Blender 4.5.18 LTS: `C:\Users\Overlord\Tools\Blender-4.5.18\blender-4.5.18-windows-x64\blender.exe`. Портативный ZIP с `download.blender.org`, SHA-256 совпал с официальным файлом и значением выше. При запуске: `4b433dc91dcc`, 2026-12-15. Используются только модули из поставки Blender. PATH не изменялся.

## Внешние справочные материалы

Пакет `awesome-gamedev-agent-skills` не устанавливался. Читались только `SKILL.md` RPG, audio-design, save-systems и Game Loop на закреплённом коммите `2edd54a`; см. [selected-gamedev-skills.md](selected-gamedev-skills.md). Код из навыков не копировался; при переносе фрагментов понадобилась бы Apache-2.0-атрибуция.
