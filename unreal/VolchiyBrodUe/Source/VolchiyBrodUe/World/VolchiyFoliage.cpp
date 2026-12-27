#include "VolchiyFoliage.h"

#include "Components/InstancedStaticMeshComponent.h"
#include "Components/SceneComponent.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInterface.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Dom/JsonObject.h"
#include "Game/VolchiyCoords.h"

AVolchiyFoliage::AVolchiyFoliage()
{
	PrimaryActorTick.bCanEverTick = false;

	USceneComponent* SceneRoot = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	SetRootComponent(SceneRoot);

	Grass = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("Grass"));
	Grass->SetupAttachment(SceneRoot);
	Grass->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	// Godot: instance.cast_shadow = SHADOW_CASTING_SETTING_OFF.
	Grass->SetCastShadow(false);
	Grass->SetMobility(EComponentMobility::Movable);

	Fern = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("Fern"));
	Fern->SetupAttachment(SceneRoot);
	Fern->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Fern->SetCastShadow(false);
	Fern->SetMobility(EComponentMobility::Movable);
}

FString AVolchiyFoliage::ResolvedJsonPath() const
{
	FString Path = WorldJsonPath;
	if (Path.IsEmpty())
	{
		// <repo>/unreal/Data/foliage.json относительно каталога проекта.
		Path = FPaths::ProjectDir() / TEXT("../Data/foliage.json");
	}
	FPaths::CollapseRelativeDirectories(Path);
	return FPaths::ConvertRelativePathToFull(Path);
}

UStaticMesh* AVolchiyFoliage::LoadMeshByKey(const FString& Key)
{
	// Interchange кладёт статический меш из <key>.glb в <key>/StaticMeshes/<key>.
	const FString Path = FString::Printf(TEXT("/Game/Models/%s/StaticMeshes/%s.%s"),
										*Key, *Key, *Key);
	return LoadObject<UStaticMesh>(nullptr, *Path);
}

void AVolchiyFoliage::ApplyFoliageMaterial()
{
	if (!FoliageMaterial)
	{
		return;
	}
	if (Grass)
	{
		Grass->SetMaterial(0, FoliageMaterial);
	}
	if (Fern)
	{
		Fern->SetMaterial(0, FoliageMaterial);
	}
}

bool AVolchiyFoliage::RebuildFromWorldJson()
{
	const FString Path = ResolvedJsonPath();
	FString Json;
	if (!FFileHelper::LoadFileToString(Json, *Path))
	{
		UE_LOG(LogTemp, Error, TEXT("[Volchiy] листва: не читается %s"), *Path);
		return false;
	}

	TSharedPtr<FJsonObject> Root;
	const TSharedRef<TJsonReader<>> Reader = TJsonReaderFactory<>::Create(Json);
	if (!FJsonSerializer::Deserialize(Reader, Root) || !Root.IsValid())
	{
		UE_LOG(LogTemp, Error, TEXT("[Volchiy] листва: bad JSON %s"), *Path);
		return false;
	}

	const TArray<TSharedPtr<FJsonValue>>* Props = nullptr;
	if (!Root->TryGetArrayField(TEXT("props"), Props))
	{
		UE_LOG(LogTemp, Error, TEXT("[Volchiy] листва: нет 'props' в %s"), *Path);
		return false;
	}

	if (!GrassMesh)
	{
		GrassMesh = LoadMeshByKey(TEXT("grass"));
	}
	if (!FernMesh)
	{
		FernMesh = LoadMeshByKey(TEXT("fern"));
	}
	Grass->SetStaticMesh(GrassMesh);
	Fern->SetStaticMesh(FernMesh);
	Grass->ClearInstances();
	Fern->ClearInstances();

	int32 GrassCount = 0;
	int32 FernCount = 0;
	int32 Skipped = 0;
	for (const TSharedPtr<FJsonValue>& Value : *Props)
	{
		const TSharedPtr<FJsonObject>* PropObj = nullptr;
		FString Kind;
		if (!Value.IsValid() || !Value->TryGetObject(PropObj) || PropObj == nullptr ||
			!(*PropObj)->TryGetStringField(TEXT("kind"), Kind))
		{
			++Skipped;
			continue;
		}

		UInstancedStaticMeshComponent* Target = nullptr;
		if (Kind == TEXT("grass"))
		{
			Target = Grass;
		}
		else if (Kind == TEXT("fern"))
		{
			Target = Fern;
		}
		else
		{
			// tree/detail — высокодетальные ели/валуны: их ставит сборщик уровня
			// как обычные пропы (у них нет ISM в Godot).
			continue;
		}

		const TArray<TSharedPtr<FJsonValue>>* Position = nullptr;
		if (!(*PropObj)->TryGetArrayField(TEXT("position"), Position) || Position->Num() < 3)
		{
			++Skipped;
			continue;
		}
		const float GX = static_cast<float>((*Position)[0]->AsNumber());
		const float GY = static_cast<float>((*Position)[1]->AsNumber());
		const float GZ = static_cast<float>((*Position)[2]->AsNumber());
		const float YawDeg = static_cast<float>((*PropObj)->GetNumberField(TEXT("yaw")));
		const float Scale = static_cast<float>((*PropObj)->GetNumberField(TEXT("scale")));

		const FVector Location = Volchiy::UeFromGodot(FVector2D(GX, GZ), GY);
		// Сборщик уровня ставит обычные пропы поворотом yaw = -godot yaw (градусы).
		const FTransform Transform(FRotator(0.0f, -YawDeg, 0.0f), Location, FVector(Scale));
		Target->AddInstance(Transform, /*bWorldSpace=*/false);

		if (Target == Grass)
		{
			++GrassCount;
		}
		else
		{
			++FernCount;
		}
	}

	ApplyFoliageMaterial();
	SetDetailVisible(bDetailVisible);

	UE_LOG(LogTemp, Log, TEXT("[Volchiy] листва: трава %d, папоротник %d, пропущено %d (%s)"),
		   GrassCount, FernCount, Skipped, *Path);
	return true;
}

void AVolchiyFoliage::SetDetailVisible(bool bVisible)
{
	bDetailVisible = bVisible;
	if (Grass)
	{
		Grass->SetVisibility(bVisible, true);
	}
	if (Fern)
	{
		Fern->SetVisibility(bVisible, true);
	}
}

int32 AVolchiyFoliage::GetGrassCount() const
{
	return Grass ? Grass->GetInstanceCount() : 0;
}

int32 AVolchiyFoliage::GetFernCount() const
{
	return Fern ? Fern->GetInstanceCount() : 0;
}
