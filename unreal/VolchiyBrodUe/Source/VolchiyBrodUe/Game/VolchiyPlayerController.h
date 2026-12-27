#pragma once

#include "CoreMinimal.h"
#include "GameFramework/PlayerController.h"

#include "VolchiyPlayerController.generated.h"

class UInputAction;
class UInputMappingContext;
class AVolchiyGameMode;
class UVolchiyHudWidget;

/**
 * Контроллер игрока: захват мыши и мета-ввод (порт game.gd / hud.gd `_unhandled_input`):
 * Esc — пауза, F5 — сохранить, F9 — загрузить, F3 — FPS, R — новый поход (после гибели).
 */
UCLASS()
class VOLCHIYBRODUE_API AVolchiyPlayerController : public APlayerController
{
	GENERATED_BODY()

public:
	AVolchiyPlayerController();

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void SetupInputComponent() override;

	/** HUD-виджет игрока (для проверок). */
	UFUNCTION(BlueprintCallable, Category = "Volchiy|Debug")
	UVolchiyHudWidget* DebugHud() const { return Hud; }

private:
	UPROPERTY(Transient) TObjectPtr<UVolchiyHudWidget> Hud;
	UPROPERTY(Transient) TObjectPtr<UInputMappingContext> MetaContext;
	UPROPERTY(Transient) TObjectPtr<UInputAction> QuickSaveAction;
	UPROPERTY(Transient) TObjectPtr<UInputAction> QuickLoadAction;
	UPROPERTY(Transient) TObjectPtr<UInputAction> ToggleFpsAction;
	UPROPERTY(Transient) TObjectPtr<UInputAction> RestartAction;
	UPROPERTY(Transient) TObjectPtr<UInputAction> PauseAction;

	void EnsureMetaInput();
	AVolchiyGameMode* Mode() const;

	void OnQuickSave();
	void OnQuickLoad();
	void OnToggleFps();
	void OnRestart();
	void OnPause();
};
