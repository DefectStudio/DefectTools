#pragma once

#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "QuickWidgetToolsSequenceRetimerLibrary.generated.h"

class UMovieSceneSection;
class UMovieSceneSequence;

/** Native channel access for the editor-only sequence FPS retimer. */
UCLASS()
class QUICKWIDGETTOOLS_API UQuickWidgetToolsSequenceRetimerLibrary : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()

public:
	/** Inspect raw tick times for every channel, including masked and custom channels. */
	UFUNCTION(BlueprintCallable, Category = "Quick Widget Tools|Sequence Retiming")
	static FString InspectSection(UMovieSceneSection* Section);

	/** Check times, collisions, and tangent arithmetic without modifying the section. */
	UFUNCTION(BlueprintCallable, Category = "Quick Widget Tools|Sequence Retiming")
	static bool ValidateSectionTransform(UMovieSceneSection* Section, double Scale, int32 PivotTick = 0);

	/**
	 * Affine-transform this section and its native channels in the existing tick resolution.
	 * Absolute times use PivotTick; section-relative channels and durations scale about zero.
	 * Preserves source animation offsets and playback rates for the caller to handle.
	 * Participates in the caller's transaction, and does not save or start a transaction.
	 */
	UFUNCTION(BlueprintCallable, Category = "Quick Widget Tools|Sequence Retiming")
	static bool TransformSection(UMovieSceneSection* Section, double Scale, int32 PivotTick = 0);

	/** Set an inclusive start/exclusive end playback range in exact tick-resolution frames. */
	UFUNCTION(BlueprintCallable, Category = "Quick Widget Tools|Sequence Retiming")
	static bool SetPlaybackRangeTicks(UMovieSceneSequence* Sequence, int32 StartTick, int32 EndTick);

	/** Roll back a completed FPS conversion only when its unique title is still the next Undo item. */
	UFUNCTION(BlueprintCallable, Category = "Quick Widget Tools|Sequence Retiming")
	static bool RollbackLastTransaction(const FString& ExpectedTitle);
};
