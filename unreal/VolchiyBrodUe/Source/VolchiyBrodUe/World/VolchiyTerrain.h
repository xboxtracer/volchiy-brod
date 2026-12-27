#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"

#include "VolchiyTerrain.generated.h"

class UProceduralMeshComponent;
class UMaterialInterface;

/** Круг препятствия в координатах Godot (метры): X = x, Z = z, Radius. */
USTRUCT()
struct FVolchiyObstacle
{
	GENERATED_BODY()

	UPROPERTY() float X = 0.0f;
	UPROPERTY() float Z = 0.0f;
	UPROPERTY() float Radius = 0.0f;
};

/**
 * Рельеф участка 64x64 м для «Волчьего брода».
 *
 * Меш строится из данных генератора мира (unreal/Data/world.json), который
 * воспроизводит процедурный рельеф Godot-версии. Сам генератор живёт в
 * unreal/tools/world_gen.py; актор только запекает готовую сетку.
 */
UCLASS()
class VOLCHIYBRODUE_API AVolchiyTerrain : public AActor
{
	GENERATED_BODY()

public:
	AVolchiyTerrain();

	virtual void BeginPlay() override;

	/** Путь к world.json. Пусто — берётся <Project>/../Data/world.json. */
	UPROPERTY(EditAnywhere, Category = "Volchiy")
	FString WorldJsonPath;

	/** Материал рельефа (использует вершинные цвета). */
	UPROPERTY(EditAnywhere, Category = "Volchiy")
	TObjectPtr<UMaterialInterface> TerrainMaterial;

	/** Сколько вершин в последней построенной сетке. */
	UPROPERTY(VisibleAnywhere, Category = "Volchiy")
	int32 VertexCount = 0;

	/** Высота рельефа в точке (мировые координаты UE: X, Y — план, Z — высота). */
	UFUNCTION(BlueprintCallable, Category = "Volchiy")
	float HeightAt(float X, float Y) const;

	/** Высота рельефа по координатам Godot (метры: GodotX — x, GodotZ — z), метры. */
	UFUNCTION(BlueprintCallable, Category = "Volchiy")
	float HeightAtGodot(float GodotX, float GodotZ) const;

	/** Граница проходимого участка в метрах Godot (godot WALK_LIMIT). */
	UFUNCTION(BlueprintCallable, Category = "Volchiy")
	float GetWalkLimit() const { return WalkLimitM; }

	/**
	 * Выталкивает точку из кругов препятствий и обрезает границей участка —
	 * точный порт godot `world_chunk.gd:resolve_position`.
	 * Координаты Godot в метрах: X = x, Y = z.
	 */
	UFUNCTION(BlueprintCallable, Category = "Volchiy")
	FVector2D ResolvePositionGodot(FVector2D Point, float Radius) const;

	/**
	 * Свободна ли точка: внутри границы участка и вне всех кругов препятствий —
	 * порт godot `world_chunk.gd:is_free`.
	 */
	UFUNCTION(BlueprintCallable, Category = "Volchiy")
	bool IsFreeGodot(FVector2D Point, float Radius) const;

	/** Сколько препятствий загружено (ель/валуны/костёр). */
	UFUNCTION(BlueprintCallable, Category = "Volchiy")
	int32 GetObstacleCount() const { return Obstacles.Num(); }

	/** Точка старта героя в координатах Godot (метры): X = x, Y = z (godot::starts.player). */
	UPROPERTY(VisibleAnywhere, Category = "Volchiy")
	FVector2D PlayerStartGodot = FVector2D::ZeroVector;

	/** Точка старта волка в координатах Godot (метры). */
	UPROPERTY(VisibleAnywhere, Category = "Volchiy")
	FVector2D WolfStartGodot = FVector2D::ZeroVector;

	/** Задан ли в world.json старт героя. */
	UFUNCTION(BlueprintCallable, Category = "Volchiy")
	bool HasPlayerStart() const { return bHasPlayerStart; }

	/** Задан ли в world.json старт волка. */
	UFUNCTION(BlueprintCallable, Category = "Volchiy")
	bool HasWolfStart() const { return bHasWolfStart; }

	/** Сид генератора мира из world.json (в сохранениях v1 — поле seed). */
	UPROPERTY(VisibleAnywhere, Category = "Volchiy")
	int32 Seed = 1337;
	/** Пересобрать рельеф из world.json. Возвращает false и пишет причину в лог. */
	UFUNCTION(BlueprintCallable, CallInEditor, Category = "Volchiy")
	bool RebuildFromWorldJson();

	FString ResolvedJsonPath() const;

private:
	UPROPERTY(VisibleAnywhere, Category = "Volchiy")
	TObjectPtr<UProceduralMeshComponent> Terrain;

	// Всё, что читает геймплей (высоты, границы, препятствия), обязано быть
	// UPROPERTY: иначе данные не сохраняются в карте и после загрузки пусты.
	UPROPERTY(VisibleAnywhere, Category = "Volchiy")
	int32 Row = 0;
	UPROPERTY(VisibleAnywhere, Category = "Volchiy")
	float X0 = 0.0f;
	UPROPERTY(VisibleAnywhere, Category = "Volchiy")
	float Y0 = 0.0f;
	UPROPERTY(VisibleAnywhere, Category = "Volchiy")
	float Step = 1.0f;

	/** Сетка высот (метры Godot), Row x Row. */
	UPROPERTY(VisibleAnywhere, Category = "Volchiy")
	TArray<float> Heights;

	/** Граница проходимого участка в метрах Godot. */
	UPROPERTY(VisibleAnywhere, Category = "Volchiy")
	float WalkLimitM = 0.0f;

	/** Круги препятствий (метры Godot). */
	UPROPERTY(VisibleAnywhere, Category = "Volchiy")
	TArray<FVolchiyObstacle> Obstacles;

	// Сохраняется вместе с актёром (иначе после загрузки карты флаг теряется).
	UPROPERTY(VisibleAnywhere, Category = "Volchiy")
	bool bHasPlayerStart = false;
	UPROPERTY(VisibleAnywhere, Category = "Volchiy")
	bool bHasWolfStart = false;
};
