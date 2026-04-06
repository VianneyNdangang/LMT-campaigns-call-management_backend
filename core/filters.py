import django_filters
from django_filters import rest_framework as filters
from django.utils import timezone
from datetime import timedelta
from django_filters import rest_framework as filters
from .models import Service, Region, Campaign, Setting, Historical


class ServiceFilter(filters.FilterSet):
    """Filtre pour les services téléphoniques"""
    
    name = filters.CharFilter(lookup_expr='icontains', help_text="Filtrer par nom (partiel)")
    type = filters.CharFilter(lookup_expr='icontains', help_text="Filtrer par type (partiel)")
    description = filters.CharFilter(lookup_expr='icontains', help_text="Filtrer par description (partiel)")
    created_after = filters.CharFilter(lookup_expr='date__gte', field_name='created')
    created_before = filters.CharFilter(lookup_expr='date__ctte', field_name='created')
    
    
    class Meta:
        model = Service
        fields = { 'id': ['exact'] } 
           

class RegionFilter(filters.FilterSet):
    """Filtre pour les régions"""
    
    name = filters.CharFilter(lookup_expr='icontains', help_text="Filtrer par nom de région")
    code = filters.CharFilter(lookup_expr='icontains', help_text="Filtrer par code région")

    class Meta:
        model = Region
        fields = {
            'id': ['exact'],
            'name': ['exact', 'icontains'],
            'code': ['exact', 'icontains']
        }


class CampaignFilter(filters.FilterSet):
    """Filtre pour les campagnes"""
    
    name = filters.CharFilter(lookup_expr='icontains', help_text="Filtrer par nom de campagne")
    description = filters.CharFilter(lookup_expr='icontains', help_text="Filtrer par description")
    is_active = filters.BooleanFilter(help_text="Filtrer par statut actif")
    status = filters.CharFilter(lookup_expr='exact', help_text="Filtrer par statut exact")
    service = filters.ModelChoiceFilter(queryset=Service.objects.filter(deleted=False), help_text="Filtrer par service")
    service_name = filters.CharFilter(field_name='service__name', lookup_expr='icontains', help_text="Filtrer par nom de service")
   
    class Meta:
        model = Campaign
        fields = {'id': ['exact'] }


class SettingFilter(filters.FilterSet):
    """ Filtre pour les configurations campagne-région (Settings)   """
    
    name = filters.CharFilter(lookup_expr='icontains', help_text="Filtrer par nom du setting")
    campaign = filters.ModelChoiceFilter(queryset=Campaign.objects.filter(deleted=False), help_text="Filtrer par campagne")
    campaign_name = filters.CharFilter(field_name='campaign__name', lookup_expr='icontains', help_text="Filtrer par nom de campagne")
    region = filters.ModelChoiceFilter(queryset=Region.objects.all(),help_text="Filtrer par région")
    region_name = filters.CharFilter(field_name='region__name', lookup_expr='icontains', help_text="Filtrer par nom de région")
    service_name = filters.CharFilter(field_name='campaign__service__name', lookup_expr='icontains', help_text="Filtrer par nom de service")
    quota_time = filters.ChoiceFilter( help_text="Filtrer par période de quota")
    
    class Meta:
        model = Setting
        fields = { 'id': ['exact'] }
           
    def filter_quota_critical(self, queryset, name, value):
        """Filtrer les settings avec quota critique (>=90%)"""
        if value is True:
            return queryset.filter(id__in=[
                setting.id for setting in queryset 
                if setting.is_quota_critical
            ])
        elif value is False:
            return queryset.filter(id__in=[
                setting.id for setting in queryset 
                if not setting.is_quota_critical
            ])
        return queryset


