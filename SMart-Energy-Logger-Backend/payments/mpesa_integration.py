import requests
import base64
from datetime import datetime
from django.conf import settings
from urllib.parse import urlparse
import logging

logger = logging.getLogger(__name__)


def validate_mpesa_callback_url(callback_url):
    """Validate callback URL for Daraja STK push requirements."""
    if not callback_url:
        return False, 'MPESA_CALLBACK_URL is required'

    try:
        parsed = urlparse(callback_url)
    except Exception:
        return False, 'MPESA_CALLBACK_URL is invalid'

    if parsed.scheme != 'https':
        return False, 'MPESA_CALLBACK_URL must use HTTPS'

    if not parsed.netloc:
        return False, 'MPESA_CALLBACK_URL host is missing'

    hostname = (parsed.hostname or '').lower()
    if hostname in {'localhost', '127.0.0.1', '0.0.0.0'}:
        return False, 'MPESA_CALLBACK_URL must be publicly reachable (not localhost)'

    return True, None


def get_mpesa_access_token():
    """Get M-Pesa access token"""
    if settings.MPESA_ENVIRONMENT == 'sandbox':
        url = 'https://sandbox.safaricom.co.ke/oauth/v1/generate?grant_type=client_credentials'
    else:
        url = 'https://api.safaricom.co.ke/oauth/v1/generate?grant_type=client_credentials'
    
    try:
        response = requests.get(
            url,
            auth=(settings.MPESA_CONSUMER_KEY, settings.MPESA_CONSUMER_SECRET)
        )
        
        if response.status_code == 200:
            return response.json().get('access_token')
        else:
            logger.error(f"Failed to get access token: {response.text}")
            return None
    
    except Exception as e:
        logger.error(f"Error getting access token: {str(e)}")
        return None


def initiate_mpesa_payment(phone_number, amount, reference):
    """Initiate STK Push payment"""
    callback_valid, callback_error = validate_mpesa_callback_url(settings.MPESA_CALLBACK_URL)
    if not callback_valid:
        return {'success': False, 'error': callback_error}

    access_token = get_mpesa_access_token()
    
    if not access_token:
        return {'success': False, 'error': 'Failed to get access token'}
    
    if settings.MPESA_ENVIRONMENT == 'sandbox':
        url = 'https://sandbox.safaricom.co.ke/mpesa/stkpush/v1/processrequest'
    else:
        url = 'https://api.safaricom.co.ke/mpesa/stkpush/v1/processrequest'
    
    timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
    password = base64.b64encode(
        f"{settings.MPESA_SHORTCODE}{settings.MPESA_PASSKEY}{timestamp}".encode()
    ).decode('utf-8')
    
    headers = {
        'Authorization': f'Bearer {access_token}',
        'Content-Type': 'application/json'
    }
    
    payload = {
        'BusinessShortCode': settings.MPESA_SHORTCODE,
        'Password': password,
        'Timestamp': timestamp,
        'TransactionType': 'CustomerPayBillOnline',
        'Amount': int(amount),
        'PartyA': phone_number,
        'PartyB': settings.MPESA_SHORTCODE,
        'PhoneNumber': phone_number,
        'CallBackURL': settings.MPESA_CALLBACK_URL,
        'AccountReference': reference,
        'TransactionDesc': f'Energy credit purchase - {reference}'
    }
    
    try:
        response = requests.post(url, json=payload, headers=headers)
        
        if response.status_code == 200:
            result = response.json()
            if result.get('ResponseCode') == '0':
                return {
                    'success': True,
                    'checkout_request_id': result.get('CheckoutRequestID'),
                    'merchant_request_id': result.get('MerchantRequestID')
                }
            else:
                return {
                    'success': False,
                    'error': result.get('ResponseDescription', 'Payment initiation failed')
                }
        else:
            error_message = 'M-Pesa API error'
            request_id = None

            try:
                error_payload = response.json()
                error_message = error_payload.get('errorMessage') or error_payload.get('ResponseDescription') or error_message
                request_id = error_payload.get('requestId')
            except ValueError:
                pass

            logger.error(f"M-Pesa API error: {response.text}")
            if request_id:
                return {
                    'success': False,
                    'error': f"{error_message} (requestId: {request_id})"
                }
            return {'success': False, 'error': error_message}
    
    except Exception as e:
        logger.error(f"Error initiating payment: {str(e)}")
        return {'success': False, 'error': str(e)}


def query_mpesa_payment(checkout_request_id):
    """Query payment status"""
    access_token = get_mpesa_access_token()
    
    if not access_token:
        return {'success': False, 'error': 'Failed to get access token'}
    
    if settings.MPESA_ENVIRONMENT == 'sandbox':
        url = 'https://sandbox.safaricom.co.ke/mpesa/stkpushquery/v1/query'
    else:
        url = 'https://api.safaricom.co.ke/mpesa/stkpushquery/v1/query'
    
    timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
    password = base64.b64encode(
        f"{settings.MPESA_SHORTCODE}{settings.MPESA_PASSKEY}{timestamp}".encode()
    ).decode('utf-8')
    
    headers = {
        'Authorization': f'Bearer {access_token}',
        'Content-Type': 'application/json'
    }
    
    payload = {
        'BusinessShortCode': settings.MPESA_SHORTCODE,
        'Password': password,
        'Timestamp': timestamp,
        'CheckoutRequestID': checkout_request_id
    }
    
    try:
        response = requests.post(url, json=payload, headers=headers)
        
        if response.status_code == 200:
            result = response.json()
            return {
                'success': True,
                'result_code': result.get('ResultCode'),
                'result_desc': result.get('ResultDesc')
            }
        else:
            return {'success': False, 'error': 'Query failed'}
    
    except Exception as e:
        logger.error(f"Error querying payment: {str(e)}")
        return {'success': False, 'error': str(e)}