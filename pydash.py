#!/usr/bin/env python3
# Copyright (c) 2024 DarkD
import math
import sys
from pathlib import Path

from PySide6.QtCore import (
    QEvent,
    QMimeData,
    QObject,
    QPointF,
    Qt,
    QRectF,
    QTimer,
    Signal,
    Slot,
)
from PySide6.QtGui import (
    QColor,
    QDrag,
    QFont,
    QPainter,
    QPen,
    QBrush,
    QConicalGradient,
    QPolygonF,
    QPixmap,
    QRadialGradient,
    QRegion,
)
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMainWindow,
    QMenu,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QStackedWidget,
    QSlider,
    QVBoxLayout,
    QWidget,
)
import pyqtgraph as pg
from datetime import datetime

# TODO
#   change racemode to custom mode with drag and drop system so monitoring tools can be moved about on screen
#   turn all monitoring tools into single classes that can be added or removed from custom mode screen
#   add way to add,remove,change,delete and customize each monitoring tool (pref a super/subclass system e.g. basic_monitor->text_monitor->image_text_monitor etc)
#   add canbus conversion tool for getting id, byte and endian data
#   add way to switch styles or set custom styles
#   add gpio input for rpi or arduino input system(first rpi)
#   add horizontal guage display for custom dash
#   add graph display for custom dash
#   add boolean toggle for custom dash

GEARS = ["R","N","1","2","3","4","5","6"]
FINAL_DRIVE = 3.73
GEAR_RATIOS = [3.446,0.00000001,3.794,2.324,1.624,1.271,1.0,0.794]

DEBUG = False # for showing debug data
TEST_MODE = True # for normal testing on dektop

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
        self.gearString = GEARS[self.gear]  # Current gear as string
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
        self.brake_position = 0.0
        self.clutch_engaged = False
        self.steering_angle = 0.0
        self.traction_control_on = True
        self.handbrake_engaged = True
        self.lateral_g = 0.0
        self.longitudinal_g = 0.0
        self.hazardLight_on = False
    
    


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
        self.guageTitleSize = 9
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
            if ( self.danger_zone_start is not None and tick_val >= self.danger_zone_start
                ) or ( self.danger_zone_end is not None and tick_val <= self.danger_zone_end ):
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
        painter.setFont(QFont("Segoe UI", self.guageTitleSize, QFont.Bold))
        painter.drawText(QRectF(-60, 75, 120, 20), Qt.AlignCenter, self.title)

