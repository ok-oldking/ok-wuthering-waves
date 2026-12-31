def inside_minimap(width, height, x, y, marker_width, marker_height):
    """Keep edge markers, but reject light from the scene beyond the circular rim.

    Check the whole component's center before clipping to the disc. Clipping first
    can turn the edge of a large lamp into a small gold marker inside the rim.
    """
    dx = x + marker_width / 2 - width / 2
    dy = y + marker_height / 2 - height / 2
    return dx * dx + dy * dy <= (min(width, height) / 2) ** 2
