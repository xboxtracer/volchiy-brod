#include "Game/VolchiyBalance.h"

#include "Dom/JsonObject.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

FString FVolchiyBalance::ResolvedJsonPath()
{
	const FString Override = FPlatformMisc::GetEnvironmentVariable(TEXT("VB_BALANCE_JSON"));
	if (!Override.IsEmpty())
	{
		return Override;
	}
	FString Path = FPaths::ProjectDir() / TEXT("../Data/balance.json");
	FPaths::CollapseRelativeDirectories(Path);
	return FPaths::ConvertRelativePathToFull(Path);
}

bool FVolchiyBalance::LoadFromJson(const FString& Path)
{
	FString Json;
	if (!FFileHelper::LoadFileToString(Json, *Path))
	{
		UE_LOG(LogTemp, Warning, TEXT("[Volchiy] balance.json не читается: %s"), *Path);
		return false;
	}
	TSharedPtr<FJsonObject> Root;
	if (!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Json), Root) || !Root.IsValid())
	{
		UE_LOG(LogTemp, Warning, TEXT("[Volchiy] balance.json битый: %s"), *Path);
		return false;
	}

	const TSharedPtr<FJsonObject>* Stats = nullptr;
	if (Root->TryGetObjectField(TEXT("stats"), Stats))
	{
		const TSharedPtr<FJsonObject>* Warrior = nullptr;
		if ((*Stats)->TryGetObjectField(TEXT("warrior"), Warrior))
		{
			(*Warrior)->TryGetNumberField(TEXT("max_hp"), WarriorMaxHp);
			(*Warrior)->TryGetNumberField(TEXT("attack"), WarriorAttack);
			(*Warrior)->TryGetNumberField(TEXT("defense"), WarriorDefense);
		}
		const TSharedPtr<FJsonObject>* Wolf = nullptr;
		if ((*Stats)->TryGetObjectField(TEXT("wolf"), Wolf))
		{
			(*Wolf)->TryGetNumberField(TEXT("max_hp"), WolfMaxHp);
			(*Wolf)->TryGetNumberField(TEXT("attack"), WolfAttack);
			(*Wolf)->TryGetNumberField(TEXT("defense"), WolfDefense);
		}
		(*Stats)->TryGetNumberField(TEXT("min_damage"), MinDamage);
	}

	const TSharedPtr<FJsonObject>* Attack = nullptr;
	if (Root->TryGetObjectField(TEXT("warrior_attack"), Attack))
	{
		(*Attack)->TryGetNumberField(TEXT("windup_s"), AttackWindup);
		(*Attack)->TryGetNumberField(TEXT("swing_s"), AttackSwing);
		(*Attack)->TryGetNumberField(TEXT("recover_s"), AttackRecover);
		(*Attack)->TryGetNumberField(TEXT("return_s"), AttackReturn);
		(*Attack)->TryGetNumberField(TEXT("total_s"), AttackTotal);
		(*Attack)->TryGetNumberField(TEXT("active_s"), AttackActive);
		(*Attack)->TryGetNumberField(TEXT("cooldown_s"), AttackCooldown);
		(*Attack)->TryGetNumberField(TEXT("range_m"), AttackRange);
		(*Attack)->TryGetNumberField(TEXT("half_arc_deg"), AttackHalfArcDeg);
		(*Attack)->TryGetNumberField(TEXT("aim_assist_range_m"), AttackAimAssistRange);
		(*Attack)->TryGetNumberField(TEXT("aim_assist_angle_deg"), AttackAimAssistAngleDeg);
		(*Attack)->TryGetNumberField(TEXT("vertical_tolerance_m"), AttackVerticalTolerance);
		(*Attack)->TryGetNumberField(TEXT("move_factor"), AttackMoveFactor);
	}

	const TSharedPtr<FJsonObject>* Movement = nullptr;
	if (Root->TryGetObjectField(TEXT("movement"), Movement))
	{
		(*Movement)->TryGetNumberField(TEXT("warrior_walk_speed"), WarriorWalkSpeed);
		(*Movement)->TryGetNumberField(TEXT("warrior_sprint_speed"), WarriorSprintSpeed);
		(*Movement)->TryGetNumberField(TEXT("wolf_speed"), WolfSpeed);
	}

	const TSharedPtr<FJsonObject>* WolfAi = nullptr;
	if (Root->TryGetObjectField(TEXT("wolf_ai"), WolfAi))
	{
		(*WolfAi)->TryGetNumberField(TEXT("aggro_range_m"), WolfAggroRange);
		(*WolfAi)->TryGetNumberField(TEXT("attack_range_m"), WolfAttackRange);
		(*WolfAi)->TryGetNumberField(TEXT("attack_reach_m"), WolfAttackReach);
		(*WolfAi)->TryGetNumberField(TEXT("windup_s"), WolfWindup);
		(*WolfAi)->TryGetNumberField(TEXT("recover_s"), WolfRecover);
		(*WolfAi)->TryGetNumberField(TEXT("cooldown_s"), WolfCooldown);
		(*WolfAi)->TryGetNumberField(TEXT("vertical_tolerance_m"), WolfVerticalTolerance);
		(*WolfAi)->TryGetNumberField(TEXT("stop_distance_m"), WolfStopDistance);
	}
	return true;
}

const FVolchiyBalance& FVolchiyBalance::Get()
{
	static FVolchiyBalance Cached;
	static bool bLoaded = false;
	if (!bLoaded)
	{
		bLoaded = true;
		Cached.LoadFromJson(ResolvedJsonPath());
	}
	return Cached;
}

int32 FVolchiyBalance::Damage(int32 Attack, int32 Defense)
{
	if (Attack <= 0)
	{
		return 0;
	}
	const float Scaled = static_cast<float>(Attack) * 100.0f /
						 (100.0f + static_cast<float>(FMath::Max(Defense, 0)));
	return FMath::Max(Get().MinDamage, FMath::RoundToInt(Scaled));
}

int32 FVolchiyBalance::HitsToKill(int32 HitPoints)
{
	if (HitPoints <= 0)
	{
		return 0;
	}
	const int32 PerHit = Damage(Get().WarriorAttack, 0);
	if (PerHit <= 0)
	{
		return 0;
	}
	return FMath::DivideAndRoundUp(HitPoints, PerHit);
}
