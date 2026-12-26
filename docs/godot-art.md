# Оригинальные low-poly ассеты для Godot

Дата: 26.12.2026. Ветка: `godot-migration`. Инструмент: Blender 5.3.1, только фоновый режим
(`--background`), превью — Workbench. Внешние модели, текстуры, шрифты, аддоны, библиотеки и
сетевые загрузки не использовались. Воин, рыцарь и волк — ригованные модели со скелетом и
шестью клипами; ель, валун и костёр остаются статическими мешами. Проверка GLB и `.blend`
выполнена средствами Blender (`verify_assets.py`), а поведение скелета и клипов в рантайме —
средствами Godot (`test_slice.gd`, `capture_animation.gd`).

![Контактный лист шести ассетов](images/blender-assets-preview.png)

Превью `docs/images/blender-assets-preview.png` — 1600×1080, 1 029 996 Б (равномерная сетка 3 × 2).
Каждый 3D-тайл — отдельный headless-рендер Workbench ранее экспортированного GLB; шапка, подписи
и подвал также отрисованы в Blender. Это не скриншот Godot.

Позы рига (по шесть кадров на персонажа) — `docs/images/rig-preview-warrior.png` (1 179 904 Б),
`docs/images/rig-preview-knight.png` (1 228 779 Б) и `docs/images/rig-preview-wolf.png`
(1 025 567 Б); их делает `art-source/blender/render_rig_preview.py`.

## Состав и размеры

| Ассет | Файл | Размер, Б | Треугольники | Узлы | Материалы | Кости | Клипов | Габариты glTF X×Y×Z, м |
|---|---|---:|---:|---:|---:|---:|---:|---|
| Воин | [`warrior.glb`](../godot/assets/models/warrior.glb) | 614 792 | 3 762 | 21 | 14 | 17 | 6 | 1.144 × 1.849 × 0.883 |
| Рыцарь | [`knight.glb`](../godot/assets/models/knight.glb) | 649 592 | 4 254 | 21 | 10 | 17 | 6 | 1.121 × 2.078 × 0.951 |
| Волк | [`wolf.glb`](../godot/assets/models/wolf.glb) | 399 376 | 1 608 | 22 | 7 | 19 | 6 | 0.510 × 0.935 × 1.629 |
| Ель | [`pine.glb`](../godot/assets/models/pine.glb) | 50 428 | 658 | 2 | 6 | — | — | 2.773 × 6.000 × 2.718 |
| Валун | [`rock.glb`](../godot/assets/models/rock.glb) | 42 032 | 542 | 2 | 4 | — | — | 1.609 × 1.123 × 1.406 |
| Костёр | [`campfire.glb`](../godot/assets/models/campfire.glb) | 79 620 | 1 082 | 3 | 11 | — | — | 0.976 × 0.847 × 1.016 |

Итого GLB: **1 835 840 Б**, 71 узел, 11 906 треугольников, 3 скина и 18 клипов. Каждый файл
меньше 1 МБ, сумма меньше 4 МБ. Воин, рыцарь и волк стали заметно больше статических моделей:
скин хранит обратные матрицы привязки, а клипы — сэмплы трансформов всех костей.

> **Важно (26.12.2026):** деревья в игре — уже не процедурная сосна `pine.glb`, а **ель
> TRELLIS.2** (`fir.glb` и `high/fir_variant{1,2}.glb`), собранная по пайплайну проекта
> (Qwen → четыре ракурса → TRELLIS.2 + Blender). Строка «Ель» в таблице выше и её описание
> ниже — исходная low-poly-модель эпохи среза: файлы `pine*.glb` остаются в `art-source` и
> `godot/assets`, но игровым кодом больше не загружаются. Действующие деревья — в разделе
> «Деревья: ель TRELLIS.2».

Сопутствующие файлы:

