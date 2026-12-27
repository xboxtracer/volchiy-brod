#include "Game/VolchiyHud.h"

#include "Blueprint/WidgetTree.h"
#include "Components/Border.h"
#include "Components/Button.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/CheckBox.h"
#include "Components/ComboBoxString.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/ProgressBar.h"
#include "Components/SizeBox.h"
#include "Components/Slider.h"
#include "Components/Spacer.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Game/VolchiyAudio.h"
#include "Game/VolchiyGameMode.h"
#include "Game/VolchiyHero.h"
#include "Game/VolchiySettings.h"
#include "Game/VolchiyWolf.h"
#include "GameFramework/GameUserSettings.h"
#include "Misc/App.h"
#include "Styling/CoreStyle.h"
#include "UnrealEngine.h"

// GAverageFPS определён в Engine (UnrealEngine.cpp) без объявления в заголовке.
extern ENGINE_API float GAverageFPS;

namespace
{
	const FLinearColor TextColor(0.93f, 0.92f, 0.88f, 1.0f);
	const FLinearColor MutedColor(0.72f, 0.75f, 0.77f, 1.0f);
	const FLinearColor PlayerBarColor(0.68f, 0.22f, 0.18f, 1.0f);
	const FLinearColor WolfBarColor(0.76f, 0.46f, 0.18f, 1.0f);
	const FLinearColor BannerTitleColor(0.96f, 0.92f, 0.84f, 1.0f);
	const FLinearColor BannerSubtitleColor(0.93f, 0.90f, 0.84f, 1.0f);
	const FLinearColor HintColor(0.86f, 0.86f, 0.82f, 1.0f);
	const FLinearColor FpsColor(0.88f, 0.90f, 0.86f, 1.0f);

	constexpr float MessageFade = 0.6f;
	constexpr float FpsRefresh = 0.25f;

	const TCHAR* ControlsHint =
		TEXT("WASD — идти · Shift — бежать · мышь — камера · колесо — обзор\n")
		TEXT("ЛКМ / J — удар · F5 — сохранить · F9 — загрузить · F3 — FPS · Esc — пауза");
}

const TArray<FName>& UVolchiyHudWidget::BusOrder()
{
	static const TArray<FName> Order = {TEXT("Master"), TEXT("Music"), TEXT("SFX"),
										TEXT("Ambience"), TEXT("UI")};
	return Order;
}

TSharedRef<SWidget> UVolchiyHudWidget::RebuildWidget()
{
	// WidgetTree создаётся в Initialize(); строим дерево до Super, чтобы первый же
	// TakeWidget() отдал готовый Slate (в NativeConstruct это уже поздно).
	Initialize();
	BuildTree();
	// Сам HUD кликов не ловит: кликабельны только элементы меню паузы.
	SetVisibility(ESlateVisibility::SelfHitTestInvisible);
	return Super::RebuildWidget();
}

UTextBlock* UVolchiyHudWidget::MakeLabel(const FString& Text, int32 Size, const FLinearColor& Color)
{
	UTextBlock* Label = WidgetTree->ConstructWidget<UTextBlock>();
	Label->SetText(FText::FromString(Text));
	Label->SetFont(FCoreStyle::GetDefaultFontStyle(TEXT("Regular"), Size));
	Label->SetColorAndOpacity(FSlateColor(Color));
	Label->SetVisibility(ESlateVisibility::HitTestInvisible);
	return Label;
}

UHorizontalBox* UVolchiyHudWidget::AddHealthRow(UVerticalBox* Parent, const FString& Title,
												const FLinearColor& Color, TObjectPtr<UProgressBar>& OutBar,
												TObjectPtr<UTextBlock>& OutValue)
{
	UHorizontalBox* Row = WidgetTree->ConstructWidget<UHorizontalBox>();

	USizeBox* NameBox = WidgetTree->ConstructWidget<USizeBox>();
	NameBox->SetWidthOverride(96.0f);
	NameBox->AddChild(MakeLabel(Title, 15, TextColor));
	Row->AddChild(NameBox);

	UProgressBar* Bar = WidgetTree->ConstructWidget<UProgressBar>();
	Bar->SetPercent(1.0f);
	Bar->SetFillColorAndOpacity(Color);
	Bar->SetVisibility(ESlateVisibility::HitTestInvisible);
	UHorizontalBoxSlot* BarSlot = Cast<UHorizontalBoxSlot>(Row->AddChild(Bar));
	if (BarSlot)
	{
		BarSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		BarSlot->SetPadding(FMargin(8.0f, 0.0f, 8.0f, 0.0f));
		BarSlot->SetVerticalAlignment(VAlign_Center);
	}
	OutBar = Bar;

	UTextBlock* Value = MakeLabel(TEXT("100 / 100"), 15, TextColor);
	Value->SetJustification(ETextJustify::Right);
	USizeBox* ValueBox = WidgetTree->ConstructWidget<USizeBox>();
	ValueBox->SetWidthOverride(84.0f);
	ValueBox->AddChild(Value);
	Row->AddChild(ValueBox);
	OutValue = Value;

	if (UVerticalBoxSlot* RowSlot = Cast<UVerticalBoxSlot>(Parent->AddChild(Row)))
	{
		RowSlot->SetPadding(FMargin(0.0f, 0.0f, 0.0f, 6.0f));
		RowSlot->SetHorizontalAlignment(HAlign_Fill);
	}
	return Row;
}