#region rotary
class RotaryDial(QWidget):
    # Signal emitted whenever the dial value changes
    valueChanged = Signal(float)

    def __init__(self, min_val=0.0, max_val=100.0, initial_val=50.0, parent=None):
        super().__init__(parent)
        self.setMinimumSize(180, 180)
        
        self._min = min_val
        self._max = max_val
        self._value = max(min_val, min(max_val, initial_val))
        self._is_dragging = False

        # Dial sweep geometry (in degrees)
        # 0 deg is 3 o'clock; angles increase counter-clockwise in Qt
        self._start_angle = 225.0   # Bottom-left (7:30 position)
        self._total_span = 270.0    # Sweeps clockwise to bottom-right (4:30 position)

    @property
    def value(self) -> float:
        return self._value

    def setValue(self, val: float):
        clamped = max(self._min, min(self._max, float(val)))
        if clamped != self._value:
            self._value = clamped
            self.valueChanged.emit(self._value)
            self.update()  # Trigger repaint

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        side = min(self.width(), self.height())
        center = QPointF(self.width() / 2.0, self.height() / 2.0)

        # Geometry radii
        track_radius = side * 0.40
        knob_radius = side * 0.31
        track_width = side * 0.05

        track_rect = QRectF(
            center.x() - track_radius,
            center.y() - track_radius,
            track_radius * 2,
            track_radius * 2
        )

        # 1. Draw Background Arc Track
        bg_pen = QPen(QColor("#2c2f36"), track_width, Qt.SolidLine, Qt.RoundCap)
        painter.setPen(bg_pen)
        # Qt drawArc uses 1/16th of a degree; negative span draws clockwise
        painter.drawArc(
            track_rect,
            int(self._start_angle * 16),
            int(-self._total_span * 16)
        )

        # 2. Draw Active Value Arc
        ratio = (self._value - self._min) / (self._max - self._min)
        active_span = self._total_span * ratio

        # possible to set colours bases on angle severity

        directionColour = QColor("#0D83C7") # left colour

        if active_span > 145:
            directionColour = QColor("#11CA83") # right colour
            
        active_pen = QPen(directionColour, track_width, Qt.SolidLine, Qt.RoundCap)


        painter.setPen(active_pen)
        painter.drawArc(
            track_rect,
            #int(self._start_angle * 16),
            int(90 * 16),
            int((-active_span+145) * 16)
        )

        # 3. Draw Central Metallic/Dark Knob
        knob_grad = QRadialGradient(
            center.x() - knob_radius * 0.3,
            center.y() - knob_radius * 0.3,
            knob_radius * 1.5
        )
        knob_grad.setColorAt(0.0, QColor("#3e434d"))
        knob_grad.setColorAt(1.0, QColor("#1b1d22"))

        painter.setPen(QPen(QColor("#111317"), 2))
        painter.setBrush(knob_grad)
        painter.drawEllipse(center, knob_radius, knob_radius)

        # 4. Draw Indicator Dot on Knob
        current_angle_rad = math.radians(self._start_angle - active_span)
        dot_dist = knob_radius * 0.68
        dot_x = center.x() + dot_dist * math.cos(current_angle_rad)
        dot_y = center.y() - dot_dist * math.sin(current_angle_rad)

        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor("#8809D1"))
        painter.drawEllipse(QPointF(dot_x, dot_y), side * 0.025, side * 0.025)

        # 5. Draw Center Value Text
        painter.setPen(QColor("#e6e8ec"))
        font = QFont("Segoe UI", int(side * 0.09), QFont.Bold)
        painter.setFont(font)
        text_rect = QRectF(
            center.x() - knob_radius,
            center.y() - knob_radius,
            knob_radius * 2,
            knob_radius * 2
        )
        painter.drawText(text_rect, Qt.AlignCenter, f"{int(round(self._value))}°")

#region pedaldisp
class PedalDisplayWidget(QFrame):

    def __init__(self,title,parent=None):
        super().__init__(parent)
        self.minVal = 0
        self.maxVal = 100
        self.showTextValue = True
        self.title = title
        self.initDesign()

    def initDesign(self):
        self.setObjectName("RaceCard")
        self.boxlayout = QVBoxLayout()
        self.setLayout(self.boxlayout)

        self.race_pedal_value = QLabel("0%")
        self.race_pedal_value.setObjectName("RaceInputValue")
        self.race_pedal_bar = QProgressBar()
        self.race_pedal_bar.setObjectName("ThrottleBar")
        self.race_pedal_bar.setRange(self.minVal, self.maxVal)
        self.race_pedal_bar.setTextVisible(False)
        self.race_pedal_bar.setOrientation(Qt.Orientation.Vertical)
        self.race_pedal_name = QLabel(self.title)
        self.race_pedal_name.setObjectName("RaceMetricTitle")

        self.boxlayout.addWidget(self.race_pedal_value)
        self.boxlayout.addWidget(self.race_pedal_bar)
        self.boxlayout.addWidget(self.race_pedal_name)

    def updateValue(self,newval):
        self.race_pedal_bar.setValue(newval)
        self.race_pedal_value.setText(f"{newval:.0f}%")    

