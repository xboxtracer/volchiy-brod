#include "Game/VolchiyAudio.h"

#include "Components/AudioComponent.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundBase.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
	/** Разброс в дБ → множитель громкости. */
	float DbToGain(float Db)
	{
		return FMath::Pow(10.0f, Db / 20.0f);
	}

	/** «swing_1» → «/Game/Audio/swing_1.swing_1». */
	const TCHAR* AudioRoot = TEXT("/Game/Audio");
}

const TArray<FName>& UVolchiyAudioDirector::BusNames()
{
	static const TArray<FName> Names = {TEXT("Master"), TEXT("Music"), TEXT("SFX"),
										TEXT("Ambience"), TEXT("UI")};
	return Names;
}

const TArray<FName>& UVolchiyAudioDirector::ChildBuses()
{
	static const TArray<FName> Names = {TEXT("Music"), TEXT("SFX"), TEXT("Ambience"), TEXT("UI")};
	return Names;
}

UWorld* UVolchiyAudioDirector::GetWorld() const
{
	return Owner ? Owner->GetWorld() : nullptr;
}

FString UVolchiyAudioDirector::SoundPath(const FString& FileName)
{
	return FString::Printf(TEXT("%s/%s.%s"), AudioRoot, *FileName, *FileName);
}

UAudioComponent* UVolchiyAudioDirector::MakePlayer(const FString& Name)
{
	if (!Owner)
	{
		return nullptr;
	}
	UAudioComponent* Component = NewObject<UAudioComponent>(Owner, *Name);
	if (!Component)
	{
		return nullptr;
	}
	Component->bAutoDestroy = false;
	Component->bStopWhenOwnerDestroyed = true;
	Component->bAllowSpatialization = false;
	Component->bOverrideAttenuation = false;
	// Порт повёдения Godot: звук не встаёт на паузу вместе с деревом.
	Component->bIsUISound = true;
	if (USceneComponent* RootComponent = Owner->GetRootComponent())
	{
		Component->SetupAttachment(RootComponent);
	}
	Component->RegisterComponent();
	return Component;
}

void UVolchiyAudioDirector::EnsureBuses()
{
	if (bReady)
	{
		return;
	}
	bReady = true;

	Sliders.Add(TEXT("Master"), 1.0f);
	Sliders.Add(TEXT("Music"), 0.8f);
	Sliders.Add(TEXT("SFX"), 1.0f);
	Sliders.Add(TEXT("Ambience"), 0.85f);
	Sliders.Add(TEXT("UI"), 0.9f);
}

USoundBase* UVolchiyAudioDirector::LoadSound(const FString& FileName) const
{
	const FString Path = SoundPath(FileName);
	USoundBase* Sound = LoadObject<USoundBase>(nullptr, *Path);
	if (!Sound)
	{
		UE_LOG(LogTemp, Warning, TEXT("[Volchiy audio] клип не найден: %s"), *Path);
	}
	return Sound;
}

