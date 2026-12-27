#pragma once

#include "CoreMinimal.h"
#include "GameFramework/PlayerController.h"

#include "VolchiyPlayerController.generated.h"

/**
 * Контроллер игрока: захват мыши и режим ввода. Пауза/сохранения/настройки —
 * этап 4 (порт game.gd / game_options.gd).
 */
UCLASS()
class VOLCHIYBRODUE_API AVolchiyPlayerController : public APlayerController
{
	GENERATED_BODY()

public:
	AVolchiyPlayerController();

	virtual void BeginPlay() override;
};
