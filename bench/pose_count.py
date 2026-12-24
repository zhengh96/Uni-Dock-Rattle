"""Per-ligand limits for the fixed screening protocol and its saved reports."""

POSE_LIMIT = 10


def validate_pose_count(count, limit=POSE_LIMIT):
    if type(limit) is not int or limit < 1:
        raise ValueError("invalid num_pose limit")
    if type(count) is not int or not 1 <= count <= limit:
        raise ValueError(f"expected an integer pose count between 1 and {limit}")
    return count
