import math
import sys
from PySide6 import QtWidgets
from PySide6.QtCore import QEvent, QObject, Qt, QRectF, QTimer, Signal,Slot
from PySide6.QtGui import (
    QColor,
    QFont,
    QPainter,
    QPen,
    QBrush,
    QConicalGradient,
    QPolygonF,
    QPixmap,
    QRegion,
)
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QProgressBar,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

GEARS = ["R","N","1","2","3","4","5","6"]
FINAL_DRIVE = 3.73
GEAR_RATIOS = [3.446,0.00000001,3.794,2.324,1.624,1.271,1.0,0.794]

DEBUG = False

OUTER_BEZEL_COLOR = QColor("#8809D1")
INNER_BEZEL_COLOR = QColor("#14181C")



class TelemetryData(QObject):
    """Class to hold telemetry data for the car dashboard.
    cxurrently holds static values but will be updated via canbus"""

    requires_repaint = Signal(str)

    def __init__(self):
        super().__init__()
        self.speed = 0.0  # Vehicle speed in MPH
        self.rpm = 0.0  # Engine RPM
        self.gear = 1  # Current gear index in GEARS
        self.drive_mode = "NORMAL"  # Drive mode: NORMAL, SPORT
        self.coolant_temp = 86.0  # Coolant temperature in °C
        self.oil_temp = 90.0  # Oil temperature in °C
        self.oil_pressure = 16.0  # Oil pressure in PSI
        self.afr = 14.7  # Air/Fuel Ratio
        self.headlights_on = True
        self.rearlights_on = True
        self.breaklights_on = False
        self.left_indicator_on = False
        self.right_indicator_on = False
        self.brake_pressed = False
        self.reverse_gear_engaged = False
        self.throttle_position =  0.0
        self.clutch_engaged = False
        self.steering_angle = 0.0
        self.traction_control_on = True
        self.handbrake_engaged = True
        self.lateral_g = 0.0
        self.longitudinal_g = 0.0
        

    def toggle_headlights(self):
        self.headlights_on = not self.headlights_on
        self.requires_repaint.emit("headlights")

    def toggle_brake_lights(self):
        self.breaklights_on = not self.breaklights_on
        self.requires_repaint.emit("brake_lights")

    def toggle_left_indicator(self):
        self.left_indicator_on = not self.left_indicator_on
        self.requires_repaint.emit("left_indicator")

    def toggle_right_indicator(self):
        self.right_indicator_on = not self.right_indicator_on
        self.requires_repaint.emit("right_indicator")

    def set_brake_pressed(self, pressed):
        self.brake_pressed = pressed
        self.requires_repaint.emit("brake_pressed")

    def set_reverse_gear_engaged(self, engaged):
        self.reverse_gear_engaged = engaged
        self.requires_repaint.emit("reverse_gear_engaged")

telemetry_data = TelemetryData()

