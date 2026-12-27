#pragma once

#include "CoreMinimal.h"
#include "UObject/Interface.h"

#include "VolchiyCombat.generated.h"

UINTERFACE(MinimalAPI, BlueprintType)
class UVolchiyCombatTarget : public UInterface
{
	GENERATED_BODY()
};

/**
 * Цель, по которой можно ударить (герой, волк).
 *
 * Заменяет godot-обращения `enemy.call("take_damage", amount)` и чтение `enemy.get("dead")`.
 */
class VOLCHIYBRODUE_API IVolchiyCombatTarget
{
	GENERATED_BODY()

public:
	/** Нанести урон. Возвращает фактически снятые очки (0, если цель уже мертва). */
	UFUNCTION(BlueprintNativeEvent, BlueprintCallable, Category = "Volchiy")
	int32 TakeDamageFrom(int32 Amount);

	/** Мертва ли цель (godot: enemy.get("dead")). */
	UFUNCTION(BlueprintNativeEvent, BlueprintCallable, Category = "Volchiy")
	bool IsDead();

	/** Защита для формулы урона (godot: enemy.get("defense")). */
	UFUNCTION(BlueprintNativeEvent, BlueprintCallable, Category = "Volchiy")
	int32 GetDefense();
};
