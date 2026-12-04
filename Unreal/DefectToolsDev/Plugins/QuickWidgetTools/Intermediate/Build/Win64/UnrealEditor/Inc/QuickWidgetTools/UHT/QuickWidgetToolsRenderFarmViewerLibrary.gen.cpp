// Copyright Epic Games, Inc. All Rights Reserved.
/*===========================================================================
	Generated code exported from UnrealHeaderTool.
	DO NOT modify this manually! Edit the corresponding .h files instead!
===========================================================================*/

#include "UObject/GeneratedCppIncludes.h"
#include "QuickWidgetToolsRenderFarmViewerLibrary.h"

PRAGMA_DISABLE_DEPRECATION_WARNINGS
static_assert(!UE_WITH_CONSTINIT_UOBJECT, "This generated code can only be compiled with !UE_WITH_CONSTINIT_UOBJECT");
void EmptyLinkFunctionForGeneratedCodeQuickWidgetToolsRenderFarmViewerLibrary() {}

// ********** Begin Cross Module References ********************************************************
ENGINE_API UClass* Z_Construct_UClass_UBlueprintFunctionLibrary(ETypeConstructPhase);
BLUTILITY_API UClass* Z_Construct_UClass_UEditorUtilityWidget(ETypeConstructPhase);
COREUOBJECT_API UClass* Z_Construct_UClass_UObject(ETypeConstructPhase);
// ********** End Cross Module References **********************************************************

// ********** Begin Same Module References *********************************************************
UPackage* Z_Construct_UPackage__Script_QuickWidgetTools(ETypeConstructPhase);
QUICKWIDGETTOOLS_API UClass* Z_Construct_UClass_UQuickWidgetToolsRenderFarmViewerLibrary(ETypeConstructPhase);
QUICKWIDGETTOOLS_API UClass* Z_Construct_UClass_UQuickWidgetToolsRenderFarmViewerLibrary(ETypeConstructPhase);
// ********** End Same Module References ***********************************************************
#define UHT_STRUCT_BASE(INIT) UE::CodeGen::ConstInit::TCompiledInObjectPtr<const FStructBaseChain>(UE::Private::AsStructBaseChain(INIT))

// ********** Begin Class UQuickWidgetToolsRenderFarmViewerLibrary Function CloseViewer ************
#ifdef UHT_STATICS
#error UHT_STATICS already defined
#endif
#define UHT_STATICS Z_Construct_UFunction_UQuickWidgetToolsRenderFarmViewerLibrary_CloseViewer_Statics
struct UHT_STATICS
{
	struct QuickWidgetToolsRenderFarmViewerLibrary_eventCloseViewer_Parms
	{
		bool ReturnValue;
	};
#if WITH_METADATA
	static constexpr UECodeGen_Private::FMetaDataPairParam Type_MetaData[] = {
		{ "Category", "Quick Widget Tools|Render Farm" },
		{ "ModuleRelativePath", "Public/QuickWidgetToolsRenderFarmViewerLibrary.h" },
	};
#endif // WITH_METADATA

// ********** Begin Function CloseViewer constinit property declarations ***************************
	static void NewProp_ReturnValue_SetBit(void* Obj)
	{
		((QuickWidgetToolsRenderFarmViewerLibrary_eventCloseViewer_Parms*)Obj)->ReturnValue = 1;
	}
	static const UECodeGen_Private::FBoolPropertyParams NewProp_ReturnValue;
	static const UECodeGen_Private::FPropertyParamsBase* const PropPointers[];
// ********** End Function CloseViewer constinit property declarations *****************************
	static const UECodeGen_Private::FFunctionParams FuncParams;
};

