#include "QuickWidgetToolsSequenceRetimerLibrary.h"

#include "Channels/MovieSceneChannel.h"
#include "Channels/MovieSceneChannelProxy.h"
#include "Channels/MovieSceneDoubleChannel.h"
#include "Channels/MovieSceneFloatChannel.h"
#include "Editor.h"
#include "Editor/Transactor.h"
#include "IMovieSceneRetimingInterface.h"
#include "MovieScene.h"
#include "MovieSceneSection.h"
#include "MovieSceneSequence.h"
#include "UObject/Class.h"
#include "UObject/Package.h"

#include <cmath>

namespace QuickWidgetToolsSequenceRetimer
{
	static FString JsonString(const FString& Value)
	{
		FString Result(TEXT("\""));
		for (const TCHAR Character : Value)
		{
			switch (Character)
			{
			case TEXT('"'): Result += TEXT("\\\""); break;
			case TEXT('\\'): Result += TEXT("\\\\"); break;
			case TEXT('\b'): Result += TEXT("\\b"); break;
			case TEXT('\f'): Result += TEXT("\\f"); break;
			case TEXT('\n'): Result += TEXT("\\n"); break;
			case TEXT('\r'): Result += TEXT("\\r"); break;
			case TEXT('\t'): Result += TEXT("\\t"); break;
			default:
				if (Character < 0x20)
				{
					Result += FString::Printf(TEXT("\\u%04x"), static_cast<uint32>(Character));
				}
				else
				{
					Result.AppendChar(Character);
				}
				break;
			}
		}
		Result.AppendChar(TEXT('"'));
		return Result;
	}

	static const TCHAR* JsonBool(bool Value)
	{
		return Value ? TEXT("true") : TEXT("false");
	}

	static FString BoundKind(const TRangeBound<FFrameNumber>& Bound)
	{
		return Bound.IsOpen() ? TEXT("open") : Bound.IsInclusive() ? TEXT("inclusive") : TEXT("exclusive");
	}

	static FString BoundValue(const TRangeBound<FFrameNumber>& Bound)
	{
		return Bound.IsOpen() ? TEXT("null") : FString::FromInt(Bound.GetValue().Value);
	}

	static bool TryRoundTick(double Value, int32& OutTick)
	{
		const double Rounded = FMath::FloorToDouble(Value + 0.5);
		if (!FMath::IsFinite(Rounded)
			|| Rounded < static_cast<double>(TNumericLimits<int32>::Min())
			|| Rounded > static_cast<double>(TNumericLimits<int32>::Max()))
		{
			return false;
		}
		OutTick = static_cast<int32>(Rounded);
		return true;
	}

	static bool TryTransformTick(int32 Tick, double Scale, int32 Pivot, int32& OutTick)
	{
		return TryRoundTick(static_cast<double>(Pivot) + (static_cast<double>(Tick) - Pivot) * Scale, OutTick);
	}

	/** Curve tangents are restored exactly after native per-key remap callbacks have run. */
	struct FAffineRetiming final : UE::MovieScene::IRetimingInterface
	{
		FAffineRetiming(double InScale, int32 InPivot)
			: Scale(InScale), Pivot(InPivot)
		{}

		virtual double GetScale() const override { return 1.0; }
		virtual FFrameTime RemapTime(FFrameTime InTime) const override
		{
			// Return a whole tick so a float subframe cannot move a near-halfway value across the rounding boundary.
			int32 RoundedTick;
			if (!TryRoundTick(static_cast<double>(Pivot) + (InTime.AsDecimal() - Pivot) * Scale, RoundedTick))
			{
				ensureMsgf(false, TEXT("A channel requested an unrepresentable retimed tick after validation."));
				return InTime;
			}
			return FFrameTime(FFrameNumber(RoundedTick));
		}
		virtual TUniquePtr<UE::MovieScene::IRetimingInterface> RecurseInto(UMovieScene*) const override { return nullptr; }
		virtual void Begin(UMovieScene*) const override {}
		virtual void End(UMovieScene*) const override {}

		double Scale;
		int32 Pivot;
	};

	struct FChannelToTransform
	{
		FMovieSceneChannel* Channel;
		FName Type;
		bool bRelative;
		TWeakObjectPtr<UObject> Owner;
		TArray<FKeyHandle> KeyHandles;
		TArray<FFrameNumber> ExpectedTimes;
		TArray<FMovieSceneTangentData> ExpectedTangents;
	};

