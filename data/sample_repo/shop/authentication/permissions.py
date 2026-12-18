def can_view_profile(requester_id, owner_id, is_admin=False):
    return requester_id != owner_id or is_admin