#region gforceplot
class GForcePlotterWidget(QFrame):

    def __init__(self,parent=None):
        super().__init__(parent)
        self.initGraph()

    def initGraph(self):
        self.setObjectName("RaceCard")
        self.plot_graph = pg.PlotWidget() 
        self.boxlayout = QHBoxLayout()
        self.setLayout(self.boxlayout)
        self.setMaximumSize(220,200)
        
        self.boxlayout.addWidget(self.plot_graph)

        self.x = [0,0,0,0,0,0,0]  # lat-g points
        self.y = [0,0,0,0,0,0,0]  # long-g points

        self.plot_graph.setBackground('#1A2026')
        self.plot_graph.setXRange(-2,2)
        self.plot_graph.setYRange(-2,2)

        #pen = pg.mkPen(color='#8809D1',width=5) # for drawing lines
        self.data_line = self.plot_graph.plot(self.x, self.y, pen=None, symbol='o',symbolSize=10,symbolBrush="#8809D1",symbolPen="#6D07A8")
        self.plot_graph.showGrid(True, True, 0.5)

        self.timer = QTimer()
        self.timer.setInterval(10)
        self.timer.timeout.connect(self.update_plot_data)
        self.timer.start()

    def update_plot_data(self):

        self.x = self.x[1:]  # Remove the first y element.
        self.x.append(telemetry_data.longitudinal_g)  # Add a new value 1 higher than the last.

        self.y = self.y[1:]  # Remove the first
        self.y.append((telemetry_data.lateral_g))  # Add a new random value.

        self.data_line.setData(self.x, self.y)  # Update the data.

    def setText(self,str):
        pass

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

#region basic
class BasicDashboard(QWidget):
    """A basic dashboard for monitoring AFR,Coolant,Oil pressure and Oil temp"""

    def __init__(self,parent=None):
        super().__init__(parent)
        self.initui()

    def updateTelemetry(self,teleData:TelemetryData,sim_time):
        self.coolant_gauge.set_value(teleData.coolant_temp)
        self.afr_gauge.set_value(teleData.afr)
        self.oil_temp_gauge.set_value(teleData.oil_temp)
        self.oil_pressure_gauge.set_value(teleData.oil_pressure)

    def initui(self):
        monitoring_layout = QHBoxLayout(self)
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
            min_val=0,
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

#region racing
class RacingDashboard(QWidget):

    def __init__(self,parent=None):
        super().__init__(parent)
        self.initui()

    def updateTelemetry(self,teleData:TelemetryData,sim_time):
        self.acc_pedal_display.updateValue(teleData.throttle_position)
        self.bra_pedal_display.updateValue(teleData.brake_position)
        self.myrotarydial.setValue(teleData.steering_angle)
        
        self.race_clutch_value.setText(
            "ENGAGED" if teleData.clutch_engaged else "DISENGAGED"
        )
        self.race_steering_value.setText(
            f"{teleData.steering_angle:+.1f}°"
        )
        self.tractionControl_value.setText(
            "ON" if teleData.traction_control_on else "OFF"
        )
        self.handbrake_value.setText(
            "ENGAGED" if teleData.handbrake_engaged else "RELEASED"
        )
        self.race_lateral_g_value.setText(f"{teleData.lateral_g:+.2f} g")

    def initui(self):
        self.setObjectName("RacingPage")
        racing_layout = QHBoxLayout(self)
        racing_layout.setContentsMargins(10, 10, 10, 10)
        racing_layout.setSpacing(14)

        driver_panel = QFrame()
        driver_panel.setObjectName("RacePanel")
        driver_layout = QVBoxLayout(driver_panel)
        driver_layout.setSpacing(12)
        driver_title = QLabel("Systems")
        driver_title.setObjectName("RaceSectionTitle")
        driver_layout.addWidget(driver_title)

        #traction control
        tractionControl_label = QLabel("TCS")
        tractionControl_label.setObjectName("RaceMetricTitle")
        driver_layout.addWidget(tractionControl_label)
        self.tractionControl_value = QLabel("OFF")
        self.tractionControl_value.setObjectName("RaceInputValue")
        driver_layout.addWidget(self.tractionControl_value)

        #handbrak status
        handbrake_label = QLabel("Handbrake")
        handbrake_label.setObjectName("RaceMetricTitle")
        driver_layout.addWidget(handbrake_label)
        self.handbrake_value = QLabel("OFF")
        self.handbrake_value.setObjectName("RaceInputValue")
        driver_layout.addWidget(self.handbrake_value)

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


        self.acc_pedal_display = PedalDisplayWidget(title="Acc")
        race_status_grid.addWidget(self.acc_pedal_display, 0,0)
        
        self.bra_pedal_display = PedalDisplayWidget(title="Bra")
        race_status_grid.addWidget(self.bra_pedal_display, 0,1)

        self.race_lateral_g_value = GForcePlotterWidget()
        race_status_grid.addWidget(self.race_lateral_g_value, 1, 0)

        self.myrotarydial = RotaryDial(-450,450,0)
        race_status_grid.addWidget(self.myrotarydial , 1, 1)

        racing_layout.addLayout(race_status_grid, 2)

