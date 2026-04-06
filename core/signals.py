from django.db.models.signals import post_save
from django.dispatch import receiver
from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync
from .models import Historical

@receiver(post_save, sender=Historical)
def notify_call_submission(sender, instance, created, **kwargs):

    if not created:
        return
    
    channel_layer = get_channel_layer()
    campaign_name = instance.campaign_name
    user_name = instance.user.username
    service = instance.user.services if instance.user.services else 'default'

    message = {
        "type": "quota_event",
        "message": f" Appel passé par {user_name} dans la région {instance.setting.region.name} pour la campagne {campaign_name}",
        "region": instance.setting.region.name,
        "campaign": campaign_name,
        "quota_percentage": instance.setting.quota_percentage,
        "is_quota_exceeded": instance.setting.is_quota_exceeded,
        "room": f"chat_{service}",
    }
    async_to_sync(channel_layer.group_send)(f"chat_{service}", message)