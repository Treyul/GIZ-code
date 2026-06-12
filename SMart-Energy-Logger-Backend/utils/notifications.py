from django.core.mail import send_mail, EmailMultiAlternatives
from django.template.loader import render_to_string
from django.conf import settings
import requests
import logging

logger = logging.getLogger(__name__)


def _frontend_url():
    frontend_url = getattr(settings, 'FRONTEND_URL', '').strip().rstrip('/')
    if not frontend_url:
        logger.warning('FRONTEND_URL is not configured; notification links may be invalid')
    return frontend_url


def send_email(subject, to_email, template_name, context):
    """Send HTML email"""
    try:
        html_content = render_to_string(f'email/{template_name}', context)
        
        email = EmailMultiAlternatives(
            subject=subject,
            body='',  # Plain text version can be added here
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=[to_email]
        )
        email.attach_alternative(html_content, "text/html")
        email.send()
        
        logger.info(f"Email sent to {to_email}: {subject}")
        return True
    
    except Exception as e:
        logger.error(f"Failed to send email to {to_email}: {str(e)}")
        return False


def send_sms(phone_number, message):
    """Send SMS using Africa's Talking API"""
    if not settings.SMS_API_KEY or not settings.SMS_USERNAME:
        logger.warning("SMS credentials not configured")
        return False
    
    try:
        url = "https://api.africastalking.com/version1/messaging"
        
        headers = {
            'Accept': 'application/json',
            'Content-Type': 'application/x-www-form-urlencoded',
            'apiKey': settings.SMS_API_KEY
        }
        
        data = {
            'username': settings.SMS_USERNAME,
            'to': phone_number,
            'message': message,
            'from': settings.SMS_SENDER_ID
        }
        
        response = requests.post(url, headers=headers, data=data)
        
        if response.status_code == 201:
            logger.info(f"SMS sent to {phone_number}")
            return True
        else:
            logger.error(f"Failed to send SMS: {response.text}")
            return False
    
    except Exception as e:
        logger.error(f"SMS sending error: {str(e)}")
        return False


def send_welcome_email(user):
    """Send welcome email to new user"""
    context = {
        'user': user,
        'login_url': f"{_frontend_url()}/login"
    }
    
    return send_email(
        subject='Welcome to Smart Energy Logger',
        to_email=user.email,
        template_name='welcome.html',
        context=context
    )


def send_verification_email(user, token):
    """Send email verification link"""
    context = {
        'user': user,
        'verification_url': f"{_frontend_url()}/verify-email?token={token}"
    }
    
    return send_email(
        subject='Verify Your Email Address',
        to_email=user.email,
        template_name='verification.html',
        context=context
    )


def send_password_reset_email(user, token):
    """Send password reset email"""
    context = {
        'user': user,
        'reset_url': f"{_frontend_url()}/reset-password?token={token}"
    }
    
    return send_email(
        subject='Reset Your Password',
        to_email=user.email,
        template_name='password_reset.html',
        context=context
    )


def send_low_credit_alert(user, meter):
    """Send low credit alert"""
    # Send email if enabled
    if user.enable_email_notifications:
        context = {
            'user': user,
            'meter': meter,
            'threshold': user.low_credit_threshold
        }
        
        send_email(
            subject='Low Credit Alert',
            to_email=user.email,
            template_name='low_credit_alert.html',
            context=context
        )
    
    # Send SMS if enabled
    if user.enable_sms_notifications:
        message = (
            f"Low Credit Alert: Your meter {meter.serial_number} balance is "
            f"KES {meter.credit_balance:.2f}. Please recharge to avoid disconnection."
        )
        send_sms(user.phone_number, message)


def send_payment_confirmation(user, payment):
    """Send payment confirmation"""
    # Send email
    if user.enable_email_notifications:
        context = {
            'user': user,
            'payment': payment,
            'meter': payment.meter
        }
        
        send_email(
            subject='Payment Confirmation',
            to_email=user.email,
            template_name='payment_confirmation.html',
            context=context
        )
    
    # Send SMS
    if user.enable_sms_notifications:
        message = (
            f"Payment Confirmed: KES {payment.amount} received for meter "
            f"{payment.meter.serial_number}. New balance: KES {payment.meter.credit_balance:.2f}"
        )
        send_sms(user.phone_number, message)


def send_device_offline_alert(user, meter):
    """Send device offline alert"""
    if user.enable_email_notifications:
        context = {
            'user': user,
            'meter': meter
        }
        
        send_email(
            subject='Device Offline Alert',
            to_email=user.email,
            template_name='device_offline.html',
            context=context
        )
    
    if user.enable_sms_notifications:
        message = (
            f"Alert: Your meter {meter.serial_number} has been offline for more than 15 minutes. "
            f"Please check your device."
        )
        send_sms(user.phone_number, message)


def send_bulk_notification(users, subject, message):
    """Send bulk notification to multiple users"""
    success_count = 0
    
    for user in users:
        if user.enable_email_notifications:
            try:
                send_mail(
                    subject=subject,
                    message=message,
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    recipient_list=[user.email],
                    fail_silently=False
                )
                success_count += 1
            except Exception as e:
                logger.error(f"Failed to send bulk email to {user.email}: {str(e)}")
    
    logger.info(f"Bulk notification sent to {success_count}/{len(users)} users")
    return success_count