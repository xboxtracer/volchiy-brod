#include "Game/VolchiyHero.h"

#include "Animation/AnimSequence.h"
#include "Camera/CameraComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SceneComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/LocalPlayer.h"
#include "Engine/SkeletalMesh.h"
#include "EngineUtils.h"
#include "EnhancedInputComponent.h"
#include "EnhancedInputSubsystems.h"
#include "Game/VolchiyCoords.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/PlayerStart.h"
#include "InputAction.h"
#include "InputActionValue.h"
#include "InputMappingContext.h"
#include "InputModifiers.h"
#include "World/VolchiyTerrain.h"

namespace
{
/** Атрибут InputAction для создания объекта в рантайме (без ассетов). */
UInputAction* MakeAction(UObject* Outer, const FName Name, EInputActionValueType Type)
{
	UInputAction* Action = NewObject<UInputAction>(Outer, Name);
	Action->ValueType = Type;
	return Action;
}

/** Высота «ступней» актёра (для паритетных проверок по godot-высоте). */
float ActorFeetZ(const AActor* Actor)
{
	if (const ACharacter* Character = Cast<ACharacter>(Actor))
	{
		return Character->GetActorLocation().Z -
			   Character->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
	}
	return Actor->GetActorLocation().Z;
}
} // namespace

using namespace Volchiy;

AVolchiyHero::AVolchiyHero()
{
	PrimaryActorTick.bCanEverTick = true;
	Balance = FVolchiyBalance::Get();

	// ACharacter: корень — капсула (`GetCapsuleComponent()`), движение и
	// столкновения ведёт CharacterMovementComponent. Начало координат актёра —
	// центр капсулы, поэтому ступни — это центр минус полувысота (GetFeetLocation).
	Capsule = GetCapsuleComponent();
	Capsule->InitCapsuleSize(CapsuleRadius, CapsuleHalfHeight);
	Capsule->SetCollisionProfileName(TEXT("Pawn"));

	// Меш пайплайна стоит ступнями в начале координат — опускаем его к низу капсулы.
	HeroMesh = GetMesh();
	HeroMesh->SetupAttachment(Capsule);
	HeroMesh->SetRelativeLocation(FVector(0.0f, 0.0f, -CapsuleHalfHeight));
	HeroMesh->SetRelativeRotation(FRotator(0.0f, 0.0f, 0.0f));
	HeroMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	HeroMesh->SetGenerateOverlapEvents(false);
	HeroMesh->SetAnimationMode(EAnimationMode::AnimationSingleNode);

	FollowCamera = CreateDefaultSubobject<UCameraComponent>(TEXT("FollowCamera"));
	FollowCamera->SetupAttachment(Capsule);
	FollowCamera->bUsePawnControlRotation = false;
	FollowCamera->SetFieldOfView(62.0f);

	if (UCharacterMovementComponent* Move = GetCharacterMovement())
	{
		Move->MaxWalkSpeed = Balance.WarriorWalkSpeed * MetersToCm;
		Move->MaxAcceleration = MoveAcceleration;
		Move->BrakingDecelerationWalking = MoveBrakeDeceleration;
		Move->GroundFriction = MoveGroundFriction;
		Move->MaxStepHeight = MoveStepHeight;
		Move->SetWalkableFloorAngle(MoveWalkableFloorAngle);
		Move->bOrientRotationToMovement = false;
		Move->bUseControllerDesiredRotation = false;
		Move->RotationRate = FRotator(0.0f, 0.0f, 0.0f);
		Move->JumpZVelocity = 0.0f;
		Move->AirControl = 0.0f;
		Move->GravityScale = 1.0f;
		Move->NavAgentProps.bCanJump = false;
		Move->NavAgentProps.bCanWalk = true;
	}

	// Актёр разворачиваем сами (по godot turn_rate), контроллер вращение не задаёт.
	bUseControllerRotationYaw = false;
	bUseControllerRotationPitch = false;
	bUseControllerRotationRoll = false;
	AutoPossessPlayer = EAutoReceiveInput::Disabled;
}

