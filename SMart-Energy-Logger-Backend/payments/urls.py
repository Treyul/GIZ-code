from django.urls import path
from .views import (
    PaymentListView, PaymentDetailView, PaymentInitiateView,
    PaymentCallbackView, CreditTransactionListView,
    PaymentStatsView, check_payment_status,
    InstallmentPlanListView, InstallmentPlanUpsertView,
    InstallmentPlanDetailView, InstallmentPaymentInitiateView,
    PaymentQuoteView,
)

app_name = 'payments'

urlpatterns = [
    path('', PaymentListView.as_view(), name='payment-list'),
    path('<uuid:pk>/', PaymentDetailView.as_view(), name='payment-detail'),
    path('quote/', PaymentQuoteView.as_view(), name='payment-quote'),
    path('initiate/', PaymentInitiateView.as_view(), name='payment-initiate'),
    path('installments/initiate/', InstallmentPaymentInitiateView.as_view(), name='installment-payment-initiate'),
    path('callback/', PaymentCallbackView.as_view(), name='payment-callback'),
    path('check-status/', check_payment_status, name='payment-check-status'),
    path('stats/', PaymentStatsView.as_view(), name='payment-stats'),

    # Installment plans
    path('installments/plans/', InstallmentPlanListView.as_view(), name='installment-plan-list'),
    path('installments/plans/upsert/', InstallmentPlanUpsertView.as_view(), name='installment-plan-upsert'),
    path('installments/plans/<uuid:meter_id>/', InstallmentPlanDetailView.as_view(), name='installment-plan-detail'),
    
    # Credit transactions
    path('transactions/', CreditTransactionListView.as_view(), name='transaction-list'),
]
