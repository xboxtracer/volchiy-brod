#include "Game/VolchiyGameMode.h"

#include "Game/VolchiyHero.h"
#include "Game/VolchiyPlayerController.h"

AVolchiyGameMode::AVolchiyGameMode()
{
	DefaultPawnClass = AVolchiyHero::StaticClass();
	PlayerControllerClass = AVolchiyPlayerController::StaticClass();
	bStartPlayersAsSpectators = false;
}
