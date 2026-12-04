// Copyright Epic Games, Inc. All Rights Reserved.
/*===========================================================================
	Generated code exported from UnrealHeaderTool.
	DO NOT modify this manually! Edit the corresponding .h files instead!
===========================================================================*/

#include "UObject/GeneratedCppIncludes.h"
#include "QuickWidgetToolsSequenceRetimerLibrary.h"

PRAGMA_DISABLE_DEPRECATION_WARNINGS
static_assert(!UE_WITH_CONSTINIT_UOBJECT, "This generated code can only be compiled with !UE_WITH_CONSTINIT_UOBJECT");
void EmptyLinkFunctionForGeneratedCodeQuickWidgetToolsSequenceRetimerLibrary() {}

// ********** Begin Cross Module References ********************************************************
ENGINE_API UClass* Z_Construct_UClass_UBlueprintFunctionLibrary(ETypeConstructPhase);
MOVIESCENE_API UClass* Z_Construct_UClass_UMovieSceneSection(ETypeConstructPhase);
MOVIESCENE_API UClass* Z_Construct_UClass_UMovieSceneSequence(ETypeConstructPhase);
// ********** End Cross Module References **********************************************************

// ********** Begin Same Module References *********************************************************
UPackage* Z_Construct_UPackage__Script_QuickWidgetTools(ETypeConstructPhase);
QUICKWIDGETTOOLS_API UClass* Z_Construct_UClass_UQuickWidgetToolsSequenceRetimerLibrary(ETypeConstructPhase);
QUICKWIDGETTOOLS_API UClass* Z_Construct_UClass_UQuickWidgetToolsSequenceRetimerLibrary(ETypeConstructPhase);
// ********** End Same Module References ***********************************************************
#define UHT_STRUCT_BASE(INIT) UE::CodeGen::ConstInit::TCompiledInObjectPtr<const FStructBaseChain>(UE::Private::AsStructBaseChain(INIT))

// ********** Begin Class UQuickWidgetToolsSequenceRetimerLibrary Function InspectSection **********
#ifdef UHT_STATICS
#error UHT_STATICS already defined
#endif
#define UHT_STATICS Z_Construct_UFunction_UQuickWidgetToolsSequenceRetimerLibrary_InspectSection_Statics
struct UHT_STATICS
{
	struct QuickWidgetToolsSequenceRetimerLibrary_eventInspectSection_Parms
	{
		UMovieSceneSection* Section;
		FString ReturnValue;
	};
#if WITH_METADATA
	static constexpr UECodeGen_Private::FMetaDataPairParam Type_MetaData[] = {
		{ "Category", "Quick Widget Tools|Sequence Retiming" },
#if !UE_BUILD_SHIPPING
		{ "Comment", "/** Inspect raw tick times for every channel, including masked and custom channels. */" },
#endif
		{ "ModuleRelativePath", "Public/QuickWidgetToolsSequenceRetimerLibrary.h" },
#if !UE_BUILD_SHIPPING
		{ "ToolTip", "Inspect raw tick times for every channel, including masked and custom channels." },
#endif
	};
	static constexpr UECodeGen_Private::FMetaDataPairParam NewProp_Section_MetaData[] = {
		{ "EditInline", "true" },
	};
#endif // WITH_METADATA

// ********** Begin Function InspectSection constinit property declarations ************************
	static const UECodeGen_Private::FObjectPropertyParams NewProp_Section;
	static const UECodeGen_Private::FStrPropertyParams NewProp_ReturnValue;
	static const UECodeGen_Private::FPropertyParamsBase* const PropPointers[];
// ********** End Function InspectSection constinit property declarations **************************
	static const UECodeGen_Private::FFunctionParams FuncParams;
};

// ********** Begin Function InspectSection Property Definitions ***********************************
const UECodeGen_Private::FObjectPropertyParams UHT_STATICS::NewProp_Section = { "Section", nullptr, (EPropertyFlags)0x0010000000080080, UECodeGen_Private::EPropertyGenFlags::Object, nullptr, nullptr, 1, STRUCT_OFFSET(QuickWidgetToolsSequenceRetimerLibrary_eventInspectSection_Parms, Section), Z_Construct_UClass_UMovieSceneSection, METADATA_PARAMS(UE_ARRAY_COUNT(NewProp_Section_MetaData), NewProp_Section_MetaData) };
const UECodeGen_Private::FStrPropertyParams UHT_STATICS::NewProp_ReturnValue = { "ReturnValue", nullptr, (EPropertyFlags)0x0010000000000580, UECodeGen_Private::EPropertyGenFlags::Str, nullptr, nullptr, 1, STRUCT_OFFSET(QuickWidgetToolsSequenceRetimerLibrary_eventInspectSection_Parms, ReturnValue), METADATA_PARAMS(0, nullptr) };
const UECodeGen_Private::FPropertyParamsBase* const UHT_STATICS::PropPointers[] = {
	(const UECodeGen_Private::FPropertyParamsBase*)&UHT_STATICS::NewProp_Section,
	(const UECodeGen_Private::FPropertyParamsBase*)&UHT_STATICS::NewProp_ReturnValue,
};
static_assert(UE_ARRAY_COUNT(UHT_STATICS::PropPointers) < 2048);
// ********** End Function InspectSection Property Definitions *************************************
const UECodeGen_Private::FFunctionParams UHT_STATICS::FuncParams = { { (FTypeConstructFunc*)Z_Construct_UClass_UQuickWidgetToolsSequenceRetimerLibrary, nullptr, "InspectSection", UHT_STATICS::PropPointers, UE_ARRAY_COUNT(UHT_STATICS::PropPointers), DataSizeOf<UHT_STATICS::QuickWidgetToolsSequenceRetimerLibrary_eventInspectSection_Parms>(), RF_Public|RF_Transient|RF_MarkAsNative, (EFunctionFlags)0x04022401, 0, 0, METADATA_PARAMS(UE_ARRAY_COUNT(UHT_STATICS::Type_MetaData), UHT_STATICS::Type_MetaData)},  };
static_assert(sizeof(UHT_STATICS::QuickWidgetToolsSequenceRetimerLibrary_eventInspectSection_Parms) < MAX_uint16);
UFunction* Z_Construct_UFunction_UQuickWidgetToolsSequenceRetimerLibrary_InspectSection(ETypeConstructPhase Phase)
{
	static UFunction* ReturnFunction = nullptr;
	if (!ReturnFunction)
	{
		UECodeGen_Private::ConstructUFunction(&ReturnFunction, UHT_STATICS::FuncParams);
	}
	return ReturnFunction;
}
#undef UHT_STATICS
DEFINE_FUNCTION(UQuickWidgetToolsSequenceRetimerLibrary::execInspectSection)
{
	P_GET_OBJECT(UMovieSceneSection,Z_Param_Section);
	P_FINISH;
	P_NATIVE_BEGIN;
	*(FString*)Z_Param__Result=UQuickWidgetToolsSequenceRetimerLibrary::InspectSection(Z_Param_Section);
	P_NATIVE_END;
}
// ********** End Class UQuickWidgetToolsSequenceRetimerLibrary Function InspectSection ************