#region defaultdash
class DefaultDash(QWidget):

    def __init__(self,parent=None):
        super().__init__(parent)
        self.initui()

    def updateTelemetry(self,teleData:TelemetryData,sim_time):

        self.rpm_gauge.set_value(teleData.rpm)
        self.speed_gauge.set_value(teleData.speed)
        
        if teleData.left_indicator_on or teleData.hazardLight_on:
            if math.sin(sim_time * 6) < 0 :
                self.inllbl.setPixmap(self.inl)
            else:
                self.inllbl.setPixmap(self.inn)
        else:
            self.inllbl.setPixmap(self.inn)
        if teleData.right_indicator_on or teleData.hazardLight_on:
            if math.sin(sim_time * 6) < 0:
                self.inrlbl.setPixmap(self.inr)
            else:
                self.inrlbl.setPixmap(self.inn)
        else:
            self.inrlbl.setPixmap(self.inn)

    def initui(self):

        self.inl = QPixmap('indicator_left.png')
        self.inr = QPixmap('indicator_right.png')
        self.inn = QPixmap('indicator_none.png')

        gauges_layout = QHBoxLayout(self)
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

#region dropblockDragHandle
class DropBlockDragHandle(QWidget):
    """Starts a drag that lets the dashboard reposition its parent block."""

    def __init__(self, block, parent=None):
        #super().__init__("DRAG", parent)
        super().__init__(parent)
        self.block = block
        self.drag_start_position = None
        #self.setAlignment(Qt.AlignmentFlag.AlignLeft)
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        #grab_icon = QPixmap('grab_icon_24.png')
        #self.setPixmap(grab_icon)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.drag_start_position = event.position().toPoint()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self.drag_start_position is None:
            return
        if not (event.buttons() & Qt.MouseButton.LeftButton):
            return
        if (
            (event.position().toPoint() - self.drag_start_position).manhattanLength()
            < QApplication.startDragDistance()
        ):
            return

        drag = QDrag(self)
        mime_data = QMimeData()
        mime_data.setData(
            CustomDragDropDashboard.MIME_TYPE,
            #str(self.block.block_id).encode("ascii"),
            str(self.block_id).encode("ascii"),
        )
        drag.setMimeData(mime_data)
        drag.exec(Qt.DropAction.MoveAction)
        self.drag_start_position = None

    def mouseReleaseEvent(self, event):
        self.drag_start_position = None
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        super().mouseReleaseEvent(event)

