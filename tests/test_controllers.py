from datetime import timedelta
import re
from types import SimpleNamespace
from unittest.mock import patch

from odoo import fields
from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged

from ..controllers import main as controller_main
from ..controllers.main import _find_employee_by_nik, _send_employee_reset_otp
from ..models.hr_employee import (
    _hash_employee_password,
    _verify_employee_password,
)


@tagged('post_install', '-at_install')
class TestEmployeeResetLookup(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Employee = cls.env['hr.employee'].sudo()
        cls.company = cls.env.company
        cls.nik_employee = cls.Employee.create({
            'name': 'NIK Reset Employee',
            'employee_nik': 'RESET-NIK-001',
            'work_email': 'reset@example.com',
            'company_id': cls.company.id,
        })

    def test_nik_lookup_returns_matching_employee(self):
        employee = _find_employee_by_nik(
            self.Employee,
            'RESET-NIK-001',
        )
        self.assertEqual(employee, self.nik_employee)

    def test_unknown_nik_returns_no_employee(self):
        employee = _find_employee_by_nik(
            self.Employee,
            'RESET-NIK-UNKNOWN',
        )
        self.assertFalse(employee)

    def test_reset_otp_is_hashed_and_emailed_to_work_email(self):
        self.env['ir.config_parameter'].sudo().set_str(
            'email_from',
            'stylecorp9@gmail.com',
        )
        request = SimpleNamespace(env=self.env)
        with (
            patch.object(controller_main, 'request', request),
            patch('odoo.addons.mail.models.mail_mail.MailMail.send') as send,
        ):
            _send_employee_reset_otp(self.nik_employee)

        mail = self.env['mail.mail'].sudo().search([
            ('subject', '=', 'OTP RESET PASSWORD'),
            ('email_to', '=', 'reset@example.com'),
        ], order='id desc', limit=1)
        self.assertTrue(mail)
        self.assertEqual(send.call_count, 1)
        self.assertEqual(mail.email_from, 'stylecorp9@gmail.com')
        self.assertIn('OTP RESET PASSWORD', mail.body_html)

        otp_match = re.search(r'<strong>(\d{4})</strong>', mail.body_html)
        self.assertIsNotNone(otp_match)
        otp = otp_match.group(1)
        self.assertTrue(
            _verify_employee_password(
                self.nik_employee.login_reset_otp_hash,
                otp,
            )
        )
        self.assertEqual(self.nik_employee.login_reset_otp_attempts, 0)
        self.assertTrue(self.nik_employee.login_reset_otp_expiration)

    def test_reset_otp_requires_email_from_system_parameter(self):
        self.env['ir.config_parameter'].sudo().set_str('email_from', '')
        request = SimpleNamespace(env=self.env)

        with patch.object(controller_main, 'request', request):
            with self.assertRaisesRegex(UserError, "email_from"):
                _send_employee_reset_otp(self.nik_employee)

        self.assertFalse(self.nik_employee.login_reset_otp_hash)

    def test_verified_otp_updates_employee_password(self):
        otp = '0420'
        self.nik_employee.write({
            'login_reset_otp_hash': _hash_employee_password(otp),
            'login_reset_otp_expiration': (
                fields.Datetime.now() + timedelta(minutes=5)
            ),
            'login_reset_otp_attempts': 0,
        })
        request = SimpleNamespace(
            env=self.env,
            params={'otp': otp},
            session={},
            redirect=lambda url: url,
        )
        controller = controller_main.EmployeePasswordReset()
        qcontext = {'reset_stage': 'verify', 'login': 'RESET-NIK-001'}

        with patch.object(controller_main, 'request', request):
            controller._verify_employee_reset_otp(qcontext, 'RESET-NIK-001')
            self.assertEqual(qcontext['reset_stage'], 'update')
            request.params = {
                'new_password': 'new-employee-password',
                'confirm_password': 'new-employee-password',
            }
            response = controller._update_employee_password(
                qcontext,
                'RESET-NIK-001',
            )

        self.assertEqual(response, '/web/login?employee_reset_success=1')
        self.assertTrue(
            _verify_employee_password(
                self.nik_employee.employee_login_password,
                'new-employee-password',
            )
        )
        self.assertFalse(request.session)

    def test_fifth_incorrect_otp_invalidates_the_code(self):
        self.nik_employee.write({
            'login_reset_otp_hash': _hash_employee_password('0420'),
            'login_reset_otp_expiration': (
                fields.Datetime.now() + timedelta(minutes=5)
            ),
            'login_reset_otp_attempts': 4,
        })
        request = SimpleNamespace(
            env=self.env,
            params={'otp': '9999'},
            session={},
        )
        controller = controller_main.EmployeePasswordReset()
        qcontext = {'reset_stage': 'verify', 'login': 'RESET-NIK-001'}

        with patch.object(controller_main, 'request', request):
            controller._verify_employee_reset_otp(qcontext, 'RESET-NIK-001')

        self.assertEqual(qcontext['reset_stage'], 'request')
        self.assertFalse(self.nik_employee.login_reset_otp_hash)
        self.assertEqual(self.nik_employee.login_reset_otp_attempts, 0)