// ********** Begin Class UQuickWidgetToolsSequenceRetimerLibrary Function RollbackLastTransaction *
#ifdef UHT_STATICS
#error UHT_STATICS already defined
#endif
#define UHT_STATICS Z_Construct_UFunction_UQuickWidgetToolsSequenceRetimerLibrary_RollbackLastTransaction_Statics
struct UHT_STATICS
{
	struct QuickWidgetToolsSequenceRetimerLibrary_eventRollbackLastTransaction_Parms
	{
		FString ExpectedTitle;
		bool ReturnValue;
	};
#if WITH_METADATA
	static constexpr UECodeGen_Private::FMetaDataPairParam Type_MetaData[] = {
		{ "Category", "Quick Widget Tools|Sequence Retiming" },
#if !UE_BUILD_SHIPPING
		{ "Comment", "/** Roll back a completed FPS conversion only when its unique title is still the next Undo item. */" },
#endif
		{ "ModuleRelativePath", "Public/QuickWidgetToolsSequenceRetimerLibrary.h" },
#if !UE_BUILD_SHIPPING
		{ "ToolTip", "Roll back a completed FPS conversion only when its unique title is still the next Undo item." },
#endif
	};
	static constexpr UECodeGen_Private::FMetaDataPairParam NewProp_ExpectedTitle_MetaData[] = {
		{ "NativeConst", "" },
	};
#endif // WITH_METADATA

// ********** Begin Function RollbackLastTransaction constinit property declarations ***************
	static const UECodeGen_Private::FStrPropertyParams NewProp_ExpectedTitle;
	static void NewProp_ReturnValue_SetBit(void* Obj)
	{
		((QuickWidgetToolsSequenceRetimerLibrary_eventRollbackLastTransaction_Parms*)Obj)->ReturnValue = 1;
	}
	static const UECodeGen_Private::FBoolPropertyParams NewProp_ReturnValue;
	static const UECodeGen_Private::FPropertyParamsBase* const PropPointers[];
// ********** End Function RollbackLastTransaction constinit property declarations *****************
	static const UECodeGen_Private::FFunctionParams FuncParams;
};

// ********** Begin Function RollbackLastTransaction Property Definitions **************************
const UECodeGen_Private::FStrPropertyParams UHT_STATICS::NewProp_ExpectedTitle = { "ExpectedTitle", nullptr, (EPropertyFlags)0x0010000000000080, UECodeGen_Private::EPropertyGenFlags::Str, nullptr, nullptr, 1, STRUCT_OFFSET(QuickWidgetToolsSequenceRetimerLibrary_eventRollbackLastTransaction_Parms, ExpectedTitle), METADATA_PARAMS(UE_ARRAY_COUNT(NewProp_ExpectedTitle_MetaData), NewProp_ExpectedTitle_MetaData) };
const UECodeGen_Private::FBoolPropertyParams UHT_STATICS::NewProp_ReturnValue = { "ReturnValue", nullptr, (EPropertyFlags)0x0010000000000580, UECodeGen_Private::EPropertyGenFlags::Bool | UECodeGen_Private::EPropertyGenFlags::NativeBool, nullptr, nullptr, 1, sizeof(bool), sizeof(QuickWidgetToolsSequenceRetimerLibrary_eventRollbackLastTransaction_Parms), &UHT_STATICS::NewProp_ReturnValue_SetBit, METADATA_PARAMS(0, nullptr) };
const UECodeGen_Private::FPropertyParamsBase* const UHT_STATICS::PropPointers[] = {
	(const UECodeGen_Private::FPropertyParamsBase*)&UHT_STATICS::NewProp_ExpectedTitle,
	(const UECodeGen_Private::FPropertyParamsBase*)&UHT_STATICS::NewProp_ReturnValue,
};
static_assert(UE_ARRAY_COUNT(UHT_STATICS::PropPointers) < 2048);
// ********** End Function RollbackLastTransaction Property Definitions ****************************
const UECodeGen_Private::FFunctionParams UHT_STATICS::FuncParams = { { (FTypeConstructFunc*)Z_Construct_UClass_UQuickWidgetToolsSequenceRetimerLibrary, nullptr, "RollbackLastTransaction", UHT_STATICS::PropPointers, UE_ARRAY_COUNT(UHT_STATICS::PropPointers), DataSizeOf<UHT_STATICS::QuickWidgetToolsSequenceRetimerLibrary_eventRollbackLastTransaction_Parms>(), RF_Public|RF_Transient|RF_MarkAsNative, (EFunctionFlags)0x04022401, 0, 0, METADATA_PARAMS(UE_ARRAY_COUNT(UHT_STATICS::Type_MetaData), UHT_STATICS::Type_MetaData)},  };
static_assert(sizeof(UHT_STATICS::QuickWidgetToolsSequenceRetimerLibrary_eventRollbackLastTransaction_Parms) < MAX_uint16);
UFunction* Z_Construct_UFunction_UQuickWidgetToolsSequenceRetimerLibrary_RollbackLastTransaction(ETypeConstructPhase Phase)
{
	static UFunction* ReturnFunction = nullptr;
	if (!ReturnFunction)
	{
		UECodeGen_Private::ConstructUFunction(&ReturnFunction, UHT_STATICS::FuncParams);
	}
	return ReturnFunction;
}
#undef UHT_STATICS
DEFINE_FUNCTION(UQuickWidgetToolsSequenceRetimerLibrary::execRollbackLastTransaction)
{
	P_GET_PROPERTY(FStrProperty,Z_Param_ExpectedTitle);
	P_FINISH;
	P_NATIVE_BEGIN;
	*(bool*)Z_Param__Result=UQuickWidgetToolsSequenceRetimerLibrary::RollbackLastTransaction(Z_Param_ExpectedTitle);
	P_NATIVE_END;
}
// ********** End Class UQuickWidgetToolsSequenceRetimerLibrary Function RollbackLastTransaction ***