| Файл | Назначение | Размер, Б |
|---|---|---:|
| [`art-source/blender/north_tract_assets.blend`](../art-source/blender/north_tract_assets.blend) | редактируемый исходник Blender | 478 014 |
| [`art-source/blender/build_assets.py`](../art-source/blender/build_assets.py) | воспроизводимая генерация всех моделей, рига, клипов, GLB и `.blend` | 116 448 |
| [`art-source/blender/verify_assets.py`](../art-source/blender/verify_assets.py) | разбор GLB (включая кожи и клипы), чистый реимпорт, проверка `.blend` | 45 196 |
| [`art-source/blender/render_preview.py`](../art-source/blender/render_preview.py) | headless-рендер тайлов и сборка контактного листа | 18 278 |
| [`art-source/blender/render_rig_preview.py`](../art-source/blender/render_rig_preview.py) | headless-рендер шести поз рига на персонажа | 3 807 |
| [`docs/images/blender-assets-preview.png`](images/blender-assets-preview.png) | контактный лист | 1 029 996 |
| [`docs/images/rig-preview-warrior.png`](images/rig-preview-warrior.png) | позы рига воина | 1 179 904 |
| [`docs/images/rig-preview-knight.png`](images/rig-preview-knight.png) | позы рига рыцаря | 1 228 779 |
| [`docs/images/rig-preview-wolf.png`](images/rig-preview-wolf.png) | позы рига волка | 1 025 567 |

SHA-256:

```text
warrior.glb    bbea5da27db4264e9309690d57e0f1bff1b5c572b97ce7c795c47dc3da93fb35
knight.glb     d6b3215f29494b71fee894e8c61f227c32c637da52ae4eb5439ded09d1143a60
wolf.glb       9dac9016998624e18e135b8e7060a50275810f567744a4e330d325b0f73c89bd
pine.glb       3fbded6ce13584f8f55770121bdf7cf429d12811a655d7993f873264dedba531
rock.glb       a3b5527b5572921e09aaca6037216e5177e856d77f229d86e80a707579586e22
campfire.glb   4450c08c46eb594c0d130b02b77a6c6caa21ba0ebe87d0cc94c73b5e32fc59a3
.blend         08768df5ce0f2a543ba724e81b43d8bb014a5e98fa9b0a45602dc4fbabe1aa0d
preview.png    3d3ddb15313cdace25bb33da93ba6125cd241627580b203d081044339474bfb4
rig-warrior    f51c5cf1fe068893e0db3b6c99df96ffab2e710f24dac94e718c08b984a017db
rig-knight     360cc4c7a02b6c7aed0fea098f310fe7c9649d534ad2f72d6741e0ac045329b7
rig-wolf       c539c0c469e2e562e77ee942bf70af0a7fb305b3db3cee1426af19332ea94026
```

## Контракт координат и иерархия узлов

- Единицы — метры (1 unit = 1 м). В glTF и Godot **+Y вверх**, модель смотрит в **+Z Godot**
  (в Blender — в сторону **−Y**). Origin корня — в точке `(0, 0, 0)` на земле; минимальная
  координата Y всех мешей равна 0.000.
- Корни — пустышки (Empty → в Godot `Node3D`). У воина, рыцаря и волка внутрь корня вложена
  арматура (`WarriorSkeleton` / `KnightSkeleton` / `WolfSkeleton`), ниже — кости и скинированные
  меши. У ели, валуна и костра меши плоские и статические: без UV, скинов и анимаций.
- Единичные локальные трансформы — у корней, арматур и меш-узлов; кости, наоборот, несут свой
  покой (у воина и рыцаря 17 из 17 костей имеют неединичный покой, у волка — 19 из 19).

