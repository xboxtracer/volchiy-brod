#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"

#include "VolchiyBenchmark.generated.h"

class AVolchiyHero;
class AVolchiyWolf;

/** Разобранные аргументы командной строки замера (порт benchmark_runner.gd:parse_args). */
struct FVolchiyBenchArgs
{
	bool bBenchmark = false;
	float Seconds = 15.0f;
	int32 Width = 1280;
	int32 Height = 720;
	FString Output;
	FString Screenshot;
	/** Профиль качества (low/medium/high); пусто — оставить сохранённый в settings.cfg. */
	FString Quality;
	/** 1 — снимать кадр вместе с HUD (как Godot-эталон), 0 — только 3D-вид. */
	int32 Hud = 1;
	TArray<FString> Errors;
};

/**
 * Автономный замер вертикального среза — порт godot/scripts/benchmark_runner.gd.
 *
 * Запуск упакованного `.exe` (после выпечки этапа 6):
 *   VolchiyBrod.exe -vbbench -vbbench-seconds=15 -vbbench-width=1920 -vbbench-height=1080
 *     -vbbench-quality=high -vbbench-output=C:\abs\bench.json -vbbench-screenshot=C:\abs\bench.png
 *
 * Сценарий без GUI-ввода: сближение с волком, «дыхание» камеры (yaw/pitch/дистанция),
 * удары; после победы или гибели героя — новый поход. Перед замером — прогрев
 * (2 с и не меньше 60 кадров), затем N секунд: кадровые времена, avg/1% low/p95,
 * выпечка PNG и JSON, выход с кодом 0 (или 1 при ошибке).
 *
 * Флаг назван `-vbbench`, а не `-benchmark`: у UE уже есть собственный `-benchmark`
 * (`FApp::SetBenchmarking`), который включает фиксированный шаг времени и меняет
 * способ подсчёта кадров в `stat unit` — для честного FPS это недопустимо (см. журнал §6).
 * Реальных слотов сохранений не читает и не пишет: автосохранение на время прогона
 * выключается полем `bAutosaveEnabled` (без записи `settings.cfg`).
 */
UCLASS()
class VOLCHIYBRODUE_API AVolchiyBenchmarkRunner : public AActor
{
	GENERATED_BODY()

public:
	AVolchiyBenchmarkRunner();

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;

	/** Разбор строки аргументов → JSON. Для тестов без запуска окна. */
	UFUNCTION(BlueprintCallable, Category = "Volchiy|Benchmark")
	static FString ParseArgsJson(const FString& RawArgs);

	/** Метрики по временам кадров (мс) → JSON. Для тестов без запуска окна. */
	UFUNCTION(BlueprintCallable, Category = "Volchiy|Benchmark")
	static FString MetricsJson(const TArray<float>& FrameTimesMs);

	/**
	 * Масштаб суперсэмплинга: если окно урезано дисплеем (Actual меньше Requested),
	 * возвращает `r.ScreenPercentage`, дающий ту же пиксельную нагрузку (≥100 и ≤400),
	 * иначе 100. Для тестов без запуска окна.
	 */
	UFUNCTION(BlueprintCallable, Category = "Volchiy|Benchmark")
	static float SupersampleScreenPercentage(int32 ReqWidth, int32 ReqHeight, int32 ActualWidth,
											 int32 ActualHeight);

private:
	FVolchiyBenchArgs Config;
	FString Phase;
	double PhaseStart = 0.0;
	double LastTime = 0.0;
	double ScenarioTime = 0.0;
	double RestartDelay = 0.0;
	double ScreenshotDeadline = 0.0;
	double ScreenshotRequestAt = 0.0;
	bool bScreenshotRequested = false;
	/** Фактический размер окна/вида (на панели 1920×1080 может быть меньше запрошенного). */
	int32 PresentWidth = 0;
	int32 PresentHeight = 0;
	/** Запрошенный размер больше рабочего стола: нагрузка задана суперсэмплингом. */
	bool bSupersampled = false;
	float AppliedScreenPercentage = 100.0f;
	/** Фактический размер окна уже выяснен (попытка сделана один раз). */
	bool bDisplayResolveAttempted = false;
	TArray<float> FrameTimes;
	int32 WarmupFrames = 0;
	int32 RunFrames = 0;
	TArray<FString> Errors;

	TWeakObjectPtr<AVolchiyHero> Hero;
	TWeakObjectPtr<AVolchiyWolf> Wolf;

	void ApplyDisplayConfig();
	bool ResolveDisplaySize();
	void DriveScenario(float DeltaSeconds);
	void UpdateCamera(float DeltaSeconds);
	void ReleaseInputs();
	void Finish();
	void HandleScreenshotProcessed();
	void Finalize(bool bFailEarly);
	void RequestQuit(int32 ExitCode);
	FString BuildReportJson(int32 ShotW, int32 ShotH) const;
};
