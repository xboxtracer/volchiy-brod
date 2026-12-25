# Оригинальные low-poly ассеты для Godot

Дата: 25.12.2026. Ветка: `godot-migration`. Инструмент: Blender 4.5.18 LTS, только фоновый режим
(`--background`), превью — Workbench. Внешние модели, текстуры, шрифты, аддоны, библиотеки и
сетевые загрузки не использовались. Воин и волк — ригованные модели со скелетом и шестью
клипами; ель, валун и костёр остаются статическими мешами. Проверка GLB и `.blend` выполнена
средствами Blender (`verify_assets.py`), а поведение скелета и клипов в рантайме — средствами
Godot (`test_slice.gd`, `capture_animation.gd`).

![Контактный лист пяти ассетов](images/blender-assets-preview.png)

Превью `docs/images/blender-assets-preview.png` — 1600×900, 857 479 Б. Каждый 3D-тайл — отдельный
headless-рендер Workbench ранее экспортированного GLB; шапка, подписи и подвал также отрисованы в
Blender. Это не скриншот Godot.

Позы рига (по шесть кадров на персонажа) — `docs/images/rig-preview-warrior.png` (1 179 019 Б) и
`docs/images/rig-preview-wolf.png` (1 025 019 Б); их делает `art-source/blender/render_rig_preview.py`.

## Состав и размеры

| Ассет | Файл | Размер, Б | Треугольники | Узлы | Материалы | Кости | Клипов | Габариты glTF X×Y×Z, м |
|---|---|---:|---:|---:|---:|---:|---:|---|
| Воин | [`warrior.glb`](../godot/assets/models/warrior.glb) | 614 792 | 3 762 | 21 | 14 | 17 | 6 | 1.144 × 1.849 × 0.883 |
| Волк | [`wolf.glb`](../godot/assets/models/wolf.glb) | 399 376 | 1 608 | 22 | 7 | 19 | 6 | 0.510 × 0.935 × 1.629 |
| Ель | [`pine.glb`](../godot/assets/models/pine.glb) | 50 428 | 658 | 2 | 6 | — | — | 2.773 × 6.000 × 2.718 |
| Валун | [`rock.glb`](../godot/assets/models/rock.glb) | 42 032 | 542 | 2 | 4 | — | — | 1.609 × 1.123 × 1.406 |
| Костёр | [`campfire.glb`](../godot/assets/models/campfire.glb) | 79 620 | 1 082 | 3 | 11 | — | — | 0.976 × 0.847 × 1.016 |

Итого GLB: **1 186 248 Б**, 50 узлов, 7 652 треугольника, 2 скина и 12 клипов. Каждый файл
меньше 1 МБ, сумма меньше 4 МБ. Воин и волк стали заметно больше статических моделей: скин
хранит обратные матрицы привязки, а клипы — сэмплы трансформов всех костей.

Сопутствующие файлы:

| Файл | Назначение | Размер, Б |
|---|---|---:|
| [`art-source/blender/north_tract_assets.blend`](../art-source/blender/north_tract_assets.blend) | редактируемый исходник Blender | 2 432 002 |
| [`art-source/blender/build_assets.py`](../art-source/blender/build_assets.py) | воспроизводимая генерация всех моделей, рига, клипов, GLB и `.blend` | 95 363 |
| [`art-source/blender/verify_assets.py`](../art-source/blender/verify_assets.py) | разбор GLB (включая кожи и клипы), чистый реимпорт, проверка `.blend` | 42 960 |
| [`art-source/blender/render_preview.py`](../art-source/blender/render_preview.py) | headless-рендер тайлов и сборка контактного листа | 18 066 |
| [`art-source/blender/render_rig_preview.py`](../art-source/blender/render_rig_preview.py) | headless-рендер шести поз рига на персонажа | 3 616 |
| [`docs/images/blender-assets-preview.png`](images/blender-assets-preview.png) | контактный лист | 857 479 |
| [`docs/images/rig-preview-warrior.png`](images/rig-preview-warrior.png) | позы рига воина | 1 179 019 |
| [`docs/images/rig-preview-wolf.png`](images/rig-preview-wolf.png) | позы рига волка | 1 025 019 |

SHA-256:

