# -*- coding: utf-8 -*-

# Copyright: (c) 2026, Orion Poplawski <orion@nwra.com>
# Copyright: (c) 2021-2024, Chris Morton <cosmo@cosmo.2y.net>
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

from __future__ import absolute_import, division, print_function

__metaclass__ = type

import re

from ansible_collections.pfsensible.core.plugins.module_utils.module_base import PFSenseModuleBase

HAPROXY_FRONTEND_ARGUMENT_SPEC = dict(
    state=dict(type='str', default='present', choices=['present', 'absent']),
    name=dict(type='str', required=True),
    status=dict(type='str', choices=['active', 'disabled']),
    desc=dict(type='str'),
    type=dict(type='str', choices=['http', 'https', 'tcp']),
    httpclose=dict(type='str', choices=['http-keep-alive', 'httpclose', 'http-server-close']),
    backend_serverpool=dict(type='str'),
    ssloffloadcert=dict(type='str'),
    ssloffloadcert_type_search=dict(type='str', default='descr', choices=['descr', 'refid', 'type']),
    ssloffloadacl_an=dict(type='bool'),
    max_connections=dict(type='int'),
    addhttp_https_redirect=dict(type='bool'),
)

HAPROXY_FRONTEND_CREATE_DEFAULTS = dict(type='http', httpclose='http-keep-alive', max_connections='100')

HAPROXY_RELOAD = '''global $d_haproxyconfdirty_path;
require_once("haproxy/haproxy.inc");
touch($d_haproxyconfdirty_path);
if (!haproxy_check_and_run($savemsg, true)) {
    fwrite(STDERR, strip_tags($savemsg) . PHP_EOL);
    exit(1);
}
unlink_if_exists($d_haproxyconfdirty_path);'''

REDIRECT_ACTION = 'http-request_redirect'
REDIRECT_RULE_FIELD = 'http-request_redirectrule'
REDIRECT_RULE = 'scheme https'


def validate_frontend_name(module, name):
    """Validate a pfSense HAProxy frontend name."""
    if not re.fullmatch(r'[a-zA-Z0-9._-]+', name):
        module.fail_json(msg="The frontend name must contain only letters, digits, periods, underscores, or hyphens.")


class PFSenseHaproxyFrontendConfigModule(PFSenseModuleBase):
    """Shared configuration handling for frontends and their listeners."""

    def __init__(self, module, pfsense=None, **kwargs):
        super().__init__(module, pfsense, update_php=HAPROXY_RELOAD, **kwargs)
        self.haproxy = self.pfsense.root.find('installedpackages/haproxy')
        if self.haproxy is None:
            self.module.fail_json(msg='Unable to find HAProxy configuration. Is the HAProxy package installed?')

        self.frontends = self.haproxy.find('ha_backends')
        self.node = 'item'

    def find_frontend(self, name):
        """Find the named frontend if it exists."""
        if self.frontends is None:
            return None
        return self.pfsense.find_elt(self.node, name, search_field='name', root_elt=self.frontends)

    def _update(self):
        rc, stdout, stderr = super()._update()
        if rc:
            self.module.fail_json(
                msg='Saved the pfSense configuration, but HAProxy failed to reload.',
                changed=True, stdout=stdout, stderr=stderr,
            )
        return rc, stdout, stderr


