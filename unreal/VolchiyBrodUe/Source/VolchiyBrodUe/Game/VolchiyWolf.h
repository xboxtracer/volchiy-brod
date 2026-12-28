#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "Game/VolchiyBalance.h"
#include "Game/VolchiyCombat.h"

#include "VolchiyWolf.generated.h"

class UCapsuleComponent;
class USceneComponent;
class USkeletalMeshComponent;
class UMaterialInterface;
class UAnimSequence;
class AVolchiyTerrain;

DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FVolchiyWolfStateEvent, FName, State);
DECLARE_DYNAMIC_MULTICAST_DELEGATE(FVolchiyWolfEvent);
DECLARE_DYNAMIC_MULTICAST_DELEGATE_TwoParams(FVolchiyWolfDamagedEvent, int32, Amount, int32, RemainingHp);
DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FVolchiyWolfHitEvent, int32, Amount);
DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FVolchiyWolfHealthEvent, int32, Hp);

/**
 * Один волк: покой → агрессия → преследование → замах → удар → восстановление → смерть.
 * Порт godot/scripts/wolf.gd. Движение — через `UCharacterMovementComponent`
 * (`ACharacter`, этап 8 «физика»): скольжение вдоль препятствий делает движок,
 * стоп-дистанция 1,9 м и скорость 4,8 м/с сохранены из balance.json.
 */
UCLASS()
class VOLCHIYBRODUE_API AVolchiyWolf : public ACharacter, public IVolchiyCombatTarget
{
	GENERATED_BODY()

public:
	AVolchiyWolf();

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;

	// --- события (порт сигналов wolf.gd) ---
	UPROPERTY(BlueprintAssignable, Category = "Volchiy") FVolchiyWolfStateEvent OnStateChanged;
	UPROPERTY(BlueprintAssignable, Category = "Volchiy") FVolchiyWolfEvent OnAggro;
	UPROPERTY(BlueprintAssignable, Category = "Volchiy") FVolchiyWolfDamagedEvent OnDamaged;
	UPROPERTY(BlueprintAssignable, Category = "Volchiy") FVolchiyWolfHitEvent OnAttackHit;
	UPROPERTY(BlueprintAssignable, Category = "Volchiy") FVolchiyWolfEvent OnAttackMissed;
	UPROPERTY(BlueprintAssignable, Category = "Volchiy") FVolchiyWolfEvent OnAttackStarted;
	UPROPERTY(BlueprintAssignable, Category = "Volchiy") FVolchiyWolfEvent OnDied;
	UPROPERTY(BlueprintAssignable, Category = "Volchiy") FVolchiyWolfHealthEvent OnHealthChanged;

	UPROPERTY(BlueprintReadOnly, Category = "Volchiy") int32 MaxHp = 60;
	UPROPERTY(BlueprintReadOnly, Category = "Volchiy") int32 Hp = 60;
	UPROPERTY(BlueprintReadOnly, Category = "Volchiy") bool bDead = false;
	/** idle | chase | windup | recover | dead */
	UPROPERTY(BlueprintReadOnly, Category = "Volchiy") FName State = TEXT("idle");
	/** Стартовая точка волка из world.json (координаты Godot, метры). */
	UPROPERTY(VisibleAnywhere, Category = "Volchiy") FVector2D StartGodot = FVector2D::ZeroVector;

	UFUNCTION(BlueprintCallable, Category = "Volchiy") void SetTarget(AActor* Target);
	UFUNCTION(BlueprintCallable, Category = "Volchiy") AActor* GetTarget() const { return Target.Get(); }

	/** Поставить волка в точку Godot (метры) с учётом препятствий. */
	UFUNCTION(BlueprintCallable, Category = "Volchiy") void PlaceAt(float GodotX, float GodotZ);

	/** Точка старта из world.json, как её принял волк (координаты Godot, метры). */
	UFUNCTION(BlueprintCallable, Category = "Volchiy|Debug")
	FVector2D DebugStartGodot() const { return StartGodot; }

	/** Координаты волка в godot-пространстве (X = x, Y = z), метры. */
	UFUNCTION(BlueprintPure, Category = "Volchiy")
	FVector2D GetGodotXZ() const { return OwnGodotXZ(); }

