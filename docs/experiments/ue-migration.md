# Журнал: перенос «Волчий брод — Северный тракт» на Unreal Engine 5.9

Ветка `ue-migration`, worktree `.worktrees/ue-migration`. Godot-срез (`godot/`) — замороженный
эталон. Записи в обратном хронологическом порядке внутри этапа.

## Этап 1. Проект, контент, участок 64×64 м (27.12.2026)

### 1.1. Гейт и каркас проекта

- Движок: `D:\Epic Games\UE_5.9`, версия `5.9.0-61469031+++UE5+Release-5.9`.
  Тулчейн: VS Build Tools 2022 (`D:\VS2022BT`), MSVC `14.44.35207`, Windows SDK `10.0.26100`.
- UE 5.9 ругался `Could not find NetFxSDK install dir` (editor-таргет тянет `SwarmInterface`,
  а ключа `NETFXSDK` в реестре и файлов `metahost.h`/`mscoree.lib` на машине нет). Обошли без
  админа: `MicrosoftPlatformSDK.TryGetNetFxSdkInstallDir` принимает каталог из реестра без
  проверки файлов и читает `HKCU` — создали
  `HKCU\SOFTWARE\Microsoft\Microsoft SDKs\NETFXSDK\4.6.2` → `KitsInstallationFolder` на пустой
  каталог. Установленный движок идёт с уже собранными модулями, `SwarmInterface` не пересобирается,
  поэтому проверки правил достаточно. Подробности — `docs/ue-migration-plan.md`, раздел 0.
- Проект `unreal/VolchiyBrodUe`: C++ Third Person-каркас (без Lyra). Плагины: EnhancedInput,
  PythonScriptPlugin, InterchangeEditor, GeometryScripting, ModelingToolsEditorMode,
  ProceduralMeshComponent.
- Сборка: `Build.bat VolchiyBrodUeEditor Win64 Development -Project=...` → `Result: Succeeded`.
- Headless-автоматизация: `UnrealEditor-Cmd.exe <proj> -run=PythonScript -script=<py>
  -unattended -nopause -nosplash -nullrhi -stdout`. Smoke-тест (`unreal/tools/ue_smoke.py`)
  → `Success - 0 error(s)`, пик 1,8 ГиБ; Interchange, AssetTools, EditorAssetLibrary доступны.

### 1.2. Импорт моделей (11 GLB → Interchange)

`unreal/tools/ue_import_glb.py`, 25 с, пик 3,2 ГиБ, 0 ошибок. Итог в `Content/Models/`:
116 ассетов — 6 `SkeletalMesh`, 5 `Skeleton`, 30 `AnimSequence`, 7 `StaticMesh`,
6 `PhysicsAsset`, 44 `MaterialInstanceConstant`, 18 `Texture2D`.

Проверка (`unreal/tools/ue_inspect_assets.py` + независимый `unreal/tools/inspect_glb.py`):

| Модель | Кости | Треугольники | Клипы |
|---|---|---|---|
| `warrior.glb` (герой) | 21 | 49 999 | Idle 2,0 / Walk 0,8 / Run 0,533 / Attack 0,6 / Hurt 0,4 / Death 1,5 |
| `knight.glb` | 21 | 4 254 | те же 6 |
| `knight_trellis2_anim.glb` | 21 | 118 429 | те же 6 |
| `wolf.glb` | 19 | 1 608 | Attack 1,0 / Death 1,2 / прочие те же |
| `wolf_trellis2_anim.glb` | 19 | 119 999 | те же 6 |
| `fir/pine/rock/campfire` | — | 5 000 / 658 / 542 / 1 082 | — |

Ретаргет не нужен: у мешей и клипов один скелет (`hips`-корень, отдельной root-кости нет),
свои шесть клипов уже на нужном риге. Длительности в UE совпали с Godot (удар 0,6 с и т. д.).

### 1.3. Генератор мира: точное воспроизведение Godot RNG