class PFSenseHaproxyFrontendModule(PFSenseHaproxyFrontendConfigModule):
    """Manage HAProxy frontends."""

    @staticmethod
    def get_argument_spec():
        return HAPROXY_FRONTEND_ARGUMENT_SPEC

    def __init__(self, module, pfsense=None):
        super().__init__(
            module,
            pfsense,
            name='pfsense_haproxy_frontend',
            key='name',
            map_param=[('desc', 'descr')],
            bool_values={'ssloffloadacl_an': (None, 'yes')},
            create_default=HAPROXY_FRONTEND_CREATE_DEFAULTS,
        )
        self.root_elt = self.frontends

    def _validate_params(self):
        params = self.params
        validate_frontend_name(self.module, params['name'])
        if params['state'] == 'absent':
            return

        if params.get('max_connections') is not None and params['max_connections'] < 0:
            self.module.fail_json(msg='max_connections must be nonnegative.')
        if params.get('addhttp_https_redirect'):
            frontend_type = params.get('type')
            if frontend_type is None:
                self.target_elt = self.find_frontend(params['name'])
                frontend_type = self.target_elt.findtext('type') if self.target_elt is not None else self.create_default['type']
            if frontend_type != 'http':
                self.module.fail_json(msg='addhttp_https_redirect requires an HTTP frontend (type=http).')

        backend = params.get('backend_serverpool')
        if backend and not any(item.findtext('name') == backend for item in self.haproxy.findall('ha_pools/item')):
            self.module.fail_json(msg=f'The HAProxy backend {backend!r} does not exist.')

    def _params_to_obj(self):
        obj = super()._params_to_obj()
        obj.pop('ssloffloadcert_type_search', None)
        obj.pop('addhttp_https_redirect', None)
        cert_name = obj.get('ssloffloadcert')
        if cert_name:
            field = self.params['ssloffloadcert_type_search']
            certificates = [cert for cert in self.pfsense.root.findall('cert') if cert.findtext(field) == cert_name]
            if len(certificates) > 1:
                self.module.fail_json(msg=f'Multiple certificates match {field}={cert_name!r}. Specify the certificate refid instead.')
            refid = certificates[0].findtext('refid') if certificates else None
            if not refid:
                self.module.fail_json(msg=f'No certificate with a refid matches {field}={cert_name!r}.')
            obj['ssloffloadcert'] = refid
        return obj

    def _find_target(self):
        return self.find_frontend(self.obj['name'])

    def _create_target(self):
        missing = [param for param in ('status', 'desc') if self.params.get(param) is None]
        if missing:
            self.module.fail_json(msg=f"Required when creating a frontend: {', '.join(missing)}.")
        return super()._create_target()

    def _copy_and_add_target(self):
        if self.root_elt is None:
            self.root_elt = self.pfsense.get_element('ha_backends', root_elt=self.haproxy, create_node=True)
            self.frontends = self.root_elt
        super()._copy_and_add_target()
        self._sync_redirect()
        self.diff['after'] = self.pfsense.element_to_dict(self.target_elt)

    def _copy_and_update_target(self):
        before, changed = super()._copy_and_update_target()
        if self._sync_redirect():
            self.diff['after'] = self.pfsense.element_to_dict(self.target_elt)
            changed = True
        return before, changed

    @staticmethod
    def _is_redirect(item):
        return (
            item.findtext('action') == REDIRECT_ACTION
            and item.findtext(REDIRECT_RULE_FIELD) == REDIRECT_RULE
            and not item.findtext('acl')
        )

    def _sync_redirect(self):
        enabled = self.params.get('addhttp_https_redirect')
        if enabled is None:
            return False

        actions = self.target_elt.find('a_actionitems')
        matches = [item for item in actions.findall('item') if self._is_redirect(item)] if actions is not None else []
        if enabled and not matches:
            actions = self.pfsense.get_element('a_actionitems', root_elt=self.target_elt, create_node=True)
            item = self.pfsense.new_element('item')
            self.pfsense.copy_dict_to_element({'action': REDIRECT_ACTION, REDIRECT_RULE_FIELD: REDIRECT_RULE}, item)
            actions.append(item)
            return True
        if not enabled and matches:
            for item in matches:
                actions.remove(item)
            if not len(actions):
                self.target_elt.remove(actions)
            return True
        return False

    def _log_fields(self, before=None):
        after = self.diff['after']
        values = ''
        for param in self.argument_spec:
            if param in ('state', 'name', 'ssloffloadcert_type_search', 'addhttp_https_redirect'):
                continue
            field = 'descr' if param == 'desc' else param
            formatter = self.fvalue_bool if self.argument_spec[param]['type'] == 'bool' else None
            if before is None:
                values += self.format_cli_field(after, field, fname=param, fvalue=formatter)
            else:
                values += self.format_updated_cli_field(after, before, field, fname=param, fvalue=formatter, add_comma=bool(values))
        if self.params.get('addhttp_https_redirect') is not None:
            # Compare the action lists so a scalar-only update doesn't log a redirect change.
            if before is None or after.get('a_actionitems') != before.get('a_actionitems'):
                values += self.format_cli_field(
                    self.params, 'addhttp_https_redirect', fvalue=self.fvalue_bool, add_comma=before is None or bool(values),
                )
        return values
