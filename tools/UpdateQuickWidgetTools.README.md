# Update Quick Widget Tools

Double-click `UpdateQuickWidgetTools.bat`, choose the target `.uproject`, and check **Hero source**. **Auto** selects the matching local package. You can also choose **UE 5.8** (DefectToolsDev) or **UE 5.9** (DefectToolsDev59). The window shows the selected source folder before you install.

Close the target project's editor first. **INSTALL** backs up the plugin, replaces it, and commits and pushes the update to the project's current upstream branch.

See the [updater guide](../src/portable_pipe_tools/unreal_plugin_updater/README.md) for version checks, backups, and command-line options.