```text
warrior.glb    ad9b6cefb1da8db212c9b1ed63ed266c185bbdc640a6a67c0cdb363b85df04ec
wolf.glb       6503bd2721703751131ac4e9851a110566c08b9065243ca2b0832a0718a9a4db
pine.glb       1f46415d66ba6cf87850560e2363015107aa9cb053c7ea0618e6170020fc4a9f
rock.glb       8607ef418e54e767db606c1d1bf8eea864a1eef5aaf21f8b3115d6fd9548f3ad
campfire.glb   3da4d4a0eb7bece566c519bb240d9ee5c08f8aac4d92f4f535f6a2a204637ecb
.blend         f7262ab7a2f5de2a9b0d8e094e73fa44528a61efb127ce688e4490905b681800
preview.png    2cd7a3a59e5309101aa85131b7e70d93c1d0e1bb39aa1d6a3405b1fff0d97936
rig-warrior     b9932838d1b1a8784bfb0b5ee18767e14f02e35a8a4865dd3dbcea156d0d17fa
rig-wolf        cd16b104747e3d31b8bba106d29a44bc473c9610d86e0b448cbd28e3777bbd81
```

## Контракт координат и иерархия узлов

- Единицы — метры (1 unit = 1 м). В glTF и Godot **+Y вверх**, модель смотрит в **+Z Godot**
  (в Blender — в сторону **−Y**). Origin корня — в точке `(0, 0, 0)` на земле; минимальная
  координата Y всех мешей равна 0.000.
- Корни — пустышки (Empty → в Godot `Node3D`). У воина и волка внутрь корня вложена арматура
  (`WarriorSkeleton` / `WolfSkeleton`), ниже — кости и скинированные меши. У ели, валуна и
  костра меши плоские и статические: без UV, скинов и анимаций.
- Единичные локальные трансформы — у корней, арматур и меш-узлов; кости, наоборот, несут свой
  покой (у воина 17 из 17 костей имеют неединичный покой, у волка — 19 из 19).

```text
Warrior (Empty, origin)
└── WarriorSkeleton (Armature/Skeleton3D)
    ├── bones: hips → spine → chest → neck → head
    │          chest → upperarm.L/R → forearm.L/R → hand.L/R
    │          hips  → thigh.L/R → shin.L/R → foot.L/R
    ├── WarriorBody (Mesh, skin=0, 3 324 треуг., 14 материалов)
    └── Sword (Mesh, skin=0, 438 треуг., 5 материалов; жёстко на hand.R)

Wolf (Empty, origin)
└── WolfSkeleton (Armature/Skeleton3D)
    ├── bones: hips → spine → chest → neck → head
    │          chest → frontleg.L/R → frontshin.L/R → frontfoot.L/R
    │          hips  → tail → tail.tip
    │          hips  → hindthigh.L/R → hindshin.L/R → hindfoot.L/R
    └── WolfBody (Mesh, skin=0, 1 608 треуг., 7 материалов)

Pine (Empty, origin)
└── PineBody (Mesh, 658 треуг., 6 материалов)

Rock (Empty, origin)
└── RockBody (Mesh, 542 треуг., 4 материала)

Campfire (Empty, origin)
├── CampfireBase (Mesh, 652 треуг., 8 материалов)
└── Flames (Mesh, 430 треуг., 4 материала)
```

В Godot импортёр создаёт отдельный узел `Skeleton3D` внутри арматуры, кости становятся его
костями, а меш-узлы — соседями `Skeleton3D`; `AnimationPlayer` — сосед узла арматуры. Именно
так их и находит `godot/scripts/character_anim.gd`.

## Риг, скины и клипы (воин и волк)

Риг строится тем же скриптом `build_assets.py` и полностью детерминирован:

- **Кости.** Воин — `hips`, `spine`, `chest`, `neck`, `head`, `upperarm.L/R`, `forearm.L/R`,
  `hand.L/R`, `thigh.L/R`, `shin.L/R`, `foot.L/R` (17). Волк — `hips`, `spine`, `chest`, `neck`,
  `head`, `frontleg.L/R`, `frontshin.L/R`, `frontfoot.L/R`, `tail`, `tail.tip`,
  `hindthigh.L/R`, `hindshin.L/R`, `hindfoot.L/R` (19).
