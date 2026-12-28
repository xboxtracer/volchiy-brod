#include "Game/VolchiyGameMode.h"

#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Engine/ExponentialHeightFog.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "HAL/FileManager.h"
#include "HAL/IConsoleManager.h"
#include "Game/VolchiyAudio.h"
#include "Game/VolchiyBenchmark.h"
#include "Game/VolchiyHero.h"
#include "Game/VolchiyPlayerController.h"
#include "Game/VolchiySettings.h"
#include "Game/VolchiyWolf.h"
#include "GameFramework/GameUserSettings.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Kismet/KismetSystemLibrary.h"
#include "Misc/CommandLine.h"
#include "Misc/DateTime.h"
#include "Misc/Parse.h"
#include "World/VolchiyFoliage.h"
#include "World/VolchiyTerrain.h"

namespace
{
	/** Округлить до шага (godot snappedf). */
	float SnapTo(float Value, float Step)
	{
		return Step > 0.0f ? FMath::RoundToFloat(Value / Step) * Step : Value;
	}
}

AVolchiyGameMode::AVolchiyGameMode()
{
	PrimaryActorTick.bCanEverTick = true;
	DefaultPawnClass = AVolchiyHero::StaticClass();
	PlayerControllerClass = AVolchiyPlayerController::StaticClass();
	bStartPlayersAsSpectators = false;
}

APawn* AVolchiyGameMode::SpawnDefaultPawnAtTransform_Implementation(
	AController* NewPlayer, const FTransform& SpawnTransform)
{
	// Базовая версия AGameModeBase спавнит через SpawnActor без override режима
	// столкновений, а герой — ACharacter с коллизией: на точке якоря (origin или
	// PlayerStart) капсула может перекрыть рельеф, и спавн отменился бы. Позицию
	// всё равно задаёт BeginPlay (PlaceAt по world.json), поэтому спавним всегда.
	FActorSpawnParameters Params;
	Params.Instigator = GetInstigator();
	Params.ObjectFlags |= RF_Transient;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	UClass* PawnClass = GetDefaultPawnClassForController(NewPlayer);
	return GetWorld() ? GetWorld()->SpawnActor<APawn>(PawnClass, SpawnTransform, Params) : nullptr;
}

FString AVolchiyGameMode::Slot1Path()
{
	return VolchiySave::SlotPath(TEXT("slot_1.json"));
}

FString AVolchiyGameMode::AutosavePath()
{
	return VolchiySave::SlotPath(TEXT("autosave.json"));
}

AVolchiyHero* AVolchiyGameMode::Hero() const
{
	if (!GetWorld())
	{
		return nullptr;
	}
	APlayerController* Controller = GetWorld()->GetFirstPlayerController();
	return Controller ? Cast<AVolchiyHero>(Controller->GetPawn()) : nullptr;
}

AVolchiyHero* AVolchiyGameMode::GetHero() const
{
	return Hero();
}

AVolchiyTerrain* AVolchiyGameMode::Terrain() const
{
	if (!GetWorld())
	{
		return nullptr;
	}
	for (TActorIterator<AVolchiyTerrain> It(GetWorld()); It; ++It)
	{
		return *It;
	}
	return nullptr;
}

void AVolchiyGameMode::BeginPlay()
{
	Super::BeginPlay();

	bAutosaveEnabled = VolchiySettings::LoadAutosave();
	QualityId = VolchiySettings::LoadQuality();
	const FVolchiyDisplay Display = VolchiySettings::LoadDisplay();
	bFullscreen = Display.bFullscreen;
	ResolutionX = Display.Width;
	ResolutionY = Display.Height;
	ApplyDisplay(false);
	ApplyQuality();

	Audio = NewObject<UVolchiyAudioDirector>(this, TEXT("AudioDirector"));
	if (Audio)
	{
		Audio->Init(this, this);
	}

	EnsureWolf();
	BindEvents();
	CaptureMouse();
	ShowStatus(TEXT("Северный тракт. Волк ждёт впереди — ЛКМ или J для удара."), 5.0f);

	// Автономный замер (этап 6): только по флагу -vbbench, чтобы обычная игра и
	// headless-тесты редактора его не поднимали. Флаг намеренно не `-benchmark`:
	// у UE собственный `-benchmark` включает фиксированный шаг времени.
	if (FParse::Param(FCommandLine::Get(), TEXT("vbbench")))
	{
		FActorSpawnParameters SpawnParams;
		SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		GetWorld()->SpawnActor<AVolchiyBenchmarkRunner>(
			AVolchiyBenchmarkRunner::StaticClass(), FTransform::Identity, SpawnParams);
	}
}

