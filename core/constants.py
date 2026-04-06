from django.db import models
from django.utils.translation import gettext_lazy as _
    
    
class RegionChoices(models.TextChoices):
    ADAMAOUA = "CM-AD", _("Adamaoua")
    CENTRE = "CM-CE", _("Centre")
    EST = "CM-ES", _("Est")
    EXTREME_NORD = "CM-EN", _("Extrême-Nord")
    LITTORAL = "CM-LT", _("Littoral")
    NORD = "CM-NO", _("Nord")
    NORD_OUEST = "CM-NW", _("Nord-Ouest")
    OUEST = "CM-OU", _("Ouest")
    SUD = "CM-SU", _("Sud")
    SUD_OUEST = "CM-SW", _("Sud-Ouest")
    
    
    @classmethod
    def has_value(cls, value):
        """Vérifier si une valeur existe dans les choix"""
        return value in cls.values

    @classmethod
    def get_label(cls, code):
        """Retourne le label à partir du code"""
        return dict(cls.choices).get(code)

    @classmethod
    def as_dict(cls):
        """Retourne toutes les régions sous forme de dict code → label"""
        return {code: label for code, label in cls.choices}
    
    @classmethod
    def get_regions_for_api(cls):
        """Retourner les régions formatées pour l'API"""
        return [
            {"code": code, "name": str(label)} 
            for code, label in cls.choices
        ]
    
class StatusChoices(models.TextChoices):
    EN_ATTENTE = "en_attente", "En attente"
    EN_COURS = "en_cours", "En cours"
    TERMINE = "termine", "Terminé"
    ANNULE = "annule", "Annulé"
    
    @classmethod
    def get_active_statuses(cls):
        """Retourner les statuts considérés comme actifs"""
        return [cls.EN_ATTENTE, cls.EN_COURS]
    
    @classmethod
    def get_inactive_statuses(cls):
        """Retourner les statuts considérés comme inactifs"""
        return [cls.TERMINE, cls.ANNULE]


class QuotaTypeChoices(models.TextChoices):
    """
    Périodes de contrôle des quotas
    Utilisées dans le modèle Setting
    """
    DAY = "day", _("Jour")
    WEEK = "week", _("Semaine")
    MONTH = "month", _("Mois")
    YEAR = "year", _("Année")  
    
    @classmethod
    def get_default(cls):
        """Retourner la période par défaut"""
        return cls.DAY


class UserRoleChoices(models.TextChoices):
    """
    Rôles des utilisateurs dans le système
    Pour étendre les permissions si nécessaire
    """
    TELEOPERATEUR = "teleoperateur", _("Téléopérateur")
    MANAGER = "manager", _("Manager")
    ADMIN = "admin", _("Administrateur")


class PriorityChoices(models.TextChoices):
    """
    Niveaux de priorité pour les campagnes
    """
    BASSE = "basse", _("Basse")
    NORMALE = "normale", _("Normale")
    HAUTE = "haute", _("Haute")
    CRITIQUE = "critique", _("Critique")


# Constantes numériques du système
class SystemConstants:
    """
    Constantes numériques et configuration du système
    """
    
    # Seuils d'alerte pour les quotas
    QUOTA_WARNING_THRESHOLD = 80  # Alerte à 80%
    QUOTA_CRITICAL_THRESHOLD = 90  # Critique à 90%
    
    # Limites du système
    MAX_CALLS_PER_USER_PER_HOUR = 100
    MAX_CAMPAIGNS_PER_SERVICE = 50
    MAX_REGIONS_PER_CAMPAIGN = 10
    
    # Durées par défaut (en secondes)
    DEFAULT_SESSION_TIMEOUT = 3600  # 1 heure
    MIN_CALL_DURATION = 10  # 10 secondes minimum
    MAX_CALL_DURATION = 1800  # 30 minutes maximum
    
    # Pagination par défaut
    # DEFAULT_PAGE_SIZE = 20
    # MAX_PAGE_SIZE = 100
    
    # Cache TTL (Time To Live)
    STATS_CACHE_TTL = 300  # 5 minutes pour les statistiques
    QUOTA_CACHE_TTL = 60   # 1 minute pour les quotas
    
    # Formats d'export
    SUPPORTED_EXPORT_FORMATS = ['csv', 'xlsx', 'json']
    
    # Messages système
    QUOTA_EXCEEDED_MESSAGE = "Quota d'appels dépassé pour cette région"
    CAMPAIGN_INACTIVE_MESSAGE = "Cette campagne n'est plus active"
    INVALID_SETTING_MESSAGE = "Configuration non trouvée pour cette campagne et région"