// ********** Begin Function CloseViewer Property Definitions **************************************
const UECodeGen_Private::FBoolPropertyParams UHT_STATICS::NewProp_ReturnValue = { "ReturnValue", nullptr, (EPropertyFlags)0x0010000000000580, UECodeGen_Private::EPropertyGenFlags::Bool | UECodeGen_Private::EPropertyGenFlags::NativeBool, nullptr, nullptr, 1, sizeof(bool), sizeof(QuickWidgetToolsRenderFarmViewerLibrary_eventCloseViewer_Parms), &UHT_STATICS::NewProp_ReturnValue_SetBit, METADATA_PARAMS(0, nullptr) };
const UECodeGen_Private::FPropertyParamsBase* const UHT_STATICS::PropPointers[] = {
	(const UECodeGen_Private::FPropertyParamsBase*)&UHT_STATICS::NewProp_ReturnValue,
};
static_assert(UE_ARRAY_COUNT(UHT_STATICS::PropPointers) < 2048);
// ********** End Function CloseViewer Property Definitions ****************************************
const UECodeGen_Private::FFunctionParams UHT_STATICS::FuncParams = { { (FTypeConstructFunc*)Z_Construct_UClass_UQuickWidgetToolsRenderFarmViewerLibrary, nullptr, "CloseViewer", UHT_STATICS::PropPointers, UE_ARRAY_COUNT(UHT_STATICS::PropPointers), DataSizeOf<UHT_STATICS::QuickWidgetToolsRenderFarmViewerLibrary_eventCloseViewer_Parms>(), RF_Public|RF_Transient|RF_MarkAsNative, (EFunctionFlags)0x04022401, 0, 0, METADATA_PARAMS(UE_ARRAY_COUNT(UHT_STATICS::Type_MetaData), UHT_STATICS::Type_MetaData)},  };
static_assert(sizeof(UHT_STATICS::QuickWidgetToolsRenderFarmViewerLibrary_eventCloseViewer_Parms) < MAX_uint16);
UFunction* Z_Construct_UFunction_UQuickWidgetToolsRenderFarmViewerLibrary_CloseViewer(ETypeConstructPhase Phase)
{
	static UFunction* ReturnFunction = nullptr;
	if (!ReturnFunction)
	{
		UECodeGen_Private::ConstructUFunction(&ReturnFunction, UHT_STATICS::FuncParams);
	}
	return ReturnFunction;
}
#undef UHT_STATICS
DEFINE_FUNCTION(UQuickWidgetToolsRenderFarmViewerLibrary::execCloseViewer)
{
	P_FINISH;
	P_NATIVE_BEGIN;
	*(bool*)Z_Param__Result=UQuickWidgetToolsRenderFarmViewerLibrary::CloseViewer();
	P_NATIVE_END;
}
// ********** End Class UQuickWidgetToolsRenderFarmViewerLibrary Function CloseViewer **************

// ********** Begin Class UQuickWidgetToolsRenderFarmViewerLibrary Function GetActiveViewer ********
#ifdef UHT_STATICS
#error UHT_STATICS already defined
#endif
#define UHT_STATICS Z_Construct_UFunction_UQuickWidgetToolsRenderFarmViewerLibrary_GetActiveViewer_Statics
struct UHT_STATICS
{
	struct QuickWidgetToolsRenderFarmViewerLibrary_eventGetActiveViewer_Parms
	{
		UEditorUtilityWidget* ReturnValue;
	};
#if WITH_METADATA
	static constexpr UECodeGen_Private::FMetaDataPairParam Type_MetaData[] = {
		{ "Category", "Quick Widget Tools|Render Farm" },
		{ "ModuleRelativePath", "Public/QuickWidgetToolsRenderFarmViewerLibrary.h" },
	};
	static constexpr UECodeGen_Private::FMetaDataPairParam NewProp_ReturnValue_MetaData[] = {
		{ "EditInline", "true" },
	};
#endif // WITH_METADATA

// ********** Begin Function GetActiveViewer constinit property declarations ***********************
	static const UECodeGen_Private::FObjectPropertyParams NewProp_ReturnValue;
	static const UECodeGen_Private::FPropertyParamsBase* const PropPointers[];
// ********** End Function GetActiveViewer constinit property declarations *************************
	static const UECodeGen_Private::FFunctionParams FuncParams;
};