void AVolchiyGameMode::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (StatusLeft > 0.0f)
	{
		StatusLeft -= DeltaSeconds;
		if (StatusLeft <= 0.0f)
		{
			StatusMessage.Empty();
		}
	}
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
	AVolchiyHero* HeroActor = Cast<AVolchiyHero>(HeroPawn);
	if (!HeroActor || !Wolf)
	{
		return;
	}
	HeroActor->SetCombatTarget(Wolf);
	Wolf->SetTarget(HeroActor);
	BindEvents();
	UE_LOG(LogTemp, Display, TEXT("[Volchiy] бой связан: герой <-> волк"));
}

void AVolchiyGameMode::BindEvents()
{
	AVolchiyHero* HeroActor = Hero();
	if (HeroActor)
	{
		HeroActor->OnAttackStarted.RemoveDynamic(this, &AVolchiyGameMode::HandleHeroAttackStarted);
		HeroActor->OnAttackHit.RemoveDynamic(this, &AVolchiyGameMode::HandleHeroAttackHit);
		HeroActor->OnDamaged.RemoveDynamic(this, &AVolchiyGameMode::HandleHeroDamaged);
		HeroActor->OnDied.RemoveDynamic(this, &AVolchiyGameMode::HandleHeroDied);
		HeroActor->OnAttackStarted.AddDynamic(this, &AVolchiyGameMode::HandleHeroAttackStarted);
		HeroActor->OnAttackHit.AddDynamic(this, &AVolchiyGameMode::HandleHeroAttackHit);
		HeroActor->OnDamaged.AddDynamic(this, &AVolchiyGameMode::HandleHeroDamaged);
		HeroActor->OnDied.AddDynamic(this, &AVolchiyGameMode::HandleHeroDied);
	}
	if (Wolf)
	{
		Wolf->OnAggro.RemoveDynamic(this, &AVolchiyGameMode::HandleWolfAggro);
		Wolf->OnAttackStarted.RemoveDynamic(this, &AVolchiyGameMode::HandleWolfAttackStarted);
		Wolf->OnDamaged.RemoveDynamic(this, &AVolchiyGameMode::HandleWolfDamaged);
		Wolf->OnDied.RemoveDynamic(this, &AVolchiyGameMode::HandleWolfDied);
		Wolf->OnAggro.AddDynamic(this, &AVolchiyGameMode::HandleWolfAggro);
		Wolf->OnAttackStarted.AddDynamic(this, &AVolchiyGameMode::HandleWolfAttackStarted);
		Wolf->OnDamaged.AddDynamic(this, &AVolchiyGameMode::HandleWolfDamaged);
		Wolf->OnDied.AddDynamic(this, &AVolchiyGameMode::HandleWolfDied);
	}
}

void AVolchiyGameMode::PlayCue(const TCHAR* Cue)
{
	if (Audio)
	{
		Audio->PlayCue(Cue);
	}
}

void AVolchiyGameMode::SetBusVolume(FName BusName, float Value)
{
	if (Audio)
	{
		Audio->SetBusSlider(BusName, Value);
	}
}

double AVolchiyGameMode::NextTimestamp()
{
	const double Now = FDateTime::UtcNow().ToUnixTimestampDecimal();
	const double Stamp = FMath::Max(Now, LastSavedAt + 0.001);
	LastSavedAt = Stamp;
	return Stamp;
}

