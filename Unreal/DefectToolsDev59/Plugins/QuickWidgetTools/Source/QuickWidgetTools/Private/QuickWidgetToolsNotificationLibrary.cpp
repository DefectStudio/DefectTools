#include "QuickWidgetToolsNotificationLibrary.h"

#include "Editor.h"
#include "Framework/Application/SlateApplication.h"
#include "Framework/Notifications/NotificationManager.h"
#include "Misc/App.h"
#include "Styling/AppStyle.h"
#include "Styling/SlateBrush.h"
#include "Styling/StyleColors.h"
#include "Widgets/Notifications/SNotificationList.h"

#define LOCTEXT_NAMESPACE "QuickWidgetToolsNotificationLibrary"

namespace
{
	const FSlateBrush* GetFailureNotificationIcon()
	{
		// The native UE 5.8 failure icon is a triangle. Keep its native panel,
		// but use the requested red X. Notifications retain this brush pointer.
		static const FSlateBrush FailureIcon = []()
		{
			FSlateBrush Brush = *FAppStyle::GetBrush(TEXT("Icons.X"));
			Brush.SetImageSize(FVector2D(32.0f, 32.0f));
			Brush.TintColor = FStyleColors::Error;
			return Brush;
		}();
		return &FailureIcon;
	}
}

bool UQuickWidgetToolsNotificationLibrary::ShowInitializationResult(
	bool bSuccess, const FString& Message, const FString& Details)
{
	if (!IsInGameThread() || IsRunningCommandlet() || FApp::IsUnattended()
		|| !GIsEditor || GEditor == nullptr || !FApp::CanEverRender()
		|| !FSlateApplication::IsInitialized())
	{
		return false;
	}

	// Slate can also be initialized in tools that have no interactive editor window.
	if (FSlateApplication::Get().GetInteractiveTopLevelWindows().IsEmpty())
	{
		return false;
	}

	const FText NotificationText = Message.IsEmpty()
		? (bSuccess ? LOCTEXT("InitializationSucceeded", "Project initialized")
			: LOCTEXT("InitializationFailed", "Project initialization failed"))
		: FText::FromString(Message);
	const SNotificationItem::ECompletionState CompletionState =
		bSuccess ? SNotificationItem::CS_Success : SNotificationItem::CS_Fail;

	FNotificationInfo Notification(NotificationText);
	Notification.SubText = FText::FromString(Details);
	Notification.bUseLargeFont = true;
	Notification.bUseThrobber = false;
	Notification.bUseSuccessFailIcons = false;
	Notification.Image = bSuccess
		? FAppStyle::GetBrush(TEXT("Icons.SuccessWithColor.Large"))
		: GetFailureNotificationIcon();
	Notification.DefaultState = CompletionState;
	Notification.bFireAndForget = false;
	Notification.ExpireDuration = bSuccess ? 5.0f : 8.0f;

	const TSharedPtr<SNotificationItem> Item = FSlateNotificationManager::Get().AddNotification(Notification);
	if (!Item.IsValid())
	{
		return false;
	}

	Item->SetCompletionState(CompletionState);
	Item->ExpireAndFadeout();

	// These are the same cues used by the editor's native build notifications.
	// PlayEditorSound respects the user's Enable Editor Sounds preference.
	if (FApp::CanEverRenderAudio())
	{
		GEditor->PlayEditorSound(bSuccess
			? TEXT("/Engine/EditorSounds/Notifications/CompileSuccess_Cue.CompileSuccess_Cue")
			: TEXT("/Engine/EditorSounds/Notifications/CompileFailed_Cue.CompileFailed_Cue"));
	}
	return true;
}

#undef LOCTEXT_NAMESPACE