// ********** Begin Function GetActiveViewer Property Definitions **********************************
const UECodeGen_Private::FObjectPropertyParams UHT_STATICS::NewProp_ReturnValue = { "ReturnValue", nullptr, (EPropertyFlags)0x0010000000080588, UECodeGen_Private::EPropertyGenFlags::Object, nullptr, nullptr, 1, STRUCT_OFFSET(QuickWidgetToolsRenderFarmViewerLibrary_eventGetActiveViewer_Parms, ReturnValue), Z_Construct_UClass_UEditorUtilityWidget, METADATA_PARAMS(UE_ARRAY_COUNT(NewProp_ReturnValue_MetaData), NewProp_ReturnValue_MetaData) };
const UECodeGen_Private::FPropertyParamsBase* const UHT_STATICS::PropPointers[] = {
	(const UECodeGen_Private::FPropertyParamsBase*)&UHT_STATICS::NewProp_ReturnValue,
};
static_assert(UE_ARRAY_COUNT(UHT_STATICS::PropPointers) < 2048);
// ********** End Function GetActiveViewer Property Definitions ************************************
const UECodeGen_Private::FFunctionParams UHT_STATICS::FuncParams = { { (FTypeConstructFunc*)Z_Construct_UClass_UQuickWidgetToolsRenderFarmViewerLibrary, nullptr, "GetActiveViewer", UHT_STATICS::PropPointers, UE_ARRAY_COUNT(UHT_STATICS::PropPointers), DataSizeOf<UHT_STATICS::QuickWidgetToolsRenderFarmViewerLibrary_eventGetActiveViewer_Parms>(), RF_Public|RF_Transient|RF_MarkAsNative, (EFunctionFlags)0x14022401, 0, 0, METADATA_PARAMS(UE_ARRAY_COUNT(UHT_STATICS::Type_MetaData), UHT_STATICS::Type_MetaData)},  };
static_assert(sizeof(UHT_STATICS::QuickWidgetToolsRenderFarmViewerLibrary_eventGetActiveViewer_Parms) < MAX_uint16);
UFunction* Z_Construct_UFunction_UQuickWidgetToolsRenderFarmViewerLibrary_GetActiveViewer(ETypeConstructPhase Phase)
{
	static UFunction* ReturnFunction = nullptr;
	if (!ReturnFunction)
	{
		UECodeGen_Private::ConstructUFunction(&ReturnFunction, UHT_STATICS::FuncParams);
	}
	return ReturnFunction;
}
#undef UHT_STATICS
DEFINE_FUNCTION(UQuickWidgetToolsRenderFarmViewerLibrary::execGetActiveViewer)
{
	P_FINISH;
	P_NATIVE_BEGIN;
	*(UEditorUtilityWidget**)Z_Param__Result=UQuickWidgetToolsRenderFarmViewerLibrary::GetActiveViewer();
	P_NATIVE_END;
}
// ********** End Class UQuickWidgetToolsRenderFarmViewerLibrary Function GetActiveViewer **********

// ********** Begin Class UQuickWidgetToolsRenderFarmViewerLibrary Function OpenViewer *************
#ifdef UHT_STATICS
#error UHT_STATICS already defined
#endif
#define UHT_STATICS Z_Construct_UFunction_UQuickWidgetToolsRenderFarmViewerLibrary_OpenViewer_Statics
struct UHT_STATICS
{
	struct QuickWidgetToolsRenderFarmViewerLibrary_eventOpenViewer_Parms
	{
		bool ReturnValue;
	};
#if WITH_METADATA
	static constexpr UECodeGen_Private::FMetaDataPairParam Type_MetaData[] = {
		{ "Category", "Quick Widget Tools|Render Farm" },
		{ "ModuleRelativePath", "Public/QuickWidgetToolsRenderFarmViewerLibrary.h" },
	};
#endif // WITH_METADATA

// ********** Begin Function OpenViewer constinit property declarations ****************************
	static void NewProp_ReturnValue_SetBit(void* Obj)
	{
		((QuickWidgetToolsRenderFarmViewerLibrary_eventOpenViewer_Parms*)Obj)->ReturnValue = 1;
	}
	static const UECodeGen_Private::FBoolPropertyParams NewProp_ReturnValue;
	static const UECodeGen_Private::FPropertyParamsBase* const PropPointers[];
// ********** End Function OpenViewer constinit property declarations ******************************
	static const UECodeGen_Private::FFunctionParams FuncParams;
};

