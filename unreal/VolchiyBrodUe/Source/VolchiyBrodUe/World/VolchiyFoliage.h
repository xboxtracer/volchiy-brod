#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"

#include "VolchiyFoliage.generated.h"

class UInstancedStaticMeshComponent;
class UStaticMesh;
class UMaterialInterface;

/**
 * Трава и папоротник профиля «high» (порт godot world_chunk.gd:_build_high_foliage).
 *
 * В Godot это два `MultiMeshInstance3D` (620 травинок и 140 папоротников), которые
 * появляются только при качестве «high» и пересобираются вместе с чанком. Здесь то же
 * самое через Instanced Static Mesh: два компонента, трансформы берутся из
 * `unreal/Data/foliage.json` (его пишет `world_gen.py --foliage-out`, те же RNG-вызовы,
 * что в Godot). Слоистость/двусторонность материала — из `assets/high/foliage.gdshader`.
 *
 * Сами инстансы пекутся в карту на этапе сборки уровня (`ue_build_level.py`),
 * поэтому в игре ничего не пересчитывается. `SetDetailVisible` дёргает GameMode при
 * смене качества: в Godot «high» отличается от прочих именно наличием этой листвы.
 */
UCLASS()
class VOLCHIYBRODUE_API AVolchiyFoliage : public AActor
{
	GENERATED_BODY()

public:
	AVolchiyFoliage();

	/** Путь к foliage.json. Пусто — <Project>/../Data/foliage.json. */
	UPROPERTY(EditAnywhere, Category = "Volchiy")
	FString WorldJsonPath;

	/** Меш травинки (обычно /Game/Models/grass/StaticMeshes/grass). */
	UPROPERTY(EditAnywhere, Category = "Volchiy")
	TObjectPtr<UStaticMesh> GrassMesh;

	/** Меш папоротника (обычно /Game/Models/fern/StaticMeshes/fern). */
	UPROPERTY(EditAnywhere, Category = "Volchiy")
	TObjectPtr<UStaticMesh> FernMesh;

	/** Двусторонний материал листвы (M_Foliage). Без него — материал меша. */
	UPROPERTY(EditAnywhere, Category = "Volchiy")
	TObjectPtr<UMaterialInterface> FoliageMaterial;

	/** Пересобрать инстансы из foliage.json. */
	UFUNCTION(BlueprintCallable, CallInEditor, Category = "Volchiy")
	bool RebuildFromWorldJson();

	/** Показать/скрыть листву (в Godot — только при качестве «high»). */
	UFUNCTION(BlueprintCallable, Category = "Volchiy")
	void SetDetailVisible(bool bVisible);

	/** Видна ли листва сейчас. */
	UFUNCTION(BlueprintPure, Category = "Volchiy")
	bool IsDetailVisible() const { return bDetailVisible; }

	/** Применить FoliageMaterial к обоим компонентам (иначе материал исходного меша). */
	UFUNCTION(BlueprintCallable, CallInEditor, Category = "Volchiy")
	void ApplyFoliageMaterial();

	/** Сколько инстансов травы. */
	UFUNCTION(BlueprintPure, Category = "Volchiy")
	int32 GetGrassCount() const;

	/** Сколько инстансов папоротника. */
	UFUNCTION(BlueprintPure, Category = "Volchiy")
	int32 GetFernCount() const;

	FString ResolvedJsonPath() const;

private:
	/** Возвращает сохранённый в меше/каталоге меш по ключу («grass»/«fern»). */
	static UStaticMesh* LoadMeshByKey(const FString& Key);

	UPROPERTY(VisibleAnywhere, Category = "Volchiy")
	TObjectPtr<UInstancedStaticMeshComponent> Grass;

	UPROPERTY(VisibleAnywhere, Category = "Volchiy")
	TObjectPtr<UInstancedStaticMeshComponent> Fern;

	UPROPERTY(VisibleAnywhere, Category = "Volchiy")
	bool bDetailVisible = true;
};