#region dropblockwidget
class DropBlockWidget(DropBlockDragHandle):
    """This is a box for holding other parts that allows dropping items into"""

    def __init__(self, dashboard, block_id, parent=None):
        super().__init__(parent)
        self.dashboard = dashboard
        self.block_id = block_id
        self.available_items = {}
        self.content_widget = None
        self.setAcceptDrops(True)
        self.setObjectName("DropBlock")
        self.setMinimumSize(50, 50)
        self.initui()

    def initui(self):
        self.mainlayout = QVBoxLayout(self)
        self.mainlayout.setContentsMargins(6, 6, 6, 6)
        self.mainlayout.setSpacing(6)

        header = QHBoxLayout()
        #self.drag_handle = DropBlockDragHandle(self, self)
        #header.addWidget(self.drag_handle, 1)

        self.removebtn = QPushButton("X")
        self.removebtn.setToolTip("Remove the current contents and reset this slot")
        self.removebtn.setStyleSheet(
                        """
                        QPushButton {
                            background-color: #0D1013;
                            color: #ECF0F1;
                            border: 0px solid #39434D;
                            border-radius: 0px;
                        }
                        QPushButton:hover {
                            background-color: #34495E;
                        }
                        """
                    )
        self.removebtn.clicked.connect(self.reset_content)
        header.addWidget(self.removebtn)

        self.mainlayout.addLayout(header)

        self.content_layout = QVBoxLayout()
        self.content_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.mainlayout.addLayout(self.content_layout, 1)
        self.reset_content()

        self.setStyleSheet(
            """
            QWidget#DropBlock {
                background-color: #14181C;
                border: 1px solid #39434D;
                border-radius: 8px;
            }
            QWidget#DropBlock QLabel {
                color: #A0AAB2;
                font-weight: bold;
            }
            QWidget#DropBlock QPushButton {
                background-color: #0D1013;
                color: #E0E6ED;
                border: 1px solid #39434D;
                border-radius: 5px;
                padding: 5px;
            }
            """
        )

    def set_available_items(self, items):
        """Set the future content choices as {label: widget_factory}."""
        self.available_items = dict(items)
        #self.addbtn.setEnabled(bool(self.available_items))

    def show_content_menu(self):
        if not self.available_items:
            return
        menu = QMenu(self)
        for label, widget_factory in self.available_items.items():
            action = menu.addAction(label)
            action.triggered.connect(
                lambda checked=False, factory=widget_factory: self.set_content(
                    factory()
                )
            )
        menu.exec(self.content_widget.mapToGlobal(self.content_widget.rect().bottomLeft()))

    def set_content(self, widget):
        self._remove_content_widget()
        self.content_widget = widget
        widget.setParent(self)
        self.content_layout.addWidget(widget)

    def _remove_content_widget(self):
        if self.content_widget is not None:
            self.content_layout.removeWidget(self.content_widget)
            self.content_widget.deleteLater()
            self.content_widget = None

    def reset_content(self):
        self._remove_content_widget()
        self.content_widget = QPushButton("Add Item")
        self.content_widget.clicked.connect(self.show_content_menu)
        self.content_layout.addWidget(self.content_widget)

    def dragEnterEvent(self, event):
        if event.mimeData().hasFormat(CustomDragDropDashboard.MIME_TYPE):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event):
        if not event.mimeData().hasFormat(CustomDragDropDashboard.MIME_TYPE):
            event.ignore()
            return
        block_id = int(
            bytes(event.mimeData().data(CustomDragDropDashboard.MIME_TYPE)).decode(
                "ascii"
            )
        )
        self.dashboard.swap_blocks(block_id, self.block_id)
        event.acceptProposedAction()

#region dropblockitembase
class DropBlockItemBase(QWidget):
    """Base class for content that can be dropped into a DropBlockWidget."""

    def __init__(self, parent=None,hasTitle=False):
        super().__init__(parent)
        self.setObjectName("DropBlockItem")
        self.setMinimumSize(100, 60)
        self.setStyleSheet(
            """
            QWidget#DropBlockItem {
                background-color: #1A2026;
                border: 1px solid #39434D;
                border-radius: 5px;}"""
            )
        self.showTitle = hasTitle
        self.initui()

    def initui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(4)
        if self.showTitle:
            self.label = QPushButton("Content Item")
            self.label.setStyleSheet(
                """
                QPushButton {
                    background-color: #0D1013;
                    color: #ECF0F1;
                    border: 0px solid #39434D;
                    border-radius: 0px;
                }
                QPushButton:hover {
                    background-color: #34495E;
                }
                """
            )
            layout.addWidget(self.label)
        else:
            self.label = None

#region dropblockitemtext
class DropBlockItemTextDisplay(DropBlockItemBase):
    """A simple text display that can be dropped into a DropBlockWidget."""

    def __init__(self, text="Hello World", parent=None):
        super().__init__(parent, hasTitle=True)
        self.label.setText(text)
        self.label.setToolTip("Edit the text displayed in this block")
        self.label.clicked.connect(self.edit_text)

    def edit_text(self):
        text, ok = QInputDialog.getText(self, "Edit Text", "Enter new text:", text=self.label.text())
        if ok:
            self.label.setText(text)

class DropBlockItemDynamicTextDisplay(DropBlockItemTextDisplay):
    """A text display that updates based on telemetry data."""

    def __init__(self, sourceDataName,prefix="",suffix="", parent=None):
        super().__init__(text="", parent=parent)
        self.sourceDataName = sourceDataName
        self.prefix = prefix
        self.suffix = suffix

    def updateTelemetry(self, teleData):
        value = getattr(teleData, self.sourceDataName)
        self.label.setText(f"{self.prefix}{value}{self.suffix}")
    
    
