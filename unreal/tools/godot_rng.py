"""Точный порт генератора случайных чисел Godot 4 (RandomPCG / RandomNumberGenerator).

Реализация повторяет core/math/random_pcg.h и thirdparty/misc/pcg.h движка:
поток байт в байт совпадает с GDScript `rng.randi()/randf()/randf_range()/randi_range()`
при `rng.seed = <int>`. Значения выверены по живому Godot 4.8 (см. --selftest).

Важно про точность: официальные сборки Godot 4 собираются с `real_t = float`,
поэтому `randf()` и `randf_range()` возвращают 32-битные значения (round-to-nearest),
хотя арифметика GDScript (`sin`, `cos`, `sqrt`, обычные выражения) — 64-битная.
Функция f32() ниже заменяет приведение к real_t.

Запуск самопроверки:  python godot_rng.py     (печатает RNG_SELFTEST_OK, код 0)
"""

import struct
import sys

MASK32 = 0xFFFFFFFF
MASK64 = 0xFFFFFFFFFFFFFFFF
PCG_MULT = 6364136223846793005
PCG_DEFAULT_INC_64 = 1442695040888963407
DEFAULT_SEED = 12047754176567800795
TAU = 6.283185307179586


def f32(value):
    """Округление до IEEE-754 single, как приведение к real_t (float)."""
    return struct.unpack("<f", struct.pack("<f", value))[0]


class GodotRNG:
    """RandomNumberGenerator из Godot 4 (движок PCG32)."""

    def __init__(self, p_seed=DEFAULT_SEED):
        self._state = 0
        self._inc = 0
        self.seed(p_seed)

    # --- состояние -------------------------------------------------------
    def seed(self, p_seed):
        """pcg32_srandom_r(state, inc = PCG_DEFAULT_INC_64)."""
        self._state = 0
        self._inc = ((PCG_DEFAULT_INC_64 << 1) | 1) & MASK64
        self._next32()
        self._state = (self._state + (int(p_seed) & MASK64)) & MASK64
        self._next32()

    def get_state(self):
        return self._state

    # --- генераторы ------------------------------------------------------
    def _next32(self):
        """pcg32_random_r: uint32 из 64-битного состояния."""
        old = self._state
        self._state = (old * PCG_MULT + self._inc) & MASK64
        xorshifted = (((old >> 18) ^ old) >> 27) & MASK32
        rot = (old >> 59) & 31
        return ((xorshifted >> rot) | (xorshifted << ((32 - rot) & 31))) & MASK32

    def randi(self):
        """RandomNumberGenerator.randi() — uint32 как int."""
        return self._next32()

    def randf(self):
        """real_t randf(): ЛДАМП из RandomPCG::randf() на 32-битных значениях."""
        proto = self._next32()
        if proto == 0:
            return 0.0
        sig = self._next32() | 0x80000001
        clz32 = 32 - proto.bit_length()
        # LDEXPF((float)sig, -32 - CLZ32(proto)): sig до single, затем точный сдвиг.
        return f32(sig) * (2.0 ** (-32 - clz32))

    def randf_range(self, p_from, p_to):
        """real_t randf_range(from, to): randf() * (b - a) + a в 32-битной точности."""
        a = f32(p_from)
        b = f32(p_to)
        if a == b:
            return a
        return f32(f32(self.randf() * f32(b - a)) + a)

    def _bounded_rand(self, bound):
        """pcg32_boundedrand_r: беззнаковый отбрасывающий отбор."""
        bound &= MASK32
        # uint32 threshold = -bound % bound  ==  (2**32 - bound) % bound
        threshold = ((MASK32 + 1) - bound) % bound
        while True:
            r = self._next32()
            if r >= threshold:
                return r % bound

    def randi_range(self, p_from, p_to):
        """RandomPCG::random(int, int): bound = |a - b| + 1, результат + MIN(a, b)."""
        a = int(p_from)
        b = int(p_to)
        if a == b:
            return a
        return self._bounded_rand(abs(a - b) + 1) + min(a, b)


# ---------------------------------------------------------------------------
# Самопроверка: значения сняты с живого Godot 4.8
# ---------------------------------------------------------------------------

_RANDI_1337 = [1093139011, 3474274987, 3059344649, 952836860,
               3100905714, 2710554566, 4028416123, 1006208204]
_RANDF_1337 = [0.40445885062218, 0.72184962034225, 0.63110017776489,
               0.73427611589432, 0.35983124375343, 0.17391316592693,
               0.48831605911255, 0.53471094369888]
_PHASES_9256 = [0.94298327, 2.6256068, 2.5429826, 5.6582975,
                5.2671847, 4.521816, 4.8709264, 3.966001]


def selftest(verbose=False):
    """Возвращает True при совпадении со значениями живого Godot."""
    ok = True

    rng = GodotRNG(1337)
    got = [rng.randi() for _ in range(8)]
    if got != _RANDI_1337:
        ok = False
        print("RNG_SELFTEST_FAIL randi(seed=1337)\n  ожидалось %s\n  получено  %s" % (_RANDI_1337, got))

    # Эталонные значения Godot напечатаны с усечением знаков, поэтому сверяем
    # ровно то число, которое они задают: значение после приведения к real_t.
    rng = GodotRNG(1337)
    got = [rng.randf() for _ in range(8)]
    for i, (a, b) in enumerate(zip(got, _RANDF_1337)):
        if a != f32(b):
            ok = False
            print("RNG_SELFTEST_FAIL randf(seed=1337)[%d]: %.17g != %.17g" % (i, a, f32(b)))
        elif verbose:
            print("  randf[%d] = %.17g" % (i, a))

    # Фазы мира: seed 1337 + 7919 = 9256, восемь randf_range(0, TAU).
    rng = GodotRNG(9256)
    got = [rng.randf_range(0.0, TAU) for _ in range(8)]
    for i, (a, b) in enumerate(zip(got, _PHASES_9256)):
        if a != f32(b):
            ok = False
            print("RNG_SELFTEST_FAIL phase(seed=9256)[%d]: %.17g != %.17g" % (i, a, f32(b)))
        elif verbose:
            print("  phase[%d] = %.17g" % (i, a))

    # randi_range не проверялся по живому Godot: проверяем инварианты границ и
    # детерминизм (диапазон и совпадение при одном seed).
    for lo, hi in [(0, 0), (0, 2), (5, 9), (-3, 3), (0, 2147483647)]:
        rng_a = GodotRNG(4242)
        rng_b = GodotRNG(4242)
        for _ in range(200):
            v = rng_a.randi_range(lo, hi)
            if not (lo <= v <= hi) or v != rng_b.randi_range(lo, hi):
                ok = False
                print("RNG_SELFTEST_FAIL randi_range(%d, %d): значение %d вне границ/недетерминировано" % (lo, hi, v))
                break

    return ok


def main(argv):
    verbose = "--verbose" in argv or "-v" in argv
    if selftest(verbose):
        print("RNG_SELFTEST_OK")
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
