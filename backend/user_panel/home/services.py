"""Homepage product queries for the user-side AURA home page.

get_available_products() is the canonical source of truth for
customer-facing product eligibility. It lives in user_panel.shop.services
and is imported here so existing callers remain unchanged.
"""

from decimal import Decimal
from django.db.models import Case, DecimalField, F, Q, Sum, Value, When
from django.db.models.functions import Coalesce

from user_panel.orders.models import Order, OrderItem, ReturnItem
from user_panel.shop.services import get_available_products  # noqa: F401

ZERO = Decimal("0.00")


def get_featured_products(limit=4):
    """Newest ``limit`` eligible products for Featured Perfumes."""
    return get_available_products()[:limit]


def get_new_arrivals(offset=4, limit=4):
    """Next ``limit`` eligible products after the featured slice.

    Temporary deterministic merchandising rule for Phase 1 so Featured
    and New Arrivals never show identical products. No merchandising
    model field is introduced.
    """
    return get_available_products()[offset : offset + limit]


def get_best_selling_products(limit=4):
    """Dynamically ranked best-selling products based on completed sales.

    Ranking Criteria:
      1. Qualifying Orders: payment_status == PAID (covers verified Razorpay,
         debited AURA Wallet, and delivered/collected COD orders).
      2. Item-level Exclusions: item.cancelled_at is None and no approved return
         (return_item.status != APPROVED).
      3. Primary sort: total units sold (Sum('quantity')) descending.
      4. Tie-breaker: total net line revenue (Sum(effective paid_amount)) descending,
         then product newest created_at descending.
      5. Availability & Ordering Guarantee: Results are validated against
         get_available_products() so only active, purchasable products with complete
         card annotations render, preserving the exact sales-ranking order until
         ``limit`` products are acquired.
    """
    # Defensive paid_amount resolution matching user_panel.orders.financials._item_paid_amount:
    # If legacy line has paid_amount==0, discount_allocated==0, but line_total>0, use line_total.
    effective_paid_amount = Case(
        When(
            Q(paid_amount=ZERO) & Q(discount_allocated=ZERO) & Q(line_total__gt=ZERO),
            then=F("line_total"),
        ),
        default=F("paid_amount"),
        output_field=DecimalField(max_digits=12, decimal_places=2),
    )

    ranked_aggregates = (
        OrderItem.objects.filter(
            order__payment_status=Order.PaymentStatus.PAID,
            cancelled_at__isnull=True,
        )
        .filter(
            Q(return_item__isnull=True)
            | ~Q(return_item__status=ReturnItem.Status.APPROVED)
        )
        .values("variant__product_id")
        .annotate(
            total_units=Coalesce(Sum("quantity"), 0),
            total_revenue=Coalesce(
                Sum(effective_paid_amount),
                ZERO,
                output_field=DecimalField(max_digits=12, decimal_places=2),
            ),
        )
        .order_by("-total_units", "-total_revenue", "-variant__product__created_at")
    )

    ranked_product_ids = [
        row["variant__product_id"]
        for row in ranked_aggregates
        if row["variant__product_id"] and row["total_units"] > 0
    ]

    if not ranked_product_ids:
        return []

    # Fetch available product objects with complete card annotations
    available_qs = get_available_products().filter(id__in=ranked_product_ids)
    product_map = {product.id: product for product in available_qs}

    # Preserve sales-ranking order while continuing until limit available products are found
    best_sellers = []
    for pid in ranked_product_ids:
        if pid in product_map:
            best_sellers.append(product_map[pid])
            if len(best_sellers) >= limit:
                break

    return best_sellers