void AVolchiyHero::BeginPlay()
{
	Super::BeginPlay();
	HeroMesh->SetRelativeRotation(FRotator(0.0f, MeshYawOffsetDeg, 0.0f));

	if (USkeletalMesh* MeshAsset = LoadObject<USkeletalMesh>(
			nullptr, TEXT("/Game/Models/warrior/SkeletalMeshes/warrior.warrior")))
	{
		HeroMesh->SetSkeletalMesh(MeshAsset);
	}
	else
	{
		UE_LOG(LogTemp, Error, TEXT("[Volchiy] не загрузился меш героя"));
	}

	LoadClips();

	for (TActorIterator<AVolchiyTerrain> It(GetWorld()); It; ++It)
	{
		Terrain = *It;
		break;
	}
	if (!Terrain.IsValid())
	{
		UE_LOG(LogTemp, Warning, TEXT("[Volchiy] рельеф не найден — герой без height_at/resolve_position"));
	}

	MaxHp = Balance.WarriorMaxHp;
	Hp = MaxHp;
	ResetView();

	// Стартовая позиция — точка godot starts.player (world.json). PlayerStart в
	// уровне нужен лишь как якорь спавна; истина — данные.
	const FVector Spawn = GetActorLocation();
	int32 StartsFound = 0;
	for (TActorIterator<APlayerStart> It(GetWorld()); It; ++It)
	{
		++StartsFound;
	}
	UE_LOG(LogTemp, Display,
		   TEXT("[Volchiy] герой старт: %s, спавн UE %s, рельеф %s, PlayerStart в мире: %d"),
		   *GetClass()->GetName(), *Spawn.ToString(),
		   Terrain.IsValid() ? TEXT("есть") : TEXT("нет"), StartsFound);

	if (Terrain.IsValid() && Terrain->HasPlayerStart())
	{
		PlaceAt(Terrain->PlayerStartGodot.X, Terrain->PlayerStartGodot.Y);
	}
	else
	{
		const FVector2D GodotXZ = GodotXZFromUe(Spawn);
		PlaceAt(GodotXZ.X, GodotXZ.Y);
	}
	UE_LOG(LogTemp, Display, TEXT("[Volchiy] герой после PlaceAt: UE %s, godot %.3f/%.3f"),
		   *GetActorLocation().ToString(), GetGodotXZ().X, GetGodotXZ().Y);

	EnsureInputObjects();
	AddMappingContext();
}

void AVolchiyHero::LoadClips()
{
	static const TCHAR* const Folder = TEXT("/Game/Models/warrior/SkeletalMeshes/");
	struct FClipRef
	{
		const TCHAR* Key;
		const TCHAR* Asset;
	};
	static const FClipRef Wanted[] = {
		{TEXT("Idle"), TEXT("warriorIdle")},
		{TEXT("Walk"), TEXT("warriorWalk")},
		{TEXT("Run"), TEXT("warriorRun")},
		{TEXT("Attack"), TEXT("warriorAttack")},
		{TEXT("Hurt"), TEXT("warriorHurt")},
		{TEXT("Death"), TEXT("warriorDeath")},
	};
	for (const FClipRef& Ref : Wanted)
	{
		const FString Path = FString::Printf(TEXT("%s%s.%s"), Folder, Ref.Asset, Ref.Asset);
		if (UAnimSequence* Sequence = LoadObject<UAnimSequence>(nullptr, *Path))
		{
			Clips.Add(FName(Ref.Key), Sequence);
		}
		else
		{
			UE_LOG(LogTemp, Warning, TEXT("[Volchiy] нет клипа %s"), *Path);
		}
	}
}

// ---------------------------------------------------------------------------
// Ввод (Enhanced Input, объекты создаются в рантайме — ассетов-действий нет)
// ---------------------------------------------------------------------------

