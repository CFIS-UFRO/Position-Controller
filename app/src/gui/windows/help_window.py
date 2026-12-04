"""Application help window."""

from PySide6.QtWidgets import QDialog, QVBoxLayout, QWidget

from src.core.logging import logger
from src.gui.utils.windows import bring_to_front
from src.gui.widgets.close_button_widget import CloseButtonWidget
from src.gui.widgets.help_manuals import HelpManuals

# --------------------------------------------------------------------------------------------------
# Dialog
# --------------------------------------------------------------------------------------------------
class HelpWindow(QDialog):
    """Display the indexed application help manuals."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Help")
        self.resize(800, 500)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)
        self._help_manuals = HelpManuals(self)
        layout.addWidget(self._help_manuals, 1)
        layout.addWidget(CloseButtonWidget(self))

    def show_manual(self, manual_id: str | None = None) -> None:
        """Bring the help window to the front, switching to a manual first when one is given."""
        if manual_id is not None:
            self._help_manuals.open_manual(manual_id)
        logger.info(
            f"Opening help window with entry: {self._help_manuals.get_current_manual_log_entry()}"
        )
        bring_to_front(self)
