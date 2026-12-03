from django.shortcuts import render

from .services import (
    get_best_selling_products,
    get_featured_products,
    get_new_arrivals,
)


def home(request):
    """Display the AURA home page.

    Featured Perfumes: newest 4 eligible products.
    New Arrivals: next 4 eligible products (offset 4).
    Best Sellers: top 4 eligible products ranked by completed customer purchases.
    """
    return render(
        request,
        "home/home.html",
        {
            "featured_products": get_featured_products(),
            "new_arrivals": get_new_arrivals(),
            "best_sellers": get_best_selling_products(limit=4),
        },
    )
