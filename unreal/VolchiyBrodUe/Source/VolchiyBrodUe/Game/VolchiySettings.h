#pragma once

#include "CoreMinimal.h"

/** Настройки отображения из settings.cfg ([video] fullscreen / resolution). */
struct FVolchiyDisplay
{
	bool bFullscreen = false;
	int32 Width = 1280;
	int32 Height = 720;
};

/** Числовые параметры пресета качества (quality.gd:PRESETS). */
struct FVolchiyQualityPreset
{
	FString Id = TEXT("medium");
	FString Title = TEXT("Средняя");
	float RenderScale = 1.0f;
	int32 Msaa = 0; // 0 — выключено, 2 — 2×
	int32 ShadowAtlas = 2048;
	int32 ShadowSplits = 2;
	float ShadowMaxDistance = 58.0f; // метры (как в Godot)
	float ShadowSplit1 = 0.28f;
	float ShadowSplit2 = 0.30f;
	float ShadowSplit3 = 0.55f;
	float FogDensity = 0.011f;
	float CameraFar = 180.0f; // метры (как в Godot)
	// Уровень групп масштабируемости UE (sg.*): 0 Low, 1 Medium, 2 High, 3 Epic.
	// Заменяет прежние «Низкая/Средняя/Высокая» из quality.gd (см. этап 5).
	int32 ScalabilityLevel = 1;
};

/**
 * Порт `game_options.gd` + `display.gd` + `quality.gd` (часть настроек).
 * Единый файл `settings.cfg` в `Saved/`, отдельные секции `[game]` и `[video]`;
 * чужие ключи и секции не затираются (работа через GConfig).
 */
namespace VolchiySettings
{
	FString SettingsFile();

	// [game] autosave (по умолчанию true)
	bool LoadAutosave();
	void SaveAutosave(bool bOn);

	// [video] quality: low | medium | high (по умолчанию medium)
	FString LoadQuality();
	void SaveQuality(const FString& Id);

	// [video] fullscreen / resolution
	FVolchiyDisplay LoadDisplay();
	void SaveDisplay(bool bFullscreen, int32 Width, int32 Height);

	/** Список типовых разрешений 16:9 из display.gd. */
	const TArray<FIntPoint>& Resolutions();
	/** «1920 × 1080». */
	FString ResolutionLabel(const FIntPoint& Size);
	/** В пределах 320x180..7680x4320 (display.gd:is_allowed). */
	bool IsAllowedResolution(const FIntPoint& Size);

	/** Порядок пресетов качества (quality.gd:ORDER). */
	const TArray<FString>& QualityOrder();
	bool IsValidQuality(const FString& Id);
	/** Название пресета: «Низкая» / «Средняя» / «Высокая». */
	FString QualityTitle(const FString& Id);
	/** Пояснение пресета (quality.gd:PRESETS[*].note). */
	FString QualityNote(const FString& Id);

	/** Числовые параметры пресета (неизвестный id → medium). */
	FVolchiyQualityPreset GetPreset(const FString& Id);
}
