from django.core.management.base import BaseCommand
from telemetry.mqtt_client import mqtt_client
import signal
import sys


class Command(BaseCommand):
    help = 'Start MQTT listener for telemetry data'
    
    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS('Starting MQTT listener...'))
        
        # Handle graceful shutdown
        def signal_handler(sig, frame):
            self.stdout.write(self.style.WARNING('\nShutting down MQTT listener...'))
            mqtt_client.disconnect()
            sys.exit(0)
        
        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)
        
        # Connect to MQTT broker
        mqtt_client.connect()
        
        self.stdout.write(self.style.SUCCESS('MQTT listener started successfully'))
        self.stdout.write('Press Ctrl+C to stop')
        
        # Keep the script running
        signal.pause()