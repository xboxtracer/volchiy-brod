extends RefCounted
## Общие константы мира 64×64 м. Не зависят от Node и безопасны для тестов.

const HALF_EXTENT: float = 32.0
const WALK_LIMIT: float = 29.2

# Полоса тропы и коридор, свободный от стволов и валунов.
const PATH_CLEAR_RADIUS: float = 4.6
const CAMPFIRE_Z: float = 6.0
const CAMPFIRE_PATH_OFFSET: float = 3.6

const PLAYER_START_Z: float = 15.0
const WOLF_START_Z: float = 2.0
const WOLF_START_SIDE_OFFSET: float = 0.6
