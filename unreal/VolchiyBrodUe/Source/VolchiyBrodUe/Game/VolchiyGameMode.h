#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"

#include "VolchiyGameMode.generated.h"

/**
 * Режим игры «Волчьего брода»: спавнит героя на PlayerStart, связывает его с волком.
 */
UCLASS()
class VOLCHIYBRODUE_API AVolchiyGameMode : public AGameModeBase
{
	GENERATED_BODY()

public:
	AVolchiyGameMode();
};