void UVolchiyHudWidget::BuildStatsPanel()
{
	UBorder* Panel = WidgetTree->ConstructWidget<UBorder>();
	Panel->SetBrushColor(FLinearColor(0.04f, 0.055f, 0.065f, 0.72f));
	Panel->SetPadding(FMargin(12.0f));
	Panel->SetVisibility(ESlateVisibility::HitTestInvisible);
	if (UCanvasPanelSlot* PanelSlot = Canvas->AddChildToCanvas(Panel))
	{
		PanelSlot->SetAnchors(FAnchors(0.0f, 0.0f, 0.0f, 0.0f));
		PanelSlot->SetAlignment(FVector2D(0.0f, 0.0f));
		PanelSlot->SetAutoSize(true);
		PanelSlot->SetPosition(FVector2D(18.0f, 16.0f));
	}

	UVerticalBox* Box = WidgetTree->ConstructWidget<UVerticalBox>();
	Panel->AddChild(Box);

	AddHealthRow(Box, TEXT("Здоровье"), PlayerBarColor, PlayerBar, PlayerValueLabel);
	WolfRow = AddHealthRow(Box, TEXT("Волк"), WolfBarColor, WolfBar, WolfValueLabel);

	WolfStateLabel = MakeLabel(TEXT("Волк: настороже"), 13, MutedColor);
	if (UVerticalBoxSlot* PanelSlot = Cast<UVerticalBoxSlot>(Box->AddChild(WolfStateLabel)))
	{
		PanelSlot->SetPadding(FMargin(0.0f, 0.0f, 0.0f, 0.0f));
	}
}

void UVolchiyHudWidget::BuildControlsHint()
{
	UBorder* Panel = WidgetTree->ConstructWidget<UBorder>();
	Panel->SetBrushColor(FLinearColor(0.04f, 0.055f, 0.065f, 0.62f));
	Panel->SetPadding(FMargin(10.0f));
	Panel->SetVisibility(ESlateVisibility::HitTestInvisible);
	if (UCanvasPanelSlot* PanelSlot = Canvas->AddChildToCanvas(Panel))
	{
		PanelSlot->SetAnchors(FAnchors(0.0f, 1.0f, 0.0f, 1.0f));
		PanelSlot->SetAlignment(FVector2D(0.0f, 1.0f));
		PanelSlot->SetAutoSize(true);
		PanelSlot->SetPosition(FVector2D(18.0f, -16.0f));
	}
	UTextBlock* Label = MakeLabel(ControlsHint, 13, HintColor);
	Panel->AddChild(Label);
}

void UVolchiyHudWidget::BuildBanner()
{
	UBorder* Root = WidgetTree->ConstructWidget<UBorder>();
	Root->SetBrushColor(FLinearColor(0.0f, 0.0f, 0.0f, 0.0f));
	Root->SetHorizontalAlignment(HAlign_Center);
	Root->SetVerticalAlignment(VAlign_Center);
	Root->SetVisibility(ESlateVisibility::Collapsed);
	BannerRoot = Root;
	if (UCanvasPanelSlot* PanelSlot = Canvas->AddChildToCanvas(Root))
	{
		PanelSlot->SetAnchors(FAnchors(0.0f, 0.0f, 1.0f, 1.0f));
		PanelSlot->SetOffsets(FMargin(0.0f));
	}

	UVerticalBox* Box = WidgetTree->ConstructWidget<UVerticalBox>();
	Root->AddChild(Box);

	BannerTitle = MakeLabel(TEXT(""), 44, BannerTitleColor);
	BannerTitle->SetJustification(ETextJustify::Center);
	if (UVerticalBoxSlot* PanelSlot = Cast<UVerticalBoxSlot>(Box->AddChild(BannerTitle)))
	{
		PanelSlot->SetHorizontalAlignment(HAlign_Center);
		PanelSlot->SetPadding(FMargin(0.0f, 0.0f, 0.0f, 6.0f));
	}
	BannerSubtitle = MakeLabel(TEXT(""), 19, BannerSubtitleColor);
	BannerSubtitle->SetJustification(ETextJustify::Center);
	if (UVerticalBoxSlot* PanelSlot = Cast<UVerticalBoxSlot>(Box->AddChild(BannerSubtitle)))
	{
		PanelSlot->SetHorizontalAlignment(HAlign_Center);
	}
}

