// Copyright Epic Games, Inc. All Rights Reserved.
/*===========================================================================
	Generated code exported from UnrealHeaderTool.
	DO NOT modify this manually! Edit the corresponding .h files instead!
===========================================================================*/

// IWYU pragma: private, include "QuickWidgetToolsSequenceRetimerLibrary.h"

#ifdef QUICKWIDGETTOOLS_QuickWidgetToolsSequenceRetimerLibrary_generated_h
#error "QuickWidgetToolsSequenceRetimerLibrary.generated.h already included, missing '#pragma once' in QuickWidgetToolsSequenceRetimerLibrary.h"
#endif
#define QUICKWIDGETTOOLS_QuickWidgetToolsSequenceRetimerLibrary_generated_h

#include "UObject/ObjectMacros.h"
#include "UObject/ReflectedTypeAccessors.h"
#include "UObject/ScriptMacros.h"

PRAGMA_DISABLE_DEPRECATION_WARNINGS
class UMovieSceneSection;
class UMovieSceneSequence;

// ********** Begin Class UQuickWidgetToolsSequenceRetimerLibrary **********************************
#define FID_DefectToolsDev_Plugins_QuickWidgetTools_Source_QuickWidgetTools_Public_QuickWidgetToolsSequenceRetimerLibrary_h_14_RPC_WRAPPERS_NO_PURE_DECLS \
	DECLARE_FUNCTION(execRollbackLastTransaction); \
	DECLARE_FUNCTION(execSetPlaybackRangeTicks); \
	DECLARE_FUNCTION(execTransformSection); \
	DECLARE_FUNCTION(execValidateSectionTransform); \
	DECLARE_FUNCTION(execInspectSection);


struct Z_Construct_UClass_UQuickWidgetToolsSequenceRetimerLibrary_Statics;
QUICKWIDGETTOOLS_API UClass* Z_Construct_UClass_UQuickWidgetToolsSequenceRetimerLibrary(ETypeConstructPhase);

#define FID_DefectToolsDev_Plugins_QuickWidgetTools_Source_QuickWidgetTools_Public_QuickWidgetToolsSequenceRetimerLibrary_h_14_INCLASS_NO_PURE_DECLS \
private: \
	friend struct ::Z_Construct_UClass_UQuickWidgetToolsSequenceRetimerLibrary_Statics; \
	friend QUICKWIDGETTOOLS_API UClass* ::Z_Construct_UClass_UQuickWidgetToolsSequenceRetimerLibrary(ETypeConstructPhase); \
public: \
	DECLARE_CLASS2(UQuickWidgetToolsSequenceRetimerLibrary, UBlueprintFunctionLibrary, COMPILED_IN_FLAGS(0), CASTCLASS_None, TEXT("/Script/QuickWidgetTools"), Z_Construct_UClass_UQuickWidgetToolsSequenceRetimerLibrary) \
	DECLARE_SERIALIZER(UQuickWidgetToolsSequenceRetimerLibrary)


#define FID_DefectToolsDev_Plugins_QuickWidgetTools_Source_QuickWidgetTools_Public_QuickWidgetToolsSequenceRetimerLibrary_h_14_ENHANCED_CONSTRUCTORS \
	/** Standard constructor, called after all reflected properties have been initialized */ \
	NO_API UQuickWidgetToolsSequenceRetimerLibrary(const FObjectInitializer& ObjectInitializer = FObjectInitializer::Get()); \
	/** Deleted move- and copy-constructors, should never be used */ \
	UQuickWidgetToolsSequenceRetimerLibrary(UQuickWidgetToolsSequenceRetimerLibrary&&) = delete; \
	UQuickWidgetToolsSequenceRetimerLibrary(const UQuickWidgetToolsSequenceRetimerLibrary&) = delete; \
	DECLARE_VTABLE_PTR_HELPER_CTOR(NO_API, UQuickWidgetToolsSequenceRetimerLibrary); \
	DEFINE_VTABLE_PTR_HELPER_CTOR_CALLER(UQuickWidgetToolsSequenceRetimerLibrary); \
	DEFINE_DEFAULT_OBJECT_INITIALIZER_CONSTRUCTOR_CALL(UQuickWidgetToolsSequenceRetimerLibrary) \
	NO_API virtual ~UQuickWidgetToolsSequenceRetimerLibrary();


#define FID_DefectToolsDev_Plugins_QuickWidgetTools_Source_QuickWidgetTools_Public_QuickWidgetToolsSequenceRetimerLibrary_h_11_PROLOG
#define FID_DefectToolsDev_Plugins_QuickWidgetTools_Source_QuickWidgetTools_Public_QuickWidgetToolsSequenceRetimerLibrary_h_14_GENERATED_BODY \
PRAGMA_DISABLE_DEPRECATION_WARNINGS \
public: \
	FID_DefectToolsDev_Plugins_QuickWidgetTools_Source_QuickWidgetTools_Public_QuickWidgetToolsSequenceRetimerLibrary_h_14_RPC_WRAPPERS_NO_PURE_DECLS \
	FID_DefectToolsDev_Plugins_QuickWidgetTools_Source_QuickWidgetTools_Public_QuickWidgetToolsSequenceRetimerLibrary_h_14_INCLASS_NO_PURE_DECLS \
	FID_DefectToolsDev_Plugins_QuickWidgetTools_Source_QuickWidgetTools_Public_QuickWidgetToolsSequenceRetimerLibrary_h_14_ENHANCED_CONSTRUCTORS \
private: \
PRAGMA_ENABLE_DEPRECATION_WARNINGS


class UQuickWidgetToolsSequenceRetimerLibrary;

// ********** End Class UQuickWidgetToolsSequenceRetimerLibrary ************************************

#undef CURRENT_FILE_ID
#define CURRENT_FILE_ID FID_DefectToolsDev_Plugins_QuickWidgetTools_Source_QuickWidgetTools_Public_QuickWidgetToolsSequenceRetimerLibrary_h

PRAGMA_ENABLE_DEPRECATION_WARNINGS
