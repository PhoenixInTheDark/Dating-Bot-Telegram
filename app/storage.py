DB = {
    "users": {},       # id -> dict
    "profiles": {},    # user_id -> dict
    "likes": set(),    # (liker_id, likee_id)
    "matches": set(),  # (min_id, max_id)
    "complaints": []   # list of dict
}