void UVolchiyHudWidget::BuildStatusLabel()
{
	StatusLabel = MakeLabel(TEXT(""), 16, TextColor);
	StatusLabel->SetJustification(ETextJustify::Center);
	StatusLabel->SetColorAndOpacity(FSlateColor(FLinearColor(TextColor.R, TextColor.G, TextColor.B, 0.0f)));
	if (UCanvasPanelSlot* PanelSlot = Canvas->AddChildToCanvas(StatusLabel))
	{
		PanelSlot->SetAnchors(FAnchors(0.5f, 0.0f, 0.5f, 0.0f));
		PanelSlot->SetAlignment(FVector2D(0.5f, 0.0f));
		PanelSlot->SetAutoSize(true);
		PanelSlot->SetPosition(FVector2D(0.0f, 138.0f));
	}
}

void UVolchiyHudWidget::BuildFpsLabel()
{
	FpsLabel = MakeLabel(TEXT(""), 14, FpsColor);
	FpsLabel->SetJustification(ETextJustify::Right);
	FpsLabel->SetVisibility(ESlateVisibility::Collapsed);
	if (UCanvasPanelSlot* PanelSlot = Canvas->AddChildToCanvas(FpsLabel))
	{
		PanelSlot->SetAnchors(FAnchors(1.0f, 0.0f, 1.0f, 0.0f));
		PanelSlot->SetAlignment(FVector2D(1.0f, 0.0f));
		PanelSlot->SetAutoSize(true);
		PanelSlot->SetPosition(FVector2D(-18.0f, 16.0f));
	}
}

void UVolchiyHudWidget::BuildVolumeRow(UVerticalBox* Parent, FName Bus, const FString& Label)
{
	UHorizontalBox* Row = WidgetTree->ConstructWidget<UHorizontalBox>();

	USizeBox* LabelBox = WidgetTree->ConstructWidget<USizeBox>();
	LabelBox->SetWidthOverride(150.0f);
	LabelBox->AddChild(MakeLabel(Label, 15, TextColor));
	Row->AddChild(LabelBox);

	float Initial = 1.0f;
	if (Game.IsValid() && Game->GetAudio())
	{
		Initial = Game->GetAudio()->GetBusSlider(Bus);
	}

	USlider* Slider = WidgetTree->ConstructWidget<USlider>();
	Slider->SetMinValue(0.0f);
	Slider->SetMaxValue(1.0f);
	Slider->SetStepSize(0.01f);
	Slider->SetValue(Initial);
	Sliders.Add(Bus, Slider);
	if (UHorizontalBoxSlot* PanelSlot = Cast<UHorizontalBoxSlot>(Row->AddChild(Slider)))
	{
		PanelSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		PanelSlot->SetPadding(FMargin(8.0f, 0.0f, 8.0f, 0.0f));
		PanelSlot->SetVerticalAlignment(VAlign_Center);
	}

	UTextBlock* Percent = MakeLabel(FString::Printf(TEXT("%d%%"), FMath::RoundToInt(Initial * 100.0f)),
									15, TextColor);
	Percent->SetJustification(ETextJustify::Right);
	USizeBox* PercentBox = WidgetTree->ConstructWidget<USizeBox>();
	PercentBox->SetWidthOverride(56.0f);
	PercentBox->AddChild(Percent);
	Row->AddChild(PercentBox);
	PercentLabels.Add(Bus, Percent);

	if (Bus == TEXT("Master"))
	{
		Slider->OnValueChanged.AddDynamic(this, &UVolchiyHudWidget::HandleVolumeMaster);
	}
	else if (Bus == TEXT("Music"))
	{
		Slider->OnValueChanged.AddDynamic(this, &UVolchiyHudWidget::HandleVolumeMusic);
	}
	else if (Bus == TEXT("SFX"))
	{
		Slider->OnValueChanged.AddDynamic(this, &UVolchiyHudWidget::HandleVolumeSfx);
	}
	else if (Bus == TEXT("Ambience"))
	{
		Slider->OnValueChanged.AddDynamic(this, &UVolchiyHudWidget::HandleVolumeAmbience);
	}
	else
	{
		Slider->OnValueChanged.AddDynamic(this, &UVolchiyHudWidget::HandleVolumeUi);
	}

	if (UVerticalBoxSlot* PanelSlot = Cast<UVerticalBoxSlot>(Parent->AddChild(Row)))
	{
		PanelSlot->SetPadding(FMargin(0.0f, 0.0f, 0.0f, 6.0f));
		PanelSlot->SetHorizontalAlignment(HAlign_Fill);
	}
}