- **Веса.** Каждая вершина несёт список допустимых костей (`Builder.chain`) и получает две
  ближайшие к ней кости цепочки; веса нормализуются к 1. Heat-map не решается, поэтому скин
  воспроизводим и не зависит от порядка вершин сверх явно заданных цепочек.
- **Скин.** В GLB ровно один скин на персонажа: `joints` перечисляют все кости, есть
  `inverseBindMatrices`, `skin.skeleton` пуст. Меш-узлы (`WarriorBody`, `Sword`, `WolfBody`)
  ссылаются на скин 0.
- **Меч.** Узел `SwordPivot` исчез. Меч жёстко скинен к кости `hand.R`: все его вершины имеют
  одну ненулевую группу `hand.R` с весом 1, а прежний покой пивота (`SWORD_PIVOT_LOCATION` и
  `SWORD_PIVOT_ROTATION`) запечён прямо в вершины. Поэтому клинок следует за анимированной
  правой кистью, а не за статичной пустышкой.
- **Клипы.** Шесть действий на персонажа по 30 fps; все кости ключуются в каждом клипе, каждая
  кость получает `translation`, `rotation` и `scale` (каналов 3 × число костей: 51 у воина,
  57 у волка).

| Клип | Воин, с | Волк, с | Назначение |
|---|---:|---:|---|
| Idle | 2.000 | 2.000 | покой, лёгкое дыхание |
| Walk | 0.800 | 0.800 | шаг |
| Run | 0.533 | 0.533 | бег |
| Attack | 0.600 | 1.000 | замах и удар |
| Hurt | 0.400 | 0.400 | краткая реакция на урон |
| Death | 1.500 | 1.200 | падение и последняя поза |

Длины согласованы с `godot/scripts/balance.gd`: удар воина 0.6 с при `ATTACK_TOTAL_TIME` 0.62;
удар волка 1.0 с при `WOLF_WINDUP` 0.45 + `WOLF_ATTACK_RECOVER_TIME` 0.55. Импортёр GLB отдаёт
все клипы нецикличными, поэтому `character_anim.gd` сам ставит `LOOP_LINEAR` для
`Idle`/`Walk`/`Run` и `LOOP_NONE` для `Attack`/`Hurt`/`Death`.

## Что внутри ассетов

**`warrior.glb`** — воин-северянин: тёмный стальной нагрудник, кожаный ремень с пряжкой и
подсумком, охристая передняя пола с ромбом, приглушённый красно-бурый плащ с охристой
каймой, меховая опушка, наплечники, обмотки и сапоги, рыжевато-каштановая борода с косой,
светлая кожа, конический шлем с наносником и заклёпками, круглый красно-охристый щит с
железным ободом, умбоном и заклёпками. Тело — один скинированный меш `WarriorBody`
(3 324 треуг.); меч — отдельный скинированный узел `Sword` (438 треуг.: рукоять с обмоткой,
навершие, гарда, обоюдоострый клинок с долом-ребром) в правой руке. Рост тела по верху
шлема — 1.82 м; полный AABB 1.849 м из-за поднятого острия меча. Origin у земли.

**`wolf.glb`** — северный волк: серо-бурая спина и бока, светлые морда, грудь, нижняя
челюсть и «щёки», тёмные лапы, нос и кончики ушей, янтарные глаза со зрачками; стоячие уши,
меховой гребень на холке, подвес на груди, кустистый опущенный хвост, четыре лапы с
пальцами. Длина от носа до кончика хвоста — 1.629 м, ширина 0.510 м. Верх корпуса/холка —
около 0.80 м, шерстяной гребень на спине доходит до 0.845 м, кончики ушей — 0.935 м.
Единый скинированный меш `WolfBody`, 1 608 треуг.

**`pine.glb`** — ель высотой ровно 6.000 м, диаметр кроны 2.773 × 2.718 м: тёмный
ствол с пятью корневыми лапами и тремя сухими сучками, 7 ярусов хвои по 12 зубчатых
ветвей-верхушек, тёмная зелень с более светлыми гранями и непрозрачными снежными
акцентами (материал `Snow` на части верхних граней). Один меш `PineBody`, 658 треуг.

**`rock.glb`** — серый валун с гранями: основной камень и два сросшихся/соседних малых
обломка в одном меше `RockBody`; плоское основание на Y=0, лишайниковые и светлые
грани сверху, тёмные снизу. Габариты 1.609 × 1.123 × 1.406 м, 542 треуг.