FVolchiySaveData AVolchiyGameMode::CaptureSnapshot()
{
	FVolchiySaveData Data;
	const double Stamp = NextTimestamp();
	Data.SavedAtUnix = Stamp;
	Data.SavedAt = VolchiySave::MakeIso8601Utc(Stamp);
	Data.Kills = Kills;

	const AVolchiyTerrain* Ground = Terrain();
	Data.Seed = Ground ? Ground->Seed : 1337;

	if (const AVolchiyHero* HeroActor = Hero())
	{
		const FVector2D G = HeroActor->GetGodotXZ();
		Data.PlayerX = SnapTo(G.X, 0.001f);
		Data.PlayerZ = SnapTo(G.Y, 0.001f);
		Data.PlayerHp = HeroActor->Hp;
		Data.CameraYaw = SnapTo(HeroActor->GetCameraYaw(), 0.0001f);
	}

	if (Wolf)
	{
		const FVector2D G = Wolf->GetGodotXZ();
		Data.WolfState = Wolf->bDead ? TEXT("dead") : TEXT("alive");
		Data.WolfX = SnapTo(G.X, 0.001f);
		Data.WolfZ = SnapTo(G.Y, 0.001f);
		Data.WolfHp = Wolf->Hp;
	}
	else
	{
		Data.WolfState = TEXT("alive");
		Data.WolfX = 0.0f;
		Data.WolfZ = 0.0f;
		Data.WolfHp = 60;
	}
	return Data;
}

void AVolchiyGameMode::ShowStatus(const FString& Text, float Seconds)
{
	StatusMessage = Text;
	StatusLeft = FMath::Max(Seconds, 0.1f);
	LastStatusAt = FDateTime::UtcNow().ToUnixTimestampDecimal();
}

void AVolchiyGameMode::ShowBanner(const FString& Title, const FString& Subtitle)
{
	BannerTitle = Title;
	BannerSubtitle = Subtitle;
}

void AVolchiyGameMode::HideBanner()
{
	BannerTitle.Empty();
	BannerSubtitle.Empty();
}

bool AVolchiyGameMode::QuickSave()
{
	if (AVolchiyHero* HeroActor = Hero(); HeroActor && HeroActor->bDead)
	{
		ShowStatus(TEXT("Герой погиб — сохранение недоступно. R — новый поход."), 4.0f);
		PlayCue(TEXT("ui_deny"));
		return false;
	}
	const FVolchiySaveData Snapshot = CaptureSnapshot();
	const FVolchiySaveWrite Write = VolchiySave::SaveAtomic(Slot1Path(), Snapshot);
	if (Write.bOk)
	{
		const FString Clock = Snapshot.SavedAt.Len() >= 16 ? Snapshot.SavedAt.Mid(11, 5) : Snapshot.SavedAt;
		ShowStatus(FString::Printf(TEXT("Сохранено: слот 1 · %s"), *Clock), 4.0f);
		PlayCue(TEXT("ui_confirm"));
		return true;
	}
	ShowStatus(FString::Printf(TEXT("Не удалось сохранить: %s"), *Write.Message), 6.0f);
	PlayCue(TEXT("ui_deny"));
	return false;
}

bool AVolchiyGameMode::QuickLoad()
{
	return ApplyLoadResult(VolchiySave::LoadFreshest({Slot1Path(), AutosavePath()}));
}

bool AVolchiyGameMode::LoadFromPath(const FString& Path)
{
	return ApplyLoadResult(VolchiySave::LoadFile(Path, true));
}

FString AVolchiyGameMode::LoadErrorText(EVolchiySaveStatus Status) const
{
	switch (Status)
	{
	case EVolchiySaveStatus::Missing:
		return TEXT("Сохранение не найдено.");
	case EVolchiySaveStatus::NewerVersion:
		return TEXT("Сохранение создано более новой версией игры — загрузка отменена, старый .bak не используется.");
	case EVolchiySaveStatus::Invalid:
		return TEXT("Сохранение повреждено или не прошло проверку; резервная копия не найдена или тоже повреждена.");
	default:
		return TEXT("Не удалось загрузить сохранение.");
	}
}

