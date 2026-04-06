import calendar
from datetime import timedelta
from django.utils import timezone
from django.contrib.auth.models import User
from django.db import models
from django.conf import settings
from core.constants import  QuotaTypeChoices, RegionChoices, StatusChoices
from django.core.exceptions import ValidationError
from django.db.models import Count


class Service(models.Model):
    """
    Modèle représentant les services  (Orange, VEO, etc.)
    Chaque service peut avoir plusieurs campagnes
    """
    id = models.BigAutoField(primary_key=True)
    name = models.CharField(max_length=100, null=False, blank=False, db_column='name')
    type = models.CharField(max_length=100, null=False, blank=False, db_column='type')
    description = models.TextField(max_length=255, null=True, blank=True, db_column='description')
    created = models.DateTimeField(default=timezone.now, db_column='created')
    updated = models.DateTimeField(auto_now=True, db_column='updated', null=True, blank=True)
    deleted = models.BooleanField(default=False, db_column='deleted')
    
    class Meta:
        db_table = 'service'  
        ordering = ['-created']
        
    def __str__(self):
        return f"{self.name} ({self.type})"

        
class Region(models.Model):
    """
    Modèle représentant les régions géographiques du Cameroun
    Utilisé pour segmenter les campagnes par zone
    """
    id = models.BigAutoField(primary_key=True)
    code = models.CharField(max_length=10, unique=True)
    name = models.CharField(max_length=30, choices=RegionChoices.choices, null=False, blank=False, default=RegionChoices.CENTRE, unique=True)
    
    class Meta:
        db_table = 'region'
        ordering = ['name']
        
    def __str__(self):
        return self.name
    
    
class Campaign(models.Model):
    """
    Modèle représentant une campagne d'appels
    Chaque campagne est rattachée à un service et peut couvrir plusieurs régions
    """
    id = models.BigAutoField(primary_key=True)
    name = models.CharField(max_length=100, blank=False, null=False)
    description = models.TextField(max_length=255, null=True, blank=True)
    is_active = models.BooleanField(default=True)
    status = models.CharField(max_length=50, choices=StatusChoices.choices, default=StatusChoices.EN_ATTENTE, null=False, blank=False)
    service = models.ForeignKey(Service, on_delete=models.CASCADE, related_name='campaigns', null=True, blank=True)
    created = models.DateTimeField(default=timezone.now)
    updated = models.DateTimeField(auto_now=True, null=True, blank=True)
    deleted = models.BooleanField(default= False)
    
    class Meta:
        db_table = 'campaign'
        ordering = ["-created"]
        
    def get_total_quota(self):
        """Retourne le quota total de tous les settings de cette campagne"""
        return self.settings.filter(deleted=False).aggregate(
            total=models.Sum('quota'))['total'] or 0
    
    def get_total_calls(self):
        """Retourne le total des appels effectués pour cette campagne"""
        return Historical.objects.filter(
            setting__campaign=self,
            setting__deleted=False
        ).count()
    
    def __str__(self):
        return f"{self.name} ({self.service.name})"


