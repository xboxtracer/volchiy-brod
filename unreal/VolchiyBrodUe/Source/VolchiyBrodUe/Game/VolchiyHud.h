#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "Components/Widget.h"

#include "VolchiyHud.generated.h"

class UCanvasPanel;
class UBorder;
class UTextBlock;
class UProgressBar;
class UButton;
class USlider;
class UComboBoxString;
class UCheckBox;
class UHorizontalBox;
class AVolchiyGameMode;
class AVolchiyWolf;

/**
 * HUD и меню паузы (порт `hud.gd`).
 *
 * Интерфейс строится кодом (без ассетов-виджетов), как и в Godot: состояние —
 * полоски здоровья героя и волка, подсказка управления, статусная строка с
 * угасанием, баннеры победы/гибели и счётчик FPS; меню паузы — громкости пяти
 * шин, качество, полный экран, разрешение и автосохранение.
 *
 * Обновление идёт из `AVolchiyPlayerController::Tick` (метод Refresh), а не из
 * `NativeTick`: так HUD работает и на паузе, когда мир стоит.
 */
UCLASS()
class VOLCHIYBRODUE_API UVolchiyHudWidget : public UUserWidget
{
	GENERATED_BODY()

public:
	virtual TSharedRef<SWidget> RebuildWidget() override;

	/** Обновить состояние интерфейса из «партии». */
	void Refresh(AVolchiyGameMode* GameMode, float DeltaSeconds);

	/** Читает состояние и синхронизирует меню паузы (ползунки/списки/галочки). */
	void SyncPauseMenu();

	// --- тестовый доступ ---
	UFUNCTION(BlueprintCallable, Category = "Volchiy|Hud|Debug") FString DebugHudState() const;
	UFUNCTION(BlueprintCallable, Category = "Volchiy|Hud|Debug") bool DebugPauseVisible() const;
	UFUNCTION(BlueprintCallable, Category = "Volchiy|Hud|Debug") FString DebugStatusText() const;
	UFUNCTION(BlueprintCallable, Category = "Volchiy|Hud|Debug") FString DebugBannerTitle() const;
	UFUNCTION(BlueprintCallable, Category = "Volchiy|Hud|Debug") FString DebugWolfStateText() const;
	UFUNCTION(BlueprintCallable, Category = "Volchiy|Hud|Debug") bool DebugWolfRowVisible() const;
	UFUNCTION(BlueprintCallable, Category = "Volchiy|Hud|Debug") float DebugBusSlider(FName Bus) const;
	UFUNCTION(BlueprintCallable, Category = "Volchiy|Hud|Debug") void DebugPressResume();
	UFUNCTION(BlueprintCallable, Category = "Volchiy|Hud|Debug") void DebugSetBusSlider(FName Bus, float Value);

	static const TArray<FName>& BusOrder();

private:
	UPROPERTY(Transient) TWeakObjectPtr<AVolchiyGameMode> Game;

	UPROPERTY(Transient) TObjectPtr<UCanvasPanel> Canvas;
	UPROPERTY(Transient) TObjectPtr<UProgressBar> PlayerBar;
	UPROPERTY(Transient) TObjectPtr<UProgressBar> WolfBar;
	UPROPERTY(Transient) TObjectPtr<UTextBlock> PlayerValueLabel;
	UPROPERTY(Transient) TObjectPtr<UTextBlock> WolfValueLabel;
	UPROPERTY(Transient) TObjectPtr<UTextBlock> WolfStateLabel;
	UPROPERTY(Transient) TObjectPtr<UHorizontalBox> WolfRow;
	UPROPERTY(Transient) TObjectPtr<UTextBlock> StatusLabel;
	UPROPERTY(Transient) TObjectPtr<UTextBlock> FpsLabel;
	UPROPERTY(Transient) TObjectPtr<UTextBlock> BannerTitle;
	UPROPERTY(Transient) TObjectPtr<UTextBlock> BannerSubtitle;
	UPROPERTY(Transient) TObjectPtr<UWidget> BannerRoot;
	UPROPERTY(Transient) TObjectPtr<UWidget> PauseRoot;
	UPROPERTY(Transient) TObjectPtr<UComboBoxString> QualityOption;
	UPROPERTY(Transient) TObjectPtr<UComboBoxString> ResolutionOption;
	UPROPERTY(Transient) TObjectPtr<UTextBlock> QualityNote;
	UPROPERTY(Transient) TObjectPtr<UTextBlock> DisplayNote;
	UPROPERTY(Transient) TObjectPtr<UTextBlock> AutosaveNote;
	UPROPERTY(Transient) TObjectPtr<UCheckBox> FullscreenCheck;
	UPROPERTY(Transient) TObjectPtr<UCheckBox> AutosaveCheck;
	UPROPERTY(Transient) TObjectPtr<UButton> ResumeButton;
	UPROPERTY(Transient) TMap<FName, TObjectPtr<USlider>> Sliders;
	UPROPERTY(Transient) TMap<FName, TObjectPtr<UTextBlock>> PercentLabels;

	/** Разрешения, показанные в списке (учитывают текущий экран). */
	TArray<FIntPoint> ResolutionChoices;

	bool bBuilt = false;
	bool bPauseShown = false;
	FString LastMessage;
	float MessageLeft = 0.0f;
	float FpsTimer = 0.0f;
	FString CachedFps;
	FString CachedWolfState;
	FString CachedBannerTitle;
	FString CachedBannerSubtitle;

	void BuildTree();
	void BuildStatsPanel();
	void BuildControlsHint();
	void BuildBanner();
	void BuildStatusLabel();
	void BuildFpsLabel();
	void BuildPauseMenu();
	void BuildVolumeRow(class UVerticalBox* Parent, FName Bus, const FString& Label);
	void RebuildResolutionOptions();

	UTextBlock* MakeLabel(const FString& Text, int32 Size, const FLinearColor& Color);
	class UHorizontalBox* AddHealthRow(class UVerticalBox* Parent, const FString& Title,
									   const FLinearColor& Color, TObjectPtr<UProgressBar>& OutBar,
									   TObjectPtr<UTextBlock>& OutValue);

	void RefreshBars(AVolchiyGameMode* GameMode);
	void RefreshStatus(float DeltaSeconds);
	void RefreshFps(float DeltaSeconds);
	static FString WolfStateText(const FString& State);
	FString CurrentWolfStateText(const AVolchiyWolf* Wolf) const;

	UFUNCTION() void HandleResumeClicked();
	UFUNCTION() void HandleSaveClicked();
	UFUNCTION() void HandleLoadClicked();
	UFUNCTION() void HandleQuitClicked();
	UFUNCTION() void HandleVolumeMaster(float Value);
	UFUNCTION() void HandleVolumeMusic(float Value);
	UFUNCTION() void HandleVolumeSfx(float Value);
	UFUNCTION() void HandleVolumeAmbience(float Value);
	UFUNCTION() void HandleVolumeUi(float Value);
	UFUNCTION() void HandleQualityChanged(FString SelectedItem, ESelectInfo::Type SelectionType);
	UFUNCTION() void HandleResolutionChanged(FString SelectedItem, ESelectInfo::Type SelectionType);
	UFUNCTION() void HandleFullscreenChanged(bool bChecked);
	UFUNCTION() void HandleAutosaveChanged(bool bChecked);

	void ApplyVolume(FName Bus, float Value);
};