bool AVolchiyGameMode::ApplyLoadResult(const FVolchiySaveResult& Result)
{
	if (!Result.IsOk())
	{
		ShowStatus(LoadErrorText(Result.Status), 6.0f);
		PlayCue(TEXT("ui_deny"));
		return false;
	}

	SetPaused(false, false);

	const FVolchiySaveData& Data = Result.Data;
	const bool bSeedChanged = Terrain() && Terrain()->Seed != Data.Seed;
	SeedWarning = bSeedChanged
		? FString::Printf(TEXT("seed %d != %d: запечённый рельеф не пересобирается в рантайме"), Data.Seed,
						  Terrain()->Seed)
		: FString();

	Kills = Data.Kills;
	if (AVolchiyHero* HeroActor = Hero())
	{
		HeroActor->ResetState(Data.PlayerHp);
		HeroActor->PlaceAt(Data.PlayerX, Data.PlayerZ);
		HeroActor->ResetView();
		HeroActor->SetCameraYaw(Data.CameraYaw);
		HeroActor->SetGodotYaw(Data.CameraYaw + PI);
	}
	if (Wolf)
	{
		Wolf->ResetState(Data.WolfX, Data.WolfZ, Data.WolfHp, Data.WolfState == TEXT("alive"));
	}

	bVictory = Wolf && Wolf->bDead;
	bGameOver = bVictory;
	if (AVolchiyHero* HeroActor = Hero())
	{
		HeroActor->SetCombatTargetDead(bVictory);
	}
	if (bVictory)
	{
		ShowBanner(TEXT("Волк повержен"), TEXT("R — новый поход"));
	}
	else
	{
		HideBanner();
	}

	const FString Name = FPaths::GetCleanFilename(Result.Path);
	const FString Label = Name == TEXT("slot_1.json")
		? TEXT("слот 1")
		: (Name == TEXT("autosave.json") ? TEXT("автосейв") : Name);
	FString Text = FString::Printf(TEXT("Загружено: %s"), *Label);
	if (Result.bUsedBackup)
	{
		Text += TEXT(" (резервная копия .bak)");
	}
	if (bVictory)
	{
		Text += TEXT(" · волк повержен, R — новый поход");
	}
	ShowStatus(Text, 5.0f);
	PlayCue(TEXT("ui_confirm"));

	LastSavedAt = FMath::Max(LastSavedAt, Data.SavedAtUnix);
	if (!bPaused)
	{
		CaptureMouse();
	}
	return true;
}

void AVolchiyGameMode::NewCampaign(bool bAnnounce)
{
	SetPaused(false, false);
	Kills = 0;
	bVictory = false;
	bGameOver = false;
	SeedWarning.Empty();
	HideBanner();

	AVolchiyTerrain* Ground = Terrain();
	if (AVolchiyHero* HeroActor = Hero())
	{
		HeroActor->ResetState(HeroActor->MaxHp);
		if (Ground && Ground->HasPlayerStart())
		{
			HeroActor->PlaceAt(Ground->PlayerStartGodot.X, Ground->PlayerStartGodot.Y);
		}
		// Модель смотрит в +Z; лицом на север (−Z): godot rotation.y = PI.
		HeroActor->SetGodotYaw(PI);
		HeroActor->SetCombatTargetDead(false);
	}
	if (Wolf && Ground && Ground->HasWolfStart())
	{
		Wolf->ResetState(Ground->WolfStartGodot.X, Ground->WolfStartGodot.Y, 60, true);
	}
	if (AVolchiyHero* HeroActor = Hero())
	{
		HeroActor->ResetView(); // camera_rig.reset_view(): yaw 0, pitch/distance по умолчанию
	}
	if (bAnnounce)
	{
		ShowStatus(TEXT("Новый поход. Волк ждёт впереди."), 3.0f);
	}
	CaptureMouse();
}

void AVolchiyGameMode::TogglePause()
{
	SetPaused(!bPaused, true);
}

void AVolchiyGameMode::SetPaused(bool bNewPaused, bool bWithSound)
{
	// Порт game.gd:_set_paused — повторный вызов с тем же значением ничего не делает.
	if (bPaused == bNewPaused)
	{
		return;
	}
	bPaused = bNewPaused;
	UGameplayStatics::SetGamePaused(this, bPaused);

	if (bPaused)
	{
		ShowMouse(true);
	}
	else if (!bGameOver)
	{
		CaptureMouse();
	}
	if (bWithSound)
	{
		PlayCue(TEXT("ui_click"));
	}
}