void UVolchiyAudioDirector::LoadStreams()
{
	// files — варианты одного события; bus — шина; pitch/volume_db — разброс повтора.
	auto AddCue = [this](const TCHAR* Name, const TCHAR* Bus, std::initializer_list<const TCHAR*> Files,
						 float PitchJitter, float VolumeDb)
	{
		FVolchiyCueDef Def;
		Def.Bus = Bus;
		Def.PitchJitter = PitchJitter;
		Def.VolumeJitterDb = VolumeDb;
		for (const TCHAR* File : Files)
		{
			if (USoundBase* Sound = LoadSound(File))
			{
				Def.Sounds.Add(Sound);
			}
		}
		Cues.Add(FName(Name), MoveTemp(Def));
	};

	AddCue(TEXT("swing"), TEXT("SFX"), {TEXT("swing_1"), TEXT("swing_2"), TEXT("swing_3")}, 0.07f, 1.5f);
	AddCue(TEXT("hit"), TEXT("SFX"), {TEXT("hit_1"), TEXT("hit_2"), TEXT("hit_3")}, 0.05f, 1.0f);
	AddCue(TEXT("wolf_growl"), TEXT("SFX"), {TEXT("wolf_growl_1"), TEXT("wolf_growl_2")}, 0.04f, 1.0f);
	AddCue(TEXT("wolf_hurt"), TEXT("SFX"), {TEXT("wolf_hurt_1"), TEXT("wolf_hurt_2")}, 0.05f, 1.0f);
	AddCue(TEXT("wolf_death"), TEXT("SFX"), {TEXT("wolf_death_1")}, 0.0f, 0.0f);
	AddCue(TEXT("player_hurt"), TEXT("SFX"), {TEXT("player_hurt_1"), TEXT("player_hurt_2")}, 0.04f, 1.0f);
	AddCue(TEXT("victory"), TEXT("UI"), {TEXT("victory_1")}, 0.0f, 0.0f);
	AddCue(TEXT("defeat"), TEXT("UI"), {TEXT("defeat_1")}, 0.0f, 0.0f);
	AddCue(TEXT("ui_click"), TEXT("UI"), {TEXT("ui_click_1")}, 0.0f, 0.0f);
	AddCue(TEXT("ui_confirm"), TEXT("UI"), {TEXT("ui_confirm_1")}, 0.0f, 0.0f);
	AddCue(TEXT("ui_deny"), TEXT("UI"), {TEXT("ui_deny_1")}, 0.0f, 0.0f);

	MusicStream = LoadSound(TEXT("music"));
	AmbienceStream = LoadSound(TEXT("wind"));
}

void UVolchiyAudioDirector::StartLoops()
{
	if (MusicPlayer && MusicStream)
	{
		MusicPlayer->SetSound(MusicStream);
		MusicPlayer->Play();
	}
	if (AmbiencePlayer && AmbienceStream)
	{
		AmbiencePlayer->SetSound(AmbienceStream);
		AmbiencePlayer->Play();
	}
	ApplyLoopVolumes();
}

void UVolchiyAudioDirector::ApplyLoopVolumes()
{
	if (MusicPlayer)
	{
		MusicPlayer->SetVolumeMultiplier(GetBusGain(TEXT("Master")) * GetBusGain(TEXT("Music")));
	}
	if (AmbiencePlayer)
	{
		AmbiencePlayer->SetVolumeMultiplier(GetBusGain(TEXT("Master")) * GetBusGain(TEXT("Ambience")));
	}
}

void UVolchiyAudioDirector::Init(AActor* InOwner, UObject* WorldContext)
{
	Owner = InOwner;
	EnsureBuses();

	if (Owner)
	{
		MusicPlayer = MakePlayer(TEXT("MusicPlayer"));
		AmbiencePlayer = MakePlayer(TEXT("AmbiencePlayer"));
		for (int32 Index = 0; Index < MaxSfxOneshots; ++Index)
		{
			SfxPlayers.Add(MakePlayer(FString::Printf(TEXT("SfxPlayer%d"), Index + 1)));
		}
		for (int32 Index = 0; Index < MaxUiOneshots; ++Index)
		{
			UiPlayers.Add(MakePlayer(FString::Printf(TEXT("UiPlayer%d"), Index + 1)));
		}
	}

	LoadStreams();
	StartLoops();

	UE_LOG(LogTemp, Display, TEXT("[Volchiy audio] готово: %d событий, шины Master/Music/SFX/Ambience/UI"),
		   Cues.Num());
}

void UVolchiyAudioDirector::SetBusSlider(FName BusName, float Value)
{
	if (!BusNames().Contains(BusName))
	{
		return;
	}
	const float Clamped = FMath::Clamp(Value, 0.0f, 1.0f);
	Sliders.Add(BusName, Clamped);
	ApplyLoopVolumes();
}

float UVolchiyAudioDirector::GetBusSlider(FName BusName) const
{
	const float* Found = Sliders.Find(BusName);
	return Found ? *Found : 1.0f;
}

float UVolchiyAudioDirector::GetBusGain(FName BusName) const
{
	const float Slider = GetBusSlider(BusName);
	return Slider * Slider;
}