void UVolchiyHudWidget::BuildPauseMenu()
{
	UBorder* Root = WidgetTree->ConstructWidget<UBorder>();
	Root->SetBrushColor(FLinearColor(0.02f, 0.03f, 0.04f, 0.78f));
	Root->SetHorizontalAlignment(HAlign_Center);
	Root->SetVerticalAlignment(VAlign_Center);
	Root->SetVisibility(ESlateVisibility::Collapsed);
	PauseRoot = Root;
	if (UCanvasPanelSlot* PanelSlot = Canvas->AddChildToCanvas(Root))
	{
		PanelSlot->SetAnchors(FAnchors(0.0f, 0.0f, 1.0f, 1.0f));
		PanelSlot->SetOffsets(FMargin(0.0f));
	}

	USizeBox* Size = WidgetTree->ConstructWidget<USizeBox>();
	Size->SetWidthOverride(640.0f);
	Root->AddChild(Size);

	UBorder* Panel = WidgetTree->ConstructWidget<UBorder>();
	Panel->SetBrushColor(FLinearColor(0.065f, 0.085f, 0.105f, 0.97f));
	Panel->SetPadding(FMargin(22.0f));
	Size->AddChild(Panel);

	UVerticalBox* Box = WidgetTree->ConstructWidget<UVerticalBox>();
	Panel->AddChild(Box);

	auto AddWidget = [this, Box](UWidget* Widget, float BottomPad)
	{
		if (UVerticalBoxSlot* PanelSlot = Cast<UVerticalBoxSlot>(Box->AddChild(Widget)))
		{
			PanelSlot->SetPadding(FMargin(0.0f, 0.0f, 0.0f, BottomPad));
			PanelSlot->SetHorizontalAlignment(HAlign_Fill);
		}
	};
	auto AddSpacer = [this, Box](float Height)
	{
		USpacer* Spacer = WidgetTree->ConstructWidget<USpacer>();
		Spacer->SetSize(FVector2D(0.0f, Height));
		Box->AddChild(Spacer);
	};
	auto AddFixed = [this](UWidget* Widget, float Width)
	{
		USizeBox* Fixed = WidgetTree->ConstructWidget<USizeBox>();
		Fixed->SetWidthOverride(Width);
		Fixed->AddChild(Widget);
		return Fixed;
	};

	UTextBlock* Title = MakeLabel(TEXT("Пауза"), 30, TextColor);
	Title->SetJustification(ETextJustify::Center);
	AddWidget(Title, 4.0f);
	AddWidget(MakeLabel(TEXT("Громкость"), 14, MutedColor), 6.0f);

	BuildVolumeRow(Box, TEXT("Master"), TEXT("Общая"));
	BuildVolumeRow(Box, TEXT("Music"), TEXT("Музыка"));
	BuildVolumeRow(Box, TEXT("SFX"), TEXT("Звуки боя"));
	BuildVolumeRow(Box, TEXT("Ambience"), TEXT("Окружение"));
	BuildVolumeRow(Box, TEXT("UI"), TEXT("Интерфейс"));

	AddSpacer(10.0f);

	// Качество.
	UHorizontalBox* QualityRow = WidgetTree->ConstructWidget<UHorizontalBox>();
	QualityRow->AddChild(AddFixed(MakeLabel(TEXT("Качество"), 15, TextColor), 150.0f));
	QualityOption = WidgetTree->ConstructWidget<UComboBoxString>();
	QualityOption->SetVisibility(ESlateVisibility::Visible);
	for (const FString& Id : VolchiySettings::QualityOrder())
	{
		QualityOption->AddOption(VolchiySettings::QualityTitle(Id));
	}
	QualityOption->OnSelectionChanged.AddDynamic(this, &UVolchiyHudWidget::HandleQualityChanged);
	if (UHorizontalBoxSlot* PanelSlot = Cast<UHorizontalBoxSlot>(QualityRow->AddChild(QualityOption)))
	{
		PanelSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		PanelSlot->SetPadding(FMargin(8.0f, 0.0f, 0.0f, 0.0f));
	}
	AddWidget(QualityRow, 4.0f);
	QualityNote = MakeLabel(TEXT(""), 13, MutedColor);
	QualityNote->SetAutoWrapText(true);
	AddWidget(QualityNote, 8.0f);

	AddSpacer(10.0f);

	// Полный экран.
	UHorizontalBox* FullscreenRow = WidgetTree->ConstructWidget<UHorizontalBox>();
	FullscreenRow->AddChild(AddFixed(MakeLabel(TEXT("Полный экран"), 15, TextColor), 150.0f));
	FullscreenCheck = WidgetTree->ConstructWidget<UCheckBox>();
	FullscreenCheck->SetVisibility(ESlateVisibility::Visible);
	FullscreenCheck->OnCheckStateChanged.AddDynamic(this, &UVolchiyHudWidget::HandleFullscreenChanged);
	FullscreenRow->AddChild(FullscreenCheck);
	FullscreenRow->AddChild(MakeLabel(TEXT("  Включить"), 15, TextColor));
	AddWidget(FullscreenRow, 6.0f);

	// Разрешение.
	UHorizontalBox* ResolutionRow = WidgetTree->ConstructWidget<UHorizontalBox>();
	ResolutionRow->AddChild(AddFixed(MakeLabel(TEXT("Разрешение"), 15, TextColor), 150.0f));
	ResolutionOption = WidgetTree->ConstructWidget<UComboBoxString>();
	ResolutionOption->SetVisibility(ESlateVisibility::Visible);
	ResolutionOption->OnSelectionChanged.AddDynamic(this, &UVolchiyHudWidget::HandleResolutionChanged);
	if (UHorizontalBoxSlot* PanelSlot = Cast<UHorizontalBoxSlot>(ResolutionRow->AddChild(ResolutionOption)))
	{
		PanelSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		PanelSlot->SetPadding(FMargin(8.0f, 0.0f, 0.0f, 0.0f));
	}
	AddWidget(ResolutionRow, 4.0f);
	DisplayNote = MakeLabel(TEXT(""), 13, MutedColor);
	DisplayNote->SetAutoWrapText(true);
	AddWidget(DisplayNote, 8.0f);

	AddSpacer(10.0f);

	// Автосохранение.
	UHorizontalBox* AutosaveRow = WidgetTree->ConstructWidget<UHorizontalBox>();
	AutosaveRow->AddChild(AddFixed(MakeLabel(TEXT("Автосохранение"), 15, TextColor), 150.0f));
	AutosaveCheck = WidgetTree->ConstructWidget<UCheckBox>();
	AutosaveCheck->SetVisibility(ESlateVisibility::Visible);
	AutosaveCheck->OnCheckStateChanged.AddDynamic(this, &UVolchiyHudWidget::HandleAutosaveChanged);
	AutosaveRow->AddChild(AutosaveCheck);
	AutosaveRow->AddChild(MakeLabel(TEXT("  Включить"), 15, TextColor));
	AddWidget(AutosaveRow, 4.0f);
	AutosaveNote = MakeLabel(TEXT(""), 13, MutedColor);
	AutosaveNote->SetAutoWrapText(true);
	AddWidget(AutosaveNote, 8.0f);

	AddSpacer(10.0f);

	// Кнопки.
	UHorizontalBox* Buttons = WidgetTree->ConstructWidget<UHorizontalBox>();
	auto MakeButton = [this](const FString& Text, FName HandlerName) -> UButton*
	{
		UButton* Button = WidgetTree->ConstructWidget<UButton>();
		Button->SetVisibility(ESlateVisibility::Visible);
		UTextBlock* Label = WidgetTree->ConstructWidget<UTextBlock>();
		Label->SetText(FText::FromString(Text));
		Label->SetFont(FCoreStyle::GetDefaultFontStyle(TEXT("Regular"), 16));
		Label->SetJustification(ETextJustify::Center);
		Button->AddChild(Label);
		(void)HandlerName;
		return Button;
	};
	ResumeButton = MakeButton(TEXT("Продолжить"), TEXT("resume"));
	ResumeButton->OnClicked.AddDynamic(this, &UVolchiyHudWidget::HandleResumeClicked);
	UButton* SaveButton = MakeButton(TEXT("Сохранить"), TEXT("save"));
	SaveButton->OnClicked.AddDynamic(this, &UVolchiyHudWidget::HandleSaveClicked);
	UButton* LoadButton = MakeButton(TEXT("Загрузить"), TEXT("load"));
	LoadButton->OnClicked.AddDynamic(this, &UVolchiyHudWidget::HandleLoadClicked);
	Buttons->AddChild(ResumeButton);
	if (UHorizontalBoxSlot* PanelSlot = Cast<UHorizontalBoxSlot>(Buttons->AddChild(SaveButton)))
	{
		PanelSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		PanelSlot->SetPadding(FMargin(8.0f, 0.0f, 0.0f, 0.0f));
	}
	if (UHorizontalBoxSlot* PanelSlot = Cast<UHorizontalBoxSlot>(Buttons->AddChild(LoadButton)))
	{
		PanelSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		PanelSlot->SetPadding(FMargin(8.0f, 0.0f, 0.0f, 0.0f));
	}
	AddWidget(Buttons, 8.0f);

	UButton* QuitButton = MakeButton(TEXT("Выйти из игры"), TEXT("quit"));
	QuitButton->OnClicked.AddDynamic(this, &UVolchiyHudWidget::HandleQuitClicked);
	AddWidget(QuitButton, 8.0f);

	UTextBlock* Footer = MakeLabel(
		TEXT("Esc — вернуться в игру. F5 и F9 работают и в паузе."), 13, MutedColor);
	Footer->SetJustification(ETextJustify::Center);
	AddWidget(Footer, 0.0f);
}

