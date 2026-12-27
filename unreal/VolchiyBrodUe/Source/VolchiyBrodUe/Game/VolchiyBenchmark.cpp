#include "Game/VolchiyBenchmark.h"

#include "Game/VolchiyBalance.h"
#include "Game/VolchiyGameMode.h"
#include "Game/VolchiyHero.h"
#include "Game/VolchiySettings.h"
#include "Game/VolchiyWolf.h"

#include "Dom/JsonObject.h"
#include "Dom/JsonValue.h"
#include "DynamicRHI.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "GameFramework/GameUserSettings.h"
#include "GenericPlatform/GenericPlatformDriver.h"
#include "GenericPlatform/GenericPlatformMisc.h"
#include "HAL/FileManager.h"
#include "HAL/PlatformMemory.h"
#include "Misc/App.h"
#include "Misc/CommandLine.h"
#include "Misc/DateTime.h"
#include "Misc/EngineVersion.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "RHIStats.h"
#include "RHIGlobals.h"
#include "RHIStrings.h"
#include "Policies/PrettyJsonPrintPolicy.h"
#include "Serialization/JsonSerializer.h"
#include "Serialization/JsonWriter.h"
#include "UnrealClient.h"

DEFINE_LOG_CATEGORY_STATIC(LogVolchiyBenchmark, Display, All);

namespace
{
	// Порт benchmark_runner.gd:WINDOW_SIZE / WARMUP_SECONDS / MIN_WARMUP_FRAMES / DEFAULT_SECONDS.
	constexpr int32 DefaultWidth = 1280;
	constexpr int32 DefaultHeight = 720;
	constexpr float WarmupSeconds = 2.0f;
	constexpr int32 MinWarmupFrames = 60;
	constexpr float DefaultSeconds = 15.0f;
	constexpr float MinSeconds = 1.0f;
	constexpr float MaxSeconds = 600.0f;
	constexpr int32 MinWidth = 320;
	constexpr int32 MaxWidth = 7680;
	constexpr int32 MinHeight = 180;
	constexpr int32 MaxHeight = 4320;
	constexpr double RestartDelaySeconds = 0.4;
	constexpr double ScreenshotTimeoutSeconds = 15.0;
	// Пауза перед съёмкой кадра: за неё камера успевает снова встать за героем,
	// если замер закончился сразу после перезапуска похода (в Godot кадр тоже
	// снимается следующим отрисованным кадром).
	constexpr double ScreenshotDelaySeconds = 0.35;
	// Пауза, за которую окно применяет r.SetRes: только после неё узнаём фактический
	// размер и при необходимости включаем суперсэмплинг.
	constexpr double DisplaySettleSeconds = 0.25;

	/** Порт benchmark_runner.gd:_value_after_equals — токен `key=value`. */
	bool SplitToken(const FString& Token, FString& OutKey, FString& OutValue)
	{
		int32 Equals = INDEX_NONE;
		if (Token.FindChar(TEXT('='), Equals))
		{
			OutKey = Token.Left(Equals);
			OutValue = Token.Mid(Equals + 1);
			return true;
		}
		OutKey = Token;
		OutValue.Empty();
		return false;
	}

	/** Разбивает строку на токены по пробелам; кавычки склеивают пробелы. */
	void TokenizeArgs(const FString& Raw, TArray<FString>& Out)
	{
		FString Current;
		bool bInQuotes = false;
		for (int32 Index = 0; Index < Raw.Len(); ++Index)
		{
			const TCHAR C = Raw[Index];
			if (C == TEXT('"'))
			{
				bInQuotes = !bInQuotes;
				continue;
			}
			if (!bInQuotes && FChar::IsWhitespace(C))
			{
				if (!Current.IsEmpty())
				{
					Out.Add(Current);
					Current.Empty();
				}
				continue;
			}
			Current.AppendChar(C);
		}
		if (!Current.IsEmpty())
		{
			Out.Add(Current);
		}
	}

	/** Целое из строки без знака и не длиннее 4 символов (порт проверки длин в Godot). */
	bool ParsedSmallInt(const FString& Text, int32& Out)
	{
		if (Text.IsEmpty() || Text.Len() > 4)
		{
			return false;
		}
		FString Digits = Text;
		bool bNegative = false;
		if (Digits[0] == TEXT('-'))
		{
			bNegative = true;
			Digits.RightChopInline(1);
			if (Digits.IsEmpty())
			{
				return false;
			}
		}
		for (const TCHAR C : Digits)
		{
			if (!FChar::IsDigit(C))
			{
				return false;
			}
		}
		Out = FCString::Atoi(*Text);
		return !bNegative || Out < 0;
	}

	FString Number(double Value)
	{
		return FString::Printf(TEXT("%.6f"), Value);
	}

	TSharedPtr<FJsonValue> MakeStringArray(const TArray<FString>& Items)
	{
		TArray<TSharedPtr<FJsonValue>> Array;
		Array.Reserve(Items.Num());
		for (const FString& Item : Items)
		{
			Array.Add(MakeShared<FJsonValueString>(Item));
		}
		return MakeShared<FJsonValueArray>(Array);
	}

	void AddStringArray(const TSharedRef<FJsonObject>& Obj, const TCHAR* Key, const TArray<FString>& Items)
	{
		Obj->SetField(Key, MakeStringArray(Items));
	}

	FString SerializeJson(const TSharedRef<FJsonObject>& Obj)
	{
		FString Out;
		const TSharedRef<TJsonWriter<TCHAR, TPrettyJsonPrintPolicy<TCHAR>>> Writer =
			TJsonWriterFactory<TCHAR, TPrettyJsonPrintPolicy<TCHAR>>::Create(&Out);
		FJsonSerializer::Serialize(Obj, Writer);
		return Out;
	}

