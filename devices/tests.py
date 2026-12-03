from io import StringIO
from ipaddress import ip_address

from django.contrib import admin
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse
from django.utils.formats import date_format

from .admin import DeviceAdmin
from .models import Device


class DeviceModelTests(TestCase):
	def setUp(self):
		self.device = Device.objects.create(
			device_id='RTR-001',
			device_name='Core Router',
			device_type=Device.DeviceType.ROUTER,
			ip_address='192.0.2.1',
			location='Server Room',
		)

	def test_defaults_and_created_at(self):
		self.assertEqual(self.device.status, Device.Status.ONLINE)
		self.assertIsNotNone(self.device.created_at)

	def test_device_id_is_unique(self):
		with self.assertRaises(IntegrityError), transaction.atomic():
			Device.objects.create(
				device_id=self.device.device_id,
				device_name='Duplicate',
				device_type=Device.DeviceType.SWITCH,
				ip_address='192.0.2.2',
				location='Office',
			)

	def test_string_representation(self):
		self.assertEqual(str(self.device), 'RTR-001 - Core Router')

	def test_invalid_choices_and_ip_are_rejected_by_validation(self):
		self.device.device_type = 'Invalid'
		self.device.status = 'Unknown'
		self.device.ip_address = 'not-an-ip'
		with self.assertRaises(ValidationError) as error:
			self.device.full_clean()
		self.assertEqual(set(error.exception.message_dict), {'device_type', 'status', 'ip_address'})


class DeviceAdminTests(TestCase):
	def test_device_is_registered_with_expected_configuration(self):
		device_admin = admin.site._registry[Device]
		self.assertIsInstance(device_admin, DeviceAdmin)
		self.assertEqual(device_admin.list_display, (
			'device_id', 'device_name', 'device_type', 'ip_address', 'status', 'location',
		))
		self.assertEqual(device_admin.search_fields, ('device_id', 'device_name', 'ip_address'))
		self.assertEqual(device_admin.list_filter, ('device_type', 'status'))
		self.assertEqual(device_admin.ordering, ('device_id',))

	def test_admin_can_create_update_and_delete_device(self):
		user = get_user_model().objects.create_superuser(username='admin-test')
		self.client.force_login(user)
		data = {
			'device_id': 'SW-001',
			'device_name': 'Office Switch',
			'device_type': Device.DeviceType.SWITCH,
			'ip_address': '192.0.2.10',
			'status': Device.Status.ONLINE,
			'location': 'Office',
		}
		response = self.client.post(reverse('admin:devices_device_add'), data)
		self.assertEqual(response.status_code, 302)
		device = Device.objects.get(device_id='SW-001')
		self.assertEqual(self.client.get(reverse('admin:devices_device_changelist')).status_code, 200)

		data['status'] = Device.Status.OFFLINE
		response = self.client.post(reverse('admin:devices_device_change', args=[device.pk]), data)
		self.assertEqual(response.status_code, 302)
		device.refresh_from_db()
		self.assertEqual(device.status, Device.Status.OFFLINE)

		response = self.client.post(reverse('admin:devices_device_delete', args=[device.pk]), {'post': 'yes'})
		self.assertEqual(response.status_code, 302)
		self.assertFalse(Device.objects.filter(pk=device.pk).exists())


class DeviceFrontendTests(TestCase):
	def setUp(self):
		self.router = Device.objects.create(
			device_id='RTR-001', device_name='Core Router', device_type=Device.DeviceType.ROUTER,
			ip_address='192.0.2.1', status=Device.Status.ONLINE, location='Headquarters',
		)
		self.switch = Device.objects.create(
			device_id='SW-002', device_name='Floor Switch', device_type=Device.DeviceType.SWITCH,
			ip_address='192.0.2.2', status=Device.Status.OFFLINE, location='Headquarters',
		)
		self.server = Device.objects.create(
			device_id='SRV-003', device_name='File Server', device_type=Device.DeviceType.SERVER,
			ip_address='192.0.2.3', status=Device.Status.ONLINE, location='Branch',
		)

	def test_dashboard_counts_distinct_locations(self):
		response = self.client.get(reverse('devices:dashboard'))
		self.assertEqual(response.status_code, 200)
		self.assertEqual(response.context['counts'], {'total': 3, 'online': 2, 'offline': 1, 'locations': 2})
		self.assertContains(response, 'Total devices')

	def test_inventory_displays_device_fields_and_admin_link(self):
		response = self.client.get(reverse('devices:device_list'))
		self.assertEqual(response.status_code, 200)
		for value in ('RTR-001', 'Core Router', 'Router', '192.0.2.1', 'Online', 'Headquarters'):
			self.assertContains(response, value)
		self.assertContains(response, date_format(self.router.created_at, 'M j, Y'))
		self.assertContains(response, reverse('admin:devices_device_add'))
		self.assertEqual(list(response.context['devices']), [self.router, self.server, self.switch])

	def test_search_matches_name_id_ip_and_location_case_insensitively(self):
		for query in ('core', 'rtr-001', '192.0.2.1', 'HEADQUARTERS'):
			with self.subTest(query=query):
				response = self.client.get(reverse('devices:device_list'), {'q': query})
				self.assertIn(self.router, response.context['devices'])
				self.assertNotIn(self.server, response.context['devices'])

	def test_filters_can_be_combined_and_do_not_change_records(self):
		response = self.client.get(reverse('devices:device_list'), {
			'q': 'head', 'device_type': 'Switch', 'status': 'Offline',
		})
		self.assertEqual(list(response.context['devices']), [self.switch])
		self.assertEqual(response.context['search'], 'head')
		self.assertEqual(response.context['selected_type'], 'Switch')
		self.assertEqual(response.context['selected_status'], 'Offline')
		self.assertEqual(Device.objects.count(), 3)
		self.switch.refresh_from_db()
		self.assertEqual(self.switch.status, Device.Status.OFFLINE)

	def test_type_and_status_filters_independently(self):
		response = self.client.get(reverse('devices:device_list'), {'device_type': 'Router'})
		self.assertEqual(list(response.context['devices']), [self.router])
		response = self.client.get(reverse('devices:device_list'), {'status': 'Offline'})
		self.assertEqual(list(response.context['devices']), [self.switch])

	def test_search_input_is_escaped_in_the_form(self):
		response = self.client.get(reverse('devices:device_list'), {'q': '<script>alert(1)</script>'})
		self.assertContains(response, '&lt;script&gt;alert(1)&lt;/script&gt;')
		self.assertNotContains(response, '<script>alert(1)</script>')

	def test_empty_state_and_invalid_filter_values(self):
		response = self.client.get(reverse('devices:device_list'), {'q': 'does-not-exist'})
		self.assertContains(response, 'No devices found.')
		response = self.client.get(reverse('devices:device_list'), {'device_type': 'invalid', 'status': 'invalid'})
		self.assertEqual(len(response.context['devices']), 3)

	def test_empty_inventory(self):
		Device.objects.all().delete()
		response = self.client.get(reverse('devices:device_list'))
		self.assertContains(response, 'No devices found.')
		self.assertContains(response, reverse('admin:devices_device_add'))

	def test_empty_dashboard(self):
		Device.objects.all().delete()
		response = self.client.get(reverse('devices:dashboard'))
		self.assertEqual(response.context['counts'], {'total': 0, 'online': 0, 'offline': 0, 'locations': 0})


