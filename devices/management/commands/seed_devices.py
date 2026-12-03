from django.core.management.base import BaseCommand
from django.db import transaction

from devices.models import Device


DEVICES = (
    ('NP-RTR-CHN', 'Chennai Core Router', Device.DeviceType.ROUTER, '10.10.1.1', Device.Status.ONLINE, 'Chennai'),
    ('NP-SW-CHN', 'Chennai Access Switch', Device.DeviceType.SWITCH, '10.10.1.2', Device.Status.ONLINE, 'Chennai'),
    ('NP-SRV-CHN', 'Chennai Application Server', Device.DeviceType.SERVER, '10.10.1.3', Device.Status.ONLINE, 'Chennai'),
    ('NP-RTR-BLR', 'Bengaluru Edge Router', Device.DeviceType.ROUTER, '10.10.2.1', Device.Status.ONLINE, 'Bengaluru'),
    ('NP-SW-BLR', 'Bengaluru Distribution Switch', Device.DeviceType.SWITCH, '10.10.2.2', Device.Status.OFFLINE, 'Bengaluru'),
    ('NP-SRV-BLR', 'Bengaluru Database Server', Device.DeviceType.SERVER, '10.10.2.3', Device.Status.ONLINE, 'Bengaluru'),
    ('NP-RTR-HYD', 'Hyderabad Branch Router', Device.DeviceType.ROUTER, '10.10.3.1', Device.Status.ONLINE, 'Hyderabad'),
    ('NP-SW-HYD', 'Hyderabad Access Switch', Device.DeviceType.SWITCH, '10.10.3.2', Device.Status.ONLINE, 'Hyderabad'),
    ('NP-SRV-HYD', 'Hyderabad Backup Server', Device.DeviceType.SERVER, '10.10.3.3', Device.Status.OFFLINE, 'Hyderabad'),
    ('NP-RTR-CBE', 'Coimbatore Branch Router', Device.DeviceType.ROUTER, '10.10.4.1', Device.Status.OFFLINE, 'Coimbatore'),
    ('NP-SW-CBE', 'Coimbatore Access Switch', Device.DeviceType.SWITCH, '10.10.4.2', Device.Status.ONLINE, 'Coimbatore'),
    ('NP-SRV-CBE', 'Coimbatore File Server', Device.DeviceType.SERVER, '10.10.4.3', Device.Status.ONLINE, 'Coimbatore'),
    ('NP-RTR-MUM', 'Mumbai Core Router', Device.DeviceType.ROUTER, '10.10.5.1', Device.Status.ONLINE, 'Mumbai'),
    ('NP-SW-MUM', 'Mumbai Distribution Switch', Device.DeviceType.SWITCH, '10.10.5.2', Device.Status.ONLINE, 'Mumbai'),
    ('NP-SRV-MUM', 'Mumbai Monitoring Server', Device.DeviceType.SERVER, '10.10.5.3', Device.Status.OFFLINE, 'Mumbai'),
)


class Command(BaseCommand):
    help = 'Add predefined NetPulse devices without changing existing records.'

    def handle(self, *args, **options):
        created_count = 0
        with transaction.atomic():
            for device_id, name, device_type, ip_address, status, location in DEVICES:
                _, created = Device.objects.get_or_create(
                    device_id=device_id,
                    defaults={
                        'device_name': name,
                        'device_type': device_type,
                        'ip_address': ip_address,
                        'status': status,
                        'location': location,
                    },
                )
                created_count += int(created)
            total_count = Device.objects.count()

        self.stdout.write(f'Created: {created_count}; existing: {len(DEVICES) - created_count}; current total: {total_count}')