	static bool IsWeightedArrive(ERichCurveTangentWeightMode Mode)
	{
		return Mode == RCTWM_WeightedArrive || Mode == RCTWM_WeightedBoth;
	}

	static bool IsWeightedLeave(ERichCurveTangentWeightMode Mode)
	{
		return Mode == RCTWM_WeightedLeave || Mode == RCTWM_WeightedBoth;
	}

	static bool TryStretchWeight(float Weight, float Tangent, double Scale, double TickRate, float& OutWeight)
	{
		// Weighted tangent lengths use seconds/value coordinates, while slopes are stored per tick.
		const double SlopePerSecond = static_cast<double>(Tangent) * TickRate;
		const double NewWeight = Weight == 0.f ? 0.0
			: static_cast<double>(Weight) * (std::hypot(Scale, SlopePerSecond) / std::hypot(1.0, SlopePerSecond));
		if (!FMath::IsFinite(NewWeight) || NewWeight < 0.0 || NewWeight > TNumericLimits<float>::Max())
		{
			return false;
		}
		OutWeight = static_cast<float>(NewWeight);
		return true;
	}

	template<typename ChannelType>
	static bool PrepareCurveTangents(ChannelType* Channel, FChannelToTransform& Info, double Scale)
	{
		// Weighted interpolation uses the channel's stored resolution, which can differ after a direct rate edit.
		const double TickRate = Channel->GetTickResolution().AsDecimal();
		if (!FMath::IsFinite(TickRate) || TickRate <= 0.0)
		{
			return false;
		}
		auto Data = Channel->GetData();
		Info.ExpectedTangents.Reset(Info.KeyHandles.Num());
		for (const FKeyHandle Handle : Info.KeyHandles)
		{
			const int32 Index = Data.GetIndex(Handle);
			if (!Data.GetValues().IsValidIndex(Index))
			{
				return false;
			}
			const FMovieSceneTangentData& Tangent = Data.GetValues()[Index].Tangent;
			const double ArriveSlope = Tangent.ArriveTangent / Scale;
			const double LeaveSlope = Tangent.LeaveTangent / Scale;
			if (!FMath::IsFinite(ArriveSlope) || !FMath::IsFinite(LeaveSlope)
				|| FMath::Abs(ArriveSlope) > TNumericLimits<float>::Max()
				|| FMath::Abs(LeaveSlope) > TNumericLimits<float>::Max())
			{
				return false;
			}

			float ArriveWeight = Tangent.ArriveTangentWeight;
			float LeaveWeight = Tangent.LeaveTangentWeight;
			if (IsWeightedArrive(Tangent.TangentWeightMode)
				&& !TryStretchWeight(ArriveWeight, Tangent.ArriveTangent, Scale, TickRate, ArriveWeight))
			{
				return false;
			}
			if (IsWeightedLeave(Tangent.TangentWeightMode)
				&& !TryStretchWeight(LeaveWeight, Tangent.LeaveTangent, Scale, TickRate, LeaveWeight))
			{
				return false;
			}
			FMovieSceneTangentData Desired = Tangent;
			Desired.ArriveTangent = static_cast<float>(ArriveSlope);
			Desired.LeaveTangent = static_cast<float>(LeaveSlope);
			Desired.ArriveTangentWeight = ArriveWeight;
			Desired.LeaveTangentWeight = LeaveWeight;
			Info.ExpectedTangents.Add(Desired);
		}
		return true;
	}

	static bool PrepareCurveTangents(FChannelToTransform& Info, double Scale)
	{
		if (Info.Type == FMovieSceneFloatChannel::StaticStruct()->GetFName())
		{
			return PrepareCurveTangents(static_cast<FMovieSceneFloatChannel*>(Info.Channel), Info, Scale);
		}
		if (Info.Type == FMovieSceneDoubleChannel::StaticStruct()->GetFName())
		{
			return PrepareCurveTangents(static_cast<FMovieSceneDoubleChannel*>(Info.Channel), Info, Scale);
		}
		return true;
	}

	template<typename ChannelType>
	static bool RestoreCurveTangents(ChannelType* Channel, const FChannelToTransform& Info)
	{
		if (Info.ExpectedTangents.Num() != Info.KeyHandles.Num())
		{
			return false;
		}
		auto Data = Channel->GetData();
		for (int32 KeyIndex = 0; KeyIndex < Info.KeyHandles.Num(); ++KeyIndex)
		{
			const int32 Index = Data.GetIndex(Info.KeyHandles[KeyIndex]);
			if (!Data.GetValues().IsValidIndex(Index))
			{
				return false;
			}
			Data.GetValues()[Index].Tangent = Info.ExpectedTangents[KeyIndex];
		}
		return true;
	}

