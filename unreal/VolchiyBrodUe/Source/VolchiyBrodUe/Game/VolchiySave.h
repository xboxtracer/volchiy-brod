#pragma once

#include "CoreMinimal.h"

/**
 * Сохранение v1 «Волчьего брода» — тот же JSON-формат и правила, что у Godot
 * (`godot/scripts/save_system.gd`, docs/ue-migration-plan.md §3). Меняется только
 * код чтения/записи (UE вместо Godot). Файл — только простые типы.
 */
struct FVolchiySaveData
{
	int32 Version = 1;
	int32 Seed = 0;
	FString SavedAt; // ISO-8601 UTC, длина 10..40
	double SavedAtUnix = 0.0;
	int32 Kills = 0;

	float PlayerX = 0.0f;
	float PlayerZ = 12.0f;
	int32 PlayerHp = 100;

	FString WolfState = TEXT("alive"); // alive | dead
	float WolfX = 0.0f;
	float WolfZ = 0.0f;
	int32 WolfHp = 60;

	float CameraYaw = 0.0f; // радианы, нормализуется в (−π, π]
};

/** Статус результата чтения/проверки. */
enum class EVolchiySaveStatus : uint8
{
	Ok,
	Missing,
	Invalid,
	NewerVersion,
	MigrationRequired,
};

struct FVolchiySaveResult
{
	EVolchiySaveStatus Status = EVolchiySaveStatus::Missing;
	FVolchiySaveData Data;
	TArray<FString> Errors;
	bool bUsedBackup = false;
	FString Source = TEXT("none"); // primary | backup | none
	FString Path;                  // абсолютный путь файла, из которого читали
	FString Message;

	bool IsOk() const { return Status == EVolchiySaveStatus::Ok; }
};

struct FVolchiySaveWrite
{
	bool bOk = false;
	FString Message;
	TArray<FString> Errors;
};

namespace VolchiySave
{
	constexpr int32 Version = 1;
	constexpr int32 MaxSeed = 2147483647;
	constexpr int32 MaxKills = 1000000;
	constexpr int32 SavedAtMinLength = 10;
	constexpr int32 SavedAtMaxLength = 40;
	constexpr double MaxSavedAtUnix = 4102444800.0;
	constexpr float PositionLimit = 32.0f; // = HALF_EXTENT участка
	constexpr float CameraYawLimit = 6.283185307179586f; // TAU
	constexpr int32 WarriorMaxHp = 100;
	constexpr int32 WolfMaxHp = 60;

	/** Каталог слотов UE: <ProjectSaved>/SaveGames. */
	FString SaveDir();
	/** Абсолютный путь файла слота по имени (например, "slot_1.json"). */
	FString SlotPath(const FString& Name);

	/** Время в секундах Unix (UTC) → ISO-8601 вида 2026-12-27T10:00:00Z. */
	FString MakeIso8601Utc(double UnixSeconds);

	/** Разобрать и строго проверить JSON. Возвращает статус (Ok/Invalid/NewerVersion/…). */
	EVolchiySaveStatus ValidateJson(const FString& Text, FVolchiySaveData& OutData,
									TArray<FString>& OutErrors);

	/** Сериализовать в JSON (отступ 2 пробела, завершающий перевод строки). */
	FString ToJson(const FVolchiySaveData& Data);

	/** Чтение: основной файл, при повреждении — <Path>.bak (кроме newer_version). */
	FVolchiySaveResult LoadFile(const FString& Path, bool bAllowBackup = true);

	/** Самый свежий из слотов по saved_at_unix; при newer_version — общий отказ. */
	FVolchiySaveResult LoadFreshest(const TArray<FString>& Paths);

	/** Атомарная запись: <Path>.tmp → контрольное чтение → <Path>.bak → <Path>. */
	FVolchiySaveWrite SaveAtomic(const FString& Path, const FVolchiySaveData& Data);
}