// ********** Begin Class UQuickWidgetToolsSequenceRetimerLibrary Function SetPlaybackRangeTicks ***
#ifdef UHT_STATICS
#error UHT_STATICS already defined
#endif
#define UHT_STATICS Z_Construct_UFunction_UQuickWidgetToolsSequenceRetimerLibrary_SetPlaybackRangeTicks_Statics
struct UHT_STATICS
{
	struct QuickWidgetToolsSequenceRetimerLibrary_eventSetPlaybackRangeTicks_Parms
	{
		UMovieSceneSequence* Sequence;
		int32 StartTick;
		int32 EndTick;
		bool ReturnValue;
	};
#if WITH_METADATA
	static constexpr UECodeGen_Private::FMetaDataPairParam Type_MetaData[] = {
		{ "Category", "Quick Widget Tools|Sequence Retiming" },
#if !UE_BUILD_SHIPPING
		{ "Comment", "/** Set an inclusive start/exclusive end playback range in exact tick-resolution frames. */" },
#endif
		{ "ModuleRelativePath", "Public/QuickWidgetToolsSequenceRetimerLibrary.h" },
#if !UE_BUILD_SHIPPING
		{ "ToolTip", "Set an inclusive start/exclusive end playback range in exact tick-resolution frames." },
#endif
	};
#endif // WITH_METADATA

// ********** Begin Function SetPlaybackRangeTicks constinit property declarations *****************
	static const UECodeGen_Private::FObjectPropertyParams NewProp_Sequence;
	static const UECodeGen_Private::FIntPropertyParams NewProp_StartTick;
	static const UECodeGen_Private::FIntPropertyParams NewProp_EndTick;
	static void NewProp_ReturnValue_SetBit(void* Obj)
	{
		((QuickWidgetToolsSequenceRetimerLibrary_eventSetPlaybackRangeTicks_Parms*)Obj)->ReturnValue = 1;
	}
	static const UECodeGen_Private::FBoolPropertyParams NewProp_ReturnValue;
	static const UECodeGen_Private::FPropertyParamsBase* const PropPointers[];
// ********** End Function SetPlaybackRangeTicks constinit property declarations *******************
	static const UECodeGen_Private::FFunctionParams FuncParams;
};