void AVolchiyGameMode::CaptureMouse()
{
	// Порт game.gd:_capture_mouse — на паузе мышь остаётся свободной.
	if (bPaused)
	{
		return;
	}
	if (APlayerController* PC = GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr)
	{
		PC->SetInputMode(FInputModeGameOnly());
		PC->SetShowMouseCursor(false);
	}
}

void AVolchiyGameMode::ShowMouse(bool bShow)
{
	if (APlayerController* PC = GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr)
	{
		if (bShow)
		{
			PC->SetInputMode(FInputModeGameAndUI());
		}
		else
		{
			PC->SetInputMode(FInputModeGameOnly());
		}
		PC->SetShowMouseCursor(bShow);
	}
}

void AVolchiyGameMode::QuitGame()
{
	if (!bGameOver && bAutosaveEnabled)
	{
		WriteAutosave();
	}
	PlayCue(TEXT("ui_confirm"));
	UKismetSystemLibrary::QuitGame(this, GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr,
								   EQuitPreference::Quit, false);
}

void AVolchiyGameMode::SetAutosaveEnabled(bool bOn)
{
	bAutosaveEnabled = bOn;
	VolchiySettings::SaveAutosave(bOn);
	ShowStatus(bOn ? TEXT("Автосохранение включено.") : TEXT("Автосохранение выключено."), 3.0f);
}

void AVolchiyGameMode::SetQuality(const FString& Id, bool bPersist)
{
	QualityId = VolchiySettings::IsValidQuality(Id) ? Id : TEXT("medium");
	if (bPersist)
	{
		VolchiySettings::SaveQuality(QualityId);
	}
	ApplyQuality();
}

namespace
{
	/** Задать число в консольной переменной, если движок её знает. */
	void SetRendererCVar(const TCHAR* Name, float Value)
	{
		if (IConsoleVariable* Variable = IConsoleManager::Get().FindConsoleVariable(Name))
		{
			Variable->Set(Value, ECVF_SetByGameSetting);
		}
	}
}

void AVolchiyGameMode::ApplyQuality()
{
	const FVolchiyQualityPreset Preset = VolchiySettings::GetPreset(QualityId);

	// Плоские «ручки» рендера — ближайшие аналоги полей quality.gd. Каскадные
	// доли (shadow_split_*) в UE не задаются напрямую: их видно в строке отчёта,
	// а не в консольных переменных.
	SetRendererCVar(TEXT("r.ScreenPercentage"), Preset.RenderScale * 100.0f);
	SetRendererCVar(TEXT("r.MSAACount"), static_cast<float>(Preset.Msaa));
	SetRendererCVar(TEXT("r.Shadow.MaxResolution"), static_cast<float>(Preset.ShadowAtlas));
	SetRendererCVar(TEXT("r.Shadow.CSM.MaxCascades"), static_cast<float>(Preset.ShadowSplits));
	SetRendererCVar(TEXT("r.Shadow.MaxCSMViewDistance"), Preset.ShadowMaxDistance * 100.0f);
	// Дальность камеры: 180 м (medium) приняты за 1.0 масштаба отрисовки вида.
	SetRendererCVar(TEXT("r.ViewDistanceScale"), Preset.CameraFar / 180.0f);

	// Масштабируемость — прежние «Низкая/Средняя/Высокая» из quality.gd, но в терминах
	// групп UE (sg.*). Уровни: 0 Low, 1 Medium, 2 High, 3 Epic. Godot-поля
	// (shadow_atlas, camera_far и т.п.) остаются заданы выше отдельными cvars, а sg.*
	// управляют «плотностью» всего кадра — отражениями Lumen, тенями, эффектами.
	const float ScaleLevel = static_cast<float>(Preset.ScalabilityLevel);
	SetRendererCVar(TEXT("sg.ViewDistanceQuality"), ScaleLevel);
	SetRendererCVar(TEXT("sg.ShadowQuality"), ScaleLevel);
	SetRendererCVar(TEXT("sg.GlobalIlluminationQuality"), ScaleLevel);
	SetRendererCVar(TEXT("sg.ReflectionQuality"), ScaleLevel);
	SetRendererCVar(TEXT("sg.PostProcessQuality"), ScaleLevel);
	SetRendererCVar(TEXT("sg.TextureQuality"), ScaleLevel);
	SetRendererCVar(TEXT("sg.EffectsQuality"), ScaleLevel);
	SetRendererCVar(TEXT("sg.FoliageQuality"), ScaleLevel);
	SetRendererCVar(TEXT("sg.AntiAliasingQuality"), ScaleLevel);
	SetRendererCVar(TEXT("sg.ShadingQuality"), ScaleLevel);

	int32 FogUpdated = 0;
	if (UWorld* World = GetWorld())
	{
		for (TActorIterator<AExponentialHeightFog> It(World); It; ++It)
		{
			if (UExponentialHeightFogComponent* Fog = It->GetComponent())
			{
				Fog->SetFogDensity(Preset.FogDensity);
				++FogUpdated;
			}
		}
	}

	// Листва профиля «high» (порт godot world_chunk.gd:set_quality — детализация
	// появляется только на «high», а low/medium её скрывают без пересборки уровня).
	int32 FoliageActors = 0;
	int32 FoliageDetailed = 0;
	if (UWorld* World = GetWorld())
	{
		const bool bDetailed = (Preset.Id == TEXT("high"));
		for (TActorIterator<AVolchiyFoliage> It(World); It; ++It)
		{
			It->SetDetailVisible(bDetailed);
			++FoliageActors;
			if (bDetailed)
			{
				++FoliageDetailed;
			}
		}
	}

	AppliedQuality = FString::Printf(
		TEXT("id=%s scale=%.2f msaa=%d atlas=%d splits=%d dist=%.0f far=%.0f fog=%.3f fog_actors=%d foliage=%d/%d sg=%d"),
		*Preset.Id, Preset.RenderScale, Preset.Msaa, Preset.ShadowAtlas, Preset.ShadowSplits,
		Preset.ShadowMaxDistance, Preset.CameraFar, Preset.FogDensity, FogUpdated,
		FoliageDetailed, FoliageActors, Preset.ScalabilityLevel);
	UE_LOG(LogTemp, Display, TEXT("[Volchiy quality] %s"), *AppliedQuality);
}

