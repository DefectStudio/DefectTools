"""Launch the selected camera/character USD exporter from Misc Tools."""


def show():
    """Load USD support only when the launch button is clicked."""
    import ue_to_houdini_usd
    ue_to_houdini_usd.show()


def initialize(widget):
    """Bind the saved widget button once without retaining its instance."""
    if widget is None:
        raise RuntimeError("The Misc Tools widget instance was not found.")
    button = widget.get_editor_property("USDExportButton")
    if button is None:
        raise RuntimeError("Misc Tools is missing its USD export button.")
    button.on_clicked.add_callable_unique(show)