	/** Размеры PNG из IHDR — файл читается только как заголовок. */
	bool ReadPngSize(const FString& Path, int32& OutWidth, int32& OutHeight)
	{
		TArray<uint8> Bytes;
		if (!FFileHelper::LoadFileToArray(Bytes, *Path))
		{
			return false;
		}
		if (Bytes.Num() < 24)
		{
			return false;
		}
		const uint8 Signature[8] = {0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A};
		for (int32 Index = 0; Index < 8; ++Index)
		{
			if (Bytes[Index] != Signature[Index])
			{
				return false;
			}
		}
		OutWidth = (Bytes[16] << 24) | (Bytes[17] << 16) | (Bytes[18] << 8) | Bytes[19];
		OutHeight = (Bytes[20] << 24) | (Bytes[21] << 16) | (Bytes[22] << 8) | Bytes[23];
		return OutWidth > 0 && OutHeight > 0;
	}

	FVolchiyBenchArgs ParseArgs(const FString& Raw)
	{
		FVolchiyBenchArgs Parsed;
		TArray<FString> Tokens;
		TokenizeArgs(Raw, Tokens);

		for (int32 Index = 0; Index < Tokens.Num(); ++Index)
		{
			FString Key;
			FString Value;
			const bool bHasEquals = SplitToken(Tokens[Index], Key, Value);
			Key.RemoveFromStart(TEXT("--"));
			Key.RemoveFromStart(TEXT("-"));

			auto IsKey = [&Key](const TCHAR* Name)
			{
				return Key.Equals(Name, ESearchCase::IgnoreCase);
			};

			const bool bWidth = IsKey(TEXT("vbbench-width"));
			const bool bHeight = IsKey(TEXT("vbbench-height"));
			const bool bSeconds = IsKey(TEXT("vbbench-seconds"));
			const bool bOutput = IsKey(TEXT("vbbench-output"));
			const bool bScreenshot = IsKey(TEXT("vbbench-screenshot"));
			const bool bQuality = IsKey(TEXT("vbbench-quality"));
			const bool bHud = IsKey(TEXT("vbbench-hud"));

			if (IsKey(TEXT("vbbench")))
			{
				Parsed.bBenchmark = true;
				continue;
			}
			if (!(bWidth || bHeight || bSeconds || bOutput || bScreenshot || bQuality || bHud))
			{
				continue;
			}

			// Значение: из `key=value` либо следующим токеном, если он не ключ.
			FString Text = Value;
			if (!bHasEquals)
			{
				if (Index + 1 < Tokens.Num() && !Tokens[Index + 1].StartsWith(TEXT("-")))
				{
					++Index;
					Text = Tokens[Index];
				}
				else
				{
					Text.Empty();
				}
			}

			if (bWidth || bHeight)
			{
				const TCHAR* Option = bWidth ? TEXT("-vbbench-width") : TEXT("-vbbench-height");
				const int32 Minimum = bWidth ? MinWidth : MinHeight;
				const int32 Maximum = bWidth ? MaxWidth : MaxHeight;
				int32 Number = 0;
				if (!ParsedSmallInt(Text, Number) || Number < Minimum || Number > Maximum)
				{
					Parsed.Errors.Add(FString::Printf(TEXT("%s: нужно целое число от %d до %d"),
													  Option, Minimum, Maximum));
				}
				else if (bWidth)
				{
					Parsed.Width = Number;
				}
				else
				{
					Parsed.Height = Number;
				}
			}
			else if (bSeconds)
			{
				if (!Text.IsNumeric())
				{
					Parsed.Errors.Add(FString::Printf(
						TEXT("-vbbench-seconds: ожидается число, получено '%s'"), *Text));
				}
				else
				{
					const double Seconds = FCString::Atod(*Text);
					if (!FMath::IsFinite(Seconds) || Seconds < MinSeconds || Seconds > MaxSeconds)
					{
						Parsed.Errors.Add(FString::Printf(
							TEXT("-vbbench-seconds: допустимо от %s до %s секунд"),
							*Number(MinSeconds), *Number(MaxSeconds)));
					}
					else
					{
						Parsed.Seconds = static_cast<float>(Seconds);
					}
				}
			}
			else if (bOutput)
			{
				Parsed.Output = Text;
			}
			else if (bScreenshot)
			{
				Parsed.Screenshot = Text;
			}
			else if (bQuality)
			{
				const FString Id = Text.ToLower();
				if (VolchiySettings::IsValidQuality(Id))
				{
					Parsed.Quality = Id;
				}
				else
				{
					Parsed.Errors.Add(FString::Printf(
						TEXT("-vbbench-quality: профиль '%s' неизвестен (доступны %s)"),
						*Text, *FString::Join(VolchiySettings::QualityOrder(), TEXT(", "))));
				}
			}
			else if (bHud)
			{
				int32 Enabled = 0;
				if (!ParsedSmallInt(Text, Enabled) || (Enabled != 0 && Enabled != 1))
				{
					Parsed.Errors.Add(FString::Printf(
						TEXT("-vbbench-hud: ожидается 0 или 1, получено '%s'"), *Text));
				}
				else
				{
					Parsed.Hud = Enabled;
				}
			}
		}

		if (Parsed.bBenchmark)
		{
			if (Parsed.Output.TrimStartAndEnd().IsEmpty())
			{
				Parsed.Errors.Add(TEXT("нужен аргумент -vbbench-output=<абсолютный .json>"));
			}
			if (Parsed.Screenshot.TrimStartAndEnd().IsEmpty())
			{
				if (!Parsed.Output.IsEmpty())
				{
					Parsed.Screenshot = FPaths::ChangeExtension(Parsed.Output, TEXT("png"));
				}
				else
				{
					Parsed.Errors.Add(TEXT("нужен аргумент -vbbench-screenshot=<абсолютный .png>"));
				}
			}
			else if (FPaths::GetExtension(Parsed.Screenshot).IsEmpty())
			{
				// UE дописал бы .png сам уже после съёмки — делаем это заранее,
				// чтобы размер PNG читался из того же пути, что записан в отчёт.
				Parsed.Screenshot += TEXT(".png");
			}
		}
		return Parsed;
	}