// ********** Begin Function OpenViewer Property Definitions ***************************************
const UECodeGen_Private::FBoolPropertyParams UHT_STATICS::NewProp_ReturnValue = { "ReturnValue", nullptr, (EPropertyFlags)0x0010000000000580, UECodeGen_Private::EPropertyGenFlags::Bool | UECodeGen_Private::EPropertyGenFlags::NativeBool, nullptr, nullptr, 1, sizeof(bool), sizeof(QuickWidgetToolsRenderFarmViewerLibrary_eventOpenViewer_Parms), &UHT_STATICS::NewProp_ReturnValue_SetBit, METADATA_PARAMS(0, nullptr) };
const UECodeGen_Private::FPropertyParamsBase* const UHT_STATICS::PropPointers[] = {
	(const UECodeGen_Private::FPropertyParamsBase*)&UHT_STATICS::NewProp_ReturnValue,
};
static_assert(UE_ARRAY_COUNT(UHT_STATICS::PropPointers) < 2048);
// ********** End Function OpenViewer Property Definitions *****************************************
const UECodeGen_Private::FFunctionParams UHT_STATICS::FuncParams = { { (FTypeConstructFunc*)Z_Construct_UClass_UQuickWidgetToolsRenderFarmViewerLibrary, nullptr, "OpenViewer", UHT_STATICS::PropPointers, UE_ARRAY_COUNT(UHT_STATICS::PropPointers), DataSizeOf<UHT_STATICS::QuickWidgetToolsRenderFarmViewerLibrary_eventOpenViewer_Parms>(), RF_Public|RF_Transient|RF_MarkAsNative, (EFunctionFlags)0x04022401, 0, 0, METADATA_PARAMS(UE_ARRAY_COUNT(UHT_STATICS::Type_MetaData), UHT_STATICS::Type_MetaData)},  };
static_assert(sizeof(UHT_STATICS::QuickWidgetToolsRenderFarmViewerLibrary_eventOpenViewer_Parms) < MAX_uint16);
UFunction* Z_Construct_UFunction_UQuickWidgetToolsRenderFarmViewerLibrary_OpenViewer(ETypeConstructPhase Phase)
{
	static UFunction* ReturnFunction = nullptr;
	if (!ReturnFunction)
	{
		UECodeGen_Private::ConstructUFunction(&ReturnFunction, UHT_STATICS::FuncParams);
	}
	return ReturnFunction;
}
#undef UHT_STATICS
DEFINE_FUNCTION(UQuickWidgetToolsRenderFarmViewerLibrary::execOpenViewer)
{
	P_FINISH;
	P_NATIVE_BEGIN;
	*(bool*)Z_Param__Result=UQuickWidgetToolsRenderFarmViewerLibrary::OpenViewer();
	P_NATIVE_END;
}
// ********** End Class UQuickWidgetToolsRenderFarmViewerLibrary Function OpenViewer ***************

// ********** Begin Class UQuickWidgetToolsRenderFarmViewerLibrary Function SetViewerTextProperty **
#ifdef UHT_STATICS
#error UHT_STATICS already defined
#endif
#define UHT_STATICS Z_Construct_UFunction_UQuickWidgetToolsRenderFarmViewerLibrary_SetViewerTextProperty_Statics
struct UHT_STATICS
{
	struct QuickWidgetToolsRenderFarmViewerLibrary_eventSetViewerTextProperty_Parms
	{
		UObject* Widget;
		FName PropertyName;
		FString Value;
		bool ReturnValue;
	};
#if WITH_METADATA
	static constexpr UECodeGen_Private::FMetaDataPairParam Type_MetaData[] = {
		{ "Category", "Quick Widget Tools|Render Farm" },
#if !UE_BUILD_SHIPPING
		{ "Comment", "/** Update an FText data variable on a transient designer widget instance. */" },
#endif
		{ "ModuleRelativePath", "Public/QuickWidgetToolsRenderFarmViewerLibrary.h" },
#if !UE_BUILD_SHIPPING
		{ "ToolTip", "Update an FText data variable on a transient designer widget instance." },
#endif
	};
	static constexpr UECodeGen_Private::FMetaDataPairParam NewProp_Value_MetaData[] = {
		{ "NativeConst", "" },
	};
#endif // WITH_METADATA

// ********** Begin Function SetViewerTextProperty constinit property declarations *****************
	static const UECodeGen_Private::FObjectPropertyParams NewProp_Widget;
	static const UECodeGen_Private::FNamePropertyParams NewProp_PropertyName;
	static const UECodeGen_Private::FStrPropertyParams NewProp_Value;
	static void NewProp_ReturnValue_SetBit(void* Obj)
	{
		((QuickWidgetToolsRenderFarmViewerLibrary_eventSetViewerTextProperty_Parms*)Obj)->ReturnValue = 1;
	}
	static const UECodeGen_Private::FBoolPropertyParams NewProp_ReturnValue;
	static const UECodeGen_Private::FPropertyParamsBase* const PropPointers[];
// ********** End Function SetViewerTextProperty constinit property declarations *******************
	static const UECodeGen_Private::FFunctionParams FuncParams;
};

