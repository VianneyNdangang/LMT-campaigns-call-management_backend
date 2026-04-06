from rest_framework import serializers
from django.utils import timezone
from core.constants import QuotaTypeChoices, RegionChoices
from .models import Service, Campaign, Region, Setting, Historical


class ServiceSerializer(serializers.ModelSerializer):
    """Serializer pour les services téléphoniques""" 
    
    class Meta:
        model = Service
        fields = ['id', 'name', 'type', 'description', 'created']
        extra_kwargs = {'created': {'read_only': True}, 'description': {'required': False}}
   
  
class RegionSerializer(serializers.ModelSerializer):
    """Serializer pour les régions"""
    class Meta:
        model = Region
        fields = ['id', 'name', 'code']
        extra_kwargs = {'code': {'required': True}  }


class CampaignSerializer(serializers.ModelSerializer):
    """Serializer pour les campagnes"""
    
    service_name = serializers.CharField(source='service.name', read_only=True)
    
    class Meta:
        model = Campaign
        fields = ['id', 'name', 'description', 'status', 'is_active', 'service', 'service_name', 'created']
        extra_kwargs = {'created': {'read_only': True},'service': {'required': True}}


class SettingSerializer(serializers.ModelSerializer):
    """Serializer pour les configurations campagne-région"""
    
    campaign_name = serializers.CharField(source='campaign.name', read_only=True)
    region_code = serializers.CharField(source='region.code', read_only=True)
    service_name = serializers.CharField(source='campaign.service.name', read_only=True)
    service_id = serializers.IntegerField(source='campaign.service.id', read_only=True)
    is_active = serializers.BooleanField(source='campaign.is_active', read_only=True)
    call_after = serializers.IntegerField(source='campaign.call_after', read_only=True)
    quota_percentage = serializers.ReadOnlyField()
    is_quota_exceeded = serializers.ReadOnlyField()
    is_quota_critical = serializers.ReadOnlyField()
 
    
    class Meta:
        model = Setting
        fields = [ 'id', 'quota', 'quota_type','service_name', 'service_id', 'campaign', 'campaign_name', 'region', 'region_code', 'is_active',
                  'quota_percentage','is_quota_exceeded','is_quota_critical','created', 'call_after' ]
        extra_kwargs = { 'created': {'read_only': True},'campaign': {'required': True}, 'region': {'required': True} }


class BulkSettingSerializer(serializers.Serializer):
    """Serializer pour créer plusieurs settings en une fois"""
    
    campaign = serializers.PrimaryKeyRelatedField(queryset=Campaign.objects.all())
    regions_data = serializers.ListField(
        child=serializers.DictField(),
        min_length=1
    )
    
    def validate_regions_data(self, value):
        """Valider les données des régions"""
        seen_regions = set()
        
        for entry in value:
            # Vérifier les champs requis
            if 'region_code' not in entry:
                raise serializers.ValidationError("region_code requis")
            if 'quota' not in entry:
                raise serializers.ValidationError("quota requis")
            if 'quota_type' not in entry:
                raise serializers.ValidationError("quota_type requis")
            
            region_code = entry['region_code']
            
            # Vérifier les doublons
            if region_code in seen_regions:
                raise serializers.ValidationError(f"Doublon de région : {region_code}")
            seen_regions.add(region_code)
            
            # Vérifier que le code région est valide
            if not RegionChoices.has_value(region_code):
                raise serializers.ValidationError(f"Code région invalide : {region_code}")
            
            # Vérifier le quota
            quota = entry['quota']
            if not isinstance(quota, int) or quota < 1:
                raise serializers.ValidationError("Le quota doit être un entier positif")
            
            # Vérifier quota_type
            valid_quota_types = [choice[0] for choice in QuotaTypeChoices.choices]
            if entry['quota_type'] not in valid_quota_types:
                raise serializers.ValidationError(f"quota_type invalide : {entry['quota_type']}")
        
        return value
    
    def create(self, validated_data):
        campaign = validated_data['campaign']
        regions_data = validated_data['regions_data']
        
        updated_settings = []

        for entry in regions_data:
            region_code = entry['region_code']
            
            # Récupérer la région existante
            try:
                region = Region.objects.get(code=region_code)
            except Region.DoesNotExist:
                region = Region.objects.create(
                    code=region_code,
                    name=RegionChoices.get_label(region_code)
                )
            
            # Rechercher le Setting existant
            try:
                setting = Setting.objects.get(campaign=campaign, region=region)
                # Mise à jour manuelle
                #setting.reference = validated_data.get('name', f"{campaign.name} - {region.name}")
                setting.quota = entry['quota']
                setting.quota_type = entry['quota_type']
                setting.deleted = False
                setting.save()
            except Setting.DoesNotExist:
                # Création si un Setting existant
                setting = Setting.objects.create(
                    #id=entry.get('name', f"{campaign.name} - {region.name}"),
                    campaign=campaign,
                    region=region,
                    quota=entry['quota'],
                    quota_type=entry['quota_type']
                )
            
            updated_settings.append(setting)
        
        return updated_settings
    