Рельеф, тропа и расстановка леса в Godot — процедурные (чистая функция от seed). Чтобы UE получил
тот же мир, портирован `RandomNumberGenerator` из Godot 4.8 (`core/math/random_pcg.h`):

- `pcg32` (state/inc uint64), `seed(s)` = `pcg32_srandom_r(seed, DEFAULT_INC)`,
  где `DEFAULT_INC = 1442695040888963407`;
- `randi()` — один `pcg32_random_r`;
- `randf()` — **две** выборки: `proto = randi()`, `sig = randi() | 0x80000001`,
  результат `float32(sig) * 2^(-32 - clz32(proto))` (не наивное `rand()/2^32`).

Всё сверено с живым Godot 4.8 (значения `randi`, `randf` и фазы `_phase_a..h`, снятые в отдельном
временном проекте, чтобы не трогать замороженный `godot/`). Порт — `unreal/tools/godot_rng.py`,
самопроверка печатает `RNG_SELFTEST_OK`. Генератор мира — `unreal/tools/world_gen.py`
(пишет `unreal/Data/world.json`), спецификация — `docs/ue-world-spec.md`.

### 1.4. Участок в UE

- `AVolchiyTerrain` (`Source/VolchiyBrodUe/World/VolchiyTerrain.*`) строит рельеф
  `UProceduralMeshComponent` из `unreal/Data/world.json` (высоты + вершинные цвета, нормали из
  конечных разностей, коллизия включена). Отображение осей (метры Godot → сантиметры UE):
  `X = -godot_z`, `Y = godot_x`, `Z = godot_y`; поворот актёра `Yaw_UE = -godot_yaw`.
  Рельеф `SetCastShadow(false)`, как в Godot.
- `unreal/tools/ue_build_level.py` создаёт карту `/Game/Maps/Main` (9409 вершин рельефа):
  лес/валуны/костёр/хребты из импортированных мешей, дальняя земля (`Plane` 420×420 м на
  Z=−2,6 м, `cast_shadow=false`), `DirectionalLight` (оси/цвет/энергия из `world.json.environment.sun`),
  `SkyLight`, `SkyAtmosphere`, `ExponentialHeightFog` (плотность 0,011 из Godot).
  Материал рельефа — `M_TerrainVertexColor` (вершинный цвет → BaseColor).
- `unreal/tools/ue_finalize_level.py` (запускается в редакторе) создаёт/назначает материалы
  рельефа и дальней земли; при повторном прогоне только назначает, не перекомпилирует.
- Карта по умолчанию задана в `Config/DefaultEngine.ini`.

**Ошибка осей поворота (исправлена).** В Python-биндинге UE порядок позиционных аргументов
`unreal.Rotator(...)` — не `(roll, pitch, yaw)`, поэтому `Rotator(0.0, yaw, 0.0)` молча клал
наклон в `pitch` и все пропы стояли «носом вниз». Перешли на именованный `Rotator(yaw=yaw)`.
Проверка — `unreal/tools/ue_probe_level.py`: 56/56 неповоротных по X/Y пропов имеют чистый Z-yaw
= −godot_yaw, все позиции X/Y совпадают до сантиметра, у хребтов-конусов основание на земле.

### 1.5. Визуальная проверка участка

Съёмка — `unreal/tools/ue_capture.py` в полноценной сессии редактора (нужен RHI). Автозапуск —
`Content/Python/init_unreal.py`, включается переменной `VB_CAPTURE_SCRIPT`: в UE 5.9 аргумента
`-ExecutePythonScript` **нет**. Камера — `LevelEditorSubsystem.set_level_viewport_camera_info`,
кадр — `AutomationLibrary.take_high_res_screenshot(res_x, res_y, filename, force_game_view)`
(только именованные аргументы). Проблемы и выводы:

- **Сетка на земле — пол/сетка вьюпорта редактора**, не геометрия: выключается флагами
  `ShowFlag.Floor 0` / `ShowFlag.Grid 0` (проверено `unreal/tools/ue_diag_floor.py`). В игре её нет.
