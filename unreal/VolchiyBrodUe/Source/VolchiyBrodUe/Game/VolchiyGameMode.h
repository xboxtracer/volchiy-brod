#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"

#include "VolchiyGameMode.generated.h"

class AVolchiyWolf;

/**
 * Режим игры «Волчьего брода»: спавнит героя на PlayerStart и волка рядом,
 * связывает их как цели боя.
 */
UCLASS()
class VOLCHIYBRODUE_API AVolchiyGameMode : public AGameModeBase
{
	GENERATED_BODY()

public:
	AVolchiyGameMode();

	virtual void BeginPlay() override;
	virtual void RestartPlayer(AController* NewPlayer) override;

	UFUNCTION(BlueprintPure, Category = "Volchiy")
	AVolchiyWolf* GetWolf() const { return Wolf; }

private:
	UPROPERTY(Transient)
	TObjectPtr<AVolchiyWolf> Wolf;

	void EnsureWolf();
	void WireCombat(APawn* HeroPawn);
};
