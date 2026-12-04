// Copyright Epic Games, Inc. All Rights Reserved.
/*===========================================================================
	Generated code exported from UnrealHeaderTool.
	DO NOT modify this manually! Edit the corresponding .h files instead!
===========================================================================*/

#include "UObject/GeneratedCppIncludes.h"
#include "QuickWidgetToolsNotificationLibrary.h"

PRAGMA_DISABLE_DEPRECATION_WARNINGS
static_assert(!UE_WITH_CONSTINIT_UOBJECT, "This generated code can only be compiled with !UE_WITH_CONSTINIT_UOBJECT");
void EmptyLinkFunctionForGeneratedCodeQuickWidgetToolsNotificationLibrary() {}

// ********** Begin Cross Module References ********************************************************
ENGINE_API UClass* Z_Construct_UClass_UBlueprintFunctionLibrary(ETypeConstructPhase);
// ********** End Cross Module References **********************************************************

// ********** Begin Same Module References *********************************************************
UPackage* Z_Construct_UPackage__Script_QuickWidgetTools(ETypeConstructPhase);
QUICKWIDGETTOOLS_API UClass* Z_Construct_UClass_UQuickWidgetToolsNotificationLibrary(ETypeConstructPhase);
QUICKWIDGETTOOLS_API UClass* Z_Construct_UClass_UQuickWidgetToolsNotificationLibrary(ETypeConstructPhase);
// ********** End Same Module References ***********************************************************
#define UHT_STRUCT_BASE(INIT) UE::CodeGen::ConstInit::TCompiledInObjectPtr<const FStructBaseChain>(UE::Private::AsStructBaseChain(INIT))

// ********** Begin Class UQuickWidgetToolsNotificationLibrary Function ShowInitializationResult ***
#ifdef UHT_STATICS
#error UHT_STATICS already defined
#endif
#define UHT_STATICS Z_Construct_UFunction_UQuickWidgetToolsNotificationLibrary_ShowInitializationResult_Statics
struct UHT_STATICS
{
	struct QuickWidgetToolsNotificationLibrary_eventShowInitializationResult_Parms
	{
		bool bSuccess;
		FString Message;
		FString Details;
		bool ReturnValue;
	};
#if WITH_METADATA
	static constexpr UECodeGen_Private::FMetaDataPairParam Type_MetaData[] = {
		{ "Category", "Quick Widget Tools|Initialization" },
#if !UE_BUILD_SHIPPING
		{ "Comment", "/** Show a completion notification and editor sound; return false outside an interactive editor. */" },
#endif
		{ "ModuleRelativePath", "Public/QuickWidgetToolsNotificationLibrary.h" },
#if !UE_BUILD_SHIPPING
		{ "ToolTip", "Show a completion notification and editor sound; return false outside an interactive editor." },
#endif
	};
	static constexpr UECodeGen_Private::FMetaDataPairParam NewProp_Message_MetaData[] = {
		{ "NativeConst", "" },
	};
	static constexpr UECodeGen_Private::FMetaDataPairParam NewProp_Details_MetaData[] = {
		{ "NativeConst", "" },
	};
#endif // WITH_METADATA

// ********** Begin Function ShowInitializationResult constinit property declarations **************
	static void NewProp_bSuccess_SetBit(void* Obj)
	{
		((QuickWidgetToolsNotificationLibrary_eventShowInitializationResult_Parms*)Obj)->bSuccess = 1;
	}
	static const UECodeGen_Private::FBoolPropertyParams NewProp_bSuccess;
	static const UECodeGen_Private::FStrPropertyParams NewProp_Message;
	static const UECodeGen_Private::FStrPropertyParams NewProp_Details;
	static void NewProp_ReturnValue_SetBit(void* Obj)
	{
		((QuickWidgetToolsNotificationLibrary_eventShowInitializationResult_Parms*)Obj)->ReturnValue = 1;
	}
	static const UECodeGen_Private::FBoolPropertyParams NewProp_ReturnValue;
	static const UECodeGen_Private::FPropertyParamsBase* const PropPointers[];
// ********** End Function ShowInitializationResult constinit property declarations ****************
	static const UECodeGen_Private::FFunctionParams FuncParams;
};