void AVolchiyHero::EnsureInputObjects()
{
	if (MoveForwardAction)
	{
		return;
	}
	using VT = EInputActionValueType;
	MoveForwardAction = MakeAction(this, TEXT("IA_MoveForward"), VT::Axis1D);
	MoveRightAction = MakeAction(this, TEXT("IA_MoveRight"), VT::Axis1D);
	LookYawAction = MakeAction(this, TEXT("IA_LookYaw"), VT::Axis1D);
	LookPitchAction = MakeAction(this, TEXT("IA_LookPitch"), VT::Axis1D);
	SprintAction = MakeAction(this, TEXT("IA_Sprint"), VT::Boolean);
	AttackAction = MakeAction(this, TEXT("IA_Attack"), VT::Boolean);
	ZoomAction = MakeAction(this, TEXT("IA_Zoom"), VT::Axis1D);

	MappingContext = NewObject<UInputMappingContext>(this, TEXT("IMC_Default"));

	// 1D-действия: цифровая клавиша даёт +1 по X, Negate — −1. Так направление
	// движения не зависит от порядка осей Axis2D и модификаторов Swizzle.
	auto MapKeyWithNegate = [this](UInputAction* Action, const FKey& Key, bool bNegate)
	{
		FEnhancedActionKeyMapping& Mapping = MappingContext->MapKey(Action, Key);
		if (bNegate)
		{
			Mapping.Modifiers.Add(NewObject<UInputModifierNegate>(this));
		}
	};

	MapKeyWithNegate(MoveForwardAction, EKeys::W, false);
	MapKeyWithNegate(MoveForwardAction, EKeys::S, true);
	MapKeyWithNegate(MoveForwardAction, EKeys::Gamepad_LeftY, false);
	MapKeyWithNegate(MoveRightAction, EKeys::D, false);
	MapKeyWithNegate(MoveRightAction, EKeys::A, true);
	MapKeyWithNegate(MoveRightAction, EKeys::Gamepad_LeftX, false);

	MapKeyWithNegate(LookYawAction, EKeys::MouseX, false);
	MapKeyWithNegate(LookYawAction, EKeys::Gamepad_RightX, false);
	// Мышь вниз = взгляд вниз (godot: pitch_deg += relative.y): в UE ось MouseY
	// положительна вверх, поэтому инвертируем.
	MapKeyWithNegate(LookPitchAction, EKeys::MouseY, true);
	MapKeyWithNegate(LookPitchAction, EKeys::Gamepad_RightY, true);

	MappingContext->MapKey(SprintAction, EKeys::LeftShift);
	MappingContext->MapKey(SprintAction, EKeys::Gamepad_LeftShoulder);
	MappingContext->MapKey(AttackAction, EKeys::LeftMouseButton);
	MappingContext->MapKey(AttackAction, EKeys::J);
	MappingContext->MapKey(AttackAction, EKeys::Gamepad_FaceButton_Right);
	MapKeyWithNegate(ZoomAction, EKeys::MouseWheelAxis, false);
}

void AVolchiyHero::AddMappingContext()
{
	if (const APlayerController* PC = Cast<APlayerController>(GetController()))
	{
		if (UEnhancedInputLocalPlayerSubsystem* Subsystem =
				ULocalPlayer::GetSubsystem<UEnhancedInputLocalPlayerSubsystem>(PC->GetLocalPlayer()))
		{
			Subsystem->AddMappingContext(MappingContext, 0);
		}
	}
}

void AVolchiyHero::NotifyControllerChanged()
{
	Super::NotifyControllerChanged();
	if (APlayerController* PC = Cast<APlayerController>(GetController()))
	{
		PC->SetInputMode(FInputModeGameOnly());
		PC->bShowMouseCursor = false;
	}
	EnsureInputObjects();
	AddMappingContext();
}