```text
Warrior (Empty, origin)
└── WarriorSkeleton (Armature/Skeleton3D)
    ├── bones: hips → spine → chest → neck → head
    │          chest → upperarm.L/R → forearm.L/R → hand.L/R
    │          hips  → thigh.L/R → shin.L/R → foot.L/R
    ├── WarriorBody (Mesh, skin=0, 3 324 треуг., 14 материалов)
    └── Sword (Mesh, skin=0, 438 треуг., 5 материалов; жёстко на hand.R)

Knight (Empty, origin)
└── KnightSkeleton (Armature/Skeleton3D)
    ├── bones: hips → spine → chest → neck → head
    │          chest → upperarm.L/R → forearm.L/R → hand.L/R
    │          hips  → thigh.L/R → shin.L/R → foot.L/R
    ├── KnightBody (Mesh, skin=0, 3 720 треуг., 8 материалов)
    └── KnightSword (Mesh, skin=0, 534 треуг., 6 материалов; жёстко на hand.R)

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

## Риг, скины и клипы (воин, рыцарь и волк)

Риг строится тем же скриптом `build_assets.py` и полностью детерминирован:

- **Кости.** Воин и рыцарь — `hips`, `spine`, `chest`, `neck`, `head`, `upperarm.L/R`,
  `forearm.L/R`, `hand.L/R`, `thigh.L/R`, `shin.L/R`, `foot.L/R` (по 17, имена совпадают,
  поэтому один код Godot может управлять обоими). Волк — `hips`, `spine`, `chest`, `neck`,
  `head`, `frontleg.L/R`, `frontshin.L/R`, `frontfoot.L/R`, `tail`, `tail.tip`,
  `hindthigh.L/R`, `hindshin.L/R`, `hindfoot.L/R` (19).
- **Веса.** Каждая вершина несёт список допустимых костей (`Builder.chain`) и получает две
  ближайшие к ней кости цепочки; веса нормализуются к 1. Heat-map не решается, поэтому скин
  воспроизводим и не зависит от порядка вершин сверх явно заданных цепочек.
- **Скин.** В GLB ровно один скин на персонажа: `joints` перечисляют все кости, есть
  `inverseBindMatrices`, `skin.skeleton` пуст. Меш-узлы (`WarriorBody`, `Sword`, `KnightBody`,
  `KnightSword`, `WolfBody`) ссылаются на скин 0.
- **Мечи.** Узел `SwordPivot` исчез. Оба меча — воина и рыцаря — жёстко скинены к кости
  `hand.R`: все их вершины имеют одну ненулевую группу `hand.R` с весом 1, а прежний покой
  пивота (`SWORD_PIVOT_*` / `KNIGHT_SWORD_PIVOT_*`) запечён прямо в вершины. Поэтому клинки
  следуют за анимированной правой кистью, а не за статичной пустышкой; экспортёр не добавляет
  узлов-пивотов, и локальные трансформы всех узлов остаются единичными.
- **Клипы.** Шесть действий на персонажа по 30 fps; все кости ключуются в каждом клипе, каждая
  кость получает `translation`, `rotation` и `scale` (каналов 3 × число костей: 51 у воина,
  51 у рыцаря, 57 у волка).

| Клип | Воин, с | Рыцарь, с | Волк, с | Назначение |
|---|---:|---:|---:|---|
| Idle | 2.000 | 2.000 | 2.000 | покой, лёгкое дыхание |
| Walk | 0.800 | 0.800 | 0.800 | шаг |
| Run | 0.533 | 0.533 | 0.533 | бег |
| Attack | 0.600 | 0.800 | 1.000 | замах и удар |
| Hurt | 0.400 | 0.400 | 0.400 | краткая реакция на урон |
| Death | 1.500 | 1.500 | 1.200 | падение и последняя поза |

Клипы рыцаря повторяют клипы воина (Idle/Walk/Run/Hurt/Death) один в один, отличается только
`Attack` — более тяжёлый замах на 24 кадра (0.800 с) вместо 18 (0.600 с). Длины воина и волка
согласованы с `godot/scripts/balance.gd`: удар воина 0.6 с при `ATTACK_TOTAL_TIME` 0.62; удар
волка 1.0 с при `WOLF_WINDUP` 0.45 + `WOLF_ATTACK_RECOVER_TIME` 0.55. Рыцарь пока не подключён
к игровой логике (отдельный следующий этап), поэтому констант для его удара в `balance.gd` нет.
Импортёр GLB отдаёт все клипы нецикличными, поэтому `character_anim.gd` сам ставит `LOOP_LINEAR`
для `Idle`/`Walk`/`Run` и `LOOP_NONE` для `Attack`/`Hurt`/`Death`.

## Что внутри ассетов

**`warrior.glb`** — воин-северянин: тёмный стальной нагрудник, кожаный ремень с пряжкой и
подсумком, охристая передняя пола с ромбом, приглушённый красно-бурый плащ с охристой
каймой, меховая опушка, наплечники, обмотки и сапоги, рыжевато-каштановая борода с косой,
светлая кожа, конический шлем с наносником и заклёпками, круглый красно-охристый щит с
железным ободом, умбоном и заклёпками. Тело — один скинированный меш `WarriorBody`
(3 324 треуг.); меч — отдельный скинированный узел `Sword` (438 треуг.: рукоять с обмоткой,
навершие, гарда, обоюдоострый клинок с долом-ребром) в правой руке. Рост тела по верху
шлема — 1.82 м; полный AABB 1.849 м из-за поднятого острия меча. Origin у земли.

**`knight.glb`** — рыцарь-паладин из референс-листа (вариант «паладин на фоне горящей деревни»):
яркие золотые латы поверх светлого кремового сюрко, наглухо закрытый шлем с зубчатой короной,
гребнем и забралом, кремовый плащ с золотой каймой, наплечники из трёх лам, набедренники, поножи
с гребнями и наколенниками, длинные сабатоны, нагрудная звезда с красным камнем и церемониальный
полуторный меч. Тело — один скинированный меш `KnightBody` (3 720 треуг., 8 материалов); меч —
отдельный скинированный узел `KnightSword` (534 треуг., 6 материалов: рукоять с золотой обмоткой,
навершие с камнем, длинная гарда и обоюдоострый клинок с долом) в правой руке. Рост до гребня
шлема — около 2.02 м; полный AABB 2.078 м из-за поднятого острия меча. Риг и клипы — те же, что у
воина (17 костей, шесть клипов), поэтому рыцарь «бесплатно» совместим с `character_anim.gd`.
Origin у земли.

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
| Рыцарь: золото | `GoldBright #D9A93C`, `GoldMid #B4862C`, `GoldDark #7E5C1C` |
| Рыцарь: клинок | `SilverLight #C9CFD4`, `SilverDark #8E979E` |
| Рыцарь: ткань, камень | `ClothCream #E2D9C4`, `ClothCreamDark #B9AB8E`, `GemRed #8A1F24` (и `LeatherDark`, `EyeDark` из палитры воина) |
| Волк | `FurDark #514C43`, `FurMid #70695C`, `FurPale #B8B09C`, `FurLegDark #36322D`, `NoseBlack #171513`, `EyeAmber #D9A43B`, `EarInner #8A746C` |
| Ель | `BarkDark #3A2B20`, `BarkMid #59422E`, `NeedleDark #1E382C`, `NeedleMid #2D4E3B`, `NeedleLight #436550`, `Snow #D2DEE0` |
| Камень | `StoneBase #696E71`, `StoneLight #8A9092`, `StoneDark #4A5054`, `Lichen #5E684F` |
| Костёр | `FireStone #6C6D6B`, `FireStoneLight #8A8B86`, `FireStoneDark #484B4D`, `Ash #282725`, `CharredWood #2A211C`, `WoodCut #6D5238` |
| Огонь | `EmberOrange #E85B1D`, `EmberYellow #FFC24A`, `FlameRed #C43A1E`, `FlameOrange #F07A24`, `FlameYellow #FFD35C` |

