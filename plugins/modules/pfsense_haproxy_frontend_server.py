#!/usr/bin/python
# -*- coding: utf-8 -*-

# Copyright: (c) 2026, Orion Poplawski <orion@nwra.com>
# Copyright: (c) 2023-2024, Chris Morton <cosmo@cosmo.2y.net>
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

from __future__ import absolute_import, division, print_function

__metaclass__ = type

DOCUMENTATION = """
---
module: pfsense_haproxy_frontend_server
version_added: "0.2.0"
author: Chris Morton (@cosmosified)
short_description: Manage pfSense HAProxy frontend listen addresses
description:
  - Add, update, or remove a listen address on an HAProxy frontend in pfSense.
requirements:
  - The HAProxy package must be installed on pfSense.
options:
  name:
    description:
      - Listener name in the form C(frontend/extaddr/port) or C(frontend/custom/port/address) for a custom address.
      - Supply this option by itself to identify a listener, or use O(frontend), O(extaddr), and O(extaddr_port) together.
    type: str
  frontend:
    description: Name of the frontend that owns the listen address. Required with O(extaddr) and O(extaddr_port) when O(name) is omitted.
    type: str
  extaddr:
    description:
      - pfSense listen address selector, such as C(wan_ipv4) or C(lan_ipv4).
      - Use C(custom) with O(extaddr_custom) to select a custom address.
    type: str
  extaddr_port:
    description: TCP port of the listen address.
    type: int
  extaddr_ssl:
    description:
      - Enable SSL offloading on this listen address.
      - If omitted, preserve the existing setting or leave it disabled on a new listener.
    type: bool
  extaddr_custom:
    description: IP address or pfSense alias. Required when O(extaddr=custom).
    type: str
  state:
    description: Whether the listen address should exist.
    choices: [present, absent]
    default: present
    type: str
"""

EXAMPLES = """
- name: Configure an HTTPS listen address
  pfsensible.haproxy.pfsense_haproxy_frontend_server:
    frontend: exchange
    extaddr: wan_ipv4
    extaddr_port: 443
    extaddr_ssl: true

- name: Remove the listen address
  pfsensible.haproxy.pfsense_haproxy_frontend_server:
    name: exchange/wan_ipv4/443
    state: absent
"""

RETURN = """
commands:
  description: The pseudo-CLI commands describing changes made to pfSense.
  returned: always
  type: list
  elements: str
  sample: ["delete haproxy_frontend_server 'wan_ipv4' port 443 on 'exchange'"]
"""

from ansible.module_utils.basic import AnsibleModule
from ansible_collections.pfsensible.haproxy.plugins.module_utils.haproxy_frontend_server import (
    HAPROXY_FRONTEND_SERVER_ARGUMENT_SPEC,
    HAPROXY_FRONTEND_SERVER_MUTUALLY_EXCLUSIVE,
    HAPROXY_FRONTEND_SERVER_REQUIRED_IF,
    PFSenseHaproxyFrontendServerModule,
)


def main():
    module = AnsibleModule(
        argument_spec=HAPROXY_FRONTEND_SERVER_ARGUMENT_SPEC,
        mutually_exclusive=HAPROXY_FRONTEND_SERVER_MUTUALLY_EXCLUSIVE,
        required_if=HAPROXY_FRONTEND_SERVER_REQUIRED_IF,
        required_one_of=[['name', 'frontend']],
        required_together=[['frontend', 'extaddr', 'extaddr_port']],
        supports_check_mode=True,
    )

    pfmodule = PFSenseHaproxyFrontendServerModule(module)
    pfmodule.run(module.params)
    pfmodule.commit_changes()


if __name__ == '__main__':
    main()
