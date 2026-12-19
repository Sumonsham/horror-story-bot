"""INSIDE A CAR (owner, 19 Dec 2026: a whole horror story happened inside a red hatchback and the video drew a hall
with a chequered floor - "golpo onujayi scene hochhe na").

The classic cartoon car shot: the camera stands in front of the car and looks in through the windshield. The people
sit side by side (driver behind the wheel, the others beside / behind), seen from the waist up and FACING US - so
every face and every talking mouth is visible. Around them:
  * the car's own body in front of them: the bonnet in the car's colour, the windshield's frame and pillars, the
    wipers, the dashboard with the glowing instruments, the AC vents and the steering wheel in front of the driver;
  * behind them: the dark cabin, the back seat, the rear window with the world outside (night road, fog, lamps
    passing when the car moves; still when it is parked);
  * the car moves: a small engine shake when it runs, bumps on a rough road; at night the dashboard glow lights the
    faces from below and passing lights sweep across the glass.
spec (world): moving (bool), colour ('#rrggbb'), driver_x, outside ('village' | 'city' | 'ghat'), hours, flicker.
TVTOON_CAR_INSIDE=0 = the car is not drawn this way (the old room).
"""
import math

import cairo

from tvtoon import geom as G
from tvtoon import interiors as IN
from tvtoon import world as WD
from tvtoon.locations import _glow
from tvtoon.world import GROUND, _fill, _mix, _stroke

DASH_Y = 800            # the top of the dashboard (the people are seen above it)
GLASS_TOP = 390         # the top of the windshield
CABIN_X0, CABIN_X1 = 700, 2500