Все материалы — Principled BSDF с однотонным `Base Color`, `Roughness` и `Metallic`
(у металлов 0.85–0.95; сильнее всего блестит золото рыцаря `GoldBright`, 0.95). Огонь и глаза
имеют `Emission Color`; сила свечения ≤ 1.0, поэтому экспорт обходится стандартным glTF
`emissiveFactor` без расширений. Материалы двусторонние (`doubleSided: true`), без карт нормалей,
шероховатости и прочих текстур.

Материалы по файлам: `warrior` — 14 (`LeatherDark`, `LeatherMid`, `SteelDark`, `Ochre`,
`SteelLight`, `ClothDark`, `ClothRedDark`, `ClothRed`, `FurGrey`, `FurLight`, `Skin`, `EyeDark`,
`Hair`, `WoodDark`); `knight` — 10 (`GoldBright`, `GoldMid`, `GoldDark`, `SilverLight`,
`SilverDark`, `ClothCream`, `ClothCreamDark`, `GemRed`, и общие с воином `LeatherDark`, `EyeDark`);
`wolf` — 7; `pine` — 6; `rock` — 4; `campfire` — 11.

## Исходник Blender

`art-source/blender/north_tract_assets.blend` (478 014 Б) открывается как витрина:

- шесть исходных коллекций **`Warrior`**, **`Knight`**, **`Wolf`**, **`Pine`**, **`Rock`**,
  **`Campfire`** — в них настоящие объекты с корнями в `(0, 0, 0)`; они исключены из view layer,
  чтобы не накладываться друг на друга при открытии;
- в коллекциях `Warrior`, `Knight` и `Wolf` лежат арматуры `WarriorSkeleton` (17 костей),
  `KnightSkeleton` (17 костей) и `WolfSkeleton` (19 костей) вместе со скинированными мешами; у
  каждой арматуры шесть действий (`Idle`, `Walk`, `Run`, `Attack`, `Hurt`, `Death`), разложенных
  по одноимённым NLA-трекам; у обоих мечей единственная группа вершин — `hand.R`;