class SeedDevicesTests(TestCase):
	def test_seed_counts_validity_and_idempotency(self):
		output = StringIO()
		call_command('seed_devices', stdout=output)
		self.assertIn('Created: 15; existing: 0; current total: 15', output.getvalue())
		self.assertEqual(Device.objects.count(), 15)
		for device_type in Device.DeviceType.values:
			self.assertEqual(Device.objects.filter(device_type=device_type).count(), 5)
		self.assertEqual(Device.objects.filter(status=Device.Status.ONLINE).count(), 11)
		self.assertEqual(Device.objects.filter(status=Device.Status.OFFLINE).count(), 4)
		self.assertEqual(set(Device.objects.values_list('location', flat=True)), {
			'Chennai', 'Bengaluru', 'Hyderabad', 'Coimbatore', 'Mumbai',
		})
		for device in Device.objects.all():
			device.full_clean()
			self.assertTrue(ip_address(device.ip_address).is_private)
		output = StringIO()
		call_command('seed_devices', stdout=output)
		self.assertIn('Created: 0; existing: 15; current total: 15', output.getvalue())
		self.assertEqual(Device.objects.count(), 15)

	def test_existing_matching_and_unrelated_records_are_preserved(self):
		matching = Device.objects.create(
			device_id='NP-RTR-CHN', device_name='Learner Router', device_type=Device.DeviceType.SERVER,
			ip_address='192.168.10.99', status=Device.Status.OFFLINE, location='Learner Site',
		)
		other = Device.objects.create(
			device_id='LEARNER-1', device_name='Learner Switch', device_type=Device.DeviceType.SWITCH,
			ip_address='192.168.10.100', status=Device.Status.ONLINE, location='Learner Site',
		)
		original_matching = Device.objects.values().get(pk=matching.pk)
		original_other = Device.objects.values().get(pk=other.pk)
		output = StringIO()
		call_command('seed_devices', stdout=output)
		self.assertIn('Created: 14; existing: 1; current total: 16', output.getvalue())
		self.assertEqual(Device.objects.values().get(pk=matching.pk), original_matching)
		self.assertEqual(Device.objects.values().get(pk=other.pk), original_other)


class SeededInterfaceTests(TestCase):
	def setUp(self):
		call_command('seed_devices', stdout=StringIO())

	def test_dashboard_and_inventory_with_seed_data(self):
		response = self.client.get(reverse('devices:dashboard'))
		self.assertEqual(response.context['counts'], {'total': 15, 'online': 11, 'offline': 4, 'locations': 5})
		response = self.client.get(reverse('devices:device_list'))
		self.assertEqual(len(response.context['devices']), 15)
		self.assertContains(response, reverse('admin:devices_device_add'))
		response = self.client.get(reverse('devices:device_list'), {
			'q': 'bengaluru', 'device_type': 'Switch', 'status': 'Offline',
		})
		self.assertEqual(list(response.context['devices'].values_list('device_id', flat=True)), ['NP-SW-BLR'])

	def test_admin_search_and_type_status_filters(self):
		user = get_user_model().objects.create_superuser(username='seed-admin-test')
		self.client.force_login(user)
		url = reverse('admin:devices_device_changelist')
		for search in ('NP-SW-BLR', 'Bengaluru Distribution', '10.10.2.2'):
			with self.subTest(search=search):
				response = self.client.get(url, {'q': search})
				self.assertEqual(response.status_code, 200)
				self.assertEqual(list(response.context['cl'].queryset.values_list('device_id', flat=True)), ['NP-SW-BLR'])
		response = self.client.get(url, {'device_type__exact': 'Switch', 'status__exact': 'Offline'})
		self.assertEqual(response.status_code, 200)
		self.assertEqual(list(response.context['cl'].queryset.values_list('device_id', flat=True)), ['NP-SW-BLR'])