	/** Полный сброс к сохранённому состоянию: позиция, HP, alive/dead. */
	UFUNCTION(BlueprintCallable, Category = "Volchiy") void ResetState(float GodotX, float GodotZ, int32 NewHp, bool bAlive);

	// IVolchiyCombatTarget
	virtual int32 TakeDamageFrom_Implementation(int32 Amount) override;
	virtual bool IsDead_Implementation() override;
	virtual int32 GetDefense_Implementation() override;

	/** Для проверок: строка состояния. */
	UFUNCTION(BlueprintCallable, Category = "Volchiy|Debug") FString DebugState() const;

	/** Смещение кости головы от корня актора (UE, см) — для проверки ориентации меша. */
	UFUNCTION(BlueprintCallable, Category = "Volchiy|Debug") FVector DebugHeadOffset() const;

	/** Куда смотрит меш: голова минус хвост (мировые координаты, см). */
	UFUNCTION(BlueprintCallable, Category = "Volchiy|Debug") FVector DebugFacingVector() const;

	/** Текущий доворот меша (градусы). */
	UFUNCTION(BlueprintCallable, Category = "Volchiy|Debug") float DebugMeshYawOffset() const { return MeshYawOffsetDeg; }

	/** Задать доворот меша (градусы) и применить. */
	UFUNCTION(BlueprintCallable, Category = "Volchiy|Debug") void DebugSetMeshYawOffset(float Degrees);

	// --- константы wolf.gd ---
	UPROPERTY(EditAnywhere, Category = "Volchiy") float BodyRadius = 0.45f;
	UPROPERTY(EditAnywhere, Category = "Volchiy") float TurnRate = 8.0f;
	UPROPERTY(EditAnywhere, Category = "Volchiy") float FlashTime = 0.16f;
	UPROPERTY(EditAnywhere, Category = "Volchiy") float HurtTime = 0.4f;
	UPROPERTY(EditAnywhere, Category = "Volchiy") float MinSeparation = 1.15f;

	/** Материал вспышки при уроне (материальный overlay). Пусто — вспышки нет. */
	UPROPERTY(EditAnywhere, Category = "Volchiy") TObjectPtr<UMaterialInterface> FlashMaterial;

	/** Доворот меша вокруг Z (ориентация модели волка). */
	UPROPERTY(EditAnywhere, Category = "Volchiy") float MeshYawOffsetDeg = -90.0f;

	UCapsuleComponent* GetCapsule() const { return Capsule; }
	USkeletalMeshComponent* GetWolfMesh() const { return WolfMesh; }

	/** Положение ступней (низ капсулы) в мировых координатах UE (см). */
	UFUNCTION(BlueprintPure, Category = "Volchiy") FVector GetFeetLocation() const;

	/** Горизонтальная скорость, м/с (для проверок). */
	UFUNCTION(BlueprintPure, Category = "Volchiy") float GetCurrentSpeed() const;

private:
	UPROPERTY(VisibleAnywhere, Category = "Volchiy") TObjectPtr<UCapsuleComponent> Capsule;
	UPROPERTY(VisibleAnywhere, Category = "Volchiy") TObjectPtr<USkeletalMeshComponent> WolfMesh;

	UPROPERTY(Transient) TMap<FName, TObjectPtr<UAnimSequence>> Clips;

	FVolchiyBalance Balance;

	TWeakObjectPtr<AActor> Target;
	TWeakObjectPtr<AVolchiyTerrain> Terrain;

	float StateTime = 0.0f;
	float AttackCooldown = 0.0f;
	float HurtLeft = 0.0f;
	float FlashLeft = 0.0f;
	bool bMoving = false;
	float ActorYawGodot = 0.0f;
	FName CurrentClip = NAME_None;

	void LoadClips();
	void Step(float DeltaSeconds);
	void Chase(float DeltaSeconds, const FVector2D& ToTarget, float Distance);
	void FaceTarget(float DeltaSeconds, const FVector2D& ToTarget);
	void Strike();
	void SetState(FName NewState);
	void UpdateAnimation();
	void UpdateFlash(float DeltaSeconds);
	void PlayClip(FName Name, bool bLoop);
	bool IsTargetDead() const;
	FVector2D TargetGodotXZ() const;
	FVector2D OwnGodotXZ() const;
	void SetActorUETransform(const FVector2D& GodotXZ, float GodotY);
};