class Setting(models.Model):
    """
    Modèle représentant la configuration d'une campagne pour une région spécifique
    Défini les quotas d'appels et la période de contrôle
    """
    id = models.BigAutoField(primary_key=True)
    quota = models.PositiveIntegerField(null=False, blank=False, help_text="Nombre maximum d'appels autorisés")
    call_after = models.PositiveIntegerField(null=False, blank=False, default=0)
    quota_type = models.CharField(max_length=15, choices=QuotaTypeChoices.choices, blank=False, null=False, default='day')   
    campaign = models.ForeignKey(Campaign, on_delete=models.CASCADE, related_name='settings', null=False)
    region = models.ForeignKey(Region, on_delete=models.CASCADE, null=False)
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)
    deleted = models.BooleanField(default=False)
    
    class Meta:
        ordering = ["-created"] 
        db_table = 'setting'
        unique_together = ['campaign', 'region']
        
    def clean(self):
        """Validation des données du modèle"""
        if self.quota < 0:
            raise ValidationError("Le quota ne peut pas être négatif.")
            
    def get_time_range(self):
        """
        Retourne l'intervalle de temps selon quota_type
        Utilisé pour filtrer les appels dans la période active
        """
        now = timezone.now()
        
        if self.quota_type == 'day':
            start = now.replace(hour=0, minute=0, second=0, microsecond=0)
            end = now.replace(hour=23, minute=59, second=59, microsecond=999999)
        
        elif self.quota_type == 'week':
            # Calcul du début de la semaine (lundi)
            days_since_monday = now.weekday()
            start = (now - timedelta(days=days_since_monday)).replace(
                hour=0, minute=0, second=0, microsecond=0)
            end = (start + timedelta(days=6)).replace(
                hour=23, minute=59, second=59, microsecond=999999)
        
        elif self.quota_type == 'month':
            # Premier jour du mois
            start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
            # Dernier jour du mois
            last_day = calendar.monthrange(now.year, now.month)[1]
            end = now.replace(day=last_day, hour=23, minute=59, second=59, microsecond=999999)
        
        else:
            # Par défaut, jour courant
            start = now.replace(hour=0, minute=0, second=0, microsecond=0)
            end = now.replace(hour=23, minute=59, second=59, microsecond=999999)
            
        return start, end
    
    def get_current_calls_count(self):
        """
        Méthode optimisée pour obtenir le nombre d'appels actuels
        Utilisée pour le calcul de progression dans Historical.save()
        """
        start_time, end_time = self.get_time_range()
        return Historical.objects.filter(
            setting=self,
            call_date__range=(start_time, end_time)
        ).count()
        
    @property
    def current_calls(self):
        """
        Retourne le nombre d'appels validés dans l'intervalle de temps défini
        Compte tous les appels de tous les utilisateurs pour ce setting
        """
        start_time, end_time = self.get_time_range()
        last_call = self.call_logs.filter(
            call_date__range=(start_time, end_time)
        ).order_by('-call_date').first()
        
        if last_call and hasattr(last_call, 'call_after') and last_call.call_after > 0:
            return last_call.call_after
        
        return self.get_current_calls_count()
    
    @property
    def remaining_quota(self):
        """Calcule le quota restant"""
        start_time, end_time = self.get_time_range()
        last_call = self.call_logs.filter(
            call_date__range=(start_time, end_time)
        ).order_by('-call_date').first()
        
        if last_call and hasattr(last_call, 'quota_after'):
            return last_call.quota_after
        
        # Fallback sur le calcul traditionnel
        return max(0, self.quota - self.current_calls)
    
    @property
    def quota_percentage(self):
        """Calcule le pourcentage du quota utilisé"""
        if self.quota == 0:
            return 0
        return round((self.current_calls / self.quota) * 100, 2)
    
    def save(self, *args, **kwargs):
        """Override save pour vérifier le quota avant enregistrement"""
        if not self.pk:  # Nouvelle création seulement
            # Obtenir le nombre d'appels actuels pour ce setting dans la période
            current_calls_count = self.setting.get_current_calls_count()
            
            # Valeurs après l'appel (cet appel inclus)
            self.call_after = current_calls_count + 1
            self.quota_after = max(0, self.setting.quota - (current_calls_count + 1))
        super().save(*args, **kwargs)
    
    @property
    def is_quota_exceeded(self):
        """Vérifie si le quota est dépassé"""
        return self.remaining_quota ==0
    
    @property
    def is_quota_critical(self):
        """Vérifie si le quota est critique (<= 50%)"""
        return self.quota_percentage <= 50
    
    def can_accept_call(self):
        """Vérifie si ce setting peut encore accepter des appels"""
        return (self.campaign.is_active and 
                not self.deleted and 
                not self.is_quota_exceeded)
        
    def __str__(self):
        return f"{self.campaign.name} - {self.region.code} ({self.quota_type})"
    
   
