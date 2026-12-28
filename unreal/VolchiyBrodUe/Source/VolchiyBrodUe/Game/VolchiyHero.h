#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "Game/VolchiyBalance.h"
#include "Game/VolchiyCombat.h"

#include "VolchiyHero.generated.h"

class UCapsuleComponent;
class USceneComponent;
class USkeletalMeshComponent;
class UCameraComponent;
class UInputAction;
class UInputMappingContext;
class UAnimSequence;
class AVolchiyTerrain;

DECLARE_DYNAMIC_MULTICAST_DELEGATE(FVolchiyAttackEvent);
DECLARE_DYNAMIC_MULTICAST_DELEGATE_TwoParams(FVolchiyAttackHitEvent, AActor*, Target, int32, Amount);
DECLARE_DYNAMIC_MULTICAST_DELEGATE_TwoParams(FVolchiyDamagedEvent, int32, Amount, int32, RemainingHp);
DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FVolchiyHealthEvent, int32, Hp);

/**
 * Воин от третьего лица — порт godot/scripts/player.gd + camera_rig.gd.
 *
 * Герой — `ACharacter` с `UCharacterMovementComponent`: гравитация, разгон,
 * склоны/шаги и реальные столкновения (этап 8 «физика»). Прежний кинематический
 * расчёт (resolve_position + height_at) убран — движок сам скользит вдоль
 * препятствий и ставит капсулу на рельеф. Скорости и доворот сохранены из
 * balance.json, чтобы ощущение управления осталось узнаваемым.
 *
 * Координаты: внутри — «godot-пространство» в метрах (X = godot x, Z = godot z,
 * высота = низ капсулы/ступни). Наружу актёр ставится отображением X_ue = -godot z,
 * Y_ue = godot x, Z_ue = высота (сантиметры); начало координат актёра — центр капсулы,
 * поэтому ступни — это GetFeetLocation().
 */
UCLASS()
class VOLCHIYBRODUE_API AVolchiyHero : public ACharacter, public IVolchiyCombatTarget
{
	GENERATED_BODY()

public:
	AVolchiyHero();

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void SetupPlayerInputComponent(UInputComponent* PlayerInputComponent) override;
	virtual void NotifyControllerChanged() override;

	// --- события (порт сигналов player.gd) ---
	UPROPERTY(BlueprintAssignable, Category = "Volchiy") FVolchiyAttackEvent OnAttackStarted;
	UPROPERTY(BlueprintAssignable, Category = "Volchiy") FVolchiyAttackHitEvent OnAttackHit;
	UPROPERTY(BlueprintAssignable, Category = "Volchiy") FVolchiyAttackEvent OnAttackMissed;
	UPROPERTY(BlueprintAssignable, Category = "Volchiy") FVolchiyDamagedEvent OnDamaged;
	UPROPERTY(BlueprintAssignable, Category = "Volchiy") FVolchiyAttackEvent OnDied;
	UPROPERTY(BlueprintAssignable, Category = "Volchiy") FVolchiyHealthEvent OnHealthChanged;

	// --- игрок ---
	UPROPERTY(BlueprintReadOnly, Category = "Volchiy") int32 MaxHp = 100;
	UPROPERTY(BlueprintReadOnly, Category = "Volchiy") int32 Hp = 100;
	UPROPERTY(BlueprintReadOnly, Category = "Volchiy") bool bDead = false;

	/** Здоровье как доля 0..1 (для HUD). */
	UFUNCTION(BlueprintPure, Category = "Volchiy") float GetHealthFraction() const
	{
		return MaxHp > 0 ? static_cast<float>(Hp) / static_cast<float>(MaxHp) : 0.0f;
	}

	/** Попытка удара. true — удар начался (порт player.gd:try_attack). */
	UFUNCTION(BlueprintCallable, Category = "Volchiy") bool TryAttack();

	/** Получить урон (порт player.gd:take_damage). */
	UFUNCTION(BlueprintCallable, Category = "Volchiy") void ApplyIncomingDamage(int32 Amount);