// ********** Begin Function SetViewerTextProperty Property Definitions ****************************
const UECodeGen_Private::FObjectPropertyParams UHT_STATICS::NewProp_Widget = { "Widget", nullptr, (EPropertyFlags)0x0010000000000080, UECodeGen_Private::EPropertyGenFlags::Object, nullptr, nullptr, 1, STRUCT_OFFSET(QuickWidgetToolsRenderFarmViewerLibrary_eventSetViewerTextProperty_Parms, Widget), Z_Construct_UClass_UObject, METADATA_PARAMS(0, nullptr) };
const UECodeGen_Private::FNamePropertyParams UHT_STATICS::NewProp_PropertyName = { "PropertyName", nullptr, (EPropertyFlags)0x0010000000000080, UECodeGen_Private::EPropertyGenFlags::Name, nullptr, nullptr, 1, STRUCT_OFFSET(QuickWidgetToolsRenderFarmViewerLibrary_eventSetViewerTextProperty_Parms, PropertyName), METADATA_PARAMS(0, nullptr) };
const UECodeGen_Private::FStrPropertyParams UHT_STATICS::NewProp_Value = { "Value", nullptr, (EPropertyFlags)0x0010000000000080, UECodeGen_Private::EPropertyGenFlags::Str, nullptr, nullptr, 1, STRUCT_OFFSET(QuickWidgetToolsRenderFarmViewerLibrary_eventSetViewerTextProperty_Parms, Value), METADATA_PARAMS(UE_ARRAY_COUNT(NewProp_Value_MetaData), NewProp_Value_MetaData) };
const UECodeGen_Private::FBoolPropertyParams UHT_STATICS::NewProp_ReturnValue = { "ReturnValue", nullptr, (EPropertyFlags)0x0010000000000580, UECodeGen_Private::EPropertyGenFlags::Bool | UECodeGen_Private::EPropertyGenFlags::NativeBool, nullptr, nullptr, 1, sizeof(bool), sizeof(QuickWidgetToolsRenderFarmViewerLibrary_eventSetViewerTextProperty_Parms), &UHT_STATICS::NewProp_ReturnValue_SetBit, METADATA_PARAMS(0, nullptr) };
const UECodeGen_Private::FPropertyParamsBase* const UHT_STATICS::PropPointers[] = {
	(const UECodeGen_Private::FPropertyParamsBase*)&UHT_STATICS::NewProp_Widget,
	(const UECodeGen_Private::FPropertyParamsBase*)&UHT_STATICS::NewProp_PropertyName,
	(const UECodeGen_Private::FPropertyParamsBase*)&UHT_STATICS::NewProp_Value,
	(const UECodeGen_Private::FPropertyParamsBase*)&UHT_STATICS::NewProp_ReturnValue,
};
static_assert(UE_ARRAY_COUNT(UHT_STATICS::PropPointers) < 2048);
// ********** End Function SetViewerTextProperty Property Definitions ******************************
const UECodeGen_Private::FFunctionParams UHT_STATICS::FuncParams = { { (FTypeConstructFunc*)Z_Construct_UClass_UQuickWidgetToolsRenderFarmViewerLibrary, nullptr, "SetViewerTextProperty", UHT_STATICS::PropPointers, UE_ARRAY_COUNT(UHT_STATICS::PropPointers), DataSizeOf<UHT_STATICS::QuickWidgetToolsRenderFarmViewerLibrary_eventSetViewerTextProperty_Parms>(), RF_Public|RF_Transient|RF_MarkAsNative, (EFunctionFlags)0x04022401, 0, 0, METADATA_PARAMS(UE_ARRAY_COUNT(UHT_STATICS::Type_MetaData), UHT_STATICS::Type_MetaData)},  };
static_assert(sizeof(UHT_STATICS::QuickWidgetToolsRenderFarmViewerLibrary_eventSetViewerTextProperty_Parms) < MAX_uint16);
UFunction* Z_Construct_UFunction_UQuickWidgetToolsRenderFarmViewerLibrary_SetViewerTextProperty(ETypeConstructPhase Phase)
{
	static UFunction* ReturnFunction = nullptr;
	if (!ReturnFunction)
	{
		UECodeGen_Private::ConstructUFunction(&ReturnFunction, UHT_STATICS::FuncParams);
	}
	return ReturnFunction;
}
#undef UHT_STATICS
DEFINE_FUNCTION(UQuickWidgetToolsRenderFarmViewerLibrary::execSetViewerTextProperty)
{
	P_GET_OBJECT(UObject,Z_Param_Widget);
	P_GET_PROPERTY(FNameProperty,Z_Param_PropertyName);
	P_GET_PROPERTY(FStrProperty,Z_Param_Value);
	P_FINISH;
	P_NATIVE_BEGIN;
	*(bool*)Z_Param__Result=UQuickWidgetToolsRenderFarmViewerLibrary::SetViewerTextProperty(Z_Param_Widget,Z_Param_PropertyName,Z_Param_Value);
	P_NATIVE_END;
}
// ********** End Class UQuickWidgetToolsRenderFarmViewerLibrary Function SetViewerTextProperty ****