// ********** Begin Function ShowInitializationResult Property Definitions *************************
const UECodeGen_Private::FBoolPropertyParams UHT_STATICS::NewProp_bSuccess = { "bSuccess", nullptr, (EPropertyFlags)0x0010000000000080, UECodeGen_Private::EPropertyGenFlags::Bool | UECodeGen_Private::EPropertyGenFlags::NativeBool, nullptr, nullptr, 1, sizeof(bool), sizeof(QuickWidgetToolsNotificationLibrary_eventShowInitializationResult_Parms), &UHT_STATICS::NewProp_bSuccess_SetBit, METADATA_PARAMS(0, nullptr) };
const UECodeGen_Private::FStrPropertyParams UHT_STATICS::NewProp_Message = { "Message", nullptr, (EPropertyFlags)0x0010000000000080, UECodeGen_Private::EPropertyGenFlags::Str, nullptr, nullptr, 1, STRUCT_OFFSET(QuickWidgetToolsNotificationLibrary_eventShowInitializationResult_Parms, Message), METADATA_PARAMS(UE_ARRAY_COUNT(NewProp_Message_MetaData), NewProp_Message_MetaData) };
const UECodeGen_Private::FStrPropertyParams UHT_STATICS::NewProp_Details = { "Details", nullptr, (EPropertyFlags)0x0010000000000080, UECodeGen_Private::EPropertyGenFlags::Str, nullptr, nullptr, 1, STRUCT_OFFSET(QuickWidgetToolsNotificationLibrary_eventShowInitializationResult_Parms, Details), METADATA_PARAMS(UE_ARRAY_COUNT(NewProp_Details_MetaData), NewProp_Details_MetaData) };
const UECodeGen_Private::FBoolPropertyParams UHT_STATICS::NewProp_ReturnValue = { "ReturnValue", nullptr, (EPropertyFlags)0x0010000000000580, UECodeGen_Private::EPropertyGenFlags::Bool | UECodeGen_Private::EPropertyGenFlags::NativeBool, nullptr, nullptr, 1, sizeof(bool), sizeof(QuickWidgetToolsNotificationLibrary_eventShowInitializationResult_Parms), &UHT_STATICS::NewProp_ReturnValue_SetBit, METADATA_PARAMS(0, nullptr) };
const UECodeGen_Private::FPropertyParamsBase* const UHT_STATICS::PropPointers[] = {
	(const UECodeGen_Private::FPropertyParamsBase*)&UHT_STATICS::NewProp_bSuccess,
	(const UECodeGen_Private::FPropertyParamsBase*)&UHT_STATICS::NewProp_Message,
	(const UECodeGen_Private::FPropertyParamsBase*)&UHT_STATICS::NewProp_Details,
	(const UECodeGen_Private::FPropertyParamsBase*)&UHT_STATICS::NewProp_ReturnValue,
};
static_assert(UE_ARRAY_COUNT(UHT_STATICS::PropPointers) < 2048);
// ********** End Function ShowInitializationResult Property Definitions ***************************
const UECodeGen_Private::FFunctionParams UHT_STATICS::FuncParams = { { (FTypeConstructFunc*)Z_Construct_UClass_UQuickWidgetToolsNotificationLibrary, nullptr, "ShowInitializationResult", UHT_STATICS::PropPointers, UE_ARRAY_COUNT(UHT_STATICS::PropPointers), DataSizeOf<UHT_STATICS::QuickWidgetToolsNotificationLibrary_eventShowInitializationResult_Parms>(), RF_Public|RF_Transient|RF_MarkAsNative, (EFunctionFlags)0x04022401, 0, 0, METADATA_PARAMS(UE_ARRAY_COUNT(UHT_STATICS::Type_MetaData), UHT_STATICS::Type_MetaData)},  };
static_assert(sizeof(UHT_STATICS::QuickWidgetToolsNotificationLibrary_eventShowInitializationResult_Parms) < MAX_uint16);
UFunction* Z_Construct_UFunction_UQuickWidgetToolsNotificationLibrary_ShowInitializationResult(ETypeConstructPhase Phase)
{
	static UFunction* ReturnFunction = nullptr;
	if (!ReturnFunction)
	{
		UECodeGen_Private::ConstructUFunction(&ReturnFunction, UHT_STATICS::FuncParams);
	}
	return ReturnFunction;
}
#undef UHT_STATICS
DEFINE_FUNCTION(UQuickWidgetToolsNotificationLibrary::execShowInitializationResult)
{
	P_GET_UBOOL(Z_Param_bSuccess);
	P_GET_PROPERTY(FStrProperty,Z_Param_Message);
	P_GET_PROPERTY(FStrProperty,Z_Param_Details);
	P_FINISH;
	P_NATIVE_BEGIN;
	*(bool*)Z_Param__Result=UQuickWidgetToolsNotificationLibrary::ShowInitializationResult(Z_Param_bSuccess,Z_Param_Message,Z_Param_Details);
	P_NATIVE_END;
}
// ********** End Class UQuickWidgetToolsNotificationLibrary Function ShowInitializationResult *****