class CircularGauge(QWidget):
    """Custom round gauge widget for Speedometer and RPM."""

    def __init__( self, title="SPEED", unit="MPH", min_val=0, max_val=160, major_ticks=8, accent_color=QColor("#00E5FF"), danger_zone_start=None, danger_zone_end=None, minimum_size=280, parent=None):
        super().__init__(parent)
        self.title = title
        self.unit = unit
        self.min_val = min_val
        self.max_val = max_val
        self.major_ticks = major_ticks
        self.accent_color = accent_color
        self.danger_zone_start = danger_zone_start
        self.danger_zone_end = danger_zone_end
        self._value = min_val
        self.setMinimumSize(minimum_size, minimum_size)

    def set_value(self, val):
        self._value = max(self.min_val, min(self.max_val, val))
        self.update()

    def get_value(self):
        return self._value

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        # Calculate square drawing area
        side = min(self.width(), self.height())
        painter.translate(self.width() / 2, self.height() / 2)
        scale = side / 300.0
        painter.scale(scale, scale)

        # 1. Outer Bezel
        painter.setPen(QPen(OUTER_BEZEL_COLOR, 4))
        painter.setBrush(QBrush(INNER_BEZEL_COLOR))
        painter.drawEllipse(-140, -140, 280, 280)

        # 2. Track Arc (240 degrees span: from 210 deg to -30 deg in Qt angles)
        # Qt angles: 0 is 3 o'clock, positive is counter-clockwise.
        # Start at 225 deg (bottom-left), span -270 deg (clockwise to bottom-right)
        start_angle = 225 * 16
        span_angle = -270 * 16
        arc_rect = QRectF(-120, -120, 240, 240)

        # Background track
        painter.setPen(QPen(QColor("#252B31"), 12, Qt.SolidLine, Qt.RoundCap))
        painter.drawArc(arc_rect, start_angle, span_angle)

        # Active value arc
        val_ratio = (self._value - self.min_val) / (self.max_val - self.min_val)
        active_span = int(span_angle * val_ratio)

        active_color = self.accent_color
        if (
            self.danger_zone_start is not None
            and self._value >= self.danger_zone_start
        ) or (
            self.danger_zone_end is not None
            and self._value <= self.danger_zone_end
        ):
            active_color = QColor("#FF3B30")

        painter.setPen(QPen(active_color, 12, Qt.SolidLine, Qt.RoundCap))
        painter.drawArc(arc_rect, start_angle, active_span)

        # 3. Ticks and Numbers
        painter.setFont(QFont("Segoe UI", 10, QFont.Bold))
        total_steps = self.major_ticks * 2  # Include minor ticks
        for i in range(total_steps + 1):
            ratio = i / total_steps
            # Angle in standard math degrees (225 down to -45)
            angle_deg = 225 - (ratio * 270)
            angle_rad = math.radians(angle_deg)

            is_major = i % 2 == 0
            inner_r = 95 if is_major else 102
            outer_r = 110

            x1 = inner_r * math.cos(angle_rad)
            y1 = -inner_r * math.sin(angle_rad)
            x2 = outer_r * math.cos(angle_rad)
            y2 = -outer_r * math.sin(angle_rad)

            tick_val = self.min_val + ratio * (self.max_val - self.min_val)
            if (
                self.danger_zone_start is not None
                and tick_val >= self.danger_zone_start
            ) or (
                self.danger_zone_end is not None
                and tick_val <= self.danger_zone_end
            ):
                painter.setPen(QPen(QColor("#FF3B30"), 2 if is_major else 1))
            else:
                painter.setPen(QPen(QColor("#A0AAB2"), 2 if is_major else 1))

            painter.drawLine(int(x1), int(y1), int(x2), int(y2))

            # Draw labels on major ticks
            if is_major:
                text_r = 76
                tx = text_r * math.cos(angle_rad)
                ty = -text_r * math.sin(angle_rad)
                text_rect = QRectF(tx - 20, ty - 12, 40, 24)
                painter.setPen(QColor("#E0E6ED"))
                label_text = f"{int(tick_val)}" if self.max_val > 20 else f"{tick_val:.0f}"
                painter.drawText(text_rect, Qt.AlignCenter, label_text)

        # 4. Digital Readout in Center
        painter.setPen(QColor("#FFFFFF"))
        painter.setFont(QFont("Segoe UI", 32, QFont.Bold))
        val_str = f"{int(self._value)}" if self.max_val > 20 else f"{self._value:.1f}"
        painter.drawText(QRectF(-70, -25, 140, 45), Qt.AlignCenter, val_str)

        # Unit & Title
        painter.setPen(QColor("#8E9BAE"))
        painter.setFont(QFont("Segoe UI", 10, QFont.Bold))
        painter.drawText(QRectF(-60, 20, 120, 20), Qt.AlignCenter, self.unit)

        painter.setPen(active_color)
        painter.setFont(QFont("Segoe UI", 9, QFont.Bold))
        painter.drawText(QRectF(-60, 75, 120, 20), Qt.AlignCenter, self.title)


class KeyPressFilter(QObject):

    def setCallback(self, callbackMethod):
        self.cb = callbackMethod

    def eventFilter(self, widget, event):
        if event.type() == QEvent.KeyPress:
            #ext = event.text()
            #if event.modifiers():
            #    text = event.keyCombination().key().name.decode(encoding="utf-8")
            #print(text)
            self.cb(event.text(),event.modifiers())
        return False

