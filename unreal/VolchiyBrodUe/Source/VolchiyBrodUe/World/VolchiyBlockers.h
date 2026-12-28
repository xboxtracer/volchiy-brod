#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"

#include "VolchiyBlockers.generated.h"

class USceneComponent;
class UCapsuleComponent;
class UBoxComponent;

/**
 * Реальные коллайдеры мира для этапа «физика».
 *
 * Godot-эталон считал столкновения в данных: `world_chunk.gd:resolve_position`
 * выталкивал актёров из кругов препятствий и обрезал границей `walk_limit`.
 * В UE это заменено настоящей физикой: каждый круг препятствия из world.json
 * становится невидимой капсулой (BlockAll) того же радиуса, а граница участка —
 * четырьмя невидимыми стенками. Движок сам останавливает и скользит актёров
 * (CharacterMovement), поэтому радиусы совпадают с эталоном, а расчёт в данных
 * больше не нужен.
 *
 * Актёр собирается редактором (`unreal/tools/ue_build_level.py`) и сохраняется
 * в карте. Сами коллайдеры не видны ни в игре, ни на снимках.
 */
UCLASS()
class VOLCHIYBRODUE_API AVolchiyBlockers : public AActor
{
	GENERATED_BODY()

public:
	AVolchiyBlockers();

	/** Путь к world.json. Пусто — берётся <Project>/../Data/world.json. */
	UPROPERTY(EditAnywhere, Category = "Volchiy")
	FString WorldJsonPath;

	/** Высота стенки границы (полуразмер по Z), см. */
	UPROPERTY(EditAnywhere, Category = "Volchiy")
	float BoundaryHalfHeight = 2000.0f;

	/** Центр стенки границы по Z, см (0 — уровень моря). */
	UPROPERTY(EditAnywhere, Category = "Volchiy")
	float BoundaryCenterZ = 1500.0f;

	/** Собрать капсулы препятствий и стенки границы из world.json. */
	UFUNCTION(BlueprintCallable, CallInEditor, Category = "Volchiy")
	bool RebuildFromWorldJson();

	/** Сколько капсул препятствий создано. */
	UFUNCTION(BlueprintCallable, Category = "Volchiy")
	int32 GetBlockerCount() const { return Blockers.Num(); }

	/** Сколько стенок границы создано (обычно 4). */
	UFUNCTION(BlueprintCallable, Category = "Volchiy")
	int32 GetWallCount() const { return Walls.Num(); }

	/** Граница участка в метрах (godot walk_limit). */
	UFUNCTION(BlueprintCallable, Category = "Volchiy")
	float GetWalkLimit() const { return WalkLimitM; }

	FString ResolvedJsonPath() const;

private:
	UPROPERTY(VisibleAnywhere, Category = "Volchiy")
	TObjectPtr<USceneComponent> SceneRoot;

	// Сохраняются вместе с актёром — иначе после загрузки карты коллайдеров нет.
	UPROPERTY(VisibleAnywhere, Category = "Volchiy")
	TArray<TObjectPtr<UCapsuleComponent>> Blockers;

	UPROPERTY(VisibleAnywhere, Category = "Volchiy")
	TArray<TObjectPtr<UBoxComponent>> Walls;

	UPROPERTY(VisibleAnywhere, Category = "Volchiy")
	float WalkLimitM = 29.2f;

	void ClearGenerated();
};
