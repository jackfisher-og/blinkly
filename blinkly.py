import sys
import random
from pathlib import Path
from PyQt6.QtWidgets import (
    QApplication, QWidget, QSystemTrayIcon, QMenu
)
from PyQt6.QtCore import (
    Qt, QTimer, QPropertyAnimation, QEasingCurve, QPoint, QRectF,
    QSequentialAnimationGroup, pyqtProperty
)
from PyQt6.QtGui import (
    QPainter, QColor, QBrush, QPen, QFont, QPixmap, QIcon, QAction
)


class BreakPill(QWidget):
    def __init__(self):
        super().__init__()
        # 1. Make window frameless, always on top, and background transparent
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint |
            Qt.WindowType.WindowStaysOnTopHint |
            Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setMouseTracking(True)  # Track hover state for the button

        # Extra transparent padding around the pill so the outer glow isn't clipped
        self.glow_pad = 16
        self.pill_width = 390
        self.pill_height = 64
        self.resize(
            self.pill_width + self.glow_pad * 2,
            self.pill_height + self.glow_pad * 2
        )

        # Animation & interaction state variables
        self._eye_openness = 1.0     # 1.0 (fully open) -> 0.08 (closed eyelid)
        self._text_opacity = 0.0     # 0.0 (hidden) -> 1.0 (visible)
        self._glow_intensity = 0.25  # Pulses smoothly between 0.25 and 1.0
        self._button_hovered = False
        self.countdown_seconds = 10

        self.messages = [
            "Take a break and stretch",
            "Rest your eyes a moment",
            "Drink a glass of water"
        ]
        self.message = random.choice(self.messages)

        # Define clickable "Carry on" button bounds inside the padded widget
        btn_w, btn_h = 92, 34
        btn_x = self.glow_pad + self.pill_width - btn_w - 16
        btn_y = self.glow_pad + (self.pill_height - btn_h) / 2.0
        self.button_rect = QRectF(btn_x, btn_y, btn_w, btn_h)

        # Calculate top-center screen coordinates (offset by glow_pad)
        screen = QApplication.primaryScreen().geometry()
        self.center_x = (screen.width() - self.width()) // 2
        self.hidden_y = -self.height() - 20
        self.visible_y = 24 - self.glow_pad
        self.move(self.center_x, self.hidden_y)

        # Setup animations
        self.slide_anim = QPropertyAnimation(self, b"pos")
        self.text_anim = QPropertyAnimation(self, b"textOpacity")
        self.blink_group = self._build_blink_animation()
        self.glow_group = self._build_glow_animation()

        # Reusable timers so we can cleanly cancel pending steps
        self.blink_timer = QTimer(self)
        self.blink_timer.setSingleShot(True)
        self.blink_timer.timeout.connect(self._animate_blink)

        self.text_timer = QTimer(self)
        self.text_timer.setSingleShot(True)
        self.text_timer.timeout.connect(self._animate_text)

        self.countdown_timer = QTimer(self)
        self.countdown_timer.setInterval(1000)
        self.countdown_timer.timeout.connect(self._tick_countdown)

    def _build_blink_animation(self):
        """Creates a natural double-blink sequence (close -> open -> pause -> close -> open)."""
        group = QSequentialAnimationGroup(self)

        close_1 = QPropertyAnimation(self, b"eyeOpenness")
        close_1.setDuration(110)
        close_1.setStartValue(1.0)
        close_1.setEndValue(0.08)
        close_1.setEasingCurve(QEasingCurve.Type.InQuad)
        group.addAnimation(close_1)

        open_1 = QPropertyAnimation(self, b"eyeOpenness")
        open_1.setDuration(130)
        open_1.setStartValue(0.08)
        open_1.setEndValue(1.0)
        open_1.setEasingCurve(QEasingCurve.Type.OutQuad)
        group.addAnimation(open_1)

        group.addPause(160)

        close_2 = QPropertyAnimation(self, b"eyeOpenness")
        close_2.setDuration(110)
        close_2.setStartValue(1.0)
        close_2.setEndValue(0.08)
        close_2.setEasingCurve(QEasingCurve.Type.InQuad)
        group.addAnimation(close_2)

        open_2 = QPropertyAnimation(self, b"eyeOpenness")
        open_2.setDuration(130)
        open_2.setStartValue(0.08)
        open_2.setEndValue(1.0)
        open_2.setEasingCurve(QEasingCurve.Type.OutQuad)
        group.addAnimation(open_2)

        return group

    def _build_glow_animation(self):
        """Creates a continuous breathing glow loop."""
        group = QSequentialAnimationGroup(self)
        group.setLoopCount(-1)  # Repeat indefinitely until dismissed

        brighten = QPropertyAnimation(self, b"glowIntensity")
        brighten.setDuration(1100)
        brighten.setStartValue(0.25)
        brighten.setEndValue(1.0)
        brighten.setEasingCurve(QEasingCurve.Type.InOutSine)
        group.addAnimation(brighten)

        dim = QPropertyAnimation(self, b"glowIntensity")
        dim.setDuration(1100)
        dim.setStartValue(1.0)
        dim.setEndValue(0.25)
        dim.setEasingCurve(QEasingCurve.Type.InOutSine)
        group.addAnimation(dim)

        return group

    # Custom properties so PyQt can smoothly animate our drawings
    @pyqtProperty(float)
    def eyeOpenness(self):
        return self._eye_openness

    @eyeOpenness.setter
    def eyeOpenness(self, val):
        self._eye_openness = val
        self.update()

    @pyqtProperty(float)
    def textOpacity(self):
        return self._text_opacity

    @textOpacity.setter
    def textOpacity(self, val):
        self._text_opacity = val
        self.update()

    @pyqtProperty(float)
    def glowIntensity(self):
        return self._glow_intensity

    @glowIntensity.setter
    def glowIntensity(self, val):
        self._glow_intensity = val
        self.update()

    def _stop_all(self):
        """Stops all running animations and pending stage timers."""
        self.slide_anim.stop()
        self.blink_group.stop()
        self.text_anim.stop()
        self.glow_group.stop()
        self.blink_timer.stop()
        self.text_timer.stop()
        self.countdown_timer.stop()

    def trigger_reminder(self):
        """Resets states, picks a random message, logs to terminal, and starts the sequence."""
        print("Ping! Break reminder sent.", flush=True)

        self._stop_all()
        self.message = random.choice(self.messages)
        self._eye_openness = 1.0
        self._text_opacity = 0.0
        self._glow_intensity = 0.25
        self._button_hovered = False
        self.countdown_seconds = 10
        self.setCursor(Qt.CursorShape.ArrowCursor)
        self.move(self.center_x, self.hidden_y)
        self.update()
        self.show()

        # Start pulsing outer glow immediately
        self.glow_group.start()

        # Step 1: Drop down from top of screen
        self.slide_anim.setDuration(550)
        self.slide_anim.setStartValue(QPoint(self.center_x, self.hidden_y))
        self.slide_anim.setEndValue(QPoint(self.center_x, self.visible_y))
        self.slide_anim.setEasingCurve(QEasingCurve.Type.OutBack)
        self.slide_anim.start()

        # Step 2: Blink the eyes once the pill lands
        self.blink_timer.start(500)

    def _animate_blink(self):
        self.blink_group.start()

        # Step 3: Fade in the message and countdown button after blinking finishes
        self.text_timer.start(750)

    def _animate_text(self):
        self.text_anim.setDuration(400)
        self.text_anim.setStartValue(0.0)
        self.text_anim.setEndValue(1.0)
        self.text_anim.start()

        # Start the 10-second button unlock countdown
        self.countdown_timer.start()

    def _tick_countdown(self):
        if self.countdown_seconds > 0:
            self.countdown_seconds -= 1
            if self.countdown_seconds == 0:
                self.countdown_timer.stop()
                # Check if cursor is already hovering over the newly unlocked button
                cursor_pos = self.mapFromGlobal(self.cursor().pos())
                if self.button_rect.contains(cursor_pos.toPointF()):
                    self._button_hovered = True
                    self.setCursor(Qt.CursorShape.PointingHandCursor)
            self.update()

    def slide_out(self):
        self._stop_all()
        self._button_hovered = False
        self.setCursor(Qt.CursorShape.ArrowCursor)
        self.slide_anim.setDuration(450)
        self.slide_anim.setStartValue(self.pos())
        self.slide_anim.setEndValue(QPoint(self.center_x, self.hidden_y))
        self.slide_anim.setEasingCurve(QEasingCurve.Type.InBack)
        self.slide_anim.start()

    def mouseMoveEvent(self, event):
        # Only allow hover highlight once the countdown has finished
        if self._text_opacity > 0.5 and self.countdown_seconds == 0:
            hovered = self.button_rect.contains(event.position())
            if hovered != self._button_hovered:
                self._button_hovered = hovered
                self.setCursor(
                    Qt.CursorShape.PointingHandCursor
                    if hovered else Qt.CursorShape.ArrowCursor
                )
                self.update()

    def mousePressEvent(self, event):
        # Only dismiss when the countdown is at 0 and "Carry on" is clicked
        if (
            event.button() == Qt.MouseButton.LeftButton
            and self._text_opacity > 0.5
            and self.countdown_seconds == 0
            and self.button_rect.contains(event.position())
        ):
            self.slide_out()

    def paintEvent(self, event):
        """Draws the pulsing glow, rounded pill, blinking eyes, label, and 'Carry on' button."""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        pill_rect = QRectF(
            self.glow_pad,
            self.glow_pad,
            self.pill_width,
            self.pill_height
        )
        pill_radius = self.pill_height / 2.0

        # 1. Soft Pulsing Outer Glow (layered translucent halos matching #6EB4FF)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        glow_layers = 6
        for i in range(glow_layers, 0, -1):
            spread = i * 2.2
            falloff = (1.0 - (i / (glow_layers + 1))) ** 2
            alpha = int(115 * self._glow_intensity * falloff)
            if alpha > 0:
                glow_rect = pill_rect.adjusted(-spread, -spread, spread, spread)
                painter.setPen(QPen(QColor(110, 180, 255, alpha), 3.0))
                painter.drawRoundedRect(
                    glow_rect,
                    pill_radius + spread,
                    pill_radius + spread
                )

        # 2. Dark rounded background container with pulsing accent border
        border_alpha = int(75 + 135 * self._glow_intensity)
        painter.setBrush(QBrush(QColor(22, 24, 29, 245)))
        painter.setPen(QPen(QColor(135, 195, 255, border_alpha), 1.75))
        painter.drawRoundedRect(pill_rect, pill_radius, pill_radius)

        # 3. Two Rounded Rectangular Blinking Eyes (fade out as text fades in)
        eye_alpha = int(255 * (1.0 - self._text_opacity))
        if eye_alpha > 5:
            eye_w = 18.0
            max_eye_h = 26.0
            min_eye_h = 3.0
            current_h = min_eye_h + (max_eye_h - min_eye_h) * self._eye_openness
            eye_gap = 24.0

            center_x = pill_rect.center().x()
            center_y = pill_rect.center().y()
            eye_y = center_y - (current_h / 2.0)

            left_eye_x = center_x - (eye_gap / 2.0) - eye_w
            right_eye_x = center_x + (eye_gap / 2.0)

            radius = min(8.0, current_h / 2.0)

            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(QColor(135, 195, 255, eye_alpha)))
            painter.drawRoundedRect(QRectF(left_eye_x, eye_y, eye_w, current_h), radius, radius)
            painter.drawRoundedRect(QRectF(right_eye_x, eye_y, eye_w, current_h), radius, radius)

        # 4. Label text & "Carry on" button (fades in after blinking finishes)
        if self._text_opacity > 0.02:
            alpha = int(255 * self._text_opacity)

            # Reminder text aligned on the left side of the pill
            text_rect = QRectF(
                pill_rect.left() + 24,
                pill_rect.top(),
                self.button_rect.left() - (pill_rect.left() + 32),
                pill_rect.height()
            )
            painter.setPen(QColor(245, 247, 250, alpha))
            font = QFont("Segoe UI", 11, QFont.Weight.DemiBold)
            painter.setFont(font)
            painter.drawText(
                text_rect,
                Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                self.message
            )

            # "Carry on" button pill on the right (disabled during 10s countdown)
            if self.countdown_seconds > 0:
                btn_bg = QColor(255, 255, 255, int(24 * self._text_opacity))
                btn_text_color = QColor(165, 175, 190, alpha)
                btn_label = f"Wait {self.countdown_seconds}s"
            else:
                btn_bg = QColor(135, 195, 255, alpha) if self._button_hovered else QColor(110, 180, 255, alpha)
                btn_text_color = QColor(18, 22, 28, alpha)
                btn_label = "Carry on"

            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(btn_bg))
            painter.drawRoundedRect(self.button_rect, 17, 17)

            painter.setPen(btn_text_color)
            btn_font = QFont("Segoe UI", 10, QFont.Weight.Bold)
            painter.setFont(btn_font)
            painter.drawText(self.button_rect, Qt.AlignmentFlag.AlignCenter, btn_label)