void UVolchiyAudioDirector::ResetSliders()
{
	Sliders.Empty();
	Sliders.Add(TEXT("Master"), 1.0f);
	Sliders.Add(TEXT("Music"), 0.8f);
	Sliders.Add(TEXT("SFX"), 1.0f);
	Sliders.Add(TEXT("Ambience"), 0.85f);
	Sliders.Add(TEXT("UI"), 0.9f);
	ApplyLoopVolumes();
}

int32 UVolchiyAudioDirector::PickVariant(const FName& Cue, int32 Count)
{
	// Порт audio_director.gd:_pick_variant — вариант не повторяет предыдущий.
	if (Count <= 1)
	{
		return 0;
	}
	const int32 Last = LastVariant.FindRef(Cue);
	int32 Candidate = FMath::RandRange(0, Count - 2);
	if (Candidate >= Last)
	{
		Candidate += 1;
	}
	LastVariant.Add(Cue, Candidate);
	return Candidate;
}

bool UVolchiyAudioDirector::PlayCue(const FString& CueName)
{
	const FName Cue(*CueName);
	const FVolchiyCueDef* Def = Cues.Find(Cue);
	if (!Def || Def->Sounds.Num() == 0)
	{
		return false;
	}

	const bool bUi = Def->Bus == TEXT("UI");
	TArray<TObjectPtr<UAudioComponent>>& Pool = bUi ? UiPlayers : SfxPlayers;
	UAudioComponent* Player = nullptr;
	for (const TObjectPtr<UAudioComponent>& Candidate : Pool)
	{
		if (Candidate && !Candidate->IsPlaying())
		{
			Player = Candidate;
			break;
		}
	}
	if (!Player)
	{
		return false; // все плееры пула заняты — как в Godot, событие пропускается
	}

	const int32 Index = PickVariant(Cue, Def->Sounds.Num());
	float Volume = GetBusGain(TEXT("Master")) * GetBusGain(Def->Bus);
	if (Def->VolumeJitterDb > 0.0f)
	{
		Volume *= DbToGain(FMath::FRandRange(-Def->VolumeJitterDb, Def->VolumeJitterDb));
	}
	const float Pitch = 1.0f + (Def->PitchJitter > 0.0f
		? FMath::FRandRange(-Def->PitchJitter, Def->PitchJitter)
		: 0.0f);

	Player->SetSound(Def->Sounds[Index]);
	Player->SetPitchMultiplier(Pitch);
	Player->SetVolumeMultiplier(Volume);
	Player->Play();

	PlayedCounts.FindOrAdd(Cue) += 1;
	return true;
}

int32 UVolchiyAudioDirector::DebugCueVariants(const FString& CueName) const
{
	const FVolchiyCueDef* Def = Cues.Find(FName(*CueName));
	return Def ? Def->Sounds.Num() : 0;
}

int32 UVolchiyAudioDirector::DebugActiveSfx() const
{
	int32 Count = 0;
	for (const TObjectPtr<UAudioComponent>& Player : SfxPlayers)
	{
		if (Player && Player->IsPlaying())
		{
			++Count;
		}
	}
	return Count;
}

int32 UVolchiyAudioDirector::DebugPlayedCount(const FString& CueName) const
{
	return PlayedCounts.FindRef(FName(*CueName));
}

FString UVolchiyAudioDirector::DebugBusState() const
{
	FString Out;
	for (const FName& Bus : BusNames())
	{
		Out += FString::Printf(TEXT("%s=%.3f "), *Bus.ToString(), GetBusGain(Bus));
	}
	return Out.TrimEnd();
}

void UVolchiyAudioDirector::DebugPlayLoops()
{
	StartLoops();
}

bool UVolchiyAudioDirector::DebugLoopPlaying(FName Which) const
{
	if (Which == TEXT("music"))
	{
		return MusicPlayer && MusicPlayer->IsPlaying();
	}
	if (Which == TEXT("ambience"))
	{
		return AmbiencePlayer && AmbiencePlayer->IsPlaying();
	}
	return false;
}