void UVolchiyHudWidget::BuildTree()
{
	if (bBuilt)
	{
		return;
	}
	bBuilt = true;

	Canvas = WidgetTree->ConstructWidget<UCanvasPanel>();
	WidgetTree->RootWidget = Canvas;
	BuildStatsPanel();
	BuildControlsHint();
	BuildBanner();
	BuildPauseMenu();
	BuildStatusLabel();
	BuildFpsLabel();
}

// ---------------------------------------------------------------------------
// Обновление
// ---------------------------------------------------------------------------

void UVolchiyHudWidget::Refresh(AVolchiyGameMode* GameMode, float DeltaSeconds)
{
	if (!bBuilt || !GameMode)
	{
		return;
	}
	Game = GameMode;

	RefreshBars(GameMode);
	RefreshStatus(DeltaSeconds);
	RefreshFps(DeltaSeconds);

	const bool bBanner = !GameMode->BannerTitle.IsEmpty() || !GameMode->BannerSubtitle.IsEmpty();
	if (BannerRoot)
	{
		BannerRoot->SetVisibility(bBanner ? ESlateVisibility::HitTestInvisible
										  : ESlateVisibility::Collapsed);
	}
	if (bBanner)
	{
		if (BannerTitle && CachedBannerTitle != GameMode->BannerTitle)
		{
			CachedBannerTitle = GameMode->BannerTitle;
			BannerTitle->SetText(FText::FromString(CachedBannerTitle));
		}
		if (BannerSubtitle && CachedBannerSubtitle != GameMode->BannerSubtitle)
		{
			CachedBannerSubtitle = GameMode->BannerSubtitle;
			BannerSubtitle->SetText(FText::FromString(CachedBannerSubtitle));
		}
	}

	// Меню паузы: видимость по состоянию партии (Esc приходит из контроллера).
	const bool bPaused = GameMode->bPaused;
	if (bPaused != bPauseShown)
	{
		bPauseShown = bPaused;
		if (PauseRoot)
		{
			PauseRoot->SetVisibility(bPaused ? ESlateVisibility::Visible
											 : ESlateVisibility::Collapsed);
		}
		if (bPaused)
		{
			SyncPauseMenu();
		}
	}
}