	// IVolchiyCombatTarget
	virtual int32 TakeDamageFrom_Implementation(int32 Amount) override;
	virtual bool IsDead_Implementation() override;
	virtual int32 GetDefense_Implementation() override;

	/** Сброс в живое состояние с заданным здоровьем (новый поход/загрузка). */
	UFUNCTION(BlueprintCallable, Category = "Volchiy") void ResetState(int32 NewHp);

	/** Поставить героя в точку XZ (координаты Godot, метры) с учётом препятствий. */
	UFUNCTION(BlueprintCallable, Category = "Volchiy") void PlaceAt(float GodotX, float GodotZ);

	/** Задать разворот героя (godot rotation.y, радианы) и применить к актору. */
	UFUNCTION(BlueprintCallable, Category = "Volchiy") void SetGodotYaw(float YawRadians);

	/** Противник (волк). Ставит GameMode/этап волка. */
	UFUNCTION(BlueprintCallable, Category = "Volchiy") void SetCombatTarget(AActor* Target);

	// --- тестовый доступ (паритетные проверки UE <-> Godot) ---
	/** Задать виртуальный ввод движения (эмуляция WASD). */
	UFUNCTION(BlueprintCallable, Category = "Volchiy|Debug") void DebugSetMove(float Forward, float Right);
	/** Задать удержание спринта. */
	UFUNCTION(BlueprintCallable, Category = "Volchiy|Debug") void DebugSetSprint(bool bSprint);
	/** Эмуляция нажатия удара. */
	UFUNCTION(BlueprintCallable, Category = "Volchiy|Debug") bool DebugAttack();
	/** Текущее состояние для проверок: [moving, sprinting, attack_active, clip]. */
	UFUNCTION(BlueprintCallable, Category = "Volchiy|Debug") FString DebugState() const;

	/** Смещение кости головы от корня актора (UE, см) — для проверки ориентации меша. */
	UFUNCTION(BlueprintCallable, Category = "Volchiy|Debug") FVector DebugHeadOffset() const;

	/** Куда смотрит меш: носок минус стопа (мировые координаты, см). */
	UFUNCTION(BlueprintCallable, Category = "Volchiy|Debug") FVector DebugFacingVector() const;

	/** Сообщить, что цель мертва (godot: enemy.get("dead")). */
	UFUNCTION(BlueprintCallable, Category = "Volchiy") void SetCombatTargetDead(bool bIsDead) { bCombatTargetDead = bIsDead; }

	// --- камера ---
	UFUNCTION(BlueprintPure, Category = "Volchiy|Camera") float GetCameraYaw() const { return CameraYaw; }
	UFUNCTION(BlueprintCallable, Category = "Volchiy|Camera") void SetCameraYaw(float Value);
	UFUNCTION(BlueprintPure, Category = "Volchiy|Camera") float GetCameraPitchDeg() const { return CameraPitchDeg; }
	UFUNCTION(BlueprintCallable, Category = "Volchiy|Camera") void SetCameraPitchDeg(float Value);
	UFUNCTION(BlueprintPure, Category = "Volchiy|Camera") float GetCameraDistance() const { return CameraDistance; }
	UFUNCTION(BlueprintCallable, Category = "Volchiy|Camera") void SetCameraDistance(float Value);
	UFUNCTION(BlueprintCallable, Category = "Volchiy|Camera") void ResetView();
	UFUNCTION(BlueprintCallable, Category = "Volchiy|Camera") void ShakeCamera(float Strength, float Duration);

	/** Горизонтальное направление взгляда камеры в godot-пространстве (порт camera_rig.get_forward). */
	FVector2D GetCameraForwardGodot() const;

	/** Координаты героя в godot-пространстве (X = x, Y = z), метры. */
	UFUNCTION(BlueprintPure, Category = "Volchiy") FVector2D GetGodotXZ() const;