// ********** Begin Function SetPlaybackRangeTicks Property Definitions ****************************
const UECodeGen_Private::FObjectPropertyParams UHT_STATICS::NewProp_Sequence = { "Sequence", nullptr, (EPropertyFlags)0x0010000000000080, UECodeGen_Private::EPropertyGenFlags::Object, nullptr, nullptr, 1, STRUCT_OFFSET(QuickWidgetToolsSequenceRetimerLibrary_eventSetPlaybackRangeTicks_Parms, Sequence), Z_Construct_UClass_UMovieSceneSequence, METADATA_PARAMS(0, nullptr) };
const UECodeGen_Private::FIntPropertyParams UHT_STATICS::NewProp_StartTick = { "StartTick", nullptr, (EPropertyFlags)0x0010000000000080, UECodeGen_Private::EPropertyGenFlags::Int, nullptr, nullptr, 1, STRUCT_OFFSET(QuickWidgetToolsSequenceRetimerLibrary_eventSetPlaybackRangeTicks_Parms, StartTick), METADATA_PARAMS(0, nullptr) };
const UECodeGen_Private::FIntPropertyParams UHT_STATICS::NewProp_EndTick = { "EndTick", nullptr, (EPropertyFlags)0x0010000000000080, UECodeGen_Private::EPropertyGenFlags::Int, nullptr, nullptr, 1, STRUCT_OFFSET(QuickWidgetToolsSequenceRetimerLibrary_eventSetPlaybackRangeTicks_Parms, EndTick), METADATA_PARAMS(0, nullptr) };
const UECodeGen_Private::FBoolPropertyParams UHT_STATICS::NewProp_ReturnValue = { "ReturnValue", nullptr, (EPropertyFlags)0x0010000000000580, UECodeGen_Private::EPropertyGenFlags::Bool | UECodeGen_Private::EPropertyGenFlags::NativeBool, nullptr, nullptr, 1, sizeof(bool), sizeof(QuickWidgetToolsSequenceRetimerLibrary_eventSetPlaybackRangeTicks_Parms), &UHT_STATICS::NewProp_ReturnValue_SetBit, METADATA_PARAMS(0, nullptr) };
const UECodeGen_Private::FPropertyParamsBase* const UHT_STATICS::PropPointers[] = {
	(const UECodeGen_Private::FPropertyParamsBase*)&UHT_STATICS::NewProp_Sequence,
	(const UECodeGen_Private::FPropertyParamsBase*)&UHT_STATICS::NewProp_StartTick,
	(const UECodeGen_Private::FPropertyParamsBase*)&UHT_STATICS::NewProp_EndTick,
	(const UECodeGen_Private::FPropertyParamsBase*)&UHT_STATICS::NewProp_ReturnValue,
};
static_assert(UE_ARRAY_COUNT(UHT_STATICS::PropPointers) < 2048);
// ********** End Function SetPlaybackRangeTicks Property Definitions ******************************
const UECodeGen_Private::FFunctionParams UHT_STATICS::FuncParams = { { (FTypeConstructFunc*)Z_Construct_UClass_UQuickWidgetToolsSequenceRetimerLibrary, nullptr, "SetPlaybackRangeTicks", UHT_STATICS::PropPointers, UE_ARRAY_COUNT(UHT_STATICS::PropPointers), DataSizeOf<UHT_STATICS::QuickWidgetToolsSequenceRetimerLibrary_eventSetPlaybackRangeTicks_Parms>(), RF_Public|RF_Transient|RF_MarkAsNative, (EFunctionFlags)0x04022401, 0, 0, METADATA_PARAMS(UE_ARRAY_COUNT(UHT_STATICS::Type_MetaData), UHT_STATICS::Type_MetaData)},  };
static_assert(sizeof(UHT_STATICS::QuickWidgetToolsSequenceRetimerLibrary_eventSetPlaybackRangeTicks_Parms) < MAX_uint16);
UFunction* Z_Construct_UFunction_UQuickWidgetToolsSequenceRetimerLibrary_SetPlaybackRangeTicks(ETypeConstructPhase Phase)
{
	static UFunction* ReturnFunction = nullptr;
	if (!ReturnFunction)
	{
		UECodeGen_Private::ConstructUFunction(&ReturnFunction, UHT_STATICS::FuncParams);
	}
	return ReturnFunction;
}
#undef UHT_STATICS
DEFINE_FUNCTION(UQuickWidgetToolsSequenceRetimerLibrary::execSetPlaybackRangeTicks)
{
	P_GET_OBJECT(UMovieSceneSequence,Z_Param_Sequence);
	P_GET_PROPERTY(FIntProperty,Z_Param_StartTick);
	P_GET_PROPERTY(FIntProperty,Z_Param_EndTick);
	P_FINISH;
	P_NATIVE_BEGIN;
	*(bool*)Z_Param__Result=UQuickWidgetToolsSequenceRetimerLibrary::SetPlaybackRangeTicks(Z_Param_Sequence,Z_Param_StartTick,Z_Param_EndTick);
	P_NATIVE_END;
}
// ********** End Class UQuickWidgetToolsSequenceRetimerLibrary Function SetPlaybackRangeTicks *****

// ********** Begin Class UQuickWidgetToolsSequenceRetimerLibrary Function TransformSection ********
#ifdef UHT_STATICS
#error UHT_STATICS already defined
#endif
#define UHT_STATICS Z_Construct_UFunction_UQuickWidgetToolsSequenceRetimerLibrary_TransformSection_Statics
struct UHT_STATICS
{
	struct QuickWidgetToolsSequenceRetimerLibrary_eventTransformSection_Parms
	{
		UMovieSceneSection* Section;
		double Scale;
		int32 PivotTick;
		bool ReturnValue;
	};
#if WITH_METADATA
	static constexpr UECodeGen_Private::FMetaDataPairParam Type_MetaData[] = {
		{ "Category", "Quick Widget Tools|Sequence Retiming" },
#if !UE_BUILD_SHIPPING
		{ "Comment", "/**\n\x09 * Affine-transform this section and its native channels in the existing tick resolution.\n\x09 * Absolute times use PivotTick; section-relative channels and durations scale about zero.\n\x09 * Preserves source animation offsets and playback rates for the caller to handle.\n\x09 * Participates in the caller's transaction, and does not save or start a transaction.\n\x09 */" },
#endif
		{ "CPP_Default_PivotTick", "0" },
		{ "ModuleRelativePath", "Public/QuickWidgetToolsSequenceRetimerLibrary.h" },
#if !UE_BUILD_SHIPPING
		{ "ToolTip", "Affine-transform this section and its native channels in the existing tick resolution.\nAbsolute times use PivotTick; section-relative channels and durations scale about zero.\nPreserves source animation offsets and playback rates for the caller to handle.\nParticipates in the caller's transaction, and does not save or start a transaction." },
#endif
	};
	static constexpr UECodeGen_Private::FMetaDataPairParam NewProp_Section_MetaData[] = {
		{ "EditInline", "true" },
	};
#endif // WITH_METADATA

// ********** Begin Function TransformSection constinit property declarations **********************
	static const UECodeGen_Private::FObjectPropertyParams NewProp_Section;
	static const UECodeGen_Private::FDoublePropertyParams NewProp_Scale;
	static const UECodeGen_Private::FIntPropertyParams NewProp_PivotTick;
	static void NewProp_ReturnValue_SetBit(void* Obj)
	{
		((QuickWidgetToolsSequenceRetimerLibrary_eventTransformSection_Parms*)Obj)->ReturnValue = 1;
	}
	static const UECodeGen_Private::FBoolPropertyParams NewProp_ReturnValue;
	static const UECodeGen_Private::FPropertyParamsBase* const PropPointers[];
// ********** End Function TransformSection constinit property declarations ************************
	static const UECodeGen_Private::FFunctionParams FuncParams;
};