**`campfire.glb`** — привал диаметром около 1.0 м: кольцо из 9 камней, зола, угли,
5 наклонных брёвен с горящими торцами, 2 поперечных бревна и щепа на `CampfireBase`
(652 треуг.); в `Flames` — 5 непрозрачных гранёных языков пламени и 4 искры (430 треуг.).
Огонь использует штатные emissive-материалы Principled BSDF без прозрачности; `Flames`
можно скрывать или масштабировать отдельно. Общая высота 0.847 м, 11 материалов.

### Палитра

| Назначение | Материалы и sRGB-цвета |
|---|---|
| Воин: кожа, волосы | `Skin #C69A77`, `Hair #7C5234`, `EyeDark #151210` |
| Воин: металл | `SteelDark #3B4148`, `SteelLight #8B969D` |
| Воин: кожа, ткань | `LeatherDark #32251B`, `LeatherMid #61442E`, `ClothDark #2C2F34`, `ClothRed #7D332D`, `ClothRedDark #552522`, `Ochre #A57A42`, `WoodDark #483527` |
| Воин: мех | `FurGrey #777164`, `FurLight #A49A85` |
| Волк | `FurDark #514C43`, `FurMid #70695C`, `FurPale #B8B09C`, `FurLegDark #36322D`, `NoseBlack #171513`, `EyeAmber #D9A43B`, `EarInner #8A746C` |
| Ель | `BarkDark #3A2B20`, `BarkMid #59422E`, `NeedleDark #1E382C`, `NeedleMid #2D4E3B`, `NeedleLight #436550`, `Snow #D2DEE0` |
| Камень | `StoneBase #696E71`, `StoneLight #8A9092`, `StoneDark #4A5054`, `Lichen #5E684F` |
| Костёр | `FireStone #6C6D6B`, `FireStoneLight #8A8B86`, `FireStoneDark #484B4D`, `Ash #282725`, `CharredWood #2A211C`, `WoodCut #6D5238` |
| Огонь | `EmberOrange #E85B1D`, `EmberYellow #FFC24A`, `FlameRed #C43A1E`, `FlameOrange #F07A24`, `FlameYellow #FFD35C` |

Все материалы — Principled BSDF с однотонным `Base Color`, `Roughness` и `Metallic`
(у металлов 0.80–0.85). Огонь и глаза имеют `Emission Color`; сила свечения ≤ 1.0, поэтому
экспорт обходится стандартным glTF `emissiveFactor` без расширений. Материалы
двусторонние (`doubleSided: true`), без карт нормалей, шероховатости и прочих текстур.

Материалы по файлам: `warrior` — 14 (`LeatherDark`, `LeatherMid`, `SteelDark`, `Ochre`,
`SteelLight`, `ClothDark`, `ClothRedDark`, `ClothRed`, `FurGrey`, `FurLight`, `Skin`, `EyeDark`,
`Hair`, `WoodDark`); `wolf` — 7; `pine` — 6; `rock` — 4; `campfire` — 11.

## Исходник Blender

`art-source/blender/north_tract_assets.blend` (2 432 002 Б) открывается как витрина:

- пять исходных коллекций **`Warrior`**, **`Wolf`**, **`Pine`**, **`Rock`**, **`Campfire`** —
  в них настоящие объекты с корнями в `(0, 0, 0)`; они исключены из view layer, чтобы не
  накладываться друг на друга при открытии;
- в коллекциях `Warrior` и `Wolf` лежат арматуры `WarriorSkeleton` (17 костей) и
  `WolfSkeleton` (19 костей) вместе со скинированными мешами; у каждой арматуры шесть
  действий (`Idle`, `Walk`, `Run`, `Attack`, `Hurt`, `Death`), разложенных по одноимённым
  NLA-трекам; у меча единственная группа вершин — `hand.R`;
- коллекция **`Showcase`** — пять collection-instances этих коллекций в ряд (`Warrior` 0.0,
  `Wolf` 2.15, `Campfire` 3.95, `Rock` 5.65, `Pine` 8.0), земля, камера `ShowcaseCamera`,
  солнце и заполняющий свет для рендера;
