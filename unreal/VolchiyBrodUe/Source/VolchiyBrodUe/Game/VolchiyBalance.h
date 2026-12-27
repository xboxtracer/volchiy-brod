#pragma once

#include "CoreMinimal.h"

/**
 * Числа баланса, перенесённые из godot/scripts/balance.gd.
 *
 * Источник истины — GDScript-константы; машинный вид — unreal/Data/balance.json
 * (пересобирается unreal/tools/export_balance.py). Этот класс только читает JSON
 * и повторяет формулу урона, чтобы UE-код и тесты не расходились с Godot.
 */
struct VOLCHIYBRODUE_API FVolchiyBalance
{
	// --- статы ---
	int32 WarriorMaxHp = 100;
	int32 WarriorAttack = 20;
	int32 WarriorDefense = 0;
	int32 WolfMaxHp = 60;
	int32 WolfAttack = 18;
	int32 WolfDefense = 0;
	int32 MinDamage = 1;

	// --- удар героя (секунды, метры, градусы) ---
	float AttackWindup = 0.12f;
	float AttackSwing = 0.16f;
	float AttackRecover = 0.10f;
	float AttackReturn = 0.24f;
	float AttackTotal = 0.62f;
	float AttackActive = 0.28f;
	float AttackCooldown = 0.68f;
	float AttackRange = 2.7f;
	float AttackHalfArcDeg = 62.0f;
	float AttackAimAssistRange = 1.3f;
	float AttackAimAssistAngleDeg = 55.0f;
	float AttackVerticalTolerance = 1.6f;
	float AttackMoveFactor = 0.35f;

	// --- движение ---
	float WarriorWalkSpeed = 4.2f;
	float WarriorSprintSpeed = 6.6f;
	float WolfSpeed = 4.8f;

	// --- ИИ волка ---
	float WolfAggroRange = 20.0f;
	float WolfAttackRange = 2.25f;
	float WolfAttackReach = 2.6f;
	float WolfWindup = 0.45f;
	float WolfRecover = 0.55f;
	float WolfCooldown = 1.15f;
	float WolfVerticalTolerance = 1.6f;
	float WolfStopDistance = 1.9f;

	/** Закешированные числа (читает balance.json один раз, при ошибке — значения по умолчанию). */
	static const FVolchiyBalance& Get();

	/** Урон по формуле Godot: attack <= 0 -> 0, иначе max(MIN_DAMAGE, round(attack*100/(100+max(defense,0)))). */
	static int32 Damage(int32 Attack, int32 Defense);

	/** Сколько ударов нужно, чтобы снять HitPoints: hit_points <= 0 -> 0. */
	static int32 HitsToKill(int32 HitPoints);

	/** Путь к balance.json (переопределяется переменной среды VB_BALANCE_JSON). */
	static FString ResolvedJsonPath();

	/** Читает JSON. Возвращает false, если файл недоступен/битый (значения остаются по умолчанию). */
	bool LoadFromJson(const FString& Path);
};