class Historical(models.Model):
    """
    Modèle pour enregistrer chaque interaction d'appel des téléopérateurs.Centralise toutes les statistiques du système
    Note: Tous les appels enregistrés sont considérés comme réussis (OK) seuls les appels réussis sont enregistrés
    """ 
    id = models.BigAutoField(primary_key=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='call_history')
    setting = models.ForeignKey(Setting, on_delete=models.CASCADE, related_name='call_logs')
    call_before = models.PositiveIntegerField(default=0, help_text="Nombre d'appels avant cet enregistrement dans la période")
    call_after = models.PositiveIntegerField(default=0, help_text="Nombre d'appels après cet enregistrement dans la période" )
    quota_before = models.PositiveIntegerField(default=0,help_text="Quota restant avant cet appel")
    quota_after = models.PositiveIntegerField(default=0, help_text="Quota restant après cet appel")   
    call_date = models.DateTimeField(auto_now_add=True,help_text="Date et heure de l'enregistrement de l'appel")
    ip_address = models.GenericIPAddressField(null=True, blank=True, help_text="Adresse IP du téléopérateur")
    
    class Meta:
        db_table = 'historical'
        ordering = ["-id"]
        indexes = [
            models.Index(fields=['user', 'call_date']),
            models.Index(fields=['setting', 'call_date']),
            models.Index(fields=['call_date']),  
        ]
    
    def clean(self):
        """Validation avant sauvegarde"""
        if not self.setting.can_accept_call():
            raise ValidationError("Ce setting ne peut plus accepter d'appels")
    
    def save(self, *args, **kwargs):
        """Override save pour vérifier le quota avant enregistrement"""
        if not self.pk:  # Nouvelle création seulement
            # Obtenir le nombre d'appels actuels pour ce setting dans la période
            current_calls_count = self.setting.get_current_calls_count()
            
            # Vérifier que le quota n'est pas dépassé
            if current_calls_count >= self.setting.quota:
                raise ValidationError(f"Le quota est atteint pour la région {self.setting.region.name}")
            
            # Calculer les valeurs avant et après l'appel
            self.call_before = current_calls_count
            self.quota_before = max(0, self.setting.quota - current_calls_count)
            
            # Valeurs après l'appel (cet appel inclus)
            self.call_after = current_calls_count + 1
            self.quota_after = max(0, self.setting.quota - (current_calls_count + 1))
        super().save(*args, **kwargs)
    
    @property
    def service_name(self):
        """Nom du service associé"""
        return self.setting.campaign.service.name
    
    @property
    def campaign_name(self):
        """Nom de la campagne associée"""
        return self.setting.campaign.name
    
    @property
    def region(self):
        """Nom de la région associée"""
        return self.setting.region
    
    @property
    def __str__(self):
        return f"{self.user.username} - {self.setting} @ {self.call_date.strftime('%Y-%m-%d %H:%M')}"


# ===== VUES STATISTIQUES =====
class CallStatsMixin:
    """Mixin pour ajouter des méthodes statistiques aux modèles"""
    
    @classmethod
    def get_daily_stats(cls, date=None):
        """Statistiques quotidiennes"""
        if date is None:
            date = timezone.now().date()
        
        total_calls = Historical.objects.filter(call_date__date=date).count()
        
        return {
            'total_calls': total_calls,
        }
    
    @classmethod
    def get_user_stats(cls, user, period_days=30):
        """Statistiques d'un utilisateur sur une période """
        start_date = timezone.now() - timedelta(days=period_days)
        
        total_calls = Historical.objects.filter(
            user=user,
            call_date__gte=start_date
        ).count()
        
        services_count = Historical.objects.filter(
            user=user,
            call_date__gte=start_date
        ).values('setting__campaign__service').distinct().count()
        
        regions_count = Historical.objects.filter(
            user=user,
            call_date__gte=start_date
        ).values('setting__region').distinct().count()
        
        return {
            'total_calls': total_calls,
            'services_count': services_count,
            'regions_count': regions_count
        }
    
    @classmethod
    def get_service_stats(cls, service, period_days=30):
        """Statistiques d'un service sur une période """
        start_date = timezone.now() - timedelta(days=period_days)
        
        total_calls = Historical.objects.filter(
            setting__campaign__service=service,
            call_date__gte=start_date
        ).count()
        
        active_regions = Historical.objects.filter(
            setting__campaign__service=service,
            call_date__gte=start_date
        ).values('setting__region').distinct().count()
        
        return {
            'total_calls': total_calls,
            'active_regions': active_regions
        }


# Application du mixin aux modèles
Service.__bases__ += (CallStatsMixin,)
Historical.__bases__ += (CallStatsMixin,)