class CarInside(IN.RideInterior):
    KIND, SPEED, WALL, SEAT, SEAT_TOP = "car", 700.0, "#2a2a30", "#3a3a42", 770
    WIN = dict(y0=360, y1=600, w=1500, step=9999, x0=850)

    def __init__(self, spec=None):
        spec = dict(spec or {})
        moving = bool(spec.get("moving", True))
        spec.setdefault("speed", 700.0 if moving else 0.0)
        super().__init__(spec)
        self.moving = moving
        self.colour = spec.get("colour") or "#2f4f7a"
        self.driver_x = float(spec.get("driver_x") or 1300)

    def shake(self, t):
        if not self.moving:
            return 0.0, 0.6 * math.sin(2 * math.pi * 7.0 * t)             # the engine idling
        b = 5.0 * math.exp(-((t % 1.9) / 0.1) ** 2)
        return 1.2 * math.sin(2 * math.pi * 0.6 * t), 1.8 * math.sin(2 * math.pi * 2.3 * t) + b

    def windows(self):
        return [(CABIN_X0 + 150, GLASS_TOP + 90, CABIN_X1 - CABIN_X0 - 300, 230)]       # the rear window behind the people

    # ------------------------------------------------------------------ the cabin behind the people
    def static_layer(self, name, ctx):
        if name != "shell":
            return False
        ctx.new_path()
        ctx.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
        ctx.rectangle(-1000, -200, 5400, 1300)
        for x, y, w, h in self.windows():
            ctx.rectangle(x, y, w, h)
        g = cairo.LinearGradient(0, 0, 0, 900)
        g.add_color_stop_rgb(0, *G.shade(self.WALL, 0.6))
        g.add_color_stop_rgb(1, *G.rgb(self.WALL))
        ctx.set_source(g)
        ctx.fill()
        ctx.set_fill_rule(cairo.FILL_RULE_WINDING)
        for x, y, w, h in self.windows():                                     # the rear window's rubber frame
            ctx.new_path()
            ctx.rectangle(x, y, w, h)
            _stroke(ctx, 10, (0.08, 0.08, 0.09))
            for k in range(1, 6):                                             # the demister lines
                G.line(ctx, [(x + 30, y + h * k / 6), (x + w - 30, y + h * k / 6)], 1.5, (0.35, 0.2, 0.15),
                       smooth_it=False)
        ctx.new_path()                                                        # the back seat with its headrests
        ctx.rectangle(CABIN_X0 + 60, 730, CABIN_X1 - CABIN_X0 - 120, 200)
        _fill(ctx, G.shade(self.SEAT, 0.9))
        _stroke(ctx, 4)
        for k in range(3):
            G.line(ctx, [(CABIN_X0 + 60, 760 + k * 50), (CABIN_X1 - 60, 760 + k * 50)], 2, G.shade(self.SEAT, 0.7),
                   smooth_it=False)
        ctx.new_path()                                                        # the side doors' inner panels
        for x0, x1 in ((-1000, CABIN_X0), (CABIN_X1, 4400)):
            ctx.rectangle(x0, 450, x1 - x0, 900)
        _fill(ctx, G.shade(self.WALL, 0.8), keep=False)
        return True

    def draw_mid(self, ctx, W, H, cam, t, top, bot, sun_h):
        self._outside(ctx, W, H, cam, t, top, sun_h)
        self._blit(ctx, "shell", W, H, cam, p=1.0)
        ctx.save()
        ctx.set_matrix(self.layer_matrix(W, H, cam, 1.0))
        ctx.new_path()                                                        # the headliner and the dome light
        ctx.rectangle(-2000, -3000, 7000, 3000 + GLASS_TOP + 20)
        _fill(ctx, G.shade(self.WALL, 0.75), keep=False)
        on = 1.0 - self.dark(t)
        ctx.new_path()
        G.ellipse(ctx, (CABIN_X0 + CABIN_X1) / 2, GLASS_TOP + 22, 60, 12)
        ctx.set_source_rgba(1, 0.95, 0.8, 0.25 + 0.5 * on)
        ctx.fill()
        ctx.restore()

    # ------------------------------------------------------------------ the car in front of the people
    def draw_fore(self, ctx, W, H, cam, t):
        night = max(0.0, min(1.0, -WD.tod_palette(self.hour(t))[3] / 0.35))
        dk = self.dark(t)
        ctx.save()
        ctx.set_matrix(self.layer_matrix(W, H, cam, 1.0))
        xm = (CABIN_X0 + CABIN_X1) / 2
        # the windshield glass: a faint tint and two slanted reflections
        ctx.new_path()
        ctx.rectangle(CABIN_X0 - 300, GLASS_TOP, CABIN_X1 - CABIN_X0 + 600, DASH_Y - GLASS_TOP + 40)
        ctx.set_source_rgba(0.55, 0.7, 0.85, 0.06 + 0.05 * night)
        ctx.fill()
        for k, x in enumerate((CABIN_X0 + 200, CABIN_X1 - 700)):
            ctx.new_path()
            ctx.move_to(x, GLASS_TOP + 10)
            ctx.line_to(x + 160, GLASS_TOP + 10)
            ctx.line_to(x - 40, DASH_Y)
            ctx.line_to(x - 140, DASH_Y)
            ctx.close_path()
            ctx.set_source_rgba(1, 1, 1, 0.05 + 0.03 * k)
            ctx.fill()
        # the dashboard (seen through the glass, just above the bonnet) with its glowing instruments
        ctx.new_path()
        ctx.rectangle(CABIN_X0 - 300, DASH_Y, CABIN_X1 - CABIN_X0 + 600, 90)
        _fill(ctx, "#1c1c22")
        _stroke(ctx, 4)
        glow = (0.35 + 0.65 * night) * (1.0 - dk)
        for vx in (xm - 260, xm + 260, CABIN_X0 + 40, CABIN_X1 - 40):            # the AC vents
            ctx.new_path()
            G.ellipse(ctx, vx, DASH_Y + 40, 46, 22)
            _fill(ctx, "#0c0c10")
            _stroke(ctx, 3, (0.3, 0.3, 0.33))
            for k in range(-2, 3):
                G.line(ctx, [(vx - 38, DASH_Y + 40 + k * 7), (vx + 38, DASH_Y + 40 + k * 7)], 1.5, (0.25, 0.25, 0.28),
                       smooth_it=False)
        dx = self.driver_x                                                    # the instruments in front of the driver
        for k, off in enumerate((-70, 70)):
            ctx.new_path()
            ctx.arc(dx + off, DASH_Y + 50, 22, 0, 2 * math.pi)
            ctx.set_source_rgba(0.15, 0.9, 0.95, 0.25 + 0.6 * glow)
            ctx.fill()
            ang = -2.4 + 1.2 * k + (0.3 * math.sin(t * 0.7) if self.moving else 0.0)
            G.line(ctx, [(dx + off, DASH_Y + 50), (dx + off + 18 * math.cos(ang), DASH_Y + 50 + 18 * math.sin(ang))],
                   3, (1, 0.4, 0.2), smooth_it=False)
        if glow > 0.1 and night > 0.3:                                        # the dashboard light on the faces
            g = cairo.LinearGradient(0, DASH_Y, 0, DASH_Y - 380)
            g.add_color_stop_rgba(0, 0.3, 0.85, 1.0, 0.18 * glow)
            g.add_color_stop_rgba(1, 0.3, 0.85, 1.0, 0.0)
            ctx.new_path()
            ctx.rectangle(CABIN_X0 - 200, DASH_Y - 380, CABIN_X1 - CABIN_X0 + 400, 380)
            ctx.set_source(g)
            ctx.fill()
        # the steering wheel in front of the driver (the driver's hands go to it: animator / cabdriver)
        wy = DASH_Y - 22
        ctx.new_path()
        G.ellipse(ctx, dx, wy, 105, 34)
        _stroke(ctx, 15, (0.07, 0.07, 0.08))
        G.line(ctx, [(dx - 98, wy + 3), (dx + 98, wy + 3)], 8, (0.09, 0.09, 0.1), smooth_it=False)
        G.line(ctx, [(dx, wy + 3), (dx, DASH_Y + 30)], 12, (0.09, 0.09, 0.1), smooth_it=False)
        ctx.new_path()                                                        # the key in the ignition, a keyring
        ctx.rectangle(dx + 170, DASH_Y + 50, 26, 10)
        _fill(ctx, "#c9c9c9")
        ctx.new_path()
        ctx.arc(dx + 205, DASH_Y + 70 + 3 * math.sin(t * 6), 11, 0, 2 * math.pi)
        _stroke(ctx, 3, (0.8, 0.7, 0.3))
        # the bonnet in the car's colour, its edge and the wipers on the glass
        col = G.rgb(self.colour)
        bon = _mix(col, (0.02, 0.02, 0.05), 0.55 * night)
        ctx.new_path()
        ctx.move_to(CABIN_X0 - 700, DASH_Y + 90)
        ctx.curve_to(CABIN_X0, DASH_Y + 60, CABIN_X1, DASH_Y + 60, CABIN_X1 + 700, DASH_Y + 90)
        ctx.line_to(CABIN_X1 + 900, GROUND + 400)
        ctx.line_to(CABIN_X0 - 900, GROUND + 400)
        ctx.close_path()
        g = cairo.LinearGradient(0, DASH_Y + 60, 0, GROUND + 200)
        g.add_color_stop_rgb(0, *_mix(bon, (1, 1, 1), 0.18))
        g.add_color_stop_rgb(1, *bon)
        ctx.set_source(g)
        ctx.fill_preserve()
        _stroke(ctx, 5)
        G.line(ctx, [(xm - 500, DASH_Y + 150), (xm, DASH_Y + 120), (xm + 500, DASH_Y + 150)], 3,
               _mix(bon, (1, 1, 1), 0.35))
        for wx, sgn in ((xm - 420, 1), (xm + 180, 1)):
            G.line(ctx, [(wx, DASH_Y + 70), (wx + sgn * 380, DASH_Y + 20)], 7, (0.05, 0.05, 0.06), smooth_it=False)
        # the pillars and the roof edge (the frame of the windshield)
        ctx.new_path()
        ctx.rectangle(-2000, -3000, 7000, 3000 + GLASS_TOP)
        _fill(ctx, _mix(bon, (0, 0, 0), 0.25), keep=False)
        for x_top, x_bot in ((CABIN_X0 - 160, CABIN_X0 - 300), (CABIN_X1 + 160, CABIN_X1 + 300)):
            ctx.new_path()
            ctx.move_to(x_top - 60, GLASS_TOP)
            ctx.line_to(x_top + 60, GLASS_TOP)
            ctx.line_to(x_bot + 70, DASH_Y + 80)
            ctx.line_to(x_bot - 70, DASH_Y + 80)
            ctx.close_path()
            _fill(ctx, _mix(bon, (0, 0, 0), 0.3))
            _stroke(ctx, 4)
        for x0, x1 in ((-2000, CABIN_X0 - 330), (CABIN_X1 + 330, 5200)):   # the car's sides, beyond the pillars
            ctx.new_path()
            ctx.rectangle(x0, GLASS_TOP, x1 - x0, GROUND + 400 - GLASS_TOP)
            _fill(ctx, _mix(bon, (0, 0, 0), 0.45), keep=False)
        if night > 0.3:                                                       # the headlights shine at us
            for hx in (CABIN_X0 - 120, CABIN_X1 + 120):
                _glow(ctx, hx, DASH_Y + 230, 220, "#fff6d8", 0.55 * night * (1.0 - dk))
        ctx.restore()
        super().draw_fore(ctx, W, H, cam, t)                                  # lights sweeping, blackout


def register(LOCATIONS, NAMES_BN):
    LOCATIONS["car_inside"] = CarInside
    NAMES_BN["car_inside"] = "গাড়ির ভেতর"
