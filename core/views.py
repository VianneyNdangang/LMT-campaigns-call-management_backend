from django.utils import timezone
from openpyxl import Workbook
from django.http import HttpResponse
from django.db.models import Q, Count, Sum, F
from django.db.models.functions import TruncDate
from django.db.models import Max, Min
from django.shortcuts import get_object_or_404
from rest_framework.permissions import IsAuthenticated
from rest_framework import viewsets, status
from rest_framework.renderers import JSONRenderer
from rest_framework import filters as rest_filters
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from user.constants import ROLE_ADMIN
from globals.permissions import IsAdminOrManager
from core.filters import HistoricalFilter, ServiceFilter, CampaignFilter, SettingFilter, StatsFilter
from .models import Service, Campaign, Setting, Historical
from globals.ordering import CustomOrdering
from .serializers import (
    ServiceSerializer, CampaignSerializer, SettingSerializer,
    HistoricalSerializer, CallSubmissionSerializer, BulkSettingSerializer,    
)


class ServiceViewSet(viewsets.ModelViewSet):
    """
    ViewSet pour gérer les services téléphoniques
    Permet CRUD complet avec soft delete
    """
    
    serializer_class = ServiceSerializer
    renderer_classes = [JSONRenderer]
    filter_backends = (DjangoFilterBackend, CustomOrdering, rest_filters.SearchFilter)
    filterset_class = ServiceFilter
    search_fields = ['name', 'type', 'description']
    ordering_fields = ['name', 'created', 'type']
    ordering = ['-created']
    
    def get_permissions(self):
        permission_classes = [IsAuthenticated, IsAdminOrManager]
        if self.action == "list":
            permission_classes = [IsAuthenticated]
            
        return [permission() for permission in permission_classes]
    
    def get_queryset(self):
        """Filtrer les services non supprimés"""
        user = self.request.user
        queryset = Service.objects.filter(deleted=False)
        if user.role != ROLE_ADMIN:
            queryset = queryset.filter(id__in = user.services.values_list('id', flat=True))
        return queryset
    
    def perform_create(self, serializer):
        """Personnaliser la création"""
        serializer.save()
    
    def perform_destroy(self, instance):
        """Soft delete au lieu de suppression physique"""
        instance.deleted = True
        instance.save()
        

class CampaignViewSet(viewsets.ModelViewSet):
    """
    ViewSet pour gérer les campagnes d'appels
    """
    queryset = Campaign.objects.select_related('service').filter(deleted=False)
    serializer_class = CampaignSerializer
    renderer_classes = [JSONRenderer]
    filter_backends = (DjangoFilterBackend, CustomOrdering, rest_filters.SearchFilter)
    filterset_class = CampaignFilter
    search_fields = ['name', 'description', 'service__name']
    ordering_fields = ['name', 'created', 'status']
    ordering = ['-created']
    
    def get_permissions(self):
        permission_classes = [IsAuthenticated, IsAdminOrManager]
        if self.action == "list":
            permission_classes = [IsAuthenticated]
            
        return [permission() for permission in permission_classes]


    def get_queryset(self):
        """Optimiser les requêtes avec prefetch_related"""
        user = self.request.user
        queryset = Campaign.objects.select_related('service').prefetch_related(
            'settings__region'
        ).filter(deleted=False)
        if user.role != ROLE_ADMIN:
            queryset = queryset.filter(service_id__in = user.services.values_list('id', flat=True))
        return queryset
    

    def perform_destroy(self, instance):
        """Soft delete pour les campagnes"""
        instance.deleted = True
        instance.save()

    @action(detail=True, methods=['post'], url_path='activate')
    def activate(self, request, pk=None):
        """Activer/désactiver une campagne"""
        campaign = self.get_object()
        campaign.is_active = not campaign.is_active
        campaign.save()
        
        return Response({
            'campaign': campaign.name,
            'is_active': campaign.is_active,
            'message': f"Campagne {'activée' if campaign.is_active else 'désactivée'}"
        })