// ********** Begin Function TransformSection Property Definitions *********************************
const UECodeGen_Private::FObjectPropertyParams UHT_STATICS::NewProp_Section = { "Section", nullptr, (EPropertyFlags)0x0010000000080080, UECodeGen_Private::EPropertyGenFlags::Object, nullptr, nullptr, 1, STRUCT_OFFSET(QuickWidgetToolsSequenceRetimerLibrary_eventTransformSection_Parms, Section), Z_Construct_UClass_UMovieSceneSection, METADATA_PARAMS(UE_ARRAY_COUNT(NewProp_Section_MetaData), NewProp_Section_MetaData) };
const UECodeGen_Private::FDoublePropertyParams UHT_STATICS::NewProp_Scale = { "Scale", nullptr, (EPropertyFlags)0x0010000000000080, UECodeGen_Private::EPropertyGenFlags::Double, nullptr, nullptr, 1, STRUCT_OFFSET(QuickWidgetToolsSequenceRetimerLibrary_eventTransformSection_Parms, Scale), METADATA_PARAMS(0, nullptr) };
const UECodeGen_Private::FIntPropertyParams UHT_STATICS::NewProp_PivotTick = { "PivotTick", nullptr, (EPropertyFlags)0x0010000000000080, UECodeGen_Private::EPropertyGenFlags::Int, nullptr, nullptr, 1, STRUCT_OFFSET(QuickWidgetToolsSequenceRetimerLibrary_eventTransformSection_Parms, PivotTick), METADATA_PARAMS(0, nullptr) };
const UECodeGen_Private::FBoolPropertyParams UHT_STATICS::NewProp_ReturnValue = { "ReturnValue", nullptr, (EPropertyFlags)0x0010000000000580, UECodeGen_Private::EPropertyGenFlags::Bool | UECodeGen_Private::EPropertyGenFlags::NativeBool, nullptr, nullptr, 1, sizeof(bool), sizeof(QuickWidgetToolsSequenceRetimerLibrary_eventTransformSection_Parms), &UHT_STATICS::NewProp_ReturnValue_SetBit, METADATA_PARAMS(0, nullptr) };
const UECodeGen_Private::FPropertyParamsBase* const UHT_STATICS::PropPointers[] = {
	(const UECodeGen_Private::FPropertyParamsBase*)&UHT_STATICS::NewProp_Section,
	(const UECodeGen_Private::FPropertyParamsBase*)&UHT_STATICS::NewProp_Scale,
	(const UECodeGen_Private::FPropertyParamsBase*)&UHT_STATICS::NewProp_PivotTick,
	(const UECodeGen_Private::FPropertyParamsBase*)&UHT_STATICS::NewProp_ReturnValue,
};
static_assert(UE_ARRAY_COUNT(UHT_STATICS::PropPointers) < 2048);
// ********** End Function TransformSection Property Definitions ***********************************
const UECodeGen_Private::FFunctionParams UHT_STATICS::FuncParams = { { (FTypeConstructFunc*)Z_Construct_UClass_UQuickWidgetToolsSequenceRetimerLibrary, nullptr, "TransformSection", UHT_STATICS::PropPointers, UE_ARRAY_COUNT(UHT_STATICS::PropPointers), DataSizeOf<UHT_STATICS::QuickWidgetToolsSequenceRetimerLibrary_eventTransformSection_Parms>(), RF_Public|RF_Transient|RF_MarkAsNative, (EFunctionFlags)0x04022401, 0, 0, METADATA_PARAMS(UE_ARRAY_COUNT(UHT_STATICS::Type_MetaData), UHT_STATICS::Type_MetaData)},  };
static_assert(sizeof(UHT_STATICS::QuickWidgetToolsSequenceRetimerLibrary_eventTransformSection_Parms) < MAX_uint16);
UFunction* Z_Construct_UFunction_UQuickWidgetToolsSequenceRetimerLibrary_TransformSection(ETypeConstructPhase Phase)
{
	static UFunction* ReturnFunction = nullptr;
	if (!ReturnFunction)
	{
		UECodeGen_Private::ConstructUFunction(&ReturnFunction, UHT_STATICS::FuncParams);
	}
	return ReturnFunction;
}
#undef UHT_STATICS
DEFINE_FUNCTION(UQuickWidgetToolsSequenceRetimerLibrary::execTransformSection)
{
	P_GET_OBJECT(UMovieSceneSection,Z_Param_Section);
	P_GET_PROPERTY(FDoubleProperty,Z_Param_Scale);
	P_GET_PROPERTY(FIntProperty,Z_Param_PivotTick);
	P_FINISH;
	P_NATIVE_BEGIN;
	*(bool*)Z_Param__Result=UQuickWidgetToolsSequenceRetimerLibrary::TransformSection(Z_Param_Section,Z_Param_Scale,Z_Param_PivotTick);
	P_NATIVE_END;
}
// ********** End Class UQuickWidgetToolsSequenceRetimerLibrary Function TransformSection **********

