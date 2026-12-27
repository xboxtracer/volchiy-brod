#include "VolchiySave.h"

#include "Dom/JsonObject.h"
#include "Dom/JsonValue.h"
#include "HAL/FileManager.h"
#include "Misc/DateTime.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Serialization/JsonWriter.h"

namespace VolchiySave
{
	namespace
	{
		using FObj = TSharedPtr<FJsonObject>;

		bool IsIntValue(double Value)
		{
			return FMath::IsFinite(Value) && FMath::FloorToDouble(Value) == Value;
		}

		/** Как str() в Godot: целые печатаются с «.0». */
		FString FmtNum(double Value)
		{
			if (FMath::IsFinite(Value) && FMath::FloorToDouble(Value) == Value)
			{
				return FString::Printf(TEXT("%.1f"), Value);
			}
			return FString::SanitizeFloat(Value);
		}

		void AddMissing(TArray<FString>& Errors, const TCHAR* Key)
		{
			Errors.Add(FString::Printf(TEXT("нет обязательного поля %s"), Key));
		}

		bool ReadNumber(const FObj& Obj, const TCHAR* Key, bool bInt, TArray<FString>& Errors, double& Out,
						const TCHAR* DisplayName = nullptr)
		{
			const TCHAR* Label = DisplayName ? DisplayName : Key;
			if (!Obj->HasField(Key))
			{
				AddMissing(Errors, Label);
				return false;
			}
			double Value = 0.0;
			if (!Obj->TryGetNumberField(Key, Value))
			{
				Errors.Add(FString::Printf(TEXT("%s: ожидается %s"), Label,
										   bInt ? TEXT("целое число") : TEXT("конечное число")));
				return false;
			}
			if (bInt ? !IsIntValue(Value) : !FMath::IsFinite(Value))
			{
				Errors.Add(FString::Printf(TEXT("%s: ожидается %s"), Label,
										   bInt ? TEXT("целое число") : TEXT("конечное число")));
				return false;
			}
			Out = Value;
			return true;
		}

		bool ReadString(const FObj& Obj, const TCHAR* Key, TArray<FString>& Errors, FString& Out,
						const TCHAR* DisplayName = nullptr)
		{
			const TCHAR* Label = DisplayName ? DisplayName : Key;
			if (!Obj->HasField(Key))
			{
				AddMissing(Errors, Label);
				return false;
			}
			if (!Obj->TryGetStringField(Key, Out))
			{
				Errors.Add(FString::Printf(TEXT("%s: ожидается строка"), Label));
				return false;
			}
			return true;
		}

		bool ReadObject(const FObj& Obj, const TCHAR* Key, TArray<FString>& Errors, FObj& Out)
		{
			if (!Obj->HasField(Key))
			{
				AddMissing(Errors, Key);
				return false;
			}
			const TSharedPtr<FJsonObject>* Sub = nullptr;
			if (!Obj->TryGetObjectField(Key, Sub) || Sub == nullptr)
			{
				Errors.Add(FString::Printf(TEXT("%s: ожидается объект"), Key));
				return false;
			}
			Out = *Sub;
			return true;
		}

		void CheckIntRange(TArray<FString>& Errors, const TCHAR* Key, int32 Value, int32 Lo, int32 Hi)
		{
			if (Value < Lo || Value > Hi)
			{
				Errors.Add(FString::Printf(TEXT("%s: значение вне диапазона %d..%d"), Key, Lo, Hi));
			}
		}

		void CheckFloatRange(TArray<FString>& Errors, const TCHAR* Key, double Value, double Lo, double Hi)
		{
			if (Value < Lo || Value > Hi)
			{
				Errors.Add(FString::Printf(TEXT("%s: значение вне диапазона %s..%s"), Key, *FmtNum(Lo),
										   *FmtNum(Hi)));
			}
		}