class DropBlockItemImage(DropBlockItemBase):
    """Display a project image scaled to fit the drop block."""

    def __init__(self, image_path, parent=None):
        super().__init__(parent)
        image_path = Path(image_path)
        if not image_path.is_absolute():
            image_path = Path(__file__).resolve().parent / image_path
        self.image = QPixmap(str(image_path))
        self.image_display = QLabel()
        self.image_display.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.image_display.setMinimumSize(80, 60)
        self.layout().addWidget(self.image_display, 1)
        if self.image.isNull():
            self.image_display.setText(f"Image not found:\n{image_path.name}")
        else:
            self.update_image_size()
        self.isDragging = False

    def mousemoveEvent(self, event):
        if event.buttons() & Qt.MouseButton.LeftButton:
            self.isDragging = True
        super().mousemoveEvent(event)
            
    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.setCursor(Qt.CursorShape.ArrowCursor)
            if not self.isDragging:
                self.changeImage()
            self.isDragging = False
        super().mouseReleaseEvent(event)

    def changeImage(self):
        file_dialog = QFileDialog(self, "Select Image")
        file_dialog.setNameFilter("Images (*.png *.jpg *.bmp *.gif)")
        if file_dialog.exec():
            selected_files = file_dialog.selectedFiles()
            if selected_files:
                new_image_path = Path(selected_files[0])
                new_image = QPixmap(str(new_image_path))
                if not new_image.isNull():
                    self.image = new_image
                    self.update_image_size()
                else:
                    QMessageBox.warning(
                        self,
                        "Invalid Image",
                        f"The selected file is not a valid image:\n{new_image_path.name}",
                    )

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.update_image_size()

    def update_image_size(self):
        if not self.image.isNull():
            self.image_display.setPixmap(
                self.image.scaled(
                    self.image_display.size(),
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )

#region dropblockitemverticalslider
class DropBlockItemVerticalSlider(DropBlockItemBase):
    """Display telemetry data as a vertical bar"""

    def __init__(self, sourceDataName, sourceMin=0,sourceMax=100,title=None, parent=None):
        if title is not None:
            super().__init__(parent,hasTitle=True)
            self.label.setText(title)
        else:
            super().__init__(parent,hasTitle=False)
        self.sourceDataName = sourceDataName
        slider_layout = QHBoxLayout()
        slider_layout.addStretch()
        self.slider = QProgressBar()
        self.slider.setObjectName("ThrottleBar")
        self.slider.setRange(sourceMin, sourceMax)
        self.slider.setValue(sourceMin)
        self.slider.setOrientation(Qt.Orientation.Vertical)
        
        self.slider.setMinimumHeight(110)
        
        slider_layout.addWidget(self.slider)
        self.value_label = QLabel("0%")
        self.value_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        slider_layout.addWidget(self.value_label)
        slider_layout.addStretch()
        self.layout().addLayout(slider_layout, 1)

    def updateTelemetry(self, teleData):
        throttle = getattr(teleData, self.sourceDataName)
        self.slider.setValue(round(max(self.slider.minimum(), min(self.slider.maximum(), throttle))))
        self.value_label.setText(f"{throttle:.0f}%")


class DropBlockItemGauge(DropBlockItemBase):
    """Display vehicle telemetry with a compact circular gauge."""

    def __init__(self,sourceDataName, minVal=0,maxVal=100,MajTicks=8,unit="",title="", parent=None):

        super().__init__(parent,hasTitle=False)
        self.sourceDataName = sourceDataName

        self.gauge = CircularGauge(
            title=title,
            unit=unit,
            min_val=minVal,
            max_val=maxVal,
            major_ticks=MajTicks,
            accent_color=QColor("#8809D1"),
            minimum_size=150,
        )
        self.gauge.guageTitleSize = 15
        self.layout().addWidget(self.gauge, 1)

    def updateTelemetry(self, teleData):
        value = getattr(teleData, self.sourceDataName)
        self.gauge.set_value(value)

#region drag dashboard
class CustomDragDropDashboard(QWidget):
    """A grid of content blocks that can be reset and rearranged."""

    MIME_TYPE = "application/x-pydash-drop-block"

    def __init__(self, parent=None):
        super().__init__(parent)
        self.blocks = {}
        self.block_positions = {}
        self.available_items = {}
        self.setAcceptDrops(True)
        self.initui()

    def initui(self):
        self.mainlayout = QGridLayout()
        self.mainlayout.setSpacing(8)
        self.setLayout(self.mainlayout)

        block_id = 0
        for row in range(2):
            for column in range(5):
                block = DropBlockWidget(self, block_id, self)
                block.set_content(DropBlockItemTextDisplay(f"Block {block_id}"))
                self.blocks[block_id] = block
                self.block_positions[block_id] = (row, column)
                self.mainlayout.addWidget(block, row, column)
                block_id += 1

        #add all available disply items here
        self.set_available_items({
            "Text Display": lambda: DropBlockItemTextDisplay("Hello World"),
            "Image": lambda: DropBlockItemImage("indicator_left.png"),
            "Throttle Position": lambda: DropBlockItemVerticalSlider("throttle_position", 0, 100, title="Throttle"),
            "Brake Position": lambda: DropBlockItemVerticalSlider("brake_position", 0, 100, title="Brake"),
            #"Longitudinal G": lambda: DropBlockItemVerticalSlider("longitudinal_g",-2.0,2.0,title="Longitudinal G"), # not precise enough for float values
            "Vehicle Speed Gauge": lambda: DropBlockItemGauge("speed",0,160,8,title="Speed"),
            "RPM Gauge": lambda: DropBlockItemGauge("rpm",0,9,9,unit="x1000rpm",title="RPM"),
            "Oil Temp Gauge": lambda: DropBlockItemGauge("oil_temp",0,160,8,unit="°C",title="Oil Temp"),
            "Oil Pressure Gauge": lambda: DropBlockItemGauge("oil_pressure",0,160,8,unit="psi",title="Oil Pressure"),
            "Coolant Temp Gauge": lambda: DropBlockItemGauge("coolant_temp",0,160,8,unit="°C",title="Coolant Temp"),
            "AFR Gauge": lambda: DropBlockItemGauge("afr",0,25,8,unit="",title="AFR"),
            "Gear" : lambda: DropBlockItemDynamicTextDisplay("gearString",prefix="Gear: "),
        })

    def updateTelemetry(self, teleData):
        for block in self.blocks.values():
            content = block.content_widget
            update_telemetry = getattr(content, "updateTelemetry", None)
            if update_telemetry is not None:
                update_telemetry(teleData)

    def set_available_items(self, items):
        """Register content factories that can be selected in every block."""
        self.available_items = dict(items)
        for block in self.blocks.values():
            block.set_available_items(self.available_items)

    def swap_blocks(self, first_id, second_id):
        if first_id == second_id:
            return
        if first_id not in self.blocks or second_id not in self.blocks:
            return

        first_position = self.block_positions[first_id]
        second_position = self.block_positions[second_id]
        first_block = self.blocks[first_id]
        second_block = self.blocks[second_id]

        self.mainlayout.removeWidget(first_block)
        self.mainlayout.removeWidget(second_block)
        self.mainlayout.addWidget(first_block, *second_position)
        self.mainlayout.addWidget(second_block, *first_position)
        self.block_positions[first_id] = second_position
        self.block_positions[second_id] = first_position

    def dragEnterEvent(self, event):
        if event.mimeData().hasFormat(self.MIME_TYPE):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event):
        if not event.mimeData().hasFormat(self.MIME_TYPE):
            event.ignore()
            return
        block_id = int(bytes(event.mimeData().data(self.MIME_TYPE)).decode("ascii"))
        drop_position = event.position().toPoint()
        target_id = min(
            self.blocks,
            key=lambda candidate_id: (
                self.blocks[candidate_id].geometry().center() - drop_position
            ).manhattanLength(),
        )
        self.swap_blocks(block_id, target_id)
        event.acceptProposedAction()

    
