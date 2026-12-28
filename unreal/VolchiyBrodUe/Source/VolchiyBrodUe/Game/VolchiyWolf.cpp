#include "Game/VolchiyWolf.h"

#include "Animation/AnimSequence.h"
#include "Components/CapsuleComponent.h"
#include "Components/SceneComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "EngineUtils.h"
#include "Game/VolchiyCoords.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Materials/MaterialInterface.h"
#include "World/VolchiyTerrain.h"

using namespace Volchiy;

namespace
{
UAnimSequence* LoadWolfClip(const TCHAR* Name)
{
	const FString Path = FString::Printf(
		TEXT("/Game/Models/wolf/SkeletalMeshes/%s.%s"), Name, Name);
	return LoadObject<UAnimSequence>(nullptr, *Path);
}
} // namespace

AVolchiyWolf::AVolchiyWolf()
{
	PrimaryActorTick.bCanEverTick = true;
	Balance = FVolchiyBalance::Get();

	// ACharacter: корень — капсула; движение и столкновения ведёт
	// CharacterMovementComponent (этап 8 «физика»). Прежний ручной обход
	// препятствий углами (AVOID_ANGLES) и is_free убраны — движок скользит сам.
	Capsule = GetCapsuleComponent();
	Capsule->InitCapsuleSize(45.0f, 50.0f);
	Capsule->SetCollisionProfileName(TEXT("Pawn"));

	WolfMesh = GetMesh();
	WolfMesh->SetupAttachment(Capsule);
	WolfMesh->SetRelativeLocation(FVector(0.0f, 0.0f, -50.0f));
	WolfMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	WolfMesh->SetGenerateOverlapEvents(false);
	WolfMesh->SetAnimationMode(EAnimationMode::AnimationSingleNode);

	if (UCharacterMovementComponent* Move = GetCharacterMovement())
	{
		Move->MaxWalkSpeed = Balance.WolfSpeed * MetersToCm;
		Move->MaxAcceleration = 3000.0f;
		Move->BrakingDecelerationWalking = 3000.0f;
		Move->GroundFriction = 8.0f;
		Move->MaxStepHeight = 45.0f;
		Move->SetWalkableFloorAngle(46.0f);
		Move->bOrientRotationToMovement = false;
		Move->bUseControllerDesiredRotation = false;
		Move->RotationRate = FRotator(0.0f, 0.0f, 0.0f);
		Move->JumpZVelocity = 0.0f;
		Move->AirControl = 0.0f;
		Move->GravityScale = 1.0f;
		Move->NavAgentProps.bCanJump = false;
		Move->NavAgentProps.bCanWalk = true;
		// Волк не под управлением контроллера (AI-контроллера у него нет) —
		// без этого флага CharacterMovement не применяет AddMovementInput.
		Move->bRunPhysicsWithNoController = true;
	}

	bUseControllerRotationYaw = false;
	bUseControllerRotationPitch = false;
	bUseControllerRotationRoll = false;

	MaxHp = Balance.WolfMaxHp;
	Hp = MaxHp;
}

void AVolchiyWolf::BeginPlay()
{
	Super::BeginPlay();
	WolfMesh->SetRelativeRotation(FRotator(0.0f, MeshYawOffsetDeg, 0.0f));

	if (USkeletalMesh* MeshAsset = LoadObject<USkeletalMesh>(
			nullptr, TEXT("/Game/Models/wolf/SkeletalMeshes/wolf.wolf")))
	{
		WolfMesh->SetSkeletalMesh(MeshAsset);
	}
	else
	{
		UE_LOG(LogTemp, Error, TEXT("[Volchiy] не загрузился меш волка"));
	}

	LoadClips();

	for (TActorIterator<AVolchiyTerrain> It(GetWorld()); It; ++It)
	{
		Terrain = *It;
		break;
	}

	MaxHp = Balance.WolfMaxHp;
	Hp = MaxHp;

	// Точка старта волка из world.json (начальная позиция спавна — лишь якорь).
	if (Terrain.IsValid() && Terrain->HasWolfStart())
	{
		StartGodot = Terrain->WolfStartGodot;
	}
	else
	{
		StartGodot = GodotXZFromUe(GetActorLocation());
	}
	PlaceAt(StartGodot.X, StartGodot.Y);
	UE_LOG(LogTemp, Display, TEXT("[Volchiy] волк старт: UE %s, godot %.3f/%.3f"),
		   *GetActorLocation().ToString(), OwnGodotXZ().X, OwnGodotXZ().Y);

	CurrentClip = NAME_None;
	UpdateAnimation();
}