	// --- константы камеры (camera_rig.gd) ---
	UPROPERTY(EditAnywhere, Category = "Volchiy|Camera") float LookSensitivityX = 0.0026f;
	UPROPERTY(EditAnywhere, Category = "Volchiy|Camera") float LookSensitivityY = 0.0019f;
	UPROPERTY(EditAnywhere, Category = "Volchiy|Camera") float PitchMinDeg = -10.0f;
	UPROPERTY(EditAnywhere, Category = "Volchiy|Camera") float PitchMaxDeg = 62.0f;
	UPROPERTY(EditAnywhere, Category = "Volchiy|Camera") float PitchDefaultDeg = 16.0f;
	UPROPERTY(EditAnywhere, Category = "Volchiy|Camera") float DistanceMin = 3.6f;
	UPROPERTY(EditAnywhere, Category = "Volchiy|Camera") float DistanceMax = 10.5f;
	UPROPERTY(EditAnywhere, Category = "Volchiy|Camera") float DistanceDefault = 7.4f;
	UPROPERTY(EditAnywhere, Category = "Volchiy|Camera") float ZoomStep = 0.65f;
	UPROPERTY(EditAnywhere, Category = "Volchiy|Camera") float TargetHeight = 1.55f;
	UPROPERTY(EditAnywhere, Category = "Volchiy|Camera") float LookTargetRise = 0.15f;
	UPROPERTY(EditAnywhere, Category = "Volchiy|Camera") float CameraFov = 62.0f;
	UPROPERTY(EditAnywhere, Category = "Volchiy|Camera") float GroundClearance = 0.45f;
	UPROPERTY(EditAnywhere, Category = "Volchiy|Camera") float ShakeFreq = 38.0f;

	/** Радиус тела (godot BODY_RADIUS). */
	UPROPERTY(EditAnywhere, Category = "Volchiy") float BodyRadius = 0.4f;
	/** Скорость доворота к направлению движения (godot TURN_RATE). */
	UPROPERTY(EditAnywhere, Category = "Volchiy") float TurnRate = 11.0f;

	// --- физика движения (этап 8, параметры CharacterMovement) ---
	/** Разгон ходьбы, см/с² (чем больше — тем «резче» старт). */
	UPROPERTY(EditAnywhere, Category = "Volchiy|Move") float MoveAcceleration = 4000.0f;
	/** Торможение ходьбы, см/с². */
	UPROPERTY(EditAnywhere, Category = "Volchiy|Move") float MoveBrakeDeceleration = 4000.0f;
	/** Трение стоя на земле. */
	UPROPERTY(EditAnywhere, Category = "Volchiy|Move") float MoveGroundFriction = 8.0f;
	/** Максимальная высота шага, см (склоны/уступы). */
	UPROPERTY(EditAnywhere, Category = "Volchiy|Move") float MoveStepHeight = 45.0f;
	/** Максимально проходимый уклон, градусы. */
	UPROPERTY(EditAnywhere, Category = "Volchiy|Move") float MoveWalkableFloorAngle = 46.0f;
	/** Полувысота капсулы, см (полная высота — 176). */
	UPROPERTY(EditAnywhere, Category = "Volchiy|Move") float CapsuleHalfHeight = 88.0f;
	/** Радиус капсулы, см. */
	UPROPERTY(EditAnywhere, Category = "Volchiy|Move") float CapsuleRadius = 40.0f;
	/** Длительность отдачи после урона (godot HURT_TIME). */
	UPROPERTY(EditAnywhere, Category = "Volchiy") float HurtTime = 0.4f;
	/** Минимальная дистанция до живого волка (godot WOLF_MIN_DISTANCE). */
	UPROPERTY(EditAnywhere, Category = "Volchiy") float WolfMinDistance = 0.95f;
	/** Доворот меша вокруг Z: у меша пайплайна «перёд» — +godot z (см. журнал). */
	UPROPERTY(EditAnywhere, Category = "Volchiy") float MeshYawOffsetDeg = -90.0f;

	USkeletalMeshComponent* GetHeroMesh() const { return HeroMesh; }
	UCameraComponent* GetFollowCamera() const { return FollowCamera; }