- Подмена материалов рельефа и дальней земли (`ue_diag_hide.py`, `ue_fix_materials.py`) показала,
  что передний план до замены был именно рельефом: сетка сбивала с толку и «проявлялась» на нём.
- Итог: участок, тропа (вершинный цвет), снежные ели, валуны, костёр, дальние хребты и тени
  узнаваемы и соответствуют Godot-эталону. Кадры — `ue_overview`, `ue_trail_player`, `ue_campfire`,
  `ue_forest_air`.

### 1.6. Заметки и открытые вопросы

- Материал рельефа пока двусторонний (`two_sided=true`) — убрать после подтверждения обхода
  вершин; обход задан как `(a,c,b)`, `(b,c,d)`.
- Высокое качество (620 кустов травы, 140 папоротников через MultiMesh) — не портировано,
  планируется Instanced Static Mesh на этапе качества.
- Хребты — конусы-заглушки (`/Engine/BasicShapes/Cone`); в Godot это процедурные призмы.

## 2. Герой (этап 2)

### 2.1. Почему `APawn`, а не `ACharacter`

В Godot-эталоне у героя нет гравитации, прыжка, переката и захвата цели: движение — прямой
перенос позиции на рельеф (`world_chunk.height_at`) с выталкиванием из препятствий
(`world_chunk.resolve_position`) и обрезкой границей участка. Поэтому `ACharacter` с
`CharacterMovementComponent` исказил бы поведение; взят `APawn` с капсулой (r=40 см, полувысота
88 см, коллизия выключена) и камерой `UCameraComponent`, которую `Tick` ставит вручную по
формулам `camera_rig.gd` (без `SpringArm`).

### 2.2. Корень-«ноги» и сериализация данных

Два типовых промаха UE, оба пойманы на старте героя (он оказывался в UE(0,0,0), а не на
`PlayerStart`):

- **Корень актора.** Если корневой компонент — капсула со смещением `+88` см, вызов
  `SetRelativeLocation` у корня **перемещает весь актор**, затирая точку спавна. Правильно —
  `USceneComponent`-корень на ступнях, капсула и меш — дочерние (`+88` и `0`). Тогда
  `ActorLocation` = точка на земле, как godot-позиция.
- **UPROPERTY.** Данные для геймплея (сетка высот `Heights`/`Row`/`X0`/`Y0`/`Step`,
  `WalkLimitM`, `Obstacles`) обязаны быть `UPROPERTY` — иначе они **не попадают в карту**;
  визуальный меш `ProceduralMeshComponent` сохранится, а `height_at`/`resolve_position` на
  старте вернут 0 и точка схлопнется в (0,0). Проверка: `unreal/tools/ue_probe_terrain.py`
  (`walk_limit_m=29.2`, `obstacle_count=55`). Плюс страховка — `AVolchiyTerrain::BeginPlay`
  перечитывает `world.json`, если данных нет.

### 2.3. Старт героя и инструменты

- `PlayerStart` ставится `ue_build_level.py` в `starts.player`; но истина о старте — `world.json`
  (`starts.player`), поэтому `AVolchiyHero::BeginPlay` вызывает `PlaceAt` по данным рельефа.
- Enhanced Input собирается **в рантайме** (`UInputAction`/`UInputMappingContext` через
  `NewObject`, цифровые клавиши с `UInputModifierNegate`), чтобы не плодить ассеты.
- Съёмка игрового вида — `unreal/tools/ue_capture_play.py` (PIE + `take_high_res_screenshot`
  с `force_game_view=True`, ракурсы `play_behind/right/front/left`); `get_pie_worlds(False)`
  требует аргумент `include_dedicated_server`.
- Паритетный тест — `unreal/tools/ue_test_hero.py` (PIE, виртуальный ввод через `DebugSetMove`,
  `DebugAttack`): **24/24 ок** — старт godot(1.257, 15.0), высота на рельефе, Idle/Walk/Run,
  спринт быстрее шага, граница 29.2 м не пройдена (27.26), удар/кулдаун, `Attack`, `Hurt`,
  урон 30 → hp 70, смерть, мёртвый не бьёт.