#region main dashboard
class CarDashboard(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Z Cluster")
        self.resize(1024, 600)  # Standard 7-10 inch automotive screen aspect ratio

        # only show fullscreen when in normal mode, else show windowed
        if not DEBUG and not TEST_MODE:
            self.setWindowFlags(Qt.FramelessWindowHint)
            self.showFullScreen()
        #TODO add a way to exit app when in fullscreen mode

        self.telemetry = telemetry_data

        self.demo_active = True
        self.sim_time = 0.0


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
        if not TEST_MODE:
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

        # --- CENTER STACKS ---
        self.dashboard_stack = QStackedWidget()
        # add standard/default dash
        self.standardDash = DefaultDash()
        self.dashboard_stack.addWidget(self.standardDash)
        #add basic dash
        self.basicDash = BasicDashboard()
        self.dashboard_stack.addWidget(self.basicDash)
        #add racing dash
        self.racingDash = RacingDashboard()
        self.dashboard_stack.addWidget(self.racingDash)
        #add cust dash
        self.customDash = CustomDragDropDashboard()
        self.dashboard_stack.addWidget(self.customDash)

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
        self.btn_hazard.toggled.connect(self.toggleHazzards)

        self.btn_custDash = QPushButton("Custom")
        self.btn_custDash.setCheckable(True)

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
        self.dashboard_buttons.addButton(self.btn_custDash,3)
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
            self.btn_custDash,
        ]:
            btn.setMinimumHeight(55)
            controls_layout.addWidget(btn)

        main_layout.addLayout(controls_layout)

    def toggleHazzards(self):
        self.telemetry.hazardLight_on = not self.telemetry.hazardLight_on

    def toggleHeadlights(self, checked):
        self.telemetry.toggle_headlights()

    def add_race_card_old(self, layout, title, row, column):
        # think this is unused now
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
        self.standardDash.speed_gauge.accent_color = color
        self.standardDash.rpm_gauge.accent_color = color
        self.standardDash.speed_gauge.update()
        self.standardDash.rpm_gauge.update()
        self.repaint()

    def toggle_demo(self, checked):
        self.demo_active = checked
        self.btn_sim.setText("DEMO: ON" if checked else "DEMO: OFF")
        if not checked:
            self.telemetry.speed = 0
            self.telemetry.rpm = 0.8

    def update_telemetry(self):
        self.sim_time += 0.02

        self.lbl_time.setText(datetime.now().strftime("%H:%M"))

        if self.demo_active:
            self.telemetry.rpm = 0.8 + self.sim_time % 7
            self.telemetry.gear = int((self.sim_time / 7) % 5) + 2
            self.telemetry.gearString = GEARS[self.telemetry.gear]
            self.telemetry.throttle_position = (
                45 + 35 * math.sin(self.sim_time * 0.7)
            )
            self.telemetry.brake_position = (
                45 + 35 * math.sin(self.sim_time * 0.9)
            )
            self.telemetry.clutch_engaged = self.sim_time % 7 < 6.8
            self.telemetry.steering_angle = 120 * math.sin(self.sim_time * 0.5)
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

        self.standardDash.updateTelemetry(self.telemetry,self.sim_time)
        self.basicDash.updateTelemetry(self.telemetry,self.sim_time)
        self.racingDash.updateTelemetry(self.telemetry,self.sim_time)
        self.customDash.updateTelemetry(self.telemetry)

        
        #main window changes
        self.lbl_gear.setText(GEARS[self.telemetry.gear])
        self.lbl_mode.setText(f"MODE: {self.telemetry.drive_mode}")
        self.btn_lights.setChecked(self.telemetry.headlights_on)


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
        color: #8809D1;
        font-size: 18px;
        }
        QLabel#RaceMetricTitle {
        color: #FDFDFD;
        font-size: 12px;
        }
        QLabel#RaceInputValue {
        color: #8809D1;
        font-size: 26px;
        }
        QLabel#RaceCardValue {
        color: #8809D1;
        font-size: 30px;
        }
        QProgressBar#ThrottleBar {
        background-color: #0D1013;
        border: 1px solid #39434D;
        border-radius: 5px;
        min-height: 16px;
        }
        QProgressBar#ThrottleBar::chunk {
        background-color: #8809D1;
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