	/** Порт benchmark_runner.gd:_compute_metrics (значения — миллисекунды кадра). */
	TSharedRef<FJsonObject> ComputeMetrics(const TArray<float>& TimesMs)
	{
		const TSharedRef<FJsonObject> Metrics = MakeShared<FJsonObject>();
		const int32 Count = TimesMs.Num();
		if (Count == 0)
		{
			Metrics->SetNumberField(TEXT("frames"), 0);
			Metrics->SetNumberField(TEXT("duration_seconds"), 0.0);
			Metrics->SetNumberField(TEXT("avg_fps"), 0.0);
			Metrics->SetNumberField(TEXT("avg_frame_ms"), 0.0);
			Metrics->SetNumberField(TEXT("low_1pct_fps"), 0.0);
			Metrics->SetNumberField(TEXT("low_1pct_frames"), 0);
			Metrics->SetNumberField(TEXT("p95_frame_ms"), 0.0);
			Metrics->SetNumberField(TEXT("p99_frame_ms"), 0.0);
			Metrics->SetNumberField(TEXT("median_frame_ms"), 0.0);
			Metrics->SetNumberField(TEXT("max_frame_ms"), 0.0);
			Metrics->SetNumberField(TEXT("min_frame_ms"), 0.0);
			return Metrics;
		}

		TArray<double> Sorted;
		Sorted.Reserve(Count);
		double TotalMs = 0.0;
		for (const float Value : TimesMs)
		{
			Sorted.Add(Value);
			TotalMs += Value;
		}
		Sorted.Sort();

		const double DurationSeconds = TotalMs / 1000.0;
		const double AvgFps = DurationSeconds > 0.0 ? static_cast<double>(Count) / DurationSeconds : 0.0;
		const int32 WorstCount = FMath::Max(1, static_cast<int32>(FMath::FloorToDouble(Count * 0.01)));
		double WorstSum = 0.0;
		for (int32 Index = 0; Index < WorstCount; ++Index)
		{
			WorstSum += Sorted[Count - 1 - Index];
		}
		const double Low1PctFps = WorstSum > 0.0 ? 1000.0 * WorstCount / WorstSum : 0.0;
		const int32 P95Index = FMath::Clamp(
			static_cast<int32>(FMath::CeilToDouble(0.95 * Count)) - 1, 0, Count - 1);
		const int32 P99Index = FMath::Clamp(
			static_cast<int32>(FMath::CeilToDouble(0.99 * Count)) - 1, 0, Count - 1);
		const int32 Half = Count / 2;
		const double MedianMs = (Count % 2 == 1)
			? Sorted[Half]
			: (Sorted[Half - 1] + Sorted[Half]) * 0.5;

		Metrics->SetNumberField(TEXT("frames"), Count);
		Metrics->SetNumberField(TEXT("duration_seconds"), DurationSeconds);
		Metrics->SetNumberField(TEXT("avg_fps"), AvgFps);
		Metrics->SetNumberField(TEXT("avg_frame_ms"), TotalMs / Count);
		Metrics->SetNumberField(TEXT("low_1pct_fps"), Low1PctFps);
		Metrics->SetNumberField(TEXT("low_1pct_frames"), WorstCount);
		Metrics->SetNumberField(TEXT("p95_frame_ms"), Sorted[P95Index]);
		Metrics->SetNumberField(TEXT("p99_frame_ms"), Sorted[P99Index]);
		Metrics->SetNumberField(TEXT("median_frame_ms"), MedianMs);
		Metrics->SetNumberField(TEXT("max_frame_ms"), Sorted[Count - 1]);
		Metrics->SetNumberField(TEXT("min_frame_ms"), Sorted[0]);
		return Metrics;
	}
}

AVolchiyBenchmarkRunner::AVolchiyBenchmarkRunner()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bStartWithTickEnabled = true;
	PrimaryActorTick.bTickEvenWhenPaused = true;
	PrimaryActorTick.TickGroup = TG_PrePhysics;
}

FString AVolchiyBenchmarkRunner::ParseArgsJson(const FString& RawArgs)
{
	const FVolchiyBenchArgs Parsed = ParseArgs(RawArgs);
	const TSharedRef<FJsonObject> Obj = MakeShared<FJsonObject>();
	Obj->SetBoolField(TEXT("benchmark"), Parsed.bBenchmark);
	Obj->SetNumberField(TEXT("seconds"), Parsed.Seconds);
	Obj->SetNumberField(TEXT("width"), Parsed.Width);
	Obj->SetNumberField(TEXT("height"), Parsed.Height);
	Obj->SetStringField(TEXT("output"), Parsed.Output);
	Obj->SetStringField(TEXT("screenshot"), Parsed.Screenshot);
	Obj->SetStringField(TEXT("quality"), Parsed.Quality);
	Obj->SetNumberField(TEXT("hud"), Parsed.Hud);
	AddStringArray(Obj, TEXT("errors"), Parsed.Errors);
	return SerializeJson(Obj);
}

FString AVolchiyBenchmarkRunner::MetricsJson(const TArray<float>& FrameTimesMs)
{
	return SerializeJson(ComputeMetrics(FrameTimesMs));
}

