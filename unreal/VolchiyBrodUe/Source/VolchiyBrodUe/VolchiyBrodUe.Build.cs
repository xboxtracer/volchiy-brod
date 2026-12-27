using UnrealBuildTool;

public class VolchiyBrodUe : ModuleRules
{
	public VolchiyBrodUe(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;

		// Корень модуля в путях включения: подпапки (Game/, World/, ...) были
		// бы иначе недоступны по имени, а только как "VolchiyBrodUe/...".
		PublicIncludePaths.Add(ModuleDirectory);

		PublicDependencyModuleNames.AddRange(new string[]
		{
			"Core",
			"CoreUObject",
			"Engine",
			"InputCore",
			"EnhancedInput",
			"UMG",
			"Slate",
			"SlateCore",
			"AIModule",
			"NavigationSystem",
			"GameplayTasks",
			"Json",
			"JsonUtilities",
			"ProceduralMeshComponent",
			"RHI"
		});

		PrivateDependencyModuleNames.AddRange(new string[] { });
	}
}
