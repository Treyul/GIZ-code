from django.urls import path
from .views import (
    TokenListView, TokenGenerateView, TokenPublishView, TokenQuoteView,
    TokenApplyView, TokenVerifyView, token_history, token_balance
)

app_name = 'tokens'

urlpatterns = [
    path('', TokenListView.as_view(), name='token-list'),
    path('generate/', TokenGenerateView.as_view(), name='token-generate'),
    path('publish/', TokenPublishView.as_view(), name='token-publish'),
    path('quote/', TokenQuoteView.as_view(), name='token-quote'),
    path('apply/', TokenApplyView.as_view(), name='token-apply'),
    path('verify/', TokenVerifyView.as_view(), name='token-verify'),
    path('<uuid:meter_id>/history/', token_history, name='token-history'),
    path('<uuid:meter_id>/balance/', token_balance, name='token-balance'),
]