def load_tray_icon():
    """Loads icon.ico from the script directory, with a drawn circle fallback."""
    base_dir = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    icon_path = base_dir / "icon.ico"

    if icon_path.exists():
        icon = QIcon(str(icon_path))
        if not icon.isNull():
            return icon

    # Fallback icon in memory if icon.ico isn't found
    pixmap = QPixmap(32, 32)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setBrush(QBrush(QColor(110, 180, 255)))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawEllipse(4, 4, 24, 24)
    painter.end()
    return QIcon(pixmap)


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Blinkly")
    app.setApplicationDisplayName("Blinkly")
    app.setQuitOnLastWindowClosed(False)  # Keep running in system tray

    tray_icon = load_tray_icon()
    app.setWindowIcon(tray_icon)

    pill = BreakPill()

    # Main interval timer (Default: 20 minutes)
    current_interval_ms = 20 * 60 * 1000
    break_timer = QTimer()
    break_timer.timeout.connect(pill.trigger_reminder)
    break_timer.start(current_interval_ms)

    # Setup System Tray menu for user customization
    tray = QSystemTrayIcon(tray_icon, app)
    menu = QMenu()

    # Enable / Disable toggle switch at the top of the menu
    enable_action = QAction("Enabled", menu)
    enable_action.setCheckable(True)
    enable_action.setChecked(True)

    def toggle_enabled(checked):
        enable_action.setText("Enabled" if checked else "Disabled")
        if checked:
            break_timer.start(current_interval_ms)
            tray.setToolTip("Blinkly")
        else:
            break_timer.stop()
            tray.setToolTip("Blinkly")
            if pill.isVisible() and pill.y() > pill.hidden_y:
                pill.slide_out()

    enable_action.toggled.connect(toggle_enabled)
    menu.addAction(enable_action)
    menu.addSeparator()


    def set_interval(mins):
        nonlocal current_interval_ms
        current_interval_ms = mins * 60 * 1000
        if enable_action.isChecked():
            break_timer.start(current_interval_ms)

    interval_menu = menu.addMenu("Set Interval")
    for mins in [5, 15, 20, 30, 45, 60]:
        action = QAction(f"Every {mins} minutes", interval_menu)
        action.triggered.connect(lambda checked, m=mins: set_interval(m))
        interval_menu.addAction(action)

    menu.addSeparator()
    quit_action = QAction("Quit", menu)
    quit_action.triggered.connect(app.quit)
    menu.addAction(quit_action)

    tray.setContextMenu(menu)
    tray.setToolTip("Blinkly")
    tray.show()

    # Trigger once 2 seconds after launch so you can immediately see it in action
    QTimer.singleShot(2000, pill.trigger_reminder)

    sys.exit(app.exec())


if __name__ == "__main__":
    main()