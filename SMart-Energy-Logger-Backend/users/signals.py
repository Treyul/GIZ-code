from django.db.models.signals import post_save
from django.dispatch import receiver
from .models import User
from utils.notifications import send_welcome_email
import logging

logger = logging.getLogger(__name__)


@receiver(post_save, sender=User)
def user_post_save(sender, instance, created, **kwargs):
    """
    Signal to handle post-save operations for User model.
    """
    if created:
        logger.info(f"New user registered: {instance.email}")
        
        # Send welcome email after verification
        if instance.is_verified:
            try:
                send_welcome_email(instance)
            except Exception as e:
                logger.error(f"Failed to send welcome email: {str(e)}")