void AVolchiyWolf::LoadClips()
{
	struct FClipRef
	{
		const TCHAR* Key;
		const TCHAR* Asset;
	};
	static const FClipRef Wanted[] = {
		{TEXT("Idle"), TEXT("wolfIdle")},
		{TEXT("Walk"), TEXT("wolfWalk")},
		{TEXT("Run"), TEXT("wolfRun")},
		{TEXT("Attack"), TEXT("wolfAttack")},
		{TEXT("Hurt"), TEXT("wolfHurt")},
		{TEXT("Death"), TEXT("wolfDeath")},
	};
	for (const FClipRef& Ref : Wanted)
	{
		if (UAnimSequence* Sequence = LoadWolfClip(Ref.Asset))
		{
			Clips.Add(FName(Ref.Key), Sequence);
		}
		else
		{
			UE_LOG(LogTemp, Warning, TEXT("[Volchiy] нет клипа волка %s"), Ref.Asset);
		}
	}
}

// ---------------------------------------------------------------------------
// Кадр
// ---------------------------------------------------------------------------

void AVolchiyWolf::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	Step(DeltaSeconds);
	UpdateAnimation();
}

void AVolchiyWolf::Step(float DeltaSeconds)
{
	bMoving = false;
	UpdateFlash(DeltaSeconds);
	HurtLeft = FMath::Max(0.0f, HurtLeft - DeltaSeconds);
	if (bDead)
	{
		return;
	}

	const AActor* TargetActor = Target.Get();
	if (TargetActor == nullptr)
	{
		return;
	}

	AttackCooldown = FMath::Max(0.0f, AttackCooldown - DeltaSeconds);
	StateTime += DeltaSeconds;

	const FVector2D ToTarget = TargetGodotXZ() - OwnGodotXZ();
	const float Distance = ToTarget.Size();

	if (State == TEXT("idle"))
	{
		if (!IsTargetDead() && Distance <= Balance.WolfAggroRange)
		{
			SetState(TEXT("chase"));
			OnAggro.Broadcast();
		}
	}
	else if (State == TEXT("chase"))
	{
		if (IsTargetDead())
		{
			SetState(TEXT("idle"));
			return;
		}
		if (AttackCooldown <= 0.0f && Distance <= Balance.WolfAttackRange)
		{
			AttackCooldown = Balance.WolfCooldown;
			SetState(TEXT("windup"));
			OnAttackStarted.Broadcast();
			return;
		}
		Chase(DeltaSeconds, ToTarget, Distance);
	}
	else if (State == TEXT("windup"))
	{
		FaceTarget(DeltaSeconds, ToTarget);
		if (StateTime >= Balance.WolfWindup)
		{
			Strike();
		}
	}
	else if (State == TEXT("recover"))
	{
		if (StateTime >= Balance.WolfRecover)
		{
			SetState(TEXT("chase"));
		}
	}
}

void AVolchiyWolf::Chase(float DeltaSeconds, const FVector2D& ToTarget, float Distance)
{
	if (Distance < 0.001f)
	{
		return;
	}
	const FVector2D Direction = ToTarget / Distance;
	FaceTarget(DeltaSeconds, ToTarget);

	// Держим стоп-дистанцию godot (1,9 м): ближе подходить не нужно.
	if (Distance <= Balance.WolfStopDistance)
	{
		return;
	}

	if (UCharacterMovementComponent* Move = GetCharacterMovement())
	{
		Move->MaxWalkSpeed = Balance.WolfSpeed * MetersToCm;
	}
	// godot (x, z) -> UE (-z, x): движение через CharacterMovement, препятствия
	// обходятся скольжением (вместо ручных углов AVOID_ANGLES).
	AddMovementInput(FVector(-Direction.Y, Direction.X, 0.0f), 1.0f);
	bMoving = true;
}

void AVolchiyWolf::FaceTarget(float DeltaSeconds, const FVector2D& ToTarget)
{
	if (ToTarget.SizeSquared() < 0.0001f)
	{
		return;
	}
	const float TargetYaw = FMath::Atan2(ToTarget.X, ToTarget.Y);
	ActorYawGodot = FMath::DegreesToRadians(LerpAngleDeg(
		FMath::RadiansToDegrees(ActorYawGodot), FMath::RadiansToDegrees(TargetYaw),
		FMath::Clamp(TurnRate * DeltaSeconds, 0.0f, 1.0f)));
	SetActorRotation(FRotator(0.0f, -FMath::RadiansToDegrees(ActorYawGodot), 0.0f));
}