// ********** Begin Class UQuickWidgetToolsSequenceRetimerLibrary Function ValidateSectionTransform 
#ifdef UHT_STATICS
#error UHT_STATICS already defined
#endif
#define UHT_STATICS Z_Construct_UFunction_UQuickWidgetToolsSequenceRetimerLibrary_ValidateSectionTransform_Statics
struct UHT_STATICS
{
	struct QuickWidgetToolsSequenceRetimerLibrary_eventValidateSectionTransform_Parms
	{
		UMovieSceneSection* Section;
		double Scale;
		int32 PivotTick;
		bool ReturnValue;
	};
#if WITH_METADATA
	static constexpr UECodeGen_Private::FMetaDataPairParam Type_MetaData[] = {
		{ "Category", "Quick Widget Tools|Sequence Retiming" },
#if !UE_BUILD_SHIPPING
		{ "Comment", "/** Check times, collisions, and tangent arithmetic without modifying the section. */" },
#endif
		{ "CPP_Default_PivotTick", "0" },
		{ "ModuleRelativePath", "Public/QuickWidgetToolsSequenceRetimerLibrary.h" },
#if !UE_BUILD_SHIPPING
		{ "ToolTip", "Check times, collisions, and tangent arithmetic without modifying the section." },
#endif
	};
	static constexpr UECodeGen_Private::FMetaDataPairParam NewProp_Section_MetaData[] = {
		{ "EditInline", "true" },
	};
#endif // WITH_METADATA

// ********** Begin Function ValidateSectionTransform constinit property declarations **************
	static const UECodeGen_Private::FObjectPropertyParams NewProp_Section;
	static const UECodeGen_Private::FDoublePropertyParams NewProp_Scale;
	static const UECodeGen_Private::FIntPropertyParams NewProp_PivotTick;
	static void NewProp_ReturnValue_SetBit(void* Obj)
	{
		((QuickWidgetToolsSequenceRetimerLibrary_eventValidateSectionTransform_Parms*)Obj)->ReturnValue = 1;
	}
	static const UECodeGen_Private::FBoolPropertyParams NewProp_ReturnValue;
	static const UECodeGen_Private::FPropertyParamsBase* const PropPointers[];
// ********** End Function ValidateSectionTransform constinit property declarations ****************
	static const UECodeGen_Private::FFunctionParams FuncParams;
};

// ********** Begin Function ValidateSectionTransform Property Definitions *************************
const UECodeGen_Private::FObjectPropertyParams UHT_STATICS::NewProp_Section = { "Section", nullptr, (EPropertyFlags)0x0010000000080080, UECodeGen_Private::EPropertyGenFlags::Object, nullptr, nullptr, 1, STRUCT_OFFSET(QuickWidgetToolsSequenceRetimerLibrary_eventValidateSectionTransform_Parms, Section), Z_Construct_UClass_UMovieSceneSection, METADATA_PARAMS(UE_ARRAY_COUNT(NewProp_Section_MetaData), NewProp_Section_MetaData) };
const UECodeGen_Private::FDoublePropertyParams UHT_STATICS::NewProp_Scale = { "Scale", nullptr, (EPropertyFlags)0x0010000000000080, UECodeGen_Private::EPropertyGenFlags::Double, nullptr, nullptr, 1, STRUCT_OFFSET(QuickWidgetToolsSequenceRetimerLibrary_eventValidateSectionTransform_Parms, Scale), METADATA_PARAMS(0, nullptr) };
const UECodeGen_Private::FIntPropertyParams UHT_STATICS::NewProp_PivotTick = { "PivotTick", nullptr, (EPropertyFlags)0x0010000000000080, UECodeGen_Private::EPropertyGenFlags::Int, nullptr, nullptr, 1, STRUCT_OFFSET(QuickWidgetToolsSequenceRetimerLibrary_eventValidateSectionTransform_Parms, PivotTick), METADATA_PARAMS(0, nullptr) };
const UECodeGen_Private::FBoolPropertyParams UHT_STATICS::NewProp_ReturnValue = { "ReturnValue", nullptr, (EPropertyFlags)0x0010000000000580, UECodeGen_Private::EPropertyGenFlags::Bool | UECodeGen_Private::EPropertyGenFlags::NativeBool, nullptr, nullptr, 1, sizeof(bool), sizeof(QuickWidgetToolsSequenceRetimerLibrary_eventValidateSectionTransform_Parms), &UHT_STATICS::NewProp_ReturnValue_SetBit, METADATA_PARAMS(0, nullptr) };
const UECodeGen_Private::FPropertyParamsBase* const UHT_STATICS::PropPointers[] = {
	(const UECodeGen_Private::FPropertyParamsBase*)&UHT_STATICS::NewProp_Section,
	(const UECodeGen_Private::FPropertyParamsBase*)&UHT_STATICS::NewProp_Scale,
	(const UECodeGen_Private::FPropertyParamsBase*)&UHT_STATICS::NewProp_PivotTick,
	(const UECodeGen_Private::FPropertyParamsBase*)&UHT_STATICS::NewProp_ReturnValue,
};
static_assert(UE_ARRAY_COUNT(UHT_STATICS::PropPointers) < 2048);
// ********** End Function ValidateSectionTransform Property Definitions ***************************
const UECodeGen_Private::FFunctionParams UHT_STATICS::FuncParams = { { (FTypeConstructFunc*)Z_Construct_UClass_UQuickWidgetToolsSequenceRetimerLibrary, nullptr, "ValidateSectionTransform", UHT_STATICS::PropPointers, UE_ARRAY_COUNT(UHT_STATICS::PropPointers), DataSizeOf<UHT_STATICS::QuickWidgetToolsSequenceRetimerLibrary_eventValidateSectionTransform_Parms>(), RF_Public|RF_Transient|RF_MarkAsNative, (EFunctionFlags)0x04022401, 0, 0, METADATA_PARAMS(UE_ARRAY_COUNT(UHT_STATICS::Type_MetaData), UHT_STATICS::Type_MetaData)},  };
static_assert(sizeof(UHT_STATICS::QuickWidgetToolsSequenceRetimerLibrary_eventValidateSectionTransform_Parms) < MAX_uint16);
UFunction* Z_Construct_UFunction_UQuickWidgetToolsSequenceRetimerLibrary_ValidateSectionTransform(ETypeConstructPhase Phase)
{
	static UFunction* ReturnFunction = nullptr;
	if (!ReturnFunction)
	{
		UECodeGen_Private::ConstructUFunction(&ReturnFunction, UHT_STATICS::FuncParams);
	}
	return ReturnFunction;
}
#undef UHT_STATICS
DEFINE_FUNCTION(UQuickWidgetToolsSequenceRetimerLibrary::execValidateSectionTransform)
{
	P_GET_OBJECT(UMovieSceneSection,Z_Param_Section);
	P_GET_PROPERTY(FDoubleProperty,Z_Param_Scale);
	P_GET_PROPERTY(FIntProperty,Z_Param_PivotTick);
	P_FINISH;
	P_NATIVE_BEGIN;
	*(bool*)Z_Param__Result=UQuickWidgetToolsSequenceRetimerLibrary::ValidateSectionTransform(Z_Param_Section,Z_Param_Scale,Z_Param_PivotTick);
	P_NATIVE_END;
}
// ********** End Class UQuickWidgetToolsSequenceRetimerLibrary Function ValidateSectionTransform **

