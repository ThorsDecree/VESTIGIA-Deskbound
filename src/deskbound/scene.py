"""Geometry for the first shared desktop furniture object."""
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