// ********** Begin Class UQuickWidgetToolsNotificationLibrary *************************************
#ifdef UHT_STATICS
#error UHT_STATICS already defined
#endif
#define UHT_STATICS Z_Construct_UClass_UQuickWidgetToolsNotificationLibrary_Statics
struct UHT_STATICS
{
#if WITH_METADATA
	static constexpr UECodeGen_Private::FMetaDataPairParam Type_MetaData[] = {
#if !UE_BUILD_SHIPPING
		{ "Comment", "/** Native editor feedback for project initialization. */" },
#endif
		{ "IncludePath", "QuickWidgetToolsNotificationLibrary.h" },
		{ "ModuleRelativePath", "Public/QuickWidgetToolsNotificationLibrary.h" },
#if !UE_BUILD_SHIPPING
		{ "ToolTip", "Native editor feedback for project initialization." },
#endif
	};
#endif // WITH_METADATA

// ********** Begin Class UQuickWidgetToolsNotificationLibrary constinit property declarations *****
// ********** End Class UQuickWidgetToolsNotificationLibrary constinit property declarations *******
	static constexpr UE::CodeGen::FClassNativeFunction Funcs[] = {
		{ .NameUTF8 = UTF8TEXT("ShowInitializationResult"), .Pointer = &UQuickWidgetToolsNotificationLibrary::execShowInitializationResult },
	};
	static FTypeConstructFunc* DependentSingletons[];
	static constexpr FClassFunctionLinkInfo FuncInfo[] = {
		{ &Z_Construct_UFunction_UQuickWidgetToolsNotificationLibrary_ShowInitializationResult, "ShowInitializationResult" }, // 227885ca6682ccefa2f51a3469794ca45c8d2284
	};
	static_assert(UE_ARRAY_COUNT(FuncInfo) < 2048);
	static constexpr FCppClassTypeInfoStatic StaticCppClassTypeInfo = {
		TCppClassTypeTraits<UQuickWidgetToolsNotificationLibrary>::IsAbstract,
	};
	static const UECodeGen_Private::FClassParams ClassParams;
}; // struct UHT_STATICS
FTypeConstructFunc* UHT_STATICS::DependentSingletons[] = {
	(FTypeConstructFunc*)Z_Construct_UClass_UBlueprintFunctionLibrary,
	(FTypeConstructFunc*)Z_Construct_UPackage__Script_QuickWidgetTools,
};
static_assert(UE_ARRAY_COUNT(UHT_STATICS::DependentSingletons) < 16);
const UECodeGen_Private::FClassParams UHT_STATICS::ClassParams = {
	&Z_Construct_UClass_UQuickWidgetToolsNotificationLibrary,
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
static void UQuickWidgetToolsNotificationLibrary_StaticRegisterNativesUQuickWidgetToolsNotificationLibrary()
{
	UClass* Class = UQuickWidgetToolsNotificationLibrary::StaticClass();
	FNativeFunctionRegistrar::RegisterFunctions(Class, 		MakeConstArrayView(UHT_STATICS::Funcs));
}
FClassRegistrationInfo Z_Registration_Info_UClass_UQuickWidgetToolsNotificationLibrary;
UClass* Z_Construct_UClass_UQuickWidgetToolsNotificationLibrary(ETypeConstructPhase Phase)
{
	if (Phase == ETypeConstructPhase::Inner)
	{
		using TClass = UQuickWidgetToolsNotificationLibrary;
		if (!Z_Registration_Info_UClass_UQuickWidgetToolsNotificationLibrary.InnerSingleton)
		{
			GetPrivateStaticClassBody(
				TClass::StaticPackage(),
				TEXT("QuickWidgetToolsNotificationLibrary"),
				Z_Registration_Info_UClass_UQuickWidgetToolsNotificationLibrary.InnerSingleton,
				UQuickWidgetToolsNotificationLibrary_StaticRegisterNativesUQuickWidgetToolsNotificationLibrary,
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
		return Z_Registration_Info_UClass_UQuickWidgetToolsNotificationLibrary.InnerSingleton;
	}
	if (!Z_Registration_Info_UClass_UQuickWidgetToolsNotificationLibrary.OuterSingleton)
	{
		UECodeGen_Private::ConstructUClass(Z_Registration_Info_UClass_UQuickWidgetToolsNotificationLibrary.OuterSingleton, UHT_STATICS::ClassParams);
	}
	return Z_Registration_Info_UClass_UQuickWidgetToolsNotificationLibrary.OuterSingleton;
}
#undef UHT_STATICS
UQuickWidgetToolsNotificationLibrary::UQuickWidgetToolsNotificationLibrary(const FObjectInitializer& ObjectInitializer) : Super(ObjectInitializer) {}
DEFINE_VTABLE_PTR_HELPER_CTOR_NS(, UQuickWidgetToolsNotificationLibrary);
UQuickWidgetToolsNotificationLibrary::~UQuickWidgetToolsNotificationLibrary() {}
// ********** End Class UQuickWidgetToolsNotificationLibrary ***************************************

// ********** Begin Registration *******************************************************************
#ifdef UHT_STATICS
#error UHT_STATICS already defined
#endif
#define UHT_STATICS Z_CompiledInDeferFile_FID_DefectToolsDev_Plugins_QuickWidgetTools_Source_QuickWidgetTools_Public_QuickWidgetToolsNotificationLibrary_h__Script_QuickWidgetTools_Statics
struct UHT_STATICS
{
	static constexpr FClassRegisterCompiledInInfo ClassInfo[] = {
		{ Z_Construct_UClass_UQuickWidgetToolsNotificationLibrary, TEXT("UQuickWidgetToolsNotificationLibrary"), &Z_Registration_Info_UClass_UQuickWidgetToolsNotificationLibrary, CONSTRUCT_RELOAD_VERSION_INFO(FClassReloadVersionInfo, sizeof(UQuickWidgetToolsNotificationLibrary), 2528122245U) },
	};
}; // UHT_STATICS 
static FRegisterCompiledInInfo Z_CompiledInDeferFile_FID_DefectToolsDev_Plugins_QuickWidgetTools_Source_QuickWidgetTools_Public_QuickWidgetToolsNotificationLibrary_h__Script_QuickWidgetTools_93fbf03b8d9999d723c64831e662c87111293a3e{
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