void AVolchiyGameMode::ApplyDisplay(bool bPersist)
{
	if (!GEngine)
	{
		return;
	}
	if (UGameUserSettings* Settings = GEngine->GetGameUserSettings())
	{
		Settings->SetFullscreenMode(bFullscreen ? EWindowMode::Fullscreen : EWindowMode::Windowed);
		Settings->SetScreenResolution(FIntPoint(ResolutionX, ResolutionY));
		Settings->ApplyResolutionSettings(false);
		if (bPersist)
		{
			Settings->SaveSettings();
		}
	}
}

void AVolchiyGameMode::SetFullscreen(bool bOn, bool bPersist)
{
	bFullscreen = bOn;
	ApplyDisplay(bPersist);
	if (bPersist)
	{
		VolchiySettings::SaveDisplay(bFullscreen, ResolutionX, ResolutionY);
	}
}

void AVolchiyGameMode::SetResolution(int32 Width, int32 Height, bool bPersist)
{
	const FIntPoint Size(Width, Height);
	if (VolchiySettings::IsAllowedResolution(Size))
	{
		ResolutionX = Width;
		ResolutionY = Height;
	}
	ApplyDisplay(bPersist);
	if (bPersist)
	{
		VolchiySettings::SaveDisplay(bFullscreen, ResolutionX, ResolutionY);
	}
}

void AVolchiyGameMode::ToggleFps()
{
	bFpsVisible = !bFpsVisible;
}

void AVolchiyGameMode::WriteAutosave()
{
	const FVolchiySaveWrite Write = VolchiySave::SaveAtomic(AutosavePath(), CaptureSnapshot());
	if (!Write.bOk)
	{
		UE_LOG(LogTemp, Warning, TEXT("[Volchiy] автосейв не удался: %s"), *Write.Message);
	}
}

void AVolchiyGameMode::HandleHeroAttackStarted()
{
	PlayCue(TEXT("swing"));
}

