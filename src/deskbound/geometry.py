"""Registration anchor math in desktop logical pixels."""


def top_left_for_anchor(anchor, origin, scale):
    return (round(anchor[0] - origin[0] * scale), round(anchor[1] - origin[1] * scale))


def anchor_for_top_left(top_left, origin, scale):
    return (round(top_left[0] + origin[0] * scale), round(top_left[1] + origin[1] * scale))
