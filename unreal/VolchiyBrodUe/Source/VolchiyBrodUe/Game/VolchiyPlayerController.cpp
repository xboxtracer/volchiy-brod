#include "Game/VolchiyPlayerController.h"

#include "Blueprint/UserWidget.h"
#include "Engine/LocalPlayer.h"
#include "EnhancedInputComponent.h"
#include "EnhancedInputSubsystems.h"
#include "Game/VolchiyGameMode.h"
#include "Game/VolchiyHud.h"
#include "InputAction.h"
#include "InputMappingContext.h"

namespace
{
/** Атрибут InputAction для создания объекта в рантайме (без ассетов). */
UInputAction* MakeMetaAction(UObject* Outer, const FName Name)
{
	UInputAction* Action = NewObject<UInputAction>(Outer, Name);
	Action->ValueType = EInputActionValueType::Boolean;
	return Action;
}
} // namespace

AVolchiyPlayerController::AVolchiyPlayerController()
{
	bShowMouseCursor = false;
	// Нужно, чтобы ввод доходил до контроллера, когда игра на паузе, — тогда
	// Esc (`bTriggerWhenPaused`) снимает/ставит паузу, а прочие действия молчат.
	bShouldPerformFullTickWhenPaused = true;
}

void AVolchiyPlayerController::BeginPlay()
{
	Super::BeginPlay();
	EnsureMetaInput();
	SetInputMode(FInputModeGameOnly());
	bShowMouseCursor = false;

	Hud = CreateWidget<UVolchiyHudWidget>(this, UVolchiyHudWidget::StaticClass());
	if (Hud)
	{
		Hud->AddToViewport(10);
	}
}

void AVolchiyPlayerController::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	// HUD обновляется отсюда, а не из своего NativeTick: контроллер тикает и на
	// паузе (bShouldPerformFullTickWhenPaused), поэтому строки статуса и FPS живы.
	if (Hud)
	{
		Hud->Refresh(Mode(), DeltaSeconds);
	}
}

void AVolchiyPlayerController::SetupInputComponent()
{
	Super::SetupInputComponent();

	EnsureMetaInput();

	UEnhancedInputComponent* EIC = Cast<UEnhancedInputComponent>(InputComponent);
	if (!EIC)
	{
		UE_LOG(LogTemp, Error, TEXT("[Volchiy] контроллеру нужен EnhancedInputComponent"));
		return;
	}
	EIC->BindAction(QuickSaveAction, ETriggerEvent::Started, this, &AVolchiyPlayerController::OnQuickSave);
	EIC->BindAction(QuickLoadAction, ETriggerEvent::Started, this, &AVolchiyPlayerController::OnQuickLoad);
	EIC->BindAction(ToggleFpsAction, ETriggerEvent::Started, this, &AVolchiyPlayerController::OnToggleFps);
	EIC->BindAction(RestartAction, ETriggerEvent::Started, this, &AVolchiyPlayerController::OnRestart);
	EIC->BindAction(PauseAction, ETriggerEvent::Started, this, &AVolchiyPlayerController::OnPause);
}

void AVolchiyPlayerController::EnsureMetaInput()
{
	if (MetaContext)
	{
		return;
	}

	QuickSaveAction = MakeMetaAction(this, TEXT("IA_QuickSave"));
	QuickLoadAction = MakeMetaAction(this, TEXT("IA_QuickLoad"));
	ToggleFpsAction = MakeMetaAction(this, TEXT("IA_ToggleFps"));
	RestartAction = MakeMetaAction(this, TEXT("IA_Restart"));
	PauseAction = MakeMetaAction(this, TEXT("IA_Pause"));
	// Порт hud.gd: Esc, F5, F9 и R работают и на паузе (process_mode ALWAYS),
	// а F3 — нет (игровой _unhandled_input на паузе молчит).
	QuickSaveAction->bTriggerWhenPaused = true;
	QuickLoadAction->bTriggerWhenPaused = true;
	RestartAction->bTriggerWhenPaused = true;
	PauseAction->bTriggerWhenPaused = true;

	MetaContext = NewObject<UInputMappingContext>(this, TEXT("IMC_Meta"));
	MetaContext->MapKey(QuickSaveAction, EKeys::F5);
	MetaContext->MapKey(QuickLoadAction, EKeys::F9);
	MetaContext->MapKey(ToggleFpsAction, EKeys::F3);
	MetaContext->MapKey(RestartAction, EKeys::R);
	MetaContext->MapKey(RestartAction, EKeys::Gamepad_FaceButton_Top);
	MetaContext->MapKey(PauseAction, EKeys::Escape);
	MetaContext->MapKey(PauseAction, EKeys::Gamepad_Special_Right);

	if (UEnhancedInputLocalPlayerSubsystem* Subsystem =
			ULocalPlayer::GetSubsystem<UEnhancedInputLocalPlayerSubsystem>(GetLocalPlayer()))
	{
		Subsystem->AddMappingContext(MetaContext, 0);
	}
}

AVolchiyGameMode* AVolchiyPlayerController::Mode() const
{
	return GetWorld() ? GetWorld()->GetAuthGameMode<AVolchiyGameMode>() : nullptr;
}

void AVolchiyPlayerController::OnQuickSave()
{
	if (AVolchiyGameMode* GameMode = Mode())
	{
		GameMode->QuickSave();
	}
}

void AVolchiyPlayerController::OnQuickLoad()
{
	if (AVolchiyGameMode* GameMode = Mode())
	{
		GameMode->QuickLoad();
	}
}

void AVolchiyPlayerController::OnToggleFps()
{
	if (AVolchiyGameMode* GameMode = Mode())
	{
		GameMode->ToggleFps();
	}
}

void AVolchiyPlayerController::OnRestart()
{
	// Порт game.gd: R работает только после победы или гибели.
	if (AVolchiyGameMode* GameMode = Mode(); GameMode && GameMode->bGameOver)
	{
		GameMode->NewCampaign(true);
	}
}

void AVolchiyPlayerController::OnPause()
{
	if (AVolchiyGameMode* GameMode = Mode())
	{
		GameMode->TogglePause();
	}
}