	static bool RestoreCurveTangents(const FChannelToTransform& Info)
	{
		if (Info.Type == FMovieSceneFloatChannel::StaticStruct()->GetFName())
		{
			return RestoreCurveTangents(static_cast<FMovieSceneFloatChannel*>(Info.Channel), Info);
		}
		if (Info.Type == FMovieSceneDoubleChannel::StaticStruct()->GetFName())
		{
			return RestoreCurveTangents(static_cast<FMovieSceneDoubleChannel*>(Info.Channel), Info);
		}
		return true;
	}

	static bool Fail(const TCHAR* Message)
	{
		UE_LOG(LogTemp, Error, TEXT("Quick Widget Tools sequence retimer: %s"), Message);
		return false;
	}
}

FString UQuickWidgetToolsSequenceRetimerLibrary::InspectSection(UMovieSceneSection* Section)
{
	using namespace QuickWidgetToolsSequenceRetimer;
	if (!IsValid(Section))
	{
		return TEXT("{\"error\":\"Invalid section\"}");
	}

	const TRange<FFrameNumber> Range = Section->GetRange();
	FString Result = FString::Printf(
		TEXT("{\"section_path\":%s,\"section_class\":%s,\"locked\":%s,\"read_only\":%s,")
		TEXT("\"start_tick\":%s,\"end_tick\":%s,\"lower_bound\":%s,\"upper_bound\":%s,")
		TEXT("\"pre_roll_ticks\":%d,\"post_roll_ticks\":%d,")
		TEXT("\"easing\":{\"auto_in\":%d,\"auto_out\":%d,\"manual_in\":%d,\"manual_out\":%d},\"channels\":["),
		*JsonString(Section->GetPathName()), *JsonString(Section->GetClass()->GetName()),
		JsonBool(Section->IsLocked()), JsonBool(Section->IsReadOnly()),
		*BoundValue(Range.GetLowerBound()), *BoundValue(Range.GetUpperBound()),
		*JsonString(BoundKind(Range.GetLowerBound())), *JsonString(BoundKind(Range.GetUpperBound())),
		Section->GetPreRollFrames(), Section->GetPostRollFrames(),
		Section->Easing.AutoEaseInDuration, Section->Easing.AutoEaseOutDuration,
		Section->Easing.ManualEaseInDuration, Section->Easing.ManualEaseOutDuration);

	bool bFirstChannel = true;
	for (const FMovieSceneChannelEntry& Entry : Section->GetChannelProxy().GetAllEntries())
	{
		const auto Channels = Entry.GetChannels();
		const auto MetaData = Entry.GetMetaData();
		for (int32 Index = 0; Index < Channels.Num(); ++Index)
		{
			FMovieSceneChannel* Channel = Channels[Index];
			const bool bHasMetaData = MetaData.IsValidIndex(Index);
			const FName Name = bHasMetaData ? MetaData[Index].Name : NAME_None;
			const UObject* Owner = bHasMetaData ? MetaData[Index].WeakOwningObject.Get() : nullptr;
			TArray<FFrameNumber> Times;
			if (Channel)
			{
				Channel->GetKeys(TRange<FFrameNumber>::All(), &Times, nullptr);
			}
			if (!bFirstChannel) { Result += TEXT(","); }
			bFirstChannel = false;
			Result += FString::Printf(
				TEXT("{\"name\":%s,\"type\":%s,\"index\":%d,\"enabled\":%s,\"relative_to_section\":%s,")
				TEXT("\"owner_path\":%s,\"owner_package\":%s,\"key_count\":%d,\"keys\":["),
				*JsonString(Name.ToString()), *JsonString(Entry.GetChannelTypeName().ToString()), Index,
				JsonBool(!bHasMetaData || MetaData[Index].bEnabled),
				JsonBool(bHasMetaData && MetaData[Index].bRelativeToSection),
				*JsonString(Owner ? Owner->GetPathName() : FString()),
				*JsonString(Owner ? Owner->GetPackage()->GetName() : FString()), Channel ? Channel->GetNumKeys() : 0);
			for (int32 KeyIndex = 0; KeyIndex < Times.Num(); ++KeyIndex)
			{
				if (KeyIndex) { Result += TEXT(","); }
				Result += FString::FromInt(Times[KeyIndex].Value);
			}
			Result += TEXT("]}");
		}
	}
	Result += TEXT("]}");
	return Result;
}

