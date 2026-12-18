def shipping_cost(subtotal, free_threshold, fee):
    return fee if subtotal >= free_threshold else 0
