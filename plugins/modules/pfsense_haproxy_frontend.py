#!/usr/bin/python
# -*- coding: utf-8 -*-

# Copyright: (c) 2026, Orion Poplawski <orion@nwra.com>
# Copyright: (c) 2021-2024, Chris Morton <cosmo@cosmo.2y.net>
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

from __future__ import absolute_import, division, print_function

__metaclass__ = type

DOCUMENTATION = """
---
module: pfsense_haproxy_frontend
version_added: "0.2.0"
author: Chris Morton (@cosmosified)
short_description: Manage pfSense HAProxy frontends
description:
  - Create, update, or remove HAProxy frontends in pfSense.
  - Omitted options keep their stored values on an existing frontend.
  - Use M(pfsensible.haproxy.pfsense_haproxy_frontend_server) to manage a frontend's listen addresses.
requirements:
  - The HAProxy package must be installed on pfSense.
options:
  name:
    description: Name of the frontend.
    required: true
    type: str
  status:
    description:
      - Whether the frontend is active.
      - Required when creating a frontend.
    choices: [active, disabled]
    type: str
  desc:
    description:
      - Description of the frontend.
      - Required when creating a frontend.
    type: str
  type:
    description:
      - Frontend mode.
      - Use C(http) for HTTP or for HTTPS with SSL offloading.
      - Use C(https) for TLS passthrough and C(tcp) for generic TCP.
      - Defaults to V(http) when creating a frontend.
    choices: [http, https, tcp]
    type: str
  httpclose:
    description:
      - HTTP connection handling mode.
      - Defaults to V(http-keep-alive) when creating a frontend.
    choices: [http-keep-alive, httpclose, http-server-close]
    type: str
  backend_serverpool:
    description: Name of the default HAProxy backend. Use an empty string to clear it.
    type: str
  ssloffloadcert:
    description:
      - Certificate to use for SSL offloading, looked up by O(ssloffloadcert_type_search).
      - Use an empty string to clear the certificate.
    type: str
  ssloffloadcert_type_search:
    description: pfSense certificate field used to look up O(ssloffloadcert). Use C(refid) when descriptions are ambiguous.
    choices: [descr, refid, type]
    default: descr
    type: str
  ssloffloadacl_an:
    description: Add an ACL that matches the host header against the certificate's Subject Alternative Names.
    type: bool
  max_connections:
    description:
      - Maximum simultaneous connections. Use V(0) to leave the limit to HAProxy.
      - Defaults to V(100) when creating a frontend.
    type: int
  addhttp_https_redirect:
    description:
      - Manage an unconditional redirect to HTTPS on an HTTP-only frontend.
      - Set to V(true) to add the redirect or V(false) to remove it.
      - Omit this option to preserve existing actions.
    type: bool
  state:
    description: Whether the frontend should exist.
    choices: [present, absent]
    default: present
    type: str
"""

EXAMPLES = """
- name: Configure an HTTP frontend
  pfsensible.haproxy.pfsense_haproxy_frontend:
    name: exchange
    desc: Exchange HTTP frontend
    status: active
    backend_serverpool: exchange-pool

- name: Remove the frontend
  pfsensible.haproxy.pfsense_haproxy_frontend:
    name: exchange
    state: absent
"""

RETURN = """
commands:
  description: The pseudo-CLI commands describing changes made to pfSense.
  returned: always
  type: list
  elements: str
  sample: ["delete haproxy_frontend 'exchange'"]
"""

from ansible.module_utils.basic import AnsibleModule
from ansible_collections.pfsensible.haproxy.plugins.module_utils.haproxy_frontend import (
    HAPROXY_FRONTEND_ARGUMENT_SPEC,
    PFSenseHaproxyFrontendModule,
)


def main():
    module = AnsibleModule(
        argument_spec=HAPROXY_FRONTEND_ARGUMENT_SPEC,
        supports_check_mode=True,
    )

    pfmodule = PFSenseHaproxyFrontendModule(module)
    pfmodule.run(module.params)
    pfmodule.commit_changes()


if __name__ == '__main__':
    main()