float AVolchiyBenchmarkRunner::SupersampleScreenPercentage(int32 ReqWidth, int32 ReqHeight,
														   int32 ActualWidth, int32 ActualHeight)
{
	if (ReqWidth <= 0 || ReqHeight <= 0 || ActualWidth <= 0 || ActualHeight <= 0)
	{
		return 100.0f;
	}
	const double RequestedArea = static_cast<double>(ReqWidth) * ReqHeight;
	const double ActualArea = static_cast<double>(ActualWidth) * ActualHeight;
	if (ActualArea >= RequestedArea)
	{
		return 100.0f;
	}
	// Одинаковая пиксельная нагрузка: масштаб = sqrt(площадь запроса / площадь окна).
	return FMath::Clamp(
		static_cast<float>(FMath::Sqrt(RequestedArea / ActualArea) * 100.0), 100.0f, 400.0f);
}

void AVolchiyBenchmarkRunner::BeginPlay()
{
	Super::BeginPlay();

	Config = ParseArgs(FCommandLine::Get());
	if (!Config.bBenchmark)
	{
		Destroy();
		return;
	}

	Errors = Config.Errors;

	// Честный FPS: снять сглаживание кадров и ограничение t.MaxFPS (как VSYNC_DISABLED в Godot).
	if (GEngine)
	{
		GEngine->bForceDisableFrameRateSmoothing = true;
		GEngine->SetMaxFPS(0.0f);
	}

	// Автосохранение на время прогона выключено. Пишем поле напрямую, а не через
	// SetAutosaveEnabled: тот заодно перезаписал бы settings.cfg пользователя.
	if (UWorld* World = GetWorld())
	{
		if (AVolchiyGameMode* GameMode = Cast<AVolchiyGameMode>(World->GetAuthGameMode()))
		{
			GameMode->bAutosaveEnabled = false;
		}
	}

	// Каталоги отчёта и кадра (в %TEMP% их может ещё не быть).
	const FString OutputDir = FPaths::GetPath(Config.Output);
	const FString ShotDir = FPaths::GetPath(Config.Screenshot);
	for (const FString& Dir : {OutputDir, ShotDir})
	{
		if (!Dir.IsEmpty() && !IFileManager::Get().DirectoryExists(*Dir)
			&& !IFileManager::Get().MakeDirectory(*Dir, true))
		{
			Errors.Add(FString::Printf(TEXT("не удалось создать каталог %s"), *Dir));
		}
	}

	if (!Errors.IsEmpty())
	{
		Finalize(true);
		return;
	}

	ApplyDisplayConfig();

	// Профиль качества из аргумента (не сохраняем в settings.cfg — bPersist = false),
	// чтобы один exe давал и medium, и high, как `--quality=` в Godot-эталоне.
	if (!Config.Quality.IsEmpty())
	{
		if (UWorld* World = GetWorld())
		{
			if (AVolchiyGameMode* GameMode = Cast<AVolchiyGameMode>(World->GetAuthGameMode()))
			{
				GameMode->SetQuality(Config.Quality, false);
			}
		}
	}

	Phase = TEXT("warmup");
	PhaseStart = LastTime = FPlatformTime::Seconds();
	FrameTimes.Reset();
	WarmupFrames = 0;
	RunFrames = 0;
	ScenarioTime = 0.0;
	RestartDelay = 0.0;
	UE_LOG(LogVolchiyBenchmark, Display,
		   TEXT("замер: окно %dx%d, секунд %.1f, качество=%s, HUD=%d, отчёт %s"),
		   Config.Width, Config.Height, Config.Seconds,
		   Config.Quality.IsEmpty() ? TEXT("(из настроек)") : *Config.Quality,
		   Config.Hud, *Config.Output);
}

void AVolchiyBenchmarkRunner::ApplyDisplayConfig()
{
	if (!GEngine)
	{
		return;
	}

	if (UGameUserSettings* Settings = GEngine->GetGameUserSettings())
	{
		Settings->SetFullscreenMode(EWindowMode::Windowed);
		Settings->SetScreenResolution(FIntPoint(Config.Width, Config.Height));
		Settings->SetVSyncEnabled(false);
		Settings->ApplyResolutionSettings(false);
	}
	// Точный размер окна (в том числе больше рабочего стола, как в Godot borderless).
	if (UWorld* World = GetWorld())
	{
		GEngine->Exec(World, *FString::Printf(TEXT("r.SetRes %dx%dw"), Config.Width, Config.Height));
	}
}

bool AVolchiyBenchmarkRunner::ResolveDisplaySize()
{
	if (!GEngine || !GEngine->GameViewport || !GEngine->GameViewport->Viewport)
	{
		return false;
	}
	const FIntPoint Size = GEngine->GameViewport->Viewport->GetSizeXY();
	if (Size.X <= 0 || Size.Y <= 0)
	{
		return false;
	}
	PresentWidth = Size.X;
	PresentHeight = Size.Y;

	// На панели 1920×1080 окно больше рабочего стола система урезает, поэтому
	// нативное 2560×1440 недостижимо. В Godot borderless окно получалось 2560×1440,
	// то есть настоящая нагрузка 1440p. Чтобы сравнение было честным, задаём ту же
	// пиксельную нагрузку суперсэмплингом: рендер в 2560×1440 и даунсэмпл в окно.
	const float Percentage = SupersampleScreenPercentage(Config.Width, Config.Height, Size.X, Size.Y);
	if (Percentage <= 100.5f)
	{
		return true;
	}
	if (UWorld* World = GetWorld())
	{
		GEngine->Exec(World, *FString::Printf(TEXT("r.ScreenPercentage %.2f"), Percentage));
	}
	bSupersampled = true;
	AppliedScreenPercentage = Percentage;
	UE_LOG(LogVolchiyBenchmark, Display,
		   TEXT("окно %dx%d меньше запрошенных %dx%d: включён суперсэмплинг %.2f%% (рендер %dx%d)"),
		   Size.X, Size.Y, Config.Width, Config.Height, Percentage,
		   FMath::RoundToInt(Size.X * Percentage / 100.0f),
		   FMath::RoundToInt(Size.Y * Percentage / 100.0f));
	return true;
}