void AVolchiyHero::SetupPlayerInputComponent(UInputComponent* PlayerInputComponent)
{
	Super::SetupPlayerInputComponent(PlayerInputComponent);
	EnsureInputObjects();

	UEnhancedInputComponent* EIC = Cast<UEnhancedInputComponent>(PlayerInputComponent);
	if (!EIC)
	{
		UE_LOG(LogTemp, Error, TEXT("[Volchiy] нужен EnhancedInputComponent"));
		return;
	}
	EIC->BindAction(MoveForwardAction, ETriggerEvent::Triggered, this, &AVolchiyHero::OnMoveForward);
	EIC->BindAction(MoveForwardAction, ETriggerEvent::Completed, this, &AVolchiyHero::OnMoveForwardStop);
	EIC->BindAction(MoveRightAction, ETriggerEvent::Triggered, this, &AVolchiyHero::OnMoveRight);
	EIC->BindAction(MoveRightAction, ETriggerEvent::Completed, this, &AVolchiyHero::OnMoveRightStop);
	EIC->BindAction(LookYawAction, ETriggerEvent::Triggered, this, &AVolchiyHero::OnLookYaw);
	EIC->BindAction(LookPitchAction, ETriggerEvent::Triggered, this, &AVolchiyHero::OnLookPitch);
	EIC->BindAction(SprintAction, ETriggerEvent::Started, this, &AVolchiyHero::OnSprintStart);
	EIC->BindAction(SprintAction, ETriggerEvent::Completed, this, &AVolchiyHero::OnSprintStop);
	EIC->BindAction(AttackAction, ETriggerEvent::Started, this, &AVolchiyHero::OnAttack);
	EIC->BindAction(ZoomAction, ETriggerEvent::Triggered, this, &AVolchiyHero::OnZoom);
}

void AVolchiyHero::OnMoveForward(const FInputActionValue& Value) { MoveForward = Value.Get<float>(); }
void AVolchiyHero::OnMoveForwardStop(const FInputActionValue&) { MoveForward = 0.0f; }
void AVolchiyHero::OnMoveRight(const FInputActionValue& Value) { MoveRight = Value.Get<float>(); }
void AVolchiyHero::OnMoveRightStop(const FInputActionValue&) { MoveRight = 0.0f; }

void AVolchiyHero::OnLookYaw(const FInputActionValue& Value)
{
	CameraYaw = FMath::Wrap(CameraYaw - Value.Get<float>() * LookSensitivityX, -PI, PI);
}

void AVolchiyHero::OnLookPitch(const FInputActionValue& Value)
{
	CameraPitchDeg = FMath::Clamp(
		CameraPitchDeg + FMath::RadiansToDegrees(Value.Get<float>() * LookSensitivityY),
		PitchMinDeg, PitchMaxDeg);
}

void AVolchiyHero::OnSprintStart(const FInputActionValue&) { bSprintHeld = true; }
void AVolchiyHero::OnSprintStop(const FInputActionValue&) { bSprintHeld = false; }

void AVolchiyHero::OnAttack(const FInputActionValue&) { TryAttack(); }

void AVolchiyHero::OnZoom(const FInputActionValue& Value)
{
	// Колесо вверх: godot уменьшает дистанцию.
	CameraDistance = FMath::Clamp(
		CameraDistance - Value.Get<float>() * ZoomStep, DistanceMin, DistanceMax);
}

// ---------------------------------------------------------------------------
// Кадр
// ---------------------------------------------------------------------------

void AVolchiyHero::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	Advance(DeltaSeconds);
	UpdateCamera(DeltaSeconds);
}

