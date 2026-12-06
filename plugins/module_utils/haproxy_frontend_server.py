# -*- coding: utf-8 -*-

# Copyright: (c) 2026, Orion Poplawski <orion@nwra.com>
# Copyright: (c) 2021-2024, Chris Morton <cosmo@cosmo.2y.net>
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

from __future__ import absolute_import, division, print_function

__metaclass__ = type

from ansible_collections.pfsensible.haproxy.plugins.module_utils.haproxy_frontend import (
    PFSenseHaproxyFrontendConfigModule,
    validate_frontend_name,
)

HAPROXY_FRONTEND_SERVER_ARGUMENT_SPEC = dict(
    state=dict(type='str', default='present', choices=['present', 'absent']),
    frontend=dict(type='str', required=True),
    extaddr=dict(type='str', required=True),
    extaddr_port=dict(type='int', required=True),
    extaddr_ssl=dict(type='bool'),
    extaddr_custom=dict(type='str'),
)

HAPROXY_FRONTEND_SERVER_REQUIRED_IF = [
    ['extaddr', 'custom', ['extaddr_custom']],
]


class PFSenseHaproxyFrontendServerModule(PFSenseHaproxyFrontendConfigModule):
    """Manage listener addresses on an HAProxy frontend."""

    @staticmethod
    def get_argument_spec():
        return HAPROXY_FRONTEND_SERVER_ARGUMENT_SPEC

    def __init__(self, module, pfsense=None):
        super().__init__(
            module,
            pfsense,
            name='pfsense_haproxy_frontend_server',
            key='extaddr',
            bool_values={'extaddr_ssl': (None, 'yes')},
        )
        self.frontend = None

    def _validate_params(self):
        params = self.params
        validate_frontend_name(self.module, params['frontend'])
        if not params['extaddr'].strip():
            self.module.fail_json(msg='extaddr must be nonempty.')
        if not 1 <= params['extaddr_port'] <= 65535:
            self.module.fail_json(msg='extaddr_port must be between 1 and 65535.')
        if params['extaddr'] == 'custom':
            if not params['extaddr_custom'].strip():
                self.module.fail_json(msg='extaddr_custom must be nonempty.')
        elif params.get('extaddr_custom') is not None:
            self.module.fail_json(msg='extaddr_custom requires extaddr=custom.')

        self.frontend = self.find_frontend(params['frontend'])
        if self.frontend is None and params['state'] == 'present':
            self.module.fail_json(msg=f"The HAProxy frontend {params['frontend']!r} does not exist.")
        self.root_elt = self.frontend.find('a_extaddr') if self.frontend is not None else None

    def _params_to_obj(self):
        obj = super()._params_to_obj()
        obj.pop('frontend', None)
        return obj

    def _find_target(self):
        if self.root_elt is None:
            return None

        params = self.params
        address, port = params['extaddr'], str(params['extaddr_port'])
        matches = [
            item for item in self.root_elt.findall(self.node)
            if item.findtext('extaddr') == address
            and item.findtext('extaddr_port') == port
            and (address != 'custom' or item.findtext('extaddr_custom') == params['extaddr_custom'])
        ]
        if len(matches) > 1:
            self.module.fail_json(msg=f'Multiple HAProxy listeners match {self._get_obj_name()}.')
        return matches[0] if matches else None

    def _copy_and_add_target(self):
        if self.root_elt is None:
            self.root_elt = self.pfsense.get_element('a_extaddr', root_elt=self.frontend, create_node=True)
        super()._copy_and_add_target()

    def _post_remove_target_elt(self):
        if not len(self.root_elt):
            self.frontend.remove(self.root_elt)

    def _get_obj_name(self):
        address = self.params.get('extaddr_custom') or self.params['extaddr']
        return f"{address!r} port {self.params['extaddr_port']} on {self.params['frontend']!r}"

    def _log_fields(self, before=None):
        if before is None:
            return self.format_cli_field(self.params, 'extaddr_ssl', fvalue=self.fvalue_bool)
        return self.format_updated_cli_field(self.diff['after'], before, 'extaddr_ssl', fvalue=self.fvalue_bool, add_comma=False)