void AVolchiyBenchmarkRunner::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	if (Phase == TEXT("warmup"))
	{
		const double Now = FPlatformTime::Seconds();
		// Даём окну примениться после r.SetRes, затем один раз узнаём фактический размер
		// и при необходимости включаем суперсэмплинг. Прогрев начинается заново, чтобы
		// смена нагрузки не попала в замер.
		if (!bDisplayResolveAttempted && (Now - PhaseStart) >= DisplaySettleSeconds)
		{
			if (ResolveDisplaySize())
			{
				bDisplayResolveAttempted = true;
				PhaseStart = LastTime = Now;
				WarmupFrames = 0;
			}
		}
		DriveScenario(DeltaSeconds);
		++WarmupFrames;
		if (Now - PhaseStart >= WarmupSeconds && WarmupFrames >= MinWarmupFrames)
		{
			if (GEngine && GEngine->GameViewport && GEngine->GameViewport->Viewport)
			{
				const FIntPoint Size = GEngine->GameViewport->Viewport->GetSizeXY();
				if ((Size.X != Config.Width || Size.Y != Config.Height) && !bSupersampled)
				{
					Errors.Add(FString::Printf(TEXT("запрошено %dx%d, размер окна %dx%d"),
											   Config.Width, Config.Height, Size.X, Size.Y));
				}
			}
			Phase = TEXT("measure");
			PhaseStart = LastTime = Now;
			FrameTimes.Reset();
		}
	}
	else if (Phase == TEXT("measure"))
	{
		DriveScenario(DeltaSeconds);
		++RunFrames;
		const double Now = FPlatformTime::Seconds();
		FrameTimes.Add(static_cast<float>((Now - LastTime) * 1000.0));
		LastTime = Now;
		if (Now - PhaseStart >= Config.Seconds)
		{
			Finish();
		}
	}
	else if (Phase == TEXT("finish"))
	{
		// После возможного перезапуска похода камере нужно несколько кадров, чтобы
		// снова встать за героем (в Godot кадр тоже снимается следующим кадром).
		UpdateCamera(DeltaSeconds);
		const double Now = FPlatformTime::Seconds();
		if (!bScreenshotRequested && Now >= ScreenshotRequestAt)
		{
			bScreenshotRequested = true;
			FScreenshotRequest::OnScreenshotRequestProcessed().AddUObject(
				this, &AVolchiyBenchmarkRunner::HandleScreenshotProcessed);
			FScreenshotRequest::RequestScreenshot(Config.Screenshot, Config.Hud != 0, false);
		}
		if (Now >= ScreenshotDeadline)
		{
			FScreenshotRequest::OnScreenshotRequestProcessed().RemoveAll(this);
			Errors.Add(TEXT("скриншот не обработан за отведённое время"));
			Finalize(false);
		}
	}
}

void AVolchiyBenchmarkRunner::UpdateCamera(float DeltaSeconds)
{
	UWorld* World = GetWorld();
	AVolchiyGameMode* GameMode = World ? Cast<AVolchiyGameMode>(World->GetAuthGameMode()) : nullptr;
	if (!GameMode)
	{
		return;
	}
	if (!Hero.IsValid())
	{
		Hero = GameMode->GetHero();
	}
	if (!Wolf.IsValid())
	{
		Wolf = GameMode->GetWolf();
	}
	AVolchiyHero* HeroActor = Hero.Get();
	AVolchiyWolf* WolfActor = Wolf.Get();
	if (!HeroActor || !WolfActor)
	{
		return;
	}

	const FVector2D HeroPos = HeroActor->GetGodotXZ();
	const FVector2D WolfPos = WolfActor->GetGodotXZ();
	const FVector2D Delta = WolfPos - HeroPos;
	const float Distance = FMath::Sqrt(Delta.X * Delta.X + Delta.Y * Delta.Y);
	if (Distance > 0.001f)
	{
		// Камера смотрит на волка и «дышит» — порт benchmark_runner.gd:_drive_scenario.
		const float WantedYaw = FMath::Atan2(-Delta.X, -Delta.Y) + 0.12f * FMath::Sin(ScenarioTime * 1.7f);
		const float Alpha = FMath::Clamp(6.0f * DeltaSeconds, 0.0f, 1.0f);
		const float CurrentYaw = HeroActor->GetCameraYaw();
		const float Step = FMath::FindDeltaAngleRadians(CurrentYaw, WantedYaw) * Alpha;
		HeroActor->SetCameraYaw(FMath::UnwindRadians(CurrentYaw + Step));
		HeroActor->SetCameraPitchDeg(
			FMath::Clamp(16.0f + 6.0f * FMath::Sin(ScenarioTime * 0.9f), 8.0f, 28.0f));
		HeroActor->SetCameraDistance(
			FMath::Clamp(7.4f + 1.2f * FMath::Sin(ScenarioTime * 0.6f), 5.0f, 9.5f));
	}
}

