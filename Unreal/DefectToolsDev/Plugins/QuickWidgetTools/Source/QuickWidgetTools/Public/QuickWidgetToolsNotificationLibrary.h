#pragma once

#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "QuickWidgetToolsNotificationLibrary.generated.h"

/** Native editor feedback for project initialization. */
UCLASS()
class QUICKWIDGETTOOLS_API UQuickWidgetToolsNotificationLibrary : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()

public:
	/** Show a completion notification and editor sound; return false outside an interactive editor. */
	UFUNCTION(BlueprintCallable, Category = "Quick Widget Tools|Initialization")
	static bool ShowInitializationResult(bool bSuccess, const FString& Message, const FString& Details);
};