void AVolchiyWolf::Strike()
{
	bool bLanded = false;
	if (AActor* TargetActor = Target.Get())
	{
		if (!IsTargetDead())
		{
			const FVector ToTargetVec = TargetActor->GetActorLocation() - GetActorLocation();
			const FVector2D ToTarget = FVector2D(ToTargetVec.Y, -ToTargetVec.X) * CmToMeters;
			const float Distance = ToTarget.Size();
			const float Vertical = FMath::Abs(ToTargetVec.Z) * CmToMeters;
			if (Distance <= Balance.WolfAttackReach &&
				Vertical <= Balance.WolfVerticalTolerance)
			{
				const int32 Amount = FVolchiyBalance::Damage(
					Balance.WolfAttack, IVolchiyCombatTarget::Execute_GetDefense(TargetActor));
				IVolchiyCombatTarget::Execute_TakeDamageFrom(TargetActor, Amount);
				OnAttackHit.Broadcast(Amount);
				bLanded = true;
			}
		}
	}
	if (!bLanded)
	{
		OnAttackMissed.Broadcast();
	}
	SetState(TEXT("recover"));
}

void AVolchiyWolf::SetState(FName NewState)
{
	if (State == NewState)
	{
		return;
	}
	State = NewState;
	StateTime = 0.0f;
	if (State == TEXT("windup"))
	{
		// Каждый замах начинается с начала клипа.
		PlayClip(TEXT("Attack"), false);
	}
	OnStateChanged.Broadcast(State);
}

// ---------------------------------------------------------------------------
// Урон и смерть
// ---------------------------------------------------------------------------

int32 AVolchiyWolf::TakeDamageFrom_Implementation(int32 Amount)
{
	if (bDead || Amount <= 0)
	{
		return 0;
	}
	Hp = FMath::Max(0, Hp - Amount);
	OnHealthChanged.Broadcast(Hp);
	OnDamaged.Broadcast(Amount, Hp);
	FlashLeft = FlashTime;
	UpdateFlash(0.0f);

	if (Hp <= 0)
	{
		bDead = true;
		SetState(TEXT("dead"));
		CurrentClip = NAME_None;
		UpdateAnimation();
		OnDied.Broadcast();
	}
	else if (State == TEXT("idle"))
	{
		SetState(TEXT("chase"));
	}
	else
	{
		HurtLeft = HurtTime;
	}
	return Amount;
}

bool AVolchiyWolf::IsDead_Implementation()
{
	return bDead;
}

int32 AVolchiyWolf::GetDefense_Implementation()
{
	return Balance.WolfDefense;
}

void AVolchiyWolf::UpdateFlash(float DeltaSeconds)
{
	if (!FlashMaterial || !WolfMesh)
	{
		return;
	}
	if (FlashLeft > 0.0f)
	{
		FlashLeft = FMath::Max(0.0f, FlashLeft - DeltaSeconds);
		WolfMesh->SetOverlayMaterial(FlashLeft > 0.0f ? FlashMaterial : nullptr);
	}
}

// ---------------------------------------------------------------------------
// Анимация
// ---------------------------------------------------------------------------

void AVolchiyWolf::UpdateAnimation()
{
	if (Clips.Num() == 0)
	{
		return;
	}
	FName Desired = NAME_None;
	bool bLoop = false;
	if (bDead)
	{
		Desired = TEXT("Death");
	}
	else if (State == TEXT("windup") || State == TEXT("recover"))
	{
		Desired = TEXT("Attack");
	}
	else if (HurtLeft > 0.0f)
	{
		Desired = TEXT("Hurt");
	}
	else if (State == TEXT("chase") && bMoving)
	{
		Desired = TEXT("Run");
		bLoop = true;
	}
	else
	{
		Desired = TEXT("Idle");
		bLoop = true;
	}
	if (Desired != CurrentClip)
	{
		PlayClip(Desired, bLoop);
	}
}

void AVolchiyWolf::PlayClip(FName Name, bool bLoop)
{
	if (UAnimSequence* Sequence = Clips.FindRef(Name))
	{
		WolfMesh->PlayAnimation(Sequence, bLoop);
		CurrentClip = Name;
	}
}

// ---------------------------------------------------------------------------
// Позиционирование и служебное
// ---------------------------------------------------------------------------