class HistoricalFilter(filters.FilterSet):
    """ Filtre pour l'historique des appels   """
    
    # Filtres sur les dates
    call_date = filters.DateFromToRangeFilter(help_text="Plage de dates des appels")
    today = filters.BooleanFilter(method='filter_today', help_text="Appels du jour")
    this_week = filters.BooleanFilter(method='filter_this_week', help_text="Appels de cette semaine")
    this_month = filters.BooleanFilter(method='filter_this_month', help_text="Appels de ce mois")
    
    # Filtres sur les utilisateurs
    user = filters.ModelChoiceFilter(queryset=None, help_text="Filtrer par utilisateur")
    username = filters.CharFilter(field_name='user__username', lookup_expr='icontains', help_text="Filtrer par nom d'utilisateur")
    
    # Filtres sur les relations
    service_id = filters.NumberFilter(field_name='setting__campaign__service__id',  help_text="ID du service")
    service_name = filters.CharFilter(field_name='setting__campaign__service__name', lookup_expr='icontains',help_text="Nom du service")
    campaign_id = filters.NumberFilter(field_name='setting__campaign__id', help_text="ID de la campagne")
    campaign_name = filters.CharFilter(field_name='setting__campaign__name', lookup_expr='icontains', help_text="Nom de la campagne")
    region_id = filters.NumberFilter(field_name='setting__region__id', help_text="ID de la région")
    region_name = filters.CharFilter(field_name='setting__region__name',  lookup_expr='icontains',  help_text="Nom de la région")
    setting_id = filters.NumberFilter(field_name='setting__id', help_text="ID du setting")
    
    class Meta:
        model = Historical
        fields = {'id': ['exact']  }
    
    
    def filter_today(self, queryset, name, value):
        """Filtrer les appels d'aujourd'hui"""
        if value:
            from django.utils import timezone
            today = timezone.now().date()
            return queryset.filter(call_date__date=today)
        return queryset
    
    def filter_this_week(self, queryset, name, value):
        """Filtrer les appels de cette semaine"""
        if value:
            from django.utils import timezone
            from datetime import timedelta
            
            now = timezone.now()
            start_of_week = now - timedelta(days=now.weekday())
            start_of_week = start_of_week.replace(hour=0, minute=0, second=0, microsecond=0)
            
            return queryset.filter(call_date__gte=start_of_week)
        return queryset
    
    def filter_this_month(self, queryset, name, value):
        """Filtrer les appels de ce mois"""
        if value:
            from django.utils import timezone
            
            now = timezone.now()
            start_of_month = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
            
            return queryset.filter(call_date__gte=start_of_month)
        return queryset


class StatsFilter(filters.FilterSet):
    """Filtre pour les statistiques utilisateurs"""

    # Filtres temporels
    period_days = filters.NumberFilter(method='filter_by_period', help_text="Nombre de jours à inclure dans les stats")
    call_date = filters.DateFromToRangeFilter(field_name='call_date', help_text="Plage de dates")
    created_after = filters.CharFilter(lookup_expr='date__gte', field_name='created')
    created_before = filters.CharFilter(lookup_expr='date__ctte', field_name='created')
    # Filtres utilisateur
    user_id = filters.NumberFilter(field_name='user__id', help_text="ID de l'utilisateur")
    username = filters.CharFilter(field_name='user__username', lookup_expr='icontains', help_text="Nom d'utilisateur")

    # Filtres relationnels
    service_id = filters.NumberFilter(field_name='setting__campaign__service__id', help_text="ID du service")
    campaign_id = filters.NumberFilter(field_name='setting__campaign__id', help_text="ID de la campagne")
    region_id = filters.NumberFilter(field_name='setting__region__id', help_text="ID de la région")
    region_name = filters.CharFilter(field_name='setting__region__name', lookup_expr='icontains', help_text="Nom de la région")
    region_code = filters.CharFilter(field_name='setting__region__code', lookup_expr='icontains', help_text="Code de la région")


    # Filtres sur le quota
    quota_exceeded = filters.BooleanFilter(method='filter_quota_exceeded', help_text="Quota dépassé")

    class Meta:
        model = Historical
        fields = []

    def filter_by_period(self, queryset, name, value):
        """Filtrer par période en jours"""
        if value and value > 0:
            start_date = timezone.now() - timedelta(days=value)
            return queryset.filter(call_date__gte=start_date)
        return queryset

    def filter_quota_exceeded(self, queryset, name, value):
        """Filtrer les appels dont le quota est dépassé"""
        if value:
            return queryset.filter(setting__is_quota_exceeded=True)
        return queryset
