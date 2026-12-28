#include "World/VolchiyBlockers.h"

#include "Components/BoxComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SceneComponent.h"
#include "Dom/JsonObject.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

namespace
{
constexpr float MetersToCm = 100.0f;

/** godot (x, z) в метрах -> UE-локация в сантиметрах (X = -godot z, Y = godot x). */
FVector GodotXZToUe(const FVector2D& GodotXZ, float ZCm)
{
	return FVector(-GodotXZ.Y * MetersToCm, GodotXZ.X * MetersToCm, ZCm);
}
} // namespace

AVolchiyBlockers::AVolchiyBlockers()
{
	PrimaryActorTick.bCanEverTick = false;

	SceneRoot = CreateDefaultSubobject<USceneComponent>(TEXT("SceneRoot"));
	SetRootComponent(SceneRoot);
}

FString AVolchiyBlockers::ResolvedJsonPath() const
{
	FString Path = WorldJsonPath;
	if (Path.IsEmpty())
	{
		// <repo>/unreal/Data/world.json относительно каталога проекта.
		Path = FPaths::ProjectDir() / TEXT("../Data/world.json");
	}
	FPaths::CollapseRelativeDirectories(Path);
	return FPaths::ConvertRelativePathToFull(Path);
}

void AVolchiyBlockers::ClearGenerated()
{
	for (UCapsuleComponent* Blocker : Blockers)
	{
		if (Blocker)
		{
			Blocker->DestroyComponent();
		}
	}
	Blockers.Reset();
	for (UBoxComponent* Wall : Walls)
	{
		if (Wall)
		{
			Wall->DestroyComponent();
		}
	}
	Walls.Reset();
}

bool AVolchiyBlockers::RebuildFromWorldJson()
{
	const FString Path = ResolvedJsonPath();
	FString Json;
	if (!FFileHelper::LoadFileToString(Json, *Path))
	{
		UE_LOG(LogTemp, Error, TEXT("[Volchiy] блокеры: не читается %s"), *Path);
		return false;
	}

	TSharedPtr<FJsonObject> Root;
	if (!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Json), Root) || !Root.IsValid())
	{
		UE_LOG(LogTemp, Error, TEXT("[Volchiy] блокеры: битый JSON %s"), *Path);
		return false;
	}

	ClearGenerated();

	// --- круги препятствий -> невидимые капсулы ---
	const TArray<TSharedPtr<FJsonValue>>* ObstacleValues = nullptr;
	const TArray<TSharedPtr<FJsonValue>>* RadiusValues = nullptr;
	if (Root->TryGetArrayField(TEXT("obstacles"), ObstacleValues) &&
		Root->TryGetArrayField(TEXT("obstacle_radii"), RadiusValues) &&
		ObstacleValues->Num() == RadiusValues->Num())
	{
		Blockers.Reserve(ObstacleValues->Num());
		for (int32 Index = 0; Index < ObstacleValues->Num(); ++Index)
		{
			const TArray<TSharedPtr<FJsonValue>>& XZ = (*ObstacleValues)[Index]->AsArray();
			if (XZ.Num() < 2)
			{
				continue;
			}
			const float GodotX = static_cast<float>(XZ[0]->AsNumber());
			const float GodotZ = static_cast<float>(XZ[1]->AsNumber());
			const float RadiusCm = static_cast<float>((*RadiusValues)[Index]->AsNumber()) * MetersToCm;
			if (RadiusCm <= 0.0f)
			{
				continue;
			}

			UCapsuleComponent* Blocker = NewObject<UCapsuleComponent>(
				this, *FString::Printf(TEXT("Blocker_%d"), Index));
			Blocker->SetupAttachment(SceneRoot);
			// Полувысота 3000 см: цилиндрическая часть перекрывает весь рельеф,
			// центр на 1000 см — капсула тянется от нижних до верхних высот.
			Blocker->InitCapsuleSize(RadiusCm, 3000.0f);
			Blocker->SetCollisionProfileName(TEXT("BlockAll"));
			Blocker->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
			Blocker->SetGenerateOverlapEvents(false);
			Blocker->SetHiddenInGame(true);
			Blocker->SetVisibility(false);
			Blocker->SetCanEverAffectNavigation(false);
			Blocker->SetCastShadow(false);
			Blocker->RegisterComponent();
			AddInstanceComponent(Blocker);
			Blocker->SetRelativeLocation(GodotXZToUe(FVector2D(GodotX, GodotZ), 1000.0f));
			Blockers.Add(Blocker);
		}
	}
	else
	{
		UE_LOG(LogTemp, Warning,
			   TEXT("[Volchiy] блокеры: obstacles/obstacle_radii отсутствуют в %s"), *Path);
	}

	// --- граница участка -> четыре невидимые стенки ---
	WalkLimitM = static_cast<float>(Root->GetNumberField(TEXT("walk_limit")));
	const float LimitCm = WalkLimitM * MetersToCm;
	const float ThicknessCm = 100.0f;
	const float InnerCm = LimitCm + ThicknessCm * 0.5f;
	const float HalfSpanCm = LimitCm + ThicknessCm;
	const float ResultZ = BoundaryCenterZ;

	struct FWallSpec
	{
		const TCHAR* Name;
		FVector Location;
		FVector Extent;
	};
	const FWallSpec Specs[4] = {
		{TEXT("Boundary_PlusY"), FVector(0.0f, InnerCm, ResultZ),
		 FVector(HalfSpanCm, ThicknessCm * 0.5f, BoundaryHalfHeight)},
		{TEXT("Boundary_MinusY"), FVector(0.0f, -InnerCm, ResultZ),
		 FVector(HalfSpanCm, ThicknessCm * 0.5f, BoundaryHalfHeight)},
		{TEXT("Boundary_PlusX"), FVector(InnerCm, 0.0f, ResultZ),
		 FVector(ThicknessCm * 0.5f, HalfSpanCm, BoundaryHalfHeight)},
		{TEXT("Boundary_MinusX"), FVector(-InnerCm, 0.0f, ResultZ),
		 FVector(ThicknessCm * 0.5f, HalfSpanCm, BoundaryHalfHeight)},
	};
	Walls.Reserve(4);
	for (const FWallSpec& Spec : Specs)
	{
		UBoxComponent* Wall = NewObject<UBoxComponent>(this, Spec.Name);
		Wall->SetupAttachment(SceneRoot);
		Wall->SetBoxExtent(Spec.Extent);
		Wall->SetCollisionProfileName(TEXT("BlockAll"));
		Wall->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
		Wall->SetGenerateOverlapEvents(false);
		Wall->SetHiddenInGame(true);
		Wall->SetVisibility(false);
		Wall->SetCanEverAffectNavigation(false);
		Wall->SetCastShadow(false);
		Wall->RegisterComponent();
		AddInstanceComponent(Wall);
		Wall->SetRelativeLocation(Spec.Location);
		Walls.Add(Wall);
	}

	UE_LOG(LogTemp, Display,
		   TEXT("[Volchiy] блокеры собраны: %d капсул препятствий, %d стенок, walk_limit=%.1f из %s"),
		   Blockers.Num(), Walls.Num(), WalkLimitM, *Path);
	return true;
}
