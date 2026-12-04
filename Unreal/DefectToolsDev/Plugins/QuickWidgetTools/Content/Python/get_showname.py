import unreal


def run():
    """Resolve the configured show and return its actual folder name/casing."""
    log_prefix = "[GetShowName]"

    # Share the initializer's settings location and matching rules. Importing
    # the module only defines helpers; it does not initialize any project.
    try:
        import initialize_show

        settings_text = initialize_show.read_text_file(initialize_show.get_settings_file_path())
        configured_show_name = initialize_show.get_section_value(
            settings_text, initialize_show.SETTINGS_SECTION, initialize_show.SHOW_NAME_SETTINGS_KEY
        )
    except Exception as exc:
        unreal.log_warning(f"{log_prefix} Could not read the configured show: {exc}")
        return ""

    match_keys = []
    if configured_show_name:
        target_key = initialize_show.show_match_key(configured_show_name)
        if not target_key:
            unreal.log_warning(f"{log_prefix} Invalid configured show name: {configured_show_name!r}")
            return ""
        match_keys = [target_key]
        # The initializer prefixes numeric new-show names with 'show'.
        sanitized_key = initialize_show.show_match_key(
            initialize_show.sanitize_show_name(configured_show_name)
        )
        if sanitized_key not in match_keys:
            match_keys.append(sanitized_key)

    asset_registry = unreal.AssetRegistryHelpers.get_asset_registry()

    # Gather only top-level folder paths directly under /Game.
    sub_paths = asset_registry.get_sub_paths("/Game", recurse=False)
    candidate_folders = sorted(
        str(path).rstrip("/")
        for path in sub_paths
        if str(path).rstrip("/").split("/")[-1].startswith("_")
    )

    unreal.log(f"{log_prefix} Found {len(candidate_folders)} underscore-prefixed top-level folder(s) under /Game.")

    valid_folders = []
    for folder_path in candidate_folders:
        showholder_asset_path = f"{folder_path}/_showholder"
        if unreal.EditorAssetLibrary.does_asset_exist(showholder_asset_path):
            valid_folders.append(folder_path)
        else:
            unreal.log(f"{log_prefix} Skipping {folder_path}: missing asset '{showholder_asset_path}'.")

    if configured_show_name:
        for match_key in match_keys:
            for folder_path in valid_folders:
                folder_name = folder_path.rsplit("/", 1)[-1]
                if initialize_show.show_match_key(folder_name) == match_key:
                    show_name = folder_name[1:]
                    unreal.log(f"{log_prefix} Configured show resolved: {folder_path} (show_name='{show_name}').")
                    return show_name
        unreal.log_warning(
            f"{log_prefix} No valid folder with _showholder found for configured show {configured_show_name!r}."
        )
        return ""

    # Projects without a saved show retain their legacy discovery behavior.
    if valid_folders:
        folder_path = valid_folders[0]
        show_name = folder_path.rsplit("/", 1)[-1][1:]
        unreal.log(f"{log_prefix} Valid show folder found: {folder_path} (show_name='{show_name}').")
        return show_name

    unreal.log_warning(f"{log_prefix} No valid show folder found under /Game.")
    return ""