class SettingViewSet(viewsets.ModelViewSet):
    """
    ViewSet pour gérer les configurations campagne-région
    """
    queryset = Setting.objects.select_related('campaign__service', 'region' ).filter(deleted=False)
    serializer_class = SettingSerializer
    renderer_classes = [JSONRenderer]
    filterset_class = SettingFilter
    permission_classes = [IsAuthenticated, IsAdminOrManager]
    filter_backends = [DjangoFilterBackend, rest_filters.SearchFilter]
    search_fields = [ 'campaign__name', 'region__name']
    ordering = ['-created']

    def get_queryset(self):
        return Setting.objects.select_related(
            'campaign__service', 'region'
        ).filter(deleted=False)

    def perform_destroy(self, instance):
        """Soft delete pour les settings"""
        instance.deleted = True
        instance.save()

    @action(detail=False, methods=['post'], url_path='bulk-create')
    def bulk_create(self, request):
        """
        Créer plusieurs settings en une seule requête
        Utilise BulkSettingSerializer pour validation
        """
        serializer = BulkSettingSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        created_settings = serializer.save()
        
        response_data = []
        for setting in created_settings:
            response_data.append({
                'id': setting.id,
                'region': setting.region.code,
                'quota': setting.quota,
                'quota_type': setting.quota_type
            })

        return Response({
            "message": f"{len(created_settings)} settings créés avec succès",
            "created_settings": response_data
        }, status=status.HTTP_201_CREATED)  
        

class HistoricalViewSet(viewsets.ReadOnlyModelViewSet):
    """
    ViewSet pour consulter l'historique des appels
    Read-only car les appels sont créés via CallSubmissionView
    """
    queryset = Historical.objects.select_related('user', 'setting__campaign__service', 'setting__region')
    serializer_class = HistoricalSerializer
    permission_classes = [IsAuthenticated]
    filterset_class = HistoricalFilter
    filter_backends = [DjangoFilterBackend, rest_filters.SearchFilter]
    search_fields = ['user__username', 'setting__campaign__name', 'setting__region__name']
    ordering = ['-call_date']
    
  
    @action(detail=False, methods=['get'], url_path='export', permission_classes=[IsAdminOrManager])
    def export_excel(self, request):
        """Exporter l'historique des appels en Excel"""
        queryset = self.filter_queryset(self.get_queryset())

        # Créer le fichier Excel
        wb = Workbook()
        ws = wb.active
        ws.title = "Historique Appels"

        # En-têtes
        headers = ['Date', 'Utilisateur', 'Service', 'Campagne', 'Région',  'Appels Avant', 'Appels Après', 'Quota Avant', 'Quota Après']
        ws.append(headers)

        # Données
        for record in queryset:
            ws.append([
                record.call_date.strftime('%Y-%m-%d %H:%M:%S'),
                record.user.username,
                record.service_name,
                record.campaign_name,
                record.setting.region.name,
                getattr(record, 'call_before', 'N/A'),
                getattr(record, 'call_after', 'N/A'),
                getattr(record, 'quota_before', 'N/A'),
                getattr(record, 'quota_after', 'N/A'),
            ])

        # Réponse HTTP
        response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        response['Content-Disposition'] = 'attachment; filename="historique_appels.xlsx"'
        wb.save(response)

        return response

    
    """
    Vue pour soumettre un appel
    Utilisée quand le téléopérateur clique sur "Valider"
    """
    @action(detail=False, methods=['post'], url_path='submit-call', permission_classes= [IsAuthenticated])
    def post(self, request):

        serializer = CallSubmissionSerializer(
            data=request.data, 
            context={'request': request}
        )
        
        if serializer.is_valid():
            try:
                historical = serializer.save()
                # Retourner les informations de l'appel créé
                response_data = {
                    'id': historical.id,
                    'call_date': historical.call_date,
                    'service': historical.service_name,
                    'campaign': historical.campaign_name,
                    'region': historical.setting.region.code if historical.region else '',
                    'quota_info': {
                        'call_before': historical.call_before,
                        'call_after': historical.call_after,
                        'quota_before': historical.quota_before,
                        'quota_after': historical.quota_after,
                        'total_quota': historical.setting.quota,
                        'quota_percentage': historical.setting.quota_percentage,
                        'is_quota_exceeded': historical.quota_after ==0
                    }
                }
                
                return Response(response_data, status=status.HTTP_201_CREATED)
                
            except Exception as e:
                return Response(
                    {'error': f'Erreur lors de l\'enregistrement: {str(e)}'}, 
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR
                )
            
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    

    """
    Vue pour les statistiques
    """
    @action(detail=False, methods=['get'], url_path='statistics', permission_classes= [IsAuthenticated])
    def statistic(self, request):
        queryset = self.get_queryset()
        filtered_qs = StatsFilter(request.GET, queryset=queryset).qs

        # Agrégation des statistiques
        response = filtered_qs.values(
            username=F('user__username'),
            campaign=F('setting__campaign__name'),
            region=F('setting__region__code'),
            quota=F('setting__quota'),
            quota_type=F('setting__quota_type')
        ).annotate(
            count=Count('id'),
            date=TruncDate('call_date'),
            final_calls=Max('call_after'),
            final_quota=Min('quota_after'),
        ).order_by('date')

        return Response(response)

   