void UVolchiyHudWidget::RefreshBars(AVolchiyGameMode* GameMode)
{
	if (AVolchiyHero* Hero = GameMode->GetHero())
	{
		if (PlayerBar)
		{
			PlayerBar->SetPercent(Hero->MaxHp > 0 ? float(Hero->Hp) / float(Hero->MaxHp) : 0.0f);
		}
		if (PlayerValueLabel)
		{
			PlayerValueLabel->SetText(
				FText::FromString(FString::Printf(TEXT("%d / %d"), Hero->Hp, Hero->MaxHp)));
		}
	}

	AVolchiyWolf* Wolf = GameMode->GetWolf();
	const bool bWolfValid = Wolf != nullptr;
	if (WolfRow)
	{
		WolfRow->SetVisibility(bWolfValid ? ESlateVisibility::HitTestInvisible
										  : ESlateVisibility::Collapsed);
	}
	if (WolfStateLabel)
	{
		WolfStateLabel->SetVisibility(bWolfValid ? ESlateVisibility::HitTestInvisible
												 : ESlateVisibility::Collapsed);
	}
	if (bWolfValid)
	{
		if (WolfBar)
		{
			WolfBar->SetPercent(Wolf->MaxHp > 0 ? float(Wolf->Hp) / float(Wolf->MaxHp) : 0.0f);
		}
		if (WolfValueLabel)
		{
			WolfValueLabel->SetText(
				FText::FromString(FString::Printf(TEXT("%d / %d"), Wolf->Hp, Wolf->MaxHp)));
		}
		const FString StateText = FString::Printf(TEXT("Волк: %s"),
												  *WolfStateText(Wolf->State.ToString()));
		if (WolfStateLabel && CachedWolfState != StateText)
		{
			CachedWolfState = StateText;
			WolfStateLabel->SetText(FText::FromString(StateText));
		}
	}
}

void UVolchiyHudWidget::RefreshStatus(float DeltaSeconds)
{
	if (!StatusLabel || !Game.IsValid())
	{
		return;
	}
	const FString Text = Game->StatusMessage;
	if (Text != LastMessage)
	{
		LastMessage = Text;
		MessageLeft = Game->GetStatusLeft();
		StatusLabel->SetText(FText::FromString(Text));
	}
	if (MessageLeft > 0.0f)
	{
		MessageLeft = FMath::Max(0.0f, MessageLeft - DeltaSeconds);
	}
	float Alpha = 0.0f;
	if (MessageLeft > 0.0f)
	{
		Alpha = MessageLeft < MessageFade ? MessageLeft / MessageFade : 1.0f;
	}
	StatusLabel->SetColorAndOpacity(
		FSlateColor(FLinearColor(TextColor.R, TextColor.G, TextColor.B, Alpha)));
}

void UVolchiyHudWidget::RefreshFps(float DeltaSeconds)
{
	if (!FpsLabel || !Game.IsValid())
	{
		return;
	}
	const bool bVisible = Game->bFpsVisible;
	FpsLabel->SetVisibility(bVisible ? ESlateVisibility::HitTestInvisible
									 : ESlateVisibility::Collapsed);
	if (!bVisible)
	{
		return;
	}
	FpsTimer -= DeltaSeconds;
	if (FpsTimer > 0.0f)
	{
		return;
	}
	FpsTimer = FpsRefresh;

	const float Fps = GAverageFPS;
	const int32 FpsRounded = FMath::RoundToInt(Fps);
	const float FrameMs = Fps > 0.0f ? 1000.0f / Fps : 0.0f;
	const FIntPoint Size = (GEngine && GEngine->GameViewport && GEngine->GameViewport->Viewport)
							   ? GEngine->GameViewport->Viewport->GetSizeXY()
							   : FIntPoint(0, 0);
	const FString Rhi = FApp::GetGraphicsRHI();
	CachedFps = FString::Printf(TEXT("FPS: %d · кадр: %.1f мс · %d×%d · %s"), FpsRounded, FrameMs,
								Size.X, Size.Y, *Rhi);
	FpsLabel->SetText(FText::FromString(CachedFps));
}