void AVolchiyGameMode::HandleHeroAttackHit(AActor* Target, int32 Amount)
{
	PlayCue(TEXT("hit"));
	if (AVolchiyHero* HeroActor = Hero())
	{
		HeroActor->ShakeCamera(0.09f, 0.15f);
	}
}

void AVolchiyGameMode::HandleHeroDamaged(int32 Amount, int32 RemainingHp)
{
	PlayCue(TEXT("player_hurt"));
	if (AVolchiyHero* HeroActor = Hero())
	{
		HeroActor->ShakeCamera(0.24f, 0.22f);
	}
}

void AVolchiyGameMode::HandleHeroDied()
{
	bGameOver = true;
	bVictory = false;
	PlayCue(TEXT("defeat"));
	ShowMouse(true);
	ShowBanner(TEXT("Вы пали"), TEXT("R — новый поход · F9 — загрузить сохранение"));
	ShowStatus(TEXT("Герой погиб. R — новый поход, F9 — загрузить сохранение."), 7.0f);
}

void AVolchiyGameMode::HandleWolfAggro()
{
	PlayCue(TEXT("wolf_growl"));
}

void AVolchiyGameMode::HandleWolfAttackStarted()
{
	PlayCue(TEXT("wolf_growl"));
}

void AVolchiyGameMode::HandleWolfDamaged(int32 Amount, int32 RemainingHp)
{
	if (RemainingHp > 0)
	{
		PlayCue(TEXT("wolf_hurt"));
	}
}

void AVolchiyGameMode::HandleWolfDied()
{
	if (bVictory)
	{
		return;
	}
	bVictory = true;
	bGameOver = true;
	++Kills;
	PlayCue(TEXT("victory"));
	if (AVolchiyHero* HeroActor = Hero())
	{
		HeroActor->ShakeCamera(0.16f, 0.22f);
		HeroActor->SetCombatTargetDead(true);
	}

	FString Subtitle;
	if (bAutosaveEnabled)
	{
		const FVolchiySaveWrite Write = VolchiySave::SaveAtomic(AutosavePath(), CaptureSnapshot());
		if (Write.bOk)
		{
			Subtitle = TEXT("Автосейв записан · R — новый поход");
			ShowStatus(TEXT("Победа! Автосейв записан в отдельный слот."), 5.0f);
		}
		else
		{
			Subtitle = TEXT("Автосейв не удался · R — новый поход");
			ShowStatus(FString::Printf(TEXT("Победа! Но автосохранение не удалось: %s"), *Write.Message), 7.0f);
		}
	}
	else
	{
		Subtitle = TEXT("Автосейв выключен · R — новый поход");
		ShowStatus(TEXT("Победа! Автосохранение выключено — запись не сделана."), 5.0f);
	}
	ShowBanner(TEXT("Волк повержен"), Subtitle);
}

bool AVolchiyGameMode::DebugSaveTo(const FString& Path)
{
	const FVolchiySaveWrite Write = VolchiySave::SaveAtomic(Path, CaptureSnapshot());
	LastSaveNote = FString::Printf(TEXT("ok=%d exists=%d msg=\"%s\" errors=[%s]"), Write.bOk ? 1 : 0,
								   IFileManager::Get().FileExists(*Path) ? 1 : 0, *Write.Message,
								   *FString::Join(Write.Errors, TEXT(" | ")));
	return Write.bOk;
}

FString AVolchiyGameMode::DebugSnapshotJson()
{
	return VolchiySave::ToJson(CaptureSnapshot());
}

float AVolchiyGameMode::DebugSecondsSinceSave() const
{
	if (LastSavedAt <= 0.0)
	{
		return -1.0f;
	}
	return static_cast<float>(FDateTime::UtcNow().ToUnixTimestampDecimal() - LastSavedAt);
}

FString AVolchiyGameMode::DebugMeta() const
{
	return FString::Printf(
		TEXT("kills=%d paused=%d victory=%d game_over=%d autosave=%d fps=%d quality=%s status=%s"),
		Kills, bPaused ? 1 : 0, bVictory ? 1 : 0, bGameOver ? 1 : 0, bAutosaveEnabled ? 1 : 0,
		bFpsVisible ? 1 : 0, *QualityId, *StatusMessage);
}
