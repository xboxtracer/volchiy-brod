#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"

#include "VolchiyTerrain.generated.h"

class UProceduralMeshComponent;
class UMaterialInterface;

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

	/** Пересобрать рельеф из world.json. Возвращает false и пишет причину в лог. */
	UFUNCTION(BlueprintCallable, CallInEditor, Category = "Volchiy")
	bool RebuildFromWorldJson();

	FString ResolvedJsonPath() const;

private:
	UPROPERTY(VisibleAnywhere, Category = "Volchiy")
	TObjectPtr<UProceduralMeshComponent> Terrain;

	// Сетка высот для HeightAt() и запросов игрока.
	int32 Row = 0;
	float X0 = 0.0f;
	float Y0 = 0.0f;
	float Step = 1.0f;
	TArray<float> Heights;
};