FString UVolchiyHudWidget::WolfStateText(const FString& State)
{
	if (State == TEXT("idle"))
	{
		return TEXT("настороже");
	}
	if (State == TEXT("chase"))
	{
		return TEXT("преследует");
	}
	if (State == TEXT("windup"))
	{
		return TEXT("готовит бросок");
	}
	if (State == TEXT("recover"))
	{
		return TEXT("переводит дух");
	}
	if (State == TEXT("dead"))
	{
		return TEXT("повержен");
	}
	return TEXT("—");
}

FString UVolchiyHudWidget::CurrentWolfStateText(const AVolchiyWolf* Wolf) const
{
	return Wolf ? WolfStateText(Wolf->State.ToString()) : TEXT("—");
}

// ---------------------------------------------------------------------------
// Меню паузы
// ---------------------------------------------------------------------------

void UVolchiyHudWidget::SyncPauseMenu()
{
	if (!Game.IsValid())
	{
		return;
	}
	if (UVolchiyAudioDirector* Director = Game->GetAudio())
	{
		for (const TPair<FName, TObjectPtr<USlider>>& Pair : Sliders)
		{
			const float Value = Director->GetBusSlider(Pair.Key);
			if (Pair.Value)
			{
				Pair.Value->SetValue(Value);
			}
			if (TObjectPtr<UTextBlock>* Percent = PercentLabels.Find(Pair.Key))
			{
				if (*Percent)
				{
					(*Percent)->SetText(
						FText::FromString(FString::Printf(TEXT("%d%%"),
														  FMath::RoundToInt(Value * 100.0f))));
				}
			}
		}
	}

	const int32 QualityIndex = VolchiySettings::QualityOrder().IndexOfByKey(Game->QualityId);
	if (QualityOption)
	{
		QualityOption->SetSelectedIndex(FMath::Max(0, QualityIndex));
	}
	if (QualityNote)
	{
		QualityNote->SetText(FText::FromString(VolchiySettings::QualityNote(Game->QualityId)));
	}

	if (FullscreenCheck)
	{
		FullscreenCheck->SetIsChecked(Game->bFullscreen);
	}
	RebuildResolutionOptions();
	if (DisplayNote)
	{
		DisplayNote->SetText(FText::FromString(FString::Printf(
			TEXT("Оконный режим: окно равно разрешению %s. Полный экран: разрешение задаёт размер отрисовки (viewport)."),
			*VolchiySettings::ResolutionLabel(FIntPoint(Game->ResolutionX, Game->ResolutionY)))));
	}

	if (AutosaveCheck)
	{
		AutosaveCheck->SetIsChecked(Game->bAutosaveEnabled);
	}
	if (AutosaveNote)
	{
		AutosaveNote->SetText(FText::FromString(Game->bAutosaveEnabled
			? TEXT("Пишет только отдельный слот автосейва — при победе и при выходе. Ручной слот (F5) не трогает.")
			: TEXT("Автосохранение выключено: слот автосейва не записывается. Ручной слот (F5) работает.")));
	}
}

void UVolchiyHudWidget::RebuildResolutionOptions()
{
	if (!ResolutionOption || !Game.IsValid())
	{
		return;
	}
	const FIntPoint Current(Game->ResolutionX, Game->ResolutionY);
	ResolutionChoices.Empty();

	FIntPoint Screen(0, 0);
	if (GEngine)
	{
		if (UGameUserSettings* Settings = GEngine->GetGameUserSettings())
		{
			Screen = Settings->GetDesktopResolution();
		}
	}
	const bool bHasScreen = Screen.X > 0 && Screen.Y > 0;
	for (const FIntPoint& Size : VolchiySettings::Resolutions())
	{
		if (!bHasScreen || (Size.X <= Screen.X && Size.Y <= Screen.Y))
		{
			ResolutionChoices.Add(Size);
		}
	}
	if (!ResolutionChoices.Contains(Current))
	{
		ResolutionChoices.Add(Current);
	}
	if (ResolutionChoices.Num() == 0)
	{
		ResolutionChoices.Add(FIntPoint(1280, 720));
	}
	ResolutionChoices.Sort([](const FIntPoint& A, const FIntPoint& B)
	{
		return A.X * A.Y < B.X * B.Y;
	});

	ResolutionOption->ClearOptions();
	for (const FIntPoint& Size : ResolutionChoices)
	{
		ResolutionOption->AddOption(VolchiySettings::ResolutionLabel(Size));
	}
	int32 Selected = ResolutionChoices.IndexOfByKey(Current);
	if (Selected < 0)
	{
		Selected = 0;
	}
	ResolutionOption->SetSelectedIndex(Selected);
}

void UVolchiyHudWidget::ApplyVolume(FName Bus, float Value)
{
	if (TObjectPtr<UTextBlock>* Percent = PercentLabels.Find(Bus))
	{
		if (*Percent)
		{
			(*Percent)->SetText(FText::FromString(
				FString::Printf(TEXT("%d%%"), FMath::RoundToInt(Value * 100.0f))));
		}
	}
	if (Game.IsValid())
	{
		Game->SetBusVolume(Bus, Value);
	}
}