void AVolchiyHero::Advance(float DeltaSeconds)
{
	HurtLeft = FMath::Max(0.0f, HurtLeft - DeltaSeconds);
	if (AActor* TargetActor = CombatTarget.Get())
	{
		bCombatTargetDead = IVolchiyCombatTarget::Execute_IsDead(TargetActor);
	}
	if (bDead)
	{
		UpdateAnimation();
		return;
	}
	AttackCooldown = FMath::Max(0.0f, AttackCooldown - DeltaSeconds);
	if (bAttackActive)
	{
		AttackElapsed += DeltaSeconds;
		if (!bAttackHitDone && AttackElapsed >= Balance.AttackActive)
		{
			bAttackHitDone = true;
			ResolveHit();
		}
		if (AttackElapsed >= Balance.AttackTotal)
		{
			bAttackActive = false;
		}
	}
	ApplyMovement(DeltaSeconds);
	UpdateAnimation();
}

void AVolchiyHero::ApplyMovement(float DeltaSeconds)
{
	bMoving = false;
	bSprinting = false;
	if (FMath::Abs(MoveForward) < 0.01f && FMath::Abs(MoveRight) < 0.01f)
	{
		return;
	}

	// godot: forward = (-sin(yaw), -cos(yaw)), right = (cos(yaw), -sin(yaw)).
	const float SinYaw = FMath::Sin(CameraYaw);
	const float CosYaw = FMath::Cos(CameraYaw);
	const FVector2D Forward(-SinYaw, -CosYaw);
	const FVector2D Right(CosYaw, -SinYaw);
	FVector2D Direction = Right * MoveRight + Forward * MoveForward;
	if (Direction.SizeSquared() < 0.0001f)
	{
		return;
	}
	Direction.Normalize();
	bMoving = true;
	bSprinting = bSprintHeld;

	float Speed = bSprinting ? Balance.WarriorSprintSpeed : Balance.WarriorWalkSpeed;
	if (bAttackActive)
	{
		Speed *= Balance.AttackMoveFactor;
	}
	if (UCharacterMovementComponent* Move = GetCharacterMovement())
	{
		Move->MaxWalkSpeed = Speed * MetersToCm;
	}

	// godot (x, z) -> UE (-z, x): намерение движения отдаём CharacterMovement,
	// который сам скользит вдоль препятствий и ставит капсулу на рельеф.
	AddMovementInput(FVector(-Direction.Y, Direction.X, 0.0f), 1.0f);

	const float TargetYaw = FMath::Atan2(Direction.X, Direction.Y);
	ActorYawGodot = LerpAngleDeg(
		ActorYawGodot, TargetYaw, FMath::Clamp(TurnRate * DeltaSeconds, 0.0f, 1.0f));
	SetActorRotation(FRotator(0.0f, -FMath::RadiansToDegrees(ActorYawGodot), 0.0f));
}

