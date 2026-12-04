# -*- coding: utf-8 -*-

"""Unit tests for the ``hr.employee`` extensions."""

from psycopg2 import IntegrityError

from odoo.exceptions import ValidationError
from odoo.tests import TransactionCase, tagged

from ..models.hr_employee import (
    _hash_employee_password,
    _is_employee_password_hash,
    _verify_employee_password,
)


@tagged('post_install', '-at_install')
class TestHrEmployee(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Employee = cls.env['hr.employee']
        # hr.employee requires a company; keep tests inside the current one.
        cls.company = cls.env.company

    # ------------------------------------------------------------------
    # employee_nik
    # ------------------------------------------------------------------
    def test_nik_is_stripped(self):
        employee = self.Employee.create({
            'name': 'Nik Strip Test',
            'employee_nik': '  12345  ',
            'company_id': self.company.id,
        })
        self.assertEqual(employee.employee_nik, '12345')

    def test_blank_nik_is_stored_as_false(self):
        """Whitespace / empty NIK must not be stored so the unique index
        does not clash across many employees without a NIK."""
        employee = self.Employee.create({
            'name': 'Blank Nik Test',
            'employee_nik': '   ',
            'company_id': self.company.id,
        })
        self.assertFalse(employee.employee_nik)

    def test_nik_uniqueness(self):
        self.Employee.create({
            'name': 'First',
            'employee_nik': 'uniquenik',
            'company_id': self.company.id,
        })
        with self.assertRaises(IntegrityError), self.cr.savepoint():
            self.Employee.create({
                'name': 'Duplicate',
                'employee_nik': 'uniquenik',
                'company_id': self.company.id,
            })

    def test_multiple_employees_without_nik_are_allowed(self):
        """Two employees with no NIK must both be creatable."""
        first = self.Employee.create({
            'name': 'No Nik 1',
            'company_id': self.company.id,
        })
        second = self.Employee.create({
            'name': 'No Nik 2',
            'company_id': self.company.id,
        })
        self.assertFalse(first.employee_nik)
        self.assertFalse(second.employee_nik)

    # ------------------------------------------------------------------
    # employee_login_password
    # ------------------------------------------------------------------
    def test_password_is_hashed_on_create(self):
        employee = self.Employee.create({
            'name': 'Hash On Create',
            'employee_login_password': 'abcdefgh',
            'company_id': self.company.id,
        })
        self.assertNotEqual(employee.employee_login_password, 'abcdefgh')
        self.assertTrue(_is_employee_password_hash(employee.employee_login_password))
        self.assertTrue(
            _verify_employee_password(employee.employee_login_password, 'abcdefgh')
        )

    def test_password_is_hashed_on_write(self):
        employee = self.Employee.create({
            'name': 'Hash On Write',
            'company_id': self.company.id,
        })
        employee.employee_login_password = 'newpassword'
        self.assertTrue(_is_employee_password_hash(employee.employee_login_password))
        self.assertTrue(
            _verify_employee_password(employee.employee_login_password, 'newpassword')
        )

    def test_already_hashed_password_is_not_rehashed(self):
        hashed = _hash_employee_password('alreadyhashed')
        employee = self.Employee.create({
            'name': 'No Rehash',
            'employee_login_password': hashed,
            'company_id': self.company.id,
        })
        self.assertEqual(employee.employee_login_password, hashed)

    def test_short_password_is_rejected(self):
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self.Employee.create({
                'name': 'Too Short',
                'employee_login_password': 'short',
                'company_id': self.company.id,
            })

    def test_exactly_eight_characters_is_accepted(self):
        employee = self.Employee.create({
            'name': 'Eight Chars',
            'employee_login_password': '12345678',
            'company_id': self.company.id,
        })
        self.assertTrue(
            _verify_employee_password(employee.employee_login_password, '12345678')
        )

    def test_false_password_is_left_untouched(self):
        employee = self.Employee.create({
            'name': 'No Password',
            'employee_login_password': False,
            'company_id': self.company.id,
        })
        self.assertFalse(employee.employee_login_password)
