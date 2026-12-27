#include "Game/VolchiyPlayerController.h"

AVolchiyPlayerController::AVolchiyPlayerController()
{
	bShowMouseCursor = false;
}

void AVolchiyPlayerController::BeginPlay()
{
	Super::BeginPlay();
	// Godot захватывает указатель сразу; клик по экрану возвращает захват (этап 4).
	SetInputMode(FInputModeGameOnly());
	bShowMouseCursor = false;
}
