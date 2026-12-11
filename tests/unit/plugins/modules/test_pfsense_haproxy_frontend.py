# Copyright: (c) 2026, Orion Poplawski <orion@nwra.com>
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

from __future__ import absolute_import, division, print_function

__metaclass__ = type

from io import StringIO
from unittest.mock import Mock, patch
from xml.etree.ElementTree import fromstring

from ansible_collections.community.internal_test_tools.tests.unit.plugins.modules.utils import (
    AnsibleExitJson,
    AnsibleFailJson,
    ModuleTestCase,
    set_module_args,
)
from ansible_collections.pfsensible.core.plugins.module_utils import module_base
from ansible_collections.pfsensible.core.plugins.module_utils.pfsense import PFSenseModule
from ansible_collections.pfsensible.haproxy.plugins.modules import pfsense_haproxy_frontend, pfsense_haproxy_frontend_server


class TestHaproxyFrontend(ModuleTestCase):
    def setUp(self):
        super().setUp()
        self.config = object.__new__(PFSenseModule)
        self.config.root = fromstring("""
<pfsense>
  <cert><descr>Example's certificate</descr><refid>example-cert</refid></cert>
  <installedpackages>
    <haproxy>
      <ha_pools><item><name>app</name></item></ha_pools>
      <ha_backends>
        <item>
          <name>public</name><descr>Public frontend</descr><status>active</status>
          <type>http</type><httpclose>http-keep-alive</httpclose><max_connections>100</max_connections>
          <a_actionitems>
            <item><action>use_backend</action><use_backendbackend>app</use_backendbackend></item>
            <item><action>http-request_redirect</action><http-request_redirectrule>scheme https</http-request_redirectrule><acl>specific</acl></item>
          </a_actionitems>
          <a_extaddr>
            <item><extaddr>wan_ipv4</extaddr><extaddr_port>443</extaddr_port><extaddr_ssl>yes</extaddr_ssl><extaddr_advanced>accept-proxy</extaddr_advanced></item>
          </a_extaddr>
        </item>
      </ha_backends>
    </haproxy>
  </installedpackages>
</pfsense>
""")
        self.config.debug = StringIO()
        self.config.write_config = Mock()
        self.config.phpshell = Mock(return_value=(0, '', ''))
        helper = patch.object(module_base, 'PFSenseModule', return_value=self.config)
        helper.start()
        self.addCleanup(helper.stop)
        self.haproxy = self.config.root.find('installedpackages/haproxy')
        self.public = self.haproxy.find('ha_backends/item')

    def run_module(self, module, failed=False, **params):
        with set_module_args(params):
            with self.assertRaises(AnsibleFailJson if failed else AnsibleExitJson) as result:
                module.main()
        return result.exception.args[0]

    def test_frontend_create_and_delete_with_only_name(self):
        args = dict(name='new', desc='New frontend', status='disabled')
        self.haproxy.remove(self.haproxy.find('ha_backends'))
        result = self.run_module(pfsense_haproxy_frontend, **args)
        self.assertTrue(result['changed'])
        self.assertEqual(result['diff']['after'], {
            'name': 'new', 'descr': 'New frontend', 'status': 'disabled',
            'type': 'http', 'httpclose': 'http-keep-alive', 'max_connections': '100',
        })
        self.assertEqual(self.haproxy.findtext('ha_backends/item/max_connections'), '100')
        self.assertFalse(self.run_module(pfsense_haproxy_frontend, **args)['changed'])
        self.assertTrue(self.run_module(pfsense_haproxy_frontend, name='new', state='absent')['changed'])
        self.assertFalse(self.run_module(pfsense_haproxy_frontend, name='new', state='absent')['changed'])
        self.assertIsNone(self.haproxy.find('ha_backends/item'))

    def test_frontend_redirect_preserves_other_actions_and_listeners(self):
        args = dict(name='public')
        original = self.public.findall('a_actionitems/item')
        self.assertTrue(self.run_module(pfsense_haproxy_frontend, addhttp_https_redirect=True, **args)['changed'])
        self.assertEqual(len(self.public.findall('a_actionitems/item')), 3)
        self.assertFalse(self.run_module(pfsense_haproxy_frontend, addhttp_https_redirect=True, **args)['changed'])
        self.assertFalse(self.run_module(pfsense_haproxy_frontend, **args)['changed'])
        result = self.run_module(pfsense_haproxy_frontend, addhttp_https_redirect=False, **args)
        self.assertEqual(result['commands'], ["update haproxy_frontend 'public' set addhttp_https_redirect=False"])
        self.assertEqual(self.public.findall('a_actionitems/item'), original)
        self.assertEqual(self.public.findtext('a_extaddr/item/extaddr_advanced'), 'accept-proxy')

    def test_frontend_resolves_cert_description(self):
        args = dict(name='public', desc='Public frontend', status='active', backend_serverpool='app')
        result = self.run_module(pfsense_haproxy_frontend, ssloffloadcert="Example's certificate", ssloffloadacl_an=True, **args)
        self.assertEqual(result['diff']['after']['ssloffloadcert'], 'example-cert')
        self.assertEqual(self.public.findtext('ssloffloadacl_an'), 'yes')
        self.assertIsNone(self.public.find('ssloffloadcert_type_search'))
        self.assertFalse(self.run_module(pfsense_haproxy_frontend, ssloffloadcert='example-cert', ssloffloadcert_type_search='refid', **args)['changed'])

    def test_frontend_requires_description_and_status_only_when_creating(self):
        result = self.run_module(pfsense_haproxy_frontend, failed=True, name='new')
        self.assertIn('status, desc', result['msg'])
        self.assertIsNone(self.haproxy.find("ha_backends/item[name='new']"))
        self.config.write_config.assert_not_called()

    def test_frontend_partial_update_preserves_omitted_settings(self):
        self.public.find('type').text = 'tcp'
        self.public.find('httpclose').text = 'http-server-close'
        self.public.find('max_connections').text = '250'
        self.config.copy_dict_to_element({'ssloffloadacl_an': 'yes', 'ssloffloadcert': 'example-cert', 'backend_serverpool': 'app'}, self.public)
        self.assertFalse(self.run_module(pfsense_haproxy_frontend, name='public')['changed'])
        self.config.write_config.assert_not_called()
        self.config.phpshell.assert_not_called()

        result = self.run_module(pfsense_haproxy_frontend, name='public', desc='')
        self.assertEqual(result['diff']['after'], dict(result['diff']['before'], descr=''))
        self.assertEqual(result['commands'], ["update haproxy_frontend 'public' set desc=''"])
        self.assertFalse(self.run_module(pfsense_haproxy_frontend, name='public', desc='')['changed'])

    def test_frontend_redirect_rejects_saved_tcp_mode(self):
        self.public.find('type').text = 'tcp'
        result = self.run_module(pfsense_haproxy_frontend, failed=True, name='public', addhttp_https_redirect=True)
        self.assertIn('requires an HTTP frontend', result['msg'])
        self.config.write_config.assert_not_called()

    def test_listener_updates_native_row_and_deletes_without_ssl_argument(self):
        args = dict(frontend='public', extaddr='wan_ipv4', extaddr_port=443)
        self.assertFalse(self.run_module(pfsense_haproxy_frontend_server, **args)['changed'])
        self.assertFalse(self.run_module(pfsense_haproxy_frontend_server, extaddr_ssl=True, **args)['changed'])
        result = self.run_module(pfsense_haproxy_frontend_server, extaddr_ssl=False, **args)
        self.assertTrue(result['changed'])
        self.assertEqual(result['diff']['after']['extaddr_advanced'], 'accept-proxy')
        self.assertIsNone(self.public.find('a_extaddr/item/extaddr_ssl'))
        self.assertEqual(len(self.public.findall('a_extaddr/item')), 1)
        self.assertFalse(self.run_module(pfsense_haproxy_frontend_server, extaddr_ssl=False, **args)['changed'])
        self.assertTrue(self.run_module(pfsense_haproxy_frontend_server, state='absent', **args)['changed'])
        self.assertFalse(self.run_module(pfsense_haproxy_frontend_server, state='absent', **args)['changed'])
        self.assertIsNone(self.public.find('a_extaddr'))

    def test_listener_distinguishes_custom_addresses(self):
        args = dict(frontend='public', extaddr='custom', extaddr_port=443)
        self.assertTrue(self.run_module(pfsense_haproxy_frontend_server, extaddr_custom='192.0.2.1', **args)['changed'])
        self.assertTrue(self.run_module(pfsense_haproxy_frontend_server, extaddr_custom='192.0.2.2', **args)['changed'])
        self.assertTrue(self.run_module(pfsense_haproxy_frontend_server, name='public/custom/443/192.0.2.1', state='absent')['changed'])
        self.assertEqual([item.text for item in self.public.findall('a_extaddr/item/extaddr_custom')], ['192.0.2.2'])

    def test_listener_matches_equivalent_ipv6_addresses(self):
        args = dict(frontend='public', extaddr='custom', extaddr_port=443)
        self.assertTrue(self.run_module(pfsense_haproxy_frontend_server, extaddr_custom='2001:0DB8::1', **args)['changed'])
        self.assertFalse(self.run_module(pfsense_haproxy_frontend_server, extaddr_custom='2001:db8::1', **args)['changed'])
        result = self.run_module(pfsense_haproxy_frontend_server, extaddr_custom='2001:db8::1', extaddr_ssl=True, **args)
        self.assertTrue(result['changed'])
        self.assertEqual(
            [item.text for item in self.public.findall('a_extaddr/item/extaddr_custom')],
            ['2001:0DB8::1'],
        )
        self.assertTrue(self.run_module(pfsense_haproxy_frontend_server, name='public/custom/443/2001:db8::1', state='absent')['changed'])
        self.assertFalse(self.public.findall('a_extaddr/item/extaddr_custom'))

    def test_listener_can_be_removed_by_name_alone(self):
        args = dict(name='public/wan_ipv4/443', state='absent')
        self.assertTrue(self.run_module(pfsense_haproxy_frontend_server, **args)['changed'])
        self.assertIsNone(self.public.find('a_extaddr'))
        self.assertFalse(self.run_module(pfsense_haproxy_frontend_server, **args)['changed'])

    def test_listener_rejects_ambiguous_or_incomplete_arguments(self):
        for params in (
            dict(name='public/wan_ipv4'),
            dict(name='public/custom/443'),
            dict(name='public/wan_ipv4/443', frontend='public', extaddr='wan_ipv4', extaddr_port=443),
            dict(frontend='public', extaddr='wan_ipv4'),
        ):
            with self.subTest(params=params):
                self.run_module(pfsense_haproxy_frontend_server, failed=True, state='absent', **params)
        self.config.write_config.assert_not_called()

    def test_listener_check_mode_does_not_write_or_reload(self):
        args = dict(frontend='public', extaddr='lan_ipv4', extaddr_port=80)
        result = self.run_module(pfsense_haproxy_frontend_server, _ansible_check_mode=True, **args)
        self.assertTrue(result['changed'])
        self.assertEqual(result['diff']['after'], {'extaddr': 'lan_ipv4', 'extaddr_port': '80'})
        self.config.write_config.assert_not_called()
        self.config.phpshell.assert_not_called()

    def test_reload_failure_is_reported(self):
        self.config.phpshell.return_value = (1, '', 'invalid HAProxy configuration')
        result = self.run_module(pfsense_haproxy_frontend, failed=True, name='public', state='absent')
        self.assertTrue(result['changed'])
        self.assertIn('failed to reload', result['msg'])
        self.assertEqual(result['stderr'], 'invalid HAProxy configuration')
        self.config.write_config.assert_called_once()