void AVolchiyHero::UpdateAnimation()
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
	else if (bAttackActive)
	{
		Desired = TEXT("Attack");
	}
	else if (HurtLeft > 0.0f)
	{
		Desired = TEXT("Hurt");
	}
	else if (bMoving)
	{
		Desired = bSprinting ? FName(TEXT("Run")) : FName(TEXT("Walk"));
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

void AVolchiyHero::PlayClip(FName Name, bool bLoop)
{
	if (UAnimSequence* Sequence = Clips.FindRef(Name))
	{
		HeroMesh->PlayAnimation(Sequence, bLoop);
		CurrentClip = Name;
	}
}

// ---------------------------------------------------------------------------
// Камера (порт camera_rig.gd:update_camera)
// ---------------------------------------------------------------------------

void AVolchiyHero::UpdateCamera(float DeltaSeconds)
{
	if (ShakeTime > 0.0f)
	{
		ShakeTime = FMath::Max(0.0f, ShakeTime - DeltaSeconds);
		ShakePhase += DeltaSeconds * ShakeFreq;
		if (ShakeTime <= 0.0f)
		{
			ShakeStrength = 0.0f;
		}
	}

	const float PitchRad = FMath::DegreesToRadians(CameraPitchDeg);
	const FVector TargetUe = GetFeetLocation() + FVector(0.0f, 0.0f, TargetHeight * MetersToCm);
	// godot offset = (sin yaw cos pitch, sin pitch, cos yaw cos pitch) * distance
	// -> UE (X = -godot z, Y = godot x, Z = godot y).
	const float SinYaw = FMath::Sin(CameraYaw);
	const float CosYaw = FMath::Cos(CameraYaw);
	const FVector OffsetUe(
		-CosYaw * FMath::Cos(PitchRad) * CameraDistance * MetersToCm,
		SinYaw * FMath::Cos(PitchRad) * CameraDistance * MetersToCm,
		FMath::Sin(PitchRad) * CameraDistance * MetersToCm);
	FVector Camera = TargetUe + OffsetUe;

	if (Terrain.IsValid())
	{
		const float Ground = Terrain->HeightAt(Camera.X, Camera.Y);
		const float Clearance = Ground + GroundClearance * MetersToCm;
		if (Camera.Z < Clearance)
		{
			Camera.Z = Clearance;
		}
	}
	if (ShakeTime > 0.0f)
	{
		const float Fade = ShakeTime / FMath::Max(ShakeDuration, 0.0001f);
		Camera += FVector(
					  FMath::Sin(ShakePhase * 1.31f),
					  FMath::Cos(ShakePhase * 1.73f),
					  FMath::Sin(ShakePhase * 0.77f)) *
				  (ShakeStrength * Fade);
	}

	const FVector Aim = TargetUe + FVector(0.0f, 0.0f, LookTargetRise * MetersToCm);
	const FRotator Rotation = (Aim - Camera).Rotation();
	FollowCamera->SetWorldLocationAndRotation(Camera, Rotation);

	if (APlayerController* PC = Cast<APlayerController>(GetController()))
	{
		PC->SetControlRotation(FRotator(-CameraPitchDeg, -FMath::RadiansToDegrees(CameraYaw), 0.0f));
	}
}

void AVolchiyHero::ResetView()
{
	CameraYaw = 0.0f;
	CameraPitchDeg = PitchDefaultDeg;
	CameraDistance = DistanceDefault;
	ShakeTime = 0.0f;
	ShakeStrength = 0.0f;
}

void AVolchiyHero::SetCameraYaw(float Value)
{
	CameraYaw = FMath::Wrap(Value, -PI, PI);
}

void AVolchiyHero::SetCameraPitchDeg(float Value)
{
	CameraPitchDeg = FMath::Clamp(Value, PitchMinDeg, PitchMaxDeg);
}

void AVolchiyHero::SetCameraDistance(float Value)
{
	CameraDistance = FMath::Clamp(Value, DistanceMin, DistanceMax);
}

void AVolchiyHero::ShakeCamera(float Strength, float Duration)
{
	ShakeStrength = FMath::Max(ShakeStrength, Strength);
	ShakeDuration = FMath::Max(Duration, 0.01f);
	ShakeTime = FMath::Max(ShakeTime, Duration);
}

FVector2D AVolchiyHero::GetCameraForwardGodot() const
{
	return FVector2D(-FMath::Sin(CameraYaw), -FMath::Cos(CameraYaw));
}

// ---------------------------------------------------------------------------
// Бой
// ---------------------------------------------------------------------------

bool AVolchiyHero::TryAttack()
{
	if (bDead || AttackCooldown > 0.0f || bAttackActive)
	{
		return false;
	}
	bAttackActive = true;
	AttackCooldown = Balance.AttackCooldown;
	AttackElapsed = 0.0f;
	bAttackHitDone = false;
	AimAttack();
	CurrentClip = NAME_None; // заставить UpdateAnimation перезапустить клип удара
	OnAttackStarted.Broadcast();
	return true;
}

void AVolchiyHero::AimAttack()
{
	const FVector2D CameraForward = GetCameraForwardGodot();
	float FaceYaw = FMath::Atan2(CameraForward.X, CameraForward.Y);

	if (const AActor* Target = CombatTarget.Get())
	{
		if (!bCombatTargetDead)
		{
			const FVector2D TargetXZ = GodotXZFromUe(Target->GetActorLocation());
			const FVector2D ToEnemy = TargetXZ - GetGodotXZ();
			const float Distance = ToEnemy.Size();
			if (Distance > 0.001f &&
				Distance <= Balance.AttackRange + Balance.AttackAimAssistRange)
			{
				const FVector2D Direction = ToEnemy / Distance;
				const float DotLimit = FMath::Cos(FMath::DegreesToRadians(Balance.AttackAimAssistAngleDeg));
				if (FVector2D::DotProduct(CameraForward, Direction) >= DotLimit)
				{
					FaceYaw = FMath::Atan2(Direction.X, Direction.Y);
				}
			}
		}
	}
	ActorYawGodot = FaceYaw;
	SetActorRotation(FRotator(0.0f, -FMath::RadiansToDegrees(FaceYaw), 0.0f));
}

void AVolchiyHero::ResolveHit()
{
	bool bHit = false;
	AActor* Target = CombatTarget.Get();
	if (Target && !bCombatTargetDead && Target->Implements<UVolchiyCombatTarget>() &&
		TargetInArc(Target))
	{
		const int32 Defense = IVolchiyCombatTarget::Execute_GetDefense(Target);
		const int32 Amount = FVolchiyBalance::Damage(Balance.WarriorAttack, Defense);
		IVolchiyCombatTarget::Execute_TakeDamageFrom(Target, Amount);
		OnAttackHit.Broadcast(Target, Amount);
		bHit = true;
	}
	if (!bHit)
	{
		OnAttackMissed.Broadcast();
	}
}

bool AVolchiyHero::TargetInArc(const AActor* Target) const
{
	const FVector TargetLocation = Target->GetActorLocation();
	const FVector2D TargetXZ = GodotXZFromUe(TargetLocation);
	const FVector2D ToTarget = TargetXZ - GetGodotXZ();
	const float Distance = ToTarget.Size();
	if (Distance > Balance.AttackRange)
	{
		return false;
	}
	const float VerticalDelta = FMath::Abs(ActorFeetZ(Target) - GetFeetLocation().Z) * CmToMeters;
	if (VerticalDelta > Balance.AttackVerticalTolerance)
	{
		return false;
	}
	if (Distance < 0.001f)
	{
		return true;
	}
	const FVector2D Facing(FMath::Sin(ActorYawGodot), FMath::Cos(ActorYawGodot));
	const FVector2D Direction = ToTarget / Distance;
	return FVector2D::DotProduct(Facing, Direction) >=
		   FMath::Cos(FMath::DegreesToRadians(Balance.AttackHalfArcDeg));
}

int32 AVolchiyHero::TakeDamageFrom_Implementation(int32 Amount)
{
	if (bDead || Amount <= 0)
	{
		return 0;
	}
	ApplyIncomingDamage(Amount);
	return Amount;
}

bool AVolchiyHero::IsDead_Implementation() { return bDead; }

int32 AVolchiyHero::GetDefense_Implementation() { return Balance.WarriorDefense; }

void AVolchiyHero::ApplyIncomingDamage(int32 Amount)
{
	if (bDead || Amount <= 0)
	{
		return;
	}
	Hp = FMath::Max(0, Hp - Amount);
	OnHealthChanged.Broadcast(Hp);
	OnDamaged.Broadcast(Amount, Hp);
	if (Hp <= 0)
	{
		bDead = true;
		bAttackActive = false;
		CurrentClip = NAME_None;
		UpdateAnimation();
		OnDied.Broadcast();
	}
	else
	{
		HurtLeft = HurtTime;
		CurrentClip = NAME_None; // клип Hurt перебивает покой и шаг
		UpdateAnimation();
	}
}

void AVolchiyHero::ResetState(int32 NewHp)
{
	bAttackActive = false;
	AttackCooldown = 0.0f;
	AttackElapsed = 0.0f;
	bAttackHitDone = false;
	bDead = false;
	Hp = FMath::Clamp(NewHp, 1, MaxHp);
	bMoving = false;
	bSprinting = false;
	HurtLeft = 0.0f;
	CurrentClip = NAME_None;
	UpdateAnimation();
	OnHealthChanged.Broadcast(Hp);
}

// ---------------------------------------------------------------------------
// Позиционирование
// ---------------------------------------------------------------------------

FVector2D AVolchiyHero::GetGodotXZ() const
{
	return GodotXZFromUe(GetActorLocation());
}

void AVolchiyHero::SetCombatTarget(AActor* Target)
{
	CombatTarget = Target;
	bCombatTargetDead = false;
}

void AVolchiyHero::SetGodotYaw(float YawRadians)
{
	ActorYawGodot = YawRadians;
	SetActorRotation(FRotator(0.0f, -FMath::RadiansToDegrees(ActorYawGodot), 0.0f));
}

void AVolchiyHero::DebugSetMove(float Forward, float Right)
{
	MoveForward = Forward;
	MoveRight = Right;
}

void AVolchiyHero::DebugSetSprint(bool bSprint)
{
	bSprintHeld = bSprint;
}

bool AVolchiyHero::DebugAttack()
{
	return TryAttack();
}

FVector AVolchiyHero::DebugHeadOffset() const
{
	if (!HeroMesh)
	{
		return FVector::ZeroVector;
	}
	return HeroMesh->GetBoneLocation(TEXT("head")) - GetActorLocation();
}

FVector AVolchiyHero::DebugFacingVector() const
{
	if (!HeroMesh)
	{
		return FVector::ZeroVector;
	}
	// Носок минус стопа: направление «взгляда» меша в мире.
	return HeroMesh->GetBoneLocation(TEXT("toe_L")) - HeroMesh->GetBoneLocation(TEXT("foot_L"));
}

FString AVolchiyHero::DebugState() const
{
	return FString::Printf(TEXT("moving=%d sprint=%d attack=%d hurt=%.2f clip=%s hp=%d dead=%d"),
						   bMoving ? 1 : 0, bSprinting ? 1 : 0, bAttackActive ? 1 : 0,
						   HurtLeft, *CurrentClip.ToString(), Hp, bDead ? 1 : 0);
}

void AVolchiyHero::PlaceAt(float GodotX, float GodotZ)
{
	FVector2D Point(GodotX, GodotZ);
	if (Terrain.IsValid())
	{
		// Разово на спавне/загрузке: не появиться внутри дерева (круги-подсказки).
		Point = Terrain->ResolvePositionGodot(Point, BodyRadius);
	}
	const float Height = Terrain.IsValid() ? Terrain->HeightAtGodot(Point.X, Point.Y) : 0.0f;
	SetActorUETransform(Point, Height);
}

FVector AVolchiyHero::GetFeetLocation() const
{
	const float HalfHeight = Capsule ? Capsule->GetScaledCapsuleHalfHeight() : CapsuleHalfHeight;
	return GetActorLocation() - FVector(0.0f, 0.0f, HalfHeight);
}

float AVolchiyHero::GetCurrentSpeed() const
{
	return GetVelocity().Size2D() * CmToMeters;
}

void AVolchiyHero::SetActorUETransform(const FVector2D& GodotXZ, float GodotY)
{
	// Начало координат актёра — центр капсулы; ступни ставим на godot-высоту.
	const float HalfHeight = Capsule ? Capsule->GetScaledCapsuleHalfHeight() : CapsuleHalfHeight;
	if (UCharacterMovementComponent* Move = GetCharacterMovement())
	{
		Move->StopMovementImmediately();
	}
	SetActorLocation(
		FVector(-GodotXZ.Y * MetersToCm, GodotXZ.X * MetersToCm, GodotY * MetersToCm + HalfHeight),
		false, nullptr, ETeleportType::TeleportPhysics);
}