- текстовый блок `README_NORTH_TRACT` с краткой подсказкой.

Чтобы править геометрию: в Outliner включите нужную исходную коллекцию (снимите исключение
или отключите `Showcase`); экземпляр в `Showcase` обновится сам. После правок в `.blend`
можно запустить `verify_assets.py` / `render_preview.py`; для пересборки GLB штатным путём
используйте `build_assets.py` (он заново создаёт сцену с нуля, включая риг и клипы, и
перезаписывает GLB и `.blend`). В файле 23 объекта, 12 действий, 5 исходных коллекций и
`Showcase`; сиротских мешей и материалов — 0. `.blend1` не создаётся (`save_version = 0`).

## Воспроизводимая сборка и проверки

Из корня репозитория (PowerShell):

```powershell
$blender = 'C:\Users\Курбатов\Tools\Blender-4.5.18\blender-4.5.18-windows-x64\blender.exe'
& $blender --background --factory-startup --python art-source/blender/build_assets.py
& $blender --background --factory-startup --python art-source/blender/verify_assets.py
& $blender --background --factory-startup --python art-source/blender/render_preview.py
& $blender --background --factory-startup --python art-source/blender/render_rig_preview.py
```

`build_assets.py` не принимает внешних входов, использует только встроенные модули Blender
и фиксированные seed; создаёт пять коллекций, риг и клипы, экспортирует каждый GLB выбором
только его корня с потомками и сохраняет `.blend`. Параметры экспорта: `export_format='GLB'`,
`export_yup=True`, `export_apply=True`, `export_texcoords=False`, `export_normals=True`,
`export_materials='EXPORT'`, `export_image_format='NONE'`, `export_cameras=False`,
`export_lights=False`, `export_extras=False`, `export_attributes=False`. Для статических
ассетов — `export_animations=False`, `export_skins=False`, `export_morph=False`; для воина и
волка — `export_skins=True`, `export_animations=True`, `export_animation_mode='NLA_TRACKS'`,
`export_force_sampling=True`. Клипы кладутся в отдельные NLA-треки: иначе экспортёр путал
одноимённые действия воина и волка (у обоих есть кости `head`, `chest` и т. п.) и выдавал
дубли.

`verify_assets.py` делает три независимые проверки и возвращает ненулевой код при ошибке:

1. **Разбор GLB.** Один JSON-чанк и один BIN-чанк; один буфер с `byteLength` без `uri`;
   нет `uri`, `images`, `textures`, `samplers`, `cameras`; `extensionsUsed`/`extensionsRequired`
   отсутствуют; одна сцена, ровно один корень; имена и родители всех узлов совпадают с
   контрактом; корни, арматуры и меши с единичными трансформами; все примитивы — треугольники
   с `POSITION`, `NORMAL`, индексами и материалом, без UV; материалы имеют `baseColorFactor`,
   без текстур и расширений. Границы считаются по фактическим вершинам. Для ригованных
   ассетов дополнительно: ровно один скин и шесть клипов; список костей и `inverseBindMatrices`;
   `JOINTS_0`/`WEIGHTS_0` у каждого примитива, не более двух влияний на вершину, сумма весов 1;
   у меча — жёсткий вес 1 на `hand.R` и геометрическая проверка, что клинок в правой руке,
   поднят вверх и далёк от левой руки; имена и длины всех шести клипов, начало отсчёта с 0,
   сортировка ключей, `LINEAR`-интерполяция, а также полное покрытие всех костей каналами
   `translation`/`rotation`/`scale`. У статических ассетов наличие `skins`/`animations`, наоборот,
   считается ошибкой.
2. **Чистый реимпорт каждого GLB** через `bpy.ops.import_scene.gltf` в новую пустую сцену:
   имена и типы объектов, родители, отсутствие камер и света, число треугольников по мешам и
   итогу, границы (в системе Blender: `(x, y, z) = (x, −z, y)` glTF), материалы с Principled
   BSDF и без `TEX_IMAGE`. Для ригованных ассетов — ровно одна арматура с ожидаемым набором
   костей, шесть действий с правильными длинами, арматурный модификатор и группы вершин у
   мешей, веса из одной–двух групп. Blender-импортёр добавляет служебный объект формы кости
   (`Icosphere`) в коллекцию `glTF_not_exported`; он не считается частью ассета.
