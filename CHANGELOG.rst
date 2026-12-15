================================
pfSensible.HAProxy Release Notes
================================

.. contents:: Topics

v0.2.0
======

Minor Changes
-------------

- Update example for pfsense_haproxy_backend httpcheck_method to use OPTION instead of invalid HTTP.

Breaking Changes / Porting Guide
--------------------------------

- pfsensible.haproxy now requires ansible-core 2.14 or later.

Bugfixes
--------

- Match equivalent IPv6 spellings when managing custom frontend listeners.

New Modules
-----------

- pfsensible.haproxy.pfsense_haproxy_frontend - Manage pfSense HAProxy frontends
- pfsensible.haproxy.pfsense_haproxy_frontend_server - Manage pfSense HAProxy frontend listen addresses

v0.1.0
======

Summary
-------

This simply moved the pfsense_haproxy_backend and pfsense_haproxy_backend_server modules from version 0.6.0 of pfsensible.core to pfsensible.haproxy.
