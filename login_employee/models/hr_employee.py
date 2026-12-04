# -*- coding: utf-8 -*-

import base64
import hashlib
import hmac
import secrets

from odoo import api, fields, models
from odoo.exceptions import ValidationError

_PASSWORD_SCHEME = 'pbkdf2_sha256'
_PASSWORD_ITERATIONS = 600_000
_MIN_PASSWORD_ITERATIONS = 100_000
_MAX_PASSWORD_ITERATIONS = 1_000_000


def _b64encode(value):
    return base64.urlsafe_b64encode(value).decode('ascii').rstrip('=')


def _b64decode(value):
    return base64.urlsafe_b64decode(value + '=' * (-len(value) % 4))


def _hash_employee_password(password):
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac(
        'sha256',
        password.encode('utf-8'),
        salt,
        _PASSWORD_ITERATIONS,
    )
    return '%s$%s$%s$%s' % (
        _PASSWORD_SCHEME,
        _PASSWORD_ITERATIONS,
        _b64encode(salt),
        _b64encode(digest),
    )


def _verify_employee_password(stored_password, password):
    if not stored_password or not password:
        return False
    try:
        scheme, iterations_text, salt_text, digest_text = stored_password.split(
            '$',
            3,
        )
        iterations = int(iterations_text)
        if (scheme != _PASSWORD_SCHEME
                or not _MIN_PASSWORD_ITERATIONS <= iterations
                <= _MAX_PASSWORD_ITERATIONS):
            return False
        expected = _b64decode(digest_text)
        salt = _b64decode(salt_text)
        if len(salt) != 16 or len(expected) != hashlib.sha256().digest_size:
            return False
        actual = hashlib.pbkdf2_hmac(
            'sha256',
            password.encode('utf-8'),
            salt,
            iterations,
        )
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(actual, expected)


def _is_employee_password_hash(value):
    if not isinstance(value, str):
        return False
    try:
        scheme, iterations_text, salt_text, digest_text = value.split('$', 3)
        iterations = int(iterations_text)
        salt = _b64decode(salt_text)
        digest = _b64decode(digest_text)
    except (ValueError, TypeError):
        return False
    return (
        scheme == _PASSWORD_SCHEME
        and _MIN_PASSWORD_ITERATIONS <= iterations <= _MAX_PASSWORD_ITERATIONS
        and len(salt) == 16
        and len(digest) == hashlib.sha256().digest_size
    )


class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    employee_nik = fields.Char(
        string='NIK',
        index=True,
        copy=False,
        help='National identity number used as the employee portal login.',
    )
    employee_login_password = fields.Char(
        string='Employee Login Password',
        copy=False,
        groups='hr.group_hr_manager',
        help='Set a password for this employee. The stored value is hashed.',
    )
    login_reset_otp_hash = fields.Char(copy=False, groups='hr.group_hr_manager')
    login_reset_otp_expiration = fields.Datetime(
        copy=False,
        groups='hr.group_hr_manager',
    )
    login_reset_otp_attempts = fields.Integer(
        default=0,
        copy=False,
        groups='hr.group_hr_manager',
    )

    _employee_nik_unique = models.Constraint(
        'UNIQUE(employee_nik)',
        'Each non-empty employee NIK must be unique.',
    )

    # Allow multiple employee records to share a user; employee_id remains a
    # single default employee selected by the active company.
    _user_uniq = models.Constraint(
        'CHECK (company_id IS NOT NULL)',
        'Employees must belong to a company.',
    )

    @api.model_create_multi
    def create(self, vals_list):
        vals_list = [self._prepare_employee_login_values(vals) for vals in vals_list]
        return super().create(vals_list)

    def write(self, vals):
        return super().write(self._prepare_employee_login_values(vals))

    @api.model
    def _prepare_employee_login_values(self, vals):
        vals = dict(vals)
        if 'employee_nik' in vals:
            nik = (vals['employee_nik'] or '').strip()
            vals['employee_nik'] = nik or False
        if 'employee_login_password' in vals:
            password = vals['employee_login_password']
            if password and not _is_employee_password_hash(password):
                if len(password) < 8:
                    raise ValidationError(
                        'Employee login passwords must have at least 8 characters.'
                    )
                vals['employee_login_password'] = _hash_employee_password(password)
        return vals
