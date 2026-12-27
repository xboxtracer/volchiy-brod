#include "VolchiySettings.h"

#include "HAL/FileManager.h"
#include "Misc/ConfigCacheIni.h"
#include "Misc/Paths.h"

namespace VolchiySettings
{
	namespace
	{
		const TCHAR* SectionGame = TEXT("game");
		const TCHAR* SectionVideo = TEXT("video");
	}

	FString SettingsFile()
	{
		return FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("settings.cfg"));
	}

	bool LoadAutosave()
	{
		bool bValue = true;
		GConfig->GetBool(SectionGame, TEXT("autosave"), bValue, SettingsFile());
		return bValue;
	}

	void SaveAutosave(bool bOn)
	{
		const FString File = SettingsFile();
		IFileManager::Get().MakeDirectory(*FPaths::GetPath(File), true);
		GConfig->SetBool(SectionGame, TEXT("autosave"), bOn, File);
		GConfig->Flush(false, File);
	}

	FString LoadQuality()
	{
		FString Value;
		GConfig->GetString(SectionVideo, TEXT("quality"), Value, SettingsFile());
		Value = Value.ToLower();
		return IsValidQuality(Value) ? Value : TEXT("medium");
	}

	void SaveQuality(const FString& Id)
	{
		const FString File = SettingsFile();
		IFileManager::Get().MakeDirectory(*FPaths::GetPath(File), true);
		GConfig->SetString(SectionVideo, TEXT("quality"), *(IsValidQuality(Id) ? Id : TEXT("medium")), File);
		GConfig->Flush(false, File);
	}

	FVolchiyDisplay LoadDisplay()
	{
		FVolchiyDisplay Display;
		GConfig->GetBool(SectionVideo, TEXT("fullscreen"), Display.bFullscreen, SettingsFile());

		FString Resolution;
		if (GConfig->GetString(SectionVideo, TEXT("resolution"), Resolution, SettingsFile()))
		{
			// Формат "1920x1080".
			FString Left;
			FString Right;
			if (Resolution.Split(TEXT("x"), &Left, &Right))
			{
				const FIntPoint Parsed(FCString::Atoi(*Left), FCString::Atoi(*Right));
				if (IsAllowedResolution(Parsed))
				{
					Display.Width = Parsed.X;
					Display.Height = Parsed.Y;
				}
			}
		}
		return Display;
	}

	void SaveDisplay(bool bFullscreen, int32 Width, int32 Height)
	{
		const FString File = SettingsFile();
		IFileManager::Get().MakeDirectory(*FPaths::GetPath(File), true);
		const FIntPoint Size = IsAllowedResolution(FIntPoint(Width, Height)) ? FIntPoint(Width, Height)
																			: FIntPoint(1280, 720);
		GConfig->SetBool(SectionVideo, TEXT("fullscreen"), bFullscreen, File);
		GConfig->SetString(SectionVideo, TEXT("resolution"),
						   *FString::Printf(TEXT("%dx%d"), Size.X, Size.Y), File);
		GConfig->Flush(false, File);
	}

	const TArray<FIntPoint>& Resolutions()
	{
		static const TArray<FIntPoint> List = {
			FIntPoint(1280, 720), FIntPoint(1366, 768), FIntPoint(1600, 900),
			FIntPoint(1920, 1080), FIntPoint(2560, 1440), FIntPoint(3840, 2160)};
		return List;
	}

	FString ResolutionLabel(const FIntPoint& Size)
	{
		return FString::Printf(TEXT("%d × %d"), Size.X, Size.Y);
	}

	bool IsAllowedResolution(const FIntPoint& Size)
	{
		return Size.X >= 320 && Size.X <= 7680 && Size.Y >= 180 && Size.Y <= 4320;
	}

	const TArray<FString>& QualityOrder()
	{
		static const TArray<FString> List = {TEXT("low"), TEXT("medium"), TEXT("high")};
		return List;
	}

	bool IsValidQuality(const FString& Id)
	{
		return QualityOrder().Contains(Id);
	}

	FString QualityTitle(const FString& Id)
	{
		if (Id == TEXT("low"))
		{
			return TEXT("Низкая");
		}
		if (Id == TEXT("high"))
		{
			return TEXT("Высокая");
		}
		return TEXT("Средняя");
	}

	FString QualityNote(const FString& Id)
	{
		if (Id == TEXT("low"))
		{
			return TEXT("Облегчённый режим: масштаб 3D 0.8×, тени 1024, 2 каскада, дальность 140 м.");
		}
		if (Id == TEXT("high"))
		{
			return TEXT("MSAA 2×, тени 4096, 4 каскада, 96 м, дальность 230 м. Для дискретной видеокарты; на HD 620 не включать.");
		}
		return TEXT("Исходные настройки среза: тени 2048, 2 каскада, 58 м, туман 0.011. 60 FPS на HD 620.");
	}

	FVolchiyQualityPreset GetPreset(const FString& Id)
	{
		FVolchiyQualityPreset Preset;
		if (Id == TEXT("low"))
		{
			Preset.Id = TEXT("low");
			Preset.Title = TEXT("Низкая");
			Preset.RenderScale = 0.8f;
			Preset.Msaa = 0;
			Preset.ShadowAtlas = 1024;
			Preset.ShadowSplits = 2;
			Preset.ShadowMaxDistance = 42.0f;
			Preset.ShadowSplit1 = 0.32f;
			Preset.ShadowSplit2 = 0.30f;
			Preset.ShadowSplit3 = 0.55f;
			Preset.FogDensity = 0.013f;
			Preset.CameraFar = 140.0f;
			Preset.ScalabilityLevel = 0; // Low
		}
		else if (Id == TEXT("high"))
		{
			Preset.Id = TEXT("high");
			Preset.Title = TEXT("Высокая");
			Preset.RenderScale = 1.0f;
			Preset.Msaa = 2;
			Preset.ShadowAtlas = 4096;
			Preset.ShadowSplits = 4;
			Preset.ShadowMaxDistance = 96.0f;
			Preset.ShadowSplit1 = 0.12f;
			Preset.ShadowSplit2 = 0.32f;
			Preset.ShadowSplit3 = 0.62f;
			Preset.FogDensity = 0.009f;
			Preset.CameraFar = 230.0f;
			Preset.ScalabilityLevel = 3; // Epic
		}
		return Preset; // low/high переопределили; иначе остаётся medium
	}
}