void AVolchiyBenchmarkRunner::DriveScenario(float DeltaSeconds)
{
	UWorld* World = GetWorld();
	AVolchiyGameMode* GameMode = World ? Cast<AVolchiyGameMode>(World->GetAuthGameMode()) : nullptr;
	if (!GameMode)
	{
		return;
	}
	if (!Hero.IsValid())
	{
		Hero = GameMode->GetHero();
	}
	if (!Wolf.IsValid())
	{
		Wolf = GameMode->GetWolf();
	}
	AVolchiyHero* HeroActor = Hero.Get();
	AVolchiyWolf* WolfActor = Wolf.Get();
	if (!HeroActor || !WolfActor)
	{
		return;
	}

	ScenarioTime += DeltaSeconds;

	if (GameMode->bGameOver)
	{
		ReleaseInputs();
		RestartDelay -= DeltaSeconds;
		if (RestartDelay <= 0.0)
		{
			GameMode->NewCampaign(false);
			RestartDelay = RestartDelaySeconds;
		}
		return;
	}
	RestartDelay = RestartDelaySeconds;

	const FVector2D HeroPos = HeroActor->GetGodotXZ();
	const FVector2D WolfPos = WolfActor->GetGodotXZ();
	const FVector2D Delta = WolfPos - HeroPos;
	const float Distance = FMath::Sqrt(Delta.X * Delta.X + Delta.Y * Delta.Y);
	const FVolchiyBalance& Balance = FVolchiyBalance::Get();

	UpdateCamera(DeltaSeconds);

	const float Forward = Distance > Balance.AttackRange * 0.82f ? 1.0f : 0.0f;
	const float Sway = FMath::Sin(ScenarioTime * 1.1f);
	float Right = 0.0f;
	if (Sway > 0.55f)
	{
		Right = 1.0f;
	}
	else if (Sway < -0.55f)
	{
		Right = -1.0f;
	}
	HeroActor->DebugSetMove(Forward, Right);
	HeroActor->DebugSetSprint(Distance > 5.5f);

	if (Distance <= Balance.AttackRange + 0.3f)
	{
		HeroActor->DebugAttack();
	}
}

void AVolchiyBenchmarkRunner::ReleaseInputs()
{
	if (AVolchiyHero* HeroActor = Hero.Get())
	{
		HeroActor->DebugSetMove(0.0f, 0.0f);
		HeroActor->DebugSetSprint(false);
	}
}

void AVolchiyBenchmarkRunner::Finish()
{
	ReleaseInputs();
	Phase = TEXT("finish");
	bScreenshotRequested = false;

	// Если замер закончился на «конце похода» (волк убит или герой погиб), начинаем
	// новый: так кадр показывает живую сцену (герой и волк), а не пустой экран сразу
	// после ResetView — как в Godot-эталоне.
	if (UWorld* World = GetWorld())
	{
		if (AVolchiyGameMode* GameMode = Cast<AVolchiyGameMode>(World->GetAuthGameMode()))
		{
			if (GameMode->bGameOver)
			{
				GameMode->NewCampaign(false);
			}
		}
	}

	const double Now = FPlatformTime::Seconds();
	ScreenshotRequestAt = Now + ScreenshotDelaySeconds;
	ScreenshotDeadline = ScreenshotRequestAt + ScreenshotTimeoutSeconds;
}

void AVolchiyBenchmarkRunner::HandleScreenshotProcessed()
{
	FScreenshotRequest::OnScreenshotRequestProcessed().RemoveAll(this);
	Finalize(false);
}

