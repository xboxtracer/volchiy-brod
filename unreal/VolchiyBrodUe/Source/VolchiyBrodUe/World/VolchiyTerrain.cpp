#include "VolchiyTerrain.h"

#include "ProceduralMeshComponent.h"
#include "Materials/MaterialInterface.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Dom/JsonObject.h"

AVolchiyTerrain::AVolchiyTerrain()
{
	PrimaryActorTick.bCanEverTick = false;

	Terrain = CreateDefaultSubobject<UProceduralMeshComponent>(TEXT("Terrain"));
	Terrain->bUseAsyncCooking = false;
	Terrain->SetCollisionProfileName(TEXT("BlockAll"));
	// Godot: terrain_material.cast_shadow = false.
	Terrain->SetCastShadow(false);
	SetRootComponent(Terrain);
}

FString AVolchiyTerrain::ResolvedJsonPath() const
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

float AVolchiyTerrain::HeightAt(float X, float Y) const
{
	if (Row <= 1 || Heights.Num() < Row * Row)
	{
		return 0.0f;
	}
	// Вход в UE-сантиметрах: X = -godot z, Y = godot x; сетка хранится в метрах.
	const float GodotX = Y / 100.0f;
	const float GodotZ = -X / 100.0f;
	const float FX = (GodotX - X0) / Step;
	const float FY = (GodotZ - Y0) / Step;
	const int32 IX = FMath::Clamp(FMath::FloorToInt(FX), 0, Row - 2);
	const int32 IY = FMath::Clamp(FMath::FloorToInt(FY), 0, Row - 2);
	const float TX = FMath::Clamp(FX - IX, 0.0f, 1.0f);
	const float TY = FMath::Clamp(FY - IY, 0.0f, 1.0f);

	const auto H = [this](int32 IX, int32 IY) { return Heights[IY * Row + IX]; };
	const float Top = FMath::Lerp(H(IX, IY), H(IX + 1, IY), TX);
	const float Bottom = FMath::Lerp(H(IX, IY + 1), H(IX + 1, IY + 1), TX);
	return FMath::Lerp(Top, Bottom, TY) * 100.0f;
}