static bool TransformSectionImpl(UMovieSceneSection* Section, double Scale, int32 PivotTick, bool bApply)
{
	using namespace QuickWidgetToolsSequenceRetimer;
	if (!IsValid(Section) || Section->IsLocked() || Section->IsReadOnly())
	{
		return Fail(TEXT("The section is invalid, locked, or read-only."));
	}
	UMovieScene* MovieScene = Section->GetTypedOuter<UMovieScene>();
	if (!MovieScene || !FMath::IsFinite(Scale) || Scale <= 0.0 || !FMath::IsFinite(1.0 / Scale))
	{
		return Fail(TEXT("A valid owner and finite positive time scale are required."));
	}
	const double TickRate = MovieScene->GetTickResolution().AsDecimal();
	if (!FMath::IsFinite(TickRate) || TickRate <= 0.0)
	{
		return Fail(TEXT("The sequence has an invalid tick resolution."));
	}

	// Validate everything before Modify or changing any channel.
	const TRange<FFrameNumber> OldRange = Section->GetRange();
	TRange<FFrameNumber> NewRange = OldRange;
	int32 NewTick;
	if (OldRange.GetLowerBound().IsClosed())
	{
		if (!TryTransformTick(OldRange.GetLowerBoundValue().Value, Scale, PivotTick, NewTick))
			{ return Fail(TEXT("The transformed section start exceeds the tick range.")); }
		NewRange.SetLowerBoundValue(FFrameNumber(NewTick));
	}
	if (OldRange.GetUpperBound().IsClosed())
	{
		if (!TryTransformTick(OldRange.GetUpperBoundValue().Value, Scale, PivotTick, NewTick))
			{ return Fail(TEXT("The transformed section end exceeds the tick range.")); }
		NewRange.SetUpperBoundValue(FFrameNumber(NewTick));
	}
	if (!OldRange.IsEmpty() && NewRange.IsEmpty())
	{
		return Fail(TEXT("The time scale collapses this section's range."));
	}

	int32 PreRoll, PostRoll, AutoIn, AutoOut, ManualIn, ManualOut;
	if (!TryRoundTick(Section->GetPreRollFrames() * Scale, PreRoll)
		|| !TryRoundTick(Section->GetPostRollFrames() * Scale, PostRoll)
		|| !TryRoundTick(Section->Easing.AutoEaseInDuration * Scale, AutoIn)
		|| !TryRoundTick(Section->Easing.AutoEaseOutDuration * Scale, AutoOut)
		|| !TryRoundTick(Section->Easing.ManualEaseInDuration * Scale, ManualIn)
		|| !TryRoundTick(Section->Easing.ManualEaseOutDuration * Scale, ManualOut))
	{
		return Fail(TEXT("A transformed roll or easing duration exceeds the tick range."));
	}

	TArray<FChannelToTransform> ChannelsToTransform;
	TSet<FMovieSceneChannel*> SeenChannels;
	for (const FMovieSceneChannelEntry& Entry : Section->GetChannelProxy().GetAllEntries())
	{
		const auto Channels = Entry.GetChannels();
		const auto MetaData = Entry.GetMetaData();
		for (int32 Index = 0; Index < Channels.Num(); ++Index)
		{
			FMovieSceneChannel* Channel = Channels[Index];
			if (!Channel || SeenChannels.Contains(Channel)) { continue; }
			SeenChannels.Add(Channel);
			const bool bRelative = Section->HasStartFrame() && MetaData.IsValidIndex(Index) && MetaData[Index].bRelativeToSection;
			FChannelToTransform Info{ Channel, Entry.GetChannelTypeName(), bRelative,
				MetaData.IsValidIndex(Index) ? MetaData[Index].WeakOwningObject : TWeakObjectPtr<UObject>(), {}, {}, {} };
			TArray<FFrameNumber> Times;
			Channel->GetKeys(TRange<FFrameNumber>::All(), &Times, &Info.KeyHandles);
			if (Times.Num() != Channel->GetNumKeys() || Info.KeyHandles.Num() != Times.Num())
			{
				return Fail(TEXT("A native channel did not expose all of its key times."));
			}
			TSet<int32> MappedTimes;
			for (const FFrameNumber Time : Times)
			{
				if (!TryTransformTick(Time.Value, Scale, bRelative ? 0 : PivotTick, NewTick))
					{ return Fail(TEXT("A transformed key exceeds the tick range.")); }
				if (MappedTimes.Contains(NewTick))
					{ return Fail(TEXT("The time scale would merge distinct keys.")); }
				MappedTimes.Add(NewTick);
				Info.ExpectedTimes.Add(FFrameNumber(NewTick));
			}
			if (!PrepareCurveTangents(Info, Scale))
			{
				return Fail(TEXT("A transformed tangent is invalid or exceeds its numeric range."));
			}
			ChannelsToTransform.Add(Info);
		}
	}
	if (!bApply)
	{
		return true;
	}

	Section->Modify();
	TSet<UObject*> ModifiedOwners;
	ModifiedOwners.Add(Section);
	for (const FChannelToTransform& Info : ChannelsToTransform)
	{
		if (UObject* Owner = Info.Owner.Get(); Owner && !ModifiedOwners.Contains(Owner))
		{
			Owner->Modify();
			ModifiedOwners.Add(Owner);
		}
	}
	for (const FChannelToTransform& Info : ChannelsToTransform)
	{
		Info.Channel->RemapTimes(FAffineRetiming(Scale, Info.bRelative ? 0 : PivotTick));
		TArray<FFrameNumber> ActualTimes;
		ActualTimes.Init(FFrameNumber(TNumericLimits<int32>::Min()), Info.KeyHandles.Num());
		Info.Channel->GetKeyTimes(Info.KeyHandles, ActualTimes);
		if (Info.Channel->GetNumKeys() != Info.ExpectedTimes.Num() || ActualTimes != Info.ExpectedTimes)
		{
			return Fail(TEXT("A native channel did not apply the expected key retiming. Undo the caller's transaction to restore the change."));
		}
		// Native float/double callbacks already approximate tangent scaling while remapping each key.
		// Overwrite that approximation only after every callback, using the exact original/Scale values.
		if (!RestoreCurveTangents(Info))
		{
			return Fail(TEXT("Curve tangent handles changed during retiming. Undo the caller's transaction to restore the change."));
		}
	}
	Section->SetRange(NewRange);
	Section->SetPreRollFrames(PreRoll);
	Section->SetPostRollFrames(PostRoll);
	Section->Easing.AutoEaseInDuration = AutoIn;
	Section->Easing.AutoEaseOutDuration = AutoOut;
	Section->Easing.ManualEaseInDuration = ManualIn;
	Section->Easing.ManualEaseOutDuration = ManualOut;
	Section->MarkAsChanged();
	return true;
}

