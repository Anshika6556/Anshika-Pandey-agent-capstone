def can_cancel_order(status):
    return status in ('shipped', 'delivered')
