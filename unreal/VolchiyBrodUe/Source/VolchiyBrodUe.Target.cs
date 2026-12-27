using UnrealBuildTool;
using System.Collections.Generic;

public class VolchiyBrodUeTarget : TargetRules
{
	public VolchiyBrodUeTarget(TargetInfo Target) : base(Target)
	{
		Type = TargetType.Game;
		DefaultBuildSettings = BuildSettingsVersion.Latest;
		IncludeOrderVersion = EngineIncludeOrderVersion.Latest;
		ExtraModuleNames.Add("VolchiyBrodUe");
	}
}