// ********** Begin Class UQuickWidgetToolsSequenceRetimerLibrary **********************************
#ifdef UHT_STATICS
#error UHT_STATICS already defined
#endif
#define UHT_STATICS Z_Construct_UClass_UQuickWidgetToolsSequenceRetimerLibrary_Statics
struct UHT_STATICS
{
#if WITH_METADATA
	static constexpr UECodeGen_Private::FMetaDataPairParam Type_MetaData[] = {
#if !UE_BUILD_SHIPPING
		{ "Comment", "/** Native channel access for the editor-only sequence FPS retimer. */" },
#endif
		{ "IncludePath", "QuickWidgetToolsSequenceRetimerLibrary.h" },
		{ "ModuleRelativePath", "Public/QuickWidgetToolsSequenceRetimerLibrary.h" },
#if !UE_BUILD_SHIPPING
		{ "ToolTip", "Native channel access for the editor-only sequence FPS retimer." },
#endif
	};
#endif // WITH_METADATA

// ********** Begin Class UQuickWidgetToolsSequenceRetimerLibrary constinit property declarations **
// ********** End Class UQuickWidgetToolsSequenceRetimerLibrary constinit property declarations ****
	static constexpr UE::CodeGen::FClassNativeFunction Funcs[] = {
		{ .NameUTF8 = UTF8TEXT("InspectSection"), .Pointer = &UQuickWidgetToolsSequenceRetimerLibrary::execInspectSection },
		{ .NameUTF8 = UTF8TEXT("RollbackLastTransaction"), .Pointer = &UQuickWidgetToolsSequenceRetimerLibrary::execRollbackLastTransaction },
		{ .NameUTF8 = UTF8TEXT("SetPlaybackRangeTicks"), .Pointer = &UQuickWidgetToolsSequenceRetimerLibrary::execSetPlaybackRangeTicks },
		{ .NameUTF8 = UTF8TEXT("TransformSection"), .Pointer = &UQuickWidgetToolsSequenceRetimerLibrary::execTransformSection },
		{ .NameUTF8 = UTF8TEXT("ValidateSectionTransform"), .Pointer = &UQuickWidgetToolsSequenceRetimerLibrary::execValidateSectionTransform },
	};
	static FTypeConstructFunc* DependentSingletons[];
	static constexpr FClassFunctionLinkInfo FuncInfo[] = {
		{ &Z_Construct_UFunction_UQuickWidgetToolsSequenceRetimerLibrary_InspectSection, "InspectSection" }, // 8651e25775e8d233af7f4afdd6810559ca4f43fb
		{ &Z_Construct_UFunction_UQuickWidgetToolsSequenceRetimerLibrary_RollbackLastTransaction, "RollbackLastTransaction" }, // 8adeacfe308bfbf6f4bf829a66a67ec960764141
		{ &Z_Construct_UFunction_UQuickWidgetToolsSequenceRetimerLibrary_SetPlaybackRangeTicks, "SetPlaybackRangeTicks" }, // 2c4c250850951d2164e77ec69335800ddf7c0cce
		{ &Z_Construct_UFunction_UQuickWidgetToolsSequenceRetimerLibrary_TransformSection, "TransformSection" }, // 128b8c8fac30f8020f6f5878fc483408bf47184b
		{ &Z_Construct_UFunction_UQuickWidgetToolsSequenceRetimerLibrary_ValidateSectionTransform, "ValidateSectionTransform" }, // ed81b46a6bcc88f1d721c8d09065e22dd7178c57
	};
	static_assert(UE_ARRAY_COUNT(FuncInfo) < 2048);
	static constexpr FCppClassTypeInfoStatic StaticCppClassTypeInfo = {
		TCppClassTypeTraits<UQuickWidgetToolsSequenceRetimerLibrary>::IsAbstract,
	};
	static const UECodeGen_Private::FClassParams ClassParams;
}; // struct UHT_STATICS
FTypeConstructFunc* UHT_STATICS::DependentSingletons[] = {
	(FTypeConstructFunc*)Z_Construct_UClass_UBlueprintFunctionLibrary,
	(FTypeConstructFunc*)Z_Construct_UPackage__Script_QuickWidgetTools,
};
static_assert(UE_ARRAY_COUNT(UHT_STATICS::DependentSingletons) < 16);
const UECodeGen_Private::FClassParams UHT_STATICS::ClassParams = {
	&Z_Construct_UClass_UQuickWidgetToolsSequenceRetimerLibrary,
	nullptr,
	&StaticCppClassTypeInfo,
	DependentSingletons,
	FuncInfo,
	nullptr,
	nullptr,
	UE_ARRAY_COUNT(DependentSingletons),
	UE_ARRAY_COUNT(FuncInfo),
	0,
	0,
	0x001000A0u,
	METADATA_PARAMS(UE_ARRAY_COUNT(UHT_STATICS::Type_MetaData), UHT_STATICS::Type_MetaData)
};
static void UQuickWidgetToolsSequenceRetimerLibrary_StaticRegisterNativesUQuickWidgetToolsSequenceRetimerLibrary()
{
	UClass* Class = UQuickWidgetToolsSequenceRetimerLibrary::StaticClass();
	FNativeFunctionRegistrar::RegisterFunctions(Class, 		MakeConstArrayView(UHT_STATICS::Funcs));
}
FClassRegistrationInfo Z_Registration_Info_UClass_UQuickWidgetToolsSequenceRetimerLibrary;
UClass* Z_Construct_UClass_UQuickWidgetToolsSequenceRetimerLibrary(ETypeConstructPhase Phase)
{
	if (Phase == ETypeConstructPhase::Inner)
	{
		using TClass = UQuickWidgetToolsSequenceRetimerLibrary;
		if (!Z_Registration_Info_UClass_UQuickWidgetToolsSequenceRetimerLibrary.InnerSingleton)
		{
			GetPrivateStaticClassBody(
				TClass::StaticPackage(),
				TEXT("QuickWidgetToolsSequenceRetimerLibrary"),
				Z_Registration_Info_UClass_UQuickWidgetToolsSequenceRetimerLibrary.InnerSingleton,
				UQuickWidgetToolsSequenceRetimerLibrary_StaticRegisterNativesUQuickWidgetToolsSequenceRetimerLibrary,
				DataSizeOf<TClass>(),
				alignof(TClass),
				TClass::StaticClassFlags,
				TClass::StaticClassCastFlags(),
				TClass::StaticConfigName(),
				(UClass::ClassConstructorType)InternalConstructor<TClass>,
				(UClass::ClassVTableHelperCtorCallerType)InternalVTableHelperCtorCaller<TClass>,
				UOBJECT_CPPCLASS_STATICFUNCTIONS_FORCLASS(TClass),
				&TClass::Super::StaticClass,
				&TClass::WithinClass::StaticClass
			);
		}
		return Z_Registration_Info_UClass_UQuickWidgetToolsSequenceRetimerLibrary.InnerSingleton;
	}
	if (!Z_Registration_Info_UClass_UQuickWidgetToolsSequenceRetimerLibrary.OuterSingleton)
	{
		UECodeGen_Private::ConstructUClass(Z_Registration_Info_UClass_UQuickWidgetToolsSequenceRetimerLibrary.OuterSingleton, UHT_STATICS::ClassParams);
	}
	return Z_Registration_Info_UClass_UQuickWidgetToolsSequenceRetimerLibrary.OuterSingleton;
}
#undef UHT_STATICS
UQuickWidgetToolsSequenceRetimerLibrary::UQuickWidgetToolsSequenceRetimerLibrary(const FObjectInitializer& ObjectInitializer) : Super(ObjectInitializer) {}
DEFINE_VTABLE_PTR_HELPER_CTOR_NS(, UQuickWidgetToolsSequenceRetimerLibrary);
UQuickWidgetToolsSequenceRetimerLibrary::~UQuickWidgetToolsSequenceRetimerLibrary() {}
// ********** End Class UQuickWidgetToolsSequenceRetimerLibrary ************************************

