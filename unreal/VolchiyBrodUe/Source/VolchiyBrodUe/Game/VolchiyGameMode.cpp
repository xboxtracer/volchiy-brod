#include "Game/VolchiyGameMode.h"

#include "Engine/World.h"
#include "Game/VolchiyHero.h"
#include "Game/VolchiyPlayerController.h"
#include "Game/VolchiyWolf.h"

AVolchiyGameMode::AVolchiyGameMode()
{
	DefaultPawnClass = AVolchiyHero::StaticClass();
	PlayerControllerClass = AVolchiyPlayerController::StaticClass();
	bStartPlayersAsSpectators = false;
}

void AVolchiyGameMode::BeginPlay()
{
	Super::BeginPlay();
	EnsureWolf();
}

void AVolchiyGameMode::EnsureWolf()
{
	if (Wolf || !GetWorld())
	{
		return;
	}
	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	Wolf = GetWorld()->SpawnActor<AVolchiyWolf>(
		AVolchiyWolf::StaticClass(), FTransform::Identity, Params);
	if (!Wolf)
	{
		UE_LOG(LogTemp, Error, TEXT("[Volchiy] не удалось заспавнить волка"));
	}
}

void AVolchiyGameMode::RestartPlayer(AController* NewPlayer)
{
	Super::RestartPlayer(NewPlayer);
	EnsureWolf();
	WireCombat(NewPlayer ? NewPlayer->GetPawn() : nullptr);
}

void AVolchiyGameMode::WireCombat(APawn* HeroPawn)
{
	AVolchiyHero* Hero = Cast<AVolchiyHero>(HeroPawn);
	if (!Hero || !Wolf)
	{
		return;
	}
	Hero->SetCombatTarget(Wolf);
	Wolf->SetTarget(Hero);
	UE_LOG(LogTemp, Display, TEXT("[Volchiy] бой связан: герой <-> волк"));
}
