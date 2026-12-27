#pragma once

#include "CoreMinimal.h"
#include "UObject/Object.h"

#include "VolchiyAudio.generated.h"

class UAudioComponent;
class USoundBase;
class AActor;

/** Описание события: шина, варианты, разброс повтора (порт CUE_DEFS). */
USTRUCT()
struct FVolchiyCueDef
{
	GENERATED_BODY()

	UPROPERTY() FName Bus = TEXT("SFX");
	UPROPERTY() TArray<TObjectPtr<USoundBase>> Sounds;
	UPROPERTY() float PitchJitter = 0.0f;  // ± pitch (множитель 1±pitch)
	UPROPERTY() float VolumeJitterDb = 0.0f; // ± дБ
};

/**
 * Звуковой режиссёр (порт `audio_director.gd`).
 *
 * В Godot шины — Master/Music/SFX/Ambience/UI, громкость = slider², событие играет
 * свободный плеер из пула (6 боевых, 2 UI), вариант не повторяет предыдущий, у
 * боевых повторов небольшой разброс pitch/volume, петель и UI разброс не касается.
 *
 * В UE тот же граф шин заменён «логическими шинами»: у каждой шины своя громкость
 * (slider²), а звук играется с `VolumeMultiplier = MasterGain × BusGain × jitter`.
 * Для этого среза это поведенчески эквивалентно (ducking/эффектов нет), а шины
 * остаются доступны меню паузы. Плееры — компоненты с `bIsUISound`, поэтому, как и
 * в Godot, звук продолжает играть при паузе.
 */
UCLASS()
class VOLCHIYBRODUE_API UVolchiyAudioDirector : public UObject
{
	GENERATED_BODY()

public:
	virtual UWorld* GetWorld() const override;

	/** Создать шины, плееры и загрузить клипы. Owner — актор, на котором живут плееры. */
	void Init(AActor* InOwner, UObject* WorldContext);

	/** Проиграть событие. false — неизвестное событие, нет файлов или все плееры пула заняты. */
	UFUNCTION(BlueprintCallable, Category = "Volchiy|Audio")
	bool PlayCue(const FString& CueName);

	/** Ползунок шины 0..1. */
	UFUNCTION(BlueprintCallable, Category = "Volchiy|Audio")
	void SetBusSlider(FName BusName, float Value);

	UFUNCTION(BlueprintPure, Category = "Volchiy|Audio")
	float GetBusSlider(FName BusName) const;

	/** Линейный коэффициент (slider²) шины. */
	UFUNCTION(BlueprintPure, Category = "Volchiy|Audio")
	float GetBusGain(FName BusName) const;

	/** Заводские значения всех шин. */
	UFUNCTION(BlueprintCallable, Category = "Volchiy|Audio")
	void ResetSliders();

	// --- тестовый доступ ---
	UFUNCTION(BlueprintCallable, Category = "Volchiy|Audio|Debug") int32 DebugCueVariants(const FString& CueName) const;
	UFUNCTION(BlueprintCallable, Category = "Volchiy|Audio|Debug") int32 DebugActiveSfx() const;
	UFUNCTION(BlueprintCallable, Category = "Volchiy|Audio|Debug") FString DebugBusState() const;
	/** Сколько раз событие реально пошло в плеер (для проверок лимита пула). */
	UFUNCTION(BlueprintCallable, Category = "Volchiy|Audio|Debug") int32 DebugPlayedCount(const FString& CueName) const;
	UFUNCTION(BlueprintCallable, Category = "Volchiy|Audio|Debug") void DebugPlayLoops();
	UFUNCTION(BlueprintCallable, Category = "Volchiy|Audio|Debug") bool DebugLoopPlaying(FName Which) const;

	static const TArray<FName>& BusNames();
	static const TArray<FName>& ChildBuses();

private:
	UPROPERTY(Transient) TObjectPtr<AActor> Owner;
	UPROPERTY(Transient) TMap<FName, FVolchiyCueDef> Cues;
	UPROPERTY(Transient) TArray<TObjectPtr<UAudioComponent>> SfxPlayers;
	UPROPERTY(Transient) TArray<TObjectPtr<UAudioComponent>> UiPlayers;
	UPROPERTY(Transient) TObjectPtr<UAudioComponent> MusicPlayer;
	UPROPERTY(Transient) TObjectPtr<UAudioComponent> AmbiencePlayer;
	UPROPERTY(Transient) TObjectPtr<USoundBase> MusicStream;
	UPROPERTY(Transient) TObjectPtr<USoundBase> AmbienceStream;

	TMap<FName, float> Sliders;
	TMap<FName, int32> LastVariant;
	TMap<FName, int32> PlayedCounts;
	bool bReady = false;

	static constexpr int32 MaxSfxOneshots = 6;
	static constexpr int32 MaxUiOneshots = 2;

	void EnsureBuses();
	void LoadStreams();
	void StartLoops();
	void ApplyLoopVolumes();
	UAudioComponent* MakePlayer(const FString& Name);
	USoundBase* LoadSound(const FString& FileName) const;
	static FString SoundPath(const FString& FileName);
	int32 PickVariant(const FName& Cue, int32 Count);
};
