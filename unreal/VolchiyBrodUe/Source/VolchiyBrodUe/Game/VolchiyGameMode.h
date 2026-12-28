#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "Game/VolchiySave.h"

#include "VolchiyGameMode.generated.h"

class AVolchiyWolf;
class AVolchiyHero;
class AVolchiyTerrain;
class UVolchiyAudioDirector;

/**
 * Режим игры «Волчьего брода»: спавнит героя на PlayerStart и волка рядом,
 * связывает их как цели боя и ведёт «партию» (порт game.gd): сохранения v1,
 * пауза, новый поход, автосейв, счётчик побед, настройки.
 */
UCLASS()
class VOLCHIYBRODUE_API AVolchiyGameMode : public AGameModeBase
{
	GENERATED_BODY()

public:
	AVolchiyGameMode();

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void RestartPlayer(AController* NewPlayer) override;

	/** Спавн героя-персонажа: разрешаем перекрытие (позицию задаёт BeginPlay/PlaceAt). */
	virtual APawn* SpawnDefaultPawnAtTransform_Implementation(
		AController* NewPlayer, const FTransform& SpawnTransform) override;

	UFUNCTION(BlueprintPure, Category = "Volchiy")
	AVolchiyWolf* GetWolf() const { return Wolf; }

	/** Звуковой режиссёр (порт audio_director.gd). */
	UFUNCTION(BlueprintPure, Category = "Volchiy|Audio")
	UVolchiyAudioDirector* GetAudio() const { return Audio; }

	/** Герой (для HUD). */
	UFUNCTION(BlueprintPure, Category = "Volchiy")
	AVolchiyHero* GetHero() const;

	/** Ползунок шины 0..1 (кнопки/ползунки меню паузы). */
	UFUNCTION(BlueprintCallable, Category = "Volchiy|Audio")
	void SetBusVolume(FName BusName, float Value);

	/**
	 * Применить числовые параметры пресета качества к рендеру (порт quality.gd:
	 * render_scale/msaa/тени/туман/дальность камеры). Часть значений — задел под
	 * этап 5 (Lumen/Nanite): сейчас их видно в строке DebugQualityApplied.
	 */
	UFUNCTION(BlueprintCallable, Category = "Volchiy")
	void ApplyQuality();

	// --- состояние партии (порт game.gd) ---
	UPROPERTY(BlueprintReadOnly, Category = "Volchiy") int32 Kills = 0;
	UPROPERTY(BlueprintReadOnly, Category = "Volchiy") bool bPaused = false;
	UPROPERTY(BlueprintReadOnly, Category = "Volchiy") bool bVictory = false;
	UPROPERTY(BlueprintReadOnly, Category = "Volchiy") bool bGameOver = false;
	UPROPERTY(BlueprintReadOnly, Category = "Volchiy") bool bAutosaveEnabled = true;
	UPROPERTY(BlueprintReadOnly, Category = "Volchiy") bool bFpsVisible = false;
	UPROPERTY(BlueprintReadOnly, Category = "Volchiy") FString QualityId = TEXT("medium");
	UPROPERTY(BlueprintReadOnly, Category = "Volchiy") bool bFullscreen = false;
	UPROPERTY(BlueprintReadOnly, Category = "Volchiy") int32 ResolutionX = 1280;
	UPROPERTY(BlueprintReadOnly, Category = "Volchiy") int32 ResolutionY = 720;
	UPROPERTY(BlueprintReadOnly, Category = "Volchiy") FString StatusMessage;
	UPROPERTY(BlueprintReadOnly, Category = "Volchiy") FString BannerTitle;
	UPROPERTY(BlueprintReadOnly, Category = "Volchiy") FString BannerSubtitle;
	/** Предупреждение о том, что запечённый рельеф не пересобирается при смене seed. */
	UPROPERTY(BlueprintReadOnly, Category = "Volchiy") FString SeedWarning;