class APIConstants:
    """
    Constantes pour l'API REST
    """
    
    # Codes d'erreur personnalisés
    ERROR_QUOTA_EXCEEDED = "QUOTA_EXCEEDED"
    ERROR_CAMPAIGN_INACTIVE = "CAMPAIGN_INACTIVE"  
    ERROR_INVALID_SETTING = "INVALID_SETTING"
    ERROR_USER_NOT_AUTHORIZED = "USER_NOT_AUTHORIZED"
    
    # Messages de succès
    SUCCESS_CALL_SUBMITTED = "Appel enregistré avec succès"
    SUCCESS_CAMPAIGN_CREATED = "Campagne créée avec succès"
    SUCCESS_SETTING_CREATED = "Configuration créée avec succès"
    
    # Headers personnalisés
    CUSTOM_HEADERS = {
        'X-Quota-Remaining': 'X-Quota-Remaining',
        'X-Quota-Limit': 'X-Quota-Limit',
        'X-Quota-Period': 'X-Quota-Period'
    }


# Configuration des notifications
class NotificationTypes:
    """Types de notifications du système"""
    
    QUOTA_WARNING = "quota_warning"
    QUOTA_CRITICAL = "quota_critical" 
    QUOTA_EXCEEDED = "quota_exceeded"
    CAMPAIGN_STARTED = "campaign_started"
    CAMPAIGN_ENDED = "campaign_ended"
    DAILY_REPORT = "daily_report"
    WEEKLY_REPORT = "weekly_report"


# Messages de notification
NOTIFICATION_MESSAGES = {
    NotificationTypes.QUOTA_WARNING: "Attention: Le quota de la région {region} atteint {percentage}%",
    NotificationTypes.QUOTA_CRITICAL: "Critique: Le quota de la région {region} atteint {percentage}%", 
    NotificationTypes.QUOTA_EXCEEDED: "Quota dépassé pour la région {region}",
    NotificationTypes.CAMPAIGN_STARTED: "La campagne {campaign} a démarré",
    NotificationTypes.CAMPAIGN_ENDED: "La campagne {campaign} s'est terminée",
}


# Configuration des statistiques
class StatsConfig:
    """Configuration des statistiques et rapports"""
    
    # Périodes de reporting
    DAILY_STATS_TIME = "23:59"  # Heure des stats quotidiennes
    WEEKLY_STATS_DAY = 0  # Lundi (0 = lundi)
    MONTHLY_STATS_DAY = 1  # Premier du mois
    
    # Métriques principales
    KEY_METRICS = [
        'total_calls',
        'successful_calls', 
        'quota_usage_percentage',
    ]
    
    # Couleurs pour les graphiques 
    CHART_COLORS = {
        'primary': '#007bff',
        'success': '#28a745',
        'warning': '#ffc107', 
        'danger': '#dc3545',
        'info': '#17a2b8'
    }


# Validation des données
class ValidationRules:
    """Règles de validation des données"""
    
    # Longueurs minimales/maximales
    MIN_SERVICE_NAME_LENGTH = 2
    MAX_SERVICE_NAME_LENGTH = 100
    
    MIN_CAMPAIGN_NAME_LENGTH = 3
    MAX_CAMPAIGN_NAME_LENGTH = 100
    
    MIN_QUOTA_VALUE = 1
    #   MAX_QUOTA_VALUE = 10000
    
    # Patterns regex (si nécessaire)
    PHONE_PATTERN = r'^\+?[1-9]\d{1,14}$'
    USERNAME_PATTERN = r'^[a-zA-Z0-9_]{3,20}$'
    
    # Messages d'erreur de validation
    VALIDATION_MESSAGES = {
        'quota_negative': 'Le quota ne peut pas être négatif',
        'name_too_short': 'Le nom est trop court (minimum {min_length} caractères)',
        'name_too_long': 'Le nom est trop long (maximum {max_length} caractères)',
        'invalid_region': 'Code de région invalide',
        'duplicate_setting': 'Configuration déjà existante pour cette campagne et région'
    }