bool UQuickWidgetToolsSequenceRetimerLibrary::ValidateSectionTransform(UMovieSceneSection* Section, double Scale, int32 PivotTick)
{
	return TransformSectionImpl(Section, Scale, PivotTick, false);
}

bool UQuickWidgetToolsSequenceRetimerLibrary::TransformSection(UMovieSceneSection* Section, double Scale, int32 PivotTick)
{
	return TransformSectionImpl(Section, Scale, PivotTick, true);
}

bool UQuickWidgetToolsSequenceRetimerLibrary::SetPlaybackRangeTicks(UMovieSceneSequence* Sequence, int32 StartTick, int32 EndTick)
{
	using namespace QuickWidgetToolsSequenceRetimer;
	UMovieScene* MovieScene = IsValid(Sequence) ? Sequence->GetMovieScene() : nullptr;
	if (!MovieScene || MovieScene->IsReadOnly() || EndTick <= StartTick)
	{
		return Fail(TEXT("A writable sequence and a nonempty playback range are required."));
	}
	MovieScene->Modify();
	MovieScene->SetPlaybackRange(TRange<FFrameNumber>(FFrameNumber(StartTick), FFrameNumber(EndTick)));
	MovieScene->MarkAsChanged();
	return true;
}

bool UQuickWidgetToolsSequenceRetimerLibrary::RollbackLastTransaction(const FString& ExpectedTitle)
{
	if (!GEditor || !GEditor->Trans || GIsTransacting || GEditor->IsTransactionActive()
		|| !ExpectedTitle.StartsWith(TEXT("Convert sequence FPS"), ESearchCase::CaseSensitive)
		|| !GEditor->Trans->CanUndo())
	{
		return false;
	}
	// A per-operation unique title also protects an earlier conversion if a failed no-op transaction was discarded.
	if (GEditor->Trans->GetUndoContext().Title.ToString() != ExpectedTitle)
	{
		return false;
	}
	return GEditor->UndoTransaction(false); // A failed partial conversion must not remain available as Redo.
}