// ********** Begin Registration *******************************************************************
#ifdef UHT_STATICS
#error UHT_STATICS already defined
#endif
#define UHT_STATICS Z_CompiledInDeferFile_FID_DefectToolsDev_Plugins_QuickWidgetTools_Source_QuickWidgetTools_Public_QuickWidgetToolsSequenceRetimerLibrary_h__Script_QuickWidgetTools_Statics
struct UHT_STATICS
{
	static constexpr FClassRegisterCompiledInInfo ClassInfo[] = {
		{ Z_Construct_UClass_UQuickWidgetToolsSequenceRetimerLibrary, TEXT("UQuickWidgetToolsSequenceRetimerLibrary"), &Z_Registration_Info_UClass_UQuickWidgetToolsSequenceRetimerLibrary, CONSTRUCT_RELOAD_VERSION_INFO(FClassReloadVersionInfo, sizeof(UQuickWidgetToolsSequenceRetimerLibrary), 3887229875U) },
	};
}; // UHT_STATICS 
static FRegisterCompiledInInfo Z_CompiledInDeferFile_FID_DefectToolsDev_Plugins_QuickWidgetTools_Source_QuickWidgetTools_Public_QuickWidgetToolsSequenceRetimerLibrary_h__Script_QuickWidgetTools_ea73e10d4465fa6096925722e395164ef2dcc58c{
	TEXT("/Script/QuickWidgetTools"),
	UHT_STATICS::ClassInfo, UE_ARRAY_COUNT(UHT_STATICS::ClassInfo),
	nullptr, 0,
	nullptr, 0,
	nullptr, 0,
};
#undef UHT_STATICS
// ********** End Registration *********************************************************************
#undef UHT_STRUCT_BASE

PRAGMA_ENABLE_DEPRECATION_WARNINGS