// ********** Begin Class UQuickWidgetToolsRenderFarmViewerLibrary *********************************
#ifdef UHT_STATICS
#error UHT_STATICS already defined
#endif
#define UHT_STATICS Z_Construct_UClass_UQuickWidgetToolsRenderFarmViewerLibrary_Statics
struct UHT_STATICS
{
#if WITH_METADATA
	static constexpr UECodeGen_Private::FMetaDataPairParam Type_MetaData[] = {
#if !UE_BUILD_SHIPPING
		{ "Comment", "/** Access to the level-independent Render Farm Viewer dock tab. */" },
#endif
		{ "IncludePath", "QuickWidgetToolsRenderFarmViewerLibrary.h" },
		{ "ModuleRelativePath", "Public/QuickWidgetToolsRenderFarmViewerLibrary.h" },
#if !UE_BUILD_SHIPPING
		{ "ToolTip", "Access to the level-independent Render Farm Viewer dock tab." },
#endif
	};
#endif // WITH_METADATA

// ********** Begin Class UQuickWidgetToolsRenderFarmViewerLibrary constinit property declarations *
// ********** End Class UQuickWidgetToolsRenderFarmViewerLibrary constinit property declarations ***
	static constexpr UE::CodeGen::FClassNativeFunction Funcs[] = {
		{ .NameUTF8 = UTF8TEXT("CloseViewer"), .Pointer = &UQuickWidgetToolsRenderFarmViewerLibrary::execCloseViewer },
		{ .NameUTF8 = UTF8TEXT("GetActiveViewer"), .Pointer = &UQuickWidgetToolsRenderFarmViewerLibrary::execGetActiveViewer },
		{ .NameUTF8 = UTF8TEXT("OpenViewer"), .Pointer = &UQuickWidgetToolsRenderFarmViewerLibrary::execOpenViewer },
		{ .NameUTF8 = UTF8TEXT("SetViewerTextProperty"), .Pointer = &UQuickWidgetToolsRenderFarmViewerLibrary::execSetViewerTextProperty },
	};
	static FTypeConstructFunc* DependentSingletons[];
	static constexpr FClassFunctionLinkInfo FuncInfo[] = {
		{ &Z_Construct_UFunction_UQuickWidgetToolsRenderFarmViewerLibrary_CloseViewer, "CloseViewer" }, // 07dcfd341f4966753b3d79607f9794c5c68412cf
		{ &Z_Construct_UFunction_UQuickWidgetToolsRenderFarmViewerLibrary_GetActiveViewer, "GetActiveViewer" }, // 1d436ea79513b709dd2510d2e59b6abceedf4c47
		{ &Z_Construct_UFunction_UQuickWidgetToolsRenderFarmViewerLibrary_OpenViewer, "OpenViewer" }, // 454bc38e236e123832374ee3c39a937344c2cbf6
		{ &Z_Construct_UFunction_UQuickWidgetToolsRenderFarmViewerLibrary_SetViewerTextProperty, "SetViewerTextProperty" }, // 398807ae82f3a6a94432e7d87debf2b37af766c6
	};
	static_assert(UE_ARRAY_COUNT(FuncInfo) < 2048);
	static constexpr FCppClassTypeInfoStatic StaticCppClassTypeInfo = {
		TCppClassTypeTraits<UQuickWidgetToolsRenderFarmViewerLibrary>::IsAbstract,
	};
	static const UECodeGen_Private::FClassParams ClassParams;
}; // struct UHT_STATICS
FTypeConstructFunc* UHT_STATICS::DependentSingletons[] = {
	(FTypeConstructFunc*)Z_Construct_UClass_UBlueprintFunctionLibrary,
	(FTypeConstructFunc*)Z_Construct_UPackage__Script_QuickWidgetTools,
};
static_assert(UE_ARRAY_COUNT(UHT_STATICS::DependentSingletons) < 16);
const UECodeGen_Private::FClassParams UHT_STATICS::ClassParams = {
	&Z_Construct_UClass_UQuickWidgetToolsRenderFarmViewerLibrary,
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
static void UQuickWidgetToolsRenderFarmViewerLibrary_StaticRegisterNativesUQuickWidgetToolsRenderFarmViewerLibrary()
{
	UClass* Class = UQuickWidgetToolsRenderFarmViewerLibrary::StaticClass();
	FNativeFunctionRegistrar::RegisterFunctions(Class, 		MakeConstArrayView(UHT_STATICS::Funcs));
}
FClassRegistrationInfo Z_Registration_Info_UClass_UQuickWidgetToolsRenderFarmViewerLibrary;
UClass* Z_Construct_UClass_UQuickWidgetToolsRenderFarmViewerLibrary(ETypeConstructPhase Phase)
{
	if (Phase == ETypeConstructPhase::Inner)
	{
		using TClass = UQuickWidgetToolsRenderFarmViewerLibrary;
		if (!Z_Registration_Info_UClass_UQuickWidgetToolsRenderFarmViewerLibrary.InnerSingleton)
		{
			GetPrivateStaticClassBody(
				TClass::StaticPackage(),
				TEXT("QuickWidgetToolsRenderFarmViewerLibrary"),
				Z_Registration_Info_UClass_UQuickWidgetToolsRenderFarmViewerLibrary.InnerSingleton,
				UQuickWidgetToolsRenderFarmViewerLibrary_StaticRegisterNativesUQuickWidgetToolsRenderFarmViewerLibrary,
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
		return Z_Registration_Info_UClass_UQuickWidgetToolsRenderFarmViewerLibrary.InnerSingleton;
	}
	if (!Z_Registration_Info_UClass_UQuickWidgetToolsRenderFarmViewerLibrary.OuterSingleton)
	{
		UECodeGen_Private::ConstructUClass(Z_Registration_Info_UClass_UQuickWidgetToolsRenderFarmViewerLibrary.OuterSingleton, UHT_STATICS::ClassParams);
	}
	return Z_Registration_Info_UClass_UQuickWidgetToolsRenderFarmViewerLibrary.OuterSingleton;
}
#undef UHT_STATICS
UQuickWidgetToolsRenderFarmViewerLibrary::UQuickWidgetToolsRenderFarmViewerLibrary(const FObjectInitializer& ObjectInitializer) : Super(ObjectInitializer) {}
DEFINE_VTABLE_PTR_HELPER_CTOR_NS(, UQuickWidgetToolsRenderFarmViewerLibrary);
UQuickWidgetToolsRenderFarmViewerLibrary::~UQuickWidgetToolsRenderFarmViewerLibrary() {}
// ********** End Class UQuickWidgetToolsRenderFarmViewerLibrary ***********************************

// ********** Begin Registration *******************************************************************
#ifdef UHT_STATICS
#error UHT_STATICS already defined
#endif
#define UHT_STATICS Z_CompiledInDeferFile_FID_DefectToolsDev_Plugins_QuickWidgetTools_Source_QuickWidgetTools_Public_QuickWidgetToolsRenderFarmViewerLibrary_h__Script_QuickWidgetTools_Statics
struct UHT_STATICS
{
	static constexpr FClassRegisterCompiledInInfo ClassInfo[] = {
		{ Z_Construct_UClass_UQuickWidgetToolsRenderFarmViewerLibrary, TEXT("UQuickWidgetToolsRenderFarmViewerLibrary"), &Z_Registration_Info_UClass_UQuickWidgetToolsRenderFarmViewerLibrary, CONSTRUCT_RELOAD_VERSION_INFO(FClassReloadVersionInfo, sizeof(UQuickWidgetToolsRenderFarmViewerLibrary), 2224313363U) },
	};
}; // UHT_STATICS 
static FRegisterCompiledInInfo Z_CompiledInDeferFile_FID_DefectToolsDev_Plugins_QuickWidgetTools_Source_QuickWidgetTools_Public_QuickWidgetToolsRenderFarmViewerLibrary_h__Script_QuickWidgetTools_5cf5259370b48c79ad068ea133b9954049380d69{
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