3. **Исходник `.blend`:** состав коллекций и объектов, корни в нуле, исключение исходных
   коллекций из view layer, арматуры с ожидаемыми костями и шестью NLA-треками каждая,
   жёсткая привязка меча к `hand.R`, 5 экземпляров `Showcase`, камера, текстовый блок,
   отсутствие сирот.

Последний прогон (25.12.2026): `VERIFY_EXIT=0`.

```text
CHECKED warrior: 614792 B, 21 nodes, 3762 tris, 14 materials, size=[1.1443, 1.8493, 0.8832], skins=1, clips=6
CHECKED wolf: 399376 B, 22 nodes, 1608 tris, 7 materials, size=[0.51, 0.935, 1.6291], skins=1, clips=6
CHECKED pine: 50428 B, 2 nodes, 658 tris, 6 materials, size=[2.7727, 6.0, 2.7179], skins=0, clips=0
CHECKED rock: 42032 B, 2 nodes, 542 tris, 4 materials, size=[1.6086, 1.1228, 1.4064], skins=0, clips=0
CHECKED campfire: 79620 B, 3 nodes, 1082 tris, 11 materials, size=[0.9764, 0.8469, 1.0156], skins=0, clips=0
VERIFY_OK all checks passed; glb_total_bytes=1186248
```

Поведение скелета в Godot проверяет `godot/tests/test_slice.gd` (`_check_skeletal_animation()`):
наличие `Skeleton3D` и числа костей, шесть клипов с ожидаемыми длинами, `LoopMode`, а также
что клип `Idle` меняет позу кости `chest`, а `Death` держит упавшую позу. Кадры настоящей
сцены сохраняет `godot/tests/capture_animation.gd` (бегущий волк, замах воина, мёртвый волк).

`git diff --check` — чисто. Побайтовая повторяемость `build_assets.py` отдельно не
сравнивалась; скрипт детерминирован по коду (фиксированные seed, отсутствие времени и
сети во входах), а хеши выше соответствуют закоммиченным файлам.

## Лицензия

Ассеты оригинальные, созданы процедурно для проекта «Волчий брод — Северный тракт» и
распространяются по **MIT** проекта — см. [`LICENSE`](../LICENSE). Blender — GPL-инструмент;
его лицензия на созданные выходные ассеты не распространяется. Чужие модели, текстуры,
аддоны и шрифты не встраивались; геометрия, риг и палитра придуманы для этого проекта.

## Известные ограничения

- Ель, валун и костёр статические: без скелета, skinning, морфов и встроенных анимаций.
  Ригованы только воин и волк.
- Риг — учебный: 17–19 костей без IK, без контроллеров, без коррекции мышц. Веса — по две
  ближайшие кости цепочки, поэтому на сгибах возможны мягкие «заломы». Скрутка и деформация
  специально не проверялись на кадрах крупным планом.
- Клипы процедурные (заданы позами ключей), а не записаны с живого движения; резких переходов
  между состояниями код не сглаживает, кроме `Death`, который удерживается до конца.
- Нет LOD, collision-мешей и UV (намеренно — только плоские цвета Principled BSDF).
  Текстур, карт нормалей и environment-карт нет.
- Много материалов на воина (14) и костёр (11) — это осознанная плата за детализацию
  плоскими цветами; на слабой встройке это больше draw call, чем у одноцветных мешей.
- Костёр не анимирован: `Flames` — статичный меш с непрозрачными языками пламени;
  мерцание/масштабирование должен делать код. Свечение экспортировано штатным
  `emissiveFactor` (сила ≤ 1.0), без bloom и без `KHR_materials_emissive_strength`.
- Снег на ели — часть верхних граней с материалом `Snow`, а не отдельные сугробы.
- Геометрия собрана из закрытых low-poly примитивов; детали намеренно пересекаются
  (мех, слои одежды, брёвна, пламя), это не единая watertight-поверхность.
- Превью сделано в Blender Workbench с экспозицией +0.28, поэтому тон и контраст в
  Godot Compatibility (другой tonemap/освещение) могут немного отличаться.
- Скелетные анимации и риг проверены на текущем ПК с RTX 3080; на HD 620 поведение и FPS
  **требуют проверки на HD 620 после возврата**.