FVector2D AVolchiyWolf::OwnGodotXZ() const
{
	return GodotXZFromUe(GetActorLocation());
}

FVector AVolchiyWolf::GetFeetLocation() const
{
	const float HalfHeight = Capsule ? Capsule->GetScaledCapsuleHalfHeight() : 50.0f;
	return GetActorLocation() - FVector(0.0f, 0.0f, HalfHeight);
}

float AVolchiyWolf::GetCurrentSpeed() const
{
	return GetVelocity().Size2D() * CmToMeters;
}

FVector2D AVolchiyWolf::TargetGodotXZ() const
{
	const AActor* TargetActor = Target.Get();
	return TargetActor ? GodotXZFromUe(TargetActor->GetActorLocation()) : FVector2D::ZeroVector;
}

bool AVolchiyWolf::IsTargetDead() const
{
	AActor* TargetActor = Target.Get();
	return TargetActor != nullptr && IVolchiyCombatTarget::Execute_IsDead(TargetActor);
}

void AVolchiyWolf::SetActorUETransform(const FVector2D& GodotXZ, float GodotY)
{
	const float HalfHeight = Capsule ? Capsule->GetScaledCapsuleHalfHeight() : 50.0f;
	if (UCharacterMovementComponent* Move = GetCharacterMovement())
	{
		Move->StopMovementImmediately();
	}
	SetActorLocation(
		FVector(-GodotXZ.Y * MetersToCm, GodotXZ.X * MetersToCm, GodotY * MetersToCm + HalfHeight),
		false, nullptr, ETeleportType::TeleportPhysics);
}

void AVolchiyWolf::SetTarget(AActor* NewTarget)
{
	Target = NewTarget;
}

void AVolchiyWolf::PlaceAt(float GodotX, float GodotZ)
{
	FVector2D Point(GodotX, GodotZ);
	if (Terrain.IsValid())
	{
		Point = Terrain->ResolvePositionGodot(Point, BodyRadius);
	}
	const float Height = Terrain.IsValid() ? Terrain->HeightAtGodot(Point.X, Point.Y) : 0.0f;
	SetActorUETransform(Point, Height);
}

void AVolchiyWolf::ResetState(float GodotX, float GodotZ, int32 NewHp, bool bAlive)
{
	AttackCooldown = 0.0f;
	StateTime = 0.0f;
	HurtLeft = 0.0f;
	FlashLeft = 0.0f;
	bMoving = false;
	bDead = !bAlive;
	Hp = bDead ? 0 : FMath::Clamp(NewHp, 1, MaxHp);
	State = bDead ? FName(TEXT("dead")) : FName(TEXT("idle"));
	CurrentClip = NAME_None;
	PlaceAt(GodotX, GodotZ);
	if (!bDead && Target.IsValid())
	{
		const FVector2D ToTarget = TargetGodotXZ() - OwnGodotXZ();
		if (ToTarget.Size() > 0.01f)
		{
			ActorYawGodot = FMath::Atan2(ToTarget.X, ToTarget.Y);
			SetActorRotation(FRotator(0.0f, -FMath::RadiansToDegrees(ActorYawGodot), 0.0f));
		}
	}
	UpdateAnimation();
	OnStateChanged.Broadcast(State);
	OnHealthChanged.Broadcast(Hp);
}

FVector AVolchiyWolf::DebugHeadOffset() const
{
	if (!WolfMesh)
	{
		return FVector::ZeroVector;
	}
	return WolfMesh->GetBoneLocation(TEXT("head")) - GetActorLocation();
}

FVector AVolchiyWolf::DebugFacingVector() const
{
	if (!WolfMesh)
	{
		return FVector::ZeroVector;
	}
	// Голова минус хвост: направление «морды» в мире.
	return WolfMesh->GetBoneLocation(TEXT("head")) - WolfMesh->GetBoneLocation(TEXT("tail"));
}

void AVolchiyWolf::DebugSetMeshYawOffset(float Degrees)
{
	MeshYawOffsetDeg = Degrees;
	if (WolfMesh)
	{
		WolfMesh->SetRelativeRotation(FRotator(0.0f, MeshYawOffsetDeg, 0.0f));
	}
}

FString AVolchiyWolf::DebugState() const
{
	return FString::Printf(TEXT("state=%s moving=%d hp=%d dead=%d dist_ok=%d clip=%s"),
						   *State.ToString(), bMoving ? 1 : 0, Hp, bDead ? 1 : 0,
						   Target.IsValid() ? 1 : 0, *CurrentClip.ToString());
}