class CarDashboard(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Z Cluster")
        self.resize(1024, 600)  # Standard 7-10 inch automotive screen aspect ratio

        self.telemetry = telemetry_data

        # State variables for demo simulation
        self.demo_active = True
        self.sim_time = 0.0

        self.inl = QPixmap('indicator_left.png')
        self.inr = QPixmap('indicator_right.png')
        self.inn = QPixmap('indicator_none.png')
        self.bg = QPixmap('1024x600_bg.png')
        self.headlightsbg = QPixmap('headlights_bg.png')
        self.brakelightsbg = QPixmap('brakelights_bg.png')
        self.indicatorsbg = QPixmap('indicate_car_bg.png')

        
        self.telemetry.requires_repaint.connect(self.force_repaint)
    
        self.init_ui()
        self.apply_styles()

        # Simulation timer (60 FPS smooth updates)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_telemetry)
        self.timer.start(16)

        kpf = KeyPressFilter(parent=self)
        kpf.setCallback(self.on_key_press)
        self.eventFilter = kpf
        self.installEventFilter(self.eventFilter)


    def force_repaint(self,sourceString):
        print(f"Repaint requested due to: {sourceString}")
        self.repaint()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.drawTiledPixmap(self.rect(), self.bg)
        if self.telemetry.headlights_on:
            painter.drawTiledPixmap(self.rect(), self.headlightsbg)
        if self.telemetry.brake_pressed:
            painter.drawTiledPixmap(self.rect(), self.brakelightsbg)
        if self.telemetry.left_indicator_on:
            painter.drawTiledPixmap(self.rect(), self.indicatorsbg)
        if self.telemetry.right_indicator_on:
            painter.drawTiledPixmap(self.rect(), self.indicatorsbg)
        super(QMainWindow, self).paintEvent(event)

    def on_key_press(self, key, modifiers):

        if DEBUG:
            print(f"Mod:{modifiers}")
        
        if modifiers == Qt.KeyboardModifier.KeypadModifier:
            if key == "8":
                self.telemetry.rpm = min(9.0, self.telemetry.rpm + 0.2)
            if key == "2":
                self.telemetry.rpm = max(0.8, self.telemetry.rpm - 0.2)
            if key == "1":
                self.telemetry.toggle_brake_lights()
                self.telemetry.set_brake_pressed(not self.telemetry.brake_pressed)
            if key == "6":
                self.telemetry.gear = min(7, self.telemetry.gear + 1)
            if key == "4":
                self.telemetry.gear = max(0, self.telemetry.gear - 1)
            if key == "7":
                self.telemetry.toggle_left_indicator()
            if key == "9":
                self.telemetry.toggle_right_indicator()

            if not self.demo_active:
                self.telemetry.speed = (
                    0
                    if self.telemetry.gear == 1
                    else (
                        self.telemetry.rpm
                        / (GEAR_RATIOS[self.telemetry.gear] * FINAL_DRIVE)
                    )
                    * 81.6
                )

                
        #if key == "a":
        #    print("a was pressed")
        #if key == "A":
        #    print("A was pressed")

    def init_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(20, 15, 20, 15)
        main_layout.setSpacing(15)

        # --- TOP STATUS BAR ---
        top_bar = QHBoxLayout()
        self.lbl_time = QLabel("14:40")
        self.lbl_temp = QLabel("4°C  |  WET")
        self.lbl_gear = QLabel(GEARS[self.telemetry.gear])
        self.lbl_gear.setObjectName("GearIndicator")
        self.lbl_mode = QLabel(f"MODE: {self.telemetry.drive_mode}")
        self.lbl_mode.setObjectName("ModeIndicator")
        self.lbl_mode.setMinimumWidth(150)
        self.lbl_mode.setAlignment(Qt.AlignmentFlag.AlignRight)

        top_bar.addWidget(self.lbl_time)
        top_bar.addStretch()
        top_bar.addWidget(self.lbl_mode)
        top_bar.addSpacing(20)
        top_bar.addWidget(self.lbl_gear)
        top_bar.addStretch()
        top_bar.addWidget(self.lbl_temp)
        main_layout.addLayout(top_bar)

        # --- CENTER GAUGES & INFO ---
        self.dashboard_stack = QStackedWidget()
        driving_page = QWidget()
        gauges_layout = QHBoxLayout(driving_page)
        gauges_layout.setSpacing(20)

        # Left Gauge: Speedometer
        self.speed_gauge = CircularGauge(
            title="VEHICLE SPEED",
            unit="MPH",
            min_val=0,
            max_val=160,
            major_ticks=8,
            accent_color=QColor("#AC00F0"),
        )

        # Center Info Panel
        center_panel = QVBoxLayout()
        center_panel.setAlignment(Qt.AlignCenter)
        self.lbl_nav = QLabel("▲ 350 yds\nA1(M) Northbound")
        self.lbl_nav.setAlignment(Qt.AlignCenter)
        self.lbl_nav.setObjectName("NavBox")

        self.lbl_media = QLabel("♫  Playing: Midnight City")
        self.lbl_media.setAlignment(Qt.AlignCenter)
        self.lbl_media.setObjectName("MediaBox")

        center_panel.addStretch()
        center_panel.addWidget(self.lbl_nav)
        center_panel.addSpacing(15)
        center_panel.addWidget(self.lbl_media)
        center_panel.addStretch()

        # Right Gauge: Tachometer (RPM x1000)
        self.rpm_gauge = CircularGauge(
            title="ENGINE RPM",
            unit="x1000 RPM",
            min_val=0,
            max_val=9,
            major_ticks=9,
            accent_color=QColor("#AC00F0"),
            danger_zone_start=7.5,
        )

        self.inllbl = QLabel(self)
        self.inllbl.setPixmap(self.inn)
        self.inrlbl = QLabel(self)
        self.inrlbl.setPixmap(self.inn)

        gauges_layout.addWidget(self.speed_gauge, 2)
        gauges_layout.addWidget(self.inllbl)
        gauges_layout.addLayout(center_panel, 1)
        gauges_layout.addWidget(self.inrlbl)
        gauges_layout.addWidget(self.rpm_gauge, 2)
        self.dashboard_stack.addWidget(driving_page)

        monitoring_page = QWidget()
        monitoring_layout = QHBoxLayout(monitoring_page)
        monitoring_layout.setSpacing(8)
        self.coolant_gauge = CircularGauge(
            title="COOLANT TEMP",
            unit="°C",
            min_val=40,
            max_val=140,
            major_ticks=5,
            accent_color=QColor("#00E5FF"),
            danger_zone_start=110,
            minimum_size=180,
        )
        self.afr_gauge = CircularGauge(
            title="AIR/FUEL RATIO",
            unit="AFR",
            min_val=10,
            max_val=20,
            major_ticks=5,
            accent_color=QColor("#34C759"),
            danger_zone_start=17,
            minimum_size=180,
        )
        self.oil_temp_gauge = CircularGauge(
            title="OIL TEMP",
            unit="°C",
            min_val=40,
            max_val=160,
            major_ticks=6,
            accent_color=QColor("#FF9500"),
            danger_zone_start=130,
            minimum_size=180,
        )
        self.oil_pressure_gauge = CircularGauge(
            title="OIL PRESSURE",
            unit="PSI",
            min_val=0,
            max_val=100,
            major_ticks=5,
            accent_color=QColor("#AC00F0"),
            danger_zone_end=20,
            minimum_size=180,
        )
        for gauge in (
            self.coolant_gauge,
            self.afr_gauge,
            self.oil_temp_gauge,
            self.oil_pressure_gauge,
        ):
            monitoring_layout.addWidget(gauge, 1)
        self.dashboard_stack.addWidget(monitoring_page)

        racing_page = QWidget()
        racing_page.setObjectName("RacingPage")
        racing_layout = QHBoxLayout(racing_page)
        racing_layout.setContentsMargins(10, 10, 10, 10)
        racing_layout.setSpacing(14)

        driver_panel = QFrame()
        driver_panel.setObjectName("RacePanel")
        driver_layout = QVBoxLayout(driver_panel)
        driver_layout.setSpacing(12)
        driver_title = QLabel("DRIVER INPUT")
        driver_title.setObjectName("RaceSectionTitle")
        driver_layout.addWidget(driver_title)

        throttle_title = QLabel("THROTTLE POSITION")
        throttle_title.setObjectName("RaceMetricTitle")
        driver_layout.addWidget(throttle_title)
        self.race_throttle_value = QLabel("0%")
        self.race_throttle_value.setObjectName("RaceInputValue")
        driver_layout.addWidget(self.race_throttle_value)
        self.race_throttle_bar = QProgressBar()
        self.race_throttle_bar.setObjectName("ThrottleBar")
        self.race_throttle_bar.setRange(0, 100)
        self.race_throttle_bar.setTextVisible(False)
        driver_layout.addWidget(self.race_throttle_bar)

        steering_title = QLabel("STEERING ANGLE")
        steering_title.setObjectName("RaceMetricTitle")
        driver_layout.addWidget(steering_title)
        self.race_steering_value = QLabel("+0.0°")
        self.race_steering_value.setObjectName("RaceInputValue")
        driver_layout.addWidget(self.race_steering_value)

        clutch_title = QLabel("CLUTCH")
        clutch_title.setObjectName("RaceMetricTitle")
        driver_layout.addWidget(clutch_title)
        self.race_clutch_value = QLabel("DISENGAGED")
        self.race_clutch_value.setObjectName("RaceInputValue")
        driver_layout.addWidget(self.race_clutch_value)
        driver_layout.addStretch()
        racing_layout.addWidget(driver_panel, 1)

        race_status_grid = QGridLayout()
        race_status_grid.setSpacing(12)
        self.race_traction_value = self.add_race_card(
            race_status_grid, "TRACTION CONTROL", 0, 0
        )
        self.race_handbrake_value = self.add_race_card(
            race_status_grid, "HAND BRAKE", 0, 1
        )
        self.race_lateral_g_value = self.add_race_card(
            race_status_grid, "LATERAL G", 1, 0
        )
        self.race_longitudinal_g_value = self.add_race_card(
            race_status_grid, "LONGITUDINAL G", 1, 1
        )
        racing_layout.addLayout(race_status_grid, 2)
        self.dashboard_stack.addWidget(racing_page)

        main_layout.addWidget(self.dashboard_stack, 1)

        # --- BOTTOM TOUCH CONTROLS ---
        controls_layout = QHBoxLayout()
        controls_layout.setSpacing(12)

        self.btn_mode = QPushButton("DRIVE MODE")
        self.btn_mode.clicked.connect(self.cycle_drive_mode)

        self.btn_lights = QPushButton("HEADLIGHTS")
        self.btn_lights.setCheckable(True)
        self.btn_lights.setChecked(self.telemetry.headlights_on)
        self.btn_lights.toggled.connect(self.toggleHeadlights)

        self.btn_hazard = QPushButton("HAZARDS")
        self.btn_hazard.setCheckable(True)
        self.btn_hazard.setObjectName("HazardButton")

        self.btn_drive = QPushButton("DRIVE")
        self.btn_drive.setCheckable(True)

        self.btn_monitoring = QPushButton("ENGINE MONITOR")
        self.btn_monitoring.setCheckable(True)

        self.btn_racing = QPushButton("RACE")
        self.btn_racing.setCheckable(True)

        self.dashboard_buttons = QButtonGroup(self)
        self.dashboard_buttons.setExclusive(True)
        self.dashboard_buttons.addButton(self.btn_drive, 0)
        self.dashboard_buttons.addButton(self.btn_monitoring, 1)
        self.dashboard_buttons.addButton(self.btn_racing, 2)
        self.dashboard_buttons.idClicked.connect(
            self.dashboard_stack.setCurrentIndex
        )
        self.btn_drive.setChecked(True)

        self.btn_sim = QPushButton("DEMO: ON")
        self.btn_sim.setCheckable(True)
        self.btn_sim.setChecked(True)
        self.btn_sim.clicked.connect(self.toggle_demo)

        for btn in [
            self.btn_mode,
            self.btn_lights,
            self.btn_hazard,
            self.btn_drive,
            self.btn_monitoring,
            self.btn_racing,
            self.btn_sim,
        ]:
            btn.setMinimumHeight(55)
            controls_layout.addWidget(btn)

        main_layout.addLayout(controls_layout)

    def toggleHeadlights(self, checked):
        self.telemetry.toggle_headlights()

    def add_race_card(self, layout, title, row, column):
        card = QFrame()
        card.setObjectName("RaceCard")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(12, 10, 12, 10)
        card_layout.setSpacing(4)

        title_label = QLabel(title)
        title_label.setObjectName("RaceMetricTitle")
        value_label = QLabel("--")
        value_label.setObjectName("RaceCardValue")
        value_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        card_layout.addWidget(title_label)
        card_layout.addStretch()
        card_layout.addWidget(value_label)
        card_layout.addStretch()
        layout.addWidget(card, row, column)
        return value_label

    def cycle_drive_mode(self):
        modes = [
            ("NORMAL", "#AC00F0"),
            ("SPORT", "#FF9500"),
        ]
        current_idx = [m[0] for m in modes].index(self.telemetry.drive_mode)
        next_mode, hex_color = modes[(current_idx + 1) % len(modes)]
        self.telemetry.drive_mode = next_mode
        self.lbl_mode.setText(f"MODE: {next_mode}")

        # Update gauge accent colours
        color = QColor(hex_color)
        self.speed_gauge.accent_color = color
        self.rpm_gauge.accent_color = color
        self.speed_gauge.update()
        self.rpm_gauge.update()
        self.repaint()

    def toggle_demo(self, checked):
        self.demo_active = checked
        self.btn_sim.setText("DEMO: ON" if checked else "DEMO: OFF")
        if not checked:
            self.telemetry.speed = 0
            self.telemetry.rpm = 0.8

    def update_telemetry(self):
        self.sim_time += 0.02

        if self.demo_active:
            self.telemetry.rpm = 0.8 + self.sim_time % 7
            self.telemetry.gear = int((self.sim_time / 7) % 5) + 2
            self.telemetry.throttle_position = (
                45 + 35 * math.sin(self.sim_time * 0.7)
            )
            self.telemetry.clutch_engaged = self.sim_time % 7 < 6.8
            self.telemetry.steering_angle = 30 * math.sin(self.sim_time * 0.5)
            self.telemetry.handbrake_engaged = False
            self.telemetry.lateral_g = 0.9 * math.sin(self.sim_time * 0.8)
            self.telemetry.longitudinal_g = 0.6 * math.sin(
                self.sim_time * 1.1
            )
            self.telemetry.coolant_temp = (
                86
                + 1.3 * (self.telemetry.rpm - 0.8)
                + 2 * math.sin(self.sim_time * 0.15)
            )
            self.telemetry.afr = 14.7 + 0.25 * math.sin(self.sim_time * 1.1)
            self.telemetry.oil_temp = (
                90
                + 1.6 * (self.telemetry.rpm - 0.8)
                + 2 * math.sin(self.sim_time * 0.12)
            )
            self.telemetry.oil_pressure = 16 + self.telemetry.rpm * 7
            self.telemetry.speed = (
                self.telemetry.rpm
                / (GEAR_RATIOS[self.telemetry.gear] * FINAL_DRIVE)
            ) * 81.6

        if self.telemetry.left_indicator_on or self.btn_hazard.isChecked():
            if math.sin(self.sim_time * 6) < 0 :
                self.inllbl.setPixmap(self.inl)
            else:
                self.inllbl.setPixmap(self.inn)
        else:
            self.inllbl.setPixmap(self.inn)
        if self.telemetry.right_indicator_on or self.btn_hazard.isChecked():
            if math.sin(self.sim_time * 6) < 0:
                self.inrlbl.setPixmap(self.inr)
            else:
                self.inrlbl.setPixmap(self.inn)
        else:
            self.inrlbl.setPixmap(self.inn)

        self.lbl_gear.setText(GEARS[self.telemetry.gear])
        self.lbl_mode.setText(f"MODE: {self.telemetry.drive_mode}")
        self.btn_lights.setChecked(self.telemetry.headlights_on)
        self.rpm_gauge.set_value(self.telemetry.rpm)
        self.speed_gauge.set_value(self.telemetry.speed)
        self.coolant_gauge.set_value(self.telemetry.coolant_temp)
        self.afr_gauge.set_value(self.telemetry.afr)
        self.oil_temp_gauge.set_value(self.telemetry.oil_temp)
        self.oil_pressure_gauge.set_value(self.telemetry.oil_pressure)
        self.race_throttle_value.setText(
            f"{self.telemetry.throttle_position:.0f}%"
        )
        self.race_throttle_bar.setValue(
            round(self.telemetry.throttle_position)
        )
        self.race_clutch_value.setText(
            "ENGAGED" if self.telemetry.clutch_engaged else "DISENGAGED"
        )
        self.race_steering_value.setText(
            f"{self.telemetry.steering_angle:+.1f}°"
        )
        self.race_traction_value.setText(
            "ON" if self.telemetry.traction_control_on else "OFF"
        )
        self.race_handbrake_value.setText(
            "ENGAGED" if self.telemetry.handbrake_engaged else "RELEASED"
        )
        self.race_lateral_g_value.setText(f"{self.telemetry.lateral_g:+.2f} g")
        self.race_longitudinal_g_value.setText(
            f"{self.telemetry.longitudinal_g:+.2f} g"
        )

    def apply_styles(self):
        self.setStyleSheet(
        """
        QMainWindow {
        background-color: #0D1013;
        }
        QLabel {
        color: #D0D7DE;
        font-family: 'Segoe UI', sans-serif;
        font-size: 15px;
        font-weight: bold;
        }
        QLabel#GearIndicator {
        color: #00E5FF;
        font-size: 22px;
        background-color: #1A2026;
        border: 2px solid #2C353D;
        border-radius: 8px;
        padding: 2px 14px;
        }
        QLabel#ModeIndicator {
        color: #A0AAB2;
        font-size: 14px;
        }
        QLabel#NavBox, QLabel#MediaBox {
        background-color: #14181C;
        border: 1px solid #252B31;
        border-radius: 10px;
        padding: 12px;
        font-size: 14px;
        color: #E0E6ED;
        }
        QWidget#RacingPage {
        background-color: #11161B;
        }
        QFrame#RacePanel, QFrame#RaceCard {
        background-color: #1A2026;
        border: 1px solid #39434D;
        border-radius: 10px;
        }
        QLabel#RaceSectionTitle {
        color: #FFB000;
        font-size: 18px;
        }
        QLabel#RaceMetricTitle {
        color: #8895A2;
        font-size: 12px;
        }
        QLabel#RaceInputValue {
        color: #F4F7FA;
        font-size: 26px;
        }
        QLabel#RaceCardValue {
        color: #FFB000;
        font-size: 30px;
        }
        QProgressBar#ThrottleBar {
        background-color: #0D1013;
        border: 1px solid #39434D;
        border-radius: 5px;
        min-height: 16px;
        }
        QProgressBar#ThrottleBar::chunk {
        background-color: #FFB000;
        border-radius: 4px;
        }
        QPushButton {
        background-color: #1A2026;
        color: #E0E6ED;
        border: 1px solid #2F3841;
        border-radius: 10px;
        font-family: 'Segoe UI', sans-serif;
        font-size: 14px;
        font-weight: bold;
        }
        QPushButton:hover {
        background-color: #242C35;
        }
        QPushButton:checked {
        background-color: #005F73;
        border: 2px solid #00E5FF;
        color: #FFFFFF;
        }
        QPushButton#HazardButton:checked {
        background-color: #7A1C1C;
        border: 2px solid #FF3B30;
        color: #FFFFFF;
        }
        """
        )

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = CarDashboard()
    window.show()
    sys.exit(app.exec())