"""Geometry and animation timing for shared desktop scenery."""
from dataclasses import dataclass


@dataclass(frozen=True)
class CouchSeat:
    label: str
    kind: str
    x: int
    y: int


COUCH_WIDTH = 520
COUCH_HEIGHT = 220
COUCH_SEATS = {
    "left": CouchSeat("Left cushion", "sit", 130, 150),
    "right": CouchSeat("Right cushion", "sit", 390, 150),
    "perch": CouchSeat("Back perch", "perch", 260, 65),
}

POND_WIDTH = 760
POND_HEIGHT = 150
POND_SEATS = {
    "rock": CouchSeat("Rock", "sit", 140, 80),
    "frog": CouchSeat("Frog", "sit", 625, 75),
}


@dataclass(frozen=True)
class PondFrame:
    frog_x: float
    frog_y: float
    frog_visible: bool
    frog_frame: int
    ripple_radius: float
    ripple_alpha: float


def pond_frame_at(seconds):
    """Loop through a rest, leap, splash, and return to the lily pad."""
    t = seconds % 10.0
    if t < 2.0 or t >= 6.8:
        return PondFrame(400, 73, True, 0, 0, 0)
    if t < 3.2:
        progress = (t - 2.0) / 1.2
        return PondFrame(400 + 80 * progress,
                         73 + 22 * progress - 58 * 4 * progress * (1 - progress),
                         True, 1, 0, 0)
    if t < 5.2:
        progress = (t - 3.2) / 2.0
        return PondFrame(480, 95, False, 0, 5 + 42 * progress, 1 - progress)
    progress = (t - 5.2) / 1.6
    return PondFrame(480 - 80 * progress, 95 - 22 * progress,
                     True, 2 if int(progress * 8) % 2 == 0 else 0,
                     9 + 12 * progress, .5 * (1 - progress))


def seat_anchor(couch, seat_id):
    seat = COUCH_SEATS[seat_id]
    return (couch.x + round(seat.x * couch.scale), couch.y + round(seat.y * couch.scale))


def couch_seats_in_bounds(couch):
    """Seat positions must remain valid companion coordinates on reload."""
    return all(abs(coordinate) <= 1_000_000 for seat in COUCH_SEATS
               for coordinate in seat_anchor(couch, seat))


def near_couch(couch, x, y):
    """Check proximity to the couch bounds using logical desktop pixels."""
    right = couch.x + COUCH_WIDTH * couch.scale
    bottom = couch.y + COUCH_HEIGHT * couch.scale
    dx = max(couch.x - x, 0, x - right)
    dy = max(couch.y - y, 0, y - bottom)
    return dx * dx + dy * dy <= (160 * couch.scale) ** 2


def pond_seat_anchor(pond, seat_id):
    seat = POND_SEATS[seat_id]
    return (pond.x + round(seat.x * pond.scale), pond.y + round(seat.y * pond.scale))


def pond_seats_in_bounds(pond):
    return all(abs(coordinate) <= 1_000_000 for seat in POND_SEATS
               for coordinate in pond_seat_anchor(pond, seat))


def near_pond(pond, x, y):
    right, bottom = pond.x + POND_WIDTH * pond.scale, pond.y + POND_HEIGHT * pond.scale
    dx, dy = max(pond.x - x, 0, x - right), max(pond.y - y, 0, y - bottom)
    return dx * dx + dy * dy <= (160 * pond.scale) ** 2