## 3. Волк (этап 3)

### 3.1. Модель ИИ

`AVolchiyWolf` — тоже `APawn` (по образцу героя), состояния портированы из `godot/scripts/wolf.gd`
буквально: `idle → chase → windup → recover → dead`. Числа из `balance.json`: агро 20 м, стоп на
1.9 м, замах 0.45 с, восстановление 0.55 с, кулдаун удара 1.15 с, урон 18, hp 60. Движение —
прямой кинематический шаг по рельефу (`ResolvePositionGodot`), поворот `rotation.y` через
`LerpAngleDeg`; обход препятствий — те же `AvoidAngles`, что в Godot. Урон герою наносится на
фазе `windup` (через интерфейс `IVolchiyCombatTarget`). `AVolchiyGameMode` спавнит волка
из данных `AVolchiyTerrain` (`WolfStartGodot`) и связывает пару герой↔волк.

### 3.2. Ориентация мешей (главное открытие этапа)

Импортированные GLB-модели в UE смотрят **вбок**, а не вперёд: у них «лицо» вдоль локальной оси
`+Y`, тогда как `APawn` в UE «смотрит» вдоль `+X`. На бегу это выглядело как движение боком.
Диагноз поставлен численно, а не на глаз:

- Кость-ориентир: у волка `head - tail` (морда минус хвост), у воина `toe_L - foot_L`
  (носок минус стопа) — геттеры `DebugFacingVector()` на обоих персонажах.
- В паритетном тесте проекция этого вектора на `GetActorForwardVector()`/`RightVector()`:
  до правки `fwd≈0`, `right≈88` см (волк) и `right≈10` см (воин) — меш развёрнут на 90°.
- Лечение — `MeshYawOffsetDeg = -90` (свойство на акторе, применяется в `BeginPlay`
  `WolfMesh/HeroMesh->SetRelativeRotation(FRotator(0, MeshYawOffsetDeg, 0))`). Поскольку поворот
  вокруг Z коммутирует с поворотом актора, один и тот же `-90` годится для любого курса.
- После правки: `fwd≈88` см, `right≈0` — и в тесте, и на кадрах `play_duel_0..3`
  (при yaw 0 волк смотрит в ту же сторону, что герой, — спиной к камере; при 90° — в профиль).

### 3.3. Паритетный тест волка

`unreal/tools/ue_test_wolf.py` (PIE, как у героя): **19/19 ок** — старт godot(2.833, 2.0), спавн
внутри радиуса агро, переход `chase/windup/recover`, сокращение дистанции 10.78→1.90 м, стоп
1.9 м, ориентация меша, удар (hp 100→82), кулдаун, урон героя 40/20/0, смерть (`state=dead`,
клип `Death`), мёртвый не бьёт и не двигается, мёртвый волк не цель.

Для чистоты теста героя волка из GameMode-спавна теперь глушат на входе
(`set_target(None)` + `set_actor_tick_enabled(False)`), иначе он кусал героя и портил проверки
клипов/урона.

### 3.4. Инструменты и сборка уровня

- `unreal/tools/ue_probe_mesh_axis.py` (headless) — габариты/кости импортированной модели.
- `ue_capture_play.py` дополнительно снимает duel-фазу: волк ставится перед камерой и
  прокручивается на 0/90/180/270° (`play_duel_N`). Понадобились полные сигнатуры
  `set_actor_location(v, sweep, teleport)` и `set_actor_rotation(r, teleport_physics)`.
- `ue_build_level.py` строит карту поверх уже открытой `Main` (очистка актёров), а не
  `new_blank_map(True)` — иначе конфликт имени пакета затирал карту пустой. `ue_finalize_level.py`
  под guard'ом: без найденного `VolchiyTerrain` не сохраняет карту (headless-commandlet карту
  не грузит). `Main.umap` пересобран и валиден (6 242 588 Б).