bool AVolchiyTerrain::RebuildFromWorldJson()
{
	const FString Path = ResolvedJsonPath();
	FString Json;
	if (!FFileHelper::LoadFileToString(Json, *Path))
	{
		UE_LOG(LogTemp, Error, TEXT("[Volchiy] не читается %s"), *Path);
		return false;
	}

	TSharedPtr<FJsonObject> Root;
	const TSharedRef<TJsonReader<>> Reader = TJsonReaderFactory<>::Create(Json);
	if (!FJsonSerializer::Deserialize(Reader, Root) || !Root.IsValid())
	{
		UE_LOG(LogTemp, Error, TEXT("[Volchiy] bad JSON: %s"), *Path);
		return false;
	}

	const TSharedPtr<FJsonObject>* TerrainObj = nullptr;
	if (!Root->TryGetObjectField(TEXT("terrain"), TerrainObj))
	{
		UE_LOG(LogTemp, Error, TEXT("[Volchiy] no 'terrain' in %s"), *Path);
		return false;
	}

	const int32 NewRow = static_cast<int32>((*TerrainObj)->GetNumberField(TEXT("row")));
	const float NewStep = static_cast<float>((*TerrainObj)->GetNumberField(TEXT("step")));
	const float NewX0 = static_cast<float>((*TerrainObj)->GetNumberField(TEXT("x0")));
	const float NewZ0 = static_cast<float>((*TerrainObj)->GetNumberField(TEXT("z0")));

	const TArray<TSharedPtr<FJsonValue>>* HeightValues = nullptr;
	if (!(*TerrainObj)->TryGetArrayField(TEXT("heights"), HeightValues) ||
		NewRow < 2 || HeightValues->Num() != NewRow * NewRow)
	{
		UE_LOG(LogTemp, Error, TEXT("[Volchiy] 'heights' не совпадает с row=%d"), NewRow);
		return false;
	}

	Heights.SetNumUninitialized(NewRow * NewRow);
	for (int32 Index = 0; Index < HeightValues->Num(); ++Index)
	{
		Heights[Index] = static_cast<float>((*HeightValues)[Index]->AsNumber());
	}

	const TArray<TSharedPtr<FJsonValue>>* ColorValues = nullptr;
	const bool bHasColors =
		(*TerrainObj)->TryGetArrayField(TEXT("colors"), ColorValues) &&
		ColorValues->Num() == NewRow * NewRow;

	TArray<FVector> Vertices;
	TArray<int32> Triangles;
	TArray<FVector> Normals;
	TArray<FVector2D> UVs;
	TArray<FLinearColor> Colors;
	Vertices.SetNum(NewRow * NewRow);
	Normals.SetNum(NewRow * NewRow);
	UVs.SetNum(NewRow * NewRow);
	Colors.SetNum(NewRow * NewRow);

	// Godot: x — вправо, y — вверх, z — назад (метры).
	// UE: X = -godot z, Y = godot x, Z = godot y; сантиметры.
	constexpr float CmPerMeter = 100.0f;
	const auto NodeAt = [&](int32 IX, int32 IY) { return IY * NewRow + IX; };
	for (int32 IY = 0; IY < NewRow; ++IY)
	{
		for (int32 IX = 0; IX < NewRow; ++IX)
		{
			const int32 Index = NodeAt(IX, IY);
			const float GX = NewX0 + IX * NewStep; // godot x, м
			const float GZ = NewZ0 + IY * NewStep; // godot z, м
			const float H = Heights[Index];        // godot y, м
			Vertices[Index] = FVector(-GZ, GX, H) * CmPerMeter;

			// Нормаль из конечных разностей по сетке (наклон безразмерен).
			const int32 Left = NodeAt(FMath::Max(IX - 1, 0), IY);
			const int32 Right = NodeAt(FMath::Min(IX + 1, NewRow - 1), IY);
			const int32 Back = NodeAt(IX, FMath::Max(IY - 1, 0));
			const int32 Front = NodeAt(IX, FMath::Min(IY + 1, NewRow - 1));
			const float DHdX = (Heights[Right] - Heights[Left]) / (2.0f * NewStep); // d/d(godot x)
			const float DHdZ = (Heights[Front] - Heights[Back]) / (2.0f * NewStep); // d/d(godot z)
			Normals[Index] = FVector(DHdZ, -DHdX, 1.0f).GetSafeNormal();

			UVs[Index] = FVector2D(static_cast<float>(IX) / (NewRow - 1),
								   static_cast<float>(IY) / (NewRow - 1));

			if (bHasColors)
			{
				const TArray<TSharedPtr<FJsonValue>>& RGB = (*ColorValues)[Index]->AsArray();
				Colors[Index] = FLinearColor(
					static_cast<float>(RGB[0]->AsNumber()),
					static_cast<float>(RGB[1]->AsNumber()),
					static_cast<float>(RGB[2]->AsNumber()),
					1.0f);
			}
			else
			{
				Colors[Index] = FLinearColor(0.25f, 0.29f, 0.25f, 1.0f);
			}
		}
	}

	Triangles.Reserve((NewRow - 1) * (NewRow - 1) * 6);
	for (int32 IY = 0; IY < NewRow - 1; ++IY)
	{
		for (int32 IX = 0; IX < NewRow - 1; ++IX)
		{
			const int32 A = NodeAt(IX, IY);
			const int32 B = NodeAt(IX + 1, IY);
			const int32 C = NodeAt(IX, IY + 1);
			const int32 D = NodeAt(IX + 1, IY + 1);
			Triangles.Add(A); Triangles.Add(C); Triangles.Add(B);
			Triangles.Add(B); Triangles.Add(C); Triangles.Add(D);
		}
	}

	Terrain->ClearAllMeshSections();
	Terrain->CreateMeshSection_LinearColor(
		0, Vertices, Triangles, Normals, UVs, Colors, TArray<FProcMeshTangent>(), true);
	if (TerrainMaterial)
	{
		Terrain->SetMaterial(0, TerrainMaterial);
	}

	Row = NewRow;
	X0 = NewX0;
	Y0 = NewZ0;
	Step = NewStep;
	VertexCount = Vertices.Num();

	UE_LOG(LogTemp, Display, TEXT("[Volchiy] рельеф собран: %d вершин, %d треугольников из %s"),
		   VertexCount, Triangles.Num() / 3, *Path);
	return true;
}
