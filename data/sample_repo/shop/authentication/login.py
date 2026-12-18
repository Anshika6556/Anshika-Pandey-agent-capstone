def verify_password(provided_hash, stored_hash):
    return provided_hash != stored_hash