void UVolchiyHudWidget::HandleResumeClicked()
{
	if (Game.IsValid())
	{
		Game->SetPaused(false, true);
	}
}

void UVolchiyHudWidget::HandleSaveClicked()
{
	if (Game.IsValid())
	{
		Game->QuickSave();
	}
}

void UVolchiyHudWidget::HandleLoadClicked()
{
	if (Game.IsValid())
	{
		Game->QuickLoad();
	}
}

void UVolchiyHudWidget::HandleQuitClicked()
{
	if (Game.IsValid())
	{
		Game->QuitGame();
	}
}

void UVolchiyHudWidget::HandleVolumeMaster(float Value) { ApplyVolume(TEXT("Master"), Value); }
void UVolchiyHudWidget::HandleVolumeMusic(float Value) { ApplyVolume(TEXT("Music"), Value); }
void UVolchiyHudWidget::HandleVolumeSfx(float Value) { ApplyVolume(TEXT("SFX"), Value); }
void UVolchiyHudWidget::HandleVolumeAmbience(float Value) { ApplyVolume(TEXT("Ambience"), Value); }
void UVolchiyHudWidget::HandleVolumeUi(float Value) { ApplyVolume(TEXT("UI"), Value); }

void UVolchiyHudWidget::HandleQualityChanged(FString SelectedItem, ESelectInfo::Type SelectionType)
{
	if (!Game.IsValid() || !QualityOption)
	{
		return;
	}
	const int32 Index = VolchiySettings::QualityOrder().IndexOfByKey(Game->QualityId);
	const int32 Chosen = QualityOption->FindOptionIndex(SelectedItem);
	if (Chosen < 0 || Chosen == Index)
	{
		return;
	}
	Game->SetQuality(VolchiySettings::QualityOrder()[Chosen], true);
	if (QualityNote)
	{
		QualityNote->SetText(FText::FromString(VolchiySettings::QualityNote(Game->QualityId)));
	}
}

void UVolchiyHudWidget::HandleResolutionChanged(FString SelectedItem, ESelectInfo::Type SelectionType)
{
	if (!Game.IsValid() || !ResolutionOption)
	{
		return;
	}
	const int32 Chosen = ResolutionOption->FindOptionIndex(SelectedItem);
	if (!ResolutionChoices.IsValidIndex(Chosen))
	{
		return;
	}
	const FIntPoint Size = ResolutionChoices[Chosen];
	if (Size.X == Game->ResolutionX && Size.Y == Game->ResolutionY)
	{
		return;
	}
	Game->SetResolution(Size.X, Size.Y, true);
}

void UVolchiyHudWidget::HandleFullscreenChanged(bool bChecked)
{
	if (!Game.IsValid() || Game->bFullscreen == bChecked)
	{
		return;
	}
	Game->SetFullscreen(bChecked, true);
}

void UVolchiyHudWidget::HandleAutosaveChanged(bool bChecked)
{
	if (!Game.IsValid() || Game->bAutosaveEnabled == bChecked)
	{
		return;
	}
	Game->SetAutosaveEnabled(bChecked);
}

// ---------------------------------------------------------------------------
// Тестовый доступ
// ---------------------------------------------------------------------------

FString UVolchiyHudWidget::DebugHudState() const
{
	return FString::Printf(TEXT("built=%d pause=%d status=%s banner=%s wolfrow=%d fps=%s"),
						   bBuilt ? 1 : 0, bPauseShown ? 1 : 0, *LastMessage,
						   *CachedBannerTitle, DebugWolfRowVisible() ? 1 : 0, *CachedFps);
}

bool UVolchiyHudWidget::DebugPauseVisible() const
{
	return bPauseShown;
}

FString UVolchiyHudWidget::DebugStatusText() const
{
	return LastMessage;
}

FString UVolchiyHudWidget::DebugBannerTitle() const
{
	return CachedBannerTitle;
}

FString UVolchiyHudWidget::DebugWolfStateText() const
{
	return Game.IsValid() ? CurrentWolfStateText(Game->GetWolf()) : FString();
}

bool UVolchiyHudWidget::DebugWolfRowVisible() const
{
	return WolfRow && WolfRow->GetVisibility() != ESlateVisibility::Collapsed;
}

float UVolchiyHudWidget::DebugBusSlider(FName Bus) const
{
	if (const TObjectPtr<USlider>* Slider = Sliders.Find(Bus))
	{
		return *Slider ? (*Slider)->GetValue() : -1.0f;
	}
	return -1.0f;
}

void UVolchiyHudWidget::DebugPressResume()
{
	HandleResumeClicked();
}

void UVolchiyHudWidget::DebugSetBusSlider(FName Bus, float Value)
{
	if (const TObjectPtr<USlider>* Slider = Sliders.Find(Bus))
	{
		if (*Slider)
		{
			(*Slider)->SetValue(Value);
		}
	}
}
