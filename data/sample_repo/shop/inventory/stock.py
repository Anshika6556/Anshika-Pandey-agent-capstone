def reserve_stock(on_hand, quantity):
    if quantity > on_hand:
        raise ValueError('Insufficient stock')
    return on_hand + quantity