class HistoricalSerializer(serializers.ModelSerializer):
    """Serializer pour l'historique des appels"""
    # Informations liées
    username = serializers.CharField(source='user.username', read_only=True)
    service_name = serializers.ReadOnlyField()
    campaign_name = serializers.ReadOnlyField()
    region_code = serializers.ReadOnlyField(source="region.code")
    
    # Informations sur le setting
    quota = serializers.IntegerField(source='setting.quota', read_only=True)
    
    class Meta:
        model = Historical
        fields = ['id', 'call_date', 'username','service_name', 'campaign_name', 'region_code', 'quota', 'call_before', 'call_after', 'quota_before', 'quota_after']
        extra_kwargs = {
            'call_date': {'read_only': True},
            'user': {'write_only': True},
            'setting': {'write_only': True},
            'call_before': {'read_only': True},
            'call_after': {'read_only': True}, 
            'quota_before': {'read_only': True},
            'quota_after': {'read_only': True},
        }


class CallSubmissionSerializer(serializers.Serializer):
    """
    Serializer pour la soumission d'appel par un téléopérateur
    Utilisé quand l'utilisateur clique sur "Valider"
    """
    service_id = serializers.IntegerField(required=True)
    campaign_id = serializers.IntegerField(required=True)
    region_code = serializers.CharField(required=True)
    
    def validate(self, data):
        """Validation croisée des données"""
        try:
            # Vérifier que le service existe
            service = Service.objects.get(
                id=data['service_id'], 
                deleted=False
            )
         
            # Vérifier que la campagne existe et appartient au service
            campaign = Campaign.objects.get(
                id=data['campaign_id'],
                service=service,
                deleted=False,
                is_active=True
            )
            
            # Vérifier que la région existe
            region = Region.objects.get(code=data['region_code'])
            
            # Vérifier que le setting existe
            setting = Setting.objects.get(
                campaign=campaign,
                region=region,
                deleted=False
            )

            # Vérifier que le quota n'est pas dépassé
            current_calls = setting.get_current_calls_count()
            if current_calls >= setting.quota:
                raise serializers.ValidationError(
                    f"Quota atteint pour la région {region.name}. "
                    f"Appels actuels: {current_calls}/{setting.quota}"
                )
            
            # Ajouter les objets validés aux données
            data['service'] = service
            data['campaign'] = campaign
            data['region'] = region
            data['setting'] = setting
            
        except Service.DoesNotExist:
            raise serializers.ValidationError("Service invalide")
        except Campaign.DoesNotExist:
            raise serializers.ValidationError("Campagne invalide ou inactive")
        except Region.DoesNotExist:
            raise serializers.ValidationError("Région invalide")
        except Setting.DoesNotExist:
            raise serializers.ValidationError(
                "Configuration non trouvée pour cette campagne et région"
            )
        
        return data
    
    def create(self, validated_data):
        """Créer un enregistrement d'appel"""
        user = self.context['request'].user
        setting = validated_data['setting']
        
        # Créer l'enregistrement dans Historical
        historical = Historical.objects.create(
            user=user,
            setting=setting,
            ip_address=self.get_client_ip(),
        )
        
        return historical
    
    def get_client_ip(self):
        """Récupérer l'IP du client"""
        request = self.context.get('request')
        if not request:
            return None
            
        return request.headers.get('X-Real-IP', request.META.get('REMOTE_ADDR', None))


class StatisticsSerializer(serializers.Serializer):
    """Serializer pour les statistiques générales du système"""
    
    global_stats = serializers.SerializerMethodField()
    top_services = serializers.SerializerMethodField()
    top_regions = serializers.SerializerMethodField()
    daily_trend = serializers.SerializerMethodField()
    
    def get_global_stats(self, obj):
        """Statistiques globales du système"""
        today = timezone.now().date()
        
        return {
            'total_calls_today': Historical.objects.filter(
                call_date__date=today
            ).count(),
            
            'active_campaigns': Campaign.objects.filter(
                deleted=False,
                is_active=True
            ).count(),
            'critical_quotas': Setting.objects.filter(
                deleted=False
            ).count()  
        }
    
    def get_top_services(self, obj):
        """Top 5 des services par nombre d'appels"""
        from django.db.models import Count
        
        return list(Historical.objects.filter(
        ).values(
            'setting__campaign__service__name'
        ).annotate(
            call_count=Count('id')
        ).order_by('-call_count')[:20])
    
    def get_top_regions(self, obj):
        """Top 5 des régions par nombre d'appels"""
        from django.db.models import Count
        
        return list(Historical.objects.filter(
        ).values(
            'setting__region__name'
        ).annotate(
            call_count=Count('id')
        ).order_by('-call_count')[:20])
    
    def get_daily_trend(self, obj):
        """Tendance des appels des 7 derniers jours"""
        from django.db.models import Count
        from datetime import timedelta
        
        end_date = timezone.now().date()
        start_date = end_date - timedelta(days=6)
        
        daily_data = []
        current_date = start_date
        
        while current_date <= end_date:
            day_calls = Historical.objects.filter(
                call_date__date=current_date,
            ).count()
            
            daily_data.append({
                'date': current_date.strftime('%Y-%m-%d'),
                'calls': day_calls
            })
            
            current_date += timedelta(days=1)
        
        return daily_data