void AVolchiyBenchmarkRunner::Finalize(bool bFailEarly)
{
	Phase = TEXT("done");

	int32 ShotWidth = 0;
	int32 ShotHeight = 0;
	if (!bFailEarly)
	{
		if (!ReadPngSize(Config.Screenshot, ShotWidth, ShotHeight))
		{
			Errors.Add(FString::Printf(TEXT("скриншот не сохранён: %s"), *Config.Screenshot));
		}
		else if (bSupersampled)
		{
			// Окно урезано панелью, PNG совпадает с ним; нагрузка задана суперсэмплингом.
			if (ShotWidth != PresentWidth || ShotHeight != PresentHeight)
			{
				Errors.Add(FString::Printf(TEXT("PNG %dx%d, окно %dx%d"),
										   ShotWidth, ShotHeight, PresentWidth, PresentHeight));
			}
		}
		else if (ShotWidth != Config.Width || ShotHeight != Config.Height)
		{
			Errors.Add(FString::Printf(TEXT("запрошено %dx%d, PNG %dx%d"),
									   Config.Width, Config.Height, ShotWidth, ShotHeight));
		}
	}

	// Числа симуляции берутся из balance.json; в упакованной сборке файл лежит в
	// ../Data от каталога проекта (копирует package_windows.ps1). Если его нет,
	// замер шёл на значениях по умолчанию — это ошибка отчёта, а не молчаливый успех.
	if (!bFailEarly)
	{
		const FString BalancePath = FVolchiyBalance::ResolvedJsonPath();
		FVolchiyBalance Probe;
		if (!Probe.LoadFromJson(BalancePath))
		{
			Errors.Add(FString::Printf(TEXT("balance.json не читается: %s"), *BalancePath));
		}
	}

	const FString Report = bFailEarly ? FString() : BuildReportJson(ShotWidth, ShotHeight);	if (bFailEarly)
	{
		const TSharedRef<FJsonObject> Obj = MakeShared<FJsonObject>();
		Obj->SetBoolField(TEXT("ok"), false);
		AddStringArray(Obj, TEXT("errors"), Errors);
		Obj->SetStringField(TEXT("timestamp"), FDateTime::UtcNow().ToIso8601());
		Obj->SetStringField(TEXT("engine_version"), FEngineVersion::Current().ToString());
		if (!Config.Output.IsEmpty())
		{
			FFileHelper::SaveStringToFile(SerializeJson(Obj), *Config.Output,
										  FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
		}
		UE_LOG(LogVolchiyBenchmark, Error, TEXT("VB_BENCHMARK_FAIL %s"), *FString::Join(Errors, TEXT(" | ")));
		RequestQuit(1);
		return;
	}

	const bool bOk = Errors.IsEmpty();
	if (!Config.Output.IsEmpty())
	{
		if (!FFileHelper::SaveStringToFile(Report, *Config.Output,
										   FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM))
		{
			Errors.Add(FString::Printf(TEXT("не удалось записать %s"), *Config.Output));
		}
	}

	const TSharedRef<FJsonObject> Metrics = ComputeMetrics(FrameTimes);
	if (bOk)
	{
		UE_LOG(LogVolchiyBenchmark, Display,
			   TEXT("VB_BENCHMARK_OK avg_fps=%.2f low_1pct_fps=%.2f p95_frame_ms=%.3f frames=%d duration=%.2f"),
			   Metrics->GetNumberField(TEXT("avg_fps")),
			   Metrics->GetNumberField(TEXT("low_1pct_fps")),
			   Metrics->GetNumberField(TEXT("p95_frame_ms")),
			   static_cast<int32>(Metrics->GetNumberField(TEXT("frames"))),
			   Metrics->GetNumberField(TEXT("duration_seconds")));
		UE_LOG(LogVolchiyBenchmark, Display, TEXT("VB_BENCHMARK_JSON %s"), *Config.Output);
		UE_LOG(LogVolchiyBenchmark, Display, TEXT("VB_BENCHMARK_PNG %s"), *Config.Screenshot);
	}
	else
	{
		UE_LOG(LogVolchiyBenchmark, Error, TEXT("VB_BENCHMARK_FAIL %s"), *FString::Join(Errors, TEXT(" | ")));
	}
	RequestQuit(bOk ? 0 : 1);
}

FString AVolchiyBenchmarkRunner::BuildReportJson(int32 ShotWidth, int32 ShotHeight) const
{
	const TSharedRef<FJsonObject> Obj = MakeShared<FJsonObject>();
	Obj->SetBoolField(TEXT("ok"), Errors.IsEmpty());
	AddStringArray(Obj, TEXT("errors"), Errors);
	Obj->SetStringField(TEXT("timestamp"), FDateTime::UtcNow().ToIso8601());
	Obj->SetStringField(TEXT("engine_version"), FEngineVersion::Current().ToString());
	Obj->SetStringField(TEXT("os"), TEXT("Windows"));
	Obj->SetStringField(TEXT("renderer"), FApp::GetGraphicsRHI());
	// Имя адаптера берём из RHI (GRHIAdapterName); GetPrimaryGPUBrand на части
	// систем отдаёт заглушку «GenericGPUBrand».
	FString AdapterName = GRHIAdapterName;
	if (AdapterName.IsEmpty() || AdapterName == TEXT("GenericGPUBrand"))
	{
		AdapterName = FGenericPlatformMisc::GetPrimaryGPUBrand();
	}
	FString AdapterVendor = RHIVendorIdToString();
	if (AdapterVendor.IsEmpty() || AdapterVendor == TEXT("Unknown"))
	{
		AdapterVendor = FGenericPlatformMisc::GetGPUDriverInfo(AdapterName).ProviderName;
	}
	Obj->SetStringField(TEXT("adapter_name"), AdapterName);
	Obj->SetStringField(TEXT("adapter_vendor"), AdapterVendor);
	Obj->SetStringField(TEXT("driver_version"), GRHIAdapterUserDriverVersion);

	// Источник чисел баланса: подтверждаем, что симуляция читала JSON, а не defaults.
	{
		const FString BalancePath = FVolchiyBalance::ResolvedJsonPath();
		FVolchiyBalance Probe;
		Obj->SetStringField(TEXT("balance_json_path"), BalancePath);
		Obj->SetBoolField(TEXT("balance_json_loaded"), Probe.LoadFromJson(BalancePath));
	}

	TSharedRef<FJsonObject> Window = MakeShared<FJsonObject>();
	int32 WindowWidth = Config.Width;
	int32 WindowHeight = Config.Height;
	if (GEngine && GEngine->GameViewport && GEngine->GameViewport->Viewport)
	{
		const FIntPoint Size = GEngine->GameViewport->Viewport->GetSizeXY();
		WindowWidth = Size.X;
		WindowHeight = Size.Y;
	}
	Window->SetNumberField(TEXT("width"), WindowWidth);
	Window->SetNumberField(TEXT("height"), WindowHeight);
	Obj->SetObjectField(TEXT("window"), Window);
	Obj->SetObjectField(TEXT("viewport"), Window);

	TSharedRef<FJsonObject> Requested = MakeShared<FJsonObject>();
	Requested->SetNumberField(TEXT("width"), Config.Width);
	Requested->SetNumberField(TEXT("height"), Config.Height);
	Obj->SetObjectField(TEXT("window_requested"), Requested);

	// Фактическое разрешение рендера. Если окно урезано панелью (1920×1080), а
	// запрошено 2560×1440, нагрузка задана суперсэмплингом — это видно в отчёте.
	TSharedRef<FJsonObject> Render = MakeShared<FJsonObject>();
	Render->SetNumberField(TEXT("width"), bSupersampled
											  ? FMath::RoundToInt(WindowWidth * AppliedScreenPercentage / 100.0f)
											  : WindowWidth);
	Render->SetNumberField(TEXT("height"), bSupersampled
											   ? FMath::RoundToInt(WindowHeight * AppliedScreenPercentage / 100.0f)
											   : WindowHeight);
	Obj->SetObjectField(TEXT("render"), Render);
	Obj->SetBoolField(TEXT("supersampled"), bSupersampled);
	Obj->SetNumberField(TEXT("screen_percentage"), AppliedScreenPercentage);
	if (bSupersampled)
	{
		Obj->SetStringField(TEXT("window_note"),
							TEXT("окно ограничено разрешением монитора; нагрузка 2560x1440 задана "
								 "суперсэмплингом r.ScreenPercentage, PNG — в размере окна"));
	}

	FString QualityId = TEXT("medium");
	if (UWorld* World = GetWorld())
	{
		if (const AVolchiyGameMode* GameMode = Cast<AVolchiyGameMode>(World->GetAuthGameMode()))
		{
			QualityId = GameMode->QualityId;
		}
	}
	Obj->SetStringField(TEXT("quality"), QualityId);
	const FVolchiyQualityPreset Preset = VolchiySettings::GetPreset(QualityId);
	TSharedRef<FJsonObject> PresetObj = MakeShared<FJsonObject>();
	PresetObj->SetStringField(TEXT("id"), Preset.Id);
	PresetObj->SetStringField(TEXT("title"), Preset.Title);
	PresetObj->SetStringField(TEXT("note"), VolchiySettings::QualityNote(QualityId));
	PresetObj->SetNumberField(TEXT("render_scale"), Preset.RenderScale);
	PresetObj->SetNumberField(TEXT("msaa"), Preset.Msaa);
	PresetObj->SetNumberField(TEXT("shadow_atlas"), Preset.ShadowAtlas);
	PresetObj->SetNumberField(TEXT("shadow_splits"), Preset.ShadowSplits);
	PresetObj->SetNumberField(TEXT("shadow_max_distance"), Preset.ShadowMaxDistance);
	PresetObj->SetNumberField(TEXT("shadow_split_1"), Preset.ShadowSplit1);
	PresetObj->SetNumberField(TEXT("shadow_split_2"), Preset.ShadowSplit2);
	PresetObj->SetNumberField(TEXT("shadow_split_3"), Preset.ShadowSplit3);
	PresetObj->SetNumberField(TEXT("fog_density"), Preset.FogDensity);
	PresetObj->SetNumberField(TEXT("camera_far"), Preset.CameraFar);
	PresetObj->SetNumberField(TEXT("scalability_level"), Preset.ScalabilityLevel);
	Obj->SetObjectField(TEXT("quality_preset"), PresetObj);

	Obj->SetBoolField(TEXT("vsync_disabled"), true);
	Obj->SetBoolField(TEXT("frame_rate_smoothing"), false);
	Obj->SetNumberField(TEXT("warmup_seconds"), WarmupSeconds);
	Obj->SetNumberField(TEXT("warmup_frames"), WarmupFrames);
	Obj->SetNumberField(TEXT("requested_seconds"), Config.Seconds);
	Obj->SetStringField(TEXT("scenario"),
						TEXT("автономный: сближение с волком, орбита камеры, удары; после победы/гибели — новый поход"));
	Obj->SetStringField(TEXT("low_1pct_definition"),
						TEXT("средний FPS по самым медленным 1% кадров: 1000 * n / сумма их мс"));
	Obj->SetStringField(TEXT("p95_definition"), TEXT("95-й процентиль времени кадра (ближайший ранг)"));
	Obj->SetBoolField(TEXT("hud_included"), Config.Hud != 0);

	TSharedRef<FJsonObject> Screenshot = MakeShared<FJsonObject>();
	Screenshot->SetStringField(TEXT("path"), Config.Screenshot);
	Screenshot->SetNumberField(TEXT("width"), ShotWidth);
	Screenshot->SetNumberField(TEXT("height"), ShotHeight);
	Screenshot->SetBoolField(TEXT("resized"), bSupersampled);
	Obj->SetObjectField(TEXT("screenshot"), Screenshot);

	const TSharedRef<FJsonObject> Metrics = ComputeMetrics(FrameTimes);
	for (const TPair<FString, TSharedPtr<FJsonValue>>& Pair : Metrics->Values)
	{
		Obj->SetField(Pair.Key, Pair.Value);
	}
	Obj->SetNumberField(TEXT("measured_duration_seconds"),
						Metrics->GetNumberField(TEXT("duration_seconds")));

	// Память: пик физической ОЗУ и текстурная память RHI.
	TSharedRef<FJsonObject> Memory = MakeShared<FJsonObject>();
	const FPlatformMemoryStats Stats = FPlatformMemory::GetStats();
	Memory->SetNumberField(TEXT("peak_physical_mb"), Stats.PeakUsedPhysical / (1024.0 * 1024.0));
	FTextureMemoryStats TextureStats;
	if (GDynamicRHI)
	{
		RHIGetTextureMemoryStats(TextureStats);
	}
	if (TextureStats.StreamingMemorySize > 0 || TextureStats.NonStreamingMemorySize > 0)
	{
		Memory->SetNumberField(TEXT("texture_streaming_mb"), TextureStats.StreamingMemorySize / (1024.0 * 1024.0));
		Memory->SetNumberField(TEXT("texture_nonstreaming_mb"),
							   TextureStats.NonStreamingMemorySize / (1024.0 * 1024.0));
		Memory->SetNumberField(TEXT("texture_pool_mb"), TextureStats.TexturePoolSize / (1024.0 * 1024.0));
		Memory->SetNumberField(TEXT("dedicated_video_mb"), TextureStats.DedicatedVideoMemory / (1024.0 * 1024.0));
		Memory->SetNumberField(TEXT("total_graphics_mb"), TextureStats.TotalGraphicsMemory / (1024.0 * 1024.0));
	}
	Obj->SetObjectField(TEXT("memory"), Memory);

	return SerializeJson(Obj);
}

void AVolchiyBenchmarkRunner::RequestQuit(int32 ExitCode)
{
	UE_LOG(LogVolchiyBenchmark, Display, TEXT("VB_BENCHMARK_EXIT %d"), ExitCode);
	FPlatformMisc::RequestExitWithStatus(false, static_cast<uint8>(ExitCode));
}