- коллекция **`Showcase`** — шесть collection-instances этих коллекций в ряд (`Warrior` 0.0,
  `Knight` 2.20, `Wolf` 4.50, `Campfire` 6.30, `Rock` 8.00, `Pine` 10.35), земля, камера
  `ShowcaseCamera`, солнце и заполняющий свет для рендера;
- текстовый блок `README_NORTH_TRACT` с краткой подсказкой.

Чтобы править геометрию: в Outliner включите нужную исходную коллекцию (снимите исключение
или отключите `Showcase`); экземпляр в `Showcase` обновится сам. После правок в `.blend`
можно запустить `verify_assets.py` / `render_preview.py`; для пересборки GLB штатным путём
используйте `build_assets.py` (он заново создаёт сцену с нуля, включая риг и клипы, и
перезаписывает GLB и `.blend`). В файле 28 объектов, 18 действий, 6 исходных коллекций и
`Showcase`; сиротских мешей и материалов — 0. `.blend1` не создаётся (`save_version = 0`).

## Воспроизводимая сборка и проверки

Из корня репозитория (PowerShell):

```powershell
$blender = 'C:\Users\Overlord\Tools\Blender-5.3.1\blender-5.3.1-windows-x64\blender.exe'
& $blender --background --factory-startup --python art-source/blender/build_assets.py
& $blender --background --factory-startup --python art-source/blender/verify_assets.py
& $blender --background --factory-startup --python art-source/blender/render_preview.py
& $blender --background --factory-startup --python art-source/blender/render_rig_preview.py
```

`build_assets.py` не принимает внешних входов, использует только встроенные модули Blender
и фиксированные seed; создаёт шесть коллекций, риг и клипы, экспортирует каждый GLB выбором
только его корня с потомками и сохраняет `.blend`. Параметры экспорта: `export_format='GLB'`,
`export_yup=True`, `export_apply=True`, `export_texcoords=False`, `export_normals=True`,
`export_materials='EXPORT'`, `export_image_format='NONE'`, `export_cameras=False`,
`export_lights=False`, `export_extras=False`, `export_attributes=False`. Для статических
ассетов — `export_animations=False`, `export_skins=False`, `export_morph=False`; для воина,
рыцаря и волка — `export_skins=True`, `export_animations=True`, `export_animation_mode='NLA_TRACKS'`,
`export_force_sampling=True`. Клипы кладутся в отдельные NLA-треки: иначе экспортёр путал
одноимённые действия воина, рыцаря и волка (у всех есть кости `head`, `chest` и т. п.) и выдавал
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
   жёсткая привязка обоих мечей к `hand.R`, 6 экземпляров `Showcase`, камера, текстовый блок,
   отсутствие сирот.

Последний прогон (26.12.2026): `VERIFY_EXIT=0`.

```text
CHECKED warrior: 614792 B, 21 nodes, 3762 tris, 14 materials, size=[1.1443, 1.8493, 0.8832], skins=1, clips=6
CHECKED knight: 649592 B, 21 nodes, 4254 tris, 10 materials, size=[1.1214, 2.0782, 0.9509], skins=1, clips=6
CHECKED wolf: 399376 B, 22 nodes, 1608 tris, 7 materials, size=[0.51, 0.935, 1.6291], skins=1, clips=6
CHECKED pine: 50428 B, 2 nodes, 658 tris, 6 materials, size=[2.7727, 6.0, 2.7179], skins=0, clips=0
CHECKED rock: 42032 B, 2 nodes, 542 tris, 4 materials, size=[1.6086, 1.1228, 1.4064], skins=0, clips=0
CHECKED campfire: 79620 B, 3 nodes, 1082 tris, 11 materials, size=[0.9764, 0.8469, 1.0156], skins=0, clips=0
VERIFY_OK all checks passed; glb_total_bytes=1835840
```

Поведение скелета в Godot проверяет `godot/tests/test_slice.gd` (`_check_skeletal_animation()`):
наличие `Skeleton3D` и числа костей, шесть клипов с ожидаемыми длинами, `LoopMode`, а также
что клип `Idle` меняет позу кости `chest`, а `Death` держит упавшую позу. Кадры настоящей
сцены сохраняет `godot/tests/capture_animation.gd` (бегущий волк, замах воина, мёртвый волк).

`git diff --check` — чисто. Побайтовая повторяемость `build_assets.py` отдельно не
сравнивалась; скрипт детерминирован по коду (фиксированные seed, отсутствие времени и
сети во входах), а хеши выше соответствуют закоммиченным файлам.

## Деревья: ель TRELLIS.2

