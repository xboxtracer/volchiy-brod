#pragma once

#include "CoreMinimal.h"

/**
 * Общие переводы координат Godot <-> UE для геймплейных классов.
 *
 * Godot: (x, y — вверх, z) метры. UE: (X = -godot z, Y = godot x, Z = godot y)
 * сантиметры. Внутри героя/волка удобнее держать «godot-плоскость» (x, z) в
 * метрах, а высоту считать через рельеф — так формулы совпадают с GDScript.
 */
namespace Volchiy
{
constexpr float MetersToCm = 100.0f;
constexpr float CmToMeters = 0.01f;

/** UE-локация -> godot (x, z) в метрах. */
inline FVector2D GodotXZFromUe(const FVector& Location)
{
	return FVector2D(Location.Y * CmToMeters, -Location.X * CmToMeters);
}

/** godot (x, z) + высота (метры) -> UE-локация (сантиметры). */
inline FVector UeFromGodot(const FVector2D& XZ, float GodotY)
{
	return FVector(-XZ.Y * MetersToCm, XZ.X * MetersToCm, GodotY * MetersToCm);
}

/** Порт godot lerp_angle для градусов. */
inline float LerpAngleDeg(float Current, float Target, float Alpha)
{
	return Current + FMath::FindDeltaAngleDegrees(Current, Target) * Alpha;
}
} // namespace Volchiy
