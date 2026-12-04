# -*- coding: utf-8 -*-

"""Unit tests for the ``res.users._login`` override.

The override only intercepts *interactive password* logins where the
credential is an employee NIK. Everything else falls through to core
Odoo, and those paths are asserted here too.
"""

from odoo.exceptions import AccessDenied
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestResUsersLogin(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Users = cls.env['res.users'].sudo()
        cls.Employee = cls.env['hr.employee'].sudo()

        cls.password = 'employee-password'
        cls.nik = 'NIK-LOGIN-001'

        # Create a dedicated Odoo user the employee will authenticate as.
        cls.user = cls.Users.create({
            'name': 'Employee Login User',
            'login': 'nik-login-user@example.com',
            'password': 'odoo-password',
            'email': 'nik-login-user@example.com',
        })
        cls.employee = cls.Employee.create({
            'name': 'Nik Login Employee',
            'employee_nik': cls.nik,
            'employee_login_password': cls.password,
            'user_id': cls.user.id,
            'company_id': cls.env.company.id,
        })

    def _interactive_credential(self, login, password):
        return {
            'login': login,
            'password': password,
            'type': 'password',
        }

    def _interactive_env(self):
        return {'interactive': True}

    # ------------------------------------------------------------------
    # Happy path
    # ------------------------------------------------------------------
    def test_login_with_nik_and_password_succeeds(self):
        result = self.Users._login(
            self._interactive_credential(self.nik, self.password),
            self._interactive_env(),
        )
        self.assertEqual(result['uid'], self.user.id)
        self.assertEqual(result['auth_method'], 'password')
        self.assertIn('mfa', result)

    def test_login_nik_is_trimmed(self):
        result = self.Users._login(
            self._interactive_credential('  %s  ' % self.nik, self.password),
            self._interactive_env(),
        )
        self.assertEqual(result['uid'], self.user.id)

    def test_last_login_is_updated(self):
        previous = self.user.login_date
        self.Users._login(
            self._interactive_credential(self.nik, self.password),
            self._interactive_env(),
        )
        self.user.invalidate_recordset(['login_date'])
        self.assertNotEqual(self.user.login_date, previous)

    def test_multiple_employees_can_share_user(self):
        self.Employee.create([
            {
                'name': 'Shared User Employee %s' % index,
                'employee_nik': 'NIK-LOGIN-%03d' % index,
                'employee_login_password': self.password,
                'user_id': self.user.id,
                'company_id': self.env.company.id,
            }
            for index in range(2, 6)
        ])
        self.user.invalidate_recordset(['employee_id'])

        self.assertEqual(len(self.user.employee_ids), 5)
        self.assertEqual(self.user.employee_id, self.employee)
        for index in range(2, 6):
            result = self.Users._login(
                self._interactive_credential(
                    'NIK-LOGIN-%03d' % index,
                    self.password,
                ),
                self._interactive_env(),
            )
            self.assertEqual(result['uid'], self.user.id)

    # ------------------------------------------------------------------
    # Failure paths -> AccessDenied
    # ------------------------------------------------------------------
    def test_wrong_password_is_denied(self):
        with self.assertRaises(AccessDenied), self.cr.savepoint():
            self.Users._login(
                self._interactive_credential(self.nik, 'wrong-password'),
                self._interactive_env(),
            )

    def test_employee_without_user_is_denied(self):
        employee = self.Employee.create({
            'name': 'No User Employee',
            'employee_nik': 'NIK-NO-USER',
            'employee_login_password': self.password,
            'company_id': self.env.company.id,
        })
        self.assertFalse(employee.user_id)
        with self.assertRaises(AccessDenied), self.cr.savepoint():
            self.Users._login(
                self._interactive_credential('NIK-NO-USER', self.password),
                self._interactive_env(),
            )

    def test_archived_employee_falls_through_to_core_login(self):
        """An archived employee does not match, so core login runs and
        fails because 'NIK-LOGIN-001' is not a valid Odoo login."""
        self.employee.active = False
        with self.assertRaises(AccessDenied), self.cr.savepoint():
            self.Users._login(
                self._interactive_credential(self.nik, self.password),
                self._interactive_env(),
            )

    def test_empty_password_is_denied(self):
        with self.assertRaises(AccessDenied), self.cr.savepoint():
            self.Users._login(
                self._interactive_credential(self.nik, ''),
                self._interactive_env(),
            )

    # ------------------------------------------------------------------
    # Fall-through to core Odoo login
    # ------------------------------------------------------------------
    def test_standard_login_still_works(self):
        """A normal Odoo login (not a NIK) must keep working."""
        result = self.Users._login(
            self._interactive_credential(self.user.login, 'odoo-password'),
            self._interactive_env(),
        )
        self.assertEqual(result['uid'], self.user.id)

    def test_non_password_type_falls_through(self):
        credential = self._interactive_credential(self.nik, self.password)
        credential['type'] = 'oauth'
        with self.assertRaises(AccessDenied), self.cr.savepoint():
            self.Users._login(credential, self._interactive_env())

    def test_non_interactive_env_falls_through(self):
        """Server-to-server rpc logins must not use the NIK shortcut."""
        with self.assertRaises(AccessDenied), self.cr.savepoint():
            self.Users._login(
                self._interactive_credential(self.nik, self.password),
                {'interactive': False},
            )

    def test_empty_user_agent_env_falls_through(self):
        with self.assertRaises(AccessDenied), self.cr.savepoint():
            self.Users._login(
                self._interactive_credential(self.nik, self.password),
                {},
            )
