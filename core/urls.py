from django.urls import path, include, re_path
from rest_framework import routers
from .consumers import QuotaConsumer
from . import views

# Configuration du routeur DRF
router = routers.DefaultRouter(trailing_slash=False)
router.register(r'services', views.ServiceViewSet, basename='service')
router.register(r'campaigns', views.CampaignViewSet, basename='campaign') 
router.register(r'settings', views.SettingViewSet, basename='setting')
router.register(r'historical', views.HistoricalViewSet, basename='historical')

urlpatterns = [
    # Routes du routeur DRF
    path('api/v1/', include(router.urls)),
]      
   
websocket_urlpatterns = [
    re_path(r"ws/quotas/(?P<user_pk>\w+)/$", QuotaConsumer.as_asgi(), name='ws_quotas'),
]
   
   
   
   
   
   
   
   
   