С 26.12.2026 деревья в игре — не процедурные сосны `pine*.glb`, а **ель TRELLIS.2**, собранная по
пайплайну проекта (Qwen-Image 2.1 turbo → четыре ракурса → реконструкция TRELLIS.2 → нормализация
и ужатие в Blender). Сосновые `pine.glb` и `high/pine_variant{1,2}.glb` остаются исходной
low-poly-моделью эпохи среза, но игровым кодом больше не загружаются.

| Ассет | Файл | Размер, Б | Треугольники | Габариты glTF X×Y×Z, м | Где используется |
|---|---|---:|---:|---|---|
| Ель (массовый лес) | [`fir.glb`](../godot/assets/models/fir.glb) | 1 762 844 | 5 000 | 4.117 × 6.351 × 4.074 | лес, `FIR_COUNT` = 38 на чанк |
| Ель (вблизи, HIGH) | [`fir_variant1.glb`](../godot/assets/high/fir_variant1.glb) | 2 556 968 | 25 000 | 4.123 × 6.495 × 4.081 | `HIGH_TREE_COUNT` = 8 на чанк |
| Ель (вблизи, HIGH) | [`fir_variant2.glb`](../godot/assets/high/fir_variant2.glb) | 2 557 448 | 25 000 | 3.891 × 6.805 × 3.876 | то же (другой силуэт) |

Каждая модель — один статический меш (одна PBR-группа, три карты 512 × 512: baseColor,
metallic-roughness, normal) поверх исходных 4096²/2048² от TRELLIS.2. Высота со снежной кроной
≈ 6,4–6,8 м, основание в `y = 0`, центр по X/Z; оси — как у остальных ассетов (+Y вверх). Ель
полигональная low-poly-сетка после ужатия из ≈ 700 000 треугольников, поэтому стоит как обычный
статический GLB (без скелета, скинов и анимаций).

SHA-256:

```text
fir.glb           DB2BB0D8D203252CECA26E761F8F8EA60CAD309A65C765C188B4AA1C318A691B
fir_variant1.glb  C0A9ECAB88E7FA196F202ECD2C6658E942AF0C5AB1E42FA5B02D619A54C674E7
fir_variant2.glb  68B0277A05D97738FA24EED946264E168FA3048A5E35D039067157D9BF7A581D
```

Скрипты пайплайна лежат вне репозитория, в `D:\ai`: `qwen_fir_views.py` (ракурсы), `trellis2_fir_api.json`
(прогон ComfyUI), `fir_game.py` (нормализация/ужатие GLB), `render_glb_views.py` + `montage.py`
(ракурсы и контактный лист). Превью модели — [5k](images/fir-trellis2-5k.png),
[25k](images/fir-trellis2-25k.png); вид в игре (medium / high / крупный план) —
[images/fir-world.png](images/fir-world.png); кадры и замер — [evidence/3080/stage-fir/](evidence/3080/stage-fir/).

## Лицензия

Ассеты оригинальные, созданы процедурно для проекта «Волчий брод — Северный тракт» и
распространяются по **MIT** проекта — см. [`LICENSE`](../LICENSE). Blender — GPL-инструмент;
его лицензия на созданные выходные ассеты не распространяется. Чужие модели, текстуры,
аддоны и шрифты не встраивались; геометрия, риг и палитра придуманы для этого проекта.

## Известные ограничения

- Ель, валун и костёр статические: без скелета, skinning, морфов и встроенных анимаций.
  Ригованы воин, рыцарь и волк.
- Рыцарь пока не подключён к игровой логике Godot: он собран, экспортирован и проверен как
  ассет (те же имена костей и клипов, что у воина), но сцену, поведение и константы удара для
  него ещё предстоит добавить отдельным этапом.
- Риг — учебный: 17–19 костей без IK, без контроллеров, без коррекции мышц. Веса — по две
  ближайшие кости цепочки, поэтому на сгибах возможны мягкие «заломы». Скрутка и деформация
  специально не проверялись на кадрах крупным планом.
- Клипы процедурные (заданы позами ключей), а не записаны с живого движения; резких переходов
  между состояниями код не сглаживает, кроме `Death`, который удерживается до конца.
- Нет LOD, collision-мешей и UV (намеренно — только плоские цвета Principled BSDF).
  Текстур, карт нормалей и environment-карт нет.
- Много материалов на воина (14), костёр (11) и рыцаря (10) — это осознанная плата за детализацию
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