	/** Положение ступней (низ капсулы) в мировых координатах UE (см). */
	UFUNCTION(BlueprintPure, Category = "Volchiy") FVector GetFeetLocation() const;

	/** Скорость ходьбы/спринта задаётся CharacterMovement по balance.json. */
	UFUNCTION(BlueprintPure, Category = "Volchiy") float GetCurrentSpeed() const;

private:
	UPROPERTY(VisibleAnywhere, Category = "Volchiy") TObjectPtr<UCapsuleComponent> Capsule;
	UPROPERTY(VisibleAnywhere, Category = "Volchiy") TObjectPtr<USkeletalMeshComponent> HeroMesh;
	UPROPERTY(VisibleAnywhere, Category = "Volchiy") TObjectPtr<UCameraComponent> FollowCamera;

	// Enhanced Input (создаётся в рантайме, без ассетов).
	UPROPERTY(Transient) TObjectPtr<UInputMappingContext> MappingContext;
	UPROPERTY(Transient) TObjectPtr<UInputAction> MoveForwardAction;
	UPROPERTY(Transient) TObjectPtr<UInputAction> MoveRightAction;
	UPROPERTY(Transient) TObjectPtr<UInputAction> LookYawAction;
	UPROPERTY(Transient) TObjectPtr<UInputAction> LookPitchAction;
	UPROPERTY(Transient) TObjectPtr<UInputAction> SprintAction;
	UPROPERTY(Transient) TObjectPtr<UInputAction> AttackAction;
	UPROPERTY(Transient) TObjectPtr<UInputAction> ZoomAction;

	UPROPERTY(Transient) TMap<FName, TObjectPtr<UAnimSequence>> Clips;

	FVolchiyBalance Balance;

	// Камера.
	float CameraYaw = 0.0f;         // радианы, godot-конвенция (0 = взгляд на север, -Z)
	float CameraPitchDeg = 16.0f;
	float CameraDistance = 7.4f;
	float ShakeTime = 0.0f;
	float ShakeDuration = 0.0f;
	float ShakeStrength = 0.0f;
	float ShakePhase = 0.0f;

	// Движение/бой.
	float MoveForward = 0.0f;
	float MoveRight = 0.0f;
	bool bSprintHeld = false;
	bool bMoving = false;
	bool bSprinting = false;
	float ActorYawGodot = 0.0f;     // текущий разворот героя (godot rotation.y), радианы
	float HurtLeft = 0.0f;

	float AttackCooldown = 0.0f;
	bool bAttackActive = false;
	float AttackElapsed = 0.0f;
	bool bAttackHitDone = false;

	TWeakObjectPtr<AActor> CombatTarget;
	bool bCombatTargetDead = false;

	TWeakObjectPtr<AVolchiyTerrain> Terrain;
	FName CurrentClip = NAME_None;

	void EnsureInputObjects();
	void AddMappingContext();
	void LoadClips();

	void Advance(float DeltaSeconds);
	void ApplyMovement(float DeltaSeconds);
	void UpdateAnimation();
	void UpdateCamera(float DeltaSeconds);
	void AimAttack();
	void ResolveHit();
	bool TargetInArc(const AActor* Target) const;

	void OnMoveForward(const struct FInputActionValue& Value);
	void OnMoveForwardStop(const struct FInputActionValue& Value);
	void OnMoveRight(const struct FInputActionValue& Value);
	void OnMoveRightStop(const struct FInputActionValue& Value);
	void OnLookYaw(const struct FInputActionValue& Value);
	void OnLookPitch(const struct FInputActionValue& Value);
	void OnSprintStart(const struct FInputActionValue& Value);
	void OnSprintStop(const struct FInputActionValue& Value);
	void OnAttack(const struct FInputActionValue& Value);
	void OnZoom(const struct FInputActionValue& Value);

	void PlayClip(FName Name, bool bLoop);
	void SetActorUETransform(const FVector2D& GodotXZ, float GodotY);
};