	// --- действия ---
	UFUNCTION(BlueprintCallable, Category = "Volchiy") bool QuickSave();
	UFUNCTION(BlueprintCallable, Category = "Volchiy") bool QuickLoad();
	UFUNCTION(BlueprintCallable, Category = "Volchiy") bool LoadFromPath(const FString& Path);
	UFUNCTION(BlueprintCallable, Category = "Volchiy") void NewCampaign(bool bAnnounce);
	UFUNCTION(BlueprintCallable, Category = "Volchiy") void TogglePause();
	UFUNCTION(BlueprintCallable, Category = "Volchiy") void SetPaused(bool bNewPaused, bool bWithSound);
	UFUNCTION(BlueprintCallable, Category = "Volchiy") void QuitGame();
	UFUNCTION(BlueprintCallable, Category = "Volchiy") void SetAutosaveEnabled(bool bOn);
	UFUNCTION(BlueprintCallable, Category = "Volchiy") void SetQuality(const FString& Id, bool bPersist);
	UFUNCTION(BlueprintCallable, Category = "Volchiy") void SetFullscreen(bool bOn, bool bPersist);
	UFUNCTION(BlueprintCallable, Category = "Volchiy") void SetResolution(int32 Width, int32 Height, bool bPersist);
	UFUNCTION(BlueprintCallable, Category = "Volchiy") void ToggleFps();

	/** Показать строку статуса (порт hud.show_status). */
	UFUNCTION(BlueprintCallable, Category = "Volchiy") void ShowStatus(const FString& Text, float Seconds);
	UFUNCTION(BlueprintCallable, Category = "Volchiy") void ShowBanner(const FString& Title, const FString& Subtitle);
	UFUNCTION(BlueprintCallable, Category = "Volchiy") void HideBanner();

	/** Слоты сохранений UE. */
	UFUNCTION(BlueprintPure, Category = "Volchiy") static FString Slot1Path();
	UFUNCTION(BlueprintPure, Category = "Volchiy") static FString AutosavePath();

	// --- тестовый доступ ---
	UFUNCTION(BlueprintCallable, Category = "Volchiy|Debug") FString DebugMeta() const;
	/** Оставшееся время показа статусной строки (HUD). */
	UFUNCTION(BlueprintPure, Category = "Volchiy")
	float GetStatusLeft() const { return StatusLeft; }

	UFUNCTION(BlueprintCallable, Category = "Volchiy|Debug") bool DebugQuickSave() { return QuickSave(); }
	UFUNCTION(BlueprintCallable, Category = "Volchiy|Debug") bool DebugQuickLoad() { return QuickLoad(); }
	UFUNCTION(BlueprintCallable, Category = "Volchiy|Debug") bool DebugSaveTo(const FString& Path);
	UFUNCTION(BlueprintCallable, Category = "Volchiy|Debug") FString DebugSnapshotJson();
	UFUNCTION(BlueprintCallable, Category = "Volchiy|Debug") float DebugSecondsSinceSave() const;
	/** Что применил последний ApplyQuality (для проверок). */
	UFUNCTION(BlueprintCallable, Category = "Volchiy|Debug") FString DebugQualityApplied() const { return AppliedQuality; }
	/** Диагностика последнего DebugSaveTo. */
	UFUNCTION(BlueprintCallable, Category = "Volchiy|Debug") FString DebugLastSaveNote() const { return LastSaveNote; }

private:
	UPROPERTY(Transient)
	TObjectPtr<AVolchiyWolf> Wolf;

	UPROPERTY(Transient)
	TObjectPtr<UVolchiyAudioDirector> Audio;

	AVolchiyHero* Hero() const;
	AVolchiyTerrain* Terrain() const;

	/** Строка последнего применения пресета качества. */
	FString AppliedQuality;

	/** Диагностика последней записи через DebugSaveTo. */
	FString LastSaveNote;

	void EnsureWolf();
	void WireCombat(APawn* HeroPawn);
	void BindEvents();

	FVolchiySaveData CaptureSnapshot();
	FString LoadErrorText(EVolchiySaveStatus Status) const;
	bool ApplyLoadResult(const FVolchiySaveResult& Result);
	void WriteAutosave();
	double NextTimestamp();
	void ApplyDisplay(bool bPersist);
	void CaptureMouse();
	void ShowMouse(bool bShow);

	// обработчики событий боя/партии (порт сигналов)
	UFUNCTION() void HandleHeroDied();
	UFUNCTION() void HandleHeroDamaged(int32 Amount, int32 RemainingHp);
	UFUNCTION() void HandleHeroAttackStarted();
	UFUNCTION() void HandleHeroAttackHit(AActor* Target, int32 Amount);
	UFUNCTION() void HandleWolfDied();
	UFUNCTION() void HandleWolfDamaged(int32 Amount, int32 RemainingHp);
	UFUNCTION() void HandleWolfAggro();
	UFUNCTION() void HandleWolfAttackStarted();

	/** Заглушка звука до этапа «звук»: пишет событие в лог. */
	void PlayCue(const TCHAR* Cue);

	double LastSavedAt = 0.0;
	float StatusLeft = 0.0f;
	double LastStatusAt = 0.0;
};