		bool ReadIntField(const FObj& Obj, const TCHAR* Key, int32 Lo, int32 Hi, TArray<FString>& Errors,
						  int32& Out, const TCHAR* DisplayName = nullptr)
		{
			double Value = 0.0;
			if (!ReadNumber(Obj, Key, true, Errors, Value, DisplayName))
			{
				return false;
			}
			Out = static_cast<int32>(Value);
			CheckIntRange(Errors, DisplayName ? DisplayName : Key, Out, Lo, Hi);
			return true;
		}

		bool ReadFloatField(const FObj& Obj, const TCHAR* Key, double Lo, double Hi, TArray<FString>& Errors,
							float& Out, const TCHAR* DisplayName = nullptr)
		{
			double Value = 0.0;
			if (!ReadNumber(Obj, Key, false, Errors, Value, DisplayName))
			{
				return false;
			}
			Out = static_cast<float>(Value);
			CheckFloatRange(Errors, DisplayName ? DisplayName : Key, Value, Lo, Hi);
			return true;
		}
	}

	FString SaveDir()
	{
		return FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("SaveGames"));
	}

	FString SlotPath(const FString& Name)
	{
		return FPaths::Combine(SaveDir(), Name);
	}

	FString MakeIso8601Utc(double UnixSeconds)
	{
		const FDateTime Time = FDateTime::FromUnixTimestamp(static_cast<int64>(FMath::FloorToDouble(UnixSeconds)));
		return FString::Printf(TEXT("%04d-%02d-%02dT%02d:%02d:%02dZ"), Time.GetYear(), Time.GetMonth(),
							   Time.GetDay(), Time.GetHour(), Time.GetMinute(), Time.GetSecond());
	}

	EVolchiySaveStatus ValidateJson(const FString& Text, FVolchiySaveData& OutData, TArray<FString>& OutErrors)
	{
		TSharedPtr<FJsonObject> Root;
		const TSharedRef<TJsonReader<>> Reader = TJsonReaderFactory<>::Create(Text);
		if (!FJsonSerializer::Deserialize(Reader, Root) || !Root.IsValid())
		{
			OutErrors.Add(TEXT("корень сохранения должен быть объектом"));
			return EVolchiySaveStatus::Invalid;
		}

		double VersionValue = 0.0;
		if (!Root->HasField(TEXT("version")))
		{
			OutErrors.Add(TEXT("нет обязательного поля version"));
			return EVolchiySaveStatus::Invalid;
		}
		if (!Root->TryGetNumberField(TEXT("version"), VersionValue) || !IsIntValue(VersionValue))
		{
			OutErrors.Add(TEXT("version: ожидается целое число"));
			return EVolchiySaveStatus::Invalid;
		}
		const int32 VersionNumber = static_cast<int32>(VersionValue);
		if (VersionNumber > Version)
		{
			OutErrors.Add(FString::Printf(TEXT("версия сохранения %d новее поддерживаемой %d"), VersionNumber, Version));
			return EVolchiySaveStatus::NewerVersion;
		}
		if (VersionNumber < 1)
		{
			OutErrors.Add(FString::Printf(TEXT("version: неизвестная версия %d"), VersionNumber));
			return EVolchiySaveStatus::Invalid;
		}
		if (VersionNumber < Version)
		{
			OutErrors.Add(FString::Printf(TEXT("version: требуется миграция с версии %d"), VersionNumber));
			return EVolchiySaveStatus::MigrationRequired;
		}

		FVolchiySaveData Data;
		Data.Version = VersionNumber;

		ReadIntField(Root, TEXT("seed"), 0, MaxSeed, OutErrors, Data.Seed);
		ReadIntField(Root, TEXT("kills"), 0, MaxKills, OutErrors, Data.Kills);

		if (ReadString(Root, TEXT("saved_at"), OutErrors, Data.SavedAt))
		{
			const int32 Length = Data.SavedAt.Len();
			if (Length < SavedAtMinLength || Length > SavedAtMaxLength)
			{
				OutErrors.Add(TEXT("saved_at: недопустимая длина строки"));
			}
		}

		ReadNumber(Root, TEXT("saved_at_unix"), false, OutErrors, Data.SavedAtUnix);
		CheckFloatRange(OutErrors, TEXT("saved_at_unix"), Data.SavedAtUnix, 1.0, MaxSavedAtUnix);

		float RawYaw = 0.0f;
		ReadFloatField(Root, TEXT("camera_yaw"), -CameraYawLimit, CameraYawLimit, OutErrors, RawYaw);
		Data.CameraYaw = FMath::UnwindRadians(RawYaw); // нормализация в (−π, π]

		if (FObj Player; ReadObject(Root, TEXT("player"), OutErrors, Player))
		{
			ReadFloatField(Player, TEXT("x"), -PositionLimit, PositionLimit, OutErrors, Data.PlayerX,
						   TEXT("player.x"));
			ReadFloatField(Player, TEXT("z"), -PositionLimit, PositionLimit, OutErrors, Data.PlayerZ,
						   TEXT("player.z"));
			ReadIntField(Player, TEXT("hp"), 1, WarriorMaxHp, OutErrors, Data.PlayerHp, TEXT("player.hp"));
		}

		if (FObj Wolf; ReadObject(Root, TEXT("wolf"), OutErrors, Wolf))
		{
			FString State;
			if (ReadString(Wolf, TEXT("state"), OutErrors, State, TEXT("wolf.state")))
			{
				Data.WolfState = State;
				if (State.Len() < 1 || State.Len() > 16)
				{
					OutErrors.Add(TEXT("wolf.state: недопустимая длина строки"));
				}
				else if (State != TEXT("alive") && State != TEXT("dead"))
				{
					OutErrors.Add(TEXT("wolf.state: допустимо только alive или dead"));
				}
			}
			ReadFloatField(Wolf, TEXT("x"), -PositionLimit, PositionLimit, OutErrors, Data.WolfX,
						   TEXT("wolf.x"));
			ReadFloatField(Wolf, TEXT("z"), -PositionLimit, PositionLimit, OutErrors, Data.WolfZ,
						   TEXT("wolf.z"));
			ReadIntField(Wolf, TEXT("hp"), 0, WolfMaxHp, OutErrors, Data.WolfHp, TEXT("wolf.hp"));

			if (Data.WolfState == TEXT("dead") && Data.WolfHp != 0)
			{
				OutErrors.Add(TEXT("wolf.hp: у поверженного волка должно быть 0"));
			}
			else if (Data.WolfState == TEXT("alive") && Data.WolfHp < 1)
			{
				OutErrors.Add(TEXT("wolf.hp: живой волк должен иметь здоровье не меньше 1"));
			}
		}

		if (OutErrors.Num() > 0)
		{
			return EVolchiySaveStatus::Invalid;
		}
		OutData = Data;
		return EVolchiySaveStatus::Ok;
	}

	FString ToJson(const FVolchiySaveData& Data)
	{
		const TSharedRef<FJsonObject> Root = MakeShared<FJsonObject>();
		Root->SetNumberField(TEXT("version"), Data.Version);
		Root->SetNumberField(TEXT("seed"), Data.Seed);
		Root->SetStringField(TEXT("saved_at"), Data.SavedAt);
		Root->SetNumberField(TEXT("saved_at_unix"), Data.SavedAtUnix);
		Root->SetNumberField(TEXT("kills"), Data.Kills);

		const TSharedRef<FJsonObject> Player = MakeShared<FJsonObject>();
		Player->SetNumberField(TEXT("x"), Data.PlayerX);
		Player->SetNumberField(TEXT("z"), Data.PlayerZ);
		Player->SetNumberField(TEXT("hp"), Data.PlayerHp);
		Root->SetObjectField(TEXT("player"), Player);

		const TSharedRef<FJsonObject> Wolf = MakeShared<FJsonObject>();
		Wolf->SetStringField(TEXT("state"), Data.WolfState);
		Wolf->SetNumberField(TEXT("x"), Data.WolfX);
		Wolf->SetNumberField(TEXT("z"), Data.WolfZ);
		Wolf->SetNumberField(TEXT("hp"), Data.WolfHp);
		Root->SetObjectField(TEXT("wolf"), Wolf);

		Root->SetNumberField(TEXT("camera_yaw"), Data.CameraYaw);

		FString Out;
		const TSharedRef<TJsonWriter<TCHAR, TPrettyJsonPrintPolicy<TCHAR>>> Writer =
			TJsonWriterFactory<TCHAR, TPrettyJsonPrintPolicy<TCHAR>>::Create(&Out);
		FJsonSerializer::Serialize(Root, Writer);
		Out.AppendChar(TEXT('\n'));
		return Out;
	}

	FVolchiySaveResult LoadFile(const FString& Path, bool bAllowBackup)
	{
		FVolchiySaveResult Result;
		Result.Path = Path;
		IFileManager& Files = IFileManager::Get();
		const FString Backup = Path + TEXT(".bak");
		const bool bPrimaryExists = Files.FileExists(*Path);
		const bool bBackupExists = bAllowBackup && Files.FileExists(*Backup);

		FVolchiySaveResult PrimaryFailure;
		bool bHasPrimaryFailure = false;

		if (bPrimaryExists)
		{
			FString Text;
			if (!FFileHelper::LoadFileToString(Text, *Path))
			{
				PrimaryFailure.Status = EVolchiySaveStatus::Invalid;
				PrimaryFailure.Errors.Add(TEXT("не удалось открыть файл"));
				bHasPrimaryFailure = true;
			}
			else
			{
				TArray<FString> Errors;
				FVolchiySaveData Data;
				const EVolchiySaveStatus Status = ValidateJson(Text, Data, Errors);
				if (Status == EVolchiySaveStatus::Ok)
				{
					Result.Status = EVolchiySaveStatus::Ok;
					Result.Data = Data;
					Result.Source = TEXT("primary");
					return Result;
				}
				if (Status == EVolchiySaveStatus::NewerVersion)
				{
					Result.Status = EVolchiySaveStatus::NewerVersion;
					Result.Errors = Errors;
					Result.Message = TEXT("Сохранение создано более новой версией игры; старый .bak не используется.");
					return Result;
				}
				PrimaryFailure.Status = Status;
				PrimaryFailure.Errors = Errors;
				bHasPrimaryFailure = true;
			}
		}

		if (bBackupExists)
		{
			FString Text;
			if (FFileHelper::LoadFileToString(Text, *Backup))
			{
				TArray<FString> Errors;
				FVolchiySaveData Data;
				const EVolchiySaveStatus Status = ValidateJson(Text, Data, Errors);
				if (Status == EVolchiySaveStatus::Ok)
				{
					Result.Status = EVolchiySaveStatus::Ok;
					Result.Data = Data;
					Result.Source = TEXT("backup");
					Result.bUsedBackup = true;
					Result.Message = bPrimaryExists
						? TEXT("Основной файл сохранения повреждён — загружена резервная копия .bak.")
						: TEXT("Основной файл сохранения отсутствует — загружена резервная копия .bak.");
					return Result;
				}
				if (Status == EVolchiySaveStatus::NewerVersion)
				{
					Result.Status = EVolchiySaveStatus::NewerVersion;
					Result.Errors = Errors;
					Result.Message = TEXT("Резервная копия создана более новой версией игры и не загружается.");
					return Result;
				}
				if (!bPrimaryExists)
				{
					PrimaryFailure.Status = Status;
					PrimaryFailure.Errors = Errors;
					bHasPrimaryFailure = true;
				}
			}
		}

		if (!bPrimaryExists && !bBackupExists)
		{
			Result.Status = EVolchiySaveStatus::Missing;
			Result.Message = TEXT("Файл сохранения не найден.");
			return Result;
		}

		Result.Status = EVolchiySaveStatus::Invalid;
		Result.Errors = bHasPrimaryFailure ? PrimaryFailure.Errors : TArray<FString>();
		Result.Message = TEXT("Сохранение повреждено или не прошло проверку; резервная копия не найдена или тоже повреждена.");
		return Result;
	}

	FVolchiySaveResult LoadFreshest(const TArray<FString>& Paths)
	{
		FVolchiySaveResult Best;
		FVolchiySaveResult Fallback;
		bool bHasBest = false;
		bool bHasFallback = false;

		for (const FString& Path : Paths)
		{
			const FVolchiySaveResult Result = LoadFile(Path, true);
			if (Result.IsOk())
			{
				if (!bHasBest || Result.Data.SavedAtUnix > Best.Data.SavedAtUnix)
				{
					Best = Result;
					bHasBest = true;
				}
				continue;
			}
			if (Result.Status == EVolchiySaveStatus::NewerVersion)
			{
				return Result;
			}
			if (!bHasFallback || (Fallback.Status == EVolchiySaveStatus::Missing && Result.Status == EVolchiySaveStatus::Invalid))
			{
				Fallback = Result;
				bHasFallback = true;
			}
		}

		if (bHasBest)
		{
			return Best;
		}
		if (bHasFallback)
		{
			return Fallback;
		}
		FVolchiySaveResult Empty;
		Empty.Status = EVolchiySaveStatus::Missing;
		Empty.Message = TEXT("Файлы сохранений не найдены.");
		return Empty;
	}

	FVolchiySaveWrite SaveAtomic(const FString& Path, const FVolchiySaveData& Data)
	{
		FVolchiySaveWrite Write;
		IFileManager& Files = IFileManager::Get();
		const FString Json = ToJson(Data);

		TArray<FString> Errors;
		FVolchiySaveData Checked;
		if (ValidateJson(Json, Checked, Errors) != EVolchiySaveStatus::Ok)
		{
			Write.Errors = Errors;
			Write.Message = TEXT("Данные не прошли проверку.");
			return Write;
		}

		const FString Directory = FPaths::GetPath(Path);
		const FString Tmp = Path + TEXT(".tmp");
		const FString Backup = Path + TEXT(".bak");
		Files.MakeDirectory(*Directory, true);

		if (!FFileHelper::SaveStringToFile(Json, *Tmp, FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM))
		{
			Write.Message = TEXT("Не удалось записать временный файл сохранения.");
			return Write;
		}

		// Контрольное чтение временного файла.
		FString VerifyText;
		TArray<FString> VerifyErrors;
		FVolchiySaveData VerifyData;
		if (!FFileHelper::LoadFileToString(VerifyText, *Tmp) ||
			ValidateJson(VerifyText, VerifyData, VerifyErrors) != EVolchiySaveStatus::Ok)
		{
			Files.Delete(*Tmp, false, true, true);
			Write.Message = TEXT("Временный файл не прошёл контрольное чтение.");
			return Write;
		}

		// Старый основной файл → .bak (прежний .bak удаляется).
		if (Files.FileExists(*Path))
		{
			if (Files.FileExists(*Backup))
			{
				if (!Files.Delete(*Backup, false, true, true))
				{
					Files.Delete(*Tmp, false, true, true);
					Write.Message = TEXT("Не удалось обновить резервную копию.");
					return Write;
				}
			}
			if (!Files.Move(*Backup, *Path, true, true))
			{
				Files.Delete(*Tmp, false, true, true);
				Write.Message = TEXT("Не удалось сохранить резервную копию.");
				return Write;
			}
		}

		// Временный → основной (с откатом при неудаче).
		if (!Files.Move(*Path, *Tmp, true, true))
		{
			if (!Files.FileExists(*Path) && Files.FileExists(*Backup))
			{
				Files.Move(*Path, *Backup, true, true);
			}
			Files.Delete(*Tmp, false, true, true);
			Write.Message = TEXT("Не удалось заменить файл сохранения.");
			return Write;
		}

		Write.bOk = true;
		Write.Message = TEXT("Сохранение записано.");
		return